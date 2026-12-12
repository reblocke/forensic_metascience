#!/usr/bin/env python3
"""Opt-in medical reading, offline verification and human-governed reporting."""

# ruff: noqa: E402
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Output-free help/planning includes avoiding incidental Python bytecode writes.
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from research_project.medical_review.appraisal_routing import DOMAINS, build_appraisal_plan
from research_project.medical_review.audit import (
    consolidate_reviews,
    record_human_disposition,
    verify_review,
)
from research_project.medical_review.bundle import load_bundle
from research_project.medical_review.codex_packet import prepare_packet
from research_project.medical_review.codex_qualification import qualify_codex
from research_project.medical_review.context import build_study_context
from research_project.medical_review.evaluation import (
    freeze_evaluation_plan,
    prepare_evaluation_plan,
)
from research_project.medical_review.evaluation_analysis import prepare_analysis_tables
from research_project.medical_review.evaluation_assessment import (
    prepare_assessment_packets,
    record_assessment,
)
from research_project.medical_review.evaluation_candidates import freeze_candidates
from research_project.medical_review.evaluation_governance import (
    freeze_thresholds,
    record_unblinding,
)
from research_project.medical_review.evaluation_native_analysis import run_native_analysis
from research_project.medical_review.evaluation_packets import (
    DEFAULT_PACKET_BYTES,
    DEFAULT_TOTAL_BYTES,
    prepare_source_packets,
)
from research_project.medical_review.evaluation_reference import freeze_reference_ledger
from research_project.medical_review.evaluation_reporting import render_evaluation
from research_project.medical_review.evaluation_synthesis import (
    prepare_synthesis_packets,
    record_synthesis,
)
from research_project.medical_review.importer import import_reviewer
from research_project.medical_review.numeric_inputs import record_input_review
from research_project.medical_review.preflight import structural_preflight
from research_project.medical_review.records import (
    PRIVATE_SOURCES,
    UPSTREAM_SCHEMA_HASH,
    private_path,
    read_json,
)
from research_project.medical_review.reporting import render_review
from research_project.medical_review.routing import build_review_plan
from research_project.medical_review.runner import DEFAULT_LIMITS, run_review


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="operation", required=True)
    plan = commands.add_parser(
        "plan", help="Show requirements without writing files or calling models."
    )
    plan.add_argument("--bundle", required=True, type=Path)
    plan.add_argument(
        "--profile",
        action="append",
        choices=[
            "clinical_trial",
            "observational_rwd",
            "diagnostic_accuracy",
            "prediction_model",
            "systematic_review_meta_analysis",
            "protocol",
            "methods",
            "other",
        ],
    )
    plan.add_argument(
        "--appraisal", action="store_true", help="Use the versioned four-domain appraisal plan."
    )
    filters = plan.add_mutually_exclusive_group()
    filters.add_argument("--module", choices=DOMAINS, help="Select one appraisal domain.")
    filters.add_argument("--check", help="Select one stable appraisal check ID.")
    plan.add_argument("--dry-run", action="store_true")
    plan.add_argument("--offline", action="store_true")
    fidelity = commands.add_parser(
        "appraisal-fidelity", help="Inspect local result and measurement comparisons as JSON."
    )
    fidelity.add_argument("--bundle", type=Path, required=True)
    fidelity.add_argument("--input", type=Path, help="Offline evidence extraction JSON.")
    fidelity.add_argument("--checks", type=Path, help="Optional private mappings and input review.")
    fidelity.add_argument("--offline", required=True, action="store_true")
    evidence = commands.add_parser(
        "appraisal-evidence", help="Index local sources and render proposed evidence mappings."
    )
    evidence.add_argument("--bundle", type=Path, required=True)
    evidence.add_argument("--input", type=Path, help="Optional offline extraction JSON.")
    evidence.add_argument("--review", type=Path, help="Separate human mapping attestation.")
    evidence.add_argument("--offline", required=True, action="store_true")
    recovery = commands.add_parser(
        "import-codex", help="Recover a completed saved Codex response without a model call."
    )
    recovery.add_argument("--from-run", required=True, type=Path)
    recovery.add_argument("--offline", action="store_true", required=True)
    importing = commands.add_parser(
        "import-reviewer", help="Losslessly import authorized local JSON."
    )
    importing.add_argument("--bundle", required=True, type=Path)
    importing.add_argument("--input", required=True, type=Path)
    importing.add_argument("--upstream-schema-sha256", default=UPSTREAM_SCHEMA_HASH)
    importing.add_argument(
        "--upstream-commit", help="Operator-declared generating revision, if known."
    )
    importing.add_argument("--output-root", type=Path)
    importing.add_argument("--offline", action="store_true")
    importing.add_argument("--profile", action="append")
    running = commands.add_parser(
        "run", help="Replay local output; record blocked requests for unqualified live backends."
    )
    running.add_argument("--bundle", required=True, type=Path)
    running.add_argument(
        "--backend", required=True, help="replay, or explicitly qualified codex_cli."
    )
    running.add_argument(
        "--input", type=Path, help="Already-authorized local Reviewer JSON for replay."
    )
    running.add_argument("--profile", action="append")
    running.add_argument("--offline", action="store_true")
    running.add_argument("--allow-llm", action="store_true")
    running.add_argument("--allow-web-search", action="store_true")
    running.add_argument("--provider")
    running.add_argument("--model")
    running.add_argument("--authorization", type=Path)
    running.add_argument("--qualification", type=Path)
    running.add_argument("--resume", type=Path, help="Prior attempt; exact dependencies required.")
    running.add_argument("--output-root", type=Path)
    for field in DEFAULT_LIMITS:
        running.add_argument(
            "--" + field.replace("_", "-"),
            default=None,
            type=float if field == "max_duration_seconds" else int,
        )
    qualifying = commands.add_parser(
        "qualify-codex", help="Offline actual-CLI qualification with synthetic inputs only."
    )
    qualifying.add_argument("--offline", action="store_true", required=True)
    qualifying.add_argument(
        "--catalogue",
        required=True,
        type=Path,
        help="Local Codex model catalogue; no provider discovery.",
    )
    qualifying.add_argument(
        "--probe-executable",
        type=Path,
        help="Synthetic assessment only; cannot authorize preparation or live execution.",
    )
    qualifying.add_argument(
        "--probe-build-manifest",
        type=Path,
        help=(
            "Pinned local source-build provenance; requires --probe-executable "
            "and remains assessment-only."
        ),
    )
    qualifying.add_argument(
        "--runtime-executable",
        type=Path,
        help="Exact adopted executable for operational qualification.",
    )
    qualifying.add_argument(
        "--runtime-build-manifest",
        type=Path,
        help="Retained provenance for the adopted executable.",
    )
    preparing = commands.add_parser(
        "prepare-codex", help="Prepare an indexed offline source packet after qualification."
    )
    preparing.add_argument("--bundle", required=True, type=Path)
    preparing.add_argument("--qualification", required=True, type=Path)
    preparing.add_argument("--profile", action="append")
    verifying = commands.add_parser(
        "verify", help="Append an offline counterevidence/arithmetic pass."
    )
    verifying.add_argument("--run", required=True, type=Path)
    verifying.add_argument("--input", required=True, type=Path)
    deciding = commands.add_parser(
        "decide", help="Record an explicit operator-attested human decision."
    )
    deciding.add_argument("--run", required=True, type=Path)
    deciding.add_argument("--input", required=True, type=Path)
    combining = commands.add_parser(
        "consolidate", help="Link compatible explicit review runs, retaining every original."
    )
    combining.add_argument("--run", required=True, action="append", type=Path)
    inputs = commands.add_parser(
        "verify-inputs",
        help="Attest source values and their meaning for an arithmetic or claim-interval result.",
    )
    inputs.add_argument("--run", required=True, type=Path)
    inputs.add_argument("--input", required=True, type=Path)
    rendering = commands.add_parser(
        "render", help="Write a private Markdown report; Quarto is opt-in."
    )
    rendering.add_argument("--run", required=True, type=Path)
    rendering.add_argument("--output-root", type=Path)
    rendering.add_argument("--html", action="store_true")
    rendering.add_argument("--pdf", action="store_true")
    evaluation = commands.add_parser(
        "evaluation-plan", help="Validate a private paired evaluation plan; freeze is explicit."
    )
    evaluation.add_argument("--input", required=True, type=Path)
    evaluation.add_argument("--freeze", action="store_true")
    reference = commands.add_parser(
        "evaluation-reference", help="Freeze a private operator-attested source reference ledger."
    )
    reference.add_argument("--plan-run", required=True, type=Path)
    reference.add_argument("--input", required=True, type=Path)
    packets = commands.add_parser(
        "evaluation-packets", help="Stage local read-only source packets; no live execution."
    )
    packets.add_argument("--reference-run", required=True, type=Path)
    packets.add_argument("--repetitions", type=int, default=1)
    packets.add_argument("--max-packet-bytes", type=int, default=DEFAULT_PACKET_BYTES)
    packets.add_argument("--max-total-bytes", type=int, default=DEFAULT_TOTAL_BYTES)
    candidates = commands.add_parser(
        "evaluation-candidates",
        help="Import supplied offline candidate outputs; no live execution.",
    )
    candidates.add_argument("--packets-run", required=True, type=Path)
    candidates.add_argument("--input", required=True, type=Path)
    blind = commands.add_parser(
        "evaluation-blind", help="Prepare private source packets for human assessment."
    )
    blind.add_argument("--candidates-run", required=True, type=Path)
    assess = commands.add_parser(
        "evaluation-assess", help="Record explicit private human candidate judgments."
    )
    assess.add_argument("--packets-run", required=True, type=Path)
    assess.add_argument("--input", required=True, type=Path)
    synthesis_packets = commands.add_parser(
        "evaluation-synthesis-packets", help="Prepare private stage-paired human packets."
    )
    synthesis_packets.add_argument("--assessment-run", required=True, type=Path)
    synthesis = commands.add_parser(
        "evaluation-synthesis", help="Record explicit private synthesis memberships and judgments."
    )
    synthesis.add_argument("--packets-run", required=True, type=Path)
    synthesis.add_argument("--input", required=True, type=Path)
    thresholds = commands.add_parser(
        "evaluation-thresholds", help="Freeze human-supplied private threshold definitions."
    )
    thresholds.add_argument("--reference-run", required=True, type=Path)
    thresholds.add_argument("--input", required=True, type=Path)
    unblind = commands.add_parser(
        "evaluation-unblind", help="Record a write-once private condition release."
    )
    unblind.add_argument("--thresholds-run", required=True, type=Path)
    unblind.add_argument("--synthesis-run", required=True, type=Path)
    unblind.add_argument("--input", required=True, type=Path)
    tables = commands.add_parser(
        "evaluation-tables", help="Freeze private R inputs from an explicit completed release."
    )
    tables.add_argument("--unblinding-run", required=True, type=Path)
    analysis = commands.add_parser(
        "evaluation-analyze", help="Execute source-bound private descriptive tables in base R."
    )
    analysis.add_argument("--tables-run", required=True, type=Path)
    evaluation_report = commands.add_parser(
        "evaluation-render", help="Render a private evaluation report; qualification stays pending."
    )
    evaluation_report.add_argument("--analysis-run", required=True, type=Path)
    evaluation_report.add_argument("--html", action="store_true")
    evaluation_report.add_argument("--pdf", action="store_true")
    from research_project.medical_review.appraisal_cli import add_appraisal_commands

    add_appraisal_commands(commands)
    return cli


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        if args.operation in {"appraise", "appraisal-example", "compare-revisions"}:
            from research_project.medical_review.appraisal_cli import appraisal_command

            appraisal_command(ROOT, args)
        elif args.operation == "plan":
            if (args.module or args.check) and not args.appraisal:
                cli.error("--module and --check require --appraisal.")
            if args.appraisal and args.profile:
                cli.error("Use bundle appraisal_scopes to declare appraisal characteristics.")
            path = args.bundle if args.bundle.is_absolute() else ROOT / args.bundle
            if not path.exists():
                result = {
                    "status": "incomplete",
                    "reason": "Source bundle is absent.",
                    "profiles": args.profile or [],
                    "model_calls": 0,
                    "files_written": 0,
                }
            elif args.appraisal:
                from research_project.medical_review.appraisal_sources import load_appraisal_bundle

                bundle = load_appraisal_bundle(ROOT, path)
                result = build_appraisal_plan(ROOT, bundle, module=args.module, check_id=args.check)
            else:
                bundle, digest = load_bundle(ROOT, path)
                context = build_study_context(bundle, bundle.get("context_fields"))
                review_plan = build_review_plan(bundle, context, args.profile, ROOT)
                preflight = structural_preflight(ROOT, bundle)
                result = {
                    "status": "incomplete",
                    "reason": "Scope planned; gaps and unexecuted checks remain explicit.",
                    "study_id": bundle["study_id"],
                    "bundle_sha256": digest,
                    "profiles": args.profile or [],
                    "model_calls": 0,
                    "files_written": 0,
                    "review_plan": review_plan,
                    "study_context": context,
                    "parser_preflight": {
                        **preflight,
                        "sources": [
                            {key: value for key, value in source.items() if key != "pages"}
                            for source in preflight["sources"]
                        ],
                    },
                }
            print(json.dumps(result, sort_keys=True))
        elif args.operation == "appraisal-fidelity":
            from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
            from research_project.medical_review.appraisal_fidelity import assess_fidelity

            bundle, plan, ledger = load_appraisal_evidence(ROOT, args.bundle, args.input)
            inputs = (
                read_json(private_path(ROOT, args.checks, PRIVATE_SOURCES / bundle["study_id"]))
                if args.checks
                else None
            )
            print(json.dumps(assess_fidelity(ROOT, bundle, plan, ledger, inputs=inputs), indent=2))
        elif args.operation == "appraisal-evidence":
            from research_project.medical_review.appraisal_evidence_review import (
                save_appraisal_evidence,
            )

            print(save_appraisal_evidence(ROOT, args.bundle, args.input, args.review))
        elif args.operation == "import-codex":
            from research_project.medical_review.codex_recovery import import_codex

            print(import_codex(ROOT, args.from_run))
        elif args.operation == "import-reviewer":
            run = import_reviewer(
                ROOT,
                args.bundle,
                args.input,
                schema_sha256=args.upstream_schema_sha256,
                output_root=args.output_root,
                generating_revision=args.upstream_commit,
                profiles=args.profile,
            )
            print(run)
        elif args.operation == "qualify-codex":
            receipt = qualify_codex(
                ROOT,
                catalogue=args.catalogue,
                probe_executable=args.probe_executable,
                probe_build_manifest=args.probe_build_manifest,
                runtime_executable=args.runtime_executable,
                runtime_build_manifest=args.runtime_build_manifest,
            )
            result = read_json(receipt)
            print(
                json.dumps(
                    {
                        "receipt": str(receipt),
                        "qualified": result["qualified"],
                        "assessment_only": result["assessment_only"],
                        "all_checks_passed": result["all_checks_passed"],
                        "checks": result["checks"],
                    },
                    sort_keys=True,
                )
            )
            return 0 if result["all_checks_passed"] else 3
        elif args.operation == "prepare-codex":
            result = prepare_packet(
                ROOT, args.bundle, qualification=args.qualification, profiles=args.profile
            )
            print(json.dumps({k: str(v) for k, v in result.items()}, sort_keys=True))
        elif args.operation == "run":
            run = run_review(
                ROOT,
                args.bundle,
                backend=args.backend,
                input_path=args.input,
                offline=args.offline or not args.allow_llm,
                allow_llm=args.allow_llm,
                allow_web_search=args.allow_web_search,
                authorization_path=args.authorization,
                provider=args.provider,
                model=args.model,
                profiles=args.profile,
                resume_run=args.resume,
                output_root=args.output_root,
                qualification_path=args.qualification,
                limits={
                    field: getattr(args, field)
                    for field in DEFAULT_LIMITS
                    if getattr(args, field) is not None
                },
            )
            result = read_json(run / "generated/medical_review/attempt_result.json")
            print(json.dumps({"run_root": str(run), "status": result["status"]}, sort_keys=True))
            return 0 if result["status"] == "completed" else 3
        elif args.operation == "verify":
            print(verify_review(ROOT, args.run, args.input))
        elif args.operation == "consolidate":
            print(consolidate_reviews(ROOT, args.run))
        elif args.operation == "decide":
            path = private_path(ROOT, args.input, PRIVATE_SOURCES)
            print(record_human_disposition(ROOT, args.run, read_json(path)))
        elif args.operation == "verify-inputs":
            path = private_path(ROOT, args.input, PRIVATE_SOURCES)
            print(record_input_review(ROOT, args.run, read_json(path)))
        elif args.operation == "render":
            print(
                render_review(
                    ROOT, args.run, output_root=args.output_root, html=args.html, pdf=args.pdf
                )
            )
        elif args.operation == "evaluation-plan":
            if args.freeze:
                print(freeze_evaluation_plan(ROOT, args.input))
            else:
                path = private_path(ROOT, args.input, PRIVATE_SOURCES)
                data = read_json(path)
                plan = prepare_evaluation_plan(ROOT, data)
                private_path(ROOT, path, PRIVATE_SOURCES / data["evaluation_id"] / "evaluation")
                print(json.dumps(plan, sort_keys=True))
        elif args.operation == "evaluation-reference":
            print(freeze_reference_ledger(ROOT, args.plan_run, args.input))
        elif args.operation == "evaluation-packets":
            print(
                prepare_source_packets(
                    ROOT,
                    args.reference_run,
                    repetitions=args.repetitions,
                    max_packet_bytes=args.max_packet_bytes,
                    max_total_bytes=args.max_total_bytes,
                )
            )
        elif args.operation == "evaluation-candidates":
            print(freeze_candidates(ROOT, args.packets_run, args.input))
        elif args.operation == "evaluation-blind":
            print(prepare_assessment_packets(ROOT, args.candidates_run))
        elif args.operation == "evaluation-assess":
            print(record_assessment(ROOT, args.packets_run, args.input))
        elif args.operation == "evaluation-synthesis-packets":
            print(prepare_synthesis_packets(ROOT, args.assessment_run))
        elif args.operation == "evaluation-synthesis":
            print(record_synthesis(ROOT, args.packets_run, args.input))
        elif args.operation == "evaluation-thresholds":
            print(freeze_thresholds(ROOT, args.reference_run, args.input))
        elif args.operation == "evaluation-unblind":
            print(record_unblinding(ROOT, args.thresholds_run, args.synthesis_run, args.input))
        elif args.operation == "evaluation-tables":
            print(prepare_analysis_tables(ROOT, args.unblinding_run))
        elif args.operation == "evaluation-analyze":
            print(run_native_analysis(ROOT, args.tables_run))
        elif args.operation == "evaluation-render":
            print(render_evaluation(ROOT, args.analysis_run, html=args.html, pdf=args.pdf))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as error:
        cli.exit(2, f"medical-review: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
