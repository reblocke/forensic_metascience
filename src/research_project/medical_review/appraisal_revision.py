"""Compare immutable appraisal records without inferring repair from disappearance."""

from __future__ import annotations

from .records import identity


def validate_appraisal(review):
    if review.get("schema_version") != "manuscript_appraisal_v1":
        raise ValueError("Unsupported appraisal schema.")
    record = {k: v for k, v in review.items() if k != "review_id"}
    if review.get("review_id") != identity("appraisal", record):
        raise ValueError("Appraisal identity differs from its recorded content.")
    if len({r["issue_id"] for r in review["issues"]}) != len(review["issues"]):
        raise ValueError("Duplicate issue identity in appraisal.")


def _targets(review, issue, field):
    targets = set(issue.get(field + "s", []))
    for group, id_key in (("claims", "claim_id"), ("results", "result_id")):
        linked = set(issue.get(id_key + "s", []))
        targets.update(
            row[field] for row in review.get(group, []) if row[id_key] in linked and row.get(field)
        )
    return targets


def _decisions(previous, current, supplied, old, new):
    if supplied is None:
        return {}
    if (supplied.get("previous_review_id"), supplied.get("current_review_id")) != (
        previous["review_id"],
        current["review_id"],
    ):
        raise ValueError("Revision decisions must bind both exact reviews.")
    rows = {}
    used = set()
    old_anchors = {e["evidence_id"]: e for e in previous["evidence"]}
    new_anchors = {e["evidence_id"]: e for e in current["evidence"]}
    if not isinstance(supplied.get("decisions"), list):
        raise ValueError("Supply a list of revision decisions.")
    for decision in supplied["decisions"]:
        a, b = decision.get("previous_issue_id"), decision.get("current_issue_id")
        if a not in old or b not in new or a in rows or b in used:
            raise ValueError("Revision decisions require unique existing issue pairs.")
        if a != b and (a in new or b in old):
            raise ValueError("Mapping conflicts with an existing issue identity.")
        if any(
            old[a].get(k) != new[b].get(k)
            for k in ("study_id", "comparison_id", "endpoint_id", "check_id")
        ):
            raise ValueError("Cannot map across study, comparison, endpoint or check scope.")
        for field in ("estimand_id", "analysis_id"):
            before, after = _targets(previous, old[a], field), _targets(current, new[b], field)
            if before and after and before != after:
                raise ValueError(
                    "Revision decisions must refer to the same estimand and analysis scope."
                )
        if decision.get("decision") not in {"same_issue", "resolved"} or not all(
            isinstance(decision.get(k), str) and decision[k].strip()
            for k in ("reviewer", "rationale")
        ):
            raise ValueError("Mapping needs a human decision, identity and rationale.")
        anchors = decision.get("evidence_ids")
        if (
            not isinstance(anchors, list)
            or not anchors
            or any(x not in new[b]["evidence_ids"] or x not in new_anchors for x in anchors)
        ):
            raise ValueError("Decision needs exact evidence for the current issue.")
        if decision["decision"] == "resolved":
            versions = {
                (old_anchors[x]["source_id"], old_anchors[x]["source_version_id"])
                for x in old[a]["evidence_ids"]
            }
            if old[a]["check_id"] == "core.reporting":
                if old[a].get("subject_key") != new[b].get("subject_key"):
                    raise ValueError("Reporting repair must address the same checklist item.")
                inspected = set(old[a].get("inspected_source_version_ids", []))
                versions.update(
                    (source["source_id"], source["source_version_id"])
                    for source in previous["sources"]
                    if source.get("source_version_id") in inspected
                )
            current_versions = {
                (new_anchors[x]["source_id"], new_anchors[x]["source_version_id"]) for x in anchors
            }
            original_sources = {source_id for source_id, _ in versions}
            changed = any(
                source_id in original_sources for source_id, _ in current_versions - versions
            )
            if (
                not changed
                or new[b]["state"] != "supported"
                or old[a]["state"] in {"supported", "unassessed"}
            ):
                raise ValueError(
                    "Resolution requires a supported reassessment of a concern "
                    "with changed source evidence."
                )
        rows[a] = decision
        used.add(b)
    return rows


def compare_appraisals(previous, current, decisions=None):
    """Match stable issues and apply explicitly evidenced human revision decisions."""
    validate_appraisal(previous)
    validate_appraisal(current)
    if previous["study_id"] != current["study_id"]:
        raise ValueError("Compare appraisals for the same study.")
    if previous["bundle_revision"] > current["bundle_revision"]:
        raise ValueError("Current bundle predates previous bundle.")
    old = {i["issue_id"]: i for i in previous["issues"]}
    new = {i["issue_id"]: i for i in current["issues"]}

    # Reported checklist rows stay in the compact checklist. Only an earlier
    # reporting concern needs a corresponding successor in a revision comparison.
    def reporting_scope(row):
        return row["study_id"], row.get("comparison_id"), row.get("endpoint_id")

    checklist = current.get("module_outputs", {}).get("design", {}).get("reporting_checklist", [])
    reported = {
        (reporting_scope(item), item.get("subject_key", f"{item['pack']}.{item['item_id']}")): item
        for item in checklist
        if item["status"] == "reported" and item["evidence_ids"]
    }
    for key, issue in old.items():
        if key in new or issue["check_id"] != "core.reporting":
            continue
        item = reported.get((reporting_scope(issue), issue.get("subject_key")))
        if item:
            new[key] = {
                **issue,
                "state": "supported",
                "problem": item["rationale"],
                "evidence_ids": item["evidence_ids"],
                "inspected_source_version_ids": item["inspected_source_version_ids"],
            }
    mappings = _decisions(previous, current, decisions, old, new)
    changes = []
    matched = set()
    for key, issue in old.items():
        decision = mappings.get(key, {})
        target = decision.get("current_issue_id", key)
        successor = new.get(target)
        if successor is None or successor["state"] == "unassessed":
            status = "unverifiable"
        elif decision.get("decision") == "resolved":
            status = "resolved"
        elif all(
            issue[k] == successor[k]
            for k in ("state", "problem", "consequence", "alternative", "repair")
        ):
            status = "persistent"
        else:
            status = "changed"
        if successor:
            matched.add(target)
        changes.append(
            {
                "previous_issue_id": key,
                "current_issue_id": target if successor else None,
                "status": status,
                "previous_evidence_ids": issue["evidence_ids"],
                "current_evidence_ids": successor["evidence_ids"] if successor else [],
                "decision": decision or None,
            }
        )
    for key, issue in new.items():
        if key not in matched:
            changes.append(
                {
                    "previous_issue_id": None,
                    "current_issue_id": key,
                    "status": "new",
                    "previous_evidence_ids": [],
                    "current_evidence_ids": issue["evidence_ids"],
                    "decision": None,
                }
            )

    def locations(review):
        fields = ("evidence_id", "source_id", "source_version_id", "locator")
        return {e["evidence_id"]: {k: e[k] for k in fields} for e in review["evidence"]}

    previous_locations, current_locations = locations(previous), locations(current)
    for change in changes:
        before = old.get(change["previous_issue_id"], {})
        after = new.get(change["current_issue_id"], {})
        change["previous_state"] = before.get("state")
        change["current_state"] = after.get("state")
        change["previous_assessment"] = before.get("problem")
        change["current_assessment"] = after.get("problem")
        a, b = set(change["previous_evidence_ids"]), set(change["current_evidence_ids"])
        change["added_locations"] = [current_locations[k] for k in sorted(b - a)]
        change["removed_locations"] = [previous_locations[k] for k in sorted(a - b)]
    return {
        "schema_version": "manuscript_revision_comparison_v1",
        "previous_review_id": previous["review_id"],
        "current_review_id": current["review_id"],
        "changes": changes,
    }
