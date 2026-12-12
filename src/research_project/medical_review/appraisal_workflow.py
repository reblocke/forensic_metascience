"""Consolidate the four domains into one review, retaining each contributing observation."""

from __future__ import annotations

from collections import Counter

from .records import content_hash, identity

SCOPE = ("study_id", "comparison_id", "endpoint_id")
PRIORITIES = {
    "discrepant": "material",
    "uncertain": "material",
    "supported": "supported",
    "reporting_gap": "reporting",
    "optional": "optional",
    "unassessed": "unassessed",
}


def _scope(row):
    return tuple(row.get(k) for k in SCOPE)


def _validate_observation(row, check, reports, anchors, entities, absence_versions):
    if check is None or check["selection"] != "selected":
        raise ValueError("Observation is outside the selected rule and scope.")
    if row.get("state") not in PRIORITIES or not all(
        isinstance(row.get(k), str) and row[k].strip()
        for k in ("subject_key", "problem", "consequence", "alternative", "repair")
    ):
        raise ValueError("Observation needs a scoped subject, state and constructive feedback.")
    ids = row.get("evidence_ids")
    if not isinstance(ids, list) or (
        not ids and row["state"] != "unassessed" and not absence_versions
    ):
        raise ValueError("A substantive appraisal requires exact evidence.")
    for key in ids:
        if (
            key not in anchors
            or anchors[key].get("unreviewed_mapping")
            or not reports.intersection(anchors[key]["report_ids"])
        ):
            raise ValueError("Unknown or out-of-scope source for appraisal.")
    for field, items in entities.items():
        for key in row.get(field, []):
            if key not in items or _scope(items[key]) != _scope(row):
                raise ValueError("Unknown or out-of-scope claim or result for appraisal.")


def _consolidate(rows, check):
    original = rows[0]
    issue_key = {k: original.get(k) for k in (*SCOPE, "check_id", "subject_key")}
    issue = {
        **issue_key,
        "issue_id": identity("scientificissue", issue_key),
        "domain": check["primary_domain"],
        "proposals": rows,
    }
    for key in (
        "evidence_ids",
        "claim_ids",
        "result_ids",
        "estimand_ids",
        "inspected_source_version_ids",
    ):
        issue[key] = sorted({v for row in rows for v in row.get(key, [])})
    states = {r["state"] for r in rows}
    state = original["state"] if len(states) == 1 else "uncertain"
    issue.update(
        state=state,
        priority=PRIORITIES[state],
        owner=None,
        disposition="pending_review",
        resolution_status={
            "supported": "no_repair_requested",
            "unassessed": "awaiting_evidence",
        }.get(state, "open"),
    )
    for key in ("problem", "consequence", "alternative", "repair"):
        issue[key] = " ".join(dict.fromkeys(r[key] for r in rows))
    return issue


def assemble_appraisal(bundle, plan, ledger, modules):
    """Bind findings and coverage to the same scoped plan and exact evidence ledger."""
    checks = {(_scope(r), r["check_id"]): r for r in plan["checks"]}
    reports = {_scope(r): set(r["report_ids"]) for r in plan["scopes"]}
    anchors = {e["evidence_id"]: e for e in ledger["evidence"]}
    entities = {
        field + "s": {r[field]: r for r in ledger[group]}
        for field, group in (("claim_id", "claims"), ("result_id", "results"))
    }
    checklist = modules.get("design", {}).get("reporting_checklist", [])
    omissions = {
        (_scope(item), f"{item['pack']}.{item['item_id']}"): item["inspected_source_version_ids"]
        for item in checklist
        if item["status"] == "not_found" and not item["source_gaps"]
    }
    groups = {}
    assessed = {
        (_scope(item), "core.reporting")
        for item in checklist
        if item["status"] in {"reported", "not_applicable"} and item["evidence_ids"]
    }
    for payload in modules.values():
        for row in payload["observations"]:
            unit = (_scope(row), row["check_id"])
            check = checks.get(unit)
            absence_versions = []
            if (
                check
                and row["check_id"] == "core.reporting"
                and row["state"] in {"reporting_gap", "optional"}
            ):
                absence_versions = omissions.get((_scope(row), row["subject_key"]), [])
                if not set(absence_versions) <= set(check["source_version_ids"]):
                    raise ValueError("Reporting-item inspection exceeds the authorized scope.")
            _validate_observation(
                row, check, reports.get(_scope(row), set()), anchors, entities, absence_versions
            )
            if absence_versions:
                row = {**row, "inspected_source_version_ids": absence_versions}
            groups.setdefault((unit, row["subject_key"]), []).append(row)
            if row["state"] != "unassessed":
                assessed.add(unit)
    issues = [_consolidate(rows, checks[unit]) for (unit, _), rows in groups.items()]
    order = ["material", "reporting", "optional", "supported", "unassessed"]
    issues.sort(key=lambda i: (order.index(i["priority"]), i["check_id"], i["issue_id"]))
    scope_coverage = []
    for unit, check in checks.items():
        status = check["selection"]
        if status == "selected":
            status = "assessed_units" if unit in assessed else "unassessed"
        scope_coverage.append({**check, "observation_coverage": status})
    gaps = [
        f"{r['source_id']}: {r.get('limitation') or r.get('reason') or r.get('status')}"
        for r in ledger["coverage"]
        if r.get("status") not in {"indexed", "available"}
    ]
    for check in plan["checks"]:
        if check["selection"] == "selected":
            gaps.extend(
                f"{check['check_id']} ({' / '.join(v for v in _scope(check) if v)}): "
                f"requires {' or '.join(roles)}."
                for roles in check["required_source_gaps"]
            )
    record = {
        "schema_version": "manuscript_appraisal_v1",
        "study_id": bundle["study_id"],
        "bundle_revision": bundle["revision"],
        "bundle_sha256": ledger["bundle_sha256"],
        "plan_id": plan["plan_id"],
        "ledger_id": ledger["ledger_id"],
        "sources": ledger["sources"],
        "evidence": ledger["evidence"],
        "claims": ledger["claims"],
        "results": ledger["results"],
        "specification": ledger.get("specification", []),
        "source_coverage": ledger["coverage"],
        "evidence_code_sha256": ledger.get("code_sha256"),
        "extraction_sha256": ledger.get("extraction_sha256"),
        "issues": issues,
        "scope_coverage": scope_coverage,
        "coverage_gaps": sorted(set(gaps)),
        "coverage_summary": dict(Counter(r["observation_coverage"] for r in scope_coverage)),
        "module_outputs": modules,
        "scientific_qualification": "pending",
        "model_calls": 0,
        "source_ledger_sha256": content_hash(ledger),
    }
    return {**record, "review_id": identity("appraisal", record)}
