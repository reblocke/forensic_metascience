"""Compare proposed manuscript outputs with approved inputs and actual production receipts."""

from __future__ import annotations

import re
from pathlib import Path

from research_project.integrity_records import (
    checked_file,
    file_ref,
    load_reference,
    now,
    required_text,
    unique_rows,
    write_record,
)
from research_project.medical_review.records import read_json
from research_project.run_manifest import sha256_file


def _input_hashes(inputs: list, base: Path) -> dict[str, str]:
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("Missing input snapshot")
    bindings = {}
    for ref in inputs:
        path = checked_file(ref, base)
        key = ref.get("id", str(path))
        if not isinstance(key, str) or not key.strip() or key in bindings:
            raise ValueError("Missing or duplicate input identity")
        bindings[key] = ref["sha256"]
    return bindings


def _check_output(spec: dict, base: Path) -> dict:
    output = (base / required_text(spec, "path")).resolve()
    result = {
        "id": spec["id"],
        "path": str(output),
        "output_sha256": sha256_file(output),
        "expected_role": required_text(spec, "expected_role"),
        "status": "unresolved",
        "reasons": [],
    }
    if result["output_sha256"] is None:
        return {**result, "reasons": ["Designated output is missing"]}
    if not spec.get("producer"):
        return {**result, "reasons": ["Production receipt is missing"]}
    record_path, producer = load_reference(spec["producer"], base)
    result["producer"] = file_ref(record_path)
    result["source_schema"] = producer.get("schema_version")
    if "field_map" in spec:
        mapping = spec["field_map"]
        fields = {"status", "command", "code_revision", "role", "inputs", "outputs"}
        if not isinstance(mapping, dict) or set(mapping) != fields:
            raise ValueError("Required production fields must each map to an existing source key")
        mapped = {}
        for field, pointer in mapping.items():
            if not isinstance(pointer, str) or not pointer.startswith("/"):
                raise ValueError("Each producer field requires a JSON pointer")
            value = producer
            for key in pointer[1:].split("/"):
                # Only whole fields are mapped. Never filter away extra inputs or products.
                if not isinstance(value, dict):
                    raise ValueError(
                        "Field mapping must select an intact property of the run record"
                    )
                value = value[key.replace("~1", "/").replace("~0", "~")]
            mapped[field] = value
        producer = {**mapped, "schema_version": "integrity_producer_v1"}
        result["field_map"] = mapping
    if (
        producer.get("schema_version") != "integrity_producer_v1"
        or producer.get("status") != "completed"
    ):
        return {**result, "reasons": ["A completed, supported production receipt is required"]}
    role = required_text(producer, "role")
    revision = required_text(producer, "code_revision")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
        raise ValueError("Missing full producing code revision")
    command = producer.get("command")
    if (
        not isinstance(command, list)
        or not command
        or not all(isinstance(a, str) and a for a in command)
    ):
        raise ValueError("Missing production command")
    expected_revision = required_text(spec, "code_revision")
    expected_command = spec.get("command")
    if not isinstance(expected_command, list) or not expected_command:
        raise ValueError("Missing approved command")
    approved = _input_hashes(spec["approved_inputs"], base)
    actual = _input_hashes(producer["inputs"], record_path.parent)
    artifacts = [a for a in unique_rows(producer, "outputs") if a["id"] == spec["id"]]
    if len(artifacts) != 1:
        return {**result, "reasons": ["Designated output is absent from the production receipt"]}
    recorded_output = artifacts[0]
    required_text(recorded_output, "sha256")
    artifact_path = (record_path.parent / required_text(recorded_output, "path")).resolve()
    reasons = result["reasons"]
    if role != result["expected_role"]:
        reasons.append("Producer input role differs from the intended role")
    if revision != expected_revision or command != expected_command:
        reasons.append("Producer revision or command differs from approval")
    if actual != approved:
        reasons.append("Producing input bytes differ from the approved snapshots")
    if recorded_output["sha256"] != result["output_sha256"]:
        reasons.append("Designated output bytes differ from the recorded product")
    if sha256_file(artifact_path) != recorded_output["sha256"]:
        reasons.append("Recorded product bytes are missing or changed")
    result.update(
        producer_role=role,
        code_revision=revision,
        command=command,
        actual_inputs=producer["inputs"],
        approved_inputs=spec["approved_inputs"],
        artifact=recorded_output,
        status="mismatch" if reasons else "supported",
    )
    return result


def provenance_record(request: Path) -> dict:
    policy = read_json(request)
    approver = required_text(policy, "approved_by")
    rows = []
    for spec in unique_rows(policy, "outputs"):
        try:
            rows.append(_check_output(spec, request.parent))
        except (KeyError, ValueError, OSError, TypeError) as exc:
            rows.append({"id": spec["id"], "status": "unresolved", "reasons": [str(exc)]})
    return {
        "schema_version": "integrity_provenance_v1",
        "request": file_ref(request),
        "approved_by": approver,
        "outputs": rows,
    }


def provenance(request: Path, out: Path) -> Path:
    return write_record(out, {**provenance_record(request), "created_at": now()})
