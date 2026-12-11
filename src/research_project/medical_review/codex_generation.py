"""Validate generated proposals and derive a scoped reading layer without rewriting imports."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from research_project.medical_review.bundle import resolve_source_object
from research_project.medical_review.codex_backend import MODEL
from research_project.medical_review.codex_citations import normalize_citations, resolve_citation
from research_project.medical_review.importer import validate_upstream
from research_project.medical_review.records import UPSTREAM_SCHEMA_HASH, content_hash, read_json

LEGACY_GENERATION = "medical_codex_generation_v1"
GENERATION_SCHEMA = "medical_codex_generation_v2"


def output_schema(repo: Path, generation: str = GENERATION_SCHEMA) -> dict[str, Any]:
    """Reuse the exact pinned output vocabulary; no human or qualified-result fields."""
    upstream = read_json(repo / "config/medical_review/upstream/reviewer_output.schema.json")
    review = {k: v for k, v in upstream.items() if k not in {"$schema", "$id", "$defs"}}
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "schema_version": {"type": "string", "enum": [generation]},
            "review": review,
            "associations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "finding_id": {"type": "string"},
                        "study_id": {"type": "string"},
                        "comparison_id": {"type": ["string", "null"]},
                        "check_ids": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["finding_id", "study_id", "comparison_id", "check_ids"],
                },
            },
        },
        "required": ["schema_version", "review", "associations"],
        "$defs": upstream.get("$defs", {}),
    }

    if generation == GENERATION_SCHEMA:
        from research_project.medical_review.claim_interval import claim_schema

        schema["properties"]["claim_intervals"] = {"type": "array", "items": claim_schema()}
        schema["required"].append("claim_intervals")
    elif generation != LEGACY_GENERATION:
        raise ValueError("Unsupported Codex generation schema.")
    return schema


def bound_generation(schema, dependencies):
    """Identify the registered generation schema independently of citation transformation."""
    expected = dependencies.get("generation_schema_sha256")
    if expected is not None and expected != content_hash(schema):
        raise ValueError("Registered generation schema differs from the requested schema digest.")
    for name in (LEGACY_GENERATION, GENERATION_SCHEMA):
        if schema.get("properties", {}).get("schema_version", {}).get("enum") == [name]:
            if name == GENERATION_SCHEMA and expected is None:
                break
            return name
    raise ValueError("Unsupported registered generation schema.")


def validate_generation(
    repo: Path,
    envelope: Any,
    bundle: dict[str, Any],
    packet: dict[str, Any],
    *,
    version: int = 1,
    expected_generation: str | None = None,
    registered_schema: dict | None = None,
) -> None:
    generation = envelope.get("schema_version") if isinstance(envelope, dict) else None
    fields = {"schema_version", "review", "associations"}
    if generation == GENERATION_SCHEMA:
        fields.add("claim_intervals")
    if (
        generation not in (GENERATION_SCHEMA, LEGACY_GENERATION)
        or (expected_generation is not None and generation != expected_generation)
        or set(envelope) != fields
    ):
        raise ValueError("Unsupported Codex generation envelope; authority fields refused.")
    review = envelope["review"]
    if version not in (1, 2):
        raise ValueError("Unsupported citation transformation version.")
    checked = normalize_citations(review, content_hash(envelope))[0] if version == 2 else review
    validate_upstream(checked, repo, UPSTREAM_SCHEMA_HASH)
    if review["paper_id"] != bundle.get("upstream_paper_id"):
        raise ValueError("Codex generation paper identity mismatch.")
    associations = envelope["associations"]
    findings = {f["id"]: f for f in review["findings"]}
    if not isinstance(associations, list) or any(not isinstance(a, dict) for a in associations):
        raise ValueError("Codex finding associations must be explicit records.")
    if (version == 1 and len(associations) != len(findings)) or {
        a.get("finding_id") for a in associations
    } != set(findings):
        raise ValueError("Codex finding associations must account for each finding exactly once.")
    scopes = {(c["study_id"], c.get("comparison_id"), c["check_id"]) for c in packet["checks"]}
    studies = {s["study_id"] for s in bundle["studies"]}
    comparisons = {(c["study_id"], c["comparison_id"]) for c in bundle.get("comparisons", [])}
    if version == 2:
        keys = [
            (a.get("finding_id"), a.get("study_id"), a.get("comparison_id")) for a in associations
        ]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate finding scope association.")
        for fid in findings:
            if len({a.get("study_id") for a in associations if a.get("finding_id") == fid}) != 1:
                raise ValueError("A finding cannot silently combine different studies.")
    for association in associations:
        if set(association) != {"finding_id", "study_id", "comparison_id", "check_ids"}:
            raise ValueError("Unsupported Codex association fields.")
        study, comparison, checks = [
            association[k] for k in ("study_id", "comparison_id", "check_ids")
        ]
        if study not in studies or (
            comparison is not None and (study, comparison) not in comparisons
        ):
            raise ValueError("Codex finding has an unknown study/comparison scope.")
        if (
            not isinstance(checks, list)
            or any(not isinstance(c, str) or (study, comparison, c) not in scopes for c in checks)
            or len(checks) != len(set(checks))
        ):
            raise ValueError("Codex finding check scope does not match the prepared packet.")
        allowed_reports = {r["report_id"] for r in bundle["reports"] if study in r["study_ids"]}
        if comparison is not None:
            row = next(c for c in bundle["comparisons"] if c["comparison_id"] == comparison)
            if row.get("report_ids"):
                allowed_reports &= set(row["report_ids"])
        aliases = {s["alias"]: s for s in packet["sources"]}
        for obj in findings[association["finding_id"]]["source_objects"]:
            if version == 2:
                resolve_citation(bundle, packet, obj, study, comparison)
            source = aliases.get(obj.get("path"))
            if source is None:
                matches = [
                    d
                    for d in bundle["documents"]
                    if d["availability"] == "supplied"
                    and obj.get("path") in d.get("upstream_paths", [])
                ]
                if len(matches) == 1:
                    source = matches[0]
            if source is not None and not set(source["report_ids"]).intersection(allowed_reports):
                raise ValueError("Codex citation refers to a different study/comparison scope.")
            # Inexact, unknown or ambiguous anchors remain explicit unresolved proposals.

    if generation == GENERATION_SCHEMA:
        from research_project.medical_review.claim_interval import validate_claim
        from research_project.medical_review.claim_interval_records import validate_claim_list

        claims = validate_claim_list(envelope["claim_intervals"])
        units = {u["evidence_id"] for s in packet["sources"] for u in s["units"]}
        submitted = set()
        schema = (
            registered_schema["properties"]["claim_intervals"]["items"]
            if registered_schema
            else None
        )
        for claim in claims:
            validate_claim(claim, schema)
            fid = claim.get("finding_id")
            scope = (claim.get("study_id"), claim.get("comparison_id"), "inference.claim_interval")
            if scope not in scopes:
                raise ValueError(
                    "Claim interval references a check outside the prepared packet scope."
                )
            if fid is not None and (
                fid not in findings
                or findings[fid]["claim_text"] != claim.get("claim")
                or not any(
                    a["finding_id"] == fid
                    and (a["study_id"], a["comparison_id"]) == scope[:2]
                    and scope[2] in a["check_ids"]
                    for a in associations
                )
            ):
                raise ValueError(
                    "Claim interval finding identity, text or association scope differs."
                )
            if fid is not None:
                submitted.add((fid, *scope[:2]))
            # Never admit evidence from the larger private bundle outside the bounded packet.
            refs = (
                claim.get("claim_source"),
                (claim.get("interval") or {}).get("source"),
                (claim.get("region") or {}).get("source"),
                (claim.get("context") or {}).get("method_source"),
            )
            for ref in refs:
                if ref is not None and (
                    not isinstance(ref, dict) or ref.get("evidence_id") not in units
                ):
                    raise ValueError("Claim interval evidence is outside the prepared packet.")

        needed = {
            (a["finding_id"], a["study_id"], a["comparison_id"])
            for a in associations
            if "inference.claim_interval" in a["check_ids"]
        }
        if needed != submitted:
            raise ValueError("Each claim interval finding requires its own scoped extraction.")


def derived_payload(envelope: dict[str, Any], *, version: int = 1) -> dict[str, Any]:
    """Namespace model-local finding identities; original envelope remains byte-exact."""
    review = copy.deepcopy(envelope["review"])
    if version == 2:
        review = normalize_citations(review, content_hash(envelope))[0]
    elif version != 1:
        raise ValueError("Unsupported citation transformation version.")
    prefix = "codex-" + content_hash(envelope)[:24] + "-"
    for finding in review["findings"]:
        finding["id"] = prefix + finding["id"]
    return review


def reading_proposals(
    proposals: list[dict[str, Any]],
    envelope: dict[str, Any],
    bundle: dict[str, Any],
    packet: dict[str, Any],
    *,
    envelope_sha256: str,
    packet_sha256: str,
    runtime: dict[str, Any],
    version: int = 1,
) -> list[dict[str, Any]]:
    """A new overlay bound to the original import; historical proposals stay unchanged."""
    prefix = "codex-" + content_hash(envelope)[:24] + "-"
    associations = {prefix + a["finding_id"]: a for a in envelope["associations"]}
    indexed_ids = {u["evidence_id"] for s in packet["sources"] for u in s["units"]}
    result = copy.deepcopy(proposals)
    for proposal in result:
        association = associations[proposal["original_finding_id"]]
        scoped = [
            a
            for a in envelope["associations"]
            if prefix + a["finding_id"] == proposal["original_finding_id"]
        ]
        proposal["study_id"] = association["study_id"]
        proposal["comparison_id"] = association["comparison_id"]
        proposal["check_ids"] = association["check_ids"]
        proposal["report_ids"] = [
            r["report_id"] for r in bundle["reports"] if association["study_id"] in r["study_ids"]
        ]
        if association["comparison_id"] is not None:
            comparison = next(
                c
                for c in bundle["comparisons"]
                if c["comparison_id"] == association["comparison_id"]
            )
            if comparison.get("report_ids"):
                proposal["report_ids"] = comparison["report_ids"]
        if version == 2:
            proposal["scope_associations"] = copy.deepcopy(scoped)
            proposal["comparison_id"] = scoped[0]["comparison_id"] if len(scoped) == 1 else None
            proposal["check_ids"] = sorted({c for a in scoped for c in a["check_ids"]})
            reports = set()
            for a in scoped:
                allowed = {
                    r["report_id"] for r in bundle["reports"] if a["study_id"] in r["study_ids"]
                }
                if a["comparison_id"] is not None:
                    comparison = next(
                        c for c in bundle["comparisons"] if c["comparison_id"] == a["comparison_id"]
                    )
                    if comparison.get("report_ids"):
                        allowed &= set(comparison["report_ids"])
                reports |= allowed
            proposal["report_ids"] = sorted(reports)
        proposal["origin"] = {
            **proposal["origin"],
            "type": "codex_reading",
            "backend": "codex_cli",
            "model": runtime.get("effective_model"),
            "requested_model": MODEL,
            "reasoning": "max",
            "prompt_sha256": packet_sha256,
            "generation_sha256": envelope_sha256,
            "output_upstream_revision": None,
        }
        proposal["evidence_links"] = []
        if version == 2:
            original = next(
                f
                for f in envelope["review"]["findings"]
                if prefix + f["id"] == proposal["original_finding_id"]
            )
            derived = proposal["original"]["source_objects"]
            for obj, normalized in zip(original["source_objects"], derived, strict=True):
                links = [
                    resolve_citation(bundle, packet, obj, a["study_id"], a["comparison_id"])
                    for a in scoped
                ]
                link = links[0]
                if any(candidate["resolution"] != "exact" for candidate in links):
                    link = next(
                        candidate for candidate in links if candidate["resolution"] != "exact"
                    )
                link["original_source_object_id"] = obj["id"]
                link["source_object_id"] = normalized["id"]
                proposal["evidence_links"].append(link)
            continue
        for obj in proposal["original"]["source_objects"]:
            link = resolve_source_object(bundle, obj)
            if link.get("evidence_id") not in indexed_ids:
                link = {
                    "source_object_id": obj["id"],
                    "resolution": "unresolved",
                    "evidence_id": None,
                    "reason": "Citation is not an exact, unique prepared packet unit.",
                }
            proposal["evidence_links"].append(link)
    return result


def observed_metadata(events: Path) -> dict[str, Any]:
    """CLI events do not establish provider request count, cost or effective model identity."""
    usage = None
    import json

    for line in events.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict):
            usage = event["usage"]
    return {
        "effective_model": None,
        "model_calls": None,
        "token_usage": usage,
        "cost_estimate": None,
        "search_activity": [],
        "provider_fallbacks": [],
    }
