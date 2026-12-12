"""Operators use the same opt-in entry point regardless of evidence access."""

from __future__ import annotations

import json
from pathlib import Path

from .appraisal_evidence import load_appraisal_evidence
from .appraisal_intake import prepare_manuscript
from .appraisal_report import load_review_snapshot, render_appraisal
from .appraisal_revision import compare_appraisals
from .appraisal_routing import AXES, DOMAINS
from .appraisal_workflow import assemble_appraisal
from .records import PRIVATE_SOURCES, private_path, read_json


def add_appraisal_commands(commands):
    review = commands.add_parser(
        "appraise", help="Review a manuscript using the available local sources."
    )
    sources = review.add_mutually_exclusive_group(required=True)
    sources.add_argument("--bundle", type=Path, help="Existing versioned study bundle.")
    sources.add_argument(
        "--manuscript", type=Path, help="Explicit local manuscript to stage privately."
    )
    review.add_argument("--study-id", help="Stable local study ID for direct manuscript intake.")
    for role in ("protocol", "sap", "supplement", "analysis-output"):
        review.add_argument("--" + role, type=Path)
    review.add_argument("--revision", type=int)
    review.add_argument("--stage", choices=sorted(AXES["stage"] | {"unknown"}))
    review.add_argument("--design", choices=sorted(AXES["design"] | {"unknown"}))
    review.add_argument(
        "--extraction", type=Path, help="Optional source-linked proposed extraction."
    )
    review.add_argument("--assessments", type=Path, help="Optional source-bound module inputs.")
    select = review.add_mutually_exclusive_group()
    select.add_argument("--module", choices=DOMAINS)
    select.add_argument("--check", dest="check_id")
    review.add_argument("--html", action="store_true")
    review.add_argument("--pdf", action="store_true")
    review.add_argument("--offline", action="store_true", help="Appraisal runs locally.")
    example = commands.add_parser(
        "appraisal-example",
        help="Review a synthetic manuscript, its supporting sources, and its revision.",
    )
    example.add_argument("--html", action="store_true")
    example.add_argument("--pdf", action="store_true")
    compare = commands.add_parser(
        "compare-revisions", help="Compare two completed private appraisals."
    )
    compare.add_argument("--previous", type=Path, required=True)
    compare.add_argument("--current", type=Path, required=True)
    compare.add_argument("--decisions", type=Path, help="Optional attributed revision decisions.")


def _private_input(repo, path, study_id):
    return read_json(private_path(repo, path, PRIVATE_SOURCES / study_id)) if path else None


def appraise(
    repo,
    bundle_path,
    *,
    extraction=None,
    assessments=None,
    module=None,
    check_id=None,
    html=False,
    pdf=False,
):
    from .appraisal_design import assess_loaded_design
    from .appraisal_fidelity import assess_fidelity
    from .appraisal_statistics import assess_statistics

    bundle, plan, ledger = load_appraisal_evidence(
        repo, bundle_path, extraction, module=module, check_id=check_id
    )
    inputs = _private_input(repo, assessments, bundle["study_id"])
    if inputs is not None:
        allowed = {"schema_version", "ledger_id", "design", "fidelity", "statistics"}
        if (
            not isinstance(inputs, dict)
            or inputs.get("schema_version") != "appraisal_review_inputs_v1"
            or inputs.get("ledger_id") != ledger["ledger_id"]
            or set(inputs) - allowed
        ):
            raise ValueError("Assessment inputs must bind the exact evidence ledger.")
    inputs = inputs or {}
    modules = {}
    selected = {r["primary_domain"] for r in plan["checks"] if r["selection"] == "selected"}
    for name, domains, assess in (
        ("design", {"design_reporting"}, assess_loaded_design),
        ("fidelity", {"data_fidelity"}, assess_fidelity),
        ("statistics", {"statistical_validity", "interpretation"}, assess_statistics),
    ):
        if domains.intersection(selected):
            modules[name] = assess(repo, bundle, plan, ledger, inputs=inputs.get(name))
        elif inputs.get(name):
            raise ValueError(f"{name} inputs are outside the selected scope.")
    model = assemble_appraisal(bundle, plan, ledger, modules)
    return render_appraisal(repo, bundle_path, model, html=html, pdf=pdf)


def appraisal_command(repo, args):
    if args.operation == "appraisal-example":
        from .appraisal_example import stage_example

        outputs = {}
        for name, supporting, corrected in (
            ("manuscript", False, False),
            ("expanded", True, False),
            ("repaired", True, True),
        ):
            bundle, extraction = stage_example(repo, supporting=supporting, corrected=corrected)
            run = appraise(repo, bundle, extraction=extraction, html=args.html, pdf=args.pdf)
            outputs[name] = str(run)
        print(json.dumps(outputs, indent=2))
        return
    if args.operation == "compare-revisions":
        previous = load_review_snapshot(repo, args.previous)
        current = load_review_snapshot(repo, args.current)
        decisions = _private_input(repo, args.decisions, current["study_id"])
        print(json.dumps(compare_appraisals(previous, current, decisions), indent=2))
        return
    bundle = args.bundle
    direct = (
        args.study_id,
        args.protocol,
        args.sap,
        args.supplement,
        args.analysis_output,
        args.revision,
        args.stage,
        args.design,
    )
    if bundle is not None and any(x is not None for x in direct):
        raise ValueError("Supply direct intake options with --manuscript only.")
    if bundle is None:
        if not args.study_id:
            raise ValueError("Direct manuscript intake requires --study-id.")
        bundle = prepare_manuscript(
            repo,
            args.study_id,
            args.manuscript,
            protocol=args.protocol,
            sap=args.sap,
            supplement=args.supplement,
            analysis_output=args.analysis_output,
            stage=args.stage or "unknown",
            design=args.design or "unknown",
            revision=1 if args.revision is None else args.revision,
        )
    print(
        appraise(
            repo,
            bundle,
            extraction=args.extraction,
            assessments=args.assessments,
            module=args.module,
            check_id=args.check_id,
            html=args.html,
            pdf=args.pdf,
        )
    )
