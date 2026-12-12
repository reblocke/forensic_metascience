from copy import deepcopy

import pytest

from research_project.medical_review.appraisal_workflow import assemble_appraisal


def inputs():
    scope = {"study_id": "s", "comparison_id": "a", "endpoint_id": "e"}
    plan = {
        "plan_id": "p",
        "checks": [
            {
                **scope,
                "check_id": "rwd.denominators",
                "selection": "selected",
                "applicability": "applicable",
                "primary_domain": "data_fidelity",
                "required_source_gaps": [],
                "source_version_ids": ["ms-v1"],
            }
        ],
        "scopes": [{**scope, "report_ids": ["rep"]}],
    }
    ledger = {
        "ledger_id": "l",
        "bundle_sha256": "h",
        "study_id": "s",
        "evidence": [
            {
                "evidence_id": "a",
                "source_id": "ms",
                "source_version_id": "ms-v1",
                "report_ids": ["rep"],
                "raw_value": "20",
                "locator": "Table 2",
            }
        ],
        "sources": [],
        "claims": [],
        "results": [],
        "coverage": [],
    }
    observation = {
        **scope,
        "check_id": "rwd.denominators",
        "subject_key": "enrollment",
        "state": "discrepant",
        "problem": "Counts disagree.",
        "consequence": "Population is ambiguous.",
        "alternative": "Eligibility may differ.",
        "repair": "Label each population.",
        "evidence_ids": ["a"],
    }
    return {"study_id": "s", "revision": 1}, plan, ledger, observation


def test_consolidation_preserves_disagreement_and_unique_scientific_issue():
    bundle, plan, ledger, row = inputs()
    second = {**row, "state": "uncertain", "alternative": "Check exclusions."}
    model = assemble_appraisal(
        bundle, plan, ledger, {"fidelity": {"observations": [row, second, row]}}
    )
    assert len(model["issues"]) == 1
    issue = model["issues"][0]
    assert issue["state"] == "uncertain" and issue["priority"] == "material"
    assert issue["owner"] is None
    assert issue["disposition"] == "pending_review"
    assert issue["resolution_status"] == "open"
    assert len(issue["proposals"]) == 3
    assert model["coverage_summary"] == {"assessed_units": 1}
    assert model["scientific_qualification"] == "pending"


def test_same_quote_distinct_concerns_and_filtered_or_wrong_evidence():
    bundle, plan, ledger, row = inputs()
    rows = [row, {**row, "subject_key": "unit-of-count"}]
    report = assemble_appraisal(bundle, plan, ledger, {"fidelity": {"observations": rows}})
    assert len(report["issues"]) == 2
    for broken in [
        {**row, "evidence_ids": []},
        {**row, "evidence_ids": ["other"]},
        {**row, "comparison_id": "elsewhere"},
    ]:
        with pytest.raises(ValueError):
            assemble_appraisal(bundle, plan, ledger, {"fidelity": {"observations": [broken]}})
    filtered = deepcopy(plan)
    filtered["checks"][0]["selection"] = "deferred"
    report = assemble_appraisal(bundle, filtered, ledger, {"fidelity": {"observations": []}})
    assert report["coverage_summary"] == {"deferred": 1}
    assert report["issues"] == []


def test_unassessed_output_never_counts_as_positive_coverage():
    bundle, plan, ledger, row = inputs()
    gap = {**row, "state": "unassessed", "evidence_ids": []}
    model = assemble_appraisal(bundle, plan, ledger, {"fidelity": {"observations": [gap]}})
    assert model["coverage_summary"] == {"unassessed": 1}
