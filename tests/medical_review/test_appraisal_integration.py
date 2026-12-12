"""Drive the same review over identical manuscript bytes with two levels of evidence."""

import os
import shutil

import pytest
from pypdf import PdfReader

from research_project.medical_review.appraisal_cli import appraise
from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
from research_project.medical_review.appraisal_example import stage_example
from research_project.medical_review.appraisal_report import load_review_snapshot
from research_project.medical_review.appraisal_revision import compare_appraisals
from research_project.medical_review.records import write_json


def review(repo, *, supporting, corrected=False, **options):
    bundle, extract = stage_example(repo, supporting=supporting, corrected=corrected)
    if corrected:
        # Only the synthetic regression supplies a simulated independent source review.
        _, _, ledger = load_appraisal_evidence(repo, bundle, extract)
        records = [
            {
                "record_id": r["result_id"],
                "evidence_ids": r["evidence_ids"],
                "disposition": "source_verified",
                "rationale": "Matched the fictional example's counts and population.",
            }
            for r in ledger["results"]
        ]
        decisions = {
            "schema_version": "appraisal_mapping_review_v1",
            "ledger_id": ledger["ledger_id"],
            "source_bytes_reviewed": True,
            "source_semantics_reviewed": True,
            "records": records,
            "date": "2026-12-11T12:00:00Z",
            "human_identity": "synthetic test fixture",
        }
        path = extract.parent / "simulated-assessment.json"
        write_json(
            path,
            {
                "schema_version": "appraisal_review_inputs_v1",
                "ledger_id": ledger["ledger_id"],
                "fidelity": {"mapping_review": decisions},
            },
        )
        options["assessments"] = path
    run = appraise(repo, bundle, extraction=extract, **options)
    return run, load_review_snapshot(repo, run)


def denominator(model):
    evidence = {e["evidence_id"]: (e["source_id"], e["locator"]) for e in model["evidence"]}
    matches = [
        r
        for r in model["issues"]
        if r["check_id"] == "core.source_consistency"
        and {("manuscript", "line=2"), ("manuscript", "line=3")}
        <= {evidence[e] for e in r["evidence_ids"]}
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


def test_source_inspection_can_establish_reporting_omission_without_a_quote(workspace):
    from research_project.medical_review.appraisal_design import assess_loaded_design
    from research_project.medical_review.appraisal_workflow import assemble_appraisal

    repo = workspace[0]
    bundle_path, extraction = stage_example(repo, supporting=False, corrected=False)
    bundle, plan, ledger = load_appraisal_evidence(repo, bundle_path, extraction)
    scope = bundle["appraisal_scopes"][0]
    reading = {
        **{k: scope[k] for k in ("study_id", "comparison_id", "endpoint_id")},
        "pack": "consort_2025",
        "item_id": "2",
        "status": "not_found",
        "rationale": "No trial registration information was found in the inspected manuscript.",
        "inspected_source_version_ids": [ledger["sources"][0]["source_version_id"]],
        "evidence_ids": [],
    }
    design = assess_loaded_design(repo, bundle, plan, ledger, inputs={"reporting": [reading]})
    review = assemble_appraisal(bundle, plan, ledger, {"design": design})
    finding = next(i for i in review["issues"] if i["subject_key"] == "consort_2025.2")
    assert finding["inspected_source_version_ids"] == reading["inspected_source_version_ids"]
    assert finding["state"] == "reporting_gap"


@pytest.mark.report_integration
def test_physical_pdf_source_page_in_rendered_reports(workspace):
    from hashlib import sha256
    from pathlib import Path
    from urllib.parse import quote

    from pypdf import PdfWriter
    from test_appraisal_report import model

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_report import render_appraisal
    from research_project.medical_review.records import content_hash, identity, read_json

    if not shutil.which("quarto"):
        if os.environ.get("FORENSICS_REQUIRE_REPORT_INTEGRATION") == "1":
            pytest.fail("Quarto required for PDF source-page navigation.")
        pytest.skip("Quarto unavailable.")

    repo, bundle_path, *_ = workspace
    bundle = read_json(bundle_path)
    source = bundle["documents"][0]
    paper = (repo / source["path"]).with_name("Trial paper.pdf")
    writer = PdfWriter()
    for _ in range(37):
        writer.add_blank_page(width=100, height=100)
    writer.write(paper)
    digest = sha256(paper.read_bytes()).hexdigest()
    version = source_version_id(source["source_id"], digest)
    source.update(path=str(paper.relative_to(repo)), sha256=digest, source_version_id=version)
    bundle["evidence"] = []
    bundle_path = bundle_path.with_name("pdf-bundle.json")
    write_json(bundle_path, bundle)
    review = model()
    del review["review_id"]
    review.update(bundle_sha256=content_hash(bundle), sources=[source])
    review["evidence"][0].update(
        source_id=source["source_id"], source_version_id=version, locator="page=37"
    )
    review["review_id"] = identity("appraisal", review)
    run = render_appraisal(repo, bundle_path, review, html=True, pdf=True)
    directory = run / "reports/appraisal"
    relpath = os.path.relpath(paper, directory)
    assert f'href="{quote(relpath)}#page=37"' in (directory / "review.html").read_text()
    actions = [
        annotation.get_object().get("/A", {})
        for page in PdfReader(directory / "review.pdf").pages
        for annotation in page.get("/Annots", [])
    ]
    (source_action,) = (a for a in actions if a.get("/S") == "/GoToR")
    assert Path(directory, source_action["/F"]).resolve() == paper
    assert source_action["/D"] == [36, "/Fit"]
