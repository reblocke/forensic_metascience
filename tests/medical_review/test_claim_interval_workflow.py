"""Synthetic source-to-dossier tests for the whole-interval interpretation check."""
import pytest
from support.codex_fixtures import execute_fixture
from support.medical_review_fixtures import write_json

from research_project.medical_review.audit import load_dossier, verify_review
from research_project.medical_review.codex_recovery import import_codex
from research_project.medical_review.importer import import_reviewer
from research_project.medical_review.records import read_json


def test_empty_new_generation_replays_without_new_coverage(workspace, monkeypatch):
    repo, _, _, _, upstream = workspace
    envelope = {
        "schema_version": "medical_codex_generation_v2",
        "review": {**upstream, "findings": []},
        "associations": [],
        "claim_intervals": [],
    }
    run, *_ = execute_fixture(workspace, monkeypatch, envelope=envelope)
    assert read_json(run / "run_manifest.json")["status"] == "completed"
    recovered = import_codex(repo, run)
    for source in (run, recovered):
        dossier = load_dossier(repo, source)
        assert dossier["claim_interval_results"] == []
        assert dossier["proposals"] == []
        assert all(c["assessment"] != "no_issue_identified" for c in dossier["coverage"])


def test_offline_claim_inputs_require_v2_and_leave_parent_unchanged(workspace):
    repo, bundle_path, incoming, *_ = workspace
    original = import_reviewer(repo, bundle_path, incoming)
    before = (original / "run_manifest.json").read_bytes()
    data = {"schema_version": "medical_verification_input_v1", "counterevidence": [],
            "numeric_requests": [], "claim_intervals": []}
    path = write_json(bundle_path.with_name("verify.json"), data)
    with pytest.raises(ValueError):
        verify_review(repo, original, path)
    write_json(path, {**data, "schema_version": "medical_verification_input_v2"})
    checked = verify_review(repo, original, path)
    assert load_dossier(repo, checked)["claim_interval_results"] == []
    assert (original / "run_manifest.json").read_bytes() == before


def test_generated_mismatch_and_saved_recovery_reference_same_immutable_input(workspace, monkeypatch):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.codex_fixtures import prepared_fixture

    req = attach_claim_fixture(workspace)
    _, _, _, envelope, _, packet = prepared_fixture(workspace, monkeypatch)
    req["finding_id"] = envelope["associations"][0]["finding_id"]
    envelope["associations"][0]["check_ids"] = ["inference.effects", "inference.claim_interval"]
    envelope["review"]["findings"][0]["claim_text"] = req["claim"]
    for ref in (req["claim_source"], req["interval"]["source"], req["region"]["source"]):
        unit, = [u for s in packet["sources"] for u in s["units"] if ref["quote"] in u["quote"]]
        ref["evidence_id"] = unit["evidence_id"]
    envelope.update(schema_version="medical_codex_generation_v2", claim_intervals=[req])
    run, *_ = execute_fixture(workspace, monkeypatch, envelope=envelope)
    repo = workspace[0]
    original = load_dossier(repo, run)
    recovered = load_dossier(repo, import_codex(repo, run))
    for d in (original, recovered):
        result, = d["claim_interval_results"]
        proposal, = d["proposals"]
        assert result["request"] == req and result["classification"] == "not_established"
        assert result["proposal_ids"] == [proposal["proposal_id"]]
        assert result["input_verification"] == "proposed_transcription"
    assert original["claim_interval_results"] == recovered["claim_interval_results"]


def test_offline_source_bound_orphan_and_duplicate_reference(workspace):
    from support.claim_interval_fixtures import attach_claim_fixture

    req = attach_claim_fixture(workspace)
    repo, bundle_path, incoming, *_ = workspace
    original = import_reviewer(repo, bundle_path, incoming)
    path = write_json(bundle_path.with_name("verify.json"), {
        "schema_version": "medical_verification_input_v2", "counterevidence": [],
        "numeric_requests": [], "claim_intervals": [req],
    })
    first = verify_review(repo, original, path)
    d = load_dossier(repo, first)
    result, = d["claim_interval_results"]
    concern, = [p for p in d["proposals"] if p["origin"]["type"] == "claim_interval_verification"]
    assert concern["proposed_severity"] is None and concern["original"] == req
    assert result["classification"] == "not_established" and result["proposal_ids"] == [concern["proposal_id"]]
    assert all(c["assessment"] != "no_issue_identified" for c in d["coverage"])
    assert load_dossier(repo, verify_review(repo, first, path))["claim_interval_results"] == [result]
