"""Review or save a private, local extraction without changing the original records."""

from __future__ import annotations

import errno
import json
import tempfile
from datetime import datetime
from pathlib import Path

from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
from research_project.medical_review.records import (
    PRIVATE_RUNS,
    PRIVATE_SOURCES,
    content_hash,
    identity,
    private_path,
    read_json,
    write_json,
)


def review_mappings(ledger: dict, attestation: dict):
    """Bind an explicit human source/semantic review to its original evidence records."""
    if (
        not isinstance(attestation, dict)
        or set(attestation)
        != {
            "schema_version",
            "ledger_id",
            "human_identity",
            "date",
            "source_bytes_reviewed",
            "source_semantics_reviewed",
            "records",
        }
        or attestation["schema_version"] != "appraisal_mapping_review_v1"
        or ledger["ledger_id"] != attestation["ledger_id"]
        or attestation["source_bytes_reviewed"] is not True
        or attestation["source_semantics_reviewed"] is not True
        or not isinstance(attestation["human_identity"], str)
        or not attestation["human_identity"].strip()
        or datetime.fromisoformat(attestation["date"]).tzinfo is None
    ):
        raise ValueError("Mapping review requires explicit human attestation to the exact ledger.")
    records = {}
    for group, id_field in [
        ("specification", "specification_id"),
        ("results", "result_id"),
        ("claims", "claim_id"),
    ]:
        records.update({r[id_field]: r for r in ledger[group]})
    rows = attestation["records"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Source review requires at least one mapping.")
    verified = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "record_id",
            "evidence_ids",
            "disposition",
            "rationale",
        }:
            raise ValueError("Unknown mapping review fields.")
        record = records.get(row["record_id"])
        if (
            record is None
            or row["record_id"] in seen
            or not record["evidence_ids"]
            or row["evidence_ids"]
            != list(
                dict.fromkeys([*record["evidence_ids"], *record.get("threshold_evidence_ids", [])])
            )
            or row["disposition"] not in {"source_verified", "disputed", "cannot_verify"}
            or not isinstance(row["rationale"], str)
            or not row["rationale"].strip()
        ):
            raise ValueError(
                "Mapping review requires the original cited evidence and a disposition."
            )
        verified.append({**row, "record_sha256": content_hash(record)})
        seen.add(row["record_id"])
    receipt = {**attestation, "records": verified, "qualified_method_result": False}
    return {**receipt, "review_id": identity("mappingreview", receipt)}


def render_evidence(ledger: dict, review: dict | None = None):
    """Render source-linked proposed rows as literal indented text, never as active markup."""

    def block(value):
        return "\n".join(
            "    " + line for line in json.dumps(value, ensure_ascii=False, indent=2).splitlines()
        )

    source_index = {row["evidence_id"]: row for row in ledger["evidence"]}
    decisions = {row["record_id"]: row["disposition"] for row in (review or {}).get("records", [])}
    lines = [
        "# Manuscript evidence",
        "",
        f"Ledger `{ledger['ledger_id']}`.",
        "",
        "Source review records explicit human attestations. "
        "Numerical and scientific judgments require separate verification.",
        "",
    ]
    for group, id_field, heading in [
        ("specification", "specification_id", "Study specification"),
        ("results", "result_id", "Results"),
        ("claims", "claim_id", "Claims"),
    ]:
        lines.extend([f"## {heading}", ""])
        if not ledger[group]:
            lines.extend(["No proposed records supplied.", ""])
        for row in ledger[group]:
            refs = [source_index[key] for key in row["evidence_ids"]]
            locations = [
                {k: e[k] for k in ("source_id", "source_version_id", "locator", "raw_value")}
                for e in refs
            ]
            lines.extend(
                [
                    block(
                        {
                            **row,
                            "locations": locations,
                            "source_review": decisions.get(row[id_field], "proposed"),
                        }
                    ),
                    "",
                ]
            )
    lines.extend(["## Source coverage", "", block(ledger["coverage"]), ""])
    return "\n".join(lines)


def save_appraisal_evidence(
    repo: Path, bundle_path: Path, extraction_path: Path | None, review_path: Path | None = None
):
    """Publish one complete content-addressed snapshot locally; verify identical retries."""
    bundle, plan, ledger = load_appraisal_evidence(repo, bundle_path, extraction_path)
    study = bundle["study_id"]
    review = None
    if review_path:
        attestation = read_json(private_path(repo, review_path, PRIVATE_SOURCES / study))
        review = review_mappings(ledger, attestation)
    directory = private_path(repo, PRIVATE_RUNS / study / "appraisal_evidence", PRIVATE_RUNS)
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / (review["review_id"] if review else ledger["ledger_id"])
    private_path(repo, dest, PRIVATE_RUNS / study)
    objects = {"ledger.json": ledger, "plan.json": plan}
    if review:
        objects["mapping-review.json"] = review
    markdown = render_evidence(ledger, review)
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        source = Path(temp) / "snapshot"
        source.mkdir()
        for name, value in objects.items():
            write_json(source / name, value)
        (source / "evidence.md").write_text(markdown, encoding="utf-8")
        try:
            source.rename(dest)
        except OSError as e:
            if e.errno not in {errno.EEXIST, errno.ENOTEMPTY}:
                raise
            if not dest.is_dir() or {p.name for p in dest.iterdir()} != {
                p.name for p in source.iterdir()
            }:
                raise ValueError("Existing evidence snapshot is incomplete.") from e
            for p in source.iterdir():
                existing = private_path(repo, dest / p.name, PRIVATE_RUNS / study)
                if existing.read_bytes() != p.read_bytes():
                    raise ValueError("Existing evidence snapshot has changed.") from e
    return dest
