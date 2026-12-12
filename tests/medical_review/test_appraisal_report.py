from pathlib import Path

import pytest
from support.medical_review_fixtures import create_workspace

from research_project.medical_review.appraisal_report import (
    load_review_snapshot,
    render_appraisal,
    review_markdown,
)
from research_project.medical_review.records import content_hash, identity, read_json

ROOT = Path(__file__).resolve().parents[2]


def model():
    paper = {
        "schema_version": "manuscript_appraisal_v1",
        "study_id": "synthetic",
        "bundle_revision": 1,
        "ledger_id": "synthetic-ledger",
        "claims": [],
        "evidence": [
            {
                "evidence_id": "a",
                "locator": "Table 1, population row",
                "source_id": "ms",
                "source_version_id": "ms-v1",
                "raw_value": "100 randomized",
            }
        ],
        "sources": [],
        "coverage_summary": {"unassessed": 1},
        "issues": [
            {
                "issue_id": "trial-count",
                "domain": "data_fidelity",
                "comparison_id": None,
                "study_id": "synthetic",
                "state": "discrepant",
                "check_id": "rwd.denominators",
                "priority": "material",
                "problem": "The counts differ.",
                "consequence": "The population is unclear.",
                "alternative": "The table may exclude withdrawals.",
                "repair": "Name the population for each count.",
                "evidence_ids": ["a"],
            }
        ],
        "coverage_gaps": ["Supplement unavailable."],
    }
    return {**paper, "review_id": identity("appraisal", paper)}


def test_markdown_communicates_action_and_exact_sources_once_and_lists_gaps():
    review = model()
    review["claims"] = [{"claim_id": "event-count", "text": "Sixteen participants had an event."}]
    review["issues"][0].update(claim_ids=["event-count"], endpoint_id="day30")
    report = review_markdown(review)
    for phrase in (
        "Sixteen participants had an event.",
        "day30",
        "trial-count",
        "revision_ledger.json",
        "The population is unclear.",
        "Name the population for each count.",
        "Table 1, population row",
        "100 randomized",
        "Supplement unavailable.",
    ):
        assert phrase in report
    assert report.count("The counts differ.") == 1


def test_registered_review_rejects_tampering(tmp_path):
    repo, bundle, *_ = create_workspace(tmp_path, ROOT)
    review = model()
    del review["review_id"]
    review["bundle_sha256"] = content_hash(read_json(bundle))
    review["review_id"] = identity("appraisal", review)
    run = render_appraisal(repo, bundle, review)
    assert load_review_snapshot(repo, run) == review
    path = run / "processed/appraisal/revision_ledger.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        load_review_snapshot(repo, run)


def test_refuse_ledger_that_cannot_be_reopened(tmp_path, monkeypatch):
    from research_project.medical_review import appraisal_report

    repo, bundle, *_ = create_workspace(tmp_path, ROOT)
    review = model()
    review.pop("review_id")
    review["bundle_sha256"] = content_hash(read_json(bundle))
    review["review_id"] = identity("appraisal", review)
    monkeypatch.setattr(appraisal_report, "MAX_JSON_BYTES", 400, raising=False)
    with pytest.raises(ValueError, match="size limit"):
        render_appraisal(repo, bundle, review)
