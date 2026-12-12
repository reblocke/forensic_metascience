"""Drive the same review over identical manuscript bytes with two levels of evidence."""

import os
import shutil

import pytest
from pypdf import PdfReader

from research_project.medical_review.appraisal_cli import appraise
from research_project.medical_review.appraisal_example import stage_example
from research_project.medical_review.appraisal_report import load_review_snapshot
from research_project.medical_review.appraisal_revision import compare_appraisals


def review(repo, *, supporting, corrected=False, **options):
    bundle, extract = stage_example(repo, supporting=supporting, corrected=corrected)
    run = appraise(repo, bundle, extraction=extract, **options)
    return run, load_review_snapshot(repo, run)


def denominator(model):
    matches = [
        r
        for r in model["issues"]
        if r["domain"] == "data_fidelity" and "abstract" in r["subject_key"]
    ]
    assert len(matches) == 1
    return matches[0]


def test_same_manuscript_expanded_sources_and_repaired_revision(workspace):
    repo = workspace[0]
    _, paper = review(repo, supporting=False)
    _, expanded = review(repo, supporting=True)
    _, repaired = review(repo, supporting=True, corrected=True)
    a, b, c = map(denominator, [paper, expanded, repaired])
    assert paper["sources"][0]["sha256"] == expanded["sources"][0]["sha256"]
    assert a["issue_id"] == b["issue_id"] == c["issue_id"]
    assert (a["state"], b["state"], c["state"]) == ("discrepant", "discrepant", "supported")
    refs = {e["evidence_id"]: (e["source_id"], e["locator"]) for e in expanded["evidence"]}
    assert {refs[i][0] for i in b["evidence_ids"]} >= {"manuscript", "output"}
    decision = {
        "previous_review_id": expanded["review_id"],
        "current_review_id": repaired["review_id"],
        "decisions": [
            {
                "previous_issue_id": b["issue_id"],
                "current_issue_id": c["issue_id"],
                "decision": "resolved",
                "reviewer": "synthetic test fixture",
                "rationale": "The corrected abstract matches the table and output.",
                "evidence_ids": c["evidence_ids"],
            }
        ],
    }
    comparison = compare_appraisals(expanded, repaired, decision)
    assert any(
        r["status"] == "resolved" and r["previous_issue_id"] == b["issue_id"]
        for r in comparison["changes"]
    )
    assert any(r["key"] == "events-recorded" for r in expanded["claims"])
    assert expanded["coverage_summary"].get("unassessed", 0) > 0
    assert all(not m["model_calls"] for m in (paper, expanded, repaired))


@pytest.mark.report_integration
def test_unified_review_renders_source_locations_html_pdf(workspace, preserve_synthetic_artifact):
    if not shutil.which("quarto"):
        if os.getenv("FORENSICS_REQUIRE_REPORT_INTEGRATION") == "1":
            pytest.fail("Quarto required for integrated appraisal.")
        pytest.skip("Quarto unavailable.")
    run, model = review(workspace[0], supporting=True, html=True, pdf=True)
    output = run / "reports/appraisal"
    assert denominator(model)["state"] == "discrepant"
    html = (output / "review.html").read_text()
    text = " ".join((p.extract_text() or "") for p in PdfReader(output / "review.pdf").pages)
    for label in ("Material scientific concerns", "line=2", "100", "120"):
        assert label in html and label in text
    for ext in ("md", "html", "pdf"):
        preserve_synthetic_artifact("manuscript-appraisal." + ext, output / ("review." + ext))
    preserve_synthetic_artifact(
        "manuscript-revision-ledger.json", run / "processed/appraisal/revision_ledger.json"
    )
