"""Synthetic design, official checklist and source-chronology controls."""

import copy
from pathlib import Path

import pytest
from support.appraisal_evidence_fixtures import appraisal_trial

from research_project.medical_review.appraisal_evidence import build_appraisal_evidence
from research_project.medical_review.appraisal_routing import build_appraisal_plan
from research_project.medical_review.records import read_json

SCOPE = {"study_id": "synthetic", "comparison_id": "trial", "endpoint_id": "events"}


def setup(workspace, *, stage="results", design="randomized", chronology=False):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace)
    b, extraction = read_json(bp), read_json(ep)
    b["appraisal_scopes"][0].update(design=design, stage=stage)

    def spec(field, value, source, loc="line=1"):
        return {
            **SCOPE,
            "field": field,
            "status": "verbatim",
            "value": value,
            "references": [{"source_id": source, "locator": loc}],
        }

    extraction["specification"] = [
        spec("outcome_definition", "events by day 28", "sap"),
        spec("outcome_definition", "events by day 30", "amend"),
        spec("outcome_definition", "events by day 30", "ms", "line=2"),
    ]
    if chronology:
        for d in b["appraisal_sources"]["documents"]:
            if d["source_id"] == "amend":
                d.update(date="2025-01-02", date_precision="day")
    p = build_appraisal_plan(repo, b, module="design_reporting")
    return repo, b, p, build_appraisal_evidence(repo, b, extraction, plan=p)


def test_authoritative_items_and_hash_drift(workspace):
    from research_project.medical_review.appraisal_guidance import load_guidance

    repo = workspace[0]
    packs = load_guidance(repo)
    assert len(packs["consort_2025"]["items"]) == 42
    assert len(packs["spirit_2025"]["items"]) == 53
    assert packs["consort_2025"]["items"]["1a"]["wording"] == "Identification as a randomised trial"
    assert packs["spirit_2025"]["items"]["2"]["wording"] == "Version date and identifier"
    pack = packs["consort_2025"]
    assert pack["items"]["1a"]["locator"].startswith("tbl1/")
    (repo / pack["path"]).write_bytes(b"other source")
    with pytest.raises(ValueError, match="hash"):
        load_guidance(repo)


@pytest.mark.parametrize("stage,family", [("protocol", "spirit_2025"), ("results", "consort_2025")])
def test_reporting_stage_missing_supplement_and_historical_guidance(workspace, stage, family):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, p, ledger = setup(workspace, stage=stage)
    report = b["reports"][0]["report_id"]
    ms = next(s for s in ledger["sources"] if s["source_id"] == "ms")
    evidence = next(e["evidence_id"] for e in ledger["evidence"] if e["source_id"] == "ms")
    inputs = {
        "publication_dates": {report: "2024-04-01"},
        "reporting": [
            {
                **SCOPE,
                "pack": family,
                "item_id": "1a",
                "status": "not_found",
                "evidence_ids": [],
                "inspected_source_version_ids": [ms["source_version_id"]],
                "rationale": "Reviewed the title.",
            }
        ],
    }
    result = assess_design(repo, b, p, ledger, inputs=inputs)
    first = next(r for r in result["reporting_checklist"] if r["item_id"] == "1a")
    assert {r["pack"] for r in result["reporting_checklist"]} == {family}
    assert first["status"] == "unverifiable" and first["source_gaps"]
    assert first["edition_applicability"] == "later_guidance"
    inputs["reporting"][0].update(status="partial", evidence_ids=[evidence])
    assert (
        assess_design(repo, b, p, ledger, inputs=inputs)["reporting_checklist"][0]["status"]
        == "partial"
    )
    inputs["reporting"][0]["pack"] = "consort_2025" if stage == "protocol" else "spirit_2025"
    with pytest.raises(ValueError, match="stage|scope|applicable"):
        assess_design(repo, b, p, ledger, inputs=inputs)


def test_chronology_retains_old_plan_and_separate_adoption(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, p, ledger = setup(workspace, chronology=True)
    result = assess_design(repo, b, p, ledger)
    row = next(r for r in result["chronology"] if r["field"] == "outcome_definition")
    assert row["status"] == "amendment_timing_unverified"
    assert {r["value"] for r in row["planned"]} == {"events by day 28", "events by day 30"}
    assert {r["value"] for r in row["actual"]} == {"events by day 30"}
    assert row["governance"]["ethics_approval"]["status"] == "unknown"
    assert all(x["evidence_ids"] for x in row["planned"] + row["actual"])
    assert not result["official_risk_of_bias_judgment"]


def test_quasi_random_assignment_is_distinct_from_checklist(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, p, ledger = setup(workspace, design="quasi_randomized")
    ev = next(e["evidence_id"] for e in ledger["evidence"] if e["source_id"] == "ms")
    signal = {
        **SCOPE,
        "signal": "predictable_allocation",
        "evidence_ids": [ev],
        "rationale": "Synthetic operator suspects that the next assignment was predictable.",
    }
    inputs = {"signals": [signal]}
    result = assess_design(repo, b, p, ledger, inputs=inputs)
    assert not result["reporting_checklist"]
    item = next(o for o in result["observations"] if o["subject_key"] == "predictable_allocation")
    assert item["check_id"] == "trial.assignment" and item["state"] == "uncertain"
    signal["evidence_ids"] = ["wrong"]
    with pytest.raises(ValueError, match="evidence"):
        assess_design(repo, b, p, ledger, inputs=inputs)
    tamper = copy.deepcopy(ledger)
    tamper["sources"].clear()
    with pytest.raises(ValueError, match="ledger"):
        assess_design(repo, b, p, tamper)


def test_expired_approval_and_unavailable_extensions(workspace, monkeypatch):
    import hashlib
    import json

    from research_project.medical_review import appraisal_guidance

    repo = workspace[0]
    path = repo / appraisal_guidance.REGISTRY
    registry = read_json(path)
    assert "ICH E9(R1)" in registry["unavailable"]
    registry["packs"][0]["valid_until"] = "2025-12-31"
    path.write_text(json.dumps(registry))
    monkeypatch.setattr(
        appraisal_guidance, "REGISTRY_SHA256", hashlib.sha256(path.read_bytes()).hexdigest()
    )
    with pytest.raises(ValueError, match="expired"):
        appraisal_guidance.load_guidance(repo, as_of="2026-01-01")


def replace_source(repo, bundle, source_id, text):
    """Replace a synthetic fixture before creating a plan or ledger; retain version lineage."""
    import hashlib

    from research_project.inspect_sr.records import source_version_id

    docs = bundle["documents"] + bundle["appraisal_sources"]["documents"]
    d = next(d for d in docs if d["source_id"] == source_id)
    path = repo / d["path"]
    path.write_text(text)
    previous = d["source_version_id"]
    d["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    d["source_version_id"] = source_version_id(source_id, d["sha256"])
    for child in docs:
        if child.get("supersedes_source_version_id") == previous:
            child["supersedes_source_version_id"] = d["source_version_id"]
    return d


def test_prospective_change_and_competing_registry_versions(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, _, first = setup(workspace, chronology=True)
    amend = replace_source(
        repo,
        b,
        "amend",
        "Primary endpoint: events by day 30.\n"
        "The steering committee adopted this change before any investigator saw outcomes.\n",
    )
    x = {"schema_version": "appraisal_extraction_v1", "specification": []}
    for old in first["specification"]:
        e = next(e for e in first["evidence"] if e["evidence_id"] == old["evidence_ids"][0])
        x["specification"].append(
            {
                **SCOPE,
                "field": old["field"],
                "value": old["value"],
                "status": "verbatim",
                "references": [{"source_id": e["source_id"], "locator": e["locator"]}],
            }
        )
    p = build_appraisal_plan(repo, b, module="design_reporting")
    ledger = build_appraisal_evidence(repo, b, x, plan=p)
    passage = next(
        e for e in ledger["evidence"] if e["source_id"] == "amend" and e["locator"] == "line=2"
    )
    common = {
        **SCOPE,
        "field": "outcome_definition",
        "plan_source_version_id": amend["source_version_id"],
        "evidence_ids": [passage["evidence_id"]],
    }
    facts = {
        "change_events": [
            {**common, "dimension": "scientific_adoption", "status": "adopted"},
            {**common, "dimension": "outcome_access_timing", "status": "before_access"},
        ]
    }
    chrono = assess_design(repo, b, p, ledger, inputs=facts)["chronology"]
    assert chrono[0]["status"] == "documented_prospective_amendment"
    assert chrono[0]["governance"]["ethics_approval"]["status"] == "unknown"
    # A newer date alone cannot supersede the competing registration history.
    del amend["supersedes_source_version_id"]
    b["documents"][1]["date_precision"] = "unknown"
    next(d for d in b["documents"] if d["source_id"] == "sap")["role"] = "registry_history"
    amend["role"] = "registry_snapshot"
    p = build_appraisal_plan(repo, b, module="design_reporting")
    ledger = build_appraisal_evidence(repo, b, x, plan=p)
    assert assess_design(repo, b, p, ledger)["chronology"][0]["status"] == "competing_source_values"


def test_endpoint_and_comparison_reconciliation_stays_scoped(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, _, _ = setup(workspace)
    for cmp_id, end in [("trial", "safety"), ("other", "events")]:
        if cmp_id == "other":
            b["comparisons"].append({**b["comparisons"][0], "comparison_id": cmp_id})
        b["appraisal_scopes"].append(
            {**b["appraisal_scopes"][0], "comparison_id": cmp_id, "endpoint_id": end}
        )
    specs = []
    for cmp_id, end, src, loc, val in [
        ("trial", "safety", "sap", "line=1", "28"),
        ("trial", "safety", "ms", "line=2", "30"),
        ("other", "events", "ms", "line=2", "30"),
    ]:
        specs.append(
            {
                **SCOPE,
                "comparison_id": cmp_id,
                "endpoint_id": end,
                "field": "outcome_definition",
                "status": "verbatim",
                "value": val,
                "references": [{"source_id": src, "locator": loc}],
            }
        )
    p = build_appraisal_plan(repo, b, module="design_reporting")
    ledger = build_appraisal_evidence(
        repo, b, {"schema_version": "appraisal_extraction_v1", "specification": specs}, plan=p
    )
    rows = assess_design(repo, b, p, ledger)["chronology"]
    assert {(r["comparison_id"], r["endpoint_id"], r["status"]) for r in rows} == {
        ("trial", "safety", "different_reported_values"),
        ("other", "events", "unverifiable"),
    }


def test_documented_assignment_does_not_clear_predictability(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, b, _, _ = setup(workspace)
    fixture = Path(__file__).resolve().parents[1] / "support/appraisal_design_trial.txt"
    passages = dict(line.split("|", 1) for line in fixture.read_text().splitlines())
    doc = replace_source(repo, b, "ms", "\n".join(passages.values()) + "\n")
    locator = f"line={list(passages).index('17a') + 1}"
    x = {
        "schema_version": "appraisal_extraction_v1",
        "specification": [
            {
                **SCOPE,
                "field": "assignment",
                "status": "verbatim",
                "value": "medical record number parity",
                "references": [{"source_id": "ms", "locator": locator}],
            }
        ],
    }
    p = build_appraisal_plan(repo, b, module="design_reporting")
    ledger = build_appraisal_evidence(repo, b, x, plan=p)
    eids = {e["locator"]: e["evidence_id"] for e in ledger["evidence"] if e["source_id"] == "ms"}
    readings = [
        {
            **SCOPE,
            "pack": "consort_2025",
            "item_id": item,
            "status": "reported",
            "rationale": "Synthetic item-level mapping to the identified trial passage.",
            "inspected_source_version_ids": [doc["source_version_id"]],
            "evidence_ids": [eids[f"line={i}"]],
        }
        for i, item in enumerate(passages, 1)
    ]
    result = assess_design(repo, b, p, ledger, inputs={"reporting": readings})
    assert len(result["reporting_checklist"]) == 42
    assert all(r["status"] == "reported" for r in result["reporting_checklist"])
    assert [r["subject_key"] for r in result["observations"]] == ["predictable_allocation"]


def test_absence_in_supplement_alone_cannot_establish_missing_report_item(workspace):
    from research_project.medical_review.appraisal_design import assess_design

    repo, bundle, _, _ = setup(workspace)
    bundle["documents"] = [d for d in bundle["documents"] if d["source_id"] != "sup"]
    manuscript = next(d for d in bundle["documents"] if d["source_id"] == "ms")
    manuscript["role"] = "supplement"
    plan = build_appraisal_plan(repo, bundle, module="design_reporting")
    ledger = build_appraisal_evidence(
        repo, bundle, {"schema_version": "appraisal_extraction_v1"}, plan=plan
    )
    assessment = {
        **SCOPE,
        "pack": "consort_2025",
        "item_id": "1a",
        "status": "not_found",
        "evidence_ids": [],
        "inspected_source_version_ids": [manuscript["source_version_id"]],
        "rationale": "Only the supplement could be reviewed.",
    }
    checklist = assess_design(repo, bundle, plan, ledger, inputs={"reporting": [assessment]})[
        "reporting_checklist"
    ]
    assert (
        checklist[0]["status"] == "unverifiable"
        and "primary_document_not_supplied" in checklist[0]["source_gaps"]
    )


def test_word_footnote_supports_reporting_with_unverified_visual_coverage(workspace):
    from hashlib import sha256
    from zipfile import ZipFile

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_design import assess_loaded_design

    repo, b, _, _ = setup(workspace)
    # Supply only the Word report, so no missing companion document can mask a coverage error.
    doc = next(r for r in b["documents"] if r["source_id"] == "ms")
    b["documents"] = [doc]
    b["appraisal_sources"]["documents"] = []
    path = (repo / doc["path"]).with_suffix(".docx")
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            f'<w:document xmlns:w="{ns}"><w:body><w:p>'
            "<w:r><w:t>Enrollment followed the allocation procedure in note four.</w:t></w:r>"
            '<w:r><w:footnoteReference w:id="4"/></w:r></w:p></w:body></w:document>',
        )
        archive.writestr(
            "word/footnotes.xml",
            f'<w:footnotes xmlns:w="{ns}"><w:footnote w:id="4">'
            "<w:p><w:r><w:t>Central allocation was concealed until the patient was enrolled.</w:t>"
            "</w:r></w:p></w:footnote></w:footnotes>",
        )
    digest = sha256(path.read_bytes()).hexdigest()
    version = source_version_id("ms", digest)
    doc.update(path=str(path.relative_to(repo)), sha256=digest, source_version_id=version)
    plan = build_appraisal_plan(repo, b, module="design_reporting")
    ledger = build_appraisal_evidence(
        repo, b, {"schema_version": "appraisal_extraction_v1"}, plan=plan
    )
    footnote = next(e for e in ledger["evidence"] if e["locator"] == "footnote=4:paragraph=1")
    common = {**SCOPE, "pack": "consort_2025", "inspected_source_version_ids": [version]}
    result = assess_loaded_design(
        repo,
        b,
        plan,
        ledger,
        inputs={
            "reporting": [
                {
                    **common,
                    "item_id": "18",
                    "status": "reported",
                    "evidence_ids": [footnote["evidence_id"]],
                    "rationale": "Note four states when the team learned the assignment.",
                },
                {
                    **common,
                    "item_id": "22a",
                    "status": "not_found",
                    "evidence_ids": [],
                    "rationale": "The indexed text contains no participant flow diagram.",
                },
            ]
        },
    )
    by_id = {row["item_id"]: row for row in result["reporting_checklist"]}
    assert by_id["18"]["status"] == "reported"
    assert by_id["18"]["evidence_ids"] == [footnote["evidence_id"]]
    assert by_id["22a"]["status"] == "unverifiable"
    assert by_id["22a"]["source_gaps"] == ["ms"]
    assert not any(r["subject_key"] == "consort_2025.22a" for r in result["observations"])
