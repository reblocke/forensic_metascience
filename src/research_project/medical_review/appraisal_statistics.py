"""Assess scoped method mappings and apply the existing whole-interval comparator."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from research_project.medical_review import claim_interval
from research_project.medical_review.appraisal_routing import validate_appraisal_plan
from research_project.medical_review.records import content_hash, identity, read_json

QUESTIONS_HASH = "83093ed64709c00e28f37a9bc90c9686a871b6d5c59781b2732e5a94dd0aa6ca"
BIBLIOGRAPHY_HASH = "50938f03e9f638c8dde8d8e6336d173221d8a5927ed1e68c1124a44fdf7f836f"
SCOPE = ("study_id", "comparison_id", "endpoint_id")
DOMAINS = {"statistical_validity", "interpretation"}


def method_questions(repo: Path):
    """Load the versioned questions; new reference-derived rules require separate approval."""
    path = repo / "config/medical_review/appraisal_method_questions_v1.json"
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != QUESTIONS_HASH:
        raise ValueError("Method question provenance mismatch.")
    bibliography = path.with_name("appraisal_method_bibliography_v1.json")
    if (
        bibliography.is_symlink()
        or hashlib.sha256(bibliography.read_bytes()).hexdigest() != BIBLIOGRAPHY_HASH
    ):
        raise ValueError("Method bibliography provenance mismatch.")
    return read_json(path)["rules"]


def _scope(row):
    return tuple(row.get(k) for k in SCOPE)


def _anchor(ref, lookup, check):
    if not isinstance(ref, dict) or set(ref) != {"evidence_id", "quote"}:
        raise ValueError("Expected a literal evidence reference.")
    evidence = lookup.get(ref["evidence_id"])
    quote = ref["quote"]
    if (
        evidence is None
        or evidence["source_version_id"] not in check["source_version_ids"]
        or evidence.get("unreviewed_mapping")
        or not isinstance(quote, str)
        or not quote.strip()
        or evidence["raw_value"].count(quote) != 1
    ):
        raise ValueError("A unique literal reference in the selected source scope is required.")
    return evidence


def _fact(fact, entity, check, lookup, specifications, field):
    if (
        not isinstance(fact, dict)
        or not {"value", "evidence_id", "quote"}
        <= set(fact)
        <= {"value", "evidence_id", "quote", "specification_id"}
        or not isinstance(fact["value"], str)
    ):
        raise ValueError("Unsupported method fact.")
    ref = {k: fact[k] for k in ("evidence_id", "quote")}
    _anchor(ref, lookup, check)
    spec_id = fact.get("specification_id")
    if spec_id is not None:
        spec = specifications.get(spec_id)
        if (
            spec is None
            or _scope(spec) != _scope(entity)
            or spec["field"] != field
            or spec["value"] != fact["value"]
            or spec["status"] not in {"verbatim", "inferred"}
            or fact["evidence_id"] not in spec["evidence_ids"]
            or (spec.get("analysis_id") and spec["analysis_id"] != entity.get("analysis_id"))
        ):
            raise ValueError("Method fact differs from its proposed specification.")
    elif fact["value"].casefold() not in fact["quote"].casefold():
        raise ValueError("Method fact needs literal wording or an explicit ledger interpretation.")
    return fact["value"]


def _observation(
    entity, check, subject, state, problem, consequence, alternative, repair, evidence
):
    return {
        **{k: entity[k] for k in SCOPE},
        "check_id": check,
        "subject_key": subject,
        "state": state,
        "problem": problem,
        "consequence": consequence,
        "alternative": alternative,
        "repair": repair,
        "evidence_ids": list(dict.fromkeys(evidence)),
        "claim_ids": [entity["claim_id"]] if "claim_id" in entity else [],
        "result_ids": [entity["result_id"]] if "result_id" in entity else [],
        "estimand_ids": [entity["estimand_id"]] if entity.get("estimand_id") else [],
        "input_verification": "proposed",
        "qualified_method_result": False,
    }


def _method(case, rules, entities, checks, lookup, specs):
    if not isinstance(case, dict) or set(case) != {
        "rule_id",
        "entity_id",
        "target",
        "observed",
        "counterevidence",
    }:
        raise ValueError("Unsupported method-case fields.")
    rule = rules.get(case["rule_id"])
    entity = entities.get(case["entity_id"])
    if rule is None or entity is None:
        raise ValueError("Unknown methodological question, result or claim.")
    check = checks.get((_scope(entity), rule["check_id"]))
    if check is None:
        raise ValueError("Method case is outside the selected rule or endpoint.")
    counter = case["counterevidence"]
    if not isinstance(counter, list):
        raise ValueError("Counterevidence requires a list of literal references.")
    refs = [_anchor(r, lookup, check)["evidence_id"] for r in counter]
    values = {}
    for role in ("target", "observed"):
        if case[role] is not None:
            values[role] = _fact(case[role], entity, check, lookup, specs, rule[role + "_field"])
            refs.append(case[role]["evidence_id"])
    observed = case["observed"]
    if observed is not None and "specification_id" not in observed:
        result_ids = entity.get("result_ids", [])
        authorized = set(entity["evidence_ids"])
        for result_id in result_ids:
            authorized.update(entities[result_id]["evidence_ids"])
        if observed["evidence_id"] not in authorized:
            raise ValueError(
                "Observed method must bind to this claim/result or its analysis specification."
            )
    if values.get("target") not in {None, rule["target"]} or values.get("observed") not in {
        None,
        rule["mismatch"],
        rule["exception"],
    }:
        raise ValueError("Input does not match the selected methodological question.")
    state, problem, repair = (
        "unassessed",
        "The target or analysis detail remains unresolved.",
        "Identify the source passage defining the target and the reported analysis.",
    )
    if len(values) == 2:
        if counter:
            state, problem, repair = (
                "uncertain",
                "The supplied sources support competing interpretations.",
                "Reconcile the cited passages and identify the analysis used for this result.",
            )
        elif values["observed"] == rule["exception"]:
            state, problem, repair = (
                "supported",
                f"The evidence describes {rule['exception']}.",
                "Retain the stated scope and its supporting source.",
            )
        else:
            state, problem, repair = "discrepant", rule["problem"], rule["repair"]
    consequence = (
        rule["consequence"]
        if state == "discrepant"
        else {
            "uncertain": "The available sources leave the interpretation unresolved.",
            "unassessed": "The available details do not resolve this question.",
            "supported": "The proposed mappings support this specific comparison.",
        }[state]
    )
    return _observation(
        entity,
        rule["check_id"],
        rule["rule_id"] + ("/claim/" if "claim_id" in entity else "/result/") + entity["key"],
        state,
        problem,
        consequence,
        rule["alternative"],
        repair,
        [*entity["evidence_ids"], *refs],
    )


def _automatic_cases(rules, entities, checks, ledger, explicit):
    """Match controlled, source-bound specification values; preserve conflicting readings."""
    units = {e["evidence_id"]: e for e in ledger["evidence"]}
    for entity_id, entity in entities.items():
        spec = [
            f
            for f in ledger["specification"]
            if _scope(f) == _scope(entity)
            and (f.get("analysis_id") is None or f["analysis_id"] == entity.get("analysis_id"))
            and f["status"] in {"inferred", "verbatim"}
            and f["evidence_ids"]
        ]
        for rule in rules.values():
            check = checks.get((_scope(entity), rule["check_id"]))
            if not check or (rule["rule_id"], entity_id) in explicit:
                continue
            if (check["primary_domain"] == "interpretation") != ("claim_id" in entity):
                continue

            targets = [
                f
                for f in spec
                if f["field"] == rule["target_field"] and f["value"] == rule["target"]
            ]
            actual = [
                f
                for f in spec
                if f["field"] == rule["observed_field"]
                and f["value"] in (rule["mismatch"], rule["exception"])
            ]
            if len(targets) != 1 or not actual:
                continue

            def fact(f):
                anchor = units[f["evidence_ids"][0]]
                return {
                    "value": f["value"],
                    "specification_id": f["specification_id"],
                    "quote": anchor["raw_value"],
                    "evidence_id": anchor["evidence_id"],
                }

            competing = [
                {k: v for k, v in fact(f).items() if k in {"quote", "evidence_id"}}
                for f in actual[1:]
                if f["value"] != actual[0]["value"]
            ]
            yield {
                "rule_id": rule["rule_id"],
                "entity_id": entity_id,
                "target": fact(targets[0]),
                "observed": fact(actual[0]),
                "counterevidence": competing,
            }


def _interval(row, ledger, bundle, plan, entities, checks):
    if not isinstance(row, dict) or set(row) != {"claim_id", "result_id", "request"}:
        raise ValueError("Interval comparison requires exact claim and result identities.")
    claim = entities.get(row["claim_id"], {})
    result = entities.get(row["result_id"], {})
    if (
        not claim.get("claim_id")
        or result.get("result_id") not in claim["result_ids"]
        or _scope(claim) != _scope(result)
    ):
        raise ValueError("Interval claim and result must share a declared ledger link and scope.")
    req = row["request"]
    claim_interval.validate_claim(req)
    check = checks.get((_scope(claim), claim_interval.CHECK_ID))
    if check is None:
        raise ValueError("Interval check outside selected scope.")
    if (
        req["claim"] != claim["text"]
        or req["study_id"] != claim["study_id"]
        or req["comparison_id"] != claim["comparison_id"]
        or req["finding_id"] is not None
    ):
        raise ValueError("Interval claim differs from the original ledger claim.")
    for ref, ids in [
        (req["claim_source"], claim["evidence_ids"]),
        (req["interval"]["source"], result["evidence_ids"]),
        (req["region"]["source"], claim.get("threshold_evidence_ids", [])),
    ]:
        if ref is not None and ref["evidence_id"] not in ids:
            raise ValueError(
                "Interval reference differs from linked result, claim or threshold source."
            )
    for key, value in [
        ("estimate", "point_estimate"),
        ("lower", "lower"),
        ("upper", "upper"),
        ("level", "interval_level"),
        ("type", "interval_type"),
        ("sides", "sidedness"),
    ]:
        if result.get(value) is not None and req["interval"][key] != result[value]:
            raise ValueError("Interval transcription differs from the linked result.")
    for ledger_key, native_key in (
        ("analysis_id", "analysis"),
        ("scale", "measure"),
        ("estimand_id", "estimand"),
    ):
        declared = result.get(ledger_key)
        if declared is not None and (
            not isinstance(req["interval_scope"][native_key], str)
            or declared.replace(" ", "_").casefold()
            != req["interval_scope"][native_key].replace(" ", "_").casefold()
        ):
            raise ValueError(
                "Interval scope differs from the linked result analysis, scale or estimand."
            )
    if claim.get("certainty") is not None and claim["certainty"] != req["strength"]:
        raise ValueError("Interval assertion strength differs from the linked claim.")
    for key in ("units", "horizon", "population", "adjustment"):
        if result.get(key) is not None and req["interval_scope"][key] != result[key]:
            raise ValueError("Interval interpretation differs from the linked result scope.")
    scope = next(s for s in plan["scopes"] if _scope(s) == _scope(claim))
    native_plan = {
        "checks": [
            {
                **check,
                "review_stage": "protocol" if scope["stage"] in {"protocol", "sap"} else "report",
            }
        ]
    }
    native_bundle = {**bundle, "documents": ledger["sources"], "evidence": ledger["evidence"]}
    native = claim_interval.assess_claim(req, native_bundle, native_plan)
    tag = native["classification"]
    state = {
        claim_interval.YES: "supported",
        claim_interval.MIXED: "uncertain",
        claim_interval.NO: "discrepant",
        claim_interval.GAP: "unassessed",
        claim_interval.NA: "unassessed",
    }[tag]
    if req["context"]["purpose"] == "precision_opportunity":
        state = "optional" if tag == claim_interval.YES else "unassessed"
    obs = _observation(
        claim,
        check["check_id"],
        "/".join(
            [
                "interval",
                claim["key"],
                result["key"],
                req["region"]["kind"],
                req["context"]["purpose"],
            ]
        ),
        state,
        native["reason"],
        "The interpretation depends on the stated outcome, scale and confidence procedure.",
        req["alternative"]
        or "A different estimand or justified threshold could change the interpretation.",
        native["suggested_wording"],
        native["evidence_ids"],
    )
    obs["result_ids"] = [result["result_id"]]
    return native, obs


_COUNT_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()


def _reported_count(claim, result, anchors):
    """Recognize a bounded single-arm count statement and verify its displayed scope."""
    arms = result.get("arm_order") or []
    units = result.get("units")
    horizon = re.fullmatch(r"([0-9]+) days?", str(result.get("horizon", "")), re.I)
    numerator = result.get("numerator")
    if (
        len(arms) != 1
        or not isinstance(units, str)
        or not re.fullmatch(r"[a-zA-Z]+", units)
        or not horizon
        or not isinstance(numerator, str)
        or not re.fullmatch(r"[0-9]+", numerator)
    ):
        return None
    # Restrict automatic support to one literal descriptive sentence. Complex or compound
    # claims retain their links for source review, even if they contain the correct number.
    pop = rf"{re.escape(arms[0])} {re.escape(units.rstrip('s'))}s?"
    count = r"[0-9]+|" + "|".join(_COUNT_WORDS)
    match = re.fullmatch(
        rf"(?P<n>{count}) {pop} (?:had|experienced|reported) (?:an? |at least one )?"
        rf"(?P<event>[a-z]+)(?: recorded| observed)? (?:by day |within ){horizon[1]}(?: days?)?\.?",
        claim["text"].strip(),
        re.I,
    )
    if match is None:
        return None
    event = re.escape(match["event"].removesuffix("s"))
    # A matching number elsewhere on a page cannot corroborate a count. Require a
    # separately located count of the named event in the same arm and time window.
    number = rf"(?<![.\w−+\-]){re.escape(numerator)}(?![.\w])"
    source = rf"{number}\s+{event}(?:s|es)?\b"
    time = rf"\b(?:day[- ]{horizon[1]}|{horizon[1]}[- ]days?)\b"
    if not any(
        re.search(source, line, re.I)
        and re.search(rf"\b{pop}\b", line, re.I)
        and re.search(time, line, re.I)
        for key in result["evidence_ids"]
        if key not in claim["evidence_ids"]
        for line in anchors[key]["raw_value"].splitlines()
    ):
        return None
    token = match["n"].lower()
    return int(token) if token.isdigit() else _COUNT_WORDS.index(token)


def _descriptive_observation(claim, linked, lookup):
    refs = [*claim["evidence_ids"], *(key for r in linked for key in r["evidence_ids"])]
    state, problem = "unassessed", "The descriptive count needs a matched result and source."
    consequence = (
        "The number of people or events in the stated group and time window remains unresolved."
    )
    repair = "Identify the original count, its counting unit, group and observation window."
    if len(linked) == 1 and claim["link_status"] in {"matched", "supported", "contradicted"}:
        result = linked[0]
        n = _reported_count(claim, result, lookup)
        if n is not None:
            if n == int(result["numerator"]):
                state = "supported"
                problem = f"The statement and linked result both report {n}."
                consequence = (
                    "The counts agree for the stated group and time window, given the mapped unit."
                )
                repair = "Retain the descriptive wording and the link to the source count."
            else:
                state = "discrepant"
                problem = (
                    f"The statement gives {n}. The linked source reports {result['numerator']}."
                )
                consequence = (
                    "Readers receive different counts for the stated group and time window."
                )
                repair = (
                    "Check the original count and reconcile the statement with the linked result."
                )
    observation = _observation(
        claim,
        "core.claim_evidence",
        "count/" + claim["key"],
        state,
        problem,
        consequence,
        "Counting events and counting people can differ when a participant has repeated events.",
        repair,
        refs,
    )
    observation["result_ids"] = [r["result_id"] for r in linked]
    return observation


def assess_statistics(repo: Path, bundle: dict, plan: dict, ledger: dict, *, inputs=None):
    """Appraise proposed mappings from the shared offline evidence workflow."""
    validate_appraisal_plan(repo, bundle, plan)
    if (
        ledger.get("schema_version") != "appraisal_evidence_v1"
        or ledger.get("bundle_sha256") != content_hash(bundle)
        or ledger.get("plan_sha256") != content_hash(plan)
        or ledger.get("ledger_id")
        != identity("appraisalevidence", {k: v for k, v in ledger.items() if k != "ledger_id"})
    ):
        raise ValueError("Evidence ledger or scope differs from its original identity.")
    if inputs is None:
        inputs = {
            "schema_version": "appraisal_statistics_input_v1",
            "ledger_id": ledger["ledger_id"],
            "method_cases": [],
            "claim_intervals": [],
        }
    if (
        not isinstance(inputs, dict)
        or set(inputs) != {"schema_version", "ledger_id", "method_cases", "claim_intervals"}
        or inputs["schema_version"] != "appraisal_statistics_input_v1"
        or inputs["ledger_id"] != ledger["ledger_id"]
        or not all(isinstance(inputs[k], list) for k in ("method_cases", "claim_intervals"))
    ):
        raise ValueError("Unsupported statistical appraisal input or ledger identity.")
    rules = {row["rule_id"]: row for row in method_questions(repo)}
    entities = {
        r[id_key]: r
        for group, id_key in [("results", "result_id"), ("claims", "claim_id")]
        for r in ledger[group]
    }
    checks = {
        (_scope(c), c["check_id"]): c
        for c in plan["checks"]
        if c["selection"] == "selected" and c["primary_domain"] in DOMAINS
    }
    lookup = {e["evidence_id"]: e for e in ledger["evidence"]}
    specs = {s["specification_id"]: s for s in ledger["specification"]}
    observations, native, seen = [], [], set()
    for case in inputs["method_cases"]:
        obs = _method(case, rules, entities, checks, lookup, specs)
        k = (case["rule_id"], case["entity_id"])
        if k in seen:
            raise ValueError(
                "Duplicate assessment; supply competing references as counterevidence."
            )
        seen.add(k)
        observations.append(obs)
    for case in _automatic_cases(rules, entities, checks, ledger, seen):
        observations.append(_method(case, rules, entities, checks, lookup, specs))
    for row in inputs["claim_intervals"]:
        receipt, obs = _interval(row, ledger, bundle, plan, entities, checks)
        if any(r["result_id"] == receipt["result_id"] for r in native):
            raise ValueError("Duplicate interval assessment.")
        native.append(receipt)
        observations.append(obs)
    assessed_claims = {row["claim_id"] for row in inputs["claim_intervals"]}
    for claim in ledger["claims"]:
        if claim["claim_id"] in assessed_claims:
            continue
        linked = [entities[k] for k in claim["result_ids"]]
        if (
            claim.get("category") in {"description", "descriptive", "descriptive_count"}
            and claim.get("certainty") in {"reported", "descriptive", "estimate_description"}
            and all(r.get("scale") in {"count", "event count", "participant count"} for r in linked)
        ):
            if (_scope(claim), "core.claim_evidence") in checks:
                observations.append(_descriptive_observation(claim, linked, lookup))
            continue
        if (_scope(claim), claim_interval.CHECK_ID) not in checks:
            continue
        observations.append(
            _observation(
                claim,
                claim_interval.CHECK_ID,
                "interval/" + claim["key"],
                "unassessed",
                "No linked whole-interval assessment was supplied for this claim.",
                "Support from the complete interval remains unknown.",
                "The passage may give a descriptive result or refer to another estimand.",
                "Check the linked estimate, original wording and threshold provenance.",
                claim["evidence_ids"],
            )
        )
    return {
        "schema_version": "appraisal_statistics_v1",
        "ledger_id": ledger["ledger_id"],
        "plan_sha256": content_hash(plan),
        "question_pack_sha256": QUESTIONS_HASH,
        "bibliography_sha256": BIBLIOGRAPHY_HASH,
        "source_derived_rules": "pending_scientific_approval",
        "input_sha256": content_hash(inputs),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "observations": observations,
        "claim_intervals": native,
        "scientific_qualification": "pending",
    }
