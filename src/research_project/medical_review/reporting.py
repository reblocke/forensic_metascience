"""Deterministic, private reports from explicit evidence and immutable review lineage."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import quote

from research_project.medical_review.audit import (
    load_dossier,
    load_human_history,
    validate_human_record,
)
from research_project.medical_review.bundle import validate_bundle
from research_project.medical_review.numeric_inputs import (
    CLAIM_REVIEW,
    literal_claim_source,
    load_input_reviews,
    validate_input_review,
)
from research_project.medical_review.records import (
    MAX_JSON_BYTES,
    PRIVATE_RUNS,
    REPORT_SCHEMA,
    content_hash,
    identity,
    private_path,
    write_json,
)
from research_project.run_manifest import create_run, update_run

TITLE = "AI-assisted manuscript audit: unverified proposals"


def _source_navigation(repo: Path, bundle: dict[str, Any], output_root: Path) -> dict[str, Any]:
    """Link only rechecked local versions, relative to the canonical report layout."""
    root = private_path(repo, output_root, PRIVATE_RUNS)
    validate_bundle(repo, bundle)
    # create_run places reports at <output-root>/<study>/<run>/reports/medical_review.
    ascent = "../" * (len(root.relative_to(repo).parts) + 4)
    documents = []
    for document in bundle["documents"]:
        reference = (
            (repo / document["path"]).resolve().relative_to(repo).as_posix()
            if document["availability"] == "supplied"
            else None
        )
        documents.append(
            {
                "source_id": document["source_id"],
                "source_version_id": document.get("source_version_id"),
                "sha256": document.get("sha256"),
                "availability": document["availability"],
                "source_reference": reference,
                "href": ascent + quote(reference, safe="/") if reference is not None else None,
            }
        )
    return {"report_output_root": root.relative_to(repo).as_posix(), "documents": documents}


def _evidence_link_lines(model: dict[str, Any], proposal: dict[str, Any]) -> list[str]:
    documents = {
        row["source_version_id"]: row
        for row in model["source_navigation"]["documents"]
        if row["href"] is not None
    }
    evidence = {row["evidence_id"]: row for row in model["bundle"]["evidence"]}
    lines = []
    for link in proposal["evidence_links"]:
        row = evidence.get(link.get("evidence_id"))
        source = documents.get(link.get("source_version_id"))
        if link.get("resolution") != "exact" or row is None or source is None:
            continue
        href = source["href"]
        if (
            source["source_reference"].lower().endswith(".pdf")
            and row.get("page_index") is not None
        ):
            href += f"#page={row['page_index'] + 1}"
        if link.get("match_kind"):
            lines.append(
                f"Citation match: {link['match_kind']}; UTF-8 bytes "
                f"[{link['start_byte']}, {link['end_byte']}) within the source unit. "
                "Text match only; source meaning and human review remain separate.\n"
            )
        lines.append(
            f"**Source for cited evidence:** [Open original source]({href}) "
            f"— {_escaped(row['locator'])}\n"
        )
    return lines


INTERVAL_CHECKS = {
    "core.claim_evidence",
    "core.statistical_interpretation",
    "core.clinical_meaning",
    "inference.effects",
    "inference.claim_interval",
    "harms.interpretation",
    "noninferiority.margin",
}


def _same_interval_concern(proposal, row):
    """A separate check, comparison or source may support an additional concern."""
    req = row["request"]
    claims = {
        (
            a["source_version_id"],
            a["evidence_id"],
            a["start_byte"],
            a["end_byte"],
            hashlib.sha256(a["quote"].encode()).hexdigest(),
        )
        for a in row["anchors"]
    }
    originals = {o["id"]: o["text_quote"] for o in proposal["original"].get("source_objects", [])}
    links = proposal["evidence_links"]
    for link in links:
        if link["resolution"] != "exact":
            return False
        if "start_byte" in link:
            digest = link.get("quote_sha256")
            if not digest and isinstance(link.get("quote"), str):
                digest = hashlib.sha256(link["quote"].encode()).hexdigest()
            span = (link["start_byte"], link.get("end_byte"), digest)
        else:
            # Legacy exact links preserve the entire unit in the original source object.
            quote = originals.get(link.get("source_object_id"))
            if not isinstance(quote, str) or not quote:
                return False
            raw = quote.encode()
            span = (0, len(raw), hashlib.sha256(raw).hexdigest())
        if (link.get("source_version_id"), link.get("evidence_id"), *span) not in claims:
            return False
    return (
        proposal["claim"] == req["claim"]
        and proposal["study_id"] == req["study_id"]
        and proposal["comparison_id"] == req["comparison_id"]
        and len(proposal.get("scope_associations", [])) <= 1
        and set(proposal["check_ids"]) <= INTERVAL_CHECKS
        and bool(links)
    )


def _interval_key(proposal, results):
    """Identify expressly linked interval interpretations with exact source and scope matches."""
    bound = [r for r in results if proposal["proposal_id"] in r["proposal_ids"]]
    if len(bound) != 1 or not _same_interval_concern(proposal, bound[0]):
        return None
    row = bound[0]
    req = row["request"]
    if not {"claim", "interval"} <= {a["role"] for a in row["anchors"]}:
        return None
    return {
        "bound_inputs": {
            k: v
            for k, v in req.items()
            if k not in ("finding_id", "impact", "alternative", "proposed_wording")
        },
        "anchors": row["anchors"],
        "relation": row["classification"],
        "rule": row["rule_sha256"],
    }


def _groups(proposals: list[dict[str, Any]], results=()) -> list[dict[str, Any]]:
    """Group exact observations conservatively; quotes alone never identify an issue."""
    groups: dict[str, dict[str, Any]] = {}
    for proposal in proposals:
        links = proposal["evidence_links"]
        key = {
            field: proposal[field]
            for field in (
                "study_id",
                "report_ids",
                "comparison_id",
                "normalized_concern",
                "claim",
                "classification",
                "repair",
            )
        }
        if "scope_associations" in proposal:
            key["scope_associations"] = proposal["scope_associations"]
            key["citation_spans"] = [
                {k: link.get(k) for k in ("evidence_id", "quote_sha256", "start_byte", "end_byte")}
                for link in links
            ]
        key["evidence_ids"] = sorted(
            {link.get("evidence_id") for link in links if link.get("evidence_id")}
        )
        # A missing anchor is not permission to collapse two potentially distinct observations.
        if not links or any(link.get("resolution") != "exact" for link in links):
            key["unresolved_proposal_id"] = proposal["proposal_id"]
        interval_key = _interval_key(proposal, results)
        if interval_key is not None:
            key = {"claim_interval": interval_key}
        group_id = identity("medicalgroup", key)
        group = groups.setdefault(group_id, {"group_id": group_id, "proposal_ids": []})
        group["proposal_ids"].append(proposal["proposal_id"])
    return list(groups.values())


def _statuses(proposals, verification, history):
    superseded = {r["supersedes"] for r in history if r["supersedes"] is not None}
    result = []
    for proposal in proposals:
        digest = content_hash(proposal)
        passes = [
            r
            for r in verification
            if r["proposal_id"] == proposal["proposal_id"]
            and r["original_proposal_sha256"] == digest
        ]
        humans = [
            r
            for r in history
            if r["proposal_id"] == proposal["proposal_id"]
            and r["original_proposal_sha256"] == digest
            and r["disposition_id"] not in superseded
        ]
        dispositions = {r["disposition"] for r in humans}
        human_status = (
            next(iter(dispositions))
            if len(dispositions) == 1
            else "conflicting_human_decisions"
            if dispositions
            else "pending"
        )
        model_status = passes[-1]["disposition"] if passes else "unverified"
        presentation = "unverified_proposal"
        if model_status in {"contradicted", "already_addressed"}:
            presentation = "demoted_unverified_proposal"
        elif (
            proposal["classification"] == "optional_improvement"
            or model_status == "optional_extension"
        ):
            presentation = "optional_improvement"
        result.append(
            {
                "proposal_id": proposal["proposal_id"],
                "model_disposition": model_status,
                "presentation": presentation,
                "human_status": human_status,
                "active_human_disposition_ids": [r["disposition_id"] for r in humans],
            }
        )
    return result


def _escaped(value: Any, *, wrap_width: int = 32) -> str:
    """Display data without allowing HTML, Markdown, R inline code or Quarto directives."""
    text = (
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    )
    # Break unusually long identifiers for PDF wrapping; exact values remain in the model.
    text = re.sub(
        r"\S{49,}",
        lambda m: " ".join(m[0][i : i + wrap_width] for i in range(0, len(m[0]), wrap_width)),
        text,
    )
    active = set("&<>`{}$\\[]*_!#|~")
    return "".join(f"&#{ord(c)};" if c in active else c for c in text)


def _record_lines(value: Any, prefix: str = "", *, wrap_width: int = 32) -> list[str]:
    """Lossless display of all leaf values; original structures remain in the JSON model."""
    if isinstance(value, dict):
        return [
            line
            for key, child in sorted(value.items())
            for line in _record_lines(
                child, f"{prefix}.{key}" if prefix else key, wrap_width=wrap_width
            )
        ] or [f"**{_escaped(prefix, wrap_width=wrap_width)}:** empty object\n"]
    if isinstance(value, list):
        return [
            line
            for index, child in enumerate(value)
            for line in _record_lines(child, f"{prefix}[{index}]", wrap_width=wrap_width)
        ] or [f"**{_escaped(prefix, wrap_width=wrap_width)}:** empty list\n"]
    label = prefix.replace("_", " ").replace(".", " / ")
    display_value = (
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    )
    if len(label) > 60 or any(len(token) > 48 for token in display_value.split()):
        return [
            f"**{_escaped(label, wrap_width=wrap_width)}:**\n\n"
            f"{_escaped(value, wrap_width=wrap_width)}\n"
        ]
    return [
        f"**{_escaped(label, wrap_width=wrap_width)}:** {_escaped(value, wrap_width=wrap_width)}\n"
    ]


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *[
            "| " + " | ".join(_escaped(cell).replace("\n", " ") for cell in row) + " |"
            for row in rows
        ],
        "",
    ]


def _interval_lines(model):
    rows = model.get("claim_interval_results", [])
    if not rows:
        return []
    lines = [
        "## Claim and confidence interval\n",
        "The comparison assumes that the cited interval estimates the stated contrast under "
        "the reported model. Source interpretation, systematic bias and causal validity require "
        "separate review. Each proposal retains its own human disposition.\n",
    ]
    for row in rows:
        request = row["request"]
        scope = request["claim_scope"] or {}
        interval = request["interval"] or {}
        region = request["region"] or {}
        source = literal_claim_source(row)
        if source is not None:
            role = source.get("source_role", "source")
            heading = (
                "Manuscript claim"
                if role == "manuscript"
                else f"Claim in cited {role.replace('_', ' ')}"
            )
            lines.append(f"### {_escaped(heading)}\n\n“{_escaped(request['claim'])}”\n")
        else:
            lines.append(f"### Proposed claim transcription\n\n{_escaped(request['claim'])}\n")
        described = (
            row["lower_interpretation"] is not None or row["upper_interpretation"] is not None
        )
        classified = row["classification"] in (
            "supported_across_interval",
            "not_established",
            "incompatible_at_reported_level",
        )

        if request["context"]["purpose"] == "precision_opportunity":
            lines.append(
                "This comparison evaluates which effects the interval can exclude. "
                "It can inform an optional discussion of precision.\n"
            )
        comparisons = []
        for bound, exclusive in (("lower", "above"), ("upper", "below")):
            if region.get(bound) is not None:
                comparator = f"at or {exclusive}" if region[f"{bound}_inclusive"] else exclusive
                comparisons.append(f"{comparator} {region[bound]}")

        scope_lines = []
        for field, label in (
            ("outcome", "Outcome"),
            ("population", "Population"),
            ("horizon", "Horizon"),
            ("estimand", "Estimand"),
            ("contrast", "Contrast"),
            ("measure", "Effect measure"),
            ("units", "Units"),
            ("analysis", "Analysis"),
            ("subgroup", "Subgroup"),
            ("adjustment", "Adjustment"),
            ("benefit_direction", "Benefit direction"),
        ):
            claimed = scope.get(field)
            measured = request["interval_scope"].get(field)
            if claimed != measured:
                scope_lines.extend(
                    [
                        (f"Claim {label.lower()}", claimed or "unspecified"),
                        (f"Interval {label.lower()}", measured or "unspecified"),
                    ]
                )
            elif field not in {"analysis", "subgroup", "adjustment", "benefit_direction"}:
                scope_lines.append((label, claimed))

        prefix = "Reported" if described else "Proposed"
        for label, value in (
            ("Interval comparison", row["classification"].replace("_", " ")),
            ("Interpretation", row["reason"]),
            ("Suggested wording", row["suggested_wording"]),
            ("Study", request["study_id"]),
            ("Comparison", request["comparison_id"]),
            *scope_lines,
            (f"{prefix} estimate", interval.get("estimate")),
            (f"{prefix} interval type", interval.get("type")),
            (f"{prefix} level (%)", interval.get("level")),
            (
                "Lower limit" if described else "Proposed lower limit",
                row["lower_interpretation"] or interval.get("lower"),
            ),
            (
                "Upper limit" if described else "Proposed upper limit",
                row["upper_interpretation"] or interval.get("upper"),
            ),
            ("Claim region" if classified else "Proposed claim region", region.get("kind")),
            (
                "Region bounds" if classified else "Proposed region bounds",
                " and ".join(comparisons) or None,
            ),
            (
                "Threshold provenance" if classified else "Proposed threshold provenance",
                region.get("provenance"),
            ),
            ("Threshold rationale", region.get("rationale")),
            ("Proposed impact", request["impact"]),
            ("Competing interpretation", request["alternative"]),
        ):
            if value is not None:
                lines.append(f"**{label}** {_escaped(value)}\n")
        for limitation in row["limitations"]:
            lines.append(f"**Limitation** {_escaped(limitation)}\n")
        reviews = [
            v for v in model["claim_interval_input_reviews"] if v["result_id"] == row["result_id"]
        ]
        lines.append(
            "**Source review** "
            + (
                "Operator-attested review of the input fields is recorded."
                if reviews
                else "Independent review of the transcribed values and their meaning is pending."
            )
            + "\n"
        )
        for anchor in row["anchors"]:
            role = {
                "claim": "Claim",
                "interval": "Interval",
                "region": "Clinical threshold",
                "method": "Inferential method",
            }[anchor["role"]]
            lines.append(f"**{role} source** {_escaped(anchor['quote'])}\n")
            lines.extend(
                _evidence_link_lines(model, {"evidence_links": [{**anchor, "resolution": "exact"}]})
            )
        lines.extend(_record_lines(row["result_id"], "Result ID"))
        lines.extend(_record_lines(row["proposal_ids"], "Linked proposals"))
        if (
            row["proposal_ids"]
            and _interval_section(
                [p for p in model["proposals"] if p["proposal_id"] in row["proposal_ids"]], [row]
            )
            == "neutral"
        ):
            lines.append(
                "The original proposed concerns remain in the full finding appendix. "
                "This interval assessment alone supplies no material concern.\n"
            )
            lines.extend(
                _record_lines(
                    [
                        s
                        for s in model["proposal_statuses"]
                        if s["proposal_id"] in row["proposal_ids"]
                    ],
                    "Proposal review",
                )
            )
            lines.extend(
                _record_lines(
                    [v for v in model["verification"] if v["proposal_id"] in row["proposal_ids"]],
                    "Counterevidence",
                )
            )
    if model["claim_interval_input_reviews"]:
        lines.extend(
            _record_lines(model["claim_interval_input_reviews"], "Interval input source review")
        )
    return lines


def _interval_section(proposals, rows):
    """Adjust presentation only for proposals tied specifically to the tested interval claim."""
    if not rows:
        return None
    for proposal in proposals:
        attached = [r for r in rows if proposal["proposal_id"] in r["proposal_ids"]]
        if not attached or any(not _same_interval_concern(proposal, r) for r in attached):
            return None
    if any(
        row["request"]["context"]["purpose"] == "empirical_claim"
        and row["classification"] in ("not_established", "incompatible_at_reported_level")
        for row in rows
    ):
        return None
    if any(
        row["request"]["context"]["purpose"] == "precision_opportunity"
        and row["classification"] == "supported_across_interval"
        for row in rows
    ):
        return "optional"
    return "neutral"


def _markdown(model: dict[str, Any]) -> str:
    lines = [
        f"# {TITLE}\n",
        "Model confidence is uncalibrated. Agent agreement is not independent evidence. "
        "Human records below are operator attestations; they do not finalize INSPECT-SR.\n",
        "Long identifiers are wrapped with spaces for display; "
        "exact values remain in the JSON model.\n",
        "## Scope and source availability\n",
        f"**Study:** {_escaped(model['bundle']['study_id'])}\n",
        *_table(
            ["Source", "Role", "Availability", "Date / precision"],
            [
                [
                    d["source_id"],
                    d["role"],
                    d["availability"],
                    f"{d.get('date')} / {d.get('date_precision', 'unknown')}",
                ]
                for d in model["bundle"]["documents"]
            ],
        ),
        "Exact source/evidence identities, mapping, permissions and parsed hashes are retained "
        "in the current-run report model. Unsupported extraction is not a manuscript defect.\n",
    ]
    lines.append("### Original source access\n")
    for source in model["source_navigation"]["documents"]:
        name = _escaped(source["source_id"])
        lines.append(
            f"**{name}:** [Open original source]({source['href']})\n"
            if source["href"] is not None
            else f"**{name}:** {_escaped(source['availability'])}; original source unavailable.\n"
        )
        if source["source_version_id"] is not None:
            lines.extend(_record_lines({"source_version_id": source["source_version_id"]}))
    lines.append("## Study reconstruction and unresolved gaps\n")
    for scope in [*model["study_context"]["studies"], *model["study_context"]["comparisons"]]:
        study = _escaped(scope["study_id"])
        heading = (
            f"Comparison: {_escaped(scope['comparison_id'])} (study: {study})"
            if "comparison_id" in scope
            else f"Study: {study}"
        )
        lines.append(f"### {heading}\n")
        unknown = []
        for field, value in sorted(scope["fields"].items()):
            if (
                value["reported"]["status"] == "unknown"
                and value["reported"].get("reason") == "Not reconstructed."
                and not value["interpretations"]
                and value["preferred_design"] is None
            ):
                unknown.append(field)
            else:
                lines.extend(_record_lines(value, field))
        lines.append(
            f"**Unknown or not reconstructed:** {_escaped(', '.join(unknown) or 'none')}\n"
        )
    lines.extend(["## Upstream qualifications\n", *_record_lines(model["upstream_metadata"])])
    if model.get("reading_execution"):
        lines.extend(
            [
                "## Codex reading provenance\n",
                "This is a Codex reading workflow. "
                "The original Reviewer workflow was not executed. "
                "Requested settings are distinct from observed runtime metadata; missing usage, "
                "effective model identity and cost remain unknown. Coverage remains incomplete.\n",
                *_record_lines(model["reading_execution"]),
            ]
        )
    status_by_id = {r["proposal_id"]: r for r in model["proposal_statuses"]}
    confirmations = {
        r["disposition_id"]
        for r in model["human_history"]
        if r["disposition"] == "confirmed_concern"
    }
    for heading, section in [
        ("Material proposed concerns", "material"),
        ("Reporting omissions", "reporting"),
        ("Optional improvements", "optional"),
    ]:
        lines.append(f"## {heading}\n")
        for group in model["groups"]:
            members = [p for p in model["proposals"] if p["proposal_id"] in group["proposal_ids"]]
            statuses = [status_by_id[p["proposal_id"]] for p in members]
            rows = [
                r
                for r in model.get("claim_interval_results", [])
                if set(r["proposal_ids"]).intersection(group["proposal_ids"])
            ]
            interval_section = _interval_section(members, rows)
            group_section = interval_section or (
                "optional"
                if all(s["presentation"] == "optional_improvement" for s in statuses)
                else "reporting"
                if all(p["original"].get("category") == "reporting_gap" for p in members)
                else "material"
            )
            if interval_section in {"neutral", "optional"} and any(
                confirmations.intersection(s["active_human_disposition_ids"]) for s in statuses
            ):
                group_section = "material"
            if group_section != section:
                continue
            lines.extend([f"### {_escaped(members[0]['normalized_concern'])}\n"])
            for proposal, status in zip(members, statuses, strict=True):
                lines.extend(
                    [
                        *_evidence_link_lines(model, proposal),
                        *_record_lines(status),
                        *(
                            _record_lines({"scope_associations": proposal["scope_associations"]})
                            if "scope_associations" in proposal
                            else []
                        ),
                        *_record_lines(
                            {"source_reported_category": proposal["original"].get("category")}
                        ),
                        *_record_lines(
                            {
                                k: proposal[k]
                                for k in (
                                    "claim",
                                    "classification",
                                    "proposed_severity",
                                    "severity_rationale",
                                    "bias_direction",
                                    "repair",
                                    "evidence_links",
                                )
                            }
                        ),
                    ]
                )
                alternatives = [
                    r for r in model["verification"] if r["proposal_id"] == proposal["proposal_id"]
                ]
                lines.extend(_record_lines({"counterevidence_history": alternatives}))
    for row in model.get("claim_interval_results", []):
        if (
            not row["proposal_ids"]
            and row["request"]["context"]["purpose"] == "precision_opportunity"
            and row["classification"] == "supported_across_interval"
        ):
            lines.append(
                "**Optional discussion of precision** "
                + _escaped(row["suggested_wording"] or row["reason"])
                + "\n"
            )
    lines.extend(_interval_lines(model))
    lines.extend(
        [
            "## Numerical checks\n",
            "Executed arithmetic retains proposed input transcriptions. A human concern decision "
            "does not verify numerical extraction or qualify a method receipt.\n",
            *_record_lines(model["arithmetic_results"], "Arithmetic"),
            *_record_lines(model["arithmetic_revalidation"], "Code revalidation"),
            *_record_lines(model["numeric_input_reviews"], "Numeric source review"),
            "Existing R references preserve their own receipt coverage. Partial, zero-evaluated "
            "or blocked execution cannot provide review reassurance.\n",
            *_record_lines(model.get("method_handoffs", []), "Existing method references"),
            "## Coverage, unsupported checks and failures\n",
            "Review coverage remains unavailable. A completed import or render and an empty "
            "findings list cannot establish completed, reassuring review coverage.\n",
            *_table(
                ["Check / scope", "Applicable", "Execution / assessment", "Inspected", "Gaps"],
                [
                    [
                        f"{c['check_id']} / {c.get('comparison_id') or c['study_id']}",
                        c["applicability"],
                        f"{c['execution']} / {c['assessment']}",
                        c["inspected_units"],
                        c.get("missing_materials", []) + c.get("required_source_gaps", []),
                    ]
                    for c in model["coverage"]
                ],
            ),
            *_record_lines(
                {
                    key: model["review_plan"][key]
                    for key in (
                        "requested_profiles",
                        "selected_profiles",
                        "unsupported_profiles",
                        "routing_status",
                        "guidance_status",
                        "limitations",
                    )
                }
            ),
            *_record_lines(
                [
                    {
                        key: value
                        for key, value in source.items()
                        if key
                        not in (
                            "pages",
                            "parsed_sha256",
                            "source_version_id",
                        )
                    }
                    for source in (model["parser_preflight"] or {}).get("sources", [])
                ]
            ),
            *_record_lines(model["failures"]),
            "## Full finding and provenance appendix\n",
            *_record_lines(model["proposals"]),
            *_record_lines(model["groups"]),
            *_record_lines(model["source_run"]),
            *_record_lines(model["lineage"]),
            "## Human decision history\n",
            *_record_lines(model["human_history"]),
            "## Manual INSPECT-SR adoption packet\n",
            "No official assessment or synthesis disposition is created. Manual adoption requires "
            "independent review in the existing two-reviewer/adjudication workflow.\n",
            *_record_lines(model["manual_adoption_packet"]["required_manual_checks"]),
            "The write-once manual adoption packet is stored beside the report model. "
            "It retains every proposal, evidence and human-disposition reference.\n",
        ]
    )
    return "\n".join(lines) + "\n"


def build_report_model(
    repo_root: Path, dossier: dict[str, Any], *, output_root: Path | None = None
) -> dict[str, Any]:
    """Consolidate validated records without changing their scientific or human authority."""
    repo = repo_root.resolve()
    history = load_human_history(repo, dossier)
    proposals = copy.deepcopy(dossier["proposals"])
    source = {
        "reference": str(dossier["run_root"].relative_to(repo)),
        "manifest_sha256": content_hash(dossier["manifest"]),
        "status": dossier["manifest"]["status"],
    }
    calculator_hash = hashlib.sha256(
        (Path(__file__).parent / "numeric.py").read_bytes()
    ).hexdigest()
    reviews = load_input_reviews(repo, dossier)
    model_input_reviews = [r for r in reviews if r["schema_version"] != CLAIM_REVIEW]
    claim_reviews = [r for r in reviews if r["schema_version"] == CLAIM_REVIEW]
    intervals = dossier.get("claim_interval_results", [])
    model = {
        "schema_version": REPORT_SCHEMA,
        "title": TITLE,
        "renderer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_run": source,
        "source_navigation": _source_navigation(
            repo, dossier["bundle"], output_root or dossier["run_root"].parent.parent
        ),
        **{
            key: copy.deepcopy(dossier[key])
            for key in (
                "bundle",
                "study_context",
                "review_plan",
                "coverage",
                "parser_preflight",
                "verification",
                "arithmetic_results",
                "lineage",
            )
        },
        "upstream_metadata": copy.deepcopy(dossier.get("upstream_metadata", {})),
        "failures": copy.deepcopy(dossier.get("failures", [])),
        "human_history": history,
        "numeric_input_reviews": model_input_reviews,
        "method_handoffs": copy.deepcopy(dossier.get("method_handoffs", [])),
        "proposals": proposals,
        "groups": _groups(proposals, intervals),
        "proposal_statuses": _statuses(proposals, dossier["verification"], history),
        "accounted_proposal_ids": [p["proposal_id"] for p in proposals],
        "agent_agreement_is_independent_evidence": False,
        "official_assessment": None,
        "synthesis_disposition": None,
        "review_complete": False,
        "review_coverage_available": False,
        "arithmetic_revalidation": [
            {
                "result_id": r["result_id"],
                "status": "recomputed_with_bound_code"
                if r["calculator"]["source_sha256"] == calculator_hash
                else "historical_code_archive_checked_not_reexecuted",
            }
            for r in dossier["arithmetic_results"]
        ],
        "manual_adoption_packet": {
            "schema_version": "medical_manual_adoption_packet_v1",
            "official_assessment": None,
            "automatic_adoption": False,
            "source_run": source,
            "bundle_sha256": content_hash(dossier["bundle"]),
            "proposal_ids": [p["proposal_id"] for p in proposals],
            "evidence": copy.deepcopy(dossier["bundle"]["evidence"]),
            "human_disposition_ids": [r["disposition_id"] for r in history],
            "arithmetic_result_ids": [r["result_id"] for r in dossier["arithmetic_results"]],
            "method_handoff_ids": [r["handoff_id"] for r in dossier.get("method_handoffs", [])],
            "numeric_input_review_ids": [r["input_review_id"] for r in model_input_reviews],
            "required_manual_checks": [
                "Check original source bytes and version hashes.",
                "Check locators and the proposed observation wording.",
                "Write an independently attributed human rationale retaining agent-origin links.",
                "Use existing INSPECT-SR reviews, adjudication and finalization requirements.",
            ],
        },
    }
    if "claim_interval_results" in dossier:
        model["claim_interval_results"] = copy.deepcopy(intervals)
        model["claim_interval_input_reviews"] = claim_reviews
        model["manual_adoption_packet"]["claim_interval_result_ids"] = [
            r["result_id"] for r in intervals
        ]
        model["manual_adoption_packet"]["claim_interval_input_review_ids"] = [
            r["input_review_id"] for r in claim_reviews
        ]
    if "reading_execution" in dossier:
        model["reading_execution"] = copy.deepcopy(dossier["reading_execution"])
    model["rendered_markdown"] = _markdown(model)
    model["rendered_markdown_sha256"] = hashlib.sha256(
        model["rendered_markdown"].encode()
    ).hexdigest()
    validate_report_model(model, dossier)
    return model


def validate_report_model(model: dict[str, Any], dossier: dict[str, Any]) -> None:
    """Check complete group traceability and unchanged parent evidence/authority."""
    if (
        model.get("schema_version") != REPORT_SCHEMA
        or model.get("title") != TITLE
        or any(model.get(k) is not None for k in ("official_assessment", "synthesis_disposition"))
        or any(
            model.get(k) is not False
            for k in (
                "review_complete",
                "review_coverage_available",
                "agent_agreement_is_independent_evidence",
            )
        )
    ):
        raise ValueError("Medical report schema/authority mismatch.")
    for key in (
        "bundle",
        "proposals",
        "study_context",
        "review_plan",
        "coverage",
        "verification",
        "arithmetic_results",
        "parser_preflight",
        "lineage",
    ):
        if model[key] != dossier[key]:
            raise ValueError("Report source traceability changed.")
    if model.get("claim_interval_results") != dossier.get("claim_interval_results") or (
        "claim_interval_results" in model
    ) != ("claim_interval_input_reviews" in model):
        raise ValueError("Report claim interval source traceability changed.")
    if model.get("method_handoffs", []) != dossier.get("method_handoffs", []):
        raise ValueError("Report numerical handoff traceability changed.")
    if model.get("reading_execution") != dossier.get("reading_execution"):
        raise ValueError("Report Codex reading provenance changed.")
    if model["upstream_metadata"] != dossier.get("upstream_metadata", {}) or (
        model["failures"] != dossier.get("failures", [])
        or model["source_run"]
        != {
            "reference": str(dossier["run_root"].relative_to(dossier["repo_root"])),
            "manifest_sha256": content_hash(dossier["manifest"]),
            "status": dossier["manifest"]["status"],
        }
    ):
        raise ValueError("Report qualifications/source traceability changed.")
    ids = [p["proposal_id"] for p in dossier["proposals"]]
    grouped = [p for g in model["groups"] for p in g["proposal_ids"]]
    if len(ids) != len(set(ids)) or sorted(grouped) != sorted(ids):
        raise ValueError("Every input proposal must appear in exactly one report group.")
    if (
        model["groups"] != _groups(dossier["proposals"], dossier.get("claim_interval_results", []))
        or model["accounted_proposal_ids"] != ids
    ):
        raise ValueError("Report grouping does not preserve exact source membership.")
    for human in model["human_history"]:
        validate_human_record(dossier["repo_root"], human)
    for reviews, results, is_claim in (
        (model["numeric_input_reviews"], dossier["arithmetic_results"], False),
        (
            model.get("claim_interval_input_reviews", []),
            dossier.get("claim_interval_results", []),
            True,
        ),
    ):
        for review in reviews:
            validate_input_review(dossier["repo_root"], review)
            matching = [r for r in results if r["result_id"] == review["result_id"]]
            if (
                (review["schema_version"] == CLAIM_REVIEW) != is_claim
                or len(matching) != 1
                or content_hash(matching[0]) != review["result_sha256"]
            ):
                raise ValueError("Report input review lacks its exact current result.")
    packet = model["manual_adoption_packet"]
    current_renderer = (
        model["renderer_source_sha256"] == hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    )
    if current_renderer or "source_navigation" in model:
        navigation = model.get("source_navigation")
        if (
            not isinstance(navigation, dict)
            or not isinstance(navigation.get("report_output_root"), str)
            or navigation
            != _source_navigation(
                dossier["repo_root"],
                dossier["bundle"],
                Path(navigation["report_output_root"]),
            )
        ):
            raise ValueError("Report source navigation changed or is missing.")
    if "claim_interval_results" in model:
        for key, rows, identifier in (
            ("claim_interval_result_ids", model["claim_interval_results"], "result_id"),
            (
                "claim_interval_input_review_ids",
                model["claim_interval_input_reviews"],
                "input_review_id",
            ),
        ):
            if packet.get(key) != [r[identifier] for r in rows]:
                raise ValueError("Manual adoption packet interval traceability changed.")
    for key, rows, identity_field in (
        ("arithmetic_result_ids", dossier["arithmetic_results"], "result_id"),
        ("method_handoff_ids", dossier.get("method_handoffs", []), "handoff_id"),
        ("numeric_input_review_ids", model["numeric_input_reviews"], "input_review_id"),
    ):
        if (current_renderer or key in packet) and packet.get(key) != [
            row[identity_field] for row in rows
        ]:
            raise ValueError("Manual adoption packet numerical traceability changed.")
    if (
        packet.get("schema_version") != "medical_manual_adoption_packet_v1"
        or packet.get("automatic_adoption") is not False
        or packet.get("official_assessment") is not None
        or packet.get("source_run") != model["source_run"]
        or packet.get("bundle_sha256") != content_hash(dossier["bundle"])
        or packet.get("proposal_ids") != ids
        or packet.get("evidence") != dossier["bundle"]["evidence"]
        or packet.get("human_disposition_ids")
        != [r["disposition_id"] for r in model["human_history"]]
        or not packet.get("required_manual_checks")
    ):
        raise ValueError("Manual adoption packet authority/traceability changed.")
    if (
        model["proposal_statuses"]
        != _statuses(dossier["proposals"], dossier["verification"], model["human_history"])
        or model["rendered_markdown_sha256"]
        != hashlib.sha256(model["rendered_markdown"].encode()).hexdigest()
    ):
        raise ValueError("Report presentation differs from its validated records.")
    if model["renderer_source_sha256"] == hashlib.sha256(
        Path(__file__).read_bytes()
    ).hexdigest() and (model["rendered_markdown"] != _markdown(model)):
        raise ValueError("Report presentation differs from its bound renderer.")


def render_review(
    repo_root: Path,
    source_run: Path,
    *,
    output_root: Path | None = None,
    html: bool = False,
    pdf: bool = False,
) -> Path:
    """Create a fresh private report run; optional R/Quarto rendering fails explicitly."""
    repo = repo_root.resolve()
    root = private_path(repo, output_root or PRIVATE_RUNS, PRIVATE_RUNS)
    dossier = load_dossier(repo, source_run)
    model = build_report_model(repo, dossier, output_root=root)
    if (
        len((json.dumps(model, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())
        > MAX_JSON_BYTES
    ):
        raise ValueError("Report exceeds 20 MiB; explicit bounded splitting is required.")
    template = repo / "notebooks/medical_manuscript_review.qmd"
    template_bytes = template.read_bytes() if html or pdf else None
    binding = {
        "source_run_reference": str(dossier["run_root"].relative_to(repo)),
        "source_manifest_sha256": content_hash(dossier["manifest"]),
        "report_model_sha256": content_hash(model),
        "report_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "template_sha256": hashlib.sha256(template_bytes).hexdigest() if template_bytes else None,
        "html": html,
        "pdf": pdf,
    }
    run, manifest = create_run(
        repo_root=repo,
        output_root=root,
        study_id=dossier["bundle"]["study_id"],
        categories=["medical_review"],
        config_path=dossier["run_root"] / "processed/medical_review/bundle.json",
        input_paths=[],
        settings={
            **binding,
            "medical_report_key": content_hash(binding),
            "offline": True,
            "allow_llm": False,
            "allow_web_search": False,
        },
    )
    try:
        renderer = run / "generated/medical_review/code/reporting.py"
        renderer.parent.mkdir(parents=True)
        renderer.write_bytes(Path(__file__).read_bytes())
        if hashlib.sha256(renderer.read_bytes()).hexdigest() != binding["report_code_sha256"]:
            raise ValueError("Report renderer changed during execution.")
        update_run(manifest, artifact=str(renderer))
        for name, value in (
            ("bundle", dossier["bundle"]),
            ("report_model", model),
            ("manual_adoption_packet", model["manual_adoption_packet"]),
        ):
            path = run / f"processed/medical_review/{name}.json"
            write_json(path, value)
            update_run(manifest, artifact=str(path))
        reports = run / "reports/medical_review"
        reports.mkdir(parents=True)
        markdown = reports / "review.md"
        markdown.write_text(model["rendered_markdown"], encoding="utf-8")
        update_run(manifest, artifact=str(markdown))
        if html or pdf:
            qmd = reports / "review.qmd"
            qmd.write_bytes(template_bytes)
            update_run(manifest, artifact=str(qmd))
            env = {
                **os.environ,
                "MEDICAL_REVIEW_REPORT_JSON": str(
                    run / "processed/medical_review/report_model.json"
                ),
            }
            runtime = {}
            for executable, arguments in (
                ("quarto", ["--version"]),
                ("Rscript", ["--version"]),
            ):
                version = subprocess.run(
                    [executable, *arguments], capture_output=True, timeout=30, check=True
                )
                runtime[executable] = (
                    (version.stdout + version.stderr).decode("utf-8", errors="replace").strip()
                )
            runtime_path = reports / "runtime.json"
            write_json(runtime_path, runtime)
            update_run(manifest, artifact=str(runtime_path))
            for format_, requested in (("html", html), ("pdf", pdf)):
                if not requested:
                    continue
                result = subprocess.run(
                    ["quarto", "render", str(qmd), "--to", format_],
                    cwd=reports,
                    env=env,
                    capture_output=True,
                    timeout=180,
                    check=False,
                )
                log = reports / f"quarto-{format_}.log"
                log.write_bytes(result.stdout + b"\n" + result.stderr)
                update_run(manifest, artifact=str(log))
                if result.returncode:
                    raise ValueError(f"Quarto {format_} render failed; see the private run log.")
                update_run(manifest, artifact=str(reports / f"review.{format_}"))
        if (
            content_hash(load_dossier(repo, source_run)["manifest"])
            != binding["source_manifest_sha256"]
        ):
            raise ValueError("Report source changed during rendering.")
        update_run(manifest, stage="medical-report", status="completed")
        update_run(manifest, status="completed")
    except Exception as error:
        update_run(manifest, status="failed", error=str(error))
        raise
    return run
