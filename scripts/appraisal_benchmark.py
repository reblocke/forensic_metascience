#!/usr/bin/env python3
"""Reproduce the PR #26 inventory or stage the synthetic development panel offline."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from research_project.inspect_sr.records import evidence_id, source_version_id  # noqa: E402
from research_project.medical_review.records import PRIVATE_SOURCES, private_path  # noqa: E402

BASE = "ef0c8e1210d7569642a2395cfb72e7e6a3a3755a"
BENCH = ROOT / "config/medical_review/benchmark_v1"
PLAN = "fm28-benchmark-v1"
BASE_PATHS = (
    "config/medical_review",
    "config/inspect_sr/r_method_packages.lock.json",
    "src/research_project",
    ".gitignore",
    "prompts/medical_review",
    "R",
    "uv.lock",
    "scripts/medical_review.py",
    "scripts/analyze_medical_evaluation.R",
    "scripts/run_numeric_forensics.R",
    "scripts/run_randomization_forensics.R",
    "scripts/run_summary_reconciliation.R",
    "notebooks/medical_manuscript_review.qmd",
    "notebooks/medical_review_evaluation.qmd",
    "docs/MEDICAL_REVIEW.md",
    "docs/MEDICAL_REVIEW_CODEX_BACKEND.md",
    "docs/MEDICAL_REVIEW_EVALUATION.md",
    "README.md",
    ".github/workflows/ci.yml",
)


def encoded(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def snapshot(repo: Path) -> dict:
    """Read pinned Git blobs, independent of the branch, working files or runtime installation."""

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo)

    files = {}
    for entry in git("ls-tree", "-rz", BASE, "--", *BASE_PATHS).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t")
            files[path.decode()] = git("cat-file", "blob", meta.split()[2].decode())
    catalogue = json.loads(files["config/medical_review/check_catalogue.json"])
    # Qualifying or transmitting a model input is outside the inventory operation.
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp).resolve()
        subprocess.run(["git", "init", "-q", str(scratch)], check=True)
        for path, data in files.items():
            target = scratch / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        input_path = scratch / stage(scratch)
        measured = json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(ROOT / "scripts/appraisal_benchmark_read.py"),
                    str(scratch),
                    str(input_path),
                ]
            )
        )
    lock = json.loads(files["config/inspect_sr/r_method_packages.lock.json"])
    return {
        "schema_version": "appraisal_baseline_inventory_v1",
        "commit": BASE,
        "catalogue_version": catalogue["version"],
        "checks": catalogue["checks"],
        "recognized_routes": catalogue["recognized_routes"],
        **measured,
        "methods": lock["packages"],
        "tracks": ["common_input", "full_bundle"],
        "ci": {
            "head_sha": BASE,
            "run_id": 48871291398,
            "conclusion": "success",
            "event": "push",
            "jobs": [
                {"name": "python-fast", "id": 150288172008, "conclusion": "success"},
                {"name": "native-r", "id": 150288172613, "conclusion": "success"},
                {"name": "report-review", "id": 150288172624, "conclusion": "success"},
            ],
        },
        "medical_qualification": "pending",
        "operational_qualification": "separate_exact_runtime_receipt_required",
        "baseline_sha256": {p: hashlib.sha256(b).hexdigest() for p, b in files.items()},
        "benchmark_sha256": {
            p: hashlib.sha256((BENCH / p).read_bytes()).hexdigest()
            for p in ("sources.json", "references.json", "protocol.md", "plan.json")
        },
    }


def store_fixture(path: Path, data: bytes) -> None:
    """Publish complete files exclusively. A retry reuses only identical fixture bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as staging:
        staging.write(data)
        staging.flush()
        try:
            os.link(staging.name, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError(f"Existing synthetic fixture differs: {path.name}") from None


def stage(repo: Path) -> Path:
    """Stage only the published synthetic source text. Keep answers outside reviewer inputs."""
    sources = json.loads((BENCH / "sources.json").read_bytes())
    for study, paragraphs in sources.items():
        scope = PRIVATE_SOURCES / study
        documents, evidence = [], []
        for role, paragraph in paragraphs.items():
            source = private_path(repo, scope / "sources" / (role + ".txt"), scope)
            raw = (paragraph + "\n").encode()
            store_fixture(source, raw)
            relative = str(source.relative_to(repo))
            digest = hashlib.sha256(raw).hexdigest()
            version = source_version_id(role, digest)
            locator = f"{role}:line=1"
            documents.append(
                {
                    "source_id": role,
                    "source_version_id": version,
                    "role": role,
                    "availability": "supplied",
                    "path": relative,
                    "sha256": digest,
                    "report_ids": [study],
                    "permissions": {"local_processing": True, "classification": "synthetic"},
                    "upstream_paths": [f"inputs/{role}.txt"],
                    "date": None,
                    "date_precision": "unknown",
                }
            )
            evidence.append(
                {
                    "evidence_id": evidence_id(version, locator, paragraph, "synthetic_lines", "1"),
                    "source_version_id": version,
                    "locator": locator,
                    "raw_value": paragraph,
                    "parser": {"id": "synthetic_lines", "version": "1"},
                    "parsed_path": relative,
                    "parsed_sha256": digest,
                    "section": role,
                    "visual_inspected": False,
                }
            )
        bundle_path = private_path(repo, scope / "bundle.json", scope)
        bundle = {
            "schema_version": "medical_review_bundle_v1",
            "revision": 1,
            "study_id": study,
            "studies": [{"study_id": study, "trial_id": None}],
            "reports": [{"report_id": study, "study_ids": [study], "mapping_reviewed": True}],
            "upstream_paper_id": study,
            "documents": documents,
            "evidence": evidence,
        }
        store_fixture(bundle_path, encoded(bundle))
    path = private_path(
        repo, PRIVATE_SOURCES / PLAN / "evaluation/plan.json", PRIVATE_SOURCES / PLAN
    )
    store_fixture(path, (BENCH / "plan.json").read_bytes())
    return path.relative_to(repo)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=["inventory", "stage"])
    cli.add_argument(
        "--repo", type=Path, default=ROOT, help="Checkout for Git objects or synthetic sources."
    )
    args = cli.parse_args()
    if args.operation == "inventory":
        sys.stdout.buffer.write(encoded(snapshot(args.repo.resolve())))
    else:
        print(stage(args.repo.resolve()))
