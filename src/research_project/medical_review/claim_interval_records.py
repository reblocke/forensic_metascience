"""Bind interval assessments to their originating input and preserve prior rule results."""

from __future__ import annotations

import hashlib
from pathlib import Path

from research_project.medical_review import claim_interval
from research_project.medical_review.records import content_hash, identity, parse_json, write_json

RULE_FILE = "generated/medical_review/code/claim_interval.py"
RESULT_FILE = "processed/medical_review/claim_interval_results.json"
RESULT_FIELDS_V1 = {
    "schema_version",
    "check_id",
    "rule_version",
    "rule_sha256",
    "request",
    "bundle_sha256",
    "plan_sha256",
    "classification",
    "reason",
    "limitations",
    "lower_interpretation",
    "upper_interpretation",
    "suggested_wording",
    "anchors",
    "evidence_ids",
    "input_verification",
    "qualified_method_result",
    "result_id",
}
PROJECTION_FILE = "processed/medical_review/claim_interval_proposals.json"
PROJECTION_CODE = "generated/medical_review/code/claim_interval_records.py"
RULE_DEPENDENCIES = ("bundle.py", "numeric.py", "records.py")


def validate_claim_list(claims):
    if not isinstance(claims, list) or any(not isinstance(c, dict) for c in claims):
        raise ValueError("Claim interval input requires a list of extraction records.")
    if len({content_hash(c) for c in claims}) != len(claims):
        raise ValueError("Duplicate claim interval extraction in a single pass.")
    return claims


def rule_bytes():
    return Path(claim_interval.__file__).read_bytes()


def rule_dependencies():
    """Exact project modules used for evidence scope and content identities."""
    return {name: Path(__file__).with_name(name).read_bytes() for name in RULE_DEPENDENCIES}


def original_dependencies_match(repo, run, manifest):
    from research_project.medical_review.audit import recorded_artifact

    expected = manifest["effective_settings"]["claim_interval_dependency_sha256"]
    current = rule_dependencies()
    if set(expected) not in ({"numeric.py", "records.py"}, set(current)):
        raise ValueError("Claim interval rule dependency contract differs.")
    identical = set(expected) == set(current)
    for name, digest in expected.items():
        archived = recorded_artifact(
            repo, run, manifest, f"generated/medical_review/code/{name}"
        ).read_bytes()
        if hashlib.sha256(archived).hexdigest() != digest:
            raise ValueError(
                "Claim interval rule dependency archive differs from its requested digest."
            )
        identical &= current[name] == archived
    return identical


def assess_claims(claims, dossier):
    return [
        claim_interval.assess_claim(c, dossier["bundle"], dossier["review_plan"])
        for c in validate_claim_list(claims)
    ]


def register_claim_results(run, claims, dossier):
    results = assess_claims(claims, dossier)
    write_json(run / RESULT_FILE, results)
    return results


def read_claim_results(repo, run, manifest, claims, dossier, rule_digest):
    """Recompute only with identical rule bytes. Never execute historical archived code."""
    from research_project.medical_review.audit import recorded_artifact, validate_record_identity

    archive = recorded_artifact(repo, run, manifest, RULE_FILE).read_bytes()
    stored = parse_json(recorded_artifact(repo, run, manifest, RESULT_FILE).read_bytes())
    if hashlib.sha256(archive).hexdigest() != rule_digest:
        raise ValueError("Claim interval rule archive digest differs from its request.")
    settings = manifest["effective_settings"]
    if "medical_verification_key" in settings:
        digest = settings.get("claim_interval_results_sha256")
    else:
        attempt = parse_json(
            recorded_artifact(
                repo, run, manifest, "generated/medical_review/attempt_result.json"
            ).read_bytes()
        )
        digest = attempt.get("claim_interval_results_sha256")
    if content_hash(stored) != digest:
        raise ValueError("Claim interval results differ from the registered execution digest.")
    validate_claim_list(claims)
    if not isinstance(stored, list) or len(stored) != len(claims):
        raise ValueError("Claim interval results do not account for every extraction.")
    for claim, result in zip(claims, stored, strict=True):
        validate_record_identity(result, "result_id", "medicalclaiminterval")
        if (
            set(result) != RESULT_FIELDS_V1
            or result["schema_version"] != "medical_claim_interval_result_v1"
            or result["check_id"] != "inference.claim_interval"
            or result["classification"]
            not in {
                "supported_across_interval",
                "not_established",
                "incompatible_at_reported_level",
                "cannot_assess",
                "not_applicable",
            }
            or result["request"] != claim
            or result["rule_sha256"] != rule_digest
            or result["bundle_sha256"] != content_hash(dossier["bundle"])
            or result["plan_sha256"] != content_hash(dossier["review_plan"])
            or result["qualified_method_result"] is not False
            or result["input_verification"] != "proposed_transcription"
        ):
            raise ValueError("Claim interval result extraction, rule, authority or scope changed.")
    deps_match = original_dependencies_match(repo, run, manifest)
    if deps_match and archive == rule_bytes() and stored != assess_claims(claims, dossier):
        raise ValueError("Claim interval results differ from deterministic recomputation.")
    return stored


def _matches_scope(proposal, request):
    scope = (request["study_id"], request["comparison_id"])
    if "scope_associations" in proposal:
        return any(
            (r["study_id"], r["comparison_id"]) == scope for r in proposal["scope_associations"]
        )
    return (proposal["study_id"], proposal["comparison_id"]) == scope


def _finding_links(proposals, request, prefix):
    fid = request["finding_id"]
    if fid is None:
        return []
    matches = [
        p
        for p in proposals
        if (
            (p.get("original_finding_id") == prefix + fid if prefix else p["proposal_id"] == fid)
            and p["claim"] == request["claim"]
            and _matches_scope(p, request)
        )
    ]
    if len(matches) != 1:
        raise ValueError("Claim interval requires an exact original finding, claim and scope.")
    return [matches[0]["proposal_id"]]


def _requires_local_proposal(base):
    request = base["request"]
    return (
        request["finding_id"] is None
        and request["strength"] == "definitive"
        and request["context"]["purpose"] == "empirical_claim"
        and base["classification"] in {"not_established", "incompatible_at_reported_level"}
    )


def _local_proposal_v1(dossier, base, run):
    """Stable v1 source, scope, and authority fields shared by writing and historical replay."""
    request = base["request"]
    run_ref = run.relative_to(dossier["repo_root"]).as_posix()
    pid = identity("medicalproposal", {"assessment": base["result_id"], "source_run": run_ref})
    scope = next(
        c
        for c in dossier["review_plan"]["checks"]
        if c["check_id"] == claim_interval.CHECK_ID
        and (c["study_id"], c["comparison_id"]) == (request["study_id"], request["comparison_id"])
    )
    reports = {
        r["report_id"]
        for r in dossier["bundle"]["reports"]
        if request["study_id"] in r["study_ids"]
    }
    if request["comparison_id"] is not None:
        comp = next(
            c
            for c in dossier["bundle"].get("comparisons", [])
            if c["study_id"] == request["study_id"]
            and c["comparison_id"] == request["comparison_id"]
        )
        if comp.get("report_ids"):
            reports &= set(comp["report_ids"])
    return {
        "schema_version": "medical_claim_interval_proposal_v1",
        "proposal_id": pid,
        "run_id": run.name,
        "bundle_sha256": base["bundle_sha256"],
        "context_sha256": content_hash(dossier["study_context"]),
        "plan_sha256": base["plan_sha256"],
        "study_id": request["study_id"],
        "comparison_id": request["comparison_id"],
        "report_ids": sorted(reports),
        "reviewer_role": scope["reviewer"],
        "original_finding_id": None,
        "original": request,
        "original_sha256": content_hash(request),
        "origin": {
            "type": "claim_interval_verification",
            "assessment_id": base["result_id"],
            "rule_version": base["rule_version"],
            "rule_sha256": base["rule_sha256"],
        },
        "claim": request["claim"],
        "classification": "methodological_concern",
        "proposed_severity": None,
        "severity_rationale": None,
        "model_confidence": None,
        "confidence_calibrated": False,
        "bias_direction": "unknown",
        "check_ids": [claim_interval.CHECK_ID],
        "qualified_result_ids": [],
        "numeric_check_request": None,
        "evidence_links": [{**a, "resolution": "exact"} for a in base["anchors"]],
    }


def project_claim_results(dossier, rows, run, *, envelope=None):
    """Attach local result/proposal references without rewriting an imported Reviewer finding."""
    from research_project.medical_review.audit import _unique_records

    repo = dossier["repo_root"]
    run_ref = run.relative_to(repo).as_posix()
    proposals = list(dossier["proposals"])
    results = list(dossier.get("claim_interval_results", []))
    refs = dict(dossier.get("claim_proposal_references", {}))
    prefix = "codex-" + content_hash(envelope)[:24] + "-" if envelope is not None else None
    for base in rows:
        request = base["request"]
        fid = request["finding_id"]
        links = _finding_links(proposals, request, prefix)
        previous = next(
            (
                r
                for r in results
                if r["assessment_id"] == base["result_id"]
                and (fid is None or r["proposal_ids"] == links)
            ),
            None,
        )
        if previous is not None:
            continue
        if _requires_local_proposal(base):
            proposal = _local_proposal_v1(dossier, base, run)
            pid = proposal["proposal_id"]
            proposals.append(
                {
                    **proposal,
                    "normalized_concern": base["reason"],
                    "repair": base["suggested_wording"],
                }
            )
            refs[pid] = run_ref
            links = [pid]
        record = {
            **{k: v for k, v in base.items() if k != "result_id"},
            "assessment_id": base["result_id"],
            "proposal_ids": links,
            "proposal_sha256": {
                p["proposal_id"]: content_hash(p) for p in proposals if p["proposal_id"] in links
            },
        }
        results.append({**record, "result_id": identity("medicalclaiminterval", record)})
    return {
        **dossier,
        "proposals": _unique_records(proposals, "proposal_id"),
        "claim_proposal_references": refs,
        "claim_interval_results": _unique_records(results, "result_id"),
    }


def projection_bytes():
    return Path(__file__).read_bytes()


def snapshot_projection(dossier, rows, run, *, envelope=None):
    """Store this pass's additions separately from original reviewer findings."""
    projected = project_claim_results(dossier, rows, run, envelope=envelope)
    return {
        "schema_version": "medical_claim_interval_projection_v1",
        "proposals": projected["proposals"][len(dossier["proposals"]) :],
        "results": projected["claim_interval_results"][
            len(dossier.get("claim_interval_results", [])) :
        ],
    }


def restore_projection(
    dossier, rows, origin, snapshot, *, digest, code, code_sha256, envelope=None
):
    """Load the original display/identity mapping after a projection implementation change."""
    from research_project.medical_review.audit import validate_record_identity

    if (
        content_hash(snapshot) != digest
        or hashlib.sha256(code).hexdigest() != code_sha256
        or set(snapshot) != {"schema_version", "proposals", "results"}
        or snapshot["schema_version"] != "medical_claim_interval_projection_v1"
    ):
        raise ValueError("Claim interval projection archive or snapshot digest changed.")
    if code == projection_bytes() and snapshot != snapshot_projection(
        dossier, rows, origin, envelope=envelope
    ):
        raise ValueError("Claim interval proposal references differ from the bound projection.")
    props = list(dossier["proposals"])
    refs = dict(dossier.get("claim_proposal_references", {}))
    original_ref = origin.relative_to(dossier["repo_root"]).as_posix()
    by_id = {r["result_id"]: r for r in rows}
    for p in snapshot["proposals"]:
        base = by_id.get(p.get("origin", {}).get("assessment_id"))
        if base is None or not _requires_local_proposal(base):
            raise ValueError("Historical claim interval proposal authority or origin changed.")
        authority = {
            key: value for key, value in p.items() if key not in ("normalized_concern", "repair")
        }
        if content_hash(authority) != content_hash(_local_proposal_v1(dossier, base, origin)):
            raise ValueError("Historical claim interval proposal authority or origin changed.")
        refs[p["proposal_id"]] = original_ref
        props.append(p)
    known = {p["proposal_id"]: p for p in props}
    locals_by_assessment = {
        p["origin"]["assessment_id"]: p["proposal_id"] for p in snapshot["proposals"]
    }
    prefix = "codex-" + content_hash(envelope)[:24] + "-" if envelope is not None else None
    results = [*dossier.get("claim_interval_results", [])]
    for r in snapshot["results"]:
        validate_record_identity(r, "result_id", "medicalclaiminterval")
        base = by_id.get(r["assessment_id"])
        original = {
            k: v
            for k, v in r.items()
            if k not in ("assessment_id", "result_id", "proposal_ids", "proposal_sha256")
        }
        if (
            base != {**original, "result_id": r["assessment_id"]}
            or not set(r["proposal_ids"]) <= known.keys()
            or r["proposal_sha256"] != {k: content_hash(known[k]) for k in r["proposal_ids"]}
        ):
            raise ValueError("Retained claim interval proposal references changed.")
        request = base["request"]
        if _requires_local_proposal(base):
            expected = [locals_by_assessment.get(base["result_id"])]
        else:
            expected = _finding_links(props, request, prefix)
        if r["proposal_ids"] != expected:
            raise ValueError("Historical claim interval proposal references changed.")
        results.append(r)
    if not set(locals_by_assessment) <= {r["assessment_id"] for r in snapshot["results"]}:
        raise ValueError("Historical claim interval local proposal references changed.")
    if len(known) != len(props) or len({r["result_id"] for r in results}) != len(results):
        raise ValueError("Duplicate retained claim interval proposal or result.")
    if not set(by_id) <= {r["assessment_id"] for r in results}:
        raise ValueError("Claim interval projection omitted an assessment.")
    return {
        **dossier,
        "proposals": props,
        "claim_proposal_references": refs,
        "claim_interval_results": results,
    }
