"""Synthetic tests of report presentation, evidence accounting and independent review."""

import copy

import pytest
from support.claim_interval_review import interval_run

from research_project.medical_review.audit import load_dossier, record_human_disposition
from research_project.medical_review.reporting import build_report_model, validate_report_model


def section(markdown, heading):
    return markdown.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def test_unlinked_interval_concern_keeps_human_decision_separate_from_source_review(workspace):
    repo, *_ = workspace
    run = interval_run(workspace)
    dossier = load_dossier(repo, run)
    model = build_report_model(repo, dossier)
    [result] = model["claim_interval_results"]
    [proposal] = model["proposals"]
    assert result["classification"] == "not_established"
    assert proposal["proposal_id"] in result["proposal_ids"]
    assert model["proposal_statuses"][0]["human_status"] == "pending"
    assert model["claim_interval_input_reviews"] == []
    assert model["manual_adoption_packet"]["claim_interval_result_ids"] == [result["result_id"]]
    text = model["rendered_markdown"]
    assert section(text, "Material proposed concerns").count("### ") == 1
    block = section(text, "Claim and confidence interval")
    assert "Lower limit" in block and "Upper limit" in block
    assert "pending" in block and "Clinical threshold" in block
    assert "Open original source" in block
    assert "coverage remains unavailable" in text
    for missing in ("claim_interval_results", "claim_interval_input_reviews"):
        altered = copy.deepcopy(model)
        del altered[missing]
        with pytest.raises(ValueError):
            validate_report_model(altered, dossier)
    anchor = result["anchors"][0]
    evidence = next(
        e for e in dossier["bundle"]["evidence"] if e["evidence_id"] == anchor["evidence_id"]
    )
    record_human_disposition(
        repo,
        run,
        {
            "schema_version": "medical_human_disposition_input_v1",
            "proposal_id": proposal["proposal_id"],
            "disposition": "unresolved",
            "human_identity": "synthetic-reader",
            "date": "2026-12-11T10:00:00-07:00",
            "rationale": "Source inspected; the clinical importance remains uncertain.",
            "source_bytes_reviewed": True,
            "locators_reviewed": True,
            "supersedes": None,
            "reviewed_evidence": [
                {
                    "evidence_id": evidence["evidence_id"],
                    "source_sha256": anchor["source_sha256"],
                    "locator": evidence["locator"],
                    "raw_value": evidence["raw_value"],
                }
            ],
        },
    )
    updated = build_report_model(repo, load_dossier(repo, run))
    assert updated["proposal_statuses"][0]["human_status"] == "unresolved"
    assert updated["claim_interval_input_reviews"] == []
    assert updated["claim_interval_results"] == [result]
    assert updated["review_coverage_available"] is False


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"estimate": "5", "lo": "4", "hi": "6"}, "supported_across_interval"),
        ({"provenance": "missing", "lower": None}, "cannot_assess"),
    ],
)
def test_supported_and_missing_threshold_are_neutral(workspace, kwargs, expected):
    repo, *_ = workspace
    run = interval_run(workspace, **kwargs)
    model = build_report_model(repo, load_dossier(repo, run))
    assert model["claim_interval_results"][0]["classification"] == expected
    assert "### " not in section(model["rendered_markdown"], "Material proposed concerns")
    assert section(model["rendered_markdown"], "Claim and confidence interval")
    assert not model["review_complete"]


def test_precision_opportunity_is_optional_and_explains_what_is_supported(workspace):
    repo, *_ = workspace
    run = interval_run(
        workspace,
        claim="No conclusions can be drawn.",
        estimate="0",
        lo="-1",
        hi="1",
        interest="precision_opportunity",
        kind="excludes_benefit",
        lower=None,
        upper="3",
    )
    model = build_report_model(repo, load_dossier(repo, run))
    [row] = model["claim_interval_results"]
    assert row["classification"] == "supported_across_interval" and not row["proposal_ids"]
    text = model["rendered_markdown"]
    assert "### " not in section(text, "Material proposed concerns")
    assert "Optional discussion of precision" in section(text, "Optional improvements")
    assert "effects the interval can exclude" in section(text, "Claim and confidence interval")


@pytest.mark.parametrize("lo,material_headings", [("0.5", 1), ("4", 0), ("3", 0)])
def test_overlapping_linked_proposals_share_one_concern_without_losing_sources(
    workspace, lo, material_headings
):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.medical_review_fixtures import write_json

    from research_project.medical_review.audit import verify_review
    from research_project.medical_review.importer import import_reviewer

    repo, bundle_path, incoming, _, upstream = workspace
    req = attach_claim_fixture(workspace, lo=lo, hi="6")
    base = upstream["findings"][0]
    base["claim_text"] = req["claim"]
    base["source_objects"][0]["text_quote"] = req["claim_source"]["quote"]
    base["claim_evidence_links"][0]["claim_text"] = req["claim"]
    base["finding_summary"] = "The importance of this effect is uncertain."
    duplicate = copy.deepcopy(base)
    duplicate.update(
        id="broad-finding",
        finding_summary="Clinical importance may be overstated.",
        suggested_fix="Describe the range of effects.",
    )
    upstream["findings"].append(duplicate)
    write_json(incoming, upstream)
    source = import_reviewer(repo, bundle_path, incoming, profiles=["clinical_trial"])
    proposals = load_dossier(repo, source)["proposals"]
    path = write_json(
        bundle_path.with_name("explicit-overlap.json"),
        {
            "schema_version": "medical_verification_input_v2",
            "counterevidence": [],
            "numeric_requests": [],
            "claim_intervals": [{**req, "finding_id": p["proposal_id"]} for p in proposals],
        },
    )
    dossier = load_dossier(repo, verify_review(repo, source, path))
    model = build_report_model(repo, dossier)
    assert len(model["groups"]) == 1
    assert model["groups"][0]["proposal_ids"] == [p["proposal_id"] for p in proposals]
    assert len(model["claim_interval_results"]) == 2
    assert (
        section(model["rendered_markdown"], "Material proposed concerns").count("### ")
        == material_headings
    )
    assert all(p["human_status"] == "pending" for p in model["proposal_statuses"])
    # A different region or an unresolved citation cannot inherit this grouping.
    different = copy.deepcopy(dossier)
    different["claim_interval_results"][1]["request"]["region"]["upper"] = "99"
    assert len(build_report_model(repo, different)["groups"]) == 2
    separate = copy.deepcopy(dossier)
    separate["proposals"][1]["evidence_links"][0]["resolution"] = "unresolved"
    assert len(build_report_model(repo, separate)["groups"]) == 2

    # An associated broader finding may also cover a second, separately evidenced criticism.
    combined = copy.deepcopy(dossier)
    combined["proposals"][1]["check_ids"] = ["inference.claim_interval", "trial.assignment"]
    combined["proposals"][1]["normalized_concern"] = "Allocation used medical record parity."
    assert len(build_report_model(repo, combined)["groups"]) == 2
    assert "Allocation used medical record parity" in section(
        build_report_model(repo, combined)["rendered_markdown"], "Material proposed concerns"
    )
    # Even one broad check can cite evidence for an additional issue outside the matched interval.
    extra_source = copy.deepcopy(dossier)
    extra_source["proposals"][1]["normalized_concern"] = "Independent concern about assignment."
    extra_source["proposals"][1]["evidence_links"].append(
        {
            "resolution": "exact",
            **{
                k: extra_source["bundle"]["evidence"][0][k]
                for k in ("evidence_id", "source_version_id", "locator")
            },
        }
    )
    block = section(
        build_report_model(repo, extra_source)["rendered_markdown"], "Material proposed concerns"
    )
    assert "Independent concern about assignment" in block


def test_dedup_requires_same_exact_excerpt_or_a_genuine_whole_unit():
    import hashlib

    from research_project.medical_review.reporting import _interval_key, _interval_section

    first = "The interval excludes the stated margin."
    second = "Harms were ascertained only at discharge."
    whole = first + " " + second

    def digest(text):
        return hashlib.sha256(text.encode()).hexdigest()

    anchor = {
        "source_version_id": "source",
        "evidence_id": "unit",
        "role": "claim",
        "start_byte": 0,
        "end_byte": len(first),
        "quote": first,
    }
    p = {
        "proposal_id": "p",
        "study_id": "s",
        "comparison_id": None,
        "claim": first,
        "original": {"source_objects": [{"id": "id", "text_quote": whole}]},
        "check_ids": ["inference.effects"],
    }
    row = {
        "proposal_ids": ["p"],
        "anchors": [anchor, {**anchor, "role": "interval"}],
        "classification": "supported_across_interval",
        "rule_sha256": "r",
        "request": {
            "study_id": "s",
            "comparison_id": None,
            "claim": first,
            "context": {"purpose": "empirical_claim"},
        },
    }
    legacy = {
        "source_object_id": "id",
        "evidence_id": "unit",
        "resolution": "exact",
        "source_version_id": "source",
    }
    excerpt = {
        **legacy,
        "match_kind": "exact_excerpt",
        "start_byte": 0,
        "end_byte": len(first),
        "quote_sha256": digest(first),
    }
    other = {
        **excerpt,
        "start_byte": len(first) + 1,
        "end_byte": len(whole),
        "quote_sha256": digest(second),
    }
    for links, matches in (
        ([legacy], False),
        ([excerpt], True),
        ([other], False),
        ([excerpt, {"resolution": "unresolved"}], False),
    ):
        p["evidence_links"] = links
        assert (_interval_key(p, [row]) is not None) is matches
        assert (_interval_section([p], [row]) == "neutral") is matches
    p["evidence_links"] = [legacy]
    p["original"]["source_objects"][0]["text_quote"] = first
    assert _interval_key(p, [row]) is not None
    assert _interval_section([p], [row]) == "neutral"


@pytest.mark.parametrize(
    "problem", ["unmatched_claim", "different_parameter", "wrong_estimate", "protocol_source"]
)
def test_unassessed_transcription_is_not_attributed_to_the_manuscript(workspace, problem):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.medical_review_fixtures import write_json

    from research_project.medical_review.audit import verify_review
    from research_project.medical_review.importer import import_reviewer

    repo, bundle_path, incoming, _, upstream = workspace
    request = attach_claim_fixture(workspace)
    if problem == "unmatched_claim":
        request["claim"] = "The intervention eliminated all mortality."
    elif problem == "different_parameter":
        request["interval_scope"]["outcome"] = "hospitalization"
    elif problem == "protocol_source":
        workspace[3]["documents"][0]["role"] = "protocol"
        write_json(bundle_path, workspace[3])
    else:
        request["interval"]["estimate"] = "9000"
    write_json(incoming, {**upstream, "findings": []})
    source = import_reviewer(repo, bundle_path, incoming, profiles=["clinical_trial"])
    input_path = write_json(
        bundle_path.with_name("verify-interval.json"),
        {
            "schema_version": "medical_verification_input_v2",
            "counterevidence": [],
            "numeric_requests": [],
            "claim_intervals": [request],
        },
    )
    dossier = load_dossier(repo, verify_review(repo, source, input_path))
    assert dossier["claim_interval_results"][0]["classification"] == "cannot_assess"
    block = section(
        build_report_model(repo, dossier)["rendered_markdown"], "Claim and confidence interval"
    )
    if problem == "unmatched_claim":
        assert "### Manuscript claim" not in block
        assert "Proposed claim transcription" in block
        assert request["claim"] in block
    if problem == "different_parameter":
        assert "**Claim outcome** mortality" in block
        assert "**Interval outcome** hospitalization" in block
    if problem == "wrong_estimate":
        assert "**Reported estimate** 9000" not in block
        assert "**Proposed estimate** 9000" in block
    if problem == "protocol_source":
        assert "### Manuscript claim" not in block
        assert "Claim in cited protocol" in block


@pytest.mark.parametrize("other_review", [None, "dismissed"])
def test_interval_section_retains_an_active_human_confirmation(workspace, other_review):
    from support.claim_interval_fixtures import attach_claim_fixture
    from support.medical_review_fixtures import write_json

    from research_project.medical_review.audit import verify_review
    from research_project.medical_review.importer import import_reviewer

    repo, bundle_path, incoming, bundle, upstream = workspace
    # The exclusion of a meaningful benefit justifies an optional discussion of precision.
    request = attach_claim_fixture(
        workspace,
        estimate="0",
        lo="-1",
        hi="1",
        claim="No conclusions can be drawn.",
        kind="excludes_benefit",
        lower=None,
        upper="3",
        interest="precision_opportunity",
    )
    finding = upstream["findings"][0]
    finding["claim_text"] = request["claim"]
    finding["finding_summary"] = "Conclusions omit the exclusion of an important benefit."
    finding["source_objects"][0]["text_quote"] = request["claim"]
    finding["claim_evidence_links"][0]["claim_text"] = request["claim"]
    write_json(incoming, upstream)
    source = import_reviewer(repo, bundle_path, incoming, profiles=["clinical_trial"])
    pid = load_dossier(repo, source)["proposals"][0]["proposal_id"]
    path = write_json(
        bundle_path.with_name("precision-observation.json"),
        {
            "schema_version": "medical_verification_input_v2",
            "counterevidence": [],
            "numeric_requests": [],
            "claim_intervals": [{**request, "finding_id": pid}],
        },
    )
    checked = verify_review(repo, source, path)
    model = build_report_model(repo, load_dossier(repo, checked))
    assert finding["finding_summary"] in section(
        model["rendered_markdown"], "Optional improvements"
    )
    claim_ev = next(
        e for e in bundle["evidence"] if e["evidence_id"] == request["claim_source"]["evidence_id"]
    )
    for person, disposition in (
        ("first-reviewer", "confirmed_concern"),
        ("second-reviewer", other_review),
    ):
        if disposition is None:
            continue
        record_human_disposition(
            repo,
            checked,
            {
                "schema_version": "medical_human_disposition_input_v1",
                "proposal_id": pid,
                "human_identity": person,
                "date": "2026-12-11T12:00:00-07:00",
                "disposition": disposition,
                "rationale": "Independent appraisal of the interpretation of mortality.",
                "source_bytes_reviewed": True,
                "locators_reviewed": True,
                "supersedes": None,
                "reviewed_evidence": [
                    {k: claim_ev[k] for k in ("evidence_id", "locator", "raw_value")}
                    | {"source_sha256": bundle["documents"][0]["sha256"]}
                ],
            },
        )
    updated = build_report_model(repo, load_dossier(repo, checked))
    assert finding["finding_summary"] in section(
        updated["rendered_markdown"], "Material proposed concerns"
    )
    assert updated["proposal_statuses"][0]["human_status"] == (
        "conflicting_human_decisions" if other_review else "confirmed_concern"
    )
