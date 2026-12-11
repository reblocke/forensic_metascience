"""Synthetic examples for scientific interpretation. All text and effects are invented."""

import copy
import hashlib

from research_project.inspect_sr.records import evidence_id, source_version_id

CHECK_ID = "inference.claim_interval"


def claim_fixture(
    estimate="5", lo="0.5", hi="9.5", *, claim="Treatment produced a clinically important benefit.",
    kind="important_benefit", lower="3", upper=None, closed=(False, False),
    strength="definitive", scale="risk_difference", units="percentage points",
    better="larger", provenance="sourced_threshold", precision="rounded", ci_type="confidence",
    interest="empirical_claim", level="95", formal=False,
):
    scope = {
        "outcome": "mortality", "population": "randomized participants", "horizon": "day 30",
        "estimand": "intention to treat", "contrast": "active minus control", "measure": scale,
        "units": units, "benefit_direction": better, "analysis": "primary",
        "subgroup": "all", "adjustment": "unadjusted",
    }
    margin_text = ", ".join(x for x in (lower, upper) if x is not None)
    ci_text = f"Estimated {scale} = {estimate} {units}; {level}% CI [{lo}, {hi}]."
    threshold_text = f"The clinical threshold(s) were {margin_text} {units}."
    method_text = "Prespecified noninferiority test, one-sided alpha 0.025; equal-tailed 95% CI."
    quotes = {"claim": claim, "interval": ci_text, "region": threshold_text, "method": method_text}

    def cite(role):
        return {"evidence_id": f"ev-{role}", "quote": quotes[role]}

    req = {
        "finding_id": None, "study_id": "synthetic", "comparison_id": None,
        "claim": claim, "strength": strength, "claim_source": cite("claim"),
        "claim_scope": copy.deepcopy(scope), "interval_scope": copy.deepcopy(scope),
        "interval": {
            "estimate": estimate, "lower": lo, "upper": hi, "precision": precision,
            "type": ci_type, "level": level, "sides": "two_sided", "source": cite("interval"),
        },
        "region": {
            "kind": kind, "lower": lower, "upper": upper, "lower_inclusive": closed[0],
            "upper_inclusive": closed[1], "provenance": provenance,
            "rationale": "Reported clinical interpretation.", "source": cite("region"),
        },
        "context": {
            "purpose": interest, "coverage": "single_parameter", "formal": formal,
            "alpha": "0.025" if formal else None, "construction": "equal_tailed" if formal else None,
            "margin_timing": "prespecified" if formal else "unknown",
            "method_source": cite("method") if formal else None,
        },
        "impact": "Changes interpretation of mortality.", "alternative": "Direction may be supported.",
        "proposed_wording": None,
    }
    bundle = {
        "study_id": "synthetic", "studies": [{"study_id": "synthetic"}],
        "reports": [{"report_id": "r1", "study_ids": ["synthetic"]}],
        "documents": [{"source_version_id": "v1", "role": "manuscript", "report_ids": ["r1"],
                       "availability": "supplied", "sha256": "a"*64}],
        "evidence": [{"evidence_id": f"ev-{k}", "raw_value": q, "source_version_id": "v1",
                      "locator": k} for k,q in quotes.items()],
    }
    plan = {"checks": [{"check_id": CHECK_ID, "study_id": "synthetic", "comparison_id": None,
                        "source_version_ids": ["v1"], "review_stage": "report",
                        "applicability": "applicable", "required_source_gaps": []}]}
    return req, bundle, plan


def attach_claim_fixture(workspace, **kwargs):
    """Append the fixture's four passages to the synthetic manuscript and refresh its identities.

    Returns a request with literal source references for the updated workspace bundle.
    Call before creating the review run or preparing its packet.
    """
    from support.medical_review_fixtures import write_json

    repo, bundle_path, _, bundle, _ = workspace
    req, sample, _ = claim_fixture(**kwargs)
    doc = bundle["documents"][0]
    source = repo / doc["path"]
    original = bundle["evidence"][0]
    rows = [original["raw_value"], *[row["raw_value"] for row in sample["evidence"]]]
    source.write_text("\n".join(rows) + "\n", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    version = source_version_id(doc["source_id"], digest)
    doc.update(sha256=digest, source_version_id=version)
    evs = []
    for i, raw in enumerate(rows):
        locator = original["locator"] if i == 0 else f"page=1;paragraph={i+1}"
        evs.append({**original, "raw_value": raw, "locator": locator,
                    "parsed_sha256": digest, "source_version_id": version,
                    "evidence_id": evidence_id(version, locator, raw, doc["parser"]["id"],
                                               doc["parser"]["version"])})
    bundle["evidence"] = evs
    for idx, ref in enumerate((req["claim_source"], req["interval"]["source"],
                               req["region"]["source"], req["context"]["method_source"]), start=1):
        if ref:
            ref["evidence_id"] = evs[idx]["evidence_id"]
    write_json(bundle_path, bundle)
    return req
