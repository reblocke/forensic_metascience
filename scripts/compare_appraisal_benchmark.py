#!/usr/bin/env python3
"""Reproduce matched A/B/C plans from the frozen public synthetic development panel."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from appraisal_benchmark import BASE, BENCH, ROOT, encoded, stage

from research_project.medical_review.appraisal_routing import (
    DOMAINS,
    build_appraisal_plan,
    load_appraisal_rules,
)
from research_project.medical_review.evaluation import prepare_evaluation_plan
from research_project.medical_review.evaluation_packets import _instruction_files
from research_project.medical_review.records import content_hash, identity, read_json

INVENTORY_SHA256 = "66fa13ff3141c3ca9e58eb07de839d9d9da707f1d02fe8ee212fc7e1b39e9f8d"
LEGACY = {"A": "strong_single_reviewer", "B": "medical_adaptation"}
CATALOGUE = "config/medical_review/appraisal_rules_v1.json"
CANDIDATE_FILES = (
    CATALOGUE,
    "src/research_project/medical_review/appraisal_routing.py",
    "scripts/compare_appraisal_benchmark.py",
)


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _inventory() -> dict:
    raw = (BENCH / "baseline.json").read_bytes()
    if _sha(raw) != INVENTORY_SHA256:
        raise ValueError("Frozen #28 inventory changed.")
    frozen = json.loads(raw)
    for name, digest in frozen["benchmark_sha256"].items():
        if _sha((BENCH / name).read_bytes()) != digest:
            raise ValueError(f"Frozen benchmark input changed: {name}")
    return frozen


def _candidate(repo, case, versions):
    bundle = case["bundle"]
    # Remove the unavailable sources AND their anchors before the candidate router runs.
    scoped = {
        **bundle,
        "profile_ids": case["profile_ids"],
        "documents": [s for s in bundle["documents"] if s["source_version_id"] in versions],
        "evidence": [e for e in bundle["evidence"] if e["source_version_id"] in versions],
    }
    plan = build_appraisal_plan(repo, scoped)
    routed_versions = {v for row in plan["checks"] for v in row["source_version_ids"]}
    if routed_versions != set(versions):
        raise ValueError("Candidate plan and frozen track grant different source access.")
    checks = {domain: [] for domain in DOMAINS}
    gaps = {}
    evidence_gaps = {}
    for row in plan["checks"]:
        if row["selection"] != "selected":
            continue
        checks[row["primary_domain"]].append(row["check_id"])
        if row["required_source_gaps"]:
            gaps[row["check_id"]] = row["required_source_gaps"]
        if row["required_evidence_gaps"]:
            evidence_gaps[row["check_id"]] = row["required_evidence_gaps"]
    return {
        "condition_id": "medical_adaptation",
        "case_plan_id": plan["plan_id"],
        "instruction_sha256": _sha(plan["prompt"].encode()),
        "selected_check_ids": checks,
        "planned_checks_by_domain": {k: len(v) for k, v in checks.items()},
        "source_role_gaps": gaps,
        "required_evidence_gaps": evidence_gaps,
        "execution": "not_requested",
    }


def compare() -> dict:
    """Compare plan contents without accessing any operator's manuscript or generating responses."""
    frozen = _inventory()
    instructions = {(r["case_id"], r["track"], r["condition"]): r for r in frozen["instructions"]}
    rows = []
    with tempfile.TemporaryDirectory(prefix="synthetic-appraisal-plans-") as tmp:
        repo = Path(tmp).resolve()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
        # Stage only named public assets. No answer key enters the comparison workspace.
        for name, digest in frozen["baseline_sha256"].items():
            if not name.startswith(("config/medical_review/", "prompts/medical_review/")):
                continue
            raw = (ROOT / name).read_bytes()
            if _sha(raw) != digest:
                raise ValueError(f"Frozen public baseline asset changed: {name}")
            destination = repo / name
            destination.parent.mkdir(exist_ok=True, parents=True)
            destination.write_bytes(raw)
        shutil.copyfile(ROOT / CATALOGUE, repo / CATALOGUE)
        source_plan = read_json(repo / stage(repo))
        plan = prepare_evaluation_plan(repo, source_plan)
        owners = {r["check_id"]: r["primary_domain"] for r in load_appraisal_rules(repo)}
        cases = {c["case_id"]: c for c in plan["cases"]}
        comparison_index = {
            (r["case_id"], r["track"], r["condition_id"]): r for r in plan["comparisons"]
        }
        for case in cases.values():
            if case["partition"] != "development" or case["synthetic"] is not True:
                raise ValueError("Only the frozen public synthetic development panel is eligible.")
            for track in frozen["tracks"]:
                expected = {
                    letter: instructions[case["case_id"], track, condition]
                    for letter, condition in LEGACY.items()
                }
                versions = expected["A"]["source_version_ids"]
                documents = {s["source_version_id"]: s for s in case["bundle"]["documents"]}
                sources = [
                    {k: documents[v][k] for k in ("role", "source_version_id", "sha256")}
                    for v in versions
                ]
                manifest = content_hash(sources)
                arms = {}
                for letter, condition in LEGACY.items():
                    archive = expected[letter]
                    comparison = comparison_index[case["case_id"], track, condition]
                    if (
                        archive["source_version_ids"] != versions
                        or comparison["source_version_ids"] != versions
                        or comparison["input_equivalence"] != "matched"
                    ):
                        raise ValueError("Unmatched source access in planned comparison.")
                    files = _instruction_files(repo, case, condition, versions)
                    digest = content_hash({name: _sha(raw) for name, raw in files.items()})
                    if digest != archive["instruction_manifest_sha256"]:
                        raise ValueError("Legacy instructions differ from the #28 frozen baseline.")
                    scope = json.loads(files["review_scope.json"])
                    checks = {d: [] for d in DOMAINS}
                    for rule in scope["checks"]:
                        checks[owners[rule["check_id"]]].append(rule["check_id"])
                    arms[letter] = {
                        "condition_id": condition,
                        "instruction_manifest_sha256": digest,
                        "source_manifest_sha256": manifest,
                        "selected_check_ids": checks,
                        "planned_checks_by_domain": {k: len(v) for k, v in checks.items()},
                        "execution": "not_requested",
                    }
                arms["C"] = {**_candidate(repo, case, versions), "source_manifest_sha256": manifest}
                rows.append(
                    {
                        "case_id": case["case_id"],
                        "analysis_unit_id": case["analysis_unit_id"],
                        "track": track,
                        "sources": sources,
                        "conditions": arms,
                    }
                )
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    candidate_files = {name: _sha((ROOT / name).read_bytes()) for name in CANDIDATE_FILES}
    candidate_id = identity(
        "appraisalcomparisonplan",
        {
            "candidate_commit": head,
            "candidate_file_sha256": candidate_files,
            "frozen_plan_sha256": frozen["benchmark_sha256"]["plan.json"],
            "candidate_plans": [
                (r["case_id"], r["track"], r["conditions"]["C"]["case_plan_id"]) for r in rows
            ],
        },
    )
    return {
        "schema_version": "appraisal_matched_plan_comparison_v1",
        "partition": "public_synthetic_development",
        "legacy_commit": BASE,
        "candidate_commit": head,
        "candidate_file_sha256": candidate_files,
        "evaluation_condition_ids": [r["condition_id"] for r in plan["conditions"]],
        "baseline_inventory_sha256": INVENTORY_SHA256,
        "benchmark_sha256": frozen["benchmark_sha256"],
        "legacy_plan_id": frozen["plan_id"],
        "candidate_plan_id": candidate_id,
        "case_count": len(cases),
        "study_group_count": len({c["analysis_unit_id"] for c in cases.values()}),
        "comparisons": rows,
        "reviewer_calls": 0,
        "reviewer_cost": 0,
        "scoring": {
            "status": "pending_blinded_readings_and_independent_adjudication",
            "material_recall": None,
            "material_precision": None,
            "high_severity_false_alarms": None,
            "critical_misses": None,
            "source_fidelity": None,
            "repair_usefulness": None,
            "synthesis_loss": None,
            "human_verification_minutes": None,
            "human_revision_minutes": None,
            "review_latency_seconds": None,
            "uncertainty": None,
        },
        "adoption": "pending",
    }


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    sys.stdout.buffer.write(encoded(compare()))
