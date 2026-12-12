"""Render and recover private, source-linked manuscript appraisals."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote, unquote

from pypdf import PdfWriter
from pypdf.generic import ArrayObject, NameObject, NumberObject, TextStringObject

from research_project.run_manifest import create_run, sha256_file, update_run

from .appraisal_revision import validate_appraisal
from .audit import recorded_artifact, validate_run_artifacts
from .records import (
    MAX_JSON_BYTES,
    PRIVATE_RUNS,
    PRIVATE_SOURCES,
    content_hash,
    private_path,
    read_json,
)
from .reporting import _escaped

LEDGER = "processed/appraisal/revision_ledger.json"
SECTIONS = (
    ("material", "Material scientific concerns"),
    ("reporting", "Reporting and clarification"),
    ("optional", "Optional improvements"),
    ("supported", "Supported claims and checks"),
    ("unassessed", "Open questions"),
)


def _text(value):
    return _escaped(" ".join(str(value).split()))


def review_markdown(review, links=None):
    """Produce the same feedback and source locators in every output format."""
    anchors = {e["evidence_id"]: e for e in review["evidence"]}
    claims = {row["claim_id"]: row["text"] for row in review["claims"]}
    lines = ["# Manuscript appraisal", "", f"Study: {_text(review['study_id'])}", ""]
    for priority, heading in SECTIONS:
        rows = [r for r in review["issues"] if r["priority"] == priority]
        if not rows:
            continue
        lines.extend([f"## {heading}", ""])
        for row in rows:
            lines.extend(
                [
                    f"### {_text(row['problem'])}",
                    "",
                    f"{_text(row['domain'].replace('_', ' '))} · "
                    f"{_text(row['state'].replace('_', ' '))}",
                    "",
                ]
            )
            handle = row["issue_id"].removeprefix("scientificissue_")[:16]
            register = "../../" + LEDGER
            status = str(row.get("resolution_status", "open")).replace("_", " ")
            disposition = str(row.get("disposition", "pending_review")).replace("_", " ")
            owner = row.get("owner") or "Unassigned"
            lines.extend(
                [
                    f"[Issue {_text(handle)}]({register}) · {_text(owner)} · "
                    f"{_text(disposition)} · {_text(status)}",
                    "",
                ]
            )
            scope = [row.get(k) for k in ("comparison_id", "endpoint_id")]
            if any(scope):
                lines.extend(
                    ["**Comparison and endpoint.** " + _text(" / ".join(filter(None, scope))), ""]
                )
            for claim_id in row.get("claim_ids", []):
                lines.extend([f"**Manuscript claim.** {_text(claims[claim_id])}", ""])
            for key, label in (
                ("consequence", "Scientific consequence"),
                ("alternative", "Alternative explanation"),
                ("repair", "Suggested action"),
            ):
                if row[key]:
                    lines.extend([f"**{label}.** {_text(row[key])}", ""])
            if row.get("inspected_source_version_ids"):
                names = [
                    s["source_id"]
                    for s in review["sources"]
                    if s.get("source_version_id") in row["inspected_source_version_ids"]
                ]
                lines.extend(["**Inspected sources.** " + _text(", ".join(names)), ""])
            for ev_id in row["evidence_ids"]:
                ev = anchors[ev_id]
                label = f"{_text(ev['source_id'])}, {_text(ev['locator'])}"
                href = (links or {}).get(ev["source_version_id"])
                if href and type(ev.get("page_index")) is int:
                    href += f"#page={ev['page_index'] + 1}"
                elif href and href.lower().endswith(".pdf"):
                    page = re.fullmatch(r"page=([1-9][0-9]*)", ev["locator"])
                    if page:
                        href += f"#page={page[1]}"
                source = f"[{label}]({href})" if href else label
                lines.append(f"- {source}. {_text(ev['raw_value'])}")
            lines.append("")
    design = review.get("module_outputs", {}).get("design", {})
    checklist = design.get("reporting_checklist", [])
    if checklist:
        lines.extend(["## Reporting checklist", ""])
        grouped = defaultdict(list)
        for item in checklist:
            key = (item["pack"], item.get("comparison_id"), item.get("endpoint_id"), item["status"])
            grouped[key].append(item)
        for (pack, comparison, endpoint, status), items in grouped.items():
            scope = " / ".join(str(s) for s in (comparison, endpoint) if s)
            item_ids = ", ".join(str(i["item_id"]) for i in items)
            locations = sorted(
                {
                    f"{anchors[e]['source_id']}, {anchors[e]['locator']}"
                    for i in items
                    for e in i["evidence_ids"]
                }
            )
            label = _text(pack.replace("_", " ").upper())
            description = _text(status.replace("_", " "))
            line = f"- {label} ({_text(scope or 'study')}), {description}: {_text(item_ids)}."
            if locations:
                line += " Sources: " + _text("; ".join(locations)) + "."
            lines.append(line)
        lines.append("")
    if not review["issues"]:
        lines.extend(
            [
                "No issue-level assessment was produced for this selection. "
                "Inspect the coverage and remaining source requirements below.",
                "",
            ]
        )
    lines.extend(["## Coverage", ""])
    for state, count in sorted(review["coverage_summary"].items()):
        lines.append(f"- {_text(state.replace('_', ' '))}: {count}")
    lines.extend(f"- {_text(gap)}" for gap in review["coverage_gaps"])
    lines.extend(["", "The ledger records the scope and source versions for this review.", ""])
    return "\n".join(lines)


def _fix_pdf_source_destinations(report, links):
    """Translate Quarto's URI-style PDF fragments into physical remote page destinations."""
    sources = {href: unquote(href) for href in links.values() if href.lower().endswith(".pdf")}
    if not sources:
        return
    writer = PdfWriter(report, incremental=True)
    for page in writer.pages:
        for annotation in page.get("/Annots", []):
            action = annotation.get_object().get("/A", {})
            target = action.get("/F")
            if action.get("/S") != "/GoToR" or not isinstance(target, str) or target not in sources:
                continue
            action[NameObject("/F")] = TextStringObject(sources[target])
            number = re.fullmatch(r"page=([1-9][0-9]*)", str(action.get("/D")))
            if number:
                action[NameObject("/D")] = ArrayObject(
                    [NumberObject(int(number[1]) - 1), NameObject("/Fit")]
                )
    if writer.list_objects_in_increment():
        writer.write(report)


def render_appraisal(repo, bundle_path, review, *, html=False, pdf=False):
    """Use an immutable run for the ledger, Markdown and optional Quarto reports."""
    validate_appraisal(review)
    serialized = json.dumps(review, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    encoded = (serialized + "\n").encode("utf-8")
    if len(encoded) > MAX_JSON_BYTES:
        raise ValueError("Appraisal ledger exceeds the private snapshot size limit.")
    repo = repo.resolve()
    boundary = PRIVATE_SOURCES / review["study_id"]
    bundle_path = private_path(repo, bundle_path, boundary)

    def verify_sources():
        if content_hash(read_json(bundle_path)) != review["bundle_sha256"]:
            raise ValueError("Appraisal bundle changed during review.")
        for src in review["sources"]:
            if src["availability"] == "supplied":
                path = private_path(repo, Path(src["path"]), boundary)
                if sha256_file(path) != src["sha256"]:
                    raise ValueError("Appraisal source changed during review.")

    verify_sources()
    root = private_path(repo, PRIVATE_RUNS, PRIVATE_RUNS)
    run, manifest = create_run(
        repo_root=repo,
        output_root=root,
        study_id=review["study_id"],
        categories=["medical_review"],
        config_path=bundle_path,
        input_paths=[],
        settings={"appraisal_id": review["review_id"], "offline": True, "html": html, "pdf": pdf},
    )
    try:
        path = run / LEDGER
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(encoded)
        update_run(manifest, artifact=str(path))
        directory = run / "reports/appraisal"
        directory.mkdir(parents=True)
        links = {}
        for source in review["sources"]:
            if source.get("path") and source.get("availability") == "supplied":
                target = private_path(repo, Path(source["path"]), boundary)
                links[source["source_version_id"]] = quote(
                    os.path.relpath(target, directory), safe="/"
                )
        markdown = review_markdown(review, links)
        md = directory / "review.md"
        md.write_text(markdown, encoding="utf-8")
        update_run(manifest, artifact=str(md))
        if html or pdf:
            qmd = directory / "review.qmd"
            qmd.write_text(
                "---\nformat:\n  html:\n    embed-resources: false\n"
                "  pdf:\n    latex-auto-install: false\n"
                "execute:\n  enabled: false\n---\n\n" + markdown,
                encoding="utf-8",
            )
            update_run(manifest, artifact=str(qmd))
            for fmt, selected in (("html", html), ("pdf", pdf)):
                if selected:
                    completed = subprocess.run(
                        ["quarto", "render", qmd.name, "--to", fmt],
                        cwd=directory,
                        capture_output=True,
                        timeout=180,
                    )
                    log = directory / f"quarto-{fmt}.log"
                    log.write_bytes(completed.stdout + b"\n" + completed.stderr)
                    update_run(manifest, artifact=str(log))
                    if completed.returncode:
                        raise ValueError(f"Quarto {fmt} failed; inspect private log {log}.")
                    if fmt == "pdf":
                        _fix_pdf_source_destinations(directory / "review.pdf", links)
                    update_run(manifest, artifact=str(directory / f"review.{fmt}"))
        verify_sources()
        update_run(manifest, status="completed")
    except Exception as exc:
        update_run(manifest, status="failed", error=str(exc))
        raise
    return run


def load_review_snapshot(repo, run):
    run = private_path(repo, run, PRIVATE_RUNS)
    manifest = validate_run_artifacts(repo, run)
    if manifest["status"] != "completed":
        raise ValueError("A revision comparison requires a completed review.")
    review = read_json(recorded_artifact(repo, run, manifest, LEDGER))
    validate_appraisal(review)
    if manifest["effective_settings"].get("appraisal_id") != review["review_id"]:
        raise ValueError("Review differs from run binding.")
    return review
