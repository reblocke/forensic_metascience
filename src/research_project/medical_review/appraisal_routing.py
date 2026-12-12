"""Versioned local appraisal planning. Coverage records and scoped questions share one catalogue."""

from __future__ import annotations

import hashlib
from pathlib import Path

from research_project.medical_review.bundle import unreviewed_report_ids
from research_project.medical_review.records import content_hash, identity, read_json

DOMAINS = ("data_fidelity", "design_reporting", "statistical_validity", "interpretation")
CATALOGUE_DIGEST = "11427327e9a62a35c582659e0e637edc3d23b22856b4daac09c4c3e24897597d"
AXES = {
    "design": {
        "randomized",
        "quasi_randomized",
        "observational",
        "target_trial",
        "diagnostic",
        "prediction",
        "unsupported",
    },
    "aim": {
        "causal",
        "descriptive",
        "prognostic",
        "prediction",
        "diagnostic",
        "implementation",
        "health_services",
        "economic",
        "other",
    },
    "stage": {"protocol", "sap", "results"},
    "data_sources": {"trial_specific", "ehr", "claims", "registry", "routine", "other"},
    "trial_features": {
        "cluster",
        "adaptive",
        "interim",
        "pragmatic",
        "noninferiority",
        "equivalence",
        "crossover",
    },
    "endpoint_features": {
        "time_to_event",
        "competing_events",
        "recurrent_counts",
        "spending",
        "harms",
        "subgroups",
        "heterogeneity",
    },
}
SINGLE_AXES = {"design", "aim", "stage"}
SCOPE_IDS = ("study_id", "comparison_id", "endpoint_id")


def load_appraisal_rules(repo_root: Path) -> list[dict]:
    """Validate the immutable version and join each rule's declaration to its routing expression."""
    directory = repo_root / "config/medical_review"
    path = directory / "appraisal_rules_v1.json"
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != CATALOGUE_DIGEST:
        raise ValueError("Appraisal rule provenance mismatch.")
    catalogue = read_json(path)
    if catalogue["schema_version"] != "medical_appraisal_catalogue_v1":
        raise ValueError("Unsupported appraisal rule catalogue.")
    for filename, digest in catalogue["source_hashes"].items():
        source = directory / filename
        if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError("Appraisal rule source provenance mismatch.")
    legacy = {
        r["check_id"]: r["module"] for r in read_json(directory / "check_catalogue.json")["checks"]
    }
    rules = []
    for declaration in catalogue["checks"]:
        rule = {**catalogue["rule_defaults"], **declaration}
        rule["applicability_expression"] = catalogue["conditions"][rule["applies_when"]]
        if (
            legacy.pop(rule["check_id"], None) != rule["prior_owner"]
            or rule["primary_domain"] not in DOMAINS
            or not set(rule["dependencies"]) <= set(DOMAINS) - {rule["primary_domain"]}
            or not all(
                rule[k]
                for k in (
                    "question",
                    "rationale",
                    "counterexamples",
                    "references",
                    "evidence_requirements",
                    "severity_guidance",
                    "repair",
                    "coverage_unit",
                    "version",
                    "required_source_role_groups",
                )
            )
        ):
            raise ValueError("Missing, duplicate or invalid appraisal rule ownership or metadata.")
        if any(
            ref["kind"]
            not in {
                "repository_heuristic",
                "methodological_argument",
                "reporting_standard",
                "empirical_finding",
            }
            or not ref["reference"]
            for ref in rule["references"]
        ):
            raise ValueError("Invalid appraisal rule reference.")
        for clause in rule["applicability_expression"]:
            if any(
                axis not in AXES or not values or not set(values) <= AXES[axis]
                for axis, values in clause.items()
            ):
                raise ValueError("Unsupported applicability expression.")
        rules.append(rule)
    if legacy:
        raise ValueError("Legacy checks lack appraisal ownership.")
    return rules


def _attributes(row):
    result = {}
    for key, allowed in AXES.items():
        value = row.get(key)
        if value is None:
            result[key] = "unknown" if key in SINGLE_AXES else ["unknown"]
        elif key in SINGLE_AXES:
            if not isinstance(value, str) or value not in allowed | {"unknown"}:
                raise ValueError(f"Invalid appraisal {key}.")
            result[key] = value
        else:
            if (
                not isinstance(value, list)
                or not all(isinstance(x, str) for x in value)
                or len(value) != len(set(value))
                or not set(value) <= allowed | {"unknown"}
                or ("unknown" in value and len(value) != 1)
            ):
                raise ValueError(f"Invalid or contradictory {key}; unknown must stand alone.")
            result[key] = sorted(value)
    return result


def _scopes(bundle):
    studies = {s["study_id"] for s in bundle["studies"]}
    comparisons = {c["comparison_id"]: c for c in bundle.get("comparisons", [])}
    reports = {r["report_id"]: r for r in bundle["reports"]}
    declarations = {}
    for row in bundle.get("appraisal_scopes", []):
        if not isinstance(row, dict) or set(row) - set(SCOPE_IDS) - set(AXES) - {"report_ids"}:
            raise ValueError("Unsupported appraisal scope declaration.")
        study, comparison, endpoint = key = tuple(row.get(x) for x in SCOPE_IDS)
        if study not in studies or (
            comparison is not None and comparisons.get(comparison, {}).get("study_id") != study
        ):
            raise ValueError("Appraisal scope has an unknown study or comparison.")
        if endpoint is not None and (not isinstance(endpoint, str) or not endpoint.strip()):
            raise ValueError("Invalid scoped endpoint identity.")
        if key in declarations:
            raise ValueError("Duplicate appraisal scope.")
        _attributes(row)
        declarations[key] = row

    output = []
    for study in sorted(studies):
        children = [c for c in comparisons.values() if c["study_id"] == study] or [{}]
        for child in sorted(children, key=lambda c: c.get("comparison_id", "")):
            comparison = child.get("comparison_id")
            # A study-level declaration can further scope an endpoint even without comparisons.
            endpoints = {k[2] for k in declarations if k[:2] == (study, comparison) and k[2]}
            if comparison is not None and any(
                k[0] == study and k[1] is None and k[2] for k in declarations
            ):
                raise ValueError("A study endpoint needs an explicit comparison in this bundle.")
            for endpoint in sorted(endpoints) or [None]:
                scope = dict(zip(SCOPE_IDS, (study, comparison, endpoint), strict=True))
                layers = [
                    declarations.get(key, {})
                    for key in dict.fromkeys(
                        [
                            (study, None, None),
                            (study, comparison, None),
                            (study, comparison, endpoint),
                        ]
                    )
                ]
                # A historical trial profile does not specify the allocation mechanism.
                declared = child.get("profile_ids") or bundle.get("profile_ids", [])
                tags = {}
                design_map = {
                    "diagnostic_accuracy": "diagnostic",
                    "prediction_model": "prediction",
                    "observational_rwd": "observational",
                    "systematic_review_meta_analysis": "unsupported",
                    "methods": "unsupported",
                }
                designs = {design_map.get(p, "unknown") for p in declared if p != "protocol"}
                if len(designs) == 1:
                    tags["design"] = designs.pop()
                if "protocol" in {*declared, *bundle.get("profile_ids", [])}:
                    tags["stage"] = "protocol"
                report_ids = {
                    rid for rid, report in reports.items() if study in report["study_ids"]
                }
                if child.get("report_ids"):
                    report_ids &= set(child["report_ids"])
                for layer in layers:
                    if (
                        "protocol" in {*declared, *bundle.get("profile_ids", [])}
                        and layer.get("stage") == "results"
                    ):
                        raise ValueError("Contradictory protocol and results-stage declarations.")
                    tags.update({axis: layer[axis] for axis in AXES if axis in layer})
                    if "report_ids" in layer:
                        requested = layer["report_ids"]
                        if (
                            not isinstance(requested, list)
                            or not all(isinstance(x, str) for x in requested)
                            or len(set(requested)) != len(requested)
                            or not set(requested) <= report_ids
                        ):
                            raise ValueError("Appraisal source selection exceeds its report scope.")
                        report_ids = set(requested)
                output.append({**scope, **_attributes(tags), "report_ids": sorted(report_ids)})
    return output


def _applicability(expression, scope):
    """Disjunction of clauses: known incompatibility excludes a clause, unknown retains it."""
    unresolved = False
    for clause in expression:
        outcomes = []
        for axis, accepted in clause.items():
            value = scope[axis]
            values = {value} if isinstance(value, str) else set(value)
            if values.intersection({"unknown", "unsupported"}):
                outcomes.append("unknown")
            elif values.intersection(accepted):
                outcomes.append("true")
            else:
                outcomes.append("false")
        if "false" not in outcomes:
            if "unknown" not in outcomes:
                return "applicable"
            unresolved = True
    return "unknown" if unresolved else "not_applicable"


def _sources(bundle, scope):
    unreviewed = unreviewed_report_ids(bundle)
    scoped = set(scope["report_ids"]) - unreviewed
    return [
        doc
        for doc in [*bundle["documents"], *bundle.get("appraisal_sources", {}).get("documents", [])]
        if (
            doc["availability"] == "supplied"
            and doc.get("permissions", {}).get("local_processing") is True
            and scoped.intersection(doc["report_ids"])
            and not unreviewed.intersection(doc["report_ids"])
        )
    ]


def build_appraisal_plan(repo_root: Path, bundle: dict, *, module=None, check_id=None) -> dict:
    """Plan a single offline workflow for a validated bundle; retain every scoped check's status."""
    rules = load_appraisal_rules(repo_root)
    if module is not None and module not in DOMAINS:
        raise ValueError("Unknown appraisal domain.")
    if check_id is not None and check_id not in {r["check_id"] for r in rules}:
        raise ValueError("Unknown appraisal check.")
    if module is not None and check_id is not None:
        raise ValueError("Choose one domain filter or one check filter.")
    scopes = _scopes(bundle)
    rows, questions = [], []
    overrides = {
        (r["study_id"], r.get("comparison_id"), r["check_id"]): r
        for r in bundle.get("planned_checks", [])
    }
    known_checks = {rule["check_id"] for rule in rules}
    if any(key[2] not in known_checks for key in overrides):
        raise ValueError("Unknown operator-declared appraisal check.")
    evidence = {e["evidence_id"]: e["source_version_id"] for e in bundle["evidence"]}
    for scope in scopes:
        sources = _sources(bundle, scope)
        roles = {doc["role"] for doc in sources}
        versions = sorted({doc["source_version_id"] for doc in sources})
        context = (
            bundle.get("comparison_context_fields", {}).get(scope["comparison_id"], {})
            if scope["comparison_id"]
            else bundle.get("context_fields", {}).get(scope["study_id"], {})
        )
        timing = context.get("prespecified_exploratory", {}).get("reported", {})
        has_timing = (
            timing.get("status") == "known"
            and isinstance(timing.get("value"), dict)
            and timing["value"].get("timing_relative_to_outcome_access")
            in {"before", "after", "at_access"}
            and bool(timing.get("evidence_ids"))
            and all(evidence.get(e) in versions for e in timing["evidence_ids"])
        )
        for rule in rules:
            applies = _applicability(rule["applicability_expression"], scope)
            selected = (module is None or module == rule["primary_domain"]) and (
                check_id is None or check_id == rule["check_id"]
            )
            selection = "selected" if selected else "deferred"
            reason = {
                "applicable": "Scope satisfies the rule.",
                "not_applicable": "Declared characteristics exclude the rule.",
                "unknown": "Required scope characteristics remain unresolved.",
            }[applies]
            if not selected:
                reason += " Outside requested filter."
            elif applies == "not_applicable":
                selection = "excluded"
            groups = rule["required_source_role_groups"]
            if scope["stage"] in {"protocol", "sap"}:
                groups = [
                    ["manuscript", "protocol", "sap"] if g == ["manuscript"] else g for g in groups
                ]
            gaps = [group for group in groups if not roles.intersection(group)]
            required_evidence_gaps = []
            if (
                rule["check_id"] == "trial.prespecification"
                and not has_timing
                and applies != "not_applicable"
            ):
                required_evidence_gaps.append(
                    "Source evidence dating the decision relative to outcome access."
                )
            scoped_key = (scope["study_id"], scope["comparison_id"], rule["check_id"])
            study_key = (scope["study_id"], None, rule["check_id"])
            operator_scope = overrides.get(scoped_key, overrides.get(study_key))
            if (
                operator_scope
                and operator_scope["applicability"] == "not_applicable"
                and selection == "selected"
            ):
                # A local exclusion remains visible alongside independent scientific applicability.
                selection = "deferred"
                reason += " Operator exclusion: " + operator_scope["rationale"]
            row = {k: scope[k] for k in SCOPE_IDS}
            rows.append(
                {
                    **row,
                    "check_id": rule["check_id"],
                    "primary_domain": rule["primary_domain"],
                    "applicability": applies,
                    "selection": selection,
                    "rationale": reason,
                    "operator_scope": operator_scope,
                    "required_evidence_gaps": required_evidence_gaps,
                    "required_source_role_groups": groups,
                    "required_source_gaps": gaps,
                    "source_version_ids": versions,
                    "execution": "not_requested",
                    "assessment": "cannot_verify"
                    if (gaps or required_evidence_gaps) and selection == "selected"
                    else "not_assessed",
                }
            )
            if selection == "selected":
                label = " / ".join(scope[k] for k in SCOPE_IDS if scope[k] is not None)
                questions.append(
                    f"[{label} | {rule['check_id']} | {applies}] {rule['question']} "
                    f"{rule['counterexamples']} {rule['repair']}"
                )
    record = {
        "schema_version": "medical_appraisal_plan_v1",
        "bundle_sha256": content_hash(bundle),
        "catalogue_sha256": CATALOGUE_DIGEST,
        "filter": {"module": module, "check_id": check_id},
        "scopes": scopes,
        "checks": rows,
        "prompt": "\n".join(questions),
        "model_calls": 0,
        "backend_qualified": False,
    }
    return {**record, "plan_id": identity("appraisalplan", record)}


def validate_appraisal_plan(repo_root: Path, bundle: dict, plan: dict) -> None:
    """Rebuild with the pinned rules and require exact equality before accepting a plan."""
    filters = plan.get("filter", {})
    if not isinstance(filters, dict) or set(filters) != {"module", "check_id"}:
        raise ValueError("Invalid appraisal plan filter.")
    if plan != build_appraisal_plan(repo_root, bundle, **filters):
        raise ValueError("Appraisal plan failed reconstruction.")
