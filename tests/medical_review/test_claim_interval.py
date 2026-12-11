"""Independent expected answers for the synthetic #25 cases and matched clean controls."""

import copy

import pytest
from support.claim_interval_fixtures import claim_fixture

from research_project.medical_review.claim_interval import assess_claim, claim_schema

YES = "supported_across_interval"
MIX = "not_established"
NO = "incompatible_at_reported_level"
NA = "not_applicable"
GAP = "cannot_assess"


@pytest.mark.parametrize(
    ("args", "kwargs", "expected"),
    [
        (("5", "4", "6"), {}, YES),
        (("5", "0.5", "9.5"), {}, MIX),
        (("5", "-1", "11"), dict(kind="benefit", lower="0", provenance="effect_null"), MIX),
        (("1", "0.5", "1.5"), {}, NO),
        (("0", "-1", "1"), dict(kind="equivalence", lower="-3", upper="3"), YES),
        (("0", "-8", "8"), dict(kind="equivalence", lower="-3", upper="3"), MIX),
        (
            ("0", "-1", "1"),
            dict(strength="test_description", claim="No significant difference."),
            NA,
        ),
        (
            ("0", "-1", "1"),
            dict(
                kind="exact_null",
                lower="0",
                upper="0",
                closed=(True, True),
                provenance="effect_null",
                claim="No effect whatsoever.",
            ),
            MIX,
        ),
        (
            ("5", "0.5", "9.5"),
            dict(
                strength="estimate_description",
                claim="The estimated reduction was 5 points; importance is uncertain.",
            ),
            NA,
        ),
        (
            ("0.80", "0.72", "0.96"),
            dict(
                claim="At least a 10% reduction in mortality.",
                scale="risk_ratio",
                units="ratio",
                better="smaller",
                kind="quantitative_benefit",
                lower=None,
                upper="0.90",
                closed=(False, True),
                provenance="stated_value",
            ),
            MIX,
        ),
        (
            ("0.80", "0.72", "0.89"),
            dict(
                claim="More than a 10% reduction in mortality.",
                scale="risk_ratio",
                units="ratio",
                better="smaller",
                kind="quantitative_benefit",
                lower=None,
                upper="0.90",
                provenance="stated_value",
            ),
            YES,
        ),
        (
            ("1", "-1", "3"),
            dict(
                claim="The intervention was noninferior.",
                kind="noninferiority",
                better="smaller",
                lower=None,
                upper="4",
                formal=True,
                provenance="prespecified_margin",
            ),
            YES,
        ),
        (
            ("0", "-1", "1"),
            dict(
                claim="No conclusions can be drawn.",
                interest="precision_opportunity",
                kind="excludes_benefit",
                lower=None,
                upper="3",
            ),
            YES,
        ),
        (("1", "0.5", "1.5"), dict(kind="benefit", lower="0", provenance="effect_null"), YES),
        (("5", "0.5", "9.5"), dict(kind="benefit", lower="0", provenance="effect_null"), YES),
        (("-5", "-6", "-4"), dict(kind="important_harm", lower=None, upper="-3"), YES),
        (("0", "-1", "4"), dict(kind="equivalence", lower="-2", upper="3"), MIX),
        (("0", "-1", "4"), dict(kind="equivalence", lower="-2", upper="5"), YES),
        (("4", "3", "6"), dict(precision="exact"), MIX),
        (("4", "3", "6"), dict(precision="exact", closed=(True, False)), YES),
        (("2", "1", "3"), dict(precision="exact"), NO),
        (("2", "1", "3"), dict(precision="exact", closed=(True, False)), MIX),
        (("4", "3.0", "6.0"), {}, GAP),
        (("4", "3.01", "6.0"), {}, YES),
        (("4", "2.99", "6.0"), {}, MIX),
        (
            ("0", "-2", "1"),
            dict(strength="qualified_possibility", claim="Treatment may be beneficial."),
            NA,
        ),
        (("0", "-2", "1"), dict(strength="recommendation", claim="Consider treatment."), NA),
    ],
)
def test_concordance(args, kwargs, expected):
    req, bundle, plan = claim_fixture(*args, **kwargs)
    before = copy.deepcopy((req, bundle, plan))
    result = assess_claim(req, bundle, plan)
    assert result["classification"] == expected
    assert result["input_verification"] == "proposed_transcription"
    assert result["qualified_method_result"] is False
    assert result["request"] == req
    assert (req, bundle, plan) == before
    assert assess_claim(req, bundle, plan) == result
    if expected in {YES, MIX, NO}:
        assert result["lower_interpretation"] and result["upper_interpretation"]
        assert result["suggested_wording"]
        assert {a["role"] for a in result["anchors"]} >= {"claim", "interval"}


@pytest.mark.parametrize(
    ("parent", "key", "value"),
    [
        ("interval_scope", "contrast", "active minus control"),
        ("interval_scope", "benefit_direction", "smaller"),
        ("interval_scope", "units", "percent"),
        ("interval_scope", "measure", "hazard_ratio"),
        ("interval_scope", "outcome", "rehospitalization"),
        ("interval_scope", "population", "per protocol"),
        ("interval_scope", "horizon", "day 90"),
        ("interval_scope", "adjustment", "adjusted for age"),
        ("interval_scope", "subgroup", "over 65"),
        ("interval_scope", "analysis", "exploratory"),
        ("region", "provenance", "missing"),
        ("region", "provenance", "illustrative"),
        ("region", "provenance", "sample_size_alternative"),
        ("interval", "source", None),
        ("region", "source", None),
        ("interval", "upper", None),
        ("interval", "level", None),
        ("interval", "type", "credible"),
        ("interval", "type", "prediction"),
        ("interval", "type", "limits_of_agreement"),
        ("interval", "type", "simultaneous_band"),
        ("context", "coverage", "joint_from_marginal"),
        ("context", "coverage", "separate_subgroups"),
        ("context", "coverage", "overall_safety"),
        ("interval", "precision", "unknown"),
    ],
)
def test_unavailable_or_mismatched_evidence_is_retained(parent, key, value):
    req, bundle, plan = claim_fixture()
    req[parent][key] = value
    result = assess_claim(req, bundle, plan)
    assert result["classification"] == GAP
    assert result["reason"]


def test_sourced_positive_control_for_reversed_comparator_on_its_own_scale():
    req, bundle, plan = claim_fixture("-5", "-6", "-4", lower=None, upper="-3", better="smaller")
    for scope in ("claim_scope", "interval_scope"):
        req[scope]["contrast"] = "active minus control"
    assert assess_claim(req, bundle, plan)["classification"] == YES


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("alpha", "0.05"),
        ("margin_timing", "post_hoc"),
        ("method_source", None),
        ("construction", "unknown"),
    ],
)
def test_formal_claim_does_not_borrow_inference(key, value):
    req, bundle, plan = claim_fixture(
        "1",
        "-1",
        "3",
        lower=None,
        upper="4",
        formal=True,
        better="smaller",
        kind="noninferiority",
        provenance="prespecified_margin",
    )
    req["context"][key] = value
    assert assess_claim(req, bundle, plan)["classification"] == GAP


@pytest.mark.parametrize("change", ["extra", "wrong_scope", "unknown_id", "forged_finding_status"])
def test_reject_invalid_authority_scope_or_foreign_evidence(change):
    req, bundle, plan = claim_fixture()
    if change == "extra":
        req["human_verified"] = True
    elif change == "wrong_scope":
        req["study_id"] = "not-in-plan"
    elif change == "unknown_id":
        req["interval"]["source"]["evidence_id"] = "nonexistent"
    else:
        req["region"]["classification"] = YES
    with pytest.raises(ValueError):
        assess_claim(req, bundle, plan)


@pytest.mark.parametrize("change", ["value", "threshold", "quote", "doubled", "reversed", "label"])
def test_inexact_or_ambiguous_transcription_stays_unassessed(change):
    req, bundle, plan = claim_fixture()
    if change == "value":
        req["interval"]["lower"] = "4.5"
    if change == "threshold":
        req["region"]["lower"] = "0.1"
    if change == "quote":
        req["claim_source"]["quote"] = "Not on the page"
    if change == "doubled":
        bundle["evidence"][0]["raw_value"] *= 2
    if change == "reversed":
        req["interval"]["lower"], req["interval"]["upper"] = "9.5", "0.5"
    if change == "label":
        req["claim_scope"]["benefit_direction"] = req["interval_scope"]["benefit_direction"] = (
            "smaller"
        )
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_protocol_and_plan_gaps_are_not_manuscript_findings():
    req, bundle, plan = claim_fixture()
    plan["checks"][0]["review_stage"] = "protocol"
    assert assess_claim(req, bundle, plan)["classification"] == NA
    plan["checks"][0].update(review_stage="report", required_source_gaps=[["manuscript"]])
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_explicit_unbounded_side_is_distinct_from_missing_endpoint():
    req, bundle, plan = claim_fixture("5", "4", None)
    req["interval"]["sides"] = "lower_bound"
    assert assess_claim(req, bundle, plan)["classification"] == YES
    req["interval"]["sides"] = "two_sided"
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_schema_is_closed_at_every_object():
    def visit(schema):
        if schema.get("type") == "object":
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == set(schema["properties"])
            for child in schema["properties"].values():
                visit(child)
        for child in schema.get("anyOf", []):
            visit(child)

    schema = claim_schema()
    visit(schema)
    assert set(schema["properties"]) == set(claim_fixture()[0])


def replace_passage(req, bundle, role, text):
    anchor = req[role]["source"] if role != "method" else req["context"]["method_source"]
    row = next(e for e in bundle["evidence"] if e["evidence_id"] == anchor["evidence_id"])
    row["raw_value"] = anchor["quote"] = text


@pytest.mark.parametrize(
    ("passage", "expected"),
    [
        ("RR 0.80 (95% CI 0.72–0.96)", MIX),
        ("Mortality | RR (95% CI)\nTreatment | 0.80 (0.72–0.96)", MIX),
        ("Mortality | RR (95% CI)\nDay 30 | 0.80 (0.72–0.96)\nDay 90 | 0.70 (0.62–0.86)", GAP),
        ("OR 0.80 (95% CI 0.72–0.96)", GAP),
        ("RR 0.80 (95% CI 0.72–0.93); another bound was 0.96.", GAP),
        ("RR 0.80 (95% CI 0.72–0.960); rounding changed.", GAP),
    ],
)
def test_matching_native_scale_estimate_and_bounds_in_prose_or_a_table(passage, expected):
    req, bundle, plan = claim_fixture(
        "0.80",
        "0.72",
        "0.96",
        claim="More than a 10% reduction.",
        scale="risk_ratio",
        units="ratio",
        better="smaller",
        kind="quantitative_benefit",
        lower=None,
        upper="0.90",
        provenance="stated_value",
    )
    replace_passage(req, bundle, "interval", passage)
    assert assess_claim(req, bundle, plan)["classification"] == expected


@pytest.mark.parametrize(
    "passage",
    [
        "The clinical threshold was 5 percentage points at 3 years.",
        "The clinical threshold was 3 percent.",
        "The study was powered to detect 3 percentage points.",
    ],
)
def test_unrelated_number_unit_or_sample_size_alternative_is_not_a_threshold(passage):
    req, bundle, plan = claim_fixture()
    replace_passage(req, bundle, "region", passage)
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_source_dated_matched_tost_uses_declared_alpha():
    req, bundle, plan = claim_fixture(
        "0",
        "-1",
        "1",
        level="90",
        kind="equivalence",
        lower="-3",
        upper="3",
        formal=True,
        provenance="prespecified_margin",
    )
    req["context"]["alpha"] = "0.05"
    replace_passage(
        req,
        bundle,
        "method",
        "Prespecified equivalence TOST, one-sided alpha 0.05; equal-tailed 90% CI.",
    )
    assert assess_claim(req, bundle, plan)["classification"] == YES
    replace_passage(
        req, bundle, "method", "Post hoc equivalence TOST using alpha 0.05; equal-tailed 90% CI."
    )
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_post_hoc_vs_unjustified_and_report_opportunity():
    req, bundle, plan = claim_fixture(
        "0", "-1", "1", kind="equivalence", lower="-3", upper="3", provenance="post_hoc"
    )
    result = assess_claim(req, bundle, plan)
    assert result["classification"] == YES
    assert any("exploratory" in x for x in result["limitations"])
    req["context"]["formal"] = True
    assert assess_claim(req, bundle, plan)["classification"] == GAP


@pytest.mark.parametrize(
    "passage",
    [
        "3 patients died; no clinical threshold was specified.",
        "The clinical threshold was 3% relative risk reduction.",
        "No threshold was specified. The observed mean was 3 percentage points.",
    ],
)
def test_unjustified_anchors_cannot_supply_clinical_thresholds(passage):
    req, b, p = claim_fixture()
    replace_passage(req, b, "region", passage)
    assert assess_claim(req, b, p)["classification"] == GAP


def test_superiority_method_is_not_confirmatory_noninferiority():
    req, b, p = claim_fixture(
        "1",
        "-1",
        "3",
        kind="noninferiority",
        formal=True,
        better="smaller",
        lower=None,
        upper="4",
        provenance="prespecified_margin",
    )
    replace_passage(
        req,
        b,
        "method",
        "Superiority analysis was not prespecified, one-sided alpha 0.025, equal-tailed.",
    )
    assert assess_claim(req, b, p)["classification"] == GAP


@pytest.mark.parametrize(
    "scenario",
    [
        "overall_safety",
        "threshold_only_in_unrelated_sentence",
        "wrong_percent_label",
        "enormous_exponent",
        "registry_snapshot",
    ],
)
def test_named_fail_closed_cases(scenario):
    if scenario == "overall_safety":
        req, b, p = claim_fixture(
            claim="The intervention is safe.", kind="excludes_harm", lower="-3"
        )
    elif scenario == "registry_snapshot":
        req, b, p = claim_fixture(
            "1",
            "-1",
            "3",
            kind="noninferiority",
            formal=True,
            better="smaller",
            lower=None,
            upper="4",
            provenance="prespecified_margin",
        )
        b["documents"][0]["role"] = "registry_snapshot"
    else:
        req, b, p = claim_fixture()
        if scenario == "wrong_percent_label":
            replace_passage(
                req, b, "interval", "Estimated risk difference = 5 percent; 95% CI [0.5, 9.5]."
            )
        if scenario == "threshold_only_in_unrelated_sentence":
            replace_passage(
                req,
                b,
                "region",
                "The threshold was 5 percentage points. "
                "Treatment reduced mortality by 3 percentage points.",
            )
        if scenario == "enormous_exponent":
            req["region"]["lower"] = "1e999999999999999999999999"
    assert assess_claim(req, b, p)["classification"] == GAP


def test_unconditional_clinical_safety_does_not_swallow_specific_harm_claim():
    req, b, p = claim_fixture(
        "0",
        "-1",
        "1",
        claim="An unacceptable increase in mortality was excluded.",
        kind="excludes_harm",
        lower="-3",
    )
    assert assess_claim(req, b, p)["classification"] == YES


def test_wording_identifies_contrast_and_compatible_effects_below_benchmark():
    req, b, p = claim_fixture()
    wording = assess_claim(req, b, p)["suggested_wording"]
    assert "control minus active" in wording and "3 percentage points" in wording
    assert "smaller" in wording and "reduction" in wording


def test_overall_safety_gap_can_still_describe_one_observed_outcome():
    req, b, p = claim_fixture(
        "1", "-8", "8", claim="The intervention is safe.", kind="excludes_harm", lower="-3"
    )
    result = assess_claim(req, b, p)
    assert result["classification"] == GAP
    wording = result["suggested_wording"]
    assert "mortality" in wording and "-8 to 8" in wording
    assert "cannot establish overall safety" in wording


@pytest.mark.parametrize(
    ("claim", "kind", "scale", "bound", "closed", "expected"),
    [
        (
            "The mortality reduction was at least 3 percentage points.",
            "quantitative_benefit",
            "risk_difference",
            "3",
            True,
            YES,
        ),
        (
            "The mortality reduction was at least 3%.",
            "quantitative_benefit",
            "risk_difference",
            "3",
            True,
            GAP,
        ),
        (
            "Mortality fell, and baseline risk differed by at least 3 percentage points.",
            "quantitative_benefit",
            "risk_difference",
            "3",
            True,
            GAP,
        ),
        (
            "The reduction was 5 percentage points at day 3.",
            "quantitative_benefit",
            "risk_difference",
            "3",
            True,
            GAP,
        ),
        (
            "The reduction was at least 3 percentage points.",
            "important_benefit",
            "risk_difference",
            "3",
            True,
            GAP,
        ),
        (
            "More than a 10% reduction in mortality.",
            "quantitative_benefit",
            "risk_ratio",
            "0.90",
            False,
            YES,
        ),
        (
            "At least a 10% reduction in mortality.",
            "quantitative_benefit",
            "risk_ratio",
            "0.90",
            False,
            GAP,
        ),
        (
            "More than a 10% reduction in mortality.",
            "quantitative_benefit",
            "odds_ratio",
            "0.90",
            False,
            GAP,
        ),
        ("The RR was below 0.90.", "quantitative_benefit", "risk_ratio", "0.90", False, YES),
        ("The RR was above 0.90.", "quantitative_benefit", "risk_ratio", "0.90", False, GAP),
        (
            "More than a 10% increase in mortality.",
            "quantitative_harm",
            "risk_ratio",
            "1.10",
            False,
            YES,
        ),
        (
            "No more than a 10% reduction in mortality.",
            "quantitative_benefit",
            "risk_ratio",
            "0.90",
            False,
            GAP,
        ),
        (
            "More than a 10% reduction in absolute risk.",
            "quantitative_benefit",
            "risk_ratio",
            "0.90",
            False,
            GAP,
        ),
    ],
)
def test_claim_supplies_only_its_explicit_quantity_and_comparison(
    claim, kind, scale, bound, closed, expected
):
    additive = scale == "risk_difference"
    lower = additive or kind == "quantitative_harm"
    effect = (
        ("5", "4", "6")
        if additive
        else (("1.20", "1.12", "1.30") if lower else ("0.80", "0.72", "0.89"))
    )
    req, bundle, plan = claim_fixture(
        *effect,
        claim=claim,
        kind=kind,
        scale=scale,
        units="percentage points" if additive else "ratio",
        better="larger" if additive else "smaller",
        provenance="stated_value",
        lower=bound if lower else None,
        upper=None if lower else bound,
        closed=(closed if lower else False, False if lower else closed),
    )
    req["region"]["source"] = None
    assert assess_claim(req, bundle, plan)["classification"] == expected
    req["region"]["source"] = req["claim_source"]
    assert assess_claim(req, bundle, plan)["classification"] == expected


@pytest.mark.parametrize(
    ("source", "bound", "expected"),
    [
        (
            "The clinical threshold was 5 percentage points, and the observed difference "
            "was 3 percentage points.",
            "3",
            GAP,
        ),
        (
            "The clinical threshold was 5 percentage points, and the observed difference "
            "was 3 percentage points.",
            "5",
            NO,
        ),
        ("Published clinical thresholds ranged from 3 to 5 percentage points.", "3", GAP),
    ],
)
def test_clinical_threshold_cannot_borrow_observed_effect_or_choose_from_range(
    source, bound, expected
):
    req, bundle, plan = claim_fixture("4.0", "3.7", "4.3", lower=bound)
    replace_passage(req, bundle, "region", source)
    assert assess_claim(req, bundle, plan)["classification"] == expected


@pytest.mark.parametrize(
    ("claim", "kind", "better", "bound", "expected"),
    [
        (
            "The mortality reduction was at least 3 percentage points.",
            "quantitative_benefit",
            "smaller",
            "-3",
            YES,
        ),
        (
            "The mortality increase was at least 3 percentage points.",
            "quantitative_benefit",
            "larger",
            "3",
            GAP,
        ),
        (
            "The mortality increase was at least 3 percentage points.",
            "quantitative_harm",
            "smaller",
            "3",
            YES,
        ),
    ],
)
def test_unsigned_absolute_magnitude_uses_the_reported_subtraction(
    claim, kind, better, bound, expected
):
    positive = bound == "3"
    req, bundle, plan = claim_fixture(
        *(("5", "4", "6") if positive else ("-5", "-6", "-4")),
        claim=claim,
        kind=kind,
        better=better,
        lower=bound if positive else None,
        upper=None if positive else bound,
        closed=(positive, not positive),
        provenance="stated_value",
    )
    req["region"]["source"] = None
    assert assess_claim(req, bundle, plan)["classification"] == expected


@pytest.mark.parametrize(("side", "expected"), [("lower_bound", GAP), ("upper_bound", YES)])
def test_only_matched_one_sided_ci_can_test_noninferiority(side, expected):
    req, bundle, plan = claim_fixture(
        "1",
        "-1" if side == "lower_bound" else None,
        "3" if side == "upper_bound" else None,
        claim="Mortality met the noninferiority criterion.",
        better="smaller",
        kind="noninferiority",
        lower=None,
        upper="4",
        level="97.5",
        formal=True,
        provenance="prespecified_margin",
    )
    req["interval"]["sides"] = side
    req["context"]["construction"] = "one_sided"
    replace_passage(
        req, bundle, "method", "Prespecified noninferiority, one-sided alpha 0.025 for testing."
    )
    assert assess_claim(req, bundle, plan)["classification"] == expected


def test_equivalence_needs_documented_one_sided_alpha_for_tost():
    req, bundle, plan = claim_fixture(
        "0",
        "-1",
        "1",
        level="90",
        kind="equivalence",
        lower="-3",
        upper="3",
        formal=True,
        provenance="prespecified_margin",
    )
    req["context"]["alpha"] = "0.05"
    replace_passage(
        req,
        bundle,
        "method",
        "Prespecified equivalence with two-sided alpha 0.05 and an equal-tailed interval.",
    )
    assert assess_claim(req, bundle, plan)["classification"] == GAP


def test_unlabelled_mortality_probability_cannot_supply_a_relative_risk_interval():
    req, bundle, plan = claim_fixture(
        "0.80",
        "0.72",
        "0.89",
        claim="More than a 10% reduction in mortality.",
        scale="risk_ratio",
        units="ratio",
        better="smaller",
        kind="quantitative_benefit",
        lower=None,
        upper="0.90",
        provenance="stated_value",
    )
    replace_passage(req, bundle, "interval", "Mortality was 0.80 (95% CI 0.72–0.89).")
    assert assess_claim(req, bundle, plan)["classification"] == GAP


@pytest.mark.parametrize(("inclusive", "expected"), [(True, YES), (False, GAP)])
def test_exactly_at_sourced_inclusive_importance_boundary(inclusive, expected):
    req, b, p = claim_fixture("4", "3", "5", precision="exact", closed=(inclusive, False))
    replace_passage(
        req,
        b,
        "region",
        "The clinical criterion was a risk difference of at least "
        "3 percentage points for an important mortality reduction.",
    )
    assert assess_claim(req, b, p)["classification"] == expected


def test_relative_risk_reduction_display_is_not_a_risk_ratio():
    req, b, p = claim_fixture(
        "0.80",
        "0.72",
        "0.89",
        claim="More than a 10% reduction in mortality.",
        scale="risk_ratio",
        units="ratio",
        better="smaller",
        kind="quantitative_benefit",
        lower=None,
        upper="0.90",
        provenance="stated_value",
    )
    replace_passage(req, b, "interval", "The relative risk reduction was 0.80 (95% CI 0.72–0.89).")
    assert assess_claim(req, b, p)["classification"] == GAP


def test_clinical_boundary_operator_cannot_borrow_an_age_cutoff():
    req, b, p = claim_fixture("4", "3", "5", precision="exact", closed=(True, False))
    replace_passage(
        req,
        b,
        "region",
        "The clinical threshold was at least 3 percentage points "
        "for children below 3 years of age.",
    )
    assert assess_claim(req, b, p)["classification"] == YES
