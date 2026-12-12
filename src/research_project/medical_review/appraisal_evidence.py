"""Build versioned, proposed manuscript evidence ledgers without model execution."""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from research_project.medical_review import appraisal_sources
from research_project.medical_review.bundle import _study_scope, unreviewed_report_ids
from research_project.medical_review.context import FIELDS, build_study_context
from research_project.medical_review.records import (
    PRIVATE_SOURCES,
    content_hash,
    identity,
    private_path,
    read_json,
)

SCOPE = {"study_id", "comparison_id", "endpoint_id", "analysis_id"}
COMMON = SCOPE | {"key", "references"}
SPEC_FIELDS = set(FIELDS) | {
    "allocation_concealment",
    "consent_timing",
    "interim_success_rules",
    "adherence",
    "harms_monitoring",
    "assignment_unit",
    "analysis_unit",
    "treatment_receipt",
    "causal_contrast",
    "summary_measure",
    "sample_size_basis",
    "primary_estimator",
    "adjustment",
    "variance",
    "multiplicity",
    "outcome_access_chronology",
    "intercurrent_event_strategy",
    "intervention_fidelity",
    "harms",
    "analysis_definition",
    "estimand_id",
    "endpoint",
    "exposure",
    "outcome_access",
    "missingness",
}
RESULT = {
    "estimand_id",
    "arm_order",
    "numerator",
    "denominator",
    "horizon",
    "units",
    "point_estimate",
    "scale",
    "precision",
    "interval_type",
    "interval_level",
    "sidedness",
    "lower",
    "upper",
    "test",
    "p_value",
    "adjustment",
    "source_quality",
    "raw_label",
    "footnote",
    "population",
    "method",
    "source_quality_note",
}
CLAIM = {
    "text",
    "category",
    "certainty",
    "population",
    "horizon",
    "comparator",
    "result_keys",
    "link_status",
    "threshold",
    "threshold_rationale",
    "threshold_references",
    "estimand_id",
}
NUMBER = {"point_estimate", "lower", "upper", "interval_level", "numerator", "denominator"}
DECIMAL = re.compile(r"[+−-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+−-]?[0-9]+)?")


def _string(value):
    return isinstance(value, str) and bool(value.strip())


def _rows(obj, name):
    rows = obj.get(name, [])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"Appraisal {name} must be a list of objects.")
    return rows


def _scope(row, bundle, plan):
    scope = {k: row.get(k) for k in SCOPE}
    if scope["study_id"] not in {s["study_id"] for s in bundle["studies"]} or any(
        v is not None and not _string(v) for v in scope.values()
    ):
        raise ValueError("Undeclared appraisal study or invalid scope identity.")
    reports = {r["report_id"] for r in bundle["reports"] if scope["study_id"] in r["study_ids"]}
    reports -= unreviewed_report_ids(bundle)
    if scope["comparison_id"] is not None:
        match = [
            c
            for c in bundle.get("comparisons", [])
            if c["study_id"] == scope["study_id"] and c["comparison_id"] == scope["comparison_id"]
        ]
        if not match:
            raise ValueError("Undeclared appraisal comparison.")
        if match[0].get("report_ids"):
            reports &= set(match[0]["report_ids"])
    if scope["endpoint_id"] is not None:
        matches = [
            s
            for s in plan["scopes"]
            if all(s.get(k) == scope[k] for k in ("study_id", "comparison_id", "endpoint_id"))
        ]
        if len(matches) != 1:
            raise ValueError("Undeclared appraisal endpoint for this comparison.")
        reports &= set(matches[0]["report_ids"])
    else:
        # A study/comparison-level observation uses the authorized report union of its children.
        scopes = [
            s
            for s in plan["scopes"]
            if s["study_id"] == scope["study_id"]
            and (scope["comparison_id"] is None or s["comparison_id"] == scope["comparison_id"])
        ]
        reports &= {rid for s in scopes for rid in s["report_ids"]}
    return scope, reports


def _ref_index(evidence):
    index = {}
    for e in evidence:
        index[e["evidence_id"]] = [e]
        for version in (None, e["source_version_id"]):
            index.setdefault((e["source_id"], version, e["locator"]), []).append(e)
    return index


def _references(refs, index, reports):
    if not isinstance(refs, list):
        raise ValueError("Appraisal references must be a list.")
    bound = []
    for ref in refs:
        if isinstance(ref, str):
            key = ref
        elif (
            isinstance(ref, dict)
            and {"source_id", "locator"}
            <= set(ref)
            <= {"source_id", "source_version_id", "locator"}
            and all(_string(v) for v in ref.values())
        ):
            key = (ref["source_id"], ref.get("source_version_id"), ref["locator"])
        else:
            raise ValueError("Invalid appraisal source reference.")
        matches = index.get(key, [])
        if (
            len(matches) != 1
            or not reports.intersection(matches[0]["report_ids"])
            or matches[0]["unreviewed_mapping"]
        ):
            raise ValueError("Appraisal evidence is absent, ambiguous or outside the study scope.")
        e = matches[0]
        if e["evidence_id"] in [v["evidence_id"] for v in bound]:
            raise ValueError("Duplicate appraisal source reference.")
        bound.append(e)
    return bound


def _literal(value, evidence):
    return _string(value) and any(value in e["raw_value"] for e in evidence)


def _spec(row, evidence):
    if row.get("field") not in SPEC_FIELDS or row.get("status") not in {
        "verbatim",
        "inferred",
        "unknown",
        "conflict",
        "not_applicable",
    }:
        raise ValueError("Unsupported appraisal specification field or state.")
    status = row["status"]
    if status == "verbatim" and not _literal(row.get("value"), evidence):
        raise ValueError("Verbatim appraisal value is absent from its exact source unit.")
    if status in {"inferred", "conflict"} and (
        not _string(row.get("value")) or len(evidence) < (2 if status == "conflict" else 1)
    ):
        raise ValueError("Interpretation or conflict requires referenced evidence.")
    if status in {"unknown", "not_applicable"} and (
        row.get("value") is not None or not _string(row.get("reason"))
    ):
        raise ValueError("Unknown or inapplicable field requires a reason and no value.")


P_LABEL = r"p(?:[- ]value)?"
P_NUMBER = r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+−-]?[0-9]+)?"
P_TERM = rf"(?P<op><=|>=|[<>=≤≥])?\s*(?P<number>{P_NUMBER})"
P_INPUT = re.compile(rf"(?:{P_LABEL}\s*)?{P_TERM}", re.IGNORECASE)
P_IN_TEXT = re.compile(rf"(?<!\w){P_LABEL}\s*{P_TERM}(?!\w|\.\d)", re.IGNORECASE)


def appraisal_decimal(raw: str) -> Decimal:
    """Parse an already validated display, retaining its original string in the ledger."""
    return Decimal(raw.replace("−", "-"))


def _reported_p_value(raw, evidence):
    if not isinstance(raw, str):
        return False
    proposed = P_INPUT.fullmatch(raw.strip())
    if not proposed or len(raw) > 128 or not 0 <= appraisal_decimal(proposed["number"]) <= 1:
        return False
    for anchor in evidence:
        unit = anchor["raw_value"].strip()
        # A table cell may omit the P label; in prose require the explicit P label.
        cell = P_INPUT.fullmatch(unit)
        candidates = [cell] if cell else P_IN_TEXT.finditer(unit)
        if any((m["op"], m["number"]) == (proposed["op"], proposed["number"]) for m in candidates):
            return True
    return False


def _result(row, evidence):
    if not evidence or not _string(row.get("analysis_id")) or not _string(row.get("endpoint_id")):
        raise ValueError("Appraisal results require an analysis, endpoint and exact source.")
    for field in NUMBER:
        value = row.get(field)
        if value is None:
            continue
        if not isinstance(value, str) or len(value) > 128 or not DECIMAL.fullmatch(value):
            raise ValueError(
                f"Result {field} requires a finite decimal string preserving precision."
            )
        try:
            num = appraisal_decimal(value)
        except InvalidOperation as exc:
            raise ValueError("Invalid appraisal decimal.") from exc
        if not num.is_finite() or (
            field in {"numerator", "denominator"} and (num < 0 or num != num.to_integral_value())
        ):
            raise ValueError("Nonfinite result or invalid count.")
        if not any(
            re.search(r"(?<![.\w+\-−])" + re.escape(value) + r"(?!\w|\.\d)", e["raw_value"])
            for e in evidence
        ):
            raise ValueError(f"Result {field} does not occur with the declared sign and precision.")
    if row.get("p_value") is not None and not _reported_p_value(row["p_value"], evidence):
        raise ValueError("Reported p-value must preserve its source notation.")
    for field in RESULT - NUMBER - {"arm_order", "precision"}:
        if row.get(field) is not None and not _string(row[field]):
            raise ValueError("Result fields must retain source text or an explicit null.")
    if "arm_order" in row and (
        not isinstance(row["arm_order"], list) or not all(_string(v) for v in row["arm_order"])
    ):
        raise ValueError("Arm order must be a list of source labels.")
    if row.get("precision") is not None and (
        type(row["precision"]) is not int or row["precision"] < 0
    ):
        raise ValueError("Decimal precision must be a nonnegative integer.")


def _bind_threshold(value, anchors, linked_results):
    """Require an independently anchored statement naming the threshold and its scale."""
    named = re.fullmatch(rf"([+−-]?{P_NUMBER})\s*(.*)", value.strip())
    if not named:
        raise ValueError("Unsupported threshold notation; retain the passage as a proposed fact.")
    number, units = named.groups()
    result_units = {r["units"] for r in linked_results if r.get("units")}
    if not units and len(result_units) == 1:
        units = next(iter(result_units))
    if not units or (result_units and units.casefold() not in {u.casefold() for u in result_units}):
        raise ValueError("The threshold needs a defined scale matching the linked result.")
    boundary = rf"(?<![.\w+−-]){re.escape(number)}\s*{re.escape(units)}(?![\w-])"
    marker = re.compile(
        r"\b(?:thresholds?|margins?|MCID|minimum (?:clinically )?important differences?)\b", re.I
    )
    stated_value = re.compile(marker.pattern + r"(?:\(s\))?[^\d.;]{0,32}?" + boundary, re.I)
    for anchor in anchors:
        clauses = re.split(r";|\n|(?<=[.!?])\s+|,?\s+(?:but|whereas)\s+", anchor["raw_value"])
        shared = [r for r in linked_results if anchor["evidence_id"] in r["evidence_ids"]]
        if shared:
            # One PDF page can contain both statements. Require a separate source clause
            # for an actual linked result so one number cannot do both jobs.
            values = {r[k] for r in shared for k in NUMBER if r.get(k) is not None}
            if not any(
                not marker.search(part)
                and any(
                    re.search(r"(?<![.\w+−-])" + re.escape(v) + r"(?!\w|\.\d)", part)
                    for v in values
                )
                for part in clauses
            ):
                continue
        for clause in clauses:
            if stated_value.search(clause) and not re.search(
                r"\b(?:no|unknown|unavailable|undefined|observed|estimated|not established)\b",
                clause,
                re.I,
            ):
                return
    raise ValueError("The threshold magnitude and scale need a distinct cited threshold statement.")


def _claim(row, evidence, results, index, reports):
    if not _literal(row.get("text"), evidence):
        raise ValueError("Exact claim wording is absent from its cited source unit.")
    for k in CLAIM - {"result_keys", "threshold_references"}:
        if row.get(k) is not None and not _string(row[k]):
            raise ValueError("Claim fields must retain source text or explicit null.")
    status = row.get("link_status")
    keys = row.get("result_keys", [])
    if (
        status not in {"supported", "contradicted", "matched", "ambiguous", "unmatched"}
        or not isinstance(keys, list)
        or not all(_string(k) for k in keys)
        or len(set(keys)) != len(keys)
        or bool(keys) == (status == "unmatched")
    ):
        raise ValueError("Claim link status and proposed result links are inconsistent.")
    matches = []
    for key in keys:
        result = results.get(key)
        if result is None or any(row.get(k) != result[k] for k in SCOPE - {"analysis_id"}):
            raise ValueError("Claim/result link crosses a study, comparison or endpoint.")
        if row.get("analysis_id") and row["analysis_id"] != result["analysis_id"]:
            raise ValueError("Claim/result link crosses the declared analysis.")
        matches.append(result["result_id"])
    threshold = _references(row.get("threshold_references", []), index, reports)
    if row.get("threshold") is not None and (
        not threshold or not _string(row.get("threshold_rationale"))
    ):
        raise ValueError("Threshold requires source evidence and rationale.")
    fields = {
        "result_ids": matches,
        "threshold_evidence_ids": [e["evidence_id"] for e in threshold],
    }
    if row.get("threshold") is not None:
        _bind_threshold(row["threshold"], threshold, [results[k] for k in keys])
        fields["threshold_justification"] = "requires_independent_review"
    elif threshold:
        raise ValueError("Threshold references require an explicit threshold value.")
    return fields


def build_appraisal_evidence(
    repo_root: Path, bundle: dict, extraction: dict, *, plan: dict
) -> dict:
    """Validate original source bytes and resolve offline proposals to content-addressed records."""
    from research_project.medical_review.appraisal_routing import validate_appraisal_plan

    _study_scope(bundle)
    if (
        not isinstance(extraction, dict)
        or extraction.get("schema_version") != "appraisal_extraction_v1"
        or set(extraction) - {"schema_version", "specification", "results", "claims"}
    ):
        raise ValueError("Unsupported appraisal extraction; proposals cannot authorize sources.")
    digest = content_hash(bundle)
    if plan.get("bundle_sha256") != digest:
        raise ValueError("Appraisal plan does not bind this source bundle.")
    validate_appraisal_plan(repo_root, bundle, plan)
    sources, evidence, coverage = appraisal_sources.index_sources(repo_root, bundle)
    index = _ref_index(evidence)
    records = {}
    results = {}
    for group, id_field, fields in [
        ("specification", "specification_id", {"field", "status", "value", "reason"}),
        ("results", "result_id", RESULT),
        ("claims", "claim_id", CLAIM),
    ]:
        output, keys, ids = [], set(), set()
        for row in _rows(extraction, group):
            if set(row) - (COMMON | fields):
                raise ValueError("Unknown appraisal extraction field or asserted authority.")
            scope, reports = _scope(row, bundle, plan)
            bound = _references(row.get("references", []), index, reports)
            key = row.get("key")
            if (key is not None or group != "specification") and (not _string(key) or key in keys):
                raise ValueError("Missing or duplicate extraction key.")
            keys.add(key)
            item = {
                k: v
                for k, v in row.items()
                if k not in {"references", "result_keys", "threshold_references", "key"}
            }
            item.update(
                scope, evidence_ids=[e["evidence_id"] for e in bound], input_verification="proposed"
            )
            if group == "specification":
                _spec(row, bound)
            elif group == "results":
                _result(row, bound)
            else:
                item.update(_claim(row, bound, results, index, reports))
            item[id_field] = identity(id_field.removesuffix("_id"), item)
            if item[id_field] in ids:
                raise ValueError("Duplicate appraisal record identity.")
            ids.add(item[id_field])
            item["key"] = key
            output.append(item)
            if group == "results":
                results[key] = item
        records[group] = output
    code = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [
            Path(__file__),
            Path(appraisal_sources.__file__),
            Path(__file__).with_name("bundle.py"),
            Path(__file__).with_name("records.py"),
            Path(__file__).parents[1] / "source_tables.py",
        ]
    }
    ledger = {
        "schema_version": "appraisal_evidence_v1",
        "study_id": bundle["study_id"],
        "bundle_sha256": digest,
        "plan_sha256": content_hash(plan),
        "code_sha256": code,
        "extraction_sha256": content_hash(extraction),
        "sources": sources,
        "evidence": evidence,
        "coverage": coverage,
        "study_context": build_study_context(bundle, bundle.get("context_fields")),
        **records,
    }
    return {**ledger, "ledger_id": identity("appraisalevidence", ledger)}


def load_appraisal_evidence(
    repo_root: Path,
    bundle_path: Path,
    extraction_path: Path | None = None,
    *,
    module=None,
    check_id=None,
):
    """Rebuild the plan and ledger from original private inputs for CLI and report callers."""
    from research_project.medical_review.appraisal_routing import build_appraisal_plan

    path = private_path(repo_root, bundle_path, PRIVATE_SOURCES)
    bundle = read_json(path)
    scope = _study_scope(bundle)
    private_path(repo_root, path, scope)
    extraction = (
        read_json(private_path(repo_root, extraction_path, scope))
        if extraction_path
        else {"schema_version": "appraisal_extraction_v1"}
    )
    plan = build_appraisal_plan(repo_root, bundle, module=module, check_id=check_id)
    return bundle, plan, build_appraisal_evidence(repo_root, bundle, extraction, plan=plan)
