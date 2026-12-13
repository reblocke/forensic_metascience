"""Private integrity-review records and content-bound references."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from research_project.medical_review.records import read_json
from research_project.run_manifest import sha256_file


def required_text(record: dict, field: str) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing {field}")
    return value


def checked_file(ref: dict, base: Path) -> Path:
    path = (base / required_text(ref, "path")).resolve()
    expected = required_text(ref, "sha256")
    if sha256_file(path) != expected:
        raise ValueError(f"Missing or changed file (SHA-256 hash): {path}")
    return path


def file_ref(path: Path) -> dict:
    digest = sha256_file(path)
    if digest is None:
        raise FileNotFoundError(path)
    return {"path": str(path.resolve()), "sha256": digest}


def write_record(path: Path, record: dict) -> Path:
    """Publish a complete private record once, including under concurrent retries."""
    data = json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        os.link(temp.name, path)
    return path


def now() -> str:
    return datetime.now(UTC).isoformat()


def unique_rows(record: dict, field: str) -> list[dict]:
    rows = record.get(field)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Expected a nonempty list of {field}")
    ids = [required_text(row, "id") for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate id in {field}")
    return rows


def source_manifest(paths: list[Path], article_id: str, version: str, output: Path) -> Path:
    sources = [
        {**file_ref(path), "id": f"source-{i}", "article_id": article_id, "version": version}
        for i, path in enumerate(paths, start=1)
    ]
    if len({s["path"] for s in sources}) != len(sources):
        raise ValueError("Duplicate source path")
    return write_record(output, {"schema_version": "integrity_sources_v1", "sources": sources})


def load_reference(ref: dict, base: Path) -> tuple[Path, dict]:
    path = checked_file(ref, base)
    record = read_json(path)
    if not isinstance(record, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return path, record
