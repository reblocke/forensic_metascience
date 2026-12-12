"""Synthetic controls for shared intake, provenance and scope."""

import copy

import pytest
from support.appraisal_evidence_fixtures import appraisal_trial

from research_project.medical_review.appraisal_evidence import build_appraisal_evidence
from research_project.medical_review.appraisal_routing import build_appraisal_plan
from research_project.medical_review.records import content_hash, read_json


def setup(workspace, *, manuscript_only=False):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace, manuscript_only=manuscript_only)
    bundle, extraction = read_json(bp), read_json(ep)
    plan = build_appraisal_plan(repo, bundle)
    return repo, bundle, extraction, plan


def test_scoped_stable_ledgers(workspace):
    repo, b, x, p = setup(workspace)
    a = build_appraisal_evidence(repo, b, x, plan=p)
    assert build_appraisal_evidence(repo, b, x, plan=p) == a
    assert a["bundle_sha256"] == content_hash(b) and a["plan_sha256"] == content_hash(p)
    assert len({row["evidence_id"] for row in a["evidence"]}) == len(a["evidence"])
    assert [row["point_estimate"] for row in a["results"]] == ["-2.0", "+1.0", "-1.0"]
    assert {row["result_id"] for row in a["results"][:2]} == set(a["claims"][0]["result_ids"])
    assert a["specification"][-1]["status"] == "conflict"
    assert a["claims"][0]["input_verification"] == "proposed"
    assert any(row["raw_value"] == "CI; not SD." for row in a["evidence"])
    assert any(row["availability"] == "referenced_but_missing" for row in a["coverage"])
    assert any("never execute" in row["raw_value"] for row in a["evidence"])


def test_manuscript_only_and_protocol(workspace):
    repo, b, x, p = setup(workspace, manuscript_only=True)
    assert len(build_appraisal_evidence(repo, b, x, plan=p)["results"]) == 2
    b["documents"][0]["role"] = "protocol"
    p = build_appraisal_plan(repo, b)
    a = build_appraisal_evidence(repo, b, {"schema_version": "appraisal_extraction_v1"}, plan=p)
    assert a["claims"] == a["results"] == []
    assert all("finding" not in row for row in a["coverage"])


@pytest.mark.parametrize(
    "problem",
    [
        "literal",
        "cross_endpoint",
        "wrong_plan",
        "input_role",
        "missing",
        "duplicate",
        "authority",
        "foreign_source",
        "stale",
    ],
)
def test_bad_records_refused(workspace, problem):
    repo, b, x, p = setup(workspace)
    if problem == "literal":
        x["claims"][0]["text"] = "All patients were cured."
    elif problem == "cross_endpoint":
        x["results"][0]["endpoint_id"] = "another"
    elif problem == "wrong_plan":
        p["bundle_sha256"] = "0" * 64
    elif problem == "input_role":
        x["sources"] = [b["appraisal_sources"]["documents"][0]]
    elif problem == "missing":
        x["results"][0]["references"] = [{"source_id": "sup", "locator": "line=1"}]
    elif problem == "duplicate":
        x["results"].append(copy.deepcopy(x["results"][0]))
    elif problem == "authority":
        x["results"][0]["input_verification"] = "source_verified"
    elif problem == "foreign_source":
        b["studies"].append({"study_id": "other"})
        b["reports"].append({"report_id": "other-report", "study_ids": ["other"]})
        b["documents"][0]["report_ids"] = ["other-report"]
        p = build_appraisal_plan(repo, b)
    elif problem == "stale":
        (repo / b["documents"][0]["path"]).write_text("Changed.")
    with pytest.raises(ValueError):
        build_appraisal_evidence(repo, b, x, plan=p)


def test_malicious_content_remains_local_and_budget_fails_closed(workspace):
    repo, b, x, p = setup(workspace)
    b["appraisal_sources"]["documents"][-1]["path"] = "docs/DECISIONS.md"
    p = build_appraisal_plan(repo, b)
    with pytest.raises(ValueError):
        build_appraisal_evidence(repo, b, x, plan=p)


def test_two_endpoint_report_scopes_and_tampered_plan(workspace):
    repo, b, x, _ = setup(workspace)
    r = {"report_id": "separate-report", "study_ids": ["synthetic"]}
    b["reports"].append(r)
    b["comparisons"][0]["report_ids"].append(r["report_id"])
    main_report = b["reports"][0]["report_id"]
    b["appraisal_scopes"][0]["report_ids"] = [main_report]
    b["appraisal_scopes"].append(
        {**b["appraisal_scopes"][0], "endpoint_id": "visits", "report_ids": [r["report_id"]]}
    )
    output = next(row for row in b["documents"] if row["source_id"] == "output")
    output["report_ids"] = [r["report_id"]]
    p = build_appraisal_plan(repo, b)
    with pytest.raises(ValueError, match="scope"):
        build_appraisal_evidence(repo, b, x, plan=p)
    p["scopes"][0]["report_ids"].append(r["report_id"])
    with pytest.raises(ValueError, match="reconstruction"):
        build_appraisal_evidence(repo, b, x, plan=p)


def test_mapping_review_is_explicit_and_exact(workspace):
    from research_project.medical_review.appraisal_evidence_review import review_mappings

    repo, b, x, p = setup(workspace)
    ledger = build_appraisal_evidence(repo, b, x, plan=p)
    record = ledger["results"][0]
    attestation = {
        "schema_version": "appraisal_mapping_review_v1",
        "ledger_id": ledger["ledger_id"],
        "human_identity": "Synthetic reviewer",
        "date": "2026-01-01T02:00:00+00:00",
        "source_bytes_reviewed": True,
        "source_semantics_reviewed": True,
        "records": [
            {
                "record_id": record["result_id"],
                "evidence_ids": record["evidence_ids"],
                "disposition": "source_verified",
                "rationale": "Checked the source and named analysis.",
            }
        ],
    }
    receipt = review_mappings(ledger, attestation)
    assert receipt["qualified_method_result"] is False
    assert record["input_verification"] == "proposed"
    attestation["records"][0]["evidence_ids"] = []
    with pytest.raises(ValueError):
        review_mappings(ledger, attestation)


def test_limits_refuse_overbudget_before_indexing(workspace, monkeypatch):
    from research_project.medical_review import appraisal_sources

    repo, b, x, p = setup(workspace)
    monkeypatch.setattr(appraisal_sources, "MAX_BYTES", 16)
    with pytest.raises(ValueError, match="budget"):
        build_appraisal_evidence(repo, b, x, plan=p)


def test_save_reload_render_and_changed_receipt(workspace):
    from research_project.medical_review.appraisal_evidence_review import save_appraisal_evidence

    repo = workspace[0]
    bp, ep = appraisal_trial(workspace)
    dest = save_appraisal_evidence(repo, bp, ep)
    assert save_appraisal_evidence(repo, bp, ep) == dest
    assert "Patients had fewer events" in (dest / "evidence.md").read_text()
    assert len(read_json(dest / "ledger.json")["results"]) == 3
    (dest / "evidence.md").write_text("Changed report")
    with pytest.raises(ValueError, match="changed"):
        save_appraisal_evidence(repo, bp, ep)


def test_existing_cli_imports_manuscript_with_and_without_analysis_outputs(workspace):
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    repo = workspace[0]
    (repo / "scripts").mkdir()
    script = Path(shutil.copy(root / "scripts/medical_review.py", repo / "scripts"))
    ids = []
    with_results = []
    for manuscript_only in (False, True):
        bp, ep = appraisal_trial(workspace, manuscript_only=manuscript_only)
        proc = subprocess.run(
            [
                sys.executable,
                str(script),
                "appraisal-evidence",
                "--bundle",
                str(bp),
                "--input",
                str(ep),
                "--offline",
            ],
            cwd=repo,
            env={**os.environ, "PYTHONPATH": str(root / "src")},
            check=True,
            capture_output=True,
            text=True,
        )
        folder = Path(proc.stdout.strip())
        ledger = read_json(folder / "ledger.json")
        ids.append(ledger["claims"][0]["claim_id"])
        with_results.append(len(ledger["results"]))
        assert (folder / "evidence.md").is_file()
    assert ids[0] == ids[1]
    assert with_results == [3, 2]


def test_unreadable_pdf_and_source_cannot_self_authorize(workspace):
    from hashlib import sha256

    from pypdf import PdfWriter

    from research_project.inspect_sr.records import source_version_id

    repo, b, x, _ = setup(workspace)
    template = b["documents"][0]
    path = (repo / template["path"]).with_name("scan.pdf")
    pdf = PdfWriter()
    pdf.add_blank_page(100, 100)
    pdf.write(path)
    digest = sha256(path.read_bytes()).hexdigest()
    b["documents"].append(
        {
            **template,
            "source_id": "scan",
            "source_version_id": source_version_id("scan", digest),
            "role": "supplement",
            "path": str(path.relative_to(repo)),
            "sha256": digest,
        }
    )
    plan = build_appraisal_plan(repo, b)
    a = build_appraisal_evidence(repo, b, x, plan=plan)
    scan = next(row for row in a["coverage"] if row["source_id"] == "scan")
    assert scan["status"] == "cannot_verify" and scan["unreadable_locators"] == ["page=1"]
    b["appraisal_sources"]["documents"][0]["permissions"] = {"local_processing": False}
    with pytest.raises(ValueError, match="permission"):
        build_appraisal_evidence(repo, b, x, plan=build_appraisal_plan(repo, b))


def test_plan_binds_authorized_additional_source_versions(workspace):
    from research_project.medical_review.appraisal_sources import load_appraisal_bundle

    repo, bp, _, _, _ = workspace
    bp, _ = appraisal_trial(workspace)
    bundle = load_appraisal_bundle(repo, bp)
    plan = build_appraisal_plan(repo, bundle)
    code = next(r for r in bundle["appraisal_sources"]["documents"] if r["role"] == "analysis_code")
    assert any(code["source_version_id"] in row["source_version_ids"] for row in plan["checks"])
    (repo / code["path"]).write_text("changed")
    with pytest.raises(ValueError, match="hash"):
        load_appraisal_bundle(repo, bp)


@pytest.mark.parametrize(
    ("value", "accepted"),
    [
        ("P < 0.019", True),
        ("<0.019", True),
        ("0.01", False),
        ("0.019", False),
        ("=0.019", False),
        ("P < 0.01", False),
        ("P < 0.0190", False),
    ],
)
def test_reported_p_value_requires_whole_source_notation(value, accepted):
    from research_project.medical_review.appraisal_evidence import _result

    row = {"analysis_id": "primary", "endpoint_id": "events", "p_value": value}
    evidence = [{"raw_value": "Adjusted effect −2.0. P < 0.019.", "locator": "line=1"}]
    if accepted:
        _result(row, evidence)
    else:
        with pytest.raises(ValueError, match="p-value"):
            _result(row, evidence)


def test_reported_unicode_minus_preserves_raw_text_and_parses_arithmetic():
    from decimal import Decimal

    from research_project.medical_review.appraisal_evidence import _result, appraisal_decimal

    row = {
        "analysis_id": "primary",
        "endpoint_id": "events",
        "point_estimate": "−2.0",
        "lower": "−2e−3",
    }
    refs = [{"raw_value": "Adjusted effect −2.0. Lower bound −2e−3.", "locator": "line=1"}]
    _result(row, refs)
    assert row["point_estimate"] == "−2.0"
    assert appraisal_decimal(row["point_estimate"]) == Decimal("-2.0")
    assert appraisal_decimal(row["lower"]) == Decimal("-0.002")
    for fabricated in ("2.0", "-2.0"):
        with pytest.raises(ValueError):
            _result({**row, "point_estimate": fabricated}, refs)


def test_docx_footnote_anchors_and_incomplete_visual_coverage(workspace):
    from hashlib import sha256
    from zipfile import ZipFile

    from research_project.inspect_sr.records import source_version_id

    repo, bundle, extraction, _ = setup(workspace)
    original = bundle["documents"][0]
    path = (repo / original["path"]).with_name("footnoted.docx")
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with ZipFile(path, "w") as pkg:
        pkg.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{ns}"><w:body><w:p><w:r><w:t>Results</w:t>'
            '<w:footnoteReference w:id="4"/></w:r></w:p></w:body></w:document>',
        )
        pkg.writestr(
            "word/footnotes.xml",
            f'<w:footnotes xmlns:w="{ns}"><w:footnote w:id="4"><w:p>'
            "<w:r><w:t>Hospitalizations include readmissions.</w:t></w:r></w:p>"
            "</w:footnote></w:footnotes>",
        )
    digest = sha256(path.read_bytes()).hexdigest()
    bundle["documents"].append(
        {
            **original,
            "source_id": "word",
            "source_version_id": source_version_id("word", digest),
            "role": "supplement",
            "path": str(path.relative_to(repo)),
            "sha256": digest,
        }
    )
    ledger = build_appraisal_evidence(
        repo, bundle, extraction, plan=build_appraisal_plan(repo, bundle)
    )
    note = next(
        e for e in ledger["evidence"] if e["raw_value"] == "Hospitalizations include readmissions."
    )
    assert note["locator"] == "footnote=4:paragraph=1"
    coverage = next(c for c in ledger["coverage"] if c["source_id"] == "word")
    assert coverage["status"] == "partial" and "layout" in coverage["limitation"]


@pytest.mark.parametrize(
    ("threshold", "source", "accepted"),
    [
        ("999 percentage points", "Patients had fewer events by day 30.", False),
        ("3 percentage points", "The estimated difference was 3 percentage points.", False),
        ("3 percentage points", "Clinical threshold 30 percentage points.", False),
        (
            "3 percentage points",
            "The threshold was 6 percentage points and observed effect 3 percentage points.",
            False,
        ),
        ("3 percentage points", "The clinical threshold was 3 percent.", False),
        (
            "3 percentage points",
            "The prespecified clinical threshold was 3 percentage points.",
            True,
        ),
        ("3", "The prespecified clinical threshold was 3 percentage points.", True),
    ],
)
def test_threshold_needs_its_own_magnitude_scale_and_justification(
    workspace, threshold, source, accepted
):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id

    repo, b, x, _ = setup(workspace)
    doc = next(d for d in b["documents"] if d["source_id"] == "sap")
    path = repo / doc["path"]
    old = doc["source_version_id"]
    path.write_text(path.read_text() + source + "\n")
    doc["sha256"] = sha256(path.read_bytes()).hexdigest()
    doc["source_version_id"] = source_version_id("sap", doc["sha256"])
    for d in b["appraisal_sources"]["documents"]:
        if d.get("supersedes_source_version_id") == old:
            d["supersedes_source_version_id"] = doc["source_version_id"]
    x["claims"][0].update(
        threshold=threshold,
        threshold_references=[{"source_id": "sap", "locator": "line=2"}],
        threshold_rationale="Proposed interpretation benchmark.",
    )
    plan = build_appraisal_plan(repo, b)
    if accepted:
        ledger = build_appraisal_evidence(repo, b, x, plan=plan)
        assert ledger["claims"][0]["threshold_justification"] == "requires_independent_review"
    else:
        with pytest.raises(ValueError, match="threshold"):
            build_appraisal_evidence(repo, b, x, plan=plan)


def test_threshold_and_result_can_have_separate_statements_at_one_locator(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id

    repo, b, x, _ = setup(workspace)
    doc = next(d for d in b["documents"] if d["source_id"] == "ms")
    path = repo / doc["path"]
    path.write_text(
        path.read_text() + "Estimated effect -2.0 percentage points. "
        "The prespecified clinical threshold was 5 percentage points.\n"
    )
    doc["sha256"] = sha256(path.read_bytes()).hexdigest()
    doc["source_version_id"] = source_version_id(doc["source_id"], doc["sha256"])
    shared = [{"source_id": "ms", "locator": "line=4"}]
    x["results"][0]["references"] = shared
    x["claims"][0].update(
        threshold="5 percentage points",
        threshold_references=shared,
        threshold_rationale="Proposed clinical threshold from the report.",
    )
    p = build_appraisal_plan(repo, b)
    assert (
        build_appraisal_evidence(repo, b, x, plan=p)["claims"][0]["threshold_justification"]
        == "requires_independent_review"
    )
    x["claims"][0]["threshold"] = "-2.0 percentage points"
    with pytest.raises(ValueError, match="threshold"):
        build_appraisal_evidence(repo, b, x, plan=p)
