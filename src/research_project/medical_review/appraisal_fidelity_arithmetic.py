"""Bind the existing bounded medical arithmetic to result rows from one evidence ledger."""

from __future__ import annotations

from decimal import Decimal

from research_project.medical_review.numeric import calculate_request
from research_project.medical_review.records import content_hash


def arithmetic_observations(bundle, plan, ledger, requests, evidence, reviews):
    from research_project.medical_review.appraisal_fidelity import (
        _active,
        _observation,
        _review_state,
        _scope,
        _selected,
        source_decimal,
    )

    rows = {r["key"]: r for r in ledger["results"]}
    # calculate_request expects legacy bundle evidence. This local projection retains the new
    # source/anchor identities and uses the calculator's own validated scope and input checks.
    source_view = {**bundle, "evidence": ledger["evidence"], "documents": ledger["sources"]}
    selected = _selected(plan)
    output = []
    for request in requests:
        if (
            not isinstance(request, dict)
            or set(request) - {"kind", "subject", "result_keys", "nnt", "mutually_exclusive"}
            or not {"kind", "subject", "result_keys"} <= set(request)
        ):
            raise ValueError("Unsupported arithmetic mapping.")
        kind, keys, subject = request["kind"], request["result_keys"], request["subject"]
        if kind not in {"percentage", "binary_risk_contrast", "participant_flow"}:
            raise ValueError(
                "Unsupported arithmetic. Use the original native contract for inferential methods."
            )
        if (
            not isinstance(keys, list)
            or not keys
            or not all(isinstance(k, str) and k in rows for k in keys)
            or len(keys) != len(set(keys))
            or not isinstance(subject, str)
            or not subject.strip()
        ):
            raise ValueError("Arithmetic requires distinct result keys and a stable subject.")
        records = [rows[k] for k in keys]
        first = records[0]
        if any(_scope(r) != _scope(first) for r in records):
            raise ValueError(
                "Arithmetic cannot borrow results across comparison or endpoint scope."
            )
        if any(
            _scope(s) == _scope(first) and s["stage"] in {"protocol", "sap"} for s in plan["scopes"]
        ):
            continue
        if not _active(first, "core.source_consistency", selected):
            continue
        aligned = all(
            all(
                r.get(k) == first.get(k) and r.get(k)
                for k in (
                    "population",
                    "horizon",
                    "analysis_id",
                    "estimand_id",
                    "adjustment",
                    "method",
                    "units",
                )
            )
            for r in records
        )
        count_types = {"count", "risk", "percentage", "proportion"}
        bounded = all(
            r.get("scale") in count_types
            and r.get("adjustment") in {"crude", "unadjusted"}
            and r.get("method") in {"unweighted observed count", "unweighted binary risk"}
            and r.get("numerator") is not None
            and all(
                source_decimal(r[k]).adjusted() <= 33
                for k in ("numerator", "denominator")
                if r.get(k) is not None
            )
            and len(r.get("arm_order", [])) == 1
            for r in records
        )
        source_state = _review_state(records, reviews)
        detail = {"status": "unsupported_inputs", "qualified_method_result": False}
        state, problem = (
            "unassessed",
            "The input rows do not establish a comparable, unweighted count calculation.",
        )
        repair = (
            "Confirm population, time window, count unit, missingness, arm order and estimator."
        )
        calc = None
        if aligned and bounded:
            if kind == "percentage" and len(records) == 1 and first.get("denominator") is not None:
                calc = {
                    "numerator": int(source_decimal(first["numerator"])),
                    "denominator": int(source_decimal(first["denominator"])),
                }
            elif (
                kind == "binary_risk_contrast"
                and len(records) == 2
                and records[0]["arm_order"] != records[1]["arm_order"]
                and all(r.get("denominator") is not None for r in records)
            ):
                a, b = records
                calc = {
                    "exposed_events": int(source_decimal(a["numerator"])),
                    "exposed_total": int(source_decimal(a["denominator"])),
                    "control_events": int(source_decimal(b["numerator"])),
                    "control_total": int(source_decimal(b["denominator"])),
                    "estimation": "unadjusted",
                }
            elif (
                kind == "participant_flow"
                and len(records) > 1
                and request.get("mutually_exclusive") is True
            ):
                calc = {
                    "total": int(source_decimal(first["numerator"])),
                    "mutually_exclusive": True,
                    "categories": [
                        {
                            "label": r["arm_order"][0],
                            "count": int(source_decimal(r["numerator"])),
                            "population": r["population"],
                            "horizon": r["horizon"],
                        }
                        for r in records[1:]
                    ],
                }
        if calc is not None:
            req = {
                "schema_version": "medical_numeric_check_request_v1",
                "run_id": ledger["ledger_id"],
                "proposal_id": "fidelity:" + subject,
                "study_id": first["study_id"],
                "comparison_id": first["comparison_id"],
                "bundle_sha256": content_hash(source_view),
                "kind": kind,
                "evidence_ids": list(dict.fromkeys(e for r in records for e in r["evidence_ids"])),
                "population": first["population"],
                "horizon": first["horizon"],
                "orientation": " versus ".join(r["arm_order"][0] for r in records),
                "inputs": calc,
                "reported_comparison": None,
            }
            # Impossible event counts remain a source discrepancy rather than aborting the review.
            impossible = kind != "participant_flow" and any(
                source_decimal(r["numerator"]) > source_decimal(r["denominator"]) for r in records
            )
            if impossible:
                state, problem = "discrepant", "An event count exceeds its stated denominator."
            else:
                detail = calculate_request(req, source_view)
                finite = all(m["status"] == "finite" for m in detail["metrics"].values())
                state = "supported" if source_state == "source_verified" and finite else "uncertain"
                problem = "The bounded calculation uses the mapped counts and denominators."
                if (
                    kind == "participant_flow"
                    and Decimal(detail["metrics"]["accounting_difference"]["value"]) != 0
                ):
                    state, problem = (
                        "discrepant",
                        "The mutually exclusive categories do not sum to the stated total.",
                    )
                if kind == "binary_risk_contrast" and request.get("nnt") is not None:
                    event = request["nnt"]
                    if event not in {"beneficial_event", "adverse_event"}:
                        raise ValueError("An NNT requires explicit event orientation.")
                    delta = detail["metrics"]["risk_difference"]
                    classification = "unavailable"
                    nnt = None
                    causal = any(
                        _scope(s) == _scope(first)
                        and s["aim"] == "causal"
                        and s["design"] == "randomized"
                        and s["stage"] == "results"
                        for s in plan["scopes"]
                    )
                    if causal and delta["status"] == "finite" and Decimal(delta["value"]) != 0:
                        e, n, c, m = (
                            calc[k]
                            for k in (
                                "exposed_events",
                                "exposed_total",
                                "control_events",
                                "control_total",
                            )
                        )
                        difference = e * m - c * n
                        favors = (difference > 0) == (event == "beneficial_event")
                        classification = "benefit" if favors else "harm"
                        nnt = str(-(-(n * m) // abs(difference)))
                    detail = {
                        **detail,
                        "absolute_risk_reciprocal": {
                            "event": event,
                            "classification": classification,
                            "rounded_up": nnt,
                            "horizon": first["horizon"],
                            "qualification": "conditional on a causal fixed-horizon contrast",
                        },
                    }
        if source_state in {"disputed", "cannot_verify"} and state != "unassessed":
            state = "uncertain"
        obs = _observation(
            first,
            "core.source_consistency",
            "arithmetic:" + subject,
            state,
            problem,
            "The calculation is conditional on the input meanings and observation window.",
            "A weighted or adjusted estimator can legitimately differ from a crude contrast.",
            repair,
            records,
            evidence,
        )
        output.append({**obs, "human_input_review": source_state, "deterministic_result": detail})
    return output
