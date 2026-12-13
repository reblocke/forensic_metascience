"""Freeze benchmark sources and score independently labelled numerical and contextual tasks."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

COVERAGE = {"complete", "partial", "missing", "parse_error", "unsupported", "failed"}
CONCERN = {"unexplained_empirical", "fixture_substitution"}
CONTEXT = CONCERN | {
    "disclosed_simulation",
    "synthetic_replication",
    "graphical_jitter",
    "imputation",
    "assignment",
    "incidental",
    "insufficient_evidence",
    "empirical_control",
    "parsing_error",
}
IDENTITY = ("locator", "generator", "seed", "offset", "n")
RESOURCES = ("wall_seconds", "peak_rss_bytes", "index_bytes", "output_bytes", "human_minutes")
ID = re.compile(r"[A-Za-z0-9_-]{1,80}")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, obj: object) -> None:
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def finite(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def check_target(target: dict) -> None:
    for k in ("locator", "generator"):
        if not isinstance(target.get(k), str) or not target[k]:
            raise ValueError(f"invalid {k}")
    for k in ("seed", "offset", "n"):
        if type(target.get(k)) is not int or target[k] < int(k == "n"):
            raise ValueError(f"invalid {k}")


def freeze(spec: dict, source_dir: Path, out: Path) -> None:
    """Publish a new bundle atomically. Only the reviewer subtree goes to reviewers."""
    if out.exists():
        raise FileExistsError(out)
    source_dir = source_dir.resolve(strict=True)
    purpose = spec.get("purpose")
    cases = spec.get("cases")
    if purpose not in {"development", "heldout"} or not cases or not spec.get("protocol"):
        raise ValueError("purpose, nonempty cases and frozen protocol required")
    ids = [c["case_id"] for c in cases]
    if any(not ID.fullmatch(i) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid or duplicate case IDs")
    groups = {c["group_id"] for c in cases}
    if any(not isinstance(g, str) or not g.strip() for g in groups):
        raise ValueError("all cases require a study/source-family group")
    if purpose == "heldout":
        if "development_groups" not in spec or groups.intersection(spec["development_groups"]):
            raise ValueError("missing development inventory or development group overlap")
        profile = spec["protocol"]
        if not re.fullmatch(r"[0-9a-f]{64}", profile.get("index_sha256", "")) or profile.get(
            "backend"
        ) not in {"cpu", "cuda"}:
            raise ValueError("heldout protocol requires an index SHA-256 and backend")
        required = {
            "search_scope",
            "multiplicity",
            "acceptance",
            "investigator",
            "independent_reference_review",
        }
        if any(not spec["protocol"].get(k) for k in required):
            raise ValueError("heldout protocol lacks search, decision or reference review details")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "export"
        stage.mkdir(mode=0o700)
        owner = stage / "owner"
        owner.mkdir(mode=0o700)
        reviewer = stage / "reviewer"
        reviewer.mkdir()
        context = stage / "context_packets"
        context.mkdir()
        files = {}
        public_cases = []
        family_sources = defaultdict(list)
        for case in cases:
            label = case["numeric"]
            if label not in {"match", "no_match", "indeterminate"}:
                raise ValueError("unknown numerical reference")
            if case["context"] not in CONTEXT or case["coverage"] not in COVERAGE:
                raise ValueError("unknown context or coverage label")
            target = case.get("target")
            if label == "match":
                check_target(target or {})
                ref = target["reference"]
                if (
                    len(ref) != target["n"]
                    or not all(finite(x) for x in ref)
                    or not finite(target["atol"])
                    or target["atol"] < 0
                ):
                    raise ValueError("invalid native replay reference")
            elif target is not None:
                raise ValueError("unexpected target for case without an indexed match")
            if (
                purpose == "heldout"
                and (label != "indeterminate" or case.get("screen_source"))
                and case.get("screen_source") not in case["files"]
            ):
                raise ValueError("heldout numerical control must identify its screen_source")
            case_dir = reviewer / case["case_id"]
            case_dir.mkdir()
            for name in case["files"]:
                path = (source_dir / name).resolve(strict=True)
                if not path.is_relative_to(source_dir) or not path.is_file():
                    raise ValueError("fixture path must resolve inside source directory")
                dest = case_dir / path.name
                if dest.exists():
                    raise ValueError("duplicate artifact name within case")
                shutil.copyfile(path, dest)
                files[str(dest.relative_to(stage))] = digest(dest)
            if case.get("screen_source"):
                family = case.get("screen_family", "all")
                if not isinstance(family, str) or not ID.fullmatch(family):
                    raise ValueError("screen family must be an opaque identifier")
                source = case_dir / Path(case["screen_source"]).name
                sha = files[str(source.relative_to(stage))]
                family_sources[family].append(
                    {
                        "id": case["case_id"],
                        "article_id": case["case_id"],
                        "version": sha,
                        "path": str(Path("..") / source.relative_to(reviewer)),
                        "sha256": sha,
                    }
                )
            packet = context / (case["case_id"] + ".txt")
            packet.write_text(case["context_packet"].rstrip() + "\n", encoding="utf-8")
            files[str(packet.relative_to(stage))] = digest(packet)
            public_cases.append(
                {"case_id": case["case_id"], "files": sorted(p.name for p in case_dir.iterdir())}
            )
        if family_sources:
            manifests = reviewer / "screen-families"
            manifests.mkdir()
            for family, sources in family_sources.items():
                manifest = manifests / (family + ".json")
                write_json(manifest, {"sources": sources})
                files[str(manifest.relative_to(stage))] = digest(manifest)
        public_manifest = reviewer / "manifest.json"
        write_json(public_manifest, {"purpose": purpose, "cases": public_cases})
        files[str(public_manifest.relative_to(stage))] = digest(public_manifest)
        write_json(owner / "key.json", {**spec, "artifact_sha256": files})
        # Moving a complete nonempty directory prevents another run from replacing it.
        stage.rename(out)


def interval(events: int, n: int) -> list[float] | None:
    """Two-sided 95% Wilson interval for a proportion of independent groups."""
    if n == 0:
        return None
    z = 1.959963984540054
    p = events / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z / den * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [max(0, mid - half), min(1, mid + half)]


def metric(
    groups: dict[str, list[bool]], *, event: str, incomplete_groups: set[str] | None = None
) -> dict:
    numerator = sum(sum(v) for v in groups.values())
    denominator = sum(len(v) for v in groups.values())
    aggregate = any if event == "any" else all
    # With an "any alert" endpoint an incomplete group is known only if it already alerted.
    incomplete_groups = incomplete_groups or set()
    unknown = {g for g in incomplete_groups if not any(groups.get(g, []))}
    n = len(set(groups) - unknown)
    events = sum(aggregate(v) for g, v in groups.items() if g not in unknown)
    return {
        "numerator": numerator,
        "denominator": denominator,
        "proportion": numerator / denominator if denominator else None,
        "group_event": {
            "rule": event,
            "groups": n,
            "unresolved_groups": len(unknown),
            "events": events,
            "wilson95": interval(events, n),
        },
    }


def validate_submission(spec: dict, case: dict, pred: dict, evidence: Path) -> set[str]:
    """Bind all retained alerts to the case's frozen source and re-execute claimed replays."""
    from research_project.integrity_records import checked_file
    from research_project.integrity_replay import VERIFIED, csv_hit_cells, validate_replay
    from research_project.integrity_screen import validate_screen

    matches = pred.get("matches", [])
    if pred.get("coverage") not in {"complete", "partial"}:
        if matches:
            raise ValueError("unassessed targets cannot contribute numerical detections")
        return set()
    if "screen" not in pred or not case.get("screen_source"):
        raise ValueError("heldout numerical result requires a source-bound screen receipt")
    spath = checked_file(pred["screen"], evidence)
    screen = validate_screen(spath, recheck_environment=False)
    source_hash = spec["artifact_sha256"][
        f"reviewer/{case['case_id']}/{Path(case['screen_source']).name}"
    ]
    family = case.get("screen_family", "all")
    expected_sources = {
        c["case_id"]: spec["artifact_sha256"][
            f"reviewer/{c['case_id']}/{Path(c['screen_source']).name}"
        ]
        for c in spec["cases"]
        if c.get("screen_source") and c.get("screen_family", "all") == family
    }
    actual_sources = {s["id"]: s["sha256"] for s in screen["sources"]}
    if (
        (screen.get("index") or {}).get("sha256") != spec["protocol"]["index_sha256"]
        or screen["search"]["requested_backend"] != spec["protocol"]["backend"]
        or expected_sources != actual_sources
    ):
        raise ValueError("screen index, backend or tested family differs from frozen protocol")
    if pred.get("source_id") != case["case_id"]:
        raise ValueError("screen source ID must match frozen case ID")
    sources = [s for s in screen["sources"] if s["id"] == pred.get("source_id")]
    if len(sources) != 1 or sources[0]["sha256"] != source_hash:
        raise ValueError("screen source differs from enrolled control")
    src = sources[0]
    if screen["status"] not in {"completed", "partial"} or (
        pred["coverage"] == "complete"
        and (
            src["status"] != "screened"
            or screen["search"]["actual_backends"] != [screen["search"]["requested_backend"]]
        )
    ):
        raise ValueError("claimed coverage disagrees with screen evidence")
    kept = {
        r["candidate_id"]: r["hit"]
        for r in screen["candidates"]
        if r["source_id"] == src["id"] and r["margin_status"] == "retained"
    }
    if len(matches) != len(kept) or {m.get("candidate_id") for m in matches} != set(kept):
        raise ValueError(
            "predictions must account for all native hits retained at the batch margin"
        )
    mapped = set()
    for match in matches:
        hit = kept[match["candidate_id"]]
        if any(hit[k] != match[k] for k in ("generator", "n", "seed", "offset")):
            raise ValueError("submitted target differs from native detector output")
        source = Path(src["path"])
        if source.suffix.lower() in {".csv", ".tsv"}:
            try:
                locator, _ = csv_hit_cells(source, hit)
            except ValueError:
                locator = None
            if locator == match["locator"]:
                mapped.add(match["candidate_id"])
        if "replay" in match:
            if "replay_receipt" not in match:
                raise ValueError("heldout reconstructed values require a native replay receipt")
            receipt = validate_replay(checked_file(match["replay_receipt"], evidence))
            if (
                receipt["status"] not in VERIFIED
                or receipt["screen"]["sha256"] != digest(spath)
                or receipt["source"]["sha256"] != source_hash
                or receipt["candidate_id"] != match["candidate_id"]
                or receipt["locator"] != match["locator"]
                or [c["reconstructed"] for c in receipt["comparison"]] != match["replay"]
            ):
                raise ValueError("claimed numerical replay differs from the recomputed receipt")
            mapped.add(match["candidate_id"])
    return mapped


def score(
    bundle: Path, predictions: dict, contexts: dict | None = None, evidence: Path | None = None
) -> dict:
    key = bundle / "owner" / "key.json"
    if predictions.get("key_sha256") != digest(key):
        raise ValueError("prediction key hash differs from the frozen reference")
    spec = json.loads(key.read_bytes())
    if spec["purpose"] == "heldout" and any(
        "context" in row or "human_minutes" in row for row in predictions["cases"]
    ):
        raise ValueError("heldout context predictions require a separately submitted context file")
    for name, sha in spec["artifact_sha256"].items():
        path = bundle / name
        if not path.is_file() or digest(path) != sha:
            raise ValueError(f"benchmark artifact changed: {name}")
    enrolled = {row["case_id"]: row for row in spec["cases"]}
    predictions_by_id = {}
    for row in predictions["cases"]:
        ident = row["case_id"]
        if ident in predictions_by_id or ident not in enrolled:
            raise ValueError(f"duplicate or unknown prediction ID: {ident}")
        predictions_by_id[ident] = row
    if contexts is not None:
        if contexts.get("key_sha256") != predictions["key_sha256"]:
            raise ValueError("context prediction key hash differs from numerical predictions")
        context_ids = set()
        if any("context" in r or "human_minutes" in r for r in predictions_by_id.values()):
            raise ValueError("provide context scoring fields on one track only")
        for row in contexts["cases"]:
            ident = row["case_id"]
            if ident not in enrolled or ident in context_ids:
                raise ValueError(f"duplicate or unknown context ID: {ident}")
            if set(row) - {"case_id", "context", "human_minutes"}:
                raise ValueError(f"context track includes numerical fields: {ident}")
            context_ids.add(ident)
            predictions_by_id[ident] = {**predictions_by_id.get(ident, {}), **row}
    metrics = {
        name: defaultdict(list)
        for name in (
            "candidate_sensitivity",
            "replay_sensitivity",
            "negative_false_alert",
            "context_accuracy",
            "coverage_accuracy",
        )
    }
    resources = {name: [] for name in RESOURCES}
    missed = missing_numeric = extras = benign_concerns = abstentions = partial_negatives = 0
    cross = Counter()
    coverage_cross = Counter()
    unresolved_negative_groups = set()
    case_results = []
    for ident, case in enrolled.items():
        pred = predictions_by_id.get(ident, {})
        if not pred:
            missed += 1
        coverage = pred.get("coverage", "unreported")
        missing_numeric += int(coverage == "unreported")
        context = pred.get("context", "abstain")
        if coverage not in COVERAGE | {"unreported"} or context not in CONTEXT | {"abstain"}:
            raise ValueError(f"unknown coverage or context outcome: {ident}")
        if coverage == "complete" and "matches" not in pred:
            raise ValueError(f"completed scan requires explicit matches list: {ident}")
        candidates = pred.get("matches", [])
        if not isinstance(candidates, list):
            raise ValueError("matches must be a list")
        if coverage not in {"complete", "partial"} and candidates:
            raise ValueError("unassessed targets cannot contribute numerical detections")
        mapped = (
            validate_submission(spec, case, pred, evidence or bundle)
            if spec["purpose"] == "heldout"
            else None
        )
        for name in RESOURCES:
            value = pred.get(name)
            if value is not None:
                if not finite(value) or value < 0:
                    raise ValueError(f"invalid resource measurement: {name}")
                resources[name].append(value)
        target = case.get("target")
        group = case["group_id"]
        detected = replayed = False
        local_extras = 0
        for hit in candidates:
            if set(hit) - set(IDENTITY) - {"candidate_id", "replay", "replay_receipt"}:
                raise ValueError("unexpected candidate fields; submit native evidence")
            check_target(hit)
            if (
                not target
                or any(hit[k] != target[k] for k in IDENTITY)
                or (mapped is not None and hit["candidate_id"] not in mapped)
            ):
                local_extras += 1
                continue
            detected = True
            values = hit.get("replay", [])
            if not isinstance(values, list) or any(not finite(v) for v in values):
                raise ValueError("replay must contain finite native reconstruction values")
            replayed |= len(values) == len(target["reference"]) and all(
                abs(a - b) <= target["atol"]
                for a, b in zip(values, target["reference"], strict=True)
            )
        extras += local_extras
        case_results.append(
            {
                "case_id": ident,
                "group_id": group,
                "submitted": bool(pred),
                "reference": case["numeric"],
                "coverage": coverage,
                "candidate_hit": detected,
                "replay_hit": replayed,
                "unexpected_candidates": local_extras,
                "context": context,
            }
        )
        coverage_cross[(case["coverage"], coverage)] += 1
        if case["numeric"] == "match":
            metrics["candidate_sensitivity"][group].append(detected)
            metrics["replay_sensitivity"][group].append(replayed)
        if case["numeric"] == "no_match":
            # Include every observed alert. Only a complete run can establish an alert-free case.
            if candidates or coverage == "complete":
                metrics["negative_false_alert"][group].append(bool(candidates))
            else:
                partial_negatives += 1
                unresolved_negative_groups.add(group)
        metrics["coverage_accuracy"][group].append(coverage == case["coverage"])
        metrics["context_accuracy"][group].append(context == case["context"])
        cross[(case["context"], context)] += 1
        abstentions += int(context == "abstain")
        benign_concerns += int(case["context"] not in CONCERN and context in CONCERN)
    n_neg = sum(c["numeric"] == "no_match" for c in enrolled.values())
    alerts = sum(sum(v) for v in metrics["negative_false_alert"].values())
    return {
        "purpose": spec["purpose"],
        "protocol": spec["protocol"],
        "cases": case_results,
        "enrolled_negatives": n_neg,
        "negative_alert_rate_bounds": (
            [alerts / n_neg, (alerts + partial_negatives) / n_neg] if n_neg else None
        ),
        "coverage_confusion": [
            {"reference": a, "prediction": b, "n": n}
            for (a, b), n in sorted(coverage_cross.items())
        ],
        "key_sha256": digest(key),
        "enrolled": len(enrolled),
        "groups": len({c["group_id"] for c in enrolled.values()}),
        "missing_predictions": missed,
        "missing_numerical_predictions": missing_numeric,
        "context_abstentions": abstentions,
        "unresolved_negatives": partial_negatives,
        "unexpected_candidates": extras,
        "unsupported_concern_on_benign_case": benign_concerns,
        "context_confusion": [
            {"reference": a, "prediction": b, "n": n} for (a, b), n in sorted(cross.items())
        ],
        **{
            name: metric(
                rows,
                event="any" if name == "negative_false_alert" else "all",
                incomplete_groups=(
                    unresolved_negative_groups if name == "negative_false_alert" else None
                ),
            )
            for name, rows in metrics.items()
        },
        "resources": {
            k: {
                "reported": len(v),
                ("max" if k in {"peak_rss_bytes", "index_bytes"} else "sum"): (
                    max(v) if k in {"peak_rss_bytes", "index_bytes"} else sum(v)
                )
                if v
                else None,
            }
            for k, v in resources.items()
        },
    }
