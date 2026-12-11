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


@pytest.mark.parametrize(("args", "kwargs", "expected"), [
    (("5", "4", "6"), {}, YES),
    (("5", "0.5", "9.5"), {}, MIX),
    (("5", "-1", "11"), dict(kind="benefit", lower="0", provenance="effect_null"), MIX),
    (("1", "0.5", "1.5"), {}, NO),
    (("0", "-1", "1"), dict(kind="equivalence", lower="-3", upper="3"), YES),
    (("0", "-8", "8"), dict(kind="equivalence", lower="-3", upper="3"), MIX),
    (("0", "-1", "1"), dict(strength="test_description", claim="No significant difference."), NA),
    (("0", "-1", "1"), dict(kind="exact_null", lower="0", upper="0", closed=(True,True),
                             provenance="effect_null", claim="No effect whatsoever."), MIX),
    (("5", "0.5", "9.5"), dict(strength="estimate_description",
                               claim="The estimated reduction was 5 points; importance is uncertain."), NA),
    (("0.80","0.72","0.96"), dict(claim="At least a 10% reduction in mortality.",
         scale="risk_ratio", units="ratio", better="smaller", kind="quantitative_benefit",
         lower=None, upper="0.90",closed=(False,True),provenance="stated_value"),MIX),
    (("0.80","0.72","0.89"), dict(claim="More than a 10% reduction in mortality.",
         scale="risk_ratio", units="ratio", better="smaller", kind="quantitative_benefit",
         lower=None, upper="0.90",provenance="stated_value"),YES),
    (("1","-1","3"), dict(claim="The intervention was noninferior.",
        kind="noninferiority",better="smaller",lower=None,upper="4",formal=True,
        provenance="prespecified_margin"), YES),
    (("0","-1","1"), dict(claim="No conclusions can be drawn.", interest="precision_opportunity",
         kind="excludes_benefit", lower=None, upper="3"), YES),
    (("1","0.5","1.5"),dict(kind="benefit",lower="0",provenance="effect_null"),YES),
    (("5","0.5","9.5"),dict(kind="benefit",lower="0",provenance="effect_null"),YES),
    (("-5","-6","-4"),dict(kind="important_harm",lower=None,upper="-3"),YES),
    (("0","-1","4"),dict(kind="equivalence",lower="-2",upper="3"),MIX),
    (("0","-1","4"),dict(kind="equivalence",lower="-2",upper="5"),YES),
    (("4","3","6"),dict(precision="exact"),MIX),
    (("4","3","6"),dict(precision="exact",closed=(True,False)),YES),
    (("2","1","3"),dict(precision="exact"),NO),
    (("2","1","3"),dict(precision="exact",closed=(True,False)),MIX),
    (("4","3.0","6.0"),{},GAP),
    (("4","3.01","6.0"),{},YES),
    (("4","2.99","6.0"),{},MIX),
    (("0","-2","1"),dict(strength="qualified_possibility",claim="Treatment may be beneficial."),NA),
    (("0","-2","1"),dict(strength="recommendation",claim="Consider treatment."),NA),
])
def test_concordance(args, kwargs, expected):
    req,bundle,plan=claim_fixture(*args,**kwargs)
    before=copy.deepcopy((req,bundle,plan))
    result=assess_claim(req,bundle,plan)
    assert result["classification"]==expected
    assert result["input_verification"]=="proposed_transcription"
    assert result["qualified_method_result"] is False
    assert result["request"]==req
    assert (req,bundle,plan)==before
    assert assess_claim(req,bundle,plan)==result
    if expected in {YES,MIX,NO}:
        assert result["lower_interpretation"] and result["upper_interpretation"]
        assert result["suggested_wording"]
        assert {a["role"] for a in result["anchors"]} >= {"claim","interval"}


@pytest.mark.parametrize(("parent","key","value"), [
    ("interval_scope","contrast","control minus active"), ("interval_scope","benefit_direction","smaller"),
    ("interval_scope","units","percent"), ("interval_scope","measure","hazard_ratio"),
    ("interval_scope","outcome","rehospitalization"), ("interval_scope","population","per protocol"),
    ("interval_scope","horizon","day 90"), ("interval_scope","adjustment","adjusted for age"),
    ("interval_scope","subgroup","over 65"), ("interval_scope","analysis","exploratory"),
    ("region","provenance","missing"), ("region","provenance","illustrative"),
    ("region","provenance","sample_size_alternative"), ("interval","source",None),
    ("region","source",None), ("interval","upper",None), ("interval","level",None),
    ("interval","type","credible"), ("interval","type","prediction"),
    ("interval","type","limits_of_agreement"), ("interval","type","simultaneous_band"),
    ("context","coverage","joint_from_marginal"), ("context","coverage","separate_subgroups"),
    ("context","coverage","overall_safety"), ("interval","precision","unknown"),
])
def test_unavailable_or_mismatched_evidence_is_retained(parent,key,value):
    req,bundle,plan=claim_fixture()
    req[parent][key]=value
    result=assess_claim(req,bundle,plan)
    assert result["classification"]==GAP
    assert result["reason"]


def test_sourced_positive_control_for_reversed_comparator_on_its_own_scale():
    req,bundle,plan=claim_fixture("-5","-6","-4",lower=None,upper="-3",better="smaller")
    for scope in ("claim_scope","interval_scope"):
        req[scope]["contrast"]="control minus active"
    assert assess_claim(req,bundle,plan)["classification"]==YES


@pytest.mark.parametrize(("key","value"),[("alpha","0.05"),("margin_timing","post_hoc"),
                                        ("method_source",None),("construction","unknown")])
def test_formal_claim_does_not_borrow_inference(key,value):
    req,bundle,plan=claim_fixture("1","-1","3",lower=None,upper="4",formal=True,
                               better="smaller",kind="noninferiority",provenance="prespecified_margin")
    req["context"][key]=value
    assert assess_claim(req,bundle,plan)["classification"]==GAP


@pytest.mark.parametrize("change",["extra","wrong_scope","unknown_id","forged_finding_status"])
def test_reject_invalid_authority_scope_or_foreign_evidence(change):
    req,bundle,plan=claim_fixture()
    if change=="extra":
        req["human_verified"]=True
    elif change=="wrong_scope":
        req["study_id"]="not-in-plan"
    elif change=="unknown_id":
        req["interval"]["source"]["evidence_id"]="nonexistent"
    else:
        req["region"]["classification"]=YES
    with pytest.raises(ValueError):
        assess_claim(req,bundle,plan)


@pytest.mark.parametrize("change",["value","threshold","quote","doubled","reversed","label"])
def test_inexact_or_ambiguous_transcription_stays_unassessed(change):
    req,bundle,plan=claim_fixture()
    if change=="value": req["interval"]["lower"]="4.5"
    if change=="threshold": req["region"]["lower"]="0.1"
    if change=="quote": req["claim_source"]["quote"]="Not on the page"
    if change=="doubled": bundle["evidence"][0]["raw_value"]*=2
    if change=="reversed": req["interval"]["lower"],req["interval"]["upper"]="9.5","0.5"
    if change=="label": req["claim_scope"]["benefit_direction"]=req["interval_scope"]["benefit_direction"]="smaller"
    assert assess_claim(req,bundle,plan)["classification"]==GAP


def test_protocol_and_plan_gaps_are_not_manuscript_findings():
    req,bundle,plan=claim_fixture()
    plan["checks"][0]["review_stage"]="protocol"
    assert assess_claim(req,bundle,plan)["classification"]==NA
    plan["checks"][0].update(review_stage="report",required_source_gaps=[["manuscript"]])
    assert assess_claim(req,bundle,plan)["classification"]==GAP


def test_explicit_unbounded_side_is_distinct_from_missing_endpoint():
    req,bundle,plan=claim_fixture("5","4",None)
    req["interval"]["sides"]="lower_bound"
    assert assess_claim(req,bundle,plan)["classification"]==YES
    req["interval"]["sides"]="two_sided"
    assert assess_claim(req,bundle,plan)["classification"]==GAP


def test_schema_is_closed_at_every_object():
    def visit(schema):
        if schema.get("type")=="object":
            assert schema["additionalProperties"] is False
            assert set(schema["required"])==set(schema["properties"])
            for child in schema["properties"].values(): visit(child)
        for child in schema.get("anyOf",[]): visit(child)
    schema=claim_schema()
    visit(schema)
    assert set(schema["properties"])==set(claim_fixture()[0])
