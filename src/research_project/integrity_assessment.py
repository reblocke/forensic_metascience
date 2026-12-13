"""Build a private claim-linked appendix from inspected sources and reviewer decisions."""

from __future__ import annotations

import json
import os
import re
import shlex
import tempfile
from pathlib import Path

from research_project.integrity_records import (
    checked_file,
    file_ref,
    load_reference,
    now,
    required_text,
)
from research_project.integrity_replay import VERIFIED, validate_replay
from research_project.integrity_screen import validate_screen
from research_project.medical_review.records import read_json


def _article_version(row: dict) -> tuple[str, str]:
    return required_text(row, "article_id"), required_text(row, "version")


def _bind_replay(receipt, path, row, declared, current_scope, screen):
    # validate_replay has checked the actual candidate against its source collection.
    if screen is None:
        _, screen = load_reference(receipt["screen"], path.parent)
    collection = {_article_version(source) for source in screen["sources"]}
    if not declared and len(collection) != 1:
        raise ValueError(
            "Declare article_id and version for a multi-article or multi-version screen"
        )
    scope = declared or next(iter(collection))
    if scope != _article_version(receipt) or (current_scope and current_scope != scope):
        raise ValueError("Replay article_id or version differs from the assessed publication")
    if any(value.strip().casefold() == "unknown" for value in scope):
        raise ValueError(
            "Establish the article_id and version before assigning a replay to a claim"
        )
    locator = required_text(receipt, "locator")
    source = receipt["source"]
    locators = {locator}
    filename = Path(source["path"]).name
    # Only a file-qualified tabular range has an unambiguous shorthand.
    if Path(filename).suffix.lower() in {".csv", ".tsv"} and locator.startswith(filename + "!"):
        cells = locator[len(filename) + 1 :]
        if all(
            re.fullmatch(r"[A-Z]+[1-9][0-9]*(?::[A-Z]+[1-9][0-9]*)?", segment)
            for segment in cells.split(",")
        ):
            locators.add(cells)
    if not any(
        ref["sha256"] == source["sha256"] and ref["locator"] in locators for ref in row["evidence"]
    ):
        raise ValueError("Evidence must cite the replay source SHA-256 and exact verified locator")
    return scope


def assessment_record(request: Path) -> dict:
    spec = read_json(request)
    study = required_text(spec, "study_id")
    reviewer = required_text(spec, "reviewer") if spec.get("reviewer") is not None else None
    declared = _article_version(spec) if "article_id" in spec or "version" in spec else None
    scope = declared
    screen = None
    checks = spec["checks"]
    if not isinstance(checks, list) or not checks:
        raise ValueError("Declare the checks selected for this study")
    coverage = None
    if spec.get("screen"):
        screen_path = checked_file(spec["screen"], request.parent)
        screen = validate_screen(screen_path, recheck_environment=False)
        coverage = {
            "receipt": file_ref(screen_path),
            "status": screen["status"],
            "margin": screen["search"]["margin"],
            "errors": screen["errors"],
            "sources": [
                {
                    k: s.get(k)
                    for k in (
                        "id",
                        "article_id",
                        "version",
                        "sha256",
                        "status",
                        "error",
                        "n_sequences",
                        "omissions",
                    )
                }
                for s in screen["sources"]
            ],
        }
    rows = []
    for check in checks:
        method, claim, disposition, consequence = (
            required_text(check, k) for k in ("method", "claim", "disposition", "consequence")
        )
        if method not in {
            "rng",
            "arithmetic",
            "source_study",
            "duplicates",
            "registry",
            "scrutiny",
            "inspect_sr",
            "provenance",
            "baseline",
        }:
            raise ValueError("Unknown check method")
        if check.get("replay") and method != "rng":
            raise ValueError("A native RNG replay belongs to an RNG check")
        if disposition not in {
            "unreviewed",
            "explained",
            "substantiated",
            "indeterminate",
            "inapplicable",
        }:
            raise ValueError("Unknown human disposition")
        alternatives = check.get("alternatives")
        if not isinstance(alternatives, list) or not all(
            isinstance(v, str) and v.strip() for v in alternatives
        ):
            raise ValueError("Record the alternative explanations considered")
        if disposition != "unreviewed" and not reviewer:
            raise ValueError("Name the reviewer who supplied this disposition or use unreviewed")
        row = {
            "adjudication": (
                "pending human review"
                if disposition == "unreviewed"
                else "supplied reviewer disposition"
            ),
            "method": method,
            "claim": claim,
            "disposition": disposition,
            "consequence": consequence,
            "disclosure": required_text(check, "disclosure"),
            "alternatives": alternatives,
            "evidence": [],
        }
        for ref in check["evidence"]:
            path = checked_file(ref, request.parent)
            row["evidence"].append({**file_ref(path), "locator": required_text(ref, "locator")})
        if disposition in {"explained", "substantiated"} and (
            not alternatives or not row["evidence"]
        ):
            raise ValueError(
                "A consequential disposition requires source evidence and alternatives"
            )
        if check.get("replay"):
            path = checked_file(check["replay"], request.parent)
            receipt = validate_replay(path)
            if (
                coverage is not None
                and coverage["receipt"]["sha256"] != receipt["screen"]["sha256"]
            ):
                raise ValueError("Replay belongs to a different study screen")
            scope = _bind_replay(receipt, path, row, declared, scope, screen)
            row["article_id"], row["version"] = scope
            row["reproduction"] = {
                k: receipt.get(k)
                for k in (
                    "recipe",
                    "reviewer",
                    "locator",
                    "units",
                    "precision_basis",
                    "article_id",
                    "version",
                    "excess_bits",
                    "coverage_status",
                    "search_margin",
                    "command",
                    "runtime",
                    "comparison",
                    "reason",
                )
            }
            row.update(
                replay=file_ref(path),
                replay_status=receipt["status"],
                candidate_id=receipt["candidate_id"],
                margin_status=receipt["margin_status"],
            )
        if (
            method == "rng"
            and disposition == "substantiated"
            and not (
                row.get("replay_status") in VERIFIED and row.get("margin_status") == "retained"
            )
        ):
            raise ValueError(
                "A substantiated RNG finding requires independent replay of a retained candidate"
            )
        rows.append(row)
    return {
        "schema_version": "integrity_assessment_v1",
        "study_id": study,
        "article_id": scope[0] if scope else None,
        "version": scope[1] if scope else None,
        "reviewer": reviewer,
        "request": file_ref(request),
        "coverage": coverage,
        "checks": rows,
    }


def assessment(request: Path, out: Path) -> Path:
    record = assessment_record(request)
    lines = [
        f"# Private integrity appendix for {record['article_id'] or record['study_id']}",
        "",
        (
            f"Review record supplied by {record['reviewer']}."
            if record["reviewer"]
            else "Human review is pending."
        ),
        "",
    ]
    if record["article_id"]:
        lines.extend([f"Assessment ID {record['study_id']}.", ""])
        lines.extend(
            [f"Assessed publication {record['article_id']} · version {record['version']}.", ""]
        )
    if record["coverage"]:
        coverage = record["coverage"]
        lines.extend(["## Screening coverage", "", f"Collection status: {coverage['status']}", ""])
        for source in coverage["sources"]:
            gap = source["error"] or source["omissions"] or ""
            lines.append(
                f"- {source['id']} · {source['article_id']} · version {source['version']} · "
                f"{source['status']} · sequences {source['n_sequences']} · {gap}"
            )
        lines.extend(coverage["errors"])
        lines.append("")
    for i, row in enumerate(record["checks"], start=1):
        lines.extend(
            [
                f"## {i}. {row['claim']}",
                "",
                f"{row['method']} · {row['disposition']} · {row['adjudication']}",
                "",
                row["disclosure"],
                "",
                row["consequence"],
                "",
            ]
        )
        for alternative in row["alternatives"]:
            lines.append(f"- Alternative considered — {alternative}")
        for evidence in row["evidence"]:
            lines.append(
                f"- Source — {evidence['path']} · {evidence['locator']} · "
                f"SHA-256 {evidence['sha256']}"
            )
        if row.get("replay"):
            lines.append(
                f"- Native replay — {row['replay_status']} · {row['margin_status']} · "
                f"{row['replay']['path']}"
            )
            reproduction = row["reproduction"]
            recipe = reproduction["recipe"]
            lines.extend(
                [
                    "",
                    f"Compatible stream `{recipe['generator']}` · seed {recipe['seed']} · "
                    f"offset {recipe['offset']} · {recipe['n']} points · "
                    f"{reproduction['excess_bits']} excess bits.",
                    f"Original location {reproduction['locator']} ({reproduction['units']}).",
                    f"Precision basis: {reproduction['precision_basis']}.",
                    f"Collection status: {reproduction['coverage_status']}.",
                ]
            )
            if reproduction["search_margin"]:
                lines.append(
                    f"Search margin: {reproduction['search_margin']['bits']} bits over "
                    f"{reproduction['search_margin']['n_sequences_total']} extracted sequences."
                )
            if reproduction["comparison"]:
                lines.extend(
                    [
                        "",
                        "| Observation | Observed | Native reconstruction | Residual |",
                        "|---:|---:|---:|---:|",
                    ]
                )
                for j, point in enumerate(reproduction["comparison"], 1):
                    lines.append(
                        f"| {j} | {point['observed']:.17g} | {point['reconstructed']:.17g} "
                        f"| {point['residual']:.8g} |"
                    )
            else:
                lines.append(reproduction["reason"] or "Independent comparison unavailable.")
            lines.extend(
                ["", "Reproduce locally:", "", "```sh", shlex.join(reproduction["command"]), "```"]
            )
        lines.append("")
    # Publish both files together. A second attempt always gets a fresh directory.
    out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        packet = Path(temp) / "packet"
        packet.mkdir(mode=0o700)
        (packet / "assessment.json").write_text(
            json.dumps({**record, "created_at": now()}, indent=2) + "\n"
        )
        (packet / "appendix.md").write_text("\n".join(lines) + "\n")
        os.rename(packet, out)
    return out / "assessment.json"
