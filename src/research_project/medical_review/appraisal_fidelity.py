"""Conditional, local fidelity comparisons between scoped extractions and generated outputs."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, localcontext
from pathlib import Path

from research_project.medical_review.appraisal_evidence_review import review_mappings
from research_project.medical_review.appraisal_routing import validate_appraisal_plan
from research_project.medical_review.records import content_hash, identity

SCOPE = ("study_id", "comparison_id", "endpoint_id")
MATCH = (
    "estimand_id",
    "arm_order",
    "population",
    "horizon",
    "units",
    "scale",
    "adjustment",
    "method",
)
COMPARABLE_FIELDS = ("numerator", "denominator", "point_estimate", "lower", "upper", "p_value")
PUBLICATION = {"manuscript", "supplement"}
GENERATED = {"analysis_output", "analysis_table", "analysis_figure"}
# Each entry describes what a sourced measurement contrast can change and a bounded repair.
MEASUREMENT = {
    "phenotype": (
        "rwd.phenotype",
        "Different operational definitions can identify different clinical conditions.",
        "Document the phenotype and compare its validation population with the study population.",
    ),
    "reference_standard": (
        "rwd.phenotype",
        "Verification or adjudication differences can change outcome classification.",
        "Describe the reference standard, reliability and masking by group.",
    ),
    "timing": (
        "rwd.capture",
        "Different observation windows can count events at different stages.",
        "Align index dates, measurement windows and eligibility for observation.",
    ),
    "linkage": (
        "rwd.capture",
        "A linkage failure can remove recorded events from one group.",
        "Report linkage yield and the distribution of unmatched records.",
    ),
    "network": (
        "rwd.capture",
        "Events outside the contributing network may be missing.",
        "Describe external care capture and assess sensitivity to incomplete observation.",
    ),
    "claims_runout": (
        "rwd.capture",
        "Different claims maturity can leave late claims unobserved by arm.",
        "Use a common adjudication cutoff and report runout and benefit coverage by arm.",
    ),
    "coverage": (
        "rwd.denominators",
        "Death, disenrollment or changing benefits can alter observable follow-up.",
        "Reconcile eligibility windows, benefit coverage and observed time for each group.",
    ),
    "count_unit": (
        "rwd.denominators",
        "Encounters, individuals and events use different denominators.",
        "Label the unit, deduplicate where appropriate and reconcile the participant denominator.",
    ),
    "surveillance": (
        "rwd.capture",
        "Differential surveillance can change measured incidence. Its direction needs evidence.",
        "Compare assessment intensity by arm, including observation outside scheduled visits.",
    ),
    "absence": (
        "rwd.capture",
        "Missing records may represent unobserved care or incomplete observation.",
        "Distinguish documented absence, observed zero and unknown status.",
    ),
    "adjudication": (
        "rwd.phenotype",
        "Differential outcome adjudication can change the estimated group contrast.",
        "Report the adjudication procedure, masking and opportunities for disagreement.",
    ),
    "spending": (
        "rwd.capture",
        "Benefit exclusions and payment maturity affect observable spending.",
        "Describe benefit scope, runout and enrollment. Distinguish missing claims from zero cost.",
    ),
    "negative_control": (
        "rwd.capture",
        "A negative control can probe capture if it shares the proposed measurement mechanism.",
        "Explain the shared capture mechanism and justify the assumption of no causal effect.",
    ),
}


def source_decimal(value):
    """Interpret the source sign for arithmetic while retaining the original display."""
    return Decimal(value.replace("−", "-"))


def _scope(row):
    return {key: row.get(key) for key in SCOPE}


def _review_state(records, reviews):
    states = {
        reviews.get(r.get("result_id") or r.get("specification_id"), "proposed") for r in records
    }
    if "disputed" in states:
        return "disputed"
    if "cannot_verify" in states:
        return "cannot_verify"
    return "source_verified" if states == {"source_verified"} else "proposed"


def _observation(
    row, check, subject, state, problem, consequence, alternative, repair, records, ev
):
    ids = list(dict.fromkeys(e for r in records for e in r["evidence_ids"]))
    return {
        **_scope(row),
        "check_id": check,
        "subject_key": subject,
        "state": state,
        "problem": problem,
        "consequence": consequence,
        "alternative": alternative,
        "repair": repair,
        "evidence_ids": ids,
        "locations": [
            {
                k: ev[e][k]
                for k in ("evidence_id", "source_id", "source_version_id", "locator", "raw_value")
            }
            for e in ids
        ],
        "result_ids": [r["result_id"] for r in records if "result_id" in r],
        "estimand_ids": list(
            dict.fromkeys(r["estimand_id"] for r in records if r.get("estimand_id"))
        ),
    }


def _different_fields(paper, output):
    differences = []
    ambiguities = []
    with localcontext() as context:
        context.prec = 80
        for field in COMPARABLE_FIELDS:
            a, b = paper.get(field), output.get(field)
            if a is None and b is None:
                continue
            if a is None or b is None:
                ambiguities.append(field)
                continue
            if a == b:
                continue
            if field == "p_value":
                ambiguities.append("p-value rounding or test convention")
                continue
            x, y = source_decimal(a), source_decimal(b)
            if x == y:
                continue
            if any(abs(n.adjusted()) > 100 or len(n.as_tuple().digits) > 64 for n in (x, y)):
                ambiguities.append(field + " numeric range")
                continue
            if field in {"point_estimate", "lower", "upper"}:
                # Bound both displays. Missing precision leaves the comparison unresolved.
                digits = [v.get("precision") for v in (paper, output)]
                if any(type(n) is not int or not 0 <= n <= 24 for n in digits):
                    ambiguities.append(field + " precision")
                    continue
                allowance = sum(Decimal(1).scaleb(-n) / 2 for n in digits)
                if abs(x - y) <= allowance:
                    continue
            differences.append(f"{field} {a} versus {b}")
    return differences, ambiguities


def _compare(paper, matches, definitions, ev, reviews, *, within=False):
    records = [paper, *matches]
    human = _review_state(records, reviews)
    state = "unassessed"
    problem = "A matching generated result is unavailable for the manuscript value."
    consequence = "The source-to-analysis comparison remains open."
    alternative = "Confirm that the output represents the same analysis, people and time window."
    repair = "Supply or identify the matching generated result and its analysis definition."
    detail = {"status": "not_evaluated", "qualified_method_result": False}
    if len(matches) > 1:
        state, problem = (
            "uncertain",
            "Multiple generated results could correspond to this manuscript value.",
        )
    elif matches:
        out = matches[0]
        missing = [k for k in MATCH if not paper.get(k) or not out.get(k)]
        different = [k for k in MATCH if paper.get(k) != out.get(k)]
        for key in ("raw_label", "footnote"):
            if paper.get(key) and out.get(key) and paper[key] != out[key]:
                different.append(key)
        for key in ("interval_type", "interval_level", "sidedness", "test"):
            if paper.get(key) != out.get(key):
                different.append(key)
        if any(paper.get(k) is not None or out.get(k) is not None for k in ("lower", "upper")):
            missing.extend(
                k
                for k in ("interval_type", "interval_level", "sidedness")
                if not paper.get(k) or not out.get(k)
            )
        if any(r.get("p_value") is not None for r in records) and not all(
            r.get("test") for r in records
        ):
            missing.append("test")
        if (
            paper.get("denominator") is not None
            and out.get("denominator") is not None
            and source_decimal(paper["denominator"]) != source_decimal(out["denominator"])
        ):
            if not (
                paper.get("raw_label")
                and paper["raw_label"] == out.get("raw_label")
                and paper.get("footnote") == out.get("footnote")
            ):
                different.append("denominator basis")
        if set(paper["evidence_ids"]) == set(out["evidence_ids"]):
            different.append("independent source locations")
        if different or missing:
            state = "uncertain"
            fields = ", ".join(dict.fromkeys([*different, *missing]))
            problem = f"The two source records have different or unresolved {fields}."
            repair = "Resolve the row definitions before comparing values."
        else:
            discrepancies, ambiguous = _different_fields(paper, out)
            if not any(
                paper.get(k) is not None and out.get(k) is not None for k in COMPARABLE_FIELDS
            ):
                ambiguous.append("comparable numeric field")
            detail.update(
                status="conditional_comparison",
                differences=discrepancies,
                ambiguous_fields=ambiguous,
                rounding_assumption="Conventional nearest rounding when precision is declared.",
            )
            if discrepancies:
                where = "Within the manuscript" if within else "Manuscript versus generated output"
                state, problem = "discrepant", where + ": " + "; ".join(discrepancies) + "."
                consequence = (
                    "The two displayed values imply different results for the stated analysis."
                )
                repair = "Trace the value to the current output and correct the value or label."
                relevant = [
                    s
                    for s in definitions
                    if s["field"] in {"outcome_definition", "analysis_definition", "missingness"}
                    and s["status"] == "verbatim"
                    and s.get("analysis_id") in {None, paper["analysis_id"]}
                ]
                if relevant:
                    records.extend(relevant)
                    repair += " Check the documented definition: " + " ".join(
                        s["value"] for s in relevant
                    )
            elif ambiguous:
                state, problem = (
                    "uncertain",
                    "The available records leave " + ", ".join(ambiguous) + " unresolved.",
                )
            else:
                state = "supported" if human == "source_verified" else "uncertain"
                problem = "The displayed values agree within their declared precision."
                consequence = "Agreement applies to these mapped records."
                repair = (
                    "Retain the source links."
                    if state == "supported"
                    else "Verify the mapped source values and labels."
                )
    if human in {"disputed", "cannot_verify"} and state != "unassessed":
        state = "uncertain"
        repair += " Resolve the recorded human mapping concern."
    obs = _observation(
        paper,
        "core.source_consistency",
        "result:" + paper["key"],
        state,
        problem,
        consequence,
        alternative,
        repair,
        records,
        ev,
    )
    return {**obs, "human_input_review": human, "deterministic_result": detail}


def _selected(plan):
    return {
        (r["study_id"], r["comparison_id"], r["endpoint_id"], r["check_id"])
        for r in plan["checks"]
        if r["selection"] == "selected"
    }


def _active(row, check, selected):
    return tuple(row.get(k) for k in SCOPE) + (check,) in selected


def _measurement(pair, specs, selected, ev, reviews):
    if not isinstance(pair, dict) or set(pair) != {"topic", "first", "second", "subject"}:
        raise ValueError(
            "Measurement pair requires a topic, two specification keys and a stable subject."
        )
    if (
        pair["topic"] not in MEASUREMENT
        or not isinstance(pair["subject"], str)
        or not pair["subject"].strip()
    ):
        raise ValueError("Invalid measurement topic or subject.")
    a, b = specs.get(pair["first"]), specs.get(pair["second"])
    if (
        not a
        or not b
        or a is b
        or _scope(a) != _scope(b)
        or a.get("analysis_id") != b.get("analysis_id")
    ):
        raise ValueError("Measurement facts require distinct records from the same scope.")
    check, consequence, repair = MEASUREMENT[pair["topic"]]
    if not _active(a, check, selected) and pair["topic"] in {
        "phenotype",
        "reference_standard",
        "timing",
        "surveillance",
        "adjudication",
        "negative_control",
    }:
        check = "core.source_consistency"
    if not _active(a, check, selected):
        return None
    fields = {
        "outcome_measurement",
        "outcome_definition",
        "follow_up",
        "missingness",
        "missing_data",
        "source_population",
        "observation_unit",
        "analysis_definition",
        "reference_standard",
        "time_zero",
        "outcome_access",
        "exposure",
    }
    if a["field"] not in fields or b["field"] != a["field"]:
        raise ValueError("Measurement prompts require two mappings of the same measurement field.")
    source_state = _review_state([a, b], reviews)
    if not all(r["status"] == "verbatim" and r["evidence_ids"] for r in (a, b)):
        state, problem = (
            "unassessed",
            "The proposed measurement comparison lacks two literal source descriptions.",
        )
    elif a["value"] == b["value"]:
        state = "supported" if source_state == "source_verified" else "uncertain"
        problem = f"The two mapped descriptions agree: {a['value']}"
    else:
        state, problem = "uncertain", f"The mapped descriptions differ: {a['value']} / {b['value']}"
    obs = _observation(
        a,
        check,
        "measurement:" + pair["subject"],
        state,
        problem,
        consequence,
        "Different follow-up requirements may be appropriate to the clinical question.",
        repair,
        [a, b],
        ev,
    )
    return {**obs, "human_input_review": source_state, "measurement_topic": pair["topic"]}


def _handoffs(repo, bundle, plan, links):
    from research_project.medical_review.audit import load_dossier

    references = []
    for link in links:
        if not isinstance(link, dict) or set(link) != {"verification_run", "handoff_id"}:
            raise ValueError("Reference an existing verification run and exact handoff ID.")
        dossier = load_dossier(repo, Path(link["verification_run"]))
        if content_hash(dossier["bundle"]) != content_hash(bundle):
            raise ValueError("Native handoff uses a different source bundle.")
        matches = [
            h for h in dossier.get("method_handoffs", []) if h["handoff_id"] == link["handoff_id"]
        ]
        if len(matches) != 1:
            raise ValueError("Native handoff not present in its verified original dossier.")
        proposal = next(
            (p for p in dossier["proposals"] if p["proposal_id"] == matches[0]["proposal_id"]), None
        )
        eligible = _selected(plan)
        if not proposal or not any(
            key[0] == proposal["study_id"]
            and key[1] == proposal.get("comparison_id")
            and key[3] == "core.source_consistency"
            for key in eligible
        ):
            raise ValueError("Native handoff falls outside the selected comparison.")
        references.append(matches[0])
    return references


def assess_fidelity(
    repo: Path, bundle: dict, plan: dict, ledger: dict, *, inputs: dict | None = None
) -> dict:
    """Reconcile one freshly validated, scoped evidence ledger without re-indexing its sources."""
    validate_appraisal_plan(repo, bundle, plan)
    body = {k: v for k, v in ledger.items() if k != "ledger_id"}
    if (
        ledger.get("schema_version") != "appraisal_evidence_v1"
        or ledger.get("bundle_sha256") != content_hash(bundle)
        or ledger.get("plan_sha256") != content_hash(plan)
        or ledger.get("ledger_id") != identity("appraisalevidence", body)
    ):
        raise ValueError(
            "Fidelity requires the intact appraisal ledger bound to this plan and bundle."
        )
    args = {} if inputs is None else inputs
    if not isinstance(args, dict) or set(args) - {
        "mapping_review",
        "measurement_pairs",
        "method_handoffs",
        "arithmetic",
        "native_summaries",
        "forensic_scope",
    }:
        raise ValueError("Unsupported fidelity input fields.")
    receipt = review_mappings(ledger, args["mapping_review"]) if "mapping_review" in args else None
    reviews = {r["record_id"]: r["disposition"] for r in (receipt or {}).get("records", [])}
    ev = {e["evidence_id"]: e for e in ledger["evidence"]}
    roles = {
        s.get("source_version_id"): s["role"]
        for s in ledger["sources"]
        if s["availability"] == "supplied"
    }
    generated = defaultdict(list)
    papers = defaultdict(list)
    selected = _selected(plan)
    planned_only = {
        tuple(s[k] for k in SCOPE) for s in plan["scopes"] if s["stage"] in {"protocol", "sap"}
    }
    for row in ledger["results"]:
        if tuple(row[k] for k in SCOPE) in planned_only:
            continue
        if not _active(row, "core.source_consistency", selected):
            continue
        kinds = {roles[ev[e]["source_version_id"]] for e in row["evidence_ids"]}
        if kinds & PUBLICATION and not kinds & GENERATED:
            # Treat locations as copies only when their substantive labels agree.
            # Different arms, models and populations need separate rows.
            key = tuple(row[k] for k in (*SCOPE, "analysis_id")) + tuple(
                tuple(row.get(k) or []) if k == "arm_order" else row.get(k) for k in MATCH
            )
            manuscript_versions = tuple(
                sorted(
                    {
                        ev[e]["source_version_id"]
                        for e in row["evidence_ids"]
                        if roles[ev[e]["source_version_id"]] in PUBLICATION
                    }
                )
            )
            papers[(*key, manuscript_versions)].append(row)
        elif kinds & GENERATED and not kinds & PUBLICATION:
            generated[tuple(row[k] for k in (*SCOPE, "analysis_id"))].append(row)
    obs = []
    for group in papers.values():
        row = group[0]
        candidates = generated[tuple(row[k] for k in (*SCOPE, "analysis_id"))]
        if len(candidates) > 1:
            exact = [c for c in candidates if all(c.get(k) == row.get(k) for k in MATCH)]
            candidates = exact or candidates
        definitions = [s for s in ledger["specification"] if _scope(s) == _scope(row)]
        comparisons = [
            _compare(row, [other], definitions, ev, reviews, within=True) for other in group[1:]
        ]
        if candidates or not comparisons:
            comparisons.append(_compare(row, candidates, definitions, ev, reviews))
        rank = {"discrepant": 0, "uncertain": 1, "unassessed": 2, "supported": 3}
        item = dict(min(comparisons, key=lambda o: rank[o["state"]]))
        if len(comparisons) > 1:
            item["problem"] = " ".join(dict.fromkeys(c["problem"] for c in comparisons))
            item["locations"] = list(
                {e["evidence_id"]: e for c in comparisons for e in c["locations"]}.values()
            )
            item["evidence_ids"] = [e["evidence_id"] for e in item["locations"]]
            item["result_ids"] = list(
                dict.fromkeys(r for c in comparisons for r in c["result_ids"])
            )
            item["human_input_review"] = _review_state([*group, *candidates], reviews)
        item["comparisons"] = [
            {
                "state": c["state"],
                "evidence_ids": c["evidence_ids"],
                "deterministic_result": c["deterministic_result"],
            }
            for c in comparisons
        ]
        scoped_versions = next(
            set(c["source_version_ids"])
            for c in plan["checks"]
            if _scope(c) == _scope(row) and c["check_id"] == "core.source_consistency"
        )
        linked_ids = set(item["evidence_ids"])
        for definition in definitions:
            if definition.get("analysis_id") != row["analysis_id"]:
                continue
            linked_ids.update(definition["evidence_ids"])
        item["source_trace"] = {}
        for stage, group_roles in {
            "manuscript": PUBLICATION,
            "generated_output": GENERATED,
            "analysis_code": {"analysis_code"},
            "data_definition": {"data_dictionary", "sap", "amendment"},
        }.items():
            locs = [
                {k: e[k] for k in ("evidence_id", "source_version_id", "source_id", "locator")}
                for e in (ev[key] for key in sorted(linked_ids))
                if roles.get(e["source_version_id"]) in group_roles
            ]
            available = any(roles.get(v) in group_roles for v in scoped_versions)
            item["source_trace"][stage] = {
                "status": "linked"
                if locs
                else ("supplied_unlinked" if available else "unavailable"),
                "locations": locs,
            }
        obs.append(item)
    from research_project.medical_review.appraisal_fidelity_text import literal_count_observations

    obs.extend(literal_count_observations(plan, ledger, obs))
    specs = {s["key"]: s for s in ledger["specification"] if s.get("key")}
    for pair in args.get("measurement_pairs", []):
        m = _measurement(pair, specs, selected, ev, reviews)
        if m:
            obs.append(m)
    from research_project.medical_review.appraisal_fidelity_arithmetic import (
        arithmetic_observations,
    )

    obs.extend(
        arithmetic_observations(bundle, plan, ledger, args.get("arithmetic", []), ev, reviews)
    )
    keys = [(tuple(o.get(k) for k in SCOPE), o["check_id"], o["subject_key"]) for o in obs]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate fidelity observation subject in one scope.")
    from research_project.medical_review.appraisal_fidelity_native import summary_references

    # Existing native input contracts own scale, item-count, precision and method qualification.
    screens = []
    known = {r["key"]: r for r in ledger["results"]}
    for screen in args.get("forensic_scope", []):
        if (
            not isinstance(screen, dict)
            or set(screen) != {"method_id", "result_key"}
            or screen["result_key"] not in known
            or screen["method_id"]
            not in {
                "scrutiny_grim_map",
                "scrutiny_grimmer_map",
                "scrutiny_debit_map",
                "scrutiny_duplicates",
                "statcheck",
            }
        ):
            raise ValueError("Invalid optional forensic scope.")
        row = known[screen["result_key"]]
        if _active(row, "core.source_consistency", selected):
            screens.append(
                {
                    **screen,
                    "result_id": row["result_id"],
                    "execution": "not_requested",
                    "applicability": "unresolved",
                    "reason": "A displayed estimate does not establish native method eligibility. "
                    "Check the measurement scale, sample size and reported precision.",
                }
            )
    return {
        "schema_version": "appraisal_fidelity_v1",
        "ledger_id": ledger["ledger_id"],
        "observations": obs,
        "coverage": ledger["coverage"],
        "mapping_review_id": (receipt or {}).get("review_id"),
        "forensic_screening": "explicit_reference"
        if args.get("method_handoffs")
        else "not_requested",
        "method_handoffs": _handoffs(repo, bundle, plan, args.get("method_handoffs", [])),
        "forensic_scope": screens,
        "native_summaries": summary_references(
            repo, plan, ledger, args.get("native_summaries", [])
        ),
        "qualification": "source-bound comparisons and conditional arithmetic",
    }
