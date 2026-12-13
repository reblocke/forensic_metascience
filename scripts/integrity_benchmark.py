#!/usr/bin/env python3
"""Freeze development or blinded integrity audit controls and score predictions offline."""

import argparse
import json
import runpy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from research_project.integrity_benchmark import digest, freeze, score  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    smoke = commands.add_parser("smoke", help="generate transparent development controls")
    smoke.add_argument("--out", type=Path, required=True)
    export = commands.add_parser("freeze", help="freeze a private owner-labelled case inventory")
    export.add_argument("--spec", type=Path, required=True)
    export.add_argument("--out", type=Path, required=True)
    scoring = commands.add_parser("score", help="import an independent prediction file")
    scoring.add_argument("--bundle", type=Path, required=True)
    scoring.add_argument("--predictions", type=Path, required=True)
    scoring.add_argument("--contexts", type=Path, help="separately locked context predictions")
    args = parser.parse_args()
    try:
        if args.command == "score":
            context = json.loads(args.contexts.read_bytes()) if args.contexts else None
            result = score(
                args.bundle,
                json.loads(args.predictions.read_bytes()),
                context,
                args.predictions.parent,
            )
            if args.contexts:
                result["context_predictions_sha256"] = digest(args.contexts)
            result["predictions_sha256"] = digest(args.predictions)
        else:
            if args.command == "smoke":
                fixture = runpy.run_path(str(ROOT / "config/integrity/benchmark_smoke.py"))
                with tempfile.TemporaryDirectory() as temp:
                    root = Path(temp)
                    freeze(fixture["generate"](root), root, args.out)
            else:
                freeze(json.loads(args.spec.read_bytes()), args.spec.parent, args.out)
            result = {"bundle": str(args.out), "key_sha256": digest(args.out / "owner/key.json")}
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.exit(2, f"benchmark error: {exc}\n")


if __name__ == "__main__":
    main()
