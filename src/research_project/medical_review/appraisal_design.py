"""Offline, source-linked design reconciliation and trial reporting checklist."""

from collections import defaultdict
from datetime import date
from pathlib import Path

from research_project.medical_review.appraisal_guidance import REGISTRY, load_guidance
from research_project.medical_review.appraisal_routing import validate_appraisal_plan
from research_project.medical_review.appraisal_sources import index_sources
from research_project.medical_review.bundle import unreviewed_report_ids
from research_project.medical_review.records import content_hash, identity, read_json

SCOPE = ("study_id", "comparison_id", "endpoint_id")
PLANNED = {"protocol", "sap", "amendment", "registry_snapshot", "registry_history"}
ACTUAL = {"manuscript", "supplement", "analysis_output", "analysis_table", "analysis_figure"}
GOVERNANCE = {
    "scientific_adoption": {"adopted", "proposed", "rejected"},
    "outcome_access_timing": {"before_access", "after_access", "at_access"},
    "ethics_approval": {"approved", "pending", "not_required"},
    "disclosure": {"disclosed", "not_found_in_inspected_sources"},
}
SIGNALS = {
    "predictable_allocation": (
        "trial.assignment",
        "Predictable assignment can affect who enters each arm.",
        "Check whether recruiters could anticipate the next assignment.",
        "Describe sequence generation, concealment and recruitment order.",
    ),
    "post_assignment_selection": (
        "trial.assignment",
        "Selection after assignment can change the groups compared.",
        "Recruitment may have been independent of assignment.",
        "Report who identified eligible participants, when and with what knowledge.",
    ),
    "crossover_contamination": (
        "trial.intercurrent_events",
        "Exposure to the other strategy can alter the treatment contrast.",
        "Treatment switching can be part of a treatment-policy estimand.",
        "Relate observed switching to the estimand and analysis.",
    ),
    "implementation_fidelity": (
        "trial.alignment",
        "Differences in delivery can change what the comparison estimates.",
        "Pragmatic variation may be part of the assigned strategy.",
        "Describe intended and delivered care by arm and site.",
    ),
    "differential_follow_up": (
        "trial.alignment",
        "Different ascertainment or follow-up can change outcome comparisons.",
        "A shared, independent source may capture outcomes in both arms.",
        "Document capture sources, observation windows and losses by arm.",
    ),
}
ATTRIBUTES = {
    "population": ("target_population", "eligibility"),
    "treatment_conditions": ("exposure", "comparator"),
    "variable": ("outcome_definition", "endpoint"),
    "intercurrent_events": ("intercurrent_events", "intercurrent_event_strategy"),
    "population_summary": ("summary_measure", "effect_scale"),
}
FIELD_RULE = {
    "assignment": "trial.assignment",
    "allocation_concealment": "trial.assignment",
    "consent_timing": "trial.assignment",
    "intercurrent_events": "trial.intercurrent_events",
    "intercurrent_event_strategy": "trial.intercurrent_events",
    "sample_size_basis": "inference.sample_size",
    "interim_success_rules": "inference.sample_size",
    "outcome_definition": "trial.prespecification",
    "endpoint": "trial.prespecification",
    "prespecified_exploratory": "trial.prespecification",
    "primary_estimator": "trial.prespecification",
    "estimand": "trial.prespecification",
}


def _scope(row):
    return tuple(row.get(k) for k in SCOPE)


def _observation(scope, check, subject, state, problem, consequence, alternative, repair, evidence):
    return {
        **dict(zip(SCOPE, scope, strict=True)),
        "check_id": check,
        "subject_key": subject,
        "state": state,
        "problem": problem,
        "consequence": consequence,
        "alternative": alternative,
        "repair": repair,
        "evidence_ids": list(dict.fromkeys(evidence)),
    }


def _bind(ids, evidence, *, required=False):
    if (
        not isinstance(ids, list)
        or any(not isinstance(i, str) for i in ids)
        or len(ids) != len(set(ids))
        or not set(ids) <= evidence.keys()
        or (required and not ids)
    ):
        raise ValueError("Design assessment requires exact evidence within the authorized scope.")
    return ids


def _checklist(scope, pack, notes, sources, evidence, coverage, publications):
    """An item without a source review remains unverifiable, even when every source was indexed."""
    key = _scope(scope)
    dates = [publications.get(r) for r in scope["report_ids"]]
    edition = "publication_timing_unknown"
    if dates and all(dates):
        relative = {
            date.fromisoformat(d) >= date.fromisoformat(pack["published_on"]) for d in dates
        }
        if len(relative) == 1:
            edition = "contemporaneous_edition" if True in relative else "later_guidance"
    roles = (
        {"manuscript", "supplement"}
        if pack["stage"] == "results"
        else {"manuscript", "protocol", "supplement"}
    )
    potential = [s for s in sources if s["role"] in roles and s["availability"] != "not_applicable"]
    eligible = {s["source_version_id"] for s in potential if s["availability"] == "supplied"}
    gaps = [
        s["source_id"]
        for s in potential
        if s["availability"] != "supplied"
        or coverage[s["source_version_id"]]["status"] != "indexed"
    ]
    if not any(s["role"] != "supplement" and s["availability"] == "supplied" for s in potential):
        gaps.append("primary_document_not_supplied")
    output = []
    for item_id, item in pack["items"].items():
        note = notes.pop((*key, pack["pack"], item_id), None)
        status = "unverifiable"
        refs, seen = [], []
        rationale = "No item-level inspection supplied."
        if note is not None:
            requested = note["status"]
            if requested not in {
                "reported",
                "partial",
                "not_found",
                "not_applicable",
                "unverifiable",
            }:
                raise ValueError("Unknown reporting item assessment.")
            seen = note["inspected_source_version_ids"]
            if (
                not isinstance(seen, list)
                or len(seen) != len(set(seen))
                or not set(seen) <= eligible
            ):
                raise ValueError("Item inspection includes a source outside the reporting scope.")
            refs = _bind(
                note["evidence_ids"],
                evidence,
                required=requested in {"reported", "partial", "not_applicable"},
            )
            if any(evidence[e]["source_version_id"] not in seen for e in refs):
                raise ValueError("Reporting evidence was not in the inspected reporting sources.")
            rationale = note["rationale"]
            if not isinstance(rationale, str) or not rationale.strip():
                raise ValueError("Item inspection requires a rationale.")
            status = requested
            if requested == "not_found" and (gaps or not eligible or eligible != set(seen)):
                status = "unverifiable"
                rationale += " Some relevant sources were unavailable, unreadable or uninspected."
        output.append(
            {
                **dict(zip(SCOPE, key, strict=True)),
                **item,
                "pack": pack["pack"],
                "subject_key": f"{pack['pack']}.{item_id}",
                "doi": pack["doi"],
                "source_sha256": pack["sha256"],
                "kind": "reporting_standard",
                "edition_applicability": edition,
                "status": status,
                "rationale": rationale,
                "evidence_ids": refs,
                "inspected_source_version_ids": seen,
                "source_gaps": gaps,
                "repair": f"Check {item['topic']} in {item['section']} against item {item_id}.",
            }
        )
    return output


def _reconcile(scope, field, analysis, records, sources, evidence, facts):
    planned, actual = [], []
    for record in records:
        for eid in record["evidence_ids"]:
            e = evidence.get(eid)
            if e is None:
                raise ValueError("Specification refers to evidence outside the authorized scope.")
            d = sources[e["source_version_id"]]
            entry = {
                "source_version_id": e["source_version_id"],
                "role": d["role"],
                "date": d.get("date"),
                "date_precision": d.get("date_precision", "unknown"),
                "evidence_ids": [eid],
                "locator": e["locator"],
                "source_value": e["raw_value"],
                "value": record.get("value"),
                "mapping_status": record["status"],
                "specification_id": record["specification_id"],
                "supersedes_source_version_id": d.get("supersedes_source_version_id"),
            }
            if d["role"] in PLANNED:
                planned.append(entry)
            elif d["role"] in ACTUAL:
                actual.append(entry)
    governance = {name: {"status": "unknown", "evidence_ids": []} for name in GOVERNANCE}
    versions = {row["source_version_id"] for row in planned}
    for fact in facts:
        dimension = fact["dimension"]
        if (
            dimension not in GOVERNANCE
            or fact["status"] not in GOVERNANCE[dimension]
            or fact.get("plan_source_version_id") not in versions
        ):
            raise ValueError("Unsupported or unbound design change evidence.")
        if governance[dimension]["status"] != "unknown":
            raise ValueError("Conflicting or duplicate change governance statements.")
        governance[dimension] = {
            k: fact[k] for k in ("status", "plan_source_version_id", "evidence_ids")
        }
        _bind(fact["evidence_ids"], evidence, required=True)
    superseded = {
        r["supersedes_source_version_id"] for r in planned if r["supersedes_source_version_id"]
    }
    active = [r for r in planned if r["source_version_id"] not in superseded]

    def values(rows):
        return {r["value"] for r in rows if r["mapping_status"] == "verbatim"}

    expected, observed = values(active), values(actual)
    complete = all(r["mapping_status"] == "verbatim" for r in active + actual)
    if len(expected) > 1:
        state = "competing_source_values"
    elif scope["stage"] in {"protocol", "sap"}:
        state = "planned_only"
    elif not expected or not observed or not complete:
        state = "unverifiable"
    elif len(observed) > 1:
        state = "competing_source_values"
    elif expected != observed:
        state = "different_reported_values"
    elif superseded:
        active_versions = {r["source_version_id"] for r in active}
        adopted, timing = governance["scientific_adoption"], governance["outcome_access_timing"]
        if (
            adopted["status"] == "adopted"
            and timing["status"] == "before_access"
            and adopted["plan_source_version_id"] == timing["plan_source_version_id"]
            and adopted["plan_source_version_id"] in active_versions
        ):
            state = "documented_prospective_amendment"
        else:
            state = "amendment_timing_unverified"
    else:
        state = "matching_reported_values"
    return {
        **dict(zip(SCOPE, _scope(scope), strict=True)),
        "field": field,
        "analysis_id": analysis,
        "status": state,
        "planned": planned,
        "actual": actual,
        "governance": governance,
    }


def assess_design(repo: Path, bundle: dict, plan: dict, ledger: dict, *, inputs=None) -> dict:
    """Assess selected design checks using a bound evidence ledger and explicit local readings."""
    if index_sources(repo, bundle) != (ledger["sources"], ledger["evidence"], ledger["coverage"]):
        raise ValueError("Design ledger no longer matches the indexed source bytes.")
    return assess_loaded_design(repo, bundle, plan, ledger, inputs=inputs)


def assess_loaded_design(
    repo: Path, bundle: dict, plan: dict, ledger: dict, *, inputs=None
) -> dict:
    """Assess a ledger just produced by build_appraisal_evidence in this process."""
    validate_appraisal_plan(repo, bundle, plan)
    if (
        ledger.get("schema_version") != "appraisal_evidence_v1"
        or ledger.get("plan_sha256") != content_hash(plan)
        or ledger.get("bundle_sha256") != content_hash(bundle)
        or ledger.get("ledger_id")
        != identity("appraisalevidence", {k: v for k, v in ledger.items() if k != "ledger_id"})
    ):
        raise ValueError("Design ledger does not match the supplied plan and source bundle.")
    inputs = {} if inputs is None else inputs
    if not isinstance(inputs, dict) or set(inputs) - {
        "publication_dates",
        "reporting",
        "signals",
        "change_events",
    }:
        raise ValueError("Unsupported design assessment inputs.")
    publications = inputs.get("publication_dates", {})
    reports = {r["report_id"] for r in bundle["reports"]}
    if not isinstance(publications, dict) or not set(publications) <= reports:
        raise ValueError("Publication date must name a supplied report identity.")
    for d in publications.values():
        date.fromisoformat(d)
    notes = {}
    for note in inputs.get("reporting", []):
        key = (*_scope(note), note["pack"], note["item_id"])
        if key in notes:
            raise ValueError("Duplicate reporting item assessment.")
        notes[key] = note
    changes = defaultdict(list)
    for fact in inputs.get("change_events", []):
        changes[(*_scope(fact), fact["field"], fact.get("analysis_id"))].append(fact)
    signals = list(inputs.get("signals", []))
    packs = load_guidance(repo)
    rows = []
    checklist = []
    chronology = []
    synopsis = []
    pack_routes = []
    coverage = {c["source_version_id"]: c for c in ledger["coverage"]}
    for scope in plan["scopes"]:
        key = _scope(scope)
        checks = {
            r["check_id"]
            for r in plan["checks"]
            if _scope(r) == key
            and r["primary_domain"] == "design_reporting"
            and r["selection"] == "selected"
        }
        if not checks:
            continue
        authorized = set(scope["report_ids"]) - unreviewed_report_ids(bundle)
        sources = [
            s
            for s in ledger["sources"]
            if authorized.intersection(s["report_ids"])
            and not unreviewed_report_ids(bundle).intersection(s["report_ids"])
        ]
        source_map = {s["source_version_id"]: s for s in sources if s["availability"] == "supplied"}
        evidence = {
            e["evidence_id"]: e
            for e in ledger["evidence"]
            if e["source_version_id"] in source_map and not e["unreviewed_mapping"]
        }
        if "core.reporting" in checks:
            for pack in packs.values():
                applies = scope["design"] == "randomized" and scope["stage"] == pack["stage"]
                pack_routes.append(
                    {
                        **dict(zip(SCOPE, key, strict=True)),
                        "pack": pack["pack"],
                        "applicable": applies,
                        "reason": f"Declared design {scope['design']}, stage {scope['stage']}. "
                        f"{pack['edition']} addresses randomized trials at {pack['stage']} stage.",
                    }
                )
        if "core.reporting" in checks and scope["design"] == "randomized":
            for pack in packs.values():
                if scope["stage"] != pack["stage"]:
                    continue
                audited = _checklist(scope, pack, notes, sources, evidence, coverage, publications)
                checklist.extend(audited)
                for item in audited:
                    if item["status"] in {"partial", "not_found"}:
                        rows.append(
                            _observation(
                                key,
                                "core.reporting",
                                item["subject_key"],
                                "optional"
                                if item["edition_applicability"] == "later_guidance"
                                else "reporting_gap",
                                item["rationale"],
                                "Readers may be unable to assess the reported design.",
                                "Additional detail may appear in another source.",
                                item["repair"],
                                item["evidence_ids"],
                            )
                        )
        grouped = defaultdict(list)
        for record in ledger["specification"]:
            if _scope(record) == key:
                grouped[(record["field"], record["analysis_id"])].append(record)
        if "trial.assignment" in checks:
            for rec in [r for (f, _), rs in grouped.items() if f == "assignment" for r in rs]:
                if (
                    rec["status"] == "verbatim"
                    and rec["value"].strip().lower()
                    in {"alternation", "medical record number parity", "date of birth parity"}
                    and all(e in evidence for e in rec["evidence_ids"])
                ):
                    rule, consequence, alternative, repair = SIGNALS["predictable_allocation"]
                    if not any(
                        _scope(sig) == key and sig["signal"] == "predictable_allocation"
                        for sig in signals
                    ):
                        rows.append(
                            _observation(
                                key,
                                rule,
                                "predictable_allocation",
                                "uncertain",
                                f"The cited record describes assignment by {rec['value']}.",
                                consequence,
                                alternative,
                                repair,
                                rec["evidence_ids"],
                            )
                        )
        synopsis.append(
            {
                **dict(zip(SCOPE, key, strict=True)),
                "fields": {
                    field: [
                        {
                            "analysis_id": r["analysis_id"],
                            "status": r["status"],
                            "value": r.get("value"),
                            "evidence_ids": r["evidence_ids"],
                            "specification_id": r["specification_id"],
                        }
                        for (f, _), rs in grouped.items()
                        if f == field
                        for r in rs
                    ]
                    for field in sorted(
                        set(FIELD_RULE)
                        | {
                            "eligibility",
                            "comparator",
                            "intervention_fidelity",
                            "time_zero",
                            "estimand",
                            "assignment_unit",
                            "analysis_unit",
                            "analysis_population",
                            "missingness",
                            "missing_data",
                            "adherence",
                            "follow_up",
                            "harms_monitoring",
                            "target_population",
                            "exposure",
                            "summary_measure",
                            "harms",
                        }
                    )
                },
                "estimand_attributes": {
                    name: [
                        r["specification_id"]
                        for (field, _), rs in grouped.items()
                        if field in fields
                        for r in rs
                    ]
                    for name, fields in ATTRIBUTES.items()
                },
            }
        )
        for (field, analysis), records in grouped.items():
            rule = FIELD_RULE.get(field, "trial.alignment")
            if rule not in checks:
                continue
            row = _reconcile(
                scope,
                field,
                analysis,
                records,
                source_map,
                evidence,
                changes.pop((*key, field, analysis), []),
            )
            chronology.append(row)
            if row["status"] in {
                "different_reported_values",
                "competing_source_values",
                "amendment_timing_unverified",
            }:
                refs = [e for r in row["planned"] + row["actual"] for e in r["evidence_ids"]]
                rows.append(
                    _observation(
                        key,
                        rule,
                        f"reconcile.{field}.{analysis or 'overall'}",
                        "uncertain",
                        f"{field} reconciliation: {row['status'].replace('_', ' ')}.",
                        "The planned definition affects interpretation of the reported comparison.",
                        "Wording or a prospective amendment might explain the difference.",
                        "Check the cited versions, adoption and timing. Describe any change.",
                        refs,
                    )
                )
        for signal in list(signals):
            descriptor = SIGNALS.get(signal["signal"])
            if _scope(signal) != key or descriptor is None or descriptor[0] not in checks:
                continue
            refs = _bind(signal["evidence_ids"], evidence, required=True)
            rationale = signal["rationale"]
            if not isinstance(rationale, str) or not rationale.strip():
                raise ValueError("A design concern requires a source-specific rationale.")
            rule, consequence, alternative, repair = descriptor
            rows.append(
                _observation(
                    key,
                    rule,
                    signal["signal"],
                    "uncertain",
                    rationale,
                    consequence,
                    alternative,
                    repair,
                    refs,
                )
            )
            signals.remove(signal)
    if notes or changes or signals:
        raise ValueError("Assessment names a deferred or inapplicable stage, item, field or scope.")
    return {
        "schema_version": "appraisal_design_v1",
        "ledger_id": ledger["ledger_id"],
        "observations": rows,
        "design_synopsis": synopsis,
        "chronology": chronology,
        "reporting_checklist": checklist,
        "guidance_applicability": pack_routes,
        "unavailable_packs": read_json(repo / REGISTRY)["unavailable"],
        "assessment_basis": "source_linked_proposals_pending_semantic_verification",
        "official_risk_of_bias_judgment": None,
        "regulatory_compliance": None,
    }


if __name__ == "__main__":
    import argparse
    import json

    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import PRIVATE_SOURCES, private_path

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--bundle", type=Path, required=True)
    cli.add_argument("--extraction", type=Path)
    cli.add_argument("--assessment", type=Path)
    args = cli.parse_args()
    repo = Path(__file__).resolve().parents[3]
    bundle, plan, ledger = load_appraisal_evidence(
        repo, args.bundle, args.extraction, module="design_reporting"
    )
    notes = (
        read_json(private_path(repo, args.assessment, PRIVATE_SOURCES / bundle["study_id"]))
        if args.assessment
        else None
    )
    print(
        json.dumps(
            assess_loaded_design(repo, bundle, plan, ledger, inputs=notes),
            ensure_ascii=False,
            indent=2,
        )
    )
