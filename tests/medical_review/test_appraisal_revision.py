"""Revision comparisons retain source gaps and require evidence for resolution."""

from copy import deepcopy

import pytest

from research_project.medical_review.appraisal_revision import compare_appraisals
from research_project.medical_review.records import identity


def snapshot(revision, rows, *, source="original", study="trial"):
    record = {
        "schema_version": "manuscript_appraisal_v1",
        "study_id": study,
        "bundle_revision": revision,
        "ledger_id": f"ledger-{revision}",
        "evidence": [
            {
                "evidence_id": "a",
                "source_id": "ms",
                "source_version_id": source,
                "locator": "Table 1",
            }
        ],
        "issues": [
            dict(
                study_id=study,
                comparison_id="primary",
                evidence_ids=["a"],
                domain="data_fidelity",
                **r,
            )
            for r in rows
        ],
    }
    return {**record, "review_id": identity("appraisal", record)}


def row(key, status="discrepant", problem="Denominators differ."):
    return {
        "issue_id": key,
        "check_id": "core.denominators",
        "state": status,
        "problem": problem,
        "consequence": "Analysis population uncertain.",
        "alternative": "Different populations may be intended.",
        "repair": "Label populations.",
    }


def test_revision_retains_unobserved_concerns_and_source_backed_repair():
    old = snapshot(1, [row("fixed"), row("missing"), row("persist"), row("revised")])
    new = snapshot(
        2,
        [row("fixed", "supported"), row("persist"), row("revised", "uncertain"), row("new")],
        source="corrected",
    )
    mapping = {
        "previous_review_id": old["review_id"],
        "current_review_id": new["review_id"],
        "decisions": [
            {
                "previous_issue_id": "fixed",
                "current_issue_id": "fixed",
                "decision": "resolved",
                "reviewer": "synthetic operator",
                "rationale": "Corrected enrollment and analysis denominators.",
                "evidence_ids": ["a"],
            }
        ],
    }
    before = deepcopy((old, new))
    result = compare_appraisals(old, new, mapping)
    assert {
        r["previous_issue_id"] or r["current_issue_id"]: r["status"] for r in result["changes"]
    } == {
        "fixed": "resolved",
        "missing": "unverifiable",
        "persist": "persistent",
        "revised": "changed",
        "new": "new",
    }
    assert (old, new) == before
    assert result["changes"][0]["current_evidence_ids"] == ["a"]


def test_removing_claim_or_adding_access_does_not_prove_repair():
    old = snapshot(1, [row("discrepancy")])
    new = snapshot(2, [row("discrepancy", "supported")])
    assert compare_appraisals(old, new)["changes"][0]["status"] == "changed"
    decisions = {
        "previous_review_id": old["review_id"],
        "current_review_id": new["review_id"],
        "decisions": [
            {
                "previous_issue_id": "discrepancy",
                "current_issue_id": "discrepancy",
                "decision": "resolved",
                "reviewer": "operator",
                "rationale": "same wording",
                "evidence_ids": ["a"],
            }
        ],
    }
    with pytest.raises(ValueError, match="changed source"):
        compare_appraisals(old, new, decisions)
    assert compare_appraisals(old, snapshot(2, []))["changes"][0]["status"] == "unverifiable"

    # One older version alongside the cited version does not make the latter new.
    old["evidence"].append(
        {**old["evidence"][0], "evidence_id": "earlier", "source_version_id": "v0"}
    )
    old["issues"][0]["evidence_ids"].append("earlier")
    del old["review_id"]
    old["review_id"] = identity("appraisal", old)
    decisions["previous_review_id"] = old["review_id"]
    with pytest.raises(ValueError, match="changed source"):
        compare_appraisals(old, new, decisions)


def test_rejects_drift_wrong_scope_and_reverse_revision():
    a, b = snapshot(1, [row("a")]), snapshot(2, [row("a")])
    for x, y in [(b, a), (a, snapshot(2, [], study="different"))]:
        with pytest.raises(ValueError):
            compare_appraisals(x, y)
    b["issues"][0]["state"] = "supported"
    with pytest.raises(ValueError, match="identity"):
        compare_appraisals(a, b)


def test_human_cannot_resolve_mortality_with_repaired_rash_endpoint():
    first = {**row("mortality"), "endpoint_id": "death"}
    second = {**row("rash", "supported"), "endpoint_id": "rash"}
    old, new = snapshot(1, [first]), snapshot(2, [second], source="corrected")
    decision = {
        "previous_review_id": old["review_id"],
        "current_review_id": new["review_id"],
        "decisions": [
            {
                "previous_issue_id": "mortality",
                "current_issue_id": "rash",
                "decision": "resolved",
                "reviewer": "synthetic fixture",
                "rationale": "Different endpoints despite the same check.",
                "evidence_ids": ["a"],
            }
        ],
    }
    with pytest.raises(ValueError, match="scope"):
        compare_appraisals(old, new, decision)


def test_matched_access_comparison_identifies_new_source_location_without_claiming_repair():
    previous = snapshot(1, [row("population")])
    current = snapshot(1, [row("population")])
    current["evidence"].append(
        {
            "evidence_id": "output-cell",
            "source_id": "output",
            "source_version_id": "output-v1",
            "locator": "row=2;column=denominator",
        }
    )
    current["issues"][0]["evidence_ids"].append("output-cell")
    current.pop("review_id")
    current["review_id"] = identity("appraisal", current)
    change = compare_appraisals(previous, current)["changes"][0]
    assert change["status"] == "persistent"
    assert change["previous_state"] == change["current_state"] == "discrepant"
    assert change["added_locations"] == [current["evidence"][-1]]
    assert change["removed_locations"] == []

    disappearing = compare_appraisals(current, previous)["changes"][0]
    assert disappearing["removed_locations"] == [current["evidence"][-1]]
