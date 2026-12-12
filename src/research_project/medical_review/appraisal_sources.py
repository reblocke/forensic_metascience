"""Index only the authorized local files named in an appraisal bundle."""

from __future__ import annotations

import csv
import hashlib
import io
from importlib.metadata import version
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from research_project.inspect_sr.records import evidence_id, source_version_id
from research_project.medical_review.bundle import (
    AVAILABILITY,
    ROLES,
    _date_range,
    _study_scope,
    unreviewed_report_ids,
    validate_bundle,
)
from research_project.medical_review.records import (
    MAX_JSON_BYTES,
    PRIVATE_SOURCES,
    private_path,
    read_json,
)

EXTRA_ROLES = {"analysis_code", "data_dictionary", "amendment", "analysis_figure", "analysis_table"}
MAX_ANCHORS = 20000
MAX_BYTES = MAX_JSON_BYTES


def _document_units(raw, suffix):
    """Return (locator, literal) pairs. Document text never supplies instructions."""
    if suffix in {".html", ".htm", ".docx"}:
        from research_project.source_tables import read_docx_tables, read_html_tables

        if suffix == ".docx":
            stream = io.BytesIO(raw)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            with ZipFile(stream) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > MAX_BYTES:
                    raise ValueError("Expanded document exceeds the appraisal intake budget.")
                root = ElementTree.fromstring(archive.read("word/document.xml"))
                for kind in ("footnote", "endnote"):
                    filename = f"word/{kind}s.xml"
                    if filename not in archive.namelist():
                        continue
                    notes = ElementTree.fromstring(archive.read(filename))
                    seen = set()
                    for note in notes.findall("w:" + kind, ns):
                        note_id = note.get(f"{{{ns['w']}}}id")
                        if note.get(f"{{{ns['w']}}}type") in {
                            "separator",
                            "continuationSeparator",
                            "continuationNotice",
                        }:
                            continue
                        if not note_id or note_id in seen:
                            raise ValueError("Word note has an ambiguous identity.")
                        seen.add(note_id)
                        for i, p in enumerate(note.findall(".//w:p", ns), 1):
                            yield (
                                f"{kind}={note_id}:paragraph={i}",
                                "".join(t.text or "" for t in p.findall(".//w:t", ns)),
                            )
            for i, para in enumerate(root.findall(".//w:body/w:p", ns), 1):
                yield f"paragraph={i}", "".join(t.text or "" for t in para.findall(".//w:t", ns))
            stream.seek(0)
            tables = read_docx_tables(stream)
        else:
            html = raw.decode("utf-8")
            tables = read_html_tables(html)
            # Preserve source-line anchors for narrative markup and footnotes.
            for i, line in enumerate(html.splitlines(), 1):
                yield f"line={i}", line
        for name, rows in tables.items():
            for i, row in enumerate(rows, 1):
                for j, value in enumerate(row, 1):
                    yield f"{name}:row={i}:column={j}", value
    elif suffix == ".pdf":
        from pypdf import PdfReader

        for i, page in enumerate(PdfReader(io.BytesIO(raw)).pages, 1):
            yield f"page={i}", page.extract_text() or ""
    elif suffix in {".csv", ".tsv"}:
        rows = csv.reader(
            io.StringIO(raw.decode("utf-8-sig"), newline=""),
            delimiter="\t" if suffix == ".tsv" else ",",
        )
        for i, row in enumerate(rows, 1):
            for j, value in enumerate(row, 1):
                yield f"row={i}:column={j}", value
    elif suffix in {".txt", ".md", ".json", ".r", ".py", ".do", ".sql", ".qmd", ".yaml", ".yml"}:
        for i, line in enumerate(raw.decode("utf-8").splitlines(), 1):
            yield f"line={i}", line


def _check_lineage(documents):
    versions = {d.get("source_version_id") for d in documents}
    parents = {
        d.get("source_version_id"): d["supersedes_source_version_id"]
        for d in documents
        if d.get("supersedes_source_version_id")
    }
    for current in parents:
        seen = set()
        while current in parents:
            if current in seen or parents[current] not in versions:
                raise ValueError("Broken or cyclic appraisal source lineage.")
            seen.add(current)
            current = parents[current]


def _authorized_files(repo: Path, bundle: dict):
    """Validate the manifest and budget before reading any supplied document bytes."""
    scope = _study_scope(bundle)
    manifest = bundle.get(
        "appraisal_sources", {"schema_version": "appraisal_source_manifest_v1", "documents": []}
    )
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"schema_version", "documents"}
        or (
            manifest["schema_version"] != "appraisal_source_manifest_v1"
            or not isinstance(manifest["documents"], list)
        )
    ):
        raise ValueError("Unsupported appraisal source manifest.")
    documents = [*bundle["documents"], *manifest["documents"]]
    if len(documents) > 256 or len(
        {(d["source_id"], d.get("source_version_id")) for d in documents}
    ) != len(documents):
        raise ValueError("Duplicate source version or source count exceeds intake budget.")
    allowed_reports = {r["report_id"] for r in bundle["reports"]}
    size = 0
    paths = {}
    for d in documents:
        _date_range(d)
        if (
            not isinstance(d["source_id"], str)
            or not d["source_id"].strip()
            or d["role"] not in ROLES | EXTRA_ROLES
            or d["availability"] not in AVAILABILITY
            or not d.get("report_ids")
            or not set(d["report_ids"]) <= allowed_reports
        ):
            raise ValueError("Invalid appraisal source scope, role or availability.")
        if d["availability"] != "supplied":
            if d.get("path") is not None:
                raise ValueError("Unavailable appraisal source cannot grant file access.")
        else:
            if d.get("permissions", {}).get("local_processing") is not True:
                raise ValueError("Appraisal source lacks local processing permission.")
            path = private_path(repo, Path(d["path"]), scope)
            if not path.is_file():
                raise ValueError("Missing declared appraisal source.")
            paths[d["source_version_id"]] = path
            size += path.stat().st_size
    # Legacy bundle validator also reads explicitly declared transcription artifacts.
    for path in {row["parsed_path"] for row in bundle.get("evidence", [])}:
        size += private_path(repo, Path(path), scope).stat().st_size
    if size > MAX_BYTES:
        raise ValueError("Appraisal source bytes exceed the offline intake budget.")
    validate_bundle(repo, bundle)
    _check_lineage(documents)
    return documents, paths


def _source_bytes(path, document):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if (
        len(raw) > MAX_BYTES
        or hashlib.sha256(raw).hexdigest() != document["sha256"]
        or document["source_version_id"]
        != source_version_id(document["source_id"], document["sha256"])
    ):
        raise ValueError("Appraisal source bytes differ from the declared hash or version.")
    return raw


def load_appraisal_bundle(repo: Path, bundle_path: Path):
    """Validate manifest, scoped source grants and hashes for an output-free route plan."""
    path = private_path(repo, bundle_path, PRIVATE_SOURCES)
    bundle = read_json(path)
    private_path(repo, path, _study_scope(bundle))
    _, paths = _authorized_files(repo, bundle)
    for document in bundle.get("appraisal_sources", {}).get("documents", []):
        if document["availability"] == "supplied":
            _source_bytes(paths[document["source_version_id"]], document)
    return bundle


def index_sources(repo: Path, bundle: dict):
    """Return the named sources, bounded source units and explicit coverage gaps."""
    from pypdf.errors import PdfReadError

    documents, paths = _authorized_files(repo, bundle)
    sources, evidence, coverage = [], [], []
    total_text = 0
    unresolved = unreviewed_report_ids(bundle)
    for d in documents:
        sources.append(dict(d))
        version_id = d.get("source_version_id")
        status = {
            "source_id": d["source_id"],
            "source_version_id": version_id,
            "availability": d["availability"],
            "indexed_units": 0,
            "visual_verification": "not_performed",
            "unreadable_locators": [],
        }
        coverage.append(status)
        if d["availability"] != "supplied":
            status["status"] = "unavailable"
            continue
        path = paths[version_id]
        raw = _source_bytes(path, d)
        suffix = path.suffix.lower()
        parser = "appraisal_" + suffix.lstrip(".")
        parser_version = "1" if suffix != ".pdf" else "1/pypdf-" + version("pypdf")
        if suffix == ".docx":
            parser_version = "2"
        try:
            for locator, value in _document_units(raw, suffix):
                total_text += len(value.encode())
                if len(evidence) >= MAX_ANCHORS or total_text > MAX_BYTES:
                    raise ValueError("Indexed appraisal evidence exceeds the intake budget.")
                if not value.strip():
                    if suffix == ".pdf":
                        status["unreadable_locators"].append(locator)
                    continue
                evidence.append(
                    {
                        "source_id": d["source_id"],
                        "source_version_id": version_id,
                        "locator": locator,
                        "raw_value": value,
                        "report_ids": d["report_ids"],
                        "unreviewed_mapping": bool(unresolved.intersection(d["report_ids"])),
                        "parser": {"id": parser, "version": parser_version},
                        "evidence_id": evidence_id(
                            version_id, locator, value, parser, parser_version
                        ),
                    }
                )
                status["indexed_units"] += 1
        except (
            BadZipFile,
            KeyError,
            ElementTree.ParseError,
            UnicodeError,
            PdfReadError,
            csv.Error,
        ):
            status["status"] = "cannot_verify"
            del evidence[len(evidence) - status["indexed_units"] :]
            status["indexed_units"] = 0
            continue
        status["status"] = "indexed" if status["indexed_units"] else "cannot_verify"
        if suffix == ".docx" and status["indexed_units"]:
            status.update(
                status="partial",
                limitation=(
                    "Body text, table cells, footnotes and endnotes were indexed. Images, headers, "
                    "embedded objects, tracked changes and page layout require source review."
                ),
            )
        if suffix == ".pdf" and status["indexed_units"]:
            status.update(
                status="partial", limitation="Text indexed; images and layout require page review."
            )
    return sources, evidence, coverage
