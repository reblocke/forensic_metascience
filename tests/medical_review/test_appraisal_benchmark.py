"""Frozen development panel and independently authored answers for appraisal v1."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from research_project.medical_review.evaluation import prepare_evaluation_plan
from research_project.medical_review.evaluation_packets import _instruction_files
from research_project.medical_review.evaluation_reference import validate_reference_input
from research_project.medical_review.records import read_json

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "config/medical_review/benchmark_v1"
SCRIPT = ROOT / "scripts/appraisal_benchmark.py"


def test_inventory_and_preregistered_inputs_are_pinned():
    regenerated = subprocess.check_output([sys.executable, str(SCRIPT), "inventory"])
    assert regenerated == (BENCH / "baseline.json").read_bytes()
    manifest = json.loads(regenerated)
    assert len(manifest["instructions"]) == 40
    assert {r["condition"] for r in manifest["instructions"]} == {
        "strong_single_reviewer",
        "medical_adaptation",
    }
    assert manifest["commit"] == "ef0c8e1210d7569642a2395cfb72e7e6a3a3755a"
    assert len(manifest["checks"]) == 43
    assert len({r["module"] for r in manifest["checks"]}) == 11
    assert sum("clinical_trial" in r["profiles"] for r in manifest["checks"]) == 28
    assert all(r["safeguard"] and r["required_source_role_groups"] for r in manifest["checks"])
    assert manifest["runtime"]["max_duration_seconds"] == 1800
    assert manifest["runtime"]["max_prompt_bytes"] == 512 * 1024
    assert manifest["ci"]["head_sha"] == manifest["commit"]
    assert {row["name"] for row in manifest["methods"]} == {"scrutiny", "statcheck", "simdistr"}
    for name, digest in manifest["benchmark_sha256"].items():
        assert hashlib.sha256((BENCH / name).read_bytes()).hexdigest() == digest


def test_development_panel_extends_plan_and_reference_contracts(workspace):
    repo = workspace[0]
    command = [sys.executable, str(SCRIPT), "stage", "--repo", str(repo)]
    receipt = subprocess.check_output(command, text=True).strip()
    assert subprocess.check_output(command, text=True).strip() == receipt
    plan_path = repo / receipt
    assert plan_path.read_bytes() == (BENCH / "plan.json").read_bytes()
    plan = prepare_evaluation_plan(repo, read_json(plan_path))
    answers = read_json(BENCH / "references.json")
    assert {case["case_id"] for case in plan["cases"]} == set(answers)
    assert len({case["analysis_unit_id"] for case in plan["cases"]}) == 6
    assert {row["domain"] for row in answers.values() if row["status"] == "defect"} == {
        "data_fidelity",
        "design_reporting",
        "statistical_validity",
        "interpretation",
    }
    case_reviews = []
    for case in plan["cases"]:
        bundle = case["bundle"]
        answer = answers[case["case_id"]]
        assert case["partition"] == "development" and case["synthetic"]
        evidence = {r["locator"]: r["evidence_id"] for r in bundle["evidence"]}
        ids = [evidence[locator] for locator in answer["locators"]]
        versions = [d["source_version_id"] for d in bundle["documents"]]
        instructions = _instruction_files(repo, case, "strong_single_reviewer", versions)
        for content in instructions.values():
            assert answer["reference_id"].encode() not in content
            assert answer["rationale"].encode() not in content
        assert answer["reference_id"] not in json.dumps(case)
        if answer["status"] == "defect":
            twin = next(c for c in plan["cases"] if c["case_id"] == answer["paired_case"])
            assert twin["analysis_unit_id"] == case["analysis_unit_id"]
            assert answers[twin["case_id"]]["status"] == "repair"
        # Test-only attestations exercise the unchanged ledger. Never attest an actual human review.
        fields = dict(
            human_identity="simulated",
            domain_qualifications="test fixture only",
            date="2026-12-11T00:00:00Z",
            blinded_to_condition=True,
            source_bytes_reviewed=True,
            reviewed_source_version_ids=versions,
        )
        expected = dict(
            study_id=bundle["study_id"],
            comparison_id=None,
            issue_type=answer["domain"],
            important=answer["status"] == "defect",
            description=answer["rationale"],
            evidence_ids=ids,
        )
        disposition = "reference_issue" if expected["important"] else "plausible_but_wrong"
        observation = {**expected, "issue_id": "observation"}
        resolved = dict(
            **expected,
            reference_id=answer["reference_id"],
            disposition=disposition,
            rationale=answer["rationale"],
            assessor_issue_refs=[{"assessor_id": "sim", "issue_id": "observation"}],
        )
        case_reviews.append(
            dict(
                case_id=case["case_id"],
                assessor_shortfall_reason="fixture only",
                assessors=[dict(**fields, assessor_id="sim", issues=[observation])],
                adjudication=dict(**fields, rationale=answer["rationale"], issues=[resolved]),
            )
        )
    ledger = validate_reference_input(
        plan,
        dict(
            schema_version="medical_evaluation_reference_input_v1",
            plan_id=plan["plan_id"],
            case_reviews=case_reviews,
        ),
    )
    assert len(ledger["reference_issues"]) == len(case_reviews)
    damaged = repo / plan["cases"][0]["bundle"]["documents"][0]["path"]
    damaged.write_text("changed")
    rerun = subprocess.run(command, text=True, capture_output=True)
    assert rerun.returncode != 0 and damaged.read_text() == "changed"
    with pytest.raises(ValueError, match="hash"):
        prepare_evaluation_plan(repo, read_json(plan_path))
