"""Synthetic source-to-dossier tests for the whole-interval interpretation check."""

import pytest
from support.codex_fixtures import execute_fixture
from support.medical_review_fixtures import write_json

from research_project.medical_review.audit import load_dossier, verify_review
from research_project.medical_review.codex_recovery import import_codex
from research_project.medical_review.importer import import_reviewer
from research_project.medical_review.records import read_json


@pytest.mark.parametrize("reviewed", [False, True])
def test_interval_claim_requires_reviewed_shared_report_mapping(reviewed):
    from support.claim_interval_fixtures import claim_fixture

    from research_project.medical_review.claim_interval import assess_claim

    request, bundle, plan = claim_fixture()
    bundle["studies"].append({"study_id": "second"})
    bundle["reports"].append(
        {"report_id": "shared", "study_ids": ["synthetic", "second"], "mapping_reviewed": reviewed}
    )
    bundle["documents"][0]["report_ids"].append("shared")
    row = assess_claim(request, bundle, plan)
    assert row["classification"] == ("not_established" if reviewed else "cannot_assess")
    assert bool(row["anchors"]) == reviewed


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
    data = {
        "schema_version": "medical_verification_input_v1",
        "counterevidence": [],
        "numeric_requests": [],
        "claim_intervals": [],
    }
    path = write_json(bundle_path.with_name("verify.json"), data)
    with pytest.raises(ValueError):
        verify_review(repo, original, path)
    write_json(path, {**data, "schema_version": "medical_verification_input_v2"})
    checked = verify_review(repo, original, path)
    assert load_dossier(repo, checked)["claim_interval_results"] == []
    assert (original / "run_manifest.json").read_bytes() == before


def test_generated_mismatch_and_saved_recovery_reference_same_immutable_input(
    workspace, monkeypatch
):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.codex_fixtures import prepared_fixture

    req = attach_claim_fixture(workspace)
    _, _, _, envelope, _, packet = prepared_fixture(workspace, monkeypatch)
    req["finding_id"] = envelope["associations"][0]["finding_id"]
    envelope["associations"][0]["check_ids"] = ["inference.effects", "inference.claim_interval"]
    envelope["review"]["findings"][0]["claim_text"] = req["claim"]
    for ref in (req["claim_source"], req["interval"]["source"], req["region"]["source"]):
        (unit,) = [u for s in packet["sources"] for u in s["units"] if ref["quote"] in u["quote"]]
        ref["evidence_id"] = unit["evidence_id"]
    envelope.update(schema_version="medical_codex_generation_v2", claim_intervals=[req])
    run, *_ = execute_fixture(workspace, monkeypatch, envelope=envelope)
    repo = workspace[0]
    original = load_dossier(repo, run)
    recovered = load_dossier(repo, import_codex(repo, run))
    for d in (original, recovered):
        (result,) = d["claim_interval_results"]
        (proposal,) = d["proposals"]
        assert result["request"] == req and result["classification"] == "not_established"
        assert result["proposal_ids"] == [proposal["proposal_id"]]
        assert result["input_verification"] == "proposed_transcription"
    assert original["claim_interval_results"] == recovered["claim_interval_results"]


def test_offline_source_bound_orphan_and_duplicate_reference(workspace):
    from support.claim_interval_fixtures import attach_claim_fixture

    req = attach_claim_fixture(workspace)
    repo, bundle_path, incoming, *_ = workspace
    original = import_reviewer(repo, bundle_path, incoming)
    path = write_json(
        bundle_path.with_name("verify.json"),
        {
            "schema_version": "medical_verification_input_v2",
            "counterevidence": [],
            "numeric_requests": [],
            "claim_intervals": [req],
        },
    )
    first = verify_review(repo, original, path)
    d = load_dossier(repo, first)
    (result,) = d["claim_interval_results"]
    (concern,) = [p for p in d["proposals"] if p["origin"]["type"] == "claim_interval_verification"]
    assert concern["proposed_severity"] is None and concern["original"] == req
    assert result["classification"] == "not_established" and result["proposal_ids"] == [
        concern["proposal_id"]
    ]
    assert all(c["assessment"] != "no_issue_identified" for c in d["coverage"])
    assert load_dossier(repo, verify_review(repo, first, path))["claim_interval_results"] == [
        result
    ]


def test_v1_generation_cannot_supply_interval_records_or_be_reinterpreted(workspace, monkeypatch):
    from support.codex_fixtures import prepared_fixture

    from research_project.medical_review import codex_runner
    from research_project.medical_review.codex_generation import LEGACY_GENERATION, output_schema

    repo = workspace[0]
    _, _, _, envelope, _, _ = prepared_fixture(workspace, monkeypatch)
    envelope["schema_version"] = LEGACY_GENERATION
    del envelope["claim_intervals"]
    fresh, *_ = execute_fixture(workspace, monkeypatch, envelope=envelope)
    assert read_json(fresh / "run_manifest.json")["status"] == "failed"
    with pytest.raises(ValueError, match="generation"):
        import_codex(repo, fresh)
    monkeypatch.setattr(
        codex_runner, "output_schema", lambda r: output_schema(r, LEGACY_GENERATION)
    )
    historical, *_ = execute_fixture(workspace, monkeypatch, envelope=envelope)
    assert read_json(historical / "run_manifest.json")["status"] == "completed"
    for source in (historical, import_codex(repo, historical)):
        assert "claim_interval_results" not in load_dossier(repo, source)


@pytest.mark.parametrize("drift", ["rule", "dependencies", "added_dependency"])
def test_historical_rule_archive_does_not_execute_a_changed_rule(workspace, monkeypatch, drift):
    from support.claim_interval_review import interval_run

    from research_project.medical_review import claim_interval_records

    current_dependencies = claim_interval_records.RULE_DEPENDENCIES
    if drift == "added_dependency":
        monkeypatch.setattr(
            claim_interval_records, "RULE_DEPENDENCIES", ("numeric.py", "records.py")
        )
    run = interval_run(workspace)
    repo = workspace[0]
    before = load_dossier(repo, run)["claim_interval_results"]
    if drift == "rule":
        monkeypatch.setattr(claim_interval_records, "rule_bytes", lambda: b"Different rule source")
    elif drift == "added_dependency":
        monkeypatch.setattr(claim_interval_records, "RULE_DEPENDENCIES", current_dependencies)
    else:
        changed = {
            **claim_interval_records.rule_dependencies(),
            "numeric.py": b"Different scope rules",
        }
        monkeypatch.setattr(claim_interval_records, "rule_dependencies", lambda: changed)

    def forbidden(*_):
        pytest.fail("Archived rule was compared with present scientific logic.")

    monkeypatch.setattr(claim_interval_records, "assess_claims", forbidden)
    assert load_dossier(repo, run)["claim_interval_results"] == before


def test_reregistered_interval_result_cannot_replace_assessment(workspace):
    import hashlib

    from support.claim_interval_review import interval_run

    run = interval_run(workspace)
    target = run / "processed/medical_review/claim_interval_results.json"
    rows = read_json(target)
    rows[0]["classification"] = "supported_across_interval"
    write_json(target, rows)
    m = read_json(run / "run_manifest.json")
    next(r for r in m["artifacts"] if r["path"] == str(target.relative_to(run)))["sha256"] = (
        hashlib.sha256(target.read_bytes()).hexdigest()
    )
    write_json(run / "run_manifest.json", m)
    with pytest.raises(ValueError, match="digest"):
        load_dossier(workspace[0], run)


@pytest.mark.parametrize(
    "change", ["model_authority", "unbound_evidence", "wrong_association", "wrong_claim"]
)
def test_generated_claim_rejects_undeclared_authority_scope_or_evidence(
    workspace, monkeypatch, change
):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.codex_fixtures import prepared_fixture

    from research_project.medical_review.codex_generation import validate_generation

    req = attach_claim_fixture(workspace)
    _, _, _, envelope, bundle, packet = prepared_fixture(workspace, monkeypatch)
    original_ref = req["claim_source"]["evidence_id"]
    for ref in (req["claim_source"], req["interval"]["source"], req["region"]["source"]):
        (unit,) = [u for s in packet["sources"] for u in s["units"] if ref["quote"] in u["quote"]]
        ref["evidence_id"] = unit["evidence_id"]
    if change == "model_authority":
        req["source_semantics_reviewed"] = True
    elif change == "unbound_evidence":
        req["claim_source"]["evidence_id"] = original_ref
    else:
        req["finding_id"] = envelope["associations"][0]["finding_id"]
        if change == "wrong_association":
            envelope["review"]["findings"][0]["claim_text"] = req["claim"]
        else:
            envelope["associations"][0]["check_ids"] = ["inference.claim_interval"]
    envelope["claim_intervals"] = [req]
    with pytest.raises(ValueError, match="fields|outside|scope|claim"):
        validate_generation(workspace[0], envelope, bundle, packet, version=2)


def test_projection_replay_retains_original_proposal_on_implementation_change(
    workspace, monkeypatch
):
    from support.claim_interval_review import interval_run

    from research_project.medical_review import claim_interval_records

    run = interval_run(workspace)
    repo = workspace[0]
    baseline = load_dossier(repo, run)
    monkeypatch.setattr(
        claim_interval_records, "projection_bytes", lambda: b"a different projection"
    )

    def forbidden(*_, **kwargs):
        pytest.fail("Historical interval proposals must retain their stored identities.")

    monkeypatch.setattr(claim_interval_records, "project_claim_results", forbidden)
    retained = load_dossier(repo, run)
    assert retained["proposals"] == baseline["proposals"]
    assert retained["claim_interval_results"] == baseline["claim_interval_results"]


def test_interval_check_finding_cannot_bypass_deterministic_extraction(workspace, monkeypatch):
    from support.codex_fixtures import prepared_fixture

    from research_project.medical_review.codex_generation import validate_generation

    _, _, _, envelope, bundle, packet = prepared_fixture(workspace, monkeypatch)
    envelope["associations"][0]["check_ids"] = ["inference.effects", "inference.claim_interval"]
    with pytest.raises(ValueError, match="requires its own scoped extraction"):
        validate_generation(workspace[0], envelope, bundle, packet, version=2)


@pytest.mark.parametrize("change", ["supported", "scope", "origin", "unlinked"])
def test_archived_projection_keeps_local_proposal_authority_bound_to_assessment(tmp_path, change):
    import hashlib

    from support.claim_interval_fixtures import claim_fixture

    from research_project.medical_review.claim_interval import assess_claim
    from research_project.medical_review.claim_interval_records import (
        restore_projection,
        snapshot_projection,
    )
    from research_project.medical_review.records import content_hash, identity

    req, bundle, plan = claim_fixture(**({"lo": "4", "hi": "6"} if change == "supported" else {}))
    plan["checks"][0]["reviewer"] = "statistical_interpretation"
    base = assess_claim(req, bundle, plan)
    dossier = dict(
        repo_root=tmp_path, bundle=bundle, review_plan=plan, study_context={}, proposals=[]
    )
    run = tmp_path / "synthetic"
    # Simulate a prior projector that emitted a local concern for this assessment.
    snapshot = snapshot_projection(dossier, [{**base, "classification": "not_established"}], run)
    p, r = snapshot["proposals"][0], snapshot["results"][0]
    r["classification"] = base["classification"]
    if change == "supported":
        assert base["classification"] == "supported_across_interval"
    elif change == "scope":
        p["study_id"] = "a different study"
    elif change == "origin":
        p["origin"]["rule_sha256"] = "0" * 64
    else:
        r["proposal_ids"] = []
    r["proposal_sha256"] = {key: content_hash(p) for key in r["proposal_ids"]}
    r["result_id"] = identity(
        "medicalclaiminterval", {k: v for k, v in r.items() if k != "result_id"}
    )
    archived = b"a prior projector"
    with pytest.raises(ValueError, match="authority|references"):
        restore_projection(
            dossier,
            [base],
            run,
            snapshot,
            digest=content_hash(snapshot),
            code=archived,
            code_sha256=hashlib.sha256(archived).hexdigest(),
        )
