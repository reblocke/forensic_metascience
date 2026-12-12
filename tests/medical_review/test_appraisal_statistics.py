from copy import deepcopy
from hashlib import sha256

import pytest
from support.appraisal_evidence_fixtures import appraisal_trial
from support.medical_review_fixtures import write_json

from research_project.inspect_sr.records import source_version_id
from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
from research_project.medical_review.appraisal_statistics import assess_statistics, method_questions
from research_project.medical_review.records import read_json


@pytest.fixture
def dossier(workspace):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace)
    bundle = read_json(bp)
    extraction = read_json(ep)
    trial = bundle["appraisal_scopes"][0]
    trial.update(
        trial_features=["cluster", "noninferiority"],
        endpoint_features=["subgroups", "competing_events", "harms"],
    )
    manuscript = bundle["documents"][0]
    text = repo / manuscript["path"]
    rules = method_questions(repo)
    content = text.read_text() + "".join(
        r[k] + ".\n" for r in rules for k in ("target", "exception", "mismatch")
    )
    text.write_text(content)
    manuscript["sha256"] = sha256(text.read_bytes()).hexdigest()
    manuscript["source_version_id"] = source_version_id("ms", manuscript["sha256"])
    result = extraction["results"][0]
    result["references"] += [
        {"source_id": "ms", "locator": f"line={i}"} for i in range(4, 4 + 3 * len(rules))
    ]
    write_json(ep, extraction)
    write_json(bp, bundle)
    return repo, *load_appraisal_evidence(repo, bp, ep)


def case(dossier, question, observed):
    repo, bundle, plan, ledger = dossier
    result = ledger["results"][0]

    def fact(value):
        source = next(e for e in ledger["evidence"] if e["raw_value"] == value + ".")
        return {"value": value, "evidence_id": source["evidence_id"], "quote": source["raw_value"]}

    return {
        "rule_id": question["rule_id"],
        "entity_id": result["result_id"],
        "target": fact(question["target"]),
        "observed": fact(observed),
        "counterevidence": [],
    }


def inputs(ledger, cases=(), intervals=()):
    return {
        "schema_version": "appraisal_statistics_input_v1",
        "ledger_id": ledger["ledger_id"],
        "method_cases": list(cases),
        "claim_intervals": list(intervals),
    }


def test_statistical_validity_has_valid_exception_and_counterevidence(dossier):
    repo, bundle, plan, ledger = dossier
    q = next(r for r in method_questions(repo) if r["rule_id"] == "spending_mean")
    c = case(dossier, q, q["exception"])

    def state():
        outcome = assess_statistics(repo, bundle, plan, ledger, inputs=inputs(ledger, [c]))
        return next(
            o for o in outcome["observations"] if o["subject_key"].startswith("spending_mean/")
        )

    assert state()["state"] == "supported"
    c = case(dossier, q, q["mismatch"])
    assert state()["state"] == "discrepant"
    sap = next(e for e in ledger["evidence"] if e["source_id"] == "sap")
    c["counterevidence"] = [{"evidence_id": sap["evidence_id"], "quote": sap["raw_value"]}]
    assert state()["state"] == "uncertain"
    c["counterevidence"][0]["quote"] = "fabricated"
    with pytest.raises(ValueError, match="literal"):
        state()


def test_empty_input_does_not_claim_qualification_or_detected_errors(dossier):
    results = assess_statistics(*dossier)
    assert results["scientific_qualification"] == "pending"
    assert all(o["state"] in {"unassessed", "supported"} for o in results["observations"])
    assert results["claim_intervals"] == []
    ledger = dossier[-1]
    bad = deepcopy(ledger)
    bad["claims"][0]["text"] = "invented"
    with pytest.raises(ValueError):
        assess_statistics(*dossier[:-1], bad)
    with pytest.raises(ValueError):
        assess_statistics(*dossier, inputs={**inputs(ledger), "execute": "r-code"})


def test_method_question_defects_and_exceptions_in_routed_scope(dossier):
    repo, bundle, plan, ledger = dossier
    probed = set()
    for q in method_questions(repo):
        selected = next(check for check in plan["checks"] if check["check_id"] == q["check_id"])
        if selected["selection"] != "selected":
            continue
        for value, state in ((q["mismatch"], "discrepant"), (q["exception"], "supported")):
            outcome = assess_statistics(
                repo, bundle, plan, ledger, inputs=inputs(ledger, [case(dossier, q, value)])
            )
            observation = outcome["observations"][0]
            assert observation["state"] == state
            assert observation["check_id"] == q["check_id"] and observation["repair"]
            assert observation["result_ids"] and observation["evidence_ids"]
        probed.add(q["rule_id"])
    assert {
        "spending_mean",
        "assignment_analysis",
        "cluster_uncertainty",
        "effect_scale",
        "subgroup_contrast",
        "margin_validity",
        "competing_death",
        "within_arm",
    } <= probed


def interval_case(workspace, **kwargs):
    from support.claim_interval_fixtures import claim_fixture

    repo = workspace[0]
    bp, ep = appraisal_trial(workspace, manuscript_only=True)
    bundle = read_json(bp)
    req, sample, _ = claim_fixture(**kwargs)
    req["comparison_id"] = "trial"
    source = bundle["documents"][0]
    path = repo / source["path"]
    lines = [e["raw_value"] for e in sample["evidence"]]
    path.write_text("\n".join(lines) + "\n")
    source["sha256"] = sha256(path.read_bytes()).hexdigest()
    source["source_version_id"] = source_version_id("ms", source["sha256"])
    write_json(bp, bundle)

    def ref(i):
        return {"source_id": "ms", "locator": f"line={i}"}

    scope = {
        "study_id": "synthetic",
        "comparison_id": "trial",
        "endpoint_id": "events",
        "analysis_id": "primary",
    }
    ci = req["interval"]
    result = {
        **scope,
        "key": "risk",
        "point_estimate": ci["estimate"],
        "units": "percentage points",
        "interval_type": ci["type"],
        "interval_level": ci["level"],
        "sidedness": ci["sides"],
        "scale": "risk_difference",
        "estimand_id": "intention to treat",
        "lower": ci["lower"],
        "upper": ci["upper"],
        "references": [ref(2)],
    }
    claim = {
        **scope,
        "key": "title",
        "text": req["claim"],
        "category": "effect",
        "certainty": req["strength"],
        "link_status": "matched",
        "result_keys": ["risk"],
        "references": [ref(1)],
        "threshold": req["region"]["lower"] or req["region"]["upper"],
        "threshold_rationale": "Sourced benchmark.",
        "threshold_references": [ref(3)],
    }
    write_json(
        ep, {"schema_version": "appraisal_extraction_v1", "results": [result], "claims": [claim]}
    )
    bundle, plan, ledger = load_appraisal_evidence(repo, bp, ep)
    for i, r in enumerate(
        [
            req["claim_source"],
            req["interval"]["source"],
            req["region"]["source"],
            req["context"]["method_source"],
        ],
        1,
    ):
        if r:
            r["evidence_id"] = next(
                e["evidence_id"] for e in ledger["evidence"] if e["locator"] == f"line={i}"
            )
    item = {
        "claim_id": ledger["claims"][0]["claim_id"],
        "result_id": ledger["results"][0]["result_id"],
        "request": req,
    }
    return (repo, bundle, plan, ledger), item


@pytest.mark.parametrize(
    ("kwargs", "classification", "state"),
    [
        ({}, "not_established", "uncertain"),
        ({"estimate": "5", "lo": "4.1", "hi": "6.2"}, "supported_across_interval", "supported"),
        ({"estimate": "0", "lo": "-1", "hi": "1"}, "incompatible_at_reported_level", "discrepant"),
        ({"strength": "qualified_possibility"}, "not_applicable", "unassessed"),
        ({"precision": "unknown"}, "cannot_assess", "unassessed"),
        (
            {
                "claim": "Our estimate was inconclusive.",
                "estimate": "0",
                "lo": "-1",
                "hi": "1",
                "lower": None,
                "upper": "3",
                "interest": "precision_opportunity",
                "kind": "excludes_benefit",
            },
            "supported_across_interval",
            "optional",
        ),
    ],
)
def test_native_interval_results_keep_calibration_and_scoped_underclaim(
    workspace, kwargs, classification, state
):
    dossier, item = interval_case(workspace, **kwargs)
    output = assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[item]))
    assert output["claim_intervals"][0]["classification"] == classification
    assert output["observations"][0]["state"] == state
    assert output["observations"][0]["claim_ids"] == [item["claim_id"]]
    assert output["claim_intervals"][0]["rule_version"] == "mccaskey_rainey_claim_interval_v2"


def test_forged_interval_source_or_other_analysis_refused(workspace):
    dossier, item = interval_case(workspace)
    altered = deepcopy(item)
    altered["request"]["interval"]["source"] = altered["request"]["region"]["source"]
    with pytest.raises(ValueError, match="reference"):
        assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[altered]))
    altered = deepcopy(item)
    altered["request"]["interval"]["estimate"] = "9"
    with pytest.raises(ValueError, match="transcription"):
        assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[altered]))


def test_automatic_method_case_requires_scoped_semantics_and_retains_competing_explanations(
    workspace,
):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace)
    x = read_json(ep)
    q = method_questions(repo)[0]
    bundle = read_json(bp)
    documents = [*bundle["documents"], *bundle["appraisal_sources"]["documents"]]
    for source_id, narrative in [
        (
            "ms",
            "The target was total spending divided by the number randomized.\n"
            "We exponentiated mean log costs and presented this as mean spending.\n",
        ),
        (
            "amend",
            "The final estimator averaged raw patient costs and used cluster-robust inference.\n",
        ),
    ]:
        document = next(d for d in documents if d["source_id"] == source_id)
        path = repo / document["path"]
        path.write_text(path.read_text() + narrative)
        document["sha256"] = sha256(path.read_bytes()).hexdigest()
        document["source_version_id"] = source_version_id(source_id, document["sha256"])
    write_json(bp, bundle)
    scope = {
        k: x["results"][0][k] for k in ("study_id", "comparison_id", "endpoint_id", "analysis_id")
    }

    def spec(field, value, key, ref):
        return {
            **scope,
            "key": key,
            "field": field,
            "status": "inferred",
            "value": value,
            "references": [ref],
        }

    x["specification"].extend(
        [
            spec(
                q["target_field"],
                q["target"],
                "cost-target",
                {"source_id": "ms", "locator": "line=4"},
            ),
            spec(
                q["observed_field"],
                q["mismatch"],
                "cost-model",
                {"source_id": "ms", "locator": "line=5"},
            ),
        ]
    )

    def rows():
        write_json(ep, x)
        bundle, plan, ledger = load_appraisal_evidence(repo, bp, ep)
        return [
            o
            for o in assess_statistics(repo, bundle, plan, ledger)["observations"]
            if o["check_id"] == q["check_id"]
        ]

    assert [r["state"] for r in rows()] == ["discrepant"]
    x["specification"].append(
        spec(
            q["observed_field"],
            q["exception"],
            "alternative",
            {"source_id": "amend", "locator": "line=2"},
        )
    )
    assert [r["state"] for r in rows()] == ["uncertain"]
    x["specification"][-1]["analysis_id"] = "other"
    assert [r["state"] for r in rows()] == ["discrepant"]


def test_risk_prediction_and_causal_claim_controls(workspace):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace, manuscript_only=True)
    bundle = read_json(bp)
    bundle["appraisal_scopes"][0].update(design="prediction", aim="prediction")
    q = next(r for r in method_questions(repo) if r["rule_id"] == "causal_prediction")
    ms = bundle["documents"][0]
    path = repo / ms["path"]
    path.write_text(
        path.read_text() + "\n".join(q[k] + "." for k in ("target", "mismatch", "exception"))
    )
    ms["sha256"] = sha256(path.read_bytes()).hexdigest()
    ms["source_version_id"] = source_version_id(ms["source_id"], ms["sha256"])
    write_json(bp, bundle)
    x = read_json(ep)
    x["results"][0]["references"].extend(
        {"source_id": "ms", "locator": f"line={i}"} for i in (4, 5, 6)
    )
    write_json(ep, x)
    dossier = (repo, *load_appraisal_evidence(repo, bp, ep))
    for value, state in ((q["mismatch"], "discrepant"), (q["exception"], "supported")):
        o = assess_statistics(*dossier, inputs=inputs(dossier[-1], [case(dossier, q, value)]))
        assert o["observations"][0]["state"] == state


def test_source_provenance_and_analysis_binding(dossier):
    repo, bundle, plan, ledger = dossier
    q = method_questions(repo)[0]
    wrong = case(dossier, q, q["mismatch"])
    wrong["entity_id"] = ledger["results"][1]["result_id"]
    with pytest.raises(ValueError, match="Observed method"):
        assess_statistics(repo, bundle, plan, ledger, inputs=inputs(ledger, [wrong]))
    directory = repo / "config/medical_review"
    metadata = read_json(directory / "appraisal_method_bibliography_v1.json")
    assert len(metadata["sources"]) == 8
    assert all(
        s["source_derived_rules"] == "pending_scientific_approval"
        and s["passage_locator"]
        and s["primary_source"]
        and s["source_license"]
        for s in metadata["sources"]
    )
    (directory / "appraisal_method_bibliography_v1.json").write_text("{}")
    with pytest.raises(ValueError, match="provenance"):
        method_questions(repo)


def test_original_estimator_and_claim_strength_cannot_be_replaced(workspace):
    dossier, item = interval_case(workspace)
    item["request"]["strength"] = "estimate_description"
    with pytest.raises(ValueError, match="strength"):
        assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[item]))
    item["request"]["strength"] = "definitive"
    item["request"]["interval_scope"]["measure"] = "risk_ratio"
    with pytest.raises(ValueError, match="linked result"):
        assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[item]))


def test_noninferiority_method_requires_timing_and_construction(workspace):
    dossier, item = interval_case(
        workspace,
        estimate="1",
        lo="-1",
        hi="3",
        kind="noninferiority",
        lower=None,
        upper="4",
        better="smaller",
        formal=True,
        provenance="prespecified_margin",
    )

    def compare():
        return assess_statistics(*dossier, inputs=inputs(dossier[-1], intervals=[item]))[
            "claim_intervals"
        ][0]

    assert compare()["classification"] == "supported_across_interval"
    item["request"]["context"]["margin_timing"] = "unknown"
    assert compare()["classification"] == "cannot_assess"


@pytest.mark.parametrize(
    ("statement", "status"),
    [
        ("Sixteen intervention participants had an event recorded by day 30.", "supported"),
        ("17 intervention participants had an event recorded by day 30.", "discrepant"),
        ("Sixteen control participants had an event recorded by day 30.", "unassessed"),
        ("Sixteen intervention participants had an infection recorded by day 30.", "unassessed"),
        ("Sixteen intervention participants had an event recorded by day 90.", "unassessed"),
        (
            "Sixteen intervention participants had an event, so the treatment was effective.",
            "unassessed",
        ),
    ],
)
def test_descriptive_count_uses_a_count_check(workspace, statement, status):
    repo = workspace[0]
    bp, ep = appraisal_trial(workspace, manuscript_only=True)
    bundle = read_json(bp)
    source = bundle["documents"][0]
    path = repo / source["path"]
    path.write_text(
        statement
        + "\nTable 2: 16 events among 100 intervention participants with observed day-30 outcome.\n"
    )
    source["sha256"] = sha256(path.read_bytes()).hexdigest()
    source["source_version_id"] = source_version_id("ms", source["sha256"])
    write_json(bp, bundle)
    scope = {
        "study_id": "synthetic",
        "comparison_id": "trial",
        "endpoint_id": "events",
        "analysis_id": "observed",
    }
    result = {
        **scope,
        "key": "table",
        "numerator": "16",
        "denominator": "100",
        "scale": "count",
        "units": "participants",
        "arm_order": ["intervention"],
        "horizon": "30 days",
        "population": "assigned intervention participants",
        "references": [{"source_id": "ms", "locator": "line=2"}],
    }
    claim = {
        **scope,
        "key": "count",
        "text": statement,
        "category": "description",
        "certainty": "reported",
        "link_status": "matched",
        "result_keys": ["table"],
        "references": [{"source_id": "ms", "locator": "line=1"}],
    }
    write_json(
        ep, {"schema_version": "appraisal_extraction_v1", "claims": [claim], "results": [result]}
    )
    _, plan, ledger = load_appraisal_evidence(repo, bp, ep)
    out = assess_statistics(repo, bundle, plan, ledger)
    assert [r["state"] for r in out["observations"]] == [status]
    record = out["observations"][0]
    assert record["check_id"] == "core.claim_evidence"
    assert record["result_ids"] == [ledger["results"][0]["result_id"]]
    assert len(record["evidence_ids"]) == 2
    assert not any(term in record["repair"].lower() for term in ("interval", "threshold", "mcid"))
