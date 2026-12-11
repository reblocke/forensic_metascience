"""Output-free, deterministic medical routing; model-assisted routing requires a live receipt."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from research_project.medical_review.bundle import unreviewed_report_ids
from research_project.medical_review.context import validate_study_context
from research_project.medical_review.records import content_hash, identity, read_json

APPRAISAL_CROSSWALK = "config/medical_review/statistical_appraisal_v1.md"


def resolve_bundle_profiles(bundle: dict[str, Any], profiles: list[str] | None) -> list[str]:
    """Resolve design overrides and the protocol stage before routing individual comparisons."""
    declared = bundle.get("profile_ids") or []
    if profiles and any(p != "protocol" for p in profiles):
        declared = [p for p in declared if p == "protocol"]
    return list(dict.fromkeys([*(profiles or []), *declared]))


def _timing_sources(scope: dict[str, Any], evidence_versions: dict[str, str]) -> set[str]:
    reported = scope["fields"]["prespecified_exploratory"]["reported"]
    value = reported.get("value")
    if (
        reported["status"] == "known"
        and isinstance(value, dict)
        and value.get("timing_relative_to_outcome_access") in ("before", "at_access", "after")
    ):
        return {evidence_versions[e] for e in reported["evidence_ids"]}
    return set()


def build_review_plan(
    bundle: dict[str, Any], context: dict[str, Any], profiles: list[str] | None, repo_root: Path
) -> dict[str, Any]:
    validate_study_context(context, bundle)
    catalogue = read_json(repo_root / "config/medical_review/check_catalogue.json")
    guidance = read_json(repo_root / "config/medical_review/guidance_registry.json")
    if (
        catalogue.get("schema_version") != "medical_check_catalogue_v1"
        or guidance.get("schema_version") != "medical_guidance_registry_v1"
    ):
        raise ValueError("Unsupported medical catalogue/guidance registry.")
    crosswalk = repo_root.resolve() / APPRAISAL_CROSSWALK
    source = catalogue.get("rule_provenance", {}).get("statistical_appraisal", {})
    if (
        source.get("path") != APPRAISAL_CROSSWALK
        or crosswalk.resolve() != crosswalk
        or not crosswalk.is_file()
        or hashlib.sha256(crosswalk.read_bytes()).hexdigest() != source.get("sha256")
    ):
        raise ValueError("Medical statistical appraisal crosswalk or hash mismatch.")
    _validate_prompt_sources(repo_root, catalogue)
    profiles = resolve_bundle_profiles(bundle, profiles)
    all_profiles = catalogue["supported_profiles"]
    comparisons_by_study = {s["study_id"]: [] for s in bundle["studies"]}
    declarations = []
    for comparison in bundle.get("comparisons", []):
        comparisons_by_study[comparison["study_id"]].append(comparison)
        declarations.append(comparison.get("profile_ids") or [])
    if not all(comparisons_by_study.values()):
        declarations.append([])  # A study without comparisons has a study-wide review scope.
    requested = list(dict.fromkeys([*profiles, *(p for row in declarations for p in row)]))
    if not set(requested) <= set(catalogue["recognized_routes"]):
        raise ValueError("Unknown medical profile route.")
    # A protocol specifies stage. A declared unsupported design is still a known design.
    design_defaults = [p for p in profiles if p != "protocol"]
    bundle_protocol = "protocol" in profiles
    supported = [p for p in requested if p in all_profiles]
    missing_design = not design_defaults and any(
        set(row) == {"protocol"} or (not row and (bundle_protocol or not supported))
        for row in declarations
    )
    unresolved = not requested or "other" in requested or missing_design
    selected = list(all_profiles) if unresolved else supported
    unsupported = [
        p for p in requested if p in {"systematic_review_meta_analysis", "methods", "other"}
    ]
    evidence_versions = {e["evidence_id"]: e["source_version_id"] for e in bundle["evidence"]}
    timing_sources = {
        (scope["study_id"], scope.get("comparison_id")): _timing_sources(scope, evidence_versions)
        for scope in [*context["studies"], *context["comparisons"]]
    }
    enabled = []
    for pack in guidance["packs"]:
        if pack.get("approved") is True and pack.get("available") is True:
            # Approved guidance loading needs immutable, reviewed source bytes, not flags alone.
            raise ValueError(
                "Guidance activation requires verified sources, not approval flags alone."
            )
    checks = []
    overrides = {
        (row["check_id"], row["study_id"], row.get("comparison_id")): row
        for row in bundle.get("planned_checks", [])
    }
    unreviewed = unreviewed_report_ids(bundle)
    used_overrides = set()
    for study in bundle["studies"]:
        reports = {r["report_id"] for r in bundle["reports"] if study["study_id"] in r["study_ids"]}
        comparisons = comparisons_by_study[study["study_id"]] or [{"comparison_id": None}]
        for comparison in comparisons:
            comparison_id = comparison["comparison_id"]
            declared = comparison.get("profile_ids") or []
            protocol = bundle_protocol or "protocol" in declared
            scope_profiles = [p for p in declared if p != "protocol"]
            if declared and not scope_profiles:
                scope_profiles = design_defaults
            scope_unresolved = not scope_profiles and (unresolved or comparison_id is not None)
            if "other" in scope_profiles:
                scope_unresolved = True
                scope_profiles = all_profiles
            elif not scope_profiles:
                scope_profiles = selected
            scope_reports = reports
            if comparison.get("report_ids"):
                scope_reports = reports.intersection(comparison["report_ids"])
            sources = [
                d for d in bundle["documents"] if scope_reports.intersection(d["report_ids"])
            ]
            # Keep candidate sources in the plan for tracing unresolved mappings.
            supplied_roles = {
                d["role"]
                for d in sources
                if d["availability"] == "supplied" and not unreviewed.intersection(d["report_ids"])
            }
            timed_versions = timing_sources[study["study_id"], comparison_id]
            for rule in catalogue["checks"]:
                if rule["module"] != "core" and not set(rule["profiles"]).intersection(
                    scope_profiles
                ):
                    continue
                key = (rule["check_id"], study["study_id"], comparison_id)
                override_key = (
                    key if key in overrides else (rule["check_id"], study["study_id"], None)
                )
                override = overrides.get(override_key)
                role_groups = rule["required_source_role_groups"]
                if protocol:
                    # The protocol itself can supply the primary text of a design review.
                    role_groups = [
                        ["manuscript", "protocol"] if roles == ["manuscript"] else roles
                        for roles in role_groups
                    ]
                prespecification = rule["check_id"] == "trial.prespecification"
                has_timing = bool(timed_versions)
                if protocol and prespecification:
                    primary, history = role_groups
                    role_groups = [primary, [*history, "manuscript"]]
                    if not supplied_roles.intersection(history):
                        # The timing citation must support use of the manuscript as its own history.
                        has_timing = any(
                            d["role"] == "manuscript"
                            and d.get("source_version_id") in timed_versions
                            for d in sources
                        )
                gaps = [roles for roles in role_groups if not supplied_roles.intersection(roles)]
                applicability = (
                    "unknown" if scope_unresolved or rule["conditional"] else "applicable"
                )
                rationale = (
                    "Unresolved design uses a conservative profile union."
                    if scope_unresolved
                    else "Operator-selected profile scope."
                )
                protocol_result = protocol and rule["stage"] == "reported_results"
                if override:
                    used_overrides.add(override_key)
                    applicability, rationale = override["applicability"], override["rationale"]
                    if scope_unresolved and applicability == "applicable":
                        applicability = "unknown"
                        rationale += " Comparison design remains unresolved."
                if protocol_result:
                    applicability = "not_applicable"
                    rationale = (
                        "A protocol without observed results has no empirical interval to assess."
                    )
                if prespecification and applicability != "not_applicable" and not has_timing:
                    gaps.append(["Source evidence dating the decision relative to outcome access"])
                checks.append(
                    {
                        "check_id": rule["check_id"],
                        "study_id": study["study_id"],
                        "comparison_id": comparison_id,
                        "reviewer": rule["reviewer"],
                        "applicability": applicability,
                        "rationale": rationale,
                        "required_source_role_groups": role_groups,
                        "required_source_gaps": gaps,
                        "source_version_ids": [d.get("source_version_id") for d in sources],
                        "verification_available": not gaps,
                        "execution": "not_requested",
                        "assessment": "cannot_verify" if gaps else "not_assessed",
                        "question": (
                            "For a protocol without results this check is inapplicable. "
                            + rule["question"]
                            if protocol_result
                            else "Assess the planned approach. " + rule["question"]
                            if protocol
                            else rule["question"]
                        ),
                        "safeguard": rule["safeguard"],
                        "review_stage": "protocol" if protocol else "report",
                        "stage_scope_reason": (
                            "Review the planned approach; observed results are not required."
                            if protocol
                            else "Review the reported study and its source limitations."
                        ),
                        "guideline_claims_enabled": False,
                        "execution_permissions": {"allow_llm": False, "allow_web_search": False},
                    }
                )
    scope_keys = {(r["check_id"], r["study_id"], r["comparison_id"]) for r in checks}
    if len(scope_keys) != len(checks):
        raise ValueError("Duplicate planned medical check scope.")
    if set(overrides) - used_overrides:
        raise ValueError("A planned check is absent from the selected catalogue/profile scope.")
    record = {
        "schema_version": "medical_review_plan_v1",
        "bundle_sha256": content_hash(bundle),
        "context_sha256": content_hash(context),
        "catalogue_sha256": content_hash(catalogue),
        "guidance_sha256": content_hash(guidance),
        "prompt_sources": [
            catalogue["prompt_provenance"]["shared"],
            *catalogue["prompt_provenance"]["modules"],
        ],
        "selected_profiles": selected,
        "requested_profiles": requested,
        "unsupported_profiles": unsupported,
        "routing_status": "unresolved" if unresolved else "operator_scoped",
        "guidance_status": "unavailable",
        "enabled_guideline_claims": enabled,
        "checks": checks,
        "model_calls": 0,
        "full_coverage": False,
        "limitations": [
            "Planning does not establish inspected coverage or medical capability.",
            "Unsupported profiles and source requirements remain explicit.",
        ],
    }
    return {**record, "plan_id": identity("medicalplan", record)}


def _validate_prompt_sources(repo_root: Path, catalogue: dict[str, Any]) -> None:
    """Bind plans to the exact reviewed prompts; do not accept hashes as unchecked metadata."""
    provenance = catalogue.get("prompt_provenance", {})
    shared, modules = provenance.get("shared"), provenance.get("modules")
    if not isinstance(shared, dict) or not isinstance(modules, list):
        raise ValueError("Missing medical prompt provenance.")
    root = repo_root.resolve()
    paths = set()
    for source in [shared, *modules]:
        if not isinstance(source, dict) or not isinstance(source.get("path"), str):
            raise ValueError("Invalid medical prompt provenance.")
        relative = Path(source["path"])
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or relative.parent != Path("prompts/medical_review")
            or relative in paths
        ):
            raise ValueError("Unsafe or duplicate medical prompt path.")
        path = root / relative
        if any(parent.is_symlink() for parent in [path, *path.parents] if parent != root):
            raise ValueError("Symlink medical prompt path refused.")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != source.get(
            "sha256"
        ):
            raise ValueError("Medical prompt hash mismatch.")
        paths.add(relative)
    expected = {
        Path(f"prompts/medical_review/{rule['module']}.txt") for rule in catalogue["checks"]
    }
    expected.update(
        Path(f"prompts/medical_review/{stage}.txt") for stage in ("counterevidence", "editor")
    )
    if not expected <= paths:
        raise ValueError("Missing medical module prompt provenance.")
