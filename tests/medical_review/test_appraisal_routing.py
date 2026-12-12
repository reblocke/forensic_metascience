import copy
import json

import pytest

from research_project.medical_review.appraisal_routing import (
    DOMAINS,
    build_appraisal_plan,
    load_appraisal_rules,
    validate_appraisal_plan,
)
from research_project.medical_review.context import build_study_context
from research_project.medical_review.records import content_hash
from research_project.medical_review.routing import build_review_plan


def scope(bundle, **kwargs):
    bundle["appraisal_scopes"] = [{"study_id": bundle["study_id"], **kwargs}]


def by_id(plan, comparison=None):
    return {r["check_id"]: r for r in plan["checks"] if r["comparison_id"] == comparison}


def test_ownership_roundtrip_and_legacy_plan(workspace):
    repo, _, _, bundle, _ = workspace
    context = build_study_context(bundle)
    before = build_review_plan(bundle, context, ["clinical_trial"], repo)
    # Reproduced against the clean ef0c8e1 planner on the same synthetic fixture.
    assert (
        content_hash(before) == "bd250c8ab101830546aaedaa7a3304257aee11df72c194a15a2e22b700e801bc"
    )
    rules = load_appraisal_rules(repo)
    assert len(rules) == len({r["check_id"] for r in rules}) == 43
    assert {r["primary_domain"] for r in rules} == set(DOMAINS)
    plan = build_appraisal_plan(repo, bundle)
    validate_appraisal_plan(repo, bundle, json.loads(json.dumps(plan)))
    assert plan["model_calls"] == 0
    assert not plan["backend_qualified"]
    assert before == build_review_plan(bundle, context, ["clinical_trial"], repo)
    assert build_appraisal_plan(repo, bundle) == plan


@pytest.mark.parametrize(
    "design,data_source", [("randomized", "claims"), ("quasi_randomized", "ehr")]
)
def test_trial_using_routine_data(workspace, design, data_source):
    repo, _, _, bundle, _ = workspace
    scope(bundle, design=design, aim="causal", data_sources=[data_source], stage="results")
    plan = build_appraisal_plan(repo, bundle)
    rows = by_id(plan)
    assert rows["trial.assignment"]["applicability"] == "applicable"
    assert rows["observational.confounding"]["applicability"] == "not_applicable"
    assert all(
        rows["rwd." + key]["applicability"] == "applicable"
        for key in ("phenotype", "denominators", "capture")
    )
    assert plan["scopes"][0]["design"] == design
    assert rows["trial.prespecification"]["required_source_gaps"]


def test_feature_routing_selection_and_no_clearance(workspace):
    repo, _, _, bundle, _ = workspace
    scope(bundle, design="randomized", trial_features=["cluster", "noninferiority"])
    plan = build_appraisal_plan(repo, bundle, module="statistical_validity")
    rows = by_id(plan)
    assert rows["trial.clustering"]["applicability"] == "applicable"
    assert rows["noninferiority.margin"]["applicability"] == "applicable"
    assert rows["rwd.capture"]["selection"] == "deferred"
    assert all(r["execution"] == "not_requested" for r in rows.values())
    assert "rwd.capture" not in plan["prompt"]
    single = build_appraisal_plan(repo, bundle, check_id="rwd.capture")
    assert len([r for r in single["checks"] if r["selection"] == "selected"]) == 1


def test_scope_and_protocol_source_exclusion(workspace):
    repo, _, _, bundle, _ = workspace
    report = bundle["reports"][0]["report_id"]
    bundle["reports"].append({"report_id": "p", "study_ids": ["synthetic"]})
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": "a", "report_ids": [report]},
        {"study_id": "synthetic", "comparison_id": "b", "report_ids": ["p"]},
    ]
    bundle["appraisal_scopes"] = [
        {"study_id": "synthetic", "comparison_id": "a", "design": "randomized"},
        {
            "study_id": "synthetic",
            "comparison_id": "b",
            "design": "prediction",
            "stage": "protocol",
        },
    ]
    plan = build_appraisal_plan(repo, bundle)
    a, b = by_id(plan, "a"), by_id(plan, "b")
    assert a["prediction.performance"]["applicability"] == "unknown"  # aim undeclared
    assert b["prediction.performance"]["applicability"] == "applicable"
    assert b["inference.claim_interval"]["applicability"] == "not_applicable"
    assert not b["prediction.performance"]["source_version_ids"]
    assert b["prediction.performance"]["required_source_gaps"]
    assert a["trial.assignment"]["source_version_ids"]


@pytest.mark.parametrize("design", ["unknown", "unsupported"])
def test_uncertain_routes_do_not_disappear(workspace, design):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    scope(bundle, design=design)
    rows = by_id(build_appraisal_plan(repo, bundle))
    assert len(rows) == 43
    assert rows["trial.assignment"]["applicability"] == "unknown"


def test_contradictory_and_duplicate_scope(workspace):
    repo, _, _, bundle, _ = workspace
    scope(bundle, design="randomized", trial_features=["unknown", "cluster"])
    with pytest.raises(ValueError, match="unknown"):
        build_appraisal_plan(repo, bundle)
    bundle["appraisal_scopes"] *= 2
    bundle["appraisal_scopes"][0]["trial_features"] = ["cluster"]
    with pytest.raises(ValueError, match="uplicate"):
        build_appraisal_plan(repo, bundle)


def test_tampered_rule_and_plan_fail_closed(workspace):
    repo, _, _, bundle, _ = workspace
    plan = build_appraisal_plan(repo, bundle)
    changed = copy.deepcopy(plan)
    changed["prompt"] += "Extra advice"
    with pytest.raises(ValueError, match="plan"):
        validate_appraisal_plan(repo, bundle, changed)
    assert content_hash(changed) != content_hash(plan)
    path = repo / "config/medical_review/appraisal_rules_v1.json"
    path.write_text(path.read_text().replace("rwd.capture", "rwd.unknown", 1))
    with pytest.raises(ValueError, match="provenance"):
        load_appraisal_rules(repo)


def test_legacy_protocol_and_reviewed_scope_inputs(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["profile_ids"] = ["protocol", "clinical_trial"]
    plan = build_appraisal_plan(repo, bundle)
    rows = by_id(plan)
    assert rows["inference.claim_interval"]["applicability"] == "not_applicable"
    assert rows["trial.prespecification"]["required_evidence_gaps"]
    assert rows["trial.assignment"]["operator_scope"]["rationale"]


def test_explicit_scope_remains_within_endpoint_and_source_permissions(workspace):
    repo, _, _, bundle, _ = workspace
    scope(bundle, endpoint_id="death", design="randomized", report_ids=[])
    plan = build_appraisal_plan(repo, bundle, check_id="trial.assignment")
    row = by_id(plan)["trial.assignment"]
    assert row["endpoint_id"] == "death"
    assert row["source_version_ids"] == []
    assert row["assessment"] == "cannot_verify"
    bundle["documents"][0]["availability"] = "excluded_by_permission"
    del bundle["appraisal_scopes"][0]["report_ids"]
    assert by_id(build_appraisal_plan(repo, bundle))["trial.assignment"]["source_version_ids"] == []


def test_plan_appraisal_cli_uses_existing_bundle_entrypoint(workspace):
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    repo, path, _, _, _ = workspace
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "src/research_project", repo / "src/research_project")
    script = repo / "scripts/medical_review.py"
    script.parent.mkdir()
    shutil.copy(root / "scripts/medical_review.py", script)
    args = [sys.executable, str(script), "plan", "--bundle", str(path), "--offline", "--dry-run"]
    result = subprocess.run(
        [*args, "--appraisal", "--check", "rwd.capture"],
        check=True,
        capture_output=True,
        text=True,
        cwd=repo,
    )
    assert json.loads(result.stdout)["filter"] == {"check_id": "rwd.capture", "module": None}
    wrong = subprocess.run([*args, "--check", "rwd.capture"], capture_output=True, cwd=repo)
    assert wrong.returncode != 0


def test_crosswalk_rejects_duplicate_or_missing_owner_even_after_repin(workspace, monkeypatch):
    import hashlib

    from research_project.medical_review import appraisal_routing

    repo, *_ = workspace
    path = repo / "config/medical_review/appraisal_rules_v1.json"
    catalogue = json.loads(path.read_text())
    catalogue["checks"][0] = catalogue["checks"][1]
    path.write_text(json.dumps(catalogue))
    monkeypatch.setattr(
        appraisal_routing, "CATALOGUE_DIGEST", hashlib.sha256(path.read_bytes()).hexdigest()
    )
    with pytest.raises(ValueError, match="ownership"):
        load_appraisal_rules(repo)


def test_prognostic_comparison_within_trial_and_no_clearance_from_filter(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": c} for c in ("trial", "model")
    ]
    bundle["appraisal_scopes"] = [
        {"study_id": "synthetic", "design": "randomized", "stage": "results"},
        {"study_id": "synthetic", "comparison_id": "trial", "aim": "causal"},
        {"study_id": "synthetic", "comparison_id": "model", "aim": "prognostic"},
    ]
    plan = build_appraisal_plan(repo, bundle, check_id="prediction.performance")
    assert by_id(plan, "model")["prediction.performance"]["selection"] == "selected"
    assert by_id(plan, "trial")["prediction.performance"]["selection"] == "excluded"
    assert by_id(plan, "model")["trial.assignment"]["execution"] == "not_requested"
    bundle["profile_ids"] = ["protocol"]
    with pytest.raises(ValueError, match="Contradictory"):
        build_appraisal_plan(repo, bundle)
