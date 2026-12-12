"""Read-only references to conditional native-R summary reconciliation artifacts."""

from __future__ import annotations

import hashlib
from pathlib import Path

from research_project.medical_review.records import PRIVATE_RUNS, private_path, read_json
from research_project.summary_reconciliation import validate_requests


def summary_references(repo, plan, ledger, references):
    """Bind approved source versions and original outputs to the requested result."""
    from research_project.medical_review.appraisal_fidelity import _active, _selected

    selected = _selected(plan)
    results = {r["key"]: r for r in ledger["results"]}
    ev = {e["evidence_id"]: e for e in ledger["evidence"]}
    sources = {s["source_id"]: s for s in ledger["sources"] if s["availability"] == "supplied"}
    scope = PRIVATE_RUNS / ledger["study_id"]
    output = []
    for link in references:
        if not isinstance(link, dict) or set(link) != {"run", "request_id", "result_key"}:
            raise ValueError("Native summaries require a private run, request ID and result key.")
        row = results.get(link["result_key"])
        if not row:
            raise ValueError("Unknown native summary result mapping.")
        if not _active(row, "core.source_consistency", selected):
            continue
        directory = private_path(repo, Path(link["run"]), scope)

        def file(name, directory=directory):
            return private_path(repo, directory / name, scope)

        receipt = read_json(file("run_provenance.json"))
        if (
            receipt.get("schema_version") != "summary_reconciliation_execution_v1"
            or receipt.get("status") != "completed"
            or receipt.get("returncode") != 0
            or receipt.get("qualification") != "candidate_only"
        ):
            raise ValueError("Native reconciliation lacks a completed candidate-only receipt.")
        for name in (
            "native_results.rds",
            "requests.json",
            "reconciliation_results.json",
            "r_session.txt",
        ):
            if hashlib.sha256(file(name).read_bytes()).hexdigest() != receipt["output_hashes"].get(
                name
            ):
                raise ValueError("Native reconciliation output hash changed.")
        if receipt["input_sha256"] != receipt["output_hashes"]["requests.json"]:
            raise ValueError("Native reconciliation lost its original input binding.")
        reqs = read_json(file("requests.json"))
        for src in reqs["sources"]:
            permitted = sources.get(src.get("source_id"))
            if (
                not permitted
                or src.get("path") != permitted.get("path")
                or src.get("sha256") != permitted["sha256"]
            ):
                raise ValueError("Native reconciliation includes an unapproved source.")
        validate_requests(file("requests.json"), repo)
        req = [r for r in reqs["requests"] if r["request_id"] == link["request_id"]]
        native = read_json(file("reconciliation_results.json"))
        record = [r for r in native["results"] if r["request_id"] == link["request_id"]]
        if (
            len(req) != 1
            or len(record) != 1
            or native["schema_version"] != "summary_reconciliation_results_v1"
        ):
            raise ValueError("Native summary request or result reference is ambiguous.")
        request, result = req[0], record[0]
        if any(
            request[old] != row.get(new)
            for old, new in {
                "population": "population",
                "timepoint": "horizon",
                "adjustment": "adjustment",
                "estimator": "method",
            }.items()
        ):
            raise ValueError("Native reconciliation and result have different analysis scope.")
        if request["check"] != result["check"]:
            raise ValueError("Native method differs from the original request.")
        bound = {
            (ev[e]["source_version_id"], ev[e]["locator"], ev[e]["raw_value"])
            for e in row["evidence_ids"]
        }
        included = {
            (e["source_version_id"], e["locator"], e["raw_value"]) for e in request["evidence"]
        }
        if (
            not included
            or not included <= bound
            or result.get("qualified_method_result") is not False
        ):
            raise ValueError(
                "Native summary inputs are outside the linked result or qualification."
            )
        output.append(
            {
                "result_id": row["result_id"],
                "evidence_ids": row["evidence_ids"],
                "run": str(directory.relative_to(repo)),
                "request": request,
                "result": result,
                "native_sha256": receipt["output_hashes"]["native_results.rds"],
                "r_session_sha256": receipt["output_hashes"]["r_session.txt"],
                "input_sha256": receipt["input_sha256"],
                "code_hashes": receipt["code_hashes"],
                "qualified_method_result": False,
            }
        )
    return output
