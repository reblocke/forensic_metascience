#!/usr/bin/env python3
"""Opt-in local scientific integrity checks. All file inputs are investigator-selected."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(required=True, dest="command")
    modes.add_parser("contract", help="print the portable skill interface")
    manifest = modes.add_parser("manifest", help="freeze supplied files for a single article")
    manifest.add_argument("--source", type=Path, action="append", required=True)
    manifest.add_argument("--article-id", default="unknown")
    manifest.add_argument("--version", default="unknown")
    screen = modes.add_parser("screen", help="run the pinned detector on a frozen collection")
    screen.add_argument("--manifest", type=Path, required=True)
    screen.add_argument("--detector-python", type=Path, required=True)
    screen.add_argument("--index", type=Path, required=True)
    screen.add_argument("--gpu", action="store_true")
    replay = modes.add_parser(
        "replay", help="independently compare a candidate with original values"
    )
    replay.add_argument("--screen", type=Path, required=True)
    replay.add_argument("--review", type=Path, required=True)
    assess = modes.add_parser("assess", help="build a private source-linked assessment appendix")
    provenance = modes.add_parser(
        "provenance", help="verify output lineage against approved inputs"
    )
    for sub in (assess, provenance):
        sub.add_argument("--input", type=Path, required=True)
    for sub in (manifest, screen, replay, assess, provenance):
        sub.add_argument("--out", type=Path, required=True)
    validate = modes.add_parser("validate", help="recheck a receipt against its original sources")
    validate.add_argument("--record", type=Path, required=True)
    return cli


def validate_record(path: Path) -> None:
    from research_project.integrity_assessment import assessment_record
    from research_project.integrity_provenance import provenance_record
    from research_project.integrity_records import checked_file
    from research_project.integrity_replay import validate_replay

    with path.open(encoding="utf-8") as stream:
        record = json.load(stream)
    schema = record.get("schema_version")
    if schema == "integrity_replay_v1":
        validate_replay(path)
    elif schema in {"integrity_assessment_v1", "integrity_provenance_v1"}:
        request = checked_file(record["request"], path.parent)
        produce = assessment_record if schema == "integrity_assessment_v1" else provenance_record
        expected = produce(request)
        if {k: v for k, v in record.items() if k != "created_at"} != expected:
            raise ValueError("Assessment or provenance evidence has changed")
    elif schema == 1 and "candidates" in record:
        from research_project.integrity_screen import validate_screen

        validate_screen(path)
    else:
        raise ValueError("Unsupported integrity record schema")


def run(args: argparse.Namespace) -> tuple[dict, int]:
    if args.command == "contract":
        return {
            "api": "scientific_integrity_v1",
            "commands": ["manifest", "screen", "replay", "assess", "provenance", "validate"],
        }, 0
    if args.command == "validate":
        validate_record(args.record)
        return {"record": str(args.record), "current": True}, 0
    from research_project.integrity_records import file_ref, source_manifest

    if args.command == "screen":
        from research_project.integrity_screen import screen

        path = screen(args.manifest, args.out, args.detector_python, args.index, gpu=args.gpu)
        status = json.loads(path.read_text())["status"]
        return {**file_ref(path), "status": status}, (0 if status == "completed" else 3)
    if args.command == "manifest":
        path = source_manifest(args.source, args.article_id, args.version, args.out)
    elif args.command == "replay":
        from research_project.integrity_replay import replay

        path = replay(args.screen, args.review, args.out)
    elif args.command == "provenance":
        from research_project.integrity_provenance import provenance

        path = provenance(args.input, args.out)
    else:
        from research_project.integrity_assessment import assessment

        path = assessment(args.input, args.out)
    return file_ref(path), 0


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        output, code = run(args)
        print(json.dumps(output))
        return code
    except (ValueError, OSError, TypeError, KeyError, ImportError) as exc:
        cli.exit(2, f"Integrity audit: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
