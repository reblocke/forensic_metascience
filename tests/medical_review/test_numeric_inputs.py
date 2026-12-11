from __future__ import annotations

import copy
import json

import pytest
from support.medical_review_fixtures import write_json

from research_project.medical_review.audit import load_dossier, verify_review
from research_project.medical_review.importer import import_reviewer
from research_project.medical_review.numeric_inputs import (
    load_input_reviews,
    record_input_review,
    required_input_fields,
)
from research_project.medical_review.records import content_hash
from research_project.medical_review.reporting import build_report_model


def arithmetic_run(workspace):
    repo, bundle_path, incoming, bundle, _ = workspace
    imported = import_reviewer(repo, bundle_path, incoming)
    proposal = load_dossier(repo, imported)["proposals"][0]
    request = {
        "schema_version": "medical_numeric_check_request_v1",
        "run_id": proposal["run_id"],
        "proposal_id": proposal["proposal_id"],
        "study_id": "synthetic",
        "comparison_id": None,
        "bundle_sha256": content_hash(bundle),
        "kind": "percentage",
        "evidence_ids": [bundle["evidence"][0]["evidence_id"]],
        "population": "synthetic-participants",
        "horizon": "day-30",
        "orientation": "event-risk",
        "inputs": {"numerator": 1, "denominator": 2},
        "reported_comparison": None,
    }
    path = write_json(
        repo / "data/private/medical_reviews/synthetic/verification/numbers.json",
        {
            "schema_version": "medical_verification_input_v1",
            "counterevidence": [],
            "numeric_requests": [request],
        },
    )
    run = verify_review(repo, imported, path)
    dossier = load_dossier(repo, run)
    result = dossier["arithmetic_results"][0]
    evidence = bundle["evidence"][0]
    data = {
        "schema_version": "medical_numeric_input_review_input_v1",
        "result_id": result["result_id"],
        "human_identity": "synthetic-numeric-reviewer",
        "date": "2026-10-06T12:00:00-06:00",
        "rationale": "Synthetic source-semantic attestation.",
        "source_bytes_reviewed": True,
        "source_semantics_reviewed": True,
        "field_bindings": [
            {
                "field": field,
                "value": value,
                "evidence_id": evidence["evidence_id"],
                "source_sha256": bundle["documents"][0]["sha256"],
                "locator": evidence["locator"],
                "raw_value": evidence["raw_value"],
                "interpretation": "Synthetic mapping reviewed.",
            }
            for field, value in required_input_fields(request).items()
        ],
    }
    return run, dossier, data


def test_input_review_is_separate_write_once_attestation_never_a_qualified_result(workspace):
    repo, *_ = workspace
    run, dossier, data = arithmetic_run(workspace)
    frozen = (run / "processed/medical_review/arithmetic_results.json").read_bytes()
    path = record_input_review(repo, run, data)
    assert path.exists()
    assert (run / "processed/medical_review/arithmetic_results.json").read_bytes() == frozen
    record = load_input_reviews(repo, dossier)[0]
    assert record["input_verification"] == "operator_attested_source_review"
    assert record["qualified_method_result"] is False
    assert record["inspect_sr_candidate_eligible"] is False
    model = build_report_model(repo, dossier)
    assert model["numeric_input_reviews"] == [record]
    assert model["arithmetic_results"][0]["input_verification"] == "proposed_transcription"
    with pytest.raises(ValueError, match="write-once"):
        record_input_review(repo, run, data)
    assert not (repo / "data/private/inspect_sr").exists()


@pytest.mark.parametrize(
    "change", ["missing_denominator", "wrong_value", "wrong_locator", "no_semantics", "authority"]
)
def test_input_review_rejects_incomplete_or_forged_transcription_authority(workspace, change):
    repo, *_ = workspace
    run, _, data = arithmetic_run(workspace)
    data = copy.deepcopy(data)
    if change == "missing_denominator":
        data["field_bindings"] = [
            r for r in data["field_bindings"] if r["field"] != "inputs.denominator"
        ]
    if change == "wrong_value":
        data["field_bindings"][0]["value"] = "fabricated"
    if change == "wrong_locator":
        data["field_bindings"][0]["locator"] = "page=99"
    if change == "no_semantics":
        data["source_semantics_reviewed"] = False
    if change == "authority":
        data["qualified_method_result"] = True
    with pytest.raises(ValueError, match="field|binding|source|attestation|contract"):
        record_input_review(repo, run, data)
    assert not (repo / "data/private/medical_reviews/synthetic/numeric_input_reviews").exists()


def test_input_review_tampering_cannot_survive_report_build(workspace):
    repo, *_ = workspace
    run, dossier, data = arithmetic_run(workspace)
    path = record_input_review(repo, run, data)
    record = json.loads(path.read_text())
    record["qualified_method_result"] = True
    write_json(path, record)
    with pytest.raises(ValueError, match="identity|authority"):
        build_report_model(repo, dossier)


def test_repeated_calculation_retains_attempt_lineage_without_multiplying_identical_result(
    workspace,
):
    repo, *_ = workspace
    run, dossier, data = arithmetic_run(workspace)
    repeated = verify_review(
        repo, run, repo / "data/private/medical_reviews/synthetic/verification/numbers.json"
    )
    second = load_dossier(repo, repeated)
    assert second["arithmetic_results"] == dossier["arithmetic_results"]
    assert len(second["lineage"]) == len(dossier["lineage"]) + 1
    record_input_review(repo, repeated, data)
    assert len(build_report_model(repo, second)["numeric_input_reviews"]) == 1


def test_old_repeated_reference_report_remains_readable_after_new_deduplicated_pass(
    workspace, monkeypatch
):
    from research_project.medical_review import audit
    from research_project.medical_review.reporting import render_review

    repo, *_ = workspace
    real_create = audit.create_run

    def historical_settings(**kwargs):
        kwargs["settings"].pop("record_references_unique", None)
        return real_create(**kwargs)

    with monkeypatch.context() as legacy:
        legacy.setattr(audit, "create_run", historical_settings)
        run, _, _ = arithmetic_run(workspace)
        repeated = verify_review(
            repo, run, repo / "data/private/medical_reviews/synthetic/verification/numbers.json"
        )
    old_report = render_review(repo, repeated)
    frozen = (old_report / "processed/medical_review/report_model.json").read_bytes()
    assert len(load_dossier(repo, old_report)["arithmetic_results"]) == 2
    normalized = verify_review(
        repo, repeated, repo / "data/private/medical_reviews/synthetic/verification/numbers.json"
    )
    assert len(load_dossier(repo, normalized)["arithmetic_results"]) == 1
    assert len(load_dossier(repo, old_report)["arithmetic_results"]) == 2
    assert (old_report / "processed/medical_review/report_model.json").read_bytes() == frozen


@pytest.mark.parametrize(("lo", "expected"), [("0.5", "not_established"), ("3", "cannot_assess")])
def test_interval_source_review_requires_role_specific_fields_and_keeps_concern_pending(
    workspace, lo, expected
):
    from support.claim_interval_review import interval_run

    from research_project.medical_review.numeric_inputs import required_claim_fields

    repo, *_ = workspace
    run = interval_run(workspace, lo=lo)
    dossier = load_dossier(repo, run)
    [result] = dossier["claim_interval_results"]
    fields = required_claim_fields(result)
    assert fields["claim"][1] == "claim" and fields["interval.upper"][1] == "interval"
    assert fields["region.lower"][1] == "region"
    assert fields["claim_scope.population"][1] == "claim"
    assert fields["interval_scope.population"][1] == "interval"
    by_role = {a["role"]: a for a in result["anchors"]}
    evidence = {e["evidence_id"]: e for e in dossier["bundle"]["evidence"]}
    bindings = []
    for field, (value, role) in fields.items():
        anchor = by_role[role]
        bindings.append(
            {
                "field": field,
                "value": value,
                "evidence_id": anchor["evidence_id"],
                "source_sha256": anchor["source_sha256"],
                "locator": anchor["locator"],
                "raw_value": evidence[anchor["evidence_id"]]["raw_value"],
                "interpretation": "Operator checked the field against its attributed passage.",
            }
        )
    data = {
        "schema_version": "medical_claim_interval_input_review_input_v1",
        "result_id": result["result_id"],
        "human_identity": "synthetic-reviewer",
        "date": "2026-12-11T09:00:00-07:00",
        "rationale": "Test of source verification only.",
        "source_bytes_reviewed": True,
        "source_semantics_reviewed": True,
        "field_bindings": bindings,
    }
    uncovered = {**data, "field_bindings": bindings[:-1]}
    with pytest.raises(ValueError):
        record_input_review(repo, run, uncovered)
    wrong_role = copy.deepcopy(data)
    claim_row = next(r for r in wrong_role["field_bindings"] if r["field"] == "claim")
    interval_row = next(r for r in bindings if r["field"] == "interval.upper")
    claim_row.update({k: interval_row[k] for k in ("evidence_id", "locator", "raw_value")})
    with pytest.raises(ValueError):
        record_input_review(repo, run, wrong_role)
    if expected == "not_established":
        invented = "Treatment eliminated all mortality."
        request = {**result["request"], "claim": invented}
        more = write_json(
            workspace[1].with_name("unmatched-claim.json"),
            {
                "schema_version": "medical_verification_input_v2",
                "counterevidence": [],
                "numeric_requests": [],
                "claim_intervals": [request],
            },
        )
        next_run = verify_review(repo, run, more)
        added = load_dossier(repo, next_run)["claim_interval_results"][-1]
        assert added["classification"] == "cannot_assess"
        attempted = copy.deepcopy(data)
        attempted["result_id"] = added["result_id"]
        next(row for row in attempted["field_bindings"] if row["field"] == "claim")["value"] = (
            invented
        )
        with pytest.raises(ValueError, match="claim.*passage"):
            record_input_review(repo, next_run, attempted)
    path = record_input_review(repo, run, data)
    model = build_report_model(repo, dossier)
    assert model["claim_interval_input_reviews"] == [json.loads(path.read_text())]
    assert model["numeric_input_reviews"] == []
    assert model["claim_interval_results"][0]["input_verification"] == "proposed_transcription"
    assert model["claim_interval_results"][0]["classification"] == expected
    assert [r["human_status"] for r in model["proposal_statuses"]] == (
        ["pending"] if expected == "not_established" else []
    )
    assert "operator" in model["rendered_markdown"]
    with pytest.raises(ValueError, match="write-once"):
        record_input_review(repo, run, data)


def test_claim_supplies_the_attestation_source_for_its_own_magnitude():
    from support.claim_interval_fixtures import claim_fixture

    from research_project.medical_review.numeric_inputs import required_claim_fields

    request, _, _ = claim_fixture(
        claim="The reduction was at least 3 percentage points.",
        kind="quantitative_benefit",
        provenance="stated_value",
    )
    fields = required_claim_fields({"request": request})
    assert fields["region.lower"] == ("3", "claim")
