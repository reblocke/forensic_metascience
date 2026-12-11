"""Synthetic tests of report presentation, evidence accounting and independent review."""

import copy

import pytest
from support.claim_interval_review import interval_run

from research_project.medical_review.audit import load_dossier, record_human_disposition
from research_project.medical_review.reporting import build_report_model, validate_report_model


def section(markdown, heading):
    return markdown.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def test_unlinked_interval_concern_keeps_human_decision_separate_from_source_review(workspace):
    repo, *_ = workspace
    run = interval_run(workspace)
    dossier = load_dossier(repo, run)
    model = build_report_model(repo, dossier)
    [result] = model["claim_interval_results"]
    [proposal] = model["proposals"]
    assert result["classification"] == "not_established"
    assert proposal["proposal_id"] in result["proposal_ids"]
    assert model["proposal_statuses"][0]["human_status"] == "pending"
    assert model["claim_interval_input_reviews"] == []
    assert model["manual_adoption_packet"]["claim_interval_result_ids"] == [result["result_id"]]
    text = model["rendered_markdown"]
    assert section(text, "Material proposed concerns").count("### ") == 1
    block = section(text, "Claim and confidence interval")
    assert "Lower limit" in block and "Upper limit" in block
    assert "pending" in block and "Clinical threshold" in block
    assert "Open original source" in block
    assert "coverage remains unavailable" in text
    for missing in ("claim_interval_results", "claim_interval_input_reviews"):
        altered = copy.deepcopy(model)
        del altered[missing]
        with pytest.raises(ValueError):
            validate_report_model(altered, dossier)
    anchor = result["anchors"][0]
    evidence = next(e for e in dossier["bundle"]["evidence"] if e["evidence_id"] == anchor["evidence_id"])
    record_human_disposition(repo, run, {
        "schema_version": "medical_human_disposition_input_v1",
        "proposal_id": proposal["proposal_id"], "disposition": "unresolved",
        "human_identity": "synthetic-reader", "date": "2026-12-11T10:00:00-07:00",
        "rationale": "Source inspected; the clinical importance remains uncertain.",
        "source_bytes_reviewed": True, "locators_reviewed": True, "supersedes": None,
        "reviewed_evidence": [{
            "evidence_id": evidence["evidence_id"], "source_sha256": anchor["source_sha256"],
            "locator": evidence["locator"], "raw_value": evidence["raw_value"],
        }],
    })
    updated = build_report_model(repo, load_dossier(repo, run))
    assert updated["proposal_statuses"][0]["human_status"] == "unresolved"
    assert updated["claim_interval_input_reviews"] == []
    assert updated["claim_interval_results"] == [result]
    assert updated["review_coverage_available"] is False


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"estimate": "5", "lo": "4", "hi": "6"}, "supported_across_interval"),
        ({"provenance": "missing", "lower": None}, "cannot_assess"),
    ],
)
def test_supported_and_missing_threshold_are_neutral(workspace, kwargs, expected):
    repo, *_ = workspace
    run = interval_run(workspace, **kwargs)
    model = build_report_model(repo, load_dossier(repo, run))
    assert model["claim_interval_results"][0]["classification"] == expected
    assert "### " not in section(model["rendered_markdown"], "Material proposed concerns")
    assert section(model["rendered_markdown"], "Claim and confidence interval")
    assert not model["review_complete"]
