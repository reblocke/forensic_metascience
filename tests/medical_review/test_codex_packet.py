from __future__ import annotations

import json

import pytest
from support.medical_review_fixtures import write_json

from research_project.medical_review.audit import load_dossier
from research_project.medical_review.bundle import load_bundle, resolve_source_object
from research_project.medical_review.codex_packet import (
    prepare_packet,
    validate_packet,
    validate_packet_content,
)
from research_project.medical_review.context import build_study_context
from research_project.medical_review.records import content_hash
from research_project.medical_review.reporting import build_report_model
from research_project.medical_review.routing import build_review_plan
from research_project.medical_review.runner import run_review


def test_packet_indexes_sources_without_private_annotations(workspace):
    repo, path, _, bundle, _ = workspace
    bundle["context_fields"] = {
        "synthetic": {
            "target_population": {
                "reported": {
                    "status": "unknown",
                    "value": None,
                    "evidence_ids": [],
                    "reason": "OPERATOR_ANSWER_SENTINEL",
                }
            }
        }
    }
    bundle["studies"][0]["human_identity"] = "HUMAN_SENTINEL"
    bundle["evidence"][0]["private_rationale"] = "PRIVATE_RATIONALE_SENTINEL"
    write_json(path, bundle)
    result = prepare_packet(repo, path, qualification=None, profiles=["clinical_trial"])
    packet = json.loads(result["packet"].read_text())
    raw = result["packet"].read_text()
    assert not any(
        x in raw
        for x in [
            "OPERATOR_ANSWER_SENTINEL",
            "HUMAN_SENTINEL",
            "PRIVATE_RATIONALE_SENTINEL",
            "data/private",
        ]
    )
    indexed, digest = load_bundle(repo, result["bundle"])
    assert digest != content_hash(bundle) and indexed["revision"] == bundle["revision"] + 1
    assert json.loads(path.read_text()) == bundle
    unit = packet["sources"][0]["units"][0]
    link = resolve_source_object(
        indexed,
        {
            "id": "new-citation",
            "path": packet["sources"][0]["alias"],
            "text_quote": unit["quote"],
            "section": unit["section"],
        },
    )
    assert link["resolution"] == "exact"
    assert unit["evidence_id"] == link["evidence_id"]
    assert all(e.get("source_semantics_verified") is not True for e in indexed["evidence"])
    assert packet["comparisons"] == []
    assert packet["checks"] and packet["guidance_status"].startswith("unavailable")
    validated = validate_packet(repo, result["bundle"])
    assert validated["packet"] == packet
    auth = json.loads(result["authorization_template"].read_text())
    assert auth["approver"] is None and auth["valid_until"] is None


def test_preparation_is_deterministic_and_refuses_changed_packet(workspace):
    repo, path, *_ = workspace
    first = prepare_packet(repo, path, qualification=None, profiles=["clinical_trial"])
    assert prepare_packet(repo, path, qualification=None, profiles=["clinical_trial"]) == first
    with first["packet"].open("a") as stream:
        stream.write(" ")
    with pytest.raises(ValueError, match="packet"):
        validate_packet(repo, first["bundle"])


def test_oversize_source_refused_before_extraction(workspace):
    repo, path, *_ = workspace
    with pytest.raises(ValueError, match="source.byte"):
        prepare_packet(repo, path, qualification=None, max_source_bytes=1)


@pytest.mark.parametrize("profiles", [["other"], ["protocol"], ["methods"]])
def test_preparation_preserves_unresolved_protocol_and_unsupported_routing(workspace, profiles):
    repo, path, _, bundle, _ = workspace
    if profiles == ["methods"]:
        bundle["planned_checks"] = []
        write_json(path, bundle)
    preparation = prepare_packet(repo, path, qualification=None, profiles=profiles)
    packet = validate_packet(repo, preparation["bundle"])["packet"]
    assert packet["routing"]["requested_profiles"] == profiles
    if profiles != ["protocol"]:
        assert packet["routing"]["unsupported_profiles"] == profiles
    else:
        assert packet["routing"]["routing_status"] == "unresolved"
    if profiles in (["protocol"], ["other"]):
        assert any(c["check_id"] == "trial.assignment" for c in packet["checks"])


def test_complete_prompt_reserve_includes_wire_escaping_and_runtime_context(workspace):
    from research_project.medical_review.codex_backend import INSTRUCTIONS, execution_policy
    from research_project.medical_review.codex_generation import output_schema
    from research_project.medical_review.codex_packet import _prompt_bytes

    raw = json.dumps({"source": '"' * 2000}).encode()
    visible = {
        "input": [
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": raw.decode()}],
            }
        ],
        "text": {
            "format": {
                "name": "codex_output_schema",
                "schema": output_schema(workspace[0]),
                "strict": True,
                "type": "json_schema",
            },
            "verbosity": "low",
        },
    }
    expected = (
        len(json.dumps(visible, ensure_ascii=False).encode())
        + len(INSTRUCTIONS.encode())
        + execution_policy()["max_runtime_context_bytes"]
    )
    assert _prompt_bytes(workspace[0], raw) >= expected


def test_statistical_questions_reach_mixed_protocol_packet_with_missing_supplement(workspace):
    repo, path, incoming, bundle, review = workspace
    profiles = ["clinical_trial", "prediction_model", "diagnostic_accuracy", "observational_rwd"]
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": profile, "profile_ids": [profile]}
        for profile in profiles
    ]
    bundle["documents"].append(
        {
            **bundle["documents"][0],
            "source_id": "supplement",
            "role": "supplement",
            "availability": "referenced_but_missing",
            "source_version_id": None,
            "sha256": None,
            "path": None,
            "upstream_paths": [],
        }
    )
    write_json(path, bundle)
    prepared = prepare_packet(repo, path, qualification=None, profiles=["protocol"])
    packet = validate_packet(repo, prepared["bundle"])["packet"]
    assert "protocol" in packet["routing"]["requested_profiles"]
    assert packet["sources"][-1]["availability"] == "referenced_but_missing"
    assert packet["sources"][-1]["units"] == []
    scoped = {
        profile: {c["check_id"]: c for c in packet["checks"] if c["comparison_id"] == profile}
        for profile in profiles
    }
    for checks in scoped.values():
        assert "fixed cohort" in checks["inference.sample_size"]["safeguard"]
        assert "rank" in checks["inference.procedure_estimand"]["question"]
        assert "cutpoint" in checks["inference.variable_representation"]["question"]
        assert "patient-level" in checks["inference.dependence"]["safeguard"]
    assert "calibration" in scoped["prediction_model"]["prediction.performance"]["question"]
    assert "prediction.performance" not in scoped["diagnostic_accuracy"]
    assert "trial.clustering" not in scoped["observational_rwd"]
    assert "observational.confounding" not in scoped["clinical_trial"]

    review["findings"] = []
    write_json(incoming, review)
    replay = run_review(repo, prepared["bundle"], backend="replay", input_path=incoming)
    report = build_report_model(repo, load_dossier(repo, replay))
    timing = next(
        c for c in report["review_plan"]["checks"] if c["check_id"] == "trial.prespecification"
    )
    assert timing["assessment"] == "cannot_verify" and timing["required_source_gaps"]
    assert not report["proposals"] and report["review_coverage_available"] is False


def test_expanded_scope_refuses_oversized_prompt_without_publishing_partial_packet(workspace):
    repo, path, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": f"trial-{i}", "profile_ids": ["clinical_trial"]}
        for i in range(100)
    ]
    write_json(path, bundle)
    with pytest.raises(ValueError, match="prompt exceeds byte limit"):
        prepare_packet(repo, path, qualification=None)
    assert not (path.parent / "codex_packets").exists()


def test_protocol_comparison_does_not_change_a_reported_comparisons_stage(workspace):
    repo, path, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": "results", "profile_ids": ["clinical_trial"]},
        {"study_id": "synthetic", "comparison_id": "planned", "profile_ids": ["protocol"]},
        {"study_id": "synthetic", "comparison_id": "unspecified"},
    ]
    write_json(path, bundle)
    prepared = prepare_packet(repo, path, qualification=None)
    packet = validate_packet(repo, prepared["bundle"])["packet"]
    rows = {
        c["comparison_id"]: c["question"]
        for c in packet["checks"]
        if c["check_id"] == "inference.sample_size"
    }
    assert rows["planned"].startswith("Assess the planned approach.")
    assert not rows["results"].startswith("Assess the planned approach.")
    assert packet["routing"]["routing_status"] == "unresolved"
    assert "prediction_model" in packet["routing"]["selected_profiles"]
    assert "prediction.validation" in {
        c["check_id"] for c in packet["checks"] if c["comparison_id"] == "planned"
    }
    scoped = {
        key: {c["check_id"] for c in packet["checks"] if c["comparison_id"] == key} for key in rows
    }
    assert scoped["unspecified"] == scoped["planned"]
    assert "prediction.validation" not in scoped["results"]
    assert not rows["unspecified"].startswith("Assess the planned approach.")


@pytest.mark.parametrize("design", ["systematic_review_meta_analysis", "methods"])
def test_unsupported_protocol_design_has_the_same_scope_at_either_level(workspace, design):
    repo, path, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    comparison = {"study_id": "synthetic", "comparison_id": "planned", "profile_ids": ["protocol"]}
    bundle["comparisons"] = [comparison]
    for bundle_profiles, comparison_profiles in (
        ([design], ["protocol"]),
        ([], ["protocol", design]),
        (["protocol", design], []),
    ):
        comparison["profile_ids"] = comparison_profiles
        bundle["profile_ids"] = bundle_profiles
        write_json(path, bundle)
        prepared = prepare_packet(repo, path, qualification=None)
        packet = validate_packet(repo, prepared["bundle"])["packet"]
        assert packet["routing"]["unsupported_profiles"] == [design]
        assert packet["routing"]["selected_profiles"] == []
        assert packet["routing"]["routing_status"] == "operator_scoped"
        assert packet["checks"] and all(c["check_id"].startswith("core.") for c in packet["checks"])
        assert all(
            c["question"].startswith("Assess the planned approach.") for c in packet["checks"]
        )


def test_core_only_packet_compares_interval_to_clinical_threshold(workspace):
    repo, path, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    write_json(path, bundle)
    prepared = prepare_packet(
        repo, path, qualification=None, profiles=["systematic_review_meta_analysis"]
    )
    checks = validate_packet(repo, prepared["bundle"])["packet"]["checks"]
    assert len(checks) == 5
    rule = next(c for c in checks if c["check_id"] == "core.statistical_interpretation")
    assert all(term in rule["question"] for term in ("estimate", "interval", "clinical threshold"))
    assert "clinical threshold" in rule["safeguard"]


def test_historical_packet_uses_its_original_check_fields(workspace):
    repo, path, *_ = workspace
    prepared = prepare_packet(repo, path, qualification=None, profiles=["clinical_trial"])
    bundle, _ = load_bundle(repo, prepared["bundle"])
    plan = build_review_plan(bundle, build_study_context(bundle), None, repo)
    packet = json.loads(prepared["packet"].read_bytes())
    assert packet["schema_version"] == "medical_codex_packet_v2"
    for check in packet["checks"]:
        del check["review_stage"], check["required_source_role_groups"]
    with pytest.raises(ValueError, match="scope changed"):
        validate_packet_content(repo, bundle, packet, plan=plan)
    packet["schema_version"] = "medical_codex_packet_v1"
    validate_packet_content(repo, bundle, packet, plan=plan)
    packet["checks"][0]["question"] = "A substituted historical question."
    with pytest.raises(ValueError, match="scope changed"):
        validate_packet_content(repo, bundle, packet, plan=plan)


@pytest.mark.parametrize("explicit_first", [False, True])
def test_packet_cache_binds_the_persisted_bundle_profile_scope(workspace, explicit_first):
    repo, path, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {"study_id": "synthetic", "comparison_id": "trial", "profile_ids": ["clinical_trial"]}
    ]
    write_json(path, bundle)
    scopes = [["clinical_trial"], []] if explicit_first else [[], ["clinical_trial"]]
    packets = {}
    for profiles in scopes:
        prepared = prepare_packet(repo, path, qualification=None, profiles=profiles)
        indexed, digest = load_bundle(repo, prepared["bundle"])
        assert indexed["profile_ids"] == profiles
        assert (
            json.loads(prepared["authorization_template"].read_bytes())["bundle_sha256"] == digest
        )
        packets[bool(profiles)] = prepared
    assert packets[False]["bundle"] != packets[True]["bundle"]
    assert packets[False]["packet"].read_bytes() == packets[True]["packet"].read_bytes()
    assert (
        prepare_packet(
            repo, path, qualification=None, profiles=["clinical_trial", "clinical_trial"]
        )
        == packets[True]
    )


@pytest.mark.parametrize(
    ("field", "replacement"),
    [("guidance_status", "approved_for_guideline_claims"), ("limitations", [])],
)
def test_current_packet_preserves_published_guidance_status_and_limitations(
    workspace, field, replacement
):
    repo, path, *_ = workspace
    result = prepare_packet(repo, path, qualification=None, profiles=["clinical_trial"])
    bundle, _ = load_bundle(repo, result["bundle"])
    plan = build_review_plan(bundle, build_study_context(bundle), None, repo)
    packet = json.loads(result["packet"].read_bytes())
    packet[field] = replacement
    with pytest.raises(ValueError, match="scope changed"):
        validate_packet_content(repo, bundle, packet, plan=plan)
