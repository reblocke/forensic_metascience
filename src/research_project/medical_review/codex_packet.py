"""Deterministic offline citation indexing and an allowlisted medical reading packet."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from research_project.inspect_sr.records import evidence_id
from research_project.medical_review.bundle import load_bundle, validate_bundle
from research_project.medical_review.codex_backend import INSTRUCTIONS, MODEL, execution_policy
from research_project.medical_review.codex_generation import output_schema
from research_project.medical_review.codex_qualification import validate_qualification
from research_project.medical_review.context import build_study_context
from research_project.medical_review.evaluation_packets import _source_path
from research_project.medical_review.preflight import structural_preflight
from research_project.medical_review.records import (
    PRIVATE_SOURCES,
    content_hash,
    private_path,
    read_json,
    write_json,
)
from research_project.medical_review.routing import build_review_plan, resolve_bundle_profiles

PACKET_SCHEMA = "medical_codex_packet_v2"
GUIDANCE_STATUS = "unavailable_no_guideline_specific_claims"
PACKET_LIMITATIONS = (
    "Source semantics and visual fidelity are unverified.",
    "Page numbers are one-based physical PDF pages; text units have no invented page.",
    "Tables, figures, reading order and extraction may be incomplete.",
    "Empty findings never establish completed coverage.",
)


def _encoded(packet: dict[str, Any]) -> bytes:
    return (json.dumps(packet, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def _packet_checks(plan: dict[str, Any], schema: str) -> list[dict[str, Any]]:
    # The planner takes question and safeguard from public rules. Operator
    # applicability overrides, private rationales and context stay local.
    fields = ("check_id", "study_id", "comparison_id", "question", "safeguard")
    if schema == PACKET_SCHEMA:
        fields += ("review_stage", "required_source_role_groups")
    elif schema != "medical_codex_packet_v1":
        raise ValueError("Unsupported Codex review packet schema.")
    return [{key: row[key] for key in fields} for row in plan["checks"]]


def _prompt_bytes(repo: Path, raw: bytes) -> int:
    # Bound the packet, explicit instructions, output contract and qualified CLI
    # context together. Never use a byte budget as a token-context guarantee.
    return (
        len(
            json.dumps(
                {
                    "input": [
                        {
                            "type": "message",
                            "role": "user",
                            "content": [
                                {
                                    "type": "input_text",
                                    "text": raw.decode("utf-8"),
                                }
                            ],
                        }
                    ],
                    "text": {
                        "format": {
                            "name": "codex_output_schema",
                            "schema": output_schema(repo),
                            "strict": True,
                            "type": "json_schema",
                        },
                        "verbosity": "low",
                    },
                },
                ensure_ascii=False,
            ).encode()
        )
        + len(INSTRUCTIONS.encode())
        + execution_policy()["max_runtime_context_bytes"]
    )


def _expected_sources(bundle, preflight):
    """Reconstruct the complete source allowlist from source bytes, not packet claims."""
    result = []
    for position, (doc, parsed) in enumerate(
        zip(bundle["documents"], preflight["sources"], strict=True)
    ):
        alias = f"source-{position + 1:04d}"
        entry = {
            "alias": alias,
            **{
                k: doc.get(k)
                for k in (
                    "source_id",
                    "source_version_id",
                    "sha256",
                    "role",
                    "availability",
                    "report_ids",
                )
            },
            "extraction_status": parsed["extraction_status"],
            "parser": parsed["parser"],
            "limitations": parsed["limitations"],
            "units": [],
        }
        for page in parsed["pages"]:
            page_index, text = page["page_index"], page["text"]
            for unit_index, offset in enumerate(range(0, len(text), 1000)):
                quote = text[offset : offset + 1000]
                if not quote.strip():
                    continue
                parser = parsed["parser"]
                locator = f"page_index={page_index};characters={offset}:{offset + len(quote)}"
                page_name = page_index if page_index is not None else "text"
                entry["units"].append(
                    {
                        "evidence_id": evidence_id(
                            doc["source_version_id"],
                            locator,
                            quote,
                            parser["id"],
                            parser["version"],
                        ),
                        "quote": quote,
                        "page": page_index + 1 if page_index is not None else None,
                        "page_label": None,
                        "section": f"{alias}:page-{page_name}:unit-{unit_index + 1}",
                    }
                )
        result.append(entry)
    return result


def prepare_packet(
    repo: Path,
    bundle_path: Path,
    *,
    qualification: Path | None,
    profiles: list[str] | None = None,
    max_source_bytes: int | None = None,
) -> dict[str, Path]:
    """Preserve the original, index new unverified anchors and never call a provider.

    A missing qualification is only useful for synthetic/offline packet tests. The
    CLI requires a successful qualification and live execution rechecks it.
    """
    bundle, digest = load_bundle(repo, bundle_path)
    if bundle.get("codex_packet"):
        raise ValueError("Prepare from an original source bundle, not an already indexed revision.")
    receipt = validate_qualification(repo, qualification) if qualification else None
    policy = execution_policy()
    maximum = policy["max_source_bytes"] if max_source_bytes is None else max_source_bytes
    if type(maximum) is not int or not 0 < maximum <= policy["max_source_bytes"]:
        raise ValueError("Invalid source-byte limit.")
    sources = [d for d in bundle["documents"] if d["availability"] == "supplied"]
    paths = [_source_path(repo, {"bundle": bundle}, d) for d in sources]
    if sum(p.stat().st_size for p in paths) > maximum:
        raise ValueError("Codex source-byte limit exceeded before extraction.")
    preflight = structural_preflight(repo, bundle)
    # Applicability remains an operator planning hint; annotations never enter the packet.
    context = build_study_context(bundle, bundle.get("context_fields"))
    bundle_profiles = resolve_bundle_profiles(bundle, profiles)
    plan = build_review_plan(bundle, context, bundle_profiles, repo)
    key = content_hash(
        {
            "bundle": digest,
            "bundle_profiles": bundle_profiles,
            "preflight": content_hash(preflight),
            "plan": content_hash(plan),
            "policy": policy,
            "qualification": receipt["receipt_sha256"] if receipt else None,
            "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        }
    )
    root = private_path(
        repo, PRIVATE_SOURCES / bundle["study_id"] / "codex_packets" / key, PRIVATE_SOURCES
    )
    result = {
        "bundle": root / "bundle.json",
        "packet": root / "packet.json",
        "authorization_template": root / "authorization.template.json",
    }
    if root.exists():
        validate_packet(repo, result["bundle"])
        return result
    packet = {
        "schema_version": PACKET_SCHEMA,
        "paper_id": bundle.get("upstream_paper_id"),
        "studies": [{"study_id": s["study_id"]} for s in bundle["studies"]],
        "reports": [
            {"report_id": r["report_id"], "study_ids": r["study_ids"]} for r in bundle["reports"]
        ],
        "comparisons": [
            {k: c.get(k) for k in ("comparison_id", "study_id", "report_ids")}
            for c in bundle.get("comparisons", [])
        ],
        "checks": _packet_checks(plan, PACKET_SCHEMA),
        "routing": {
            "requested_profiles": plan["requested_profiles"],
            "selected_profiles": plan["selected_profiles"],
            "unsupported_profiles": plan["unsupported_profiles"],
            "routing_status": plan["routing_status"],
        },
        "sources": _expected_sources(bundle, preflight),
        "guidance_status": GUIDANCE_STATUS,
        "limitations": list(PACKET_LIMITATIONS),
    }
    raw = _encoded(packet)
    if _prompt_bytes(repo, raw) > policy["max_prompt_bytes"]:
        raise ValueError(
            "Complete Codex packet prompt exceeds byte limit; no truncation permitted."
        )
    root.mkdir(parents=True)
    indexed = copy.deepcopy(bundle)
    indexed["revision"] += 1
    # Retain the operator's bundle-level scope. The plan already incorporates
    # each comparison's declarations; propagating their union would change sibling scopes.
    indexed["profile_ids"] = bundle_profiles
    for position, (doc, parsed) in enumerate(
        zip(indexed["documents"], preflight["sources"], strict=True)
    ):
        alias = f"source-{position + 1:04d}"
        if doc["availability"] != "supplied":
            continue
        doc["upstream_paths"] = [*doc.get("upstream_paths", []), alias]
        for page in parsed["pages"]:
            page_index, text = page["page_index"], page["text"]
            parsed_path = (
                root
                / "extracted"
                / f"{alias}-{page_index if page_index is not None else 'text'}.txt"
            )
            parsed_path.parent.mkdir(exist_ok=True)
            with parsed_path.open("x", encoding="utf-8") as stream:
                stream.write(text)
            parsed_hash = hashlib.sha256(parsed_path.read_bytes()).hexdigest()
            # Exact bounded text slices preserve every character without asserting
            # paragraph/table semantics. Whole units must be quoted by the model.
            for unit_index, offset in enumerate(range(0, len(text), 1000)):
                quote = text[offset : offset + 1000]
                if not quote.strip():
                    continue
                page_name = page_index if page_index is not None else "text"
                section = f"{alias}:page-{page_name}:unit-{unit_index + 1}"
                locator = f"page_index={page_index};characters={offset}:{offset + len(quote)}"
                parser = parsed["parser"]
                anchor = {
                    "evidence_id": evidence_id(
                        doc["source_version_id"], locator, quote, parser["id"], parser["version"]
                    ),
                    "source_version_id": doc["source_version_id"],
                    "locator": locator,
                    "raw_value": quote,
                    "parser": parser,
                    "parsed_path": parsed_path.relative_to(repo).as_posix(),
                    "parsed_sha256": parsed_hash,
                    "page_index": page_index,
                    "upstream_page": page_index + 1 if page_index is not None else None,
                    "page_label": None,
                    "section": section,
                    "visual_inspected": False,
                    "source_semantics_verified": False,
                }
                indexed["evidence"].append(anchor)
    with result["packet"].open("xb") as stream:
        stream.write(raw)
    indexed["codex_packet"] = {
        "schema_version": "medical_codex_packet_binding_v1",
        "parent_bundle_sha256": digest,
        "catalogue_sha256": plan["catalogue_sha256"],
        "packet_path": result["packet"].relative_to(repo).as_posix(),
        "packet_sha256": hashlib.sha256(raw).hexdigest(),
        "policy_sha256": content_hash(policy),
        "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "qualification_sha256": receipt["receipt_sha256"] if receipt else None,
    }
    indexed_hash = validate_bundle(repo, indexed)
    write_json(result["bundle"], indexed)
    write_json(
        result["authorization_template"],
        {
            "schema_version": "medical_source_authorization_v2",
            "bundle_sha256": indexed_hash,
            "sources": [
                {
                    "source_version_id": d["source_version_id"],
                    "sha256": d["sha256"],
                    "classification": d["permissions"]["classification"],
                }
                for d in sources
            ],
            "provider": "openai",
            "backend": "codex_cli",
            "model": MODEL,
            "purposes": ["medical_review"],
            "tools": [],
            "allow_web_search": False,
            "packet_sha256": indexed["codex_packet"]["packet_sha256"],
            "execution_policy_sha256": content_hash(policy),
            "valid_from": None,
            "valid_until": None,
            "approver": None,
            "rationale": None,
        },
    )
    return result


def validate_packet(repo: Path, bundle_path: Path) -> dict[str, Any]:
    bundle, _ = load_bundle(repo, bundle_path)
    binding = bundle.get("codex_packet", {})
    if binding.get("schema_version") != "medical_codex_packet_binding_v1" or binding.get(
        "policy_sha256"
    ) != content_hash(execution_policy()):
        raise ValueError("Unsupported or changed Codex packet policy.")
    if binding.get("builder_sha256") != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError("Codex packet builder changed; prepare a new original-bundle revision.")
    path = private_path(repo, Path(binding["packet_path"]), PRIVATE_SOURCES / bundle["study_id"])
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != binding["packet_sha256"]:
        raise ValueError("Codex packet bytes changed.")
    packet = read_json(path)
    if packet.get("schema_version") != PACKET_SCHEMA or packet.get("paper_id") != bundle.get(
        "upstream_paper_id"
    ):
        raise ValueError("Codex packet identity mismatch.")
    plan = build_review_plan(
        bundle,
        build_study_context(bundle, bundle.get("context_fields")),
        None,
        repo,
    )
    if binding.get("catalogue_sha256") != plan["catalogue_sha256"]:
        raise ValueError("Medical catalogue changed; prepare a new source packet.")
    validate_packet_content(repo, bundle, packet, plan=plan)
    if _prompt_bytes(repo, raw) > execution_policy()["max_prompt_bytes"]:
        raise ValueError("Codex packet prompt byte limit exceeded.")
    return {"bundle": bundle, "packet": packet, "raw": raw}


def validate_packet_content(
    repo: Path, bundle: dict[str, Any], packet: dict[str, Any], *, plan: dict[str, Any]
) -> None:
    """Re-extract source units and compare with the caller's verified current or historical plan."""
    for doc in bundle["documents"]:
        if doc["availability"] == "supplied":
            _source_path(repo, {"bundle": bundle}, doc)
    expected_sources = _expected_sources(bundle, structural_preflight(repo, bundle))
    if (
        set(packet)
        != {
            "schema_version",
            "paper_id",
            "studies",
            "reports",
            "comparisons",
            "checks",
            "routing",
            "sources",
            "guidance_status",
            "limitations",
        }
        or packet["checks"] != _packet_checks(plan, packet["schema_version"])
        or (
            packet["schema_version"] == PACKET_SCHEMA
            and (
                packet["guidance_status"] != GUIDANCE_STATUS
                or packet["limitations"] != list(PACKET_LIMITATIONS)
            )
        )
        or packet["sources"] != expected_sources
        or packet["studies"] != [{"study_id": s["study_id"]} for s in bundle["studies"]]
        or packet["reports"]
        != [{"report_id": r["report_id"], "study_ids": r["study_ids"]} for r in bundle["reports"]]
        or packet["comparisons"]
        != [
            {k: c.get(k) for k in ("comparison_id", "study_id", "report_ids")}
            for c in bundle.get("comparisons", [])
        ]
        or packet["routing"]
        != {
            k: plan[k]
            for k in (
                "requested_profiles",
                "selected_profiles",
                "unsupported_profiles",
                "routing_status",
            )
        }
    ):
        raise ValueError("Codex packet allowlist, source units or scope changed.")
