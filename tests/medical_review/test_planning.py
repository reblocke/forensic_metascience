from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest
from support.medical_review_fixtures import write_json

from research_project.medical_review.bundle import chronology_relation, load_bundle
from research_project.medical_review.context import build_study_context
from research_project.medical_review.preflight import structural_preflight
from research_project.medical_review.routing import build_review_plan

ROOT = Path(__file__).resolve().parents[2]


def test_statistical_crosswalk_accounts_for_topics_and_journal_recommendations(workspace):
    repo, *_ = workspace
    catalogue = json.loads((repo / "config/medical_review/check_catalogue.json").read_bytes())
    source = catalogue["rule_provenance"]["statistical_appraisal"]
    raw = (repo / source["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source["sha256"]
    checks = {c["check_id"]: c for c in catalogue["checks"]}
    topics, journal, seen = set(), set(), set()
    for line in raw.decode().splitlines():
        if not re.match(r"^\| J?\d", line):
            continue
        item, basis, owner, when, example = (field.strip() for field in line.strip("|").split("|"))
        assert item not in seen and basis and when and example
        seen.add(item)
        if item.startswith("J"):
            journal.add(int(item[1:]))
        else:
            topics.add(int(item.rstrip("abcde")))
        if item in {"31", "J4"}:
            assert owner.startswith(("Reader guidance.", "Editorial policy."))
            continue
        check = checks[owner]
        prompt = (repo / f"prompts/medical_review/{check['module']}.txt").read_text()
        assert check["question"] in prompt and check["safeguard"] in prompt
    assert topics == set(range(1, 32)) and journal == set(range(1, 13))
    assert {"7a", "7b", "7c", "7d", "14a", "14b", "14c", "14d", "24c"} <= seen


def test_changed_crosswalk_requires_a_new_pin_for_fresh_plans(workspace):
    repo, _, _, bundle, _ = workspace
    path = repo / "config/medical_review/statistical_appraisal_v1.md"
    with path.open("a") as stream:
        stream.write("Changed source map.")
    with pytest.raises(ValueError, match="crosswalk"):
        build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)


def test_protocol_only_can_review_planned_statistical_methods(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["documents"][0]["role"] = "protocol"
    context = build_study_context(bundle)
    for profiles, gaps in [(["protocol", "clinical_trial"], False), (["clinical_trial"], True)]:
        plan = build_review_plan(bundle, context, profiles, repo)
        check = next(c for c in plan["checks"] if c["check_id"] == "inference.procedure_estimand")
        assert bool(check["required_source_gaps"]) == gaps
        assert check["execution"] == "not_requested"


def test_context_keeps_reported_facts_interpretations_and_unknowns_separate(workspace):
    _, _, _, bundle, _ = workspace
    evidence = bundle["evidence"][0]["evidence_id"]
    supplied = {
        "synthetic": {
            "assignment": {
                "reported": {
                    "status": "known",
                    "value": "medical record number parity",
                    "evidence_ids": [evidence],
                },
                "interpretations": [
                    {
                        "value": "quasi-random assignment",
                        "evidence_ids": [evidence],
                        "rationale": "Deterministic allocation; inspect the source.",
                    }
                ],
                "preferred_design": {
                    "value": "concealed random allocation",
                    "rationale": "Reviewer proposal, not a reported fact.",
                },
            }
        }
    }
    context = build_study_context(bundle, supplied)
    field = context["studies"][0]["fields"]["assignment"]
    assert field["reported"]["value"] == "medical record number parity"
    assert field["interpretations"][0]["value"] == "quasi-random assignment"
    assert field["preferred_design"]["value"] == "concealed random allocation"
    assert context["studies"][0]["fields"]["estimand"]["reported"]["status"] == "unknown"
    assert build_study_context(bundle, supplied) == context
    assert "human_verified" not in json.dumps(context)


def test_asserted_context_requires_known_evidence(workspace):
    _, _, _, bundle, _ = workspace
    supplied = {
        "synthetic": {
            "estimand": {"reported": {"status": "known", "value": "ATE", "evidence_ids": []}}
        }
    }
    with pytest.raises(ValueError, match="evidence"):
        build_study_context(bundle, supplied)
    supplied["synthetic"]["estimand"]["reported"]["evidence_ids"] = ["fabricated"]
    with pytest.raises(ValueError, match="evidence"):
        build_study_context(bundle, supplied)


def test_mixed_aims_select_union_and_preserve_unsupported_component(workspace):
    _, _, _, bundle, _ = workspace
    context = build_study_context(bundle)
    plan = build_review_plan(
        bundle,
        context,
        ["clinical_trial", "prediction_model", "systematic_review_meta_analysis"],
        ROOT,
    )
    ids = {row["check_id"] for row in plan["checks"]}
    assert {"trial.assignment", "prediction.leakage", "core.claim_evidence"} <= ids
    assert "systematic_review_meta_analysis" in plan["unsupported_profiles"]
    assert plan["full_coverage"] is False
    assert len(plan["checks"]) == len(
        {(r["check_id"], r["study_id"], r["comparison_id"]) for r in plan["checks"]}
    )
    assert all(row["execution"] == "not_requested" for row in plan["checks"])
    assert plan["model_calls"] == 0


def test_unknown_classification_is_unresolved_and_does_not_skip_profiles(workspace):
    _, _, _, bundle, _ = workspace
    plan = build_review_plan(bundle, build_study_context(bundle), None, ROOT)
    assert plan["routing_status"] == "unresolved"
    assert set(plan["selected_profiles"]) == {
        "clinical_trial",
        "observational_rwd",
        "diagnostic_accuracy",
        "prediction_model",
    }
    assert {
        "trial.assignment",
        "observational.time_zero",
        "diagnosis.reference_standard",
        "prediction.leakage",
    } <= {c["check_id"] for c in plan["checks"]}
    assert not any(c["applicability"] == "not_applicable" for c in plan["checks"])


@pytest.mark.parametrize(
    ("profiles", "required", "excluded"),
    [
        (
            None,
            {
                "trial.assignment",
                "observational.time_zero",
                "diagnosis.reference_standard",
                "prediction.leakage",
            },
            set(),
        ),
        (
            ["clinical_trial"],
            {"trial.assignment"},
            {"observational.time_zero", "diagnosis.reference_standard", "prediction.leakage"},
        ),
        (
            ["clinical_trial", "prediction_model"],
            {"trial.assignment", "prediction.leakage"},
            {"observational.time_zero", "diagnosis.reference_standard"},
        ),
        (
            ["other"],
            {
                "trial.assignment",
                "observational.time_zero",
                "diagnosis.reference_standard",
                "prediction.leakage",
            },
            set(),
        ),
    ],
)
def test_empty_comparison_profiles_inherit_the_same_scope_as_omitted_profiles(
    workspace, profiles, required, excluded
):
    _, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [{"comparison_id": "unresolved-aim", "study_id": "synthetic"}]
    omitted = build_review_plan(bundle, build_study_context(bundle), profiles, ROOT)
    bundle["comparisons"][0]["profile_ids"] = []
    empty = build_review_plan(bundle, build_study_context(bundle), profiles, ROOT)
    assert empty["checks"] == omitted["checks"]
    assert empty["selected_profiles"] == omitted["selected_profiles"]
    assert empty["unsupported_profiles"] == omitted["unsupported_profiles"]
    ids = {row["check_id"] for row in empty["checks"]}
    assert required <= ids and not excluded.intersection(ids)
    assert all(row["comparison_id"] == "unresolved-aim" for row in empty["checks"])
    assert all(row["applicability"] == "unknown" for row in empty["checks"])


def test_empty_profile_fallback_does_not_broaden_an_explicit_neighbor(workspace):
    _, _, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {
            "comparison_id": "trial-effect",
            "study_id": "synthetic",
            "profile_ids": ["clinical_trial"],
        },
        {"comparison_id": "unspecified-aim", "study_id": "synthetic", "profile_ids": []},
    ]
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "prediction_model"], ROOT
    )
    trial = {r["check_id"] for r in plan["checks"] if r["comparison_id"] == "trial-effect"}
    unspecified = {r["check_id"] for r in plan["checks"] if r["comparison_id"] == "unspecified-aim"}
    assert "trial.assignment" in trial and "prediction.leakage" not in trial
    assert {"trial.assignment", "prediction.leakage"} <= unspecified
    assert not {"observational.time_zero", "diagnosis.reference_standard"}.intersection(unspecified)


def test_missing_sap_prevents_prespecification_verification(workspace):
    _, _, _, bundle, _ = workspace
    plan = build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], ROOT)
    check = next(c for c in plan["checks"] if c["check_id"] == "trial.prespecification")
    assert check["required_source_gaps"]
    assert check["verification_available"] is False
    assert check["assessment"] == "cannot_verify"
    assert check["execution"] == "not_requested"


def test_inapplicable_prespecification_check_does_not_require_decision_timing(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["documents"][0]["role"] = "protocol"
    bundle["planned_checks"] = [
        {
            "check_id": "trial.prespecification",
            "study_id": "synthetic",
            "applicability": "not_applicable",
            "rationale": "This design description makes no claim about a prior decision.",
        }
    ]
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "protocol"], repo
    )
    check = next(r for r in plan["checks"] if r["check_id"] == "trial.prespecification")
    assert check["applicability"] == "not_applicable"
    assert check["required_source_gaps"] == []
    assert check["assessment"] == "not_assessed"


@pytest.mark.parametrize("implicit_study", [False, True])
def test_bundle_protocol_stage_resolves_untyped_scopes_independently(workspace, implicit_study):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {"comparison_id": "typed", "study_id": "synthetic", "profile_ids": ["clinical_trial"]}
    ]
    if implicit_study:
        bundle["studies"].append({"study_id": "second"})
    else:
        bundle["comparisons"].append({"comparison_id": "untyped", "study_id": "synthetic"})
    plan = build_review_plan(bundle, build_study_context(bundle), ["protocol"], repo)
    assert plan["routing_status"] == "unresolved"
    assert "prediction_model" in plan["selected_profiles"]
    assert {
        r["comparison_id"] for r in plan["checks"] if r["check_id"] == "prediction.validation"
    } == {None if implicit_study else "untyped"}


@pytest.mark.parametrize("implicit_study", [False, True])
def test_untyped_scope_with_only_an_unsupported_neighbor_gets_all_profiles(
    workspace, implicit_study
):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {
            "study_id": "synthetic",
            "comparison_id": "methods",
            "profile_ids": ["protocol", "methods"],
        }
    ]
    if implicit_study:
        bundle["studies"].append({"study_id": "second"})
    else:
        bundle["comparisons"].append({"study_id": "synthetic", "comparison_id": "untyped"})
    plan = build_review_plan(bundle, build_study_context(bundle), None, repo)
    methods = [c for c in plan["checks"] if c["comparison_id"] == "methods"]
    untyped = [c for c in plan["checks"] if c["comparison_id"] != "methods"]
    assert len(methods) == 5 and all(c["check_id"].startswith("core.") for c in methods)
    assert len(untyped) == 43 and all(c["applicability"] == "unknown" for c in untyped)
    assert plan["routing_status"] == "unresolved"


def test_omitted_profiles_inherit_the_union_even_with_a_bundle_protocol_stage(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    bundle["comparisons"] = [
        {
            "comparison_id": "prediction",
            "study_id": "synthetic",
            "profile_ids": ["prediction_model"],
        },
        {"comparison_id": "unspecified", "study_id": "synthetic"},
        {"comparison_id": "protocol", "study_id": "synthetic", "profile_ids": ["protocol"]},
    ]
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "protocol"], repo
    )
    assert plan["selected_profiles"] == ["clinical_trial", "prediction_model"]
    assert {
        r["comparison_id"] for r in plan["checks"] if r["check_id"] == "prediction.validation"
    } == {"prediction", "unspecified"}
    assert {r["comparison_id"] for r in plan["checks"] if r["check_id"] == "trial.assignment"} == {
        "unspecified",
        "protocol",
    }


def test_protocol_flag_without_design_keeps_bundle_design(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["profile_ids"] = ["clinical_trial"]
    plan = build_review_plan(bundle, build_study_context(bundle), ["protocol"], repo)
    assert plan["selected_profiles"] == ["clinical_trial"]
    assert all(c["review_stage"] == "protocol" for c in plan["checks"])


def test_guideline_assertions_remain_disabled_without_approved_pack(workspace):
    _, _, _, bundle, _ = workspace
    plan = build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], ROOT)
    assert plan["guidance_status"] == "unavailable"
    assert plan["enabled_guideline_claims"] == []
    assert all(not c["guideline_claims_enabled"] for c in plan["checks"])


def test_date_precision_cannot_establish_unsupported_chronology():
    assert (
        chronology_relation(
            {"date": "2020", "date_precision": "year"},
            {"date": "2020-03-10", "date_precision": "day"},
        )
        == "overlapping_precision"
    )
    assert (
        chronology_relation(
            {"date": "2019", "date_precision": "year"},
            {"date": "2020-03", "date_precision": "month"},
        )
        == "before"
    )
    assert (
        chronology_relation(
            {"date": None, "date_precision": "unknown"},
            {"date": "2020-03", "date_precision": "month"},
        )
        == "unknown"
    )
    with pytest.raises(ValueError, match="date|precision"):
        chronology_relation(
            {"date": "2020-03-10", "date_precision": "year"},
            {"date": None, "date_precision": "unknown"},
        )


def test_source_correction_retains_two_versions_and_unresolved_alias(workspace):
    import hashlib

    from research_project.inspect_sr.records import source_version_id

    repo, bundle_path, _, bundle, _ = workspace
    old = bundle["documents"][0]
    corrected = copy.deepcopy(old)
    path = (repo / old["path"]).with_name("main-corrected.txt")
    path.write_text("Corrected allocation description.", encoding="utf-8")
    corrected["path"] = str(path.relative_to(repo))
    corrected["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    corrected["source_version_id"] = source_version_id(corrected["source_id"], corrected["sha256"])
    corrected["role"] = "correction"
    corrected["supersedes_source_version_id"] = old["source_version_id"]
    bundle["documents"].append(corrected)
    bundle["revision"] = 2
    write_json(bundle_path, bundle)
    loaded, _ = load_bundle(repo, bundle_path)
    assert len(loaded["documents"]) == 2
    assert (repo / old["path"]).read_text().startswith("Random assignment")


def test_text_preflight_records_checked_and_unsupported_properties(workspace):
    repo, _, _, bundle, _ = workspace
    result = structural_preflight(repo, bundle)
    source = result["sources"][0]
    assert source["source_version_id"] == bundle["documents"][0]["source_version_id"]
    assert source["extraction_status"] == "completed"
    assert source["pages"][0]["text"].startswith("Random assignment")
    assert source["visual_inspection"] == "not_performed"
    assert source["properties"]["table_structure"] == "unsupported"
    assert source["properties"]["signs_units_formulas"] == "unverified"
    assert source["source_fidelity_verified"] is False


def test_empty_pdf_is_extraction_shortfall_not_a_manuscript_defect(workspace):
    import hashlib

    from pypdf import PdfWriter

    from research_project.inspect_sr.records import source_version_id

    repo, _, _, bundle, _ = workspace
    path = repo / "data/private/medical_reviews/synthetic/sources/blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    with path.open("wb") as stream:
        writer.write(stream)
    doc = copy.deepcopy(bundle["documents"][0])
    doc["path"] = str(path.relative_to(repo))
    doc["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    doc["source_version_id"] = source_version_id(doc["source_id"], doc["sha256"])
    bundle["documents"] = [doc]
    bundle["evidence"] = []
    result = structural_preflight(repo, bundle)
    source = result["sources"][0]
    assert source["extraction_status"] == "partial"
    assert source["page_count"] == 1 and source["pages_with_text"] == 0
    assert source["manuscript_defect"] is None
    assert source["source_fidelity_verified"] is False


def test_comparison_scopes_are_not_collapsed(workspace):
    _, _, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {"comparison_id": "trial-effect", "study_id": "synthetic"},
        {"comparison_id": "prognostic-model", "study_id": "synthetic"},
    ]
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "prediction_model"], ROOT
    )
    scopes = {row["comparison_id"] for row in plan["checks"]}
    assert scopes == {"trial-effect", "prognostic-model"}


def test_context_rejects_known_fact_with_unreviewed_study_mapping(workspace):
    _, _, _, bundle, _ = workspace
    bundle["studies"].append({"study_id": "second", "trial_id": None})
    bundle["reports"][0]["study_ids"] = ["synthetic", "second"]
    bundle["reports"][0]["mapping_reviewed"] = False
    supplied = {
        "synthetic": {
            "assignment": {
                "reported": {
                    "status": "known",
                    "value": "randomized",
                    "evidence_ids": [bundle["evidence"][0]["evidence_id"]],
                }
            }
        }
    }
    with pytest.raises(ValueError, match="scope|mapping"):
        build_study_context(bundle, supplied)


def test_protocol_planning_explicitly_limits_results_questions(workspace):
    _, _, _, bundle, _ = workspace
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["protocol", "clinical_trial"], ROOT
    )
    assert all(row["review_stage"] == "protocol" for row in plan["checks"])
    assert all("observed results" in row["stage_scope_reason"] for row in plan["checks"])


def test_comparisons_have_independent_reconstruction_and_profile_routes(workspace):
    _, _, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {
            "comparison_id": "trial-effect",
            "study_id": "synthetic",
            "profile_ids": ["clinical_trial"],
        },
        {
            "comparison_id": "risk-model",
            "study_id": "synthetic",
            "profile_ids": ["prediction_model"],
        },
    ]
    context = build_study_context(bundle)
    assert {r["comparison_id"] for r in context["comparisons"]} == {"trial-effect", "risk-model"}
    assert all(
        r["fields"]["estimand"]["reported"]["status"] == "unknown" for r in context["comparisons"]
    )
    plan = build_review_plan(bundle, context, ["clinical_trial", "prediction_model"], ROOT)
    assert not any(
        c["check_id"] == "trial.assignment" and c["comparison_id"] == "risk-model"
        for c in plan["checks"]
    )
    assert not any(
        c["check_id"] == "prediction.leakage" and c["comparison_id"] == "trial-effect"
        for c in plan["checks"]
    )


def test_changed_prompt_hash_refuses_planning(workspace):
    repo, _, _, bundle, _ = workspace
    prompt = repo / "prompts/medical_review/shared_evidence.txt"
    prompt.write_text("tampered prompt", encoding="utf-8")
    with pytest.raises(ValueError, match="prompt|hash"):
        build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)


def test_unapproved_guidance_flags_cannot_enable_guideline_claims(workspace):
    repo, _, _, bundle, _ = workspace
    path = repo / "config/medical_review/guidance_registry.json"
    guidance = json.loads(path.read_text())
    guidance["packs"][0]["approved"] = True
    guidance["packs"][0]["available"] = True
    write_json(path, guidance)
    with pytest.raises(ValueError, match="verified sources"):
        build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)


def test_unresolved_comparison_uses_profile_union(workspace):
    _, _, _, bundle, _ = workspace
    bundle["comparisons"] = [
        {"comparison_id": "unclear-aim", "study_id": "synthetic", "profile_ids": ["other"]}
    ]
    plan = build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], ROOT)
    assert {"trial.assignment", "prediction.leakage", "diagnosis.reference_standard"} <= {
        c["check_id"] for c in plan["checks"]
    }
    assert all(c["applicability"] == "unknown" for c in plan["checks"])


def test_comparison_cannot_borrow_required_source_from_other_report(workspace):
    repo, _, _, bundle, _ = workspace
    first = bundle["reports"][0]["report_id"]
    bundle["reports"].append({"report_id": "other-report", "study_ids": ["synthetic"]})
    supplement = copy.deepcopy(bundle["documents"][0])
    supplement["role"] = "sap"
    supplement["report_ids"] = ["other-report"]
    bundle["documents"].append(supplement)
    bundle["comparisons"] = [
        {
            "comparison_id": "trial-effect",
            "study_id": "synthetic",
            "report_ids": [first],
            "profile_ids": ["clinical_trial"],
        }
    ]
    plan = build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)
    check = next(c for c in plan["checks"] if c["check_id"] == "trial.prespecification")
    assert check["required_source_gaps"]
    assert check["verification_available"] is False


def test_planned_override_cannot_silently_disappear(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"].append(
        {
            "check_id": "invented.check",
            "study_id": "synthetic",
            "comparison_id": None,
            "applicability": "applicable",
            "rationale": "Operator requested this check.",
        }
    )
    with pytest.raises(ValueError, match="planned|catalogue|scope"):
        build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)


def test_text_source_has_no_invented_page_count(workspace):
    repo, _, _, bundle, _ = workspace
    source = structural_preflight(repo, bundle)["sources"][0]
    assert source["page_count"] is None
    assert source["pages_with_text"] is None
    assert source["extracted_units"] == 1


def test_specialist_interpretation_cannot_cite_another_study(workspace):
    _, _, _, bundle, _ = workspace
    bundle["studies"].append({"study_id": "unrelated"})
    fields = {
        "unrelated": {
            "assignment": {
                "interpretations": [
                    {
                        "value": "random assignment",
                        "rationale": "Proposed interpretation.",
                        "evidence_ids": [bundle["evidence"][0]["evidence_id"]],
                    }
                ]
            }
        }
    }
    with pytest.raises(ValueError, match="scope|mapping"):
        build_study_context(bundle, fields)


@pytest.mark.parametrize(
    "design", ["clinical_trial", "observational_rwd", "prediction_model", "diagnostic_accuracy"]
)
def test_claim_interval_is_conditional_in_existing_inference_review(workspace, design):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = []
    plan = build_review_plan(bundle, build_study_context(bundle), [design], repo)
    rows = {row["check_id"]: row for row in plan["checks"]}
    row = rows["inference.claim_interval"]
    assert row["reviewer"] == rows["inference.effects"]["reviewer"]
    assert row["applicability"] == "unknown"
    assert row["execution"] == "not_requested"
    assert row["assessment"] == "not_assessed"
    assert plan["model_calls"] == 0
    catalogue = json.loads((repo / "config/medical_review/check_catalogue.json").read_bytes())
    assert catalogue["version"] == "3"
    assert len(catalogue["checks"]) == 43
    assert catalogue["rule_provenance"]["claim_interval"]["doi"] == "10.1515/spp-2015-0001"
    prompt = (repo / "prompts/medical_review/inference.txt").read_text()
    assert row["question"] in prompt and row["safeguard"] in prompt


def test_claim_interval_does_not_demand_observed_results_from_protocol(workspace):
    repo, _, _, bundle, _ = workspace
    bundle["documents"][0]["role"] = "protocol"
    rows = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "protocol"], repo
    )
    row = next(row for row in rows["checks"] if row["check_id"] == "inference.claim_interval")
    assert row["applicability"] == "not_applicable"
    assert row["required_source_gaps"] == []
    assert row["execution"] == "not_requested"
    assert "protocol" in row["question"].lower()


def test_registered_claim_interval_rule_matches_comparator(workspace):
    from research_project.medical_review.claim_interval import RULE_VERSION

    repo, *_ = workspace
    catalogue = json.loads((repo / "config/medical_review/check_catalogue.json").read_bytes())
    assert catalogue["rule_provenance"]["claim_interval"]["rule_version"] == RULE_VERSION


@pytest.mark.parametrize("override", ["unknown", "applicable", "not_applicable"])
def test_protocol_stage_governs_interval_check_even_with_an_operator_override(workspace, override):
    repo, _, _, bundle, _ = workspace
    bundle["planned_checks"] = [
        {
            "study_id": "synthetic",
            "check_id": "inference.claim_interval",
            "applicability": override,
            "rationale": "Earlier operator assessment.",
        }
    ]
    plan = build_review_plan(
        bundle, build_study_context(bundle), ["clinical_trial", "protocol"], repo
    )
    row = next(row for row in plan["checks"] if row["check_id"] == "inference.claim_interval")
    assert row["applicability"] == "not_applicable"
    assert row["review_stage"] == "protocol"
    assert "protocol" in row["question"].lower()


@pytest.mark.parametrize("reviewed", [False, True])
def test_interval_verification_availability_respects_shared_source_mapping(workspace, reviewed):
    repo, _, _, bundle, _ = workspace
    bundle["studies"].append({"study_id": "second"})
    bundle["reports"].append(
        {"report_id": "shared", "study_ids": ["synthetic", "second"], "mapping_reviewed": reviewed}
    )
    bundle["documents"][0]["report_ids"].append("shared")
    plan = build_review_plan(bundle, build_study_context(bundle), ["clinical_trial"], repo)
    rows = [row for row in plan["checks"] if row["check_id"] == "inference.claim_interval"]
    assert len(rows) == 2
    for row in rows:
        assert row["verification_available"] is reviewed
        assert row["required_source_gaps"] == ([] if reviewed else [["manuscript"]])
        assert bundle["documents"][0]["source_version_id"] in row["source_version_ids"]
