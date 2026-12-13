"""Run one frozen source collection through a separately installed rngdetect CLI."""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from research_project.medical_review.records import content_hash, write_json
from research_project.transparency import file_sha256

PINNED_COMMIT = "2c1b4ec4d4515b497adb8ceb5ad062de21d21d80"
# Upstream tool-stamp/1 algorithm applied to the 67 .py files in this commit.
PINNED_CODE_SHA256 = "90ef533bef8616025b7f28c28f7a62b89ece46fe79c2d863c4584f05a950adf6"
PINNED_VERSION = "0.2.0"

# Limits in the pinned config.py, screen.py, sources/tabular.py and sources/archive.py.
READER_LIMITS = {
    "tabular_rows": 100_000,
    "tabular_row_sequences_per_file": 2_000,
    "minimum_sequence_length": 8,
    "tabular_selection": "Nonfinite cells are removed. Constant and monotone sequences and "
    "columns with fewer than half numeric nonempty cells are skipped.",
    "raster_pixels": 50_000_000,
    "mat_elements_per_variable": 50_000_000,
    "archive_depth": 2,
    "archive_members": 5_000,
    "archive_member_bytes": 512 << 20,
    "archive_total_bytes": 2 << 30,
    "upstream_file_timeout_seconds": 600,
}
_OPAQUE_TABLES = {
    ".xlsx",
    ".xlsm",
    ".xlsb",
    ".xls",
    ".rds",
    ".rdata",
    ".rda",
    ".sav",
    ".zsav",
    ".por",
    ".dta",
    ".sas7bdat",
    ".xpt",
    ".mat",
}
_ARCHIVES = {".zip", ".rar", ".7z", ".tar", ".tgz", ".gz"}
_TEXT_ROW_AUDIT_CHARS = 16 * 1024**2
# TextIO's universal newline decoding has already converted CRLF and CR to LF.
_LINE_END = re.compile(r"[\n\v\f\x1c-\x1e\x85\u2028\u2029]")

# Inspect the selected environment before importing the detector. PEP 610 identifies
# ordinary VCS installs. For a local checkout verify that git actually tracks the package.
_PROBE = """
import importlib.metadata as md, importlib.util, json, subprocess, sys
from pathlib import Path
dist = md.distribution("rngdetect")
pkg = Path(importlib.util.find_spec("rngdetect").origin).resolve().parent
direct = json.loads(dist.read_text("direct_url.json") or "{}")
commit = direct.get("vcs_info", {}).get("commit_id")
if not commit and subprocess.run(["git", "-C", str(pkg), "ls-files", "--error-unmatch",
                                  "--", "__init__.py"], capture_output=True).returncode == 0:
    git_args = ["git", "-C", str(pkg), "rev-parse", "HEAD"]
    commit = subprocess.check_output(git_args, text=True).strip()
print(json.dumps(dict(package=str(pkg), version=dist.version, commit=commit,
                      dependencies={d.metadata["Name"]: d.version for d in md.distributions()},
                      python_version=sys.version)))
"""


def _detector(python: Path) -> dict:
    probe = subprocess.run(
        [str(python), "-I", "-c", _PROBE], capture_output=True, text=True, timeout=45
    )
    if probe.returncode:
        raise ValueError(f"Detector environment inspection failed: {probe.stderr.strip()}")
    info = json.loads(probe.stdout)
    if info["version"] != PINNED_VERSION or info["commit"] != PINNED_COMMIT:
        raise ValueError("Installed rngdetect version or commit differs from the qualified pin")
    info["code_sha256"] = _package_digest(Path(info["package"]))
    if info["code_sha256"] != PINNED_CODE_SHA256:
        raise ValueError("Installed rngdetect source differs from the pinned source digest")
    info["python"] = str(python)
    return info


def _package_digest(package: Path) -> str:
    digest = hashlib.sha256()
    for source in sorted(package.rglob("*.py")):
        if "__pycache__" not in source.parts:
            digest.update(str(source.relative_to(package)).encode() + b"\0" + source.read_bytes())
    return digest.hexdigest()


def _file_stamp(path: Path) -> tuple[int, int, int]:
    stat = path.stat()
    return stat.st_ino, stat.st_size, stat.st_ctime_ns


def _index(index: Path, stamps: dict | None = None) -> dict:
    meta_file = index / "meta.json"
    if stamps is not None:
        stamps[meta_file] = _file_stamp(meta_file)
    meta = json.loads(meta_file.read_bytes())
    rows = meta["streams"]
    specs = {}
    for expected, row in enumerate(rows):
        if row["id"] != expected or type(row["seed"]) is not int:
            raise ValueError("Invalid reference stream ID or seed")
        specs.setdefault(row["spec"], []).append(row["seed"])
    if not isinstance(rows, list) or not rows or meta["n_streams"] != len(rows):
        raise ValueError("No reference streams or inconsistent stream count")
    if any(len(seeds) != len(set(seeds)) for seeds in specs.values()):
        raise ValueError("Duplicate seed and stream specification")
    if not 4 <= meta["fp_length"] <= meta["raw_length"]:
        raise ValueError("Invalid fingerprint or raw stream length")
    arrays = {"streams.npy": ((len(rows), meta["raw_length"]), "float64")}
    shard_specs = []
    n_fingerprints = 0
    for shard in meta["shards"]:
        name, n = shard["name"], shard["n"]
        if not re.fullmatch(r"shard[0-9]+", name) or type(n) is not int or n < 0:
            raise ValueError("Invalid fingerprint shard descriptor")
        shard_specs.append(shard["spec"])
        n_fingerprints += n
        for kind, dtype in (("keys", "int64"), ("ids", "int32"), ("pos", "int32")):
            key = f"{name}_{kind}.npy"
            if key in arrays:
                raise ValueError(f"Duplicate index shard {name}")
            arrays[key] = ((n,), dtype)
    if sorted(specs) != sorted(shard_specs) or n_fingerprints != meta["n_fingerprints"]:
        raise ValueError("Fingerprint coverage disagrees with stream metadata")
    if not n_fingerprints:
        raise ValueError("Index contains zero fingerprints")
    hashes = {"meta.json": file_sha256(meta_file)}
    for name, (shape, dtype) in arrays.items():
        path = index / name
        if stamps is not None:
            stamps[path] = _file_stamp(path)
        arr = np.load(path, mmap_mode="r", allow_pickle=False)
        if arr.shape != shape or arr.dtype != dtype:
            raise ValueError(f"Invalid array shape or dtype in {name}")
        hashes[name] = file_sha256(path)
    return {
        "path": str(index),
        "sha256": content_hash(hashes),
        "files_sha256": hashes,
        "raw_length": meta["raw_length"],
        "fingerprint_length": meta["fp_length"],
        "stream_seeds": specs,
        "n_fingerprints": n_fingerprints,
    }


def _sources(manifest: dict, base: Path) -> list[dict]:
    items = manifest.get("sources") if isinstance(manifest, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError("Expected a nonempty sources list")
    sources = []
    ids, paths = set(), set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Expected a source object")
        for key in ("id", "article_id", "version"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"Source requires a nonempty {key}")
        location = item.get("path")
        if location is not None and (not isinstance(location, str) or not location.strip()):
            raise ValueError("Source path must be a filename or null")
        path = (base / Path(location).expanduser()).resolve() if location is not None else None
        if item["id"] in ids or (path and path in paths):
            raise ValueError("Duplicate source ID or resolved path in collection")
        ids.add(item["id"])
        paths.add(path)
        digest = item.get("sha256")
        if digest is not None and (
            not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(f"Invalid source SHA-256 for {item['id']}")
        row = {key: item[key] for key in ("id", "article_id", "version")}
        row.update(
            path=str(path) if path else None,
            sha256=digest,
            locator=item.get("locator"),
            status="pending",
            error=None,
        )
        try:
            if path is None or not path.is_file():
                row.update(status="missing", error="Source file unavailable")
            elif digest is None:
                raise ValueError(f"Available source requires SHA-256: {item['id']}")
            elif file_sha256(path) != digest:
                row.update(status="hash_mismatch", error="Source differs from declared SHA-256")
        except OSError as exc:
            row.update(status="error", error=str(exc))
        sources.append(row)
    return sources


def _table_row_coverage(path: Path, result: dict) -> dict | None:
    """Check the physical lines the text reader slices before parsing numeric cells."""
    if path.suffix.lower() in _OPAQUE_TABLES or (
        path.suffix.lower() in _ARCHIVES and "tabular" in result.get("source_kinds", [])
    ):
        return {
            "status": "unknown",
            "reason": "Row counts per table were not independently inventoried",
        }
    if path.suffix.lower() not in {".csv", ".tsv", ".txt"}:
        return None
    with path.open("rb") as binary:
        head = binary.read(4096)
    if head[:2] in {b"\xff\xfe", b"\xfe\xff"}:
        encoding = "utf-16"
    elif (
        b"\x00" in head
        or head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<")
        or head.startswith(b"PK\x03\x04")
    ):
        return {
            "status": "unknown",
            "reason": "Delimited source may select a non-text reader or encoding",
        }
    else:
        encoding = "utf-8-sig"
    cap = READER_LIMITS["tabular_rows"]
    count = characters = 0
    final_fragment = False
    try:
        with path.open(encoding=encoding, newline=None) as text:
            while chunk := text.read(65536):
                count += len(_LINE_END.findall(chunk))
                final_fragment = _LINE_END.fullmatch(chunk[-1]) is None
                if count + int(final_fragment) > cap:
                    return {"status": "truncated", "minimum_physical_lines": cap + 1}
                characters += len(chunk)
                if characters >= _TEXT_ROW_AUDIT_CHARS and text.read(1):
                    return {
                        "status": "unknown",
                        "reason": "Bounded line inventory ended before EOF",
                    }
    except UnicodeError:
        return {"status": "unknown", "reason": "Delimited text encoding was not established"}
    return {"status": "within_limit", "physical_lines": count + int(final_fragment)}


def _read_result(native: Path, path: Path, result: dict, source: dict) -> tuple[list, str]:
    source.update(native_output=f"{native.name}/{path.name}", native_sha256=file_sha256(path))
    if file_sha256(Path(source["path"])) != source["sha256"]:
        raise ValueError(f"Source changed during scan: {source['id']}")
    stamp = result["provenance"]["tool"]
    if stamp["version"] != PINNED_VERSION or stamp["code_sha256"] != PINNED_CODE_SHA256:
        raise ValueError("Native result lacks matching pinned detector provenance")
    options = result["options"]
    if type(options["gpu"]) is not bool or not isinstance(options["matchers"], list):
        raise ValueError("Invalid actual backend or matcher coverage")
    backend = "cuda" if options["gpu"] else "cpu"
    n = result["n_sequences"]
    if n is not None and (type(n) is not int or n < 0):
        raise ValueError("Invalid native sequence count")
    omissions = {
        k: result[k]
        for k in ("rows_skipped", "archive_members_skipped", "images_skipped")
        if result.get(k)
    }
    if (result.get("inventory") or {}).get("error"):
        omissions["inventory_error"] = result["inventory"]["error"]
    row_coverage = _table_row_coverage(Path(source["path"]), result)
    if row_coverage is not None:
        source["tabular_row_coverage"] = row_coverage
        if row_coverage["status"] != "within_limit":
            omissions["tabular_row_coverage"] = row_coverage
    error = result["error"]
    status = "screened"
    if error:
        status = "partial" if result.get("hits") or result.get("hits_below_margin") else "error"
    elif not n:
        status = "no_sequences"
    elif omissions:
        status = "partial"
    source.update(n_sequences=n, status=status, error=error, omissions=omissions, options=options)
    candidates = []
    repeated = {}
    for field, margin_status in (("hits", "retained"), ("hits_below_margin", "below_margin")):
        hits = result[field] if field == "hits" else result.get(field, [])
        if not isinstance(hits, list):
            raise ValueError(f"Invalid native {field} list")
        for hit in hits:
            if not isinstance(hit, dict) or not {"generator", "seed", "offset", "n"} <= hit.keys():
                raise ValueError("Invalid native hit")
            fingerprint = content_hash([source["id"], source["sha256"], hit])
            repeated[fingerprint] = repeated.get(fingerprint, 0) + 1
            candidates.append(
                {
                    "candidate_id": f"{fingerprint}-{repeated[fingerprint]}",
                    "source_id": source["id"],
                    "source_sha256": source["sha256"],
                    "margin_status": margin_status,
                    "hit": hit,
                }
            )
    return candidates, backend


def _collect(report: dict, native: Path, eligible: list[dict]) -> None:
    by_path = {row["path"]: row for row in eligible}
    seen = set()
    backends = set()
    margin_path = native / "margin.json"
    for path in sorted(native.glob("*.json")):
        if path == margin_path:
            continue
        row = json.loads(path.read_bytes())
        json.dumps(row, allow_nan=False)
        key = row["file"]
        if key in seen or key not in by_path:
            raise ValueError(f"Unexpected or duplicate native source {key}")
        seen.add(key)
        hits, backend = _read_result(native, path, row, by_path[key])
        backends.add(backend)
        report["candidates"].extend(hits)
    report["search"]["actual_backends"] = sorted(backends)
    for key in by_path.keys() - seen:
        by_path[key].update(status="error", error="Native result missing")
    margin = json.loads(margin_path.read_bytes())
    json.dumps(margin, allow_nan=False)
    report["search"]["margin_sha256"] = file_sha256(margin_path)
    report["search"]["margin"] = margin
    n = sum(row.get("n_sequences") or 0 for row in eligible)
    kept = sum(h["margin_status"] == "retained" for h in report["candidates"])
    threshold = 10 + math.log2(max(1, n))
    for candidate in report["candidates"]:
        hit = candidate["hit"]
        bits = hit["excess_bits"]
        cutoff = threshold + (1 if (hit.get("extra") or {}).get("native_tier") else 0)
        if not math.isfinite(bits) or (bits >= cutoff) != (
            candidate["margin_status"] == "retained"
        ):
            raise ValueError("Native candidate does not meet its reported margin classification")
    if (
        seen != by_path.keys()
        or margin["mode"] != "auto"
        or margin["n_files"] != len(seen)
        or margin["n_sequences_total"] != n
        or abs(margin["bits"] - (10 + math.log2(max(1, n)))) > 0.00051
        or not math.isfinite(margin["bits"])
        or margin["files_with_unknown_count"] != sum(s.get("n_sequences") is None for s in eligible)
        or margin["hits_kept"] != kept
        or margin["hits_below_margin"] != len(report["candidates"]) - kept
    ):
        raise ValueError("Native family margin does not reconcile to the submitted collection")


def _precision_inventories(report: dict, native: Path, python: Path) -> None:
    matched = {row["source_id"] for row in report["candidates"]}
    for source in report["sources"]:
        if source["id"] not in matched:
            continue
        path = native / (Path(source["native_output"]).stem + ".precision.txt")
        with path.open("xb") as log:
            try:
                proc = subprocess.run(
                    [str(python), "-I", "-m", "rngdetect.cli", "extract", source["path"]],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=600,
                    cwd=native.parent,
                )
                code = proc.returncode
            except subprocess.TimeoutExpired:
                code = None
        source["precision_inventory"] = f"{native.name}/{path.name}"
        source["precision_sha256"] = file_sha256(path)
        source["precision_exit_code"] = code
        if code != 0:
            source["status"] = "partial"
            source["error"] = "Upstream extraction-precision inventory unavailable"


def _screen_args(python: Path, index: Path, eligible: list, native: Path, gpu: bool) -> list[str]:
    args = [
        str(python),
        "-I",
        "-m",
        "rngdetect.cli",
        "screen",
        *(s["path"] for s in eligible),
        "--out",
        str(native.absolute()),
        "--index",
        str(index),
        "--margin-bits",
        "auto",
        "--jobs",
        "1",
    ]
    if gpu:
        args.append("--gpu")
    return args


def screen(
    manifest_path: Path,
    run_dir: Path,
    detector_python: Path,
    index: Path,
    gpu: bool = False,
) -> Path:
    """Screen one collection privately and return the receipt, including blocked runs."""
    started = time.monotonic()
    raw = manifest_path.read_bytes()
    sources = _sources(json.loads(raw), manifest_path.resolve().parent)
    eligible = [s for s in sources if s["status"] == "pending"]
    run_dir = run_dir.absolute()
    run_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {
        "schema_version": 1,
        "status": "blocked",
        "sources": sources,
        "manifest_path": str(manifest_path.resolve()),
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "candidates": [],
        "errors": [],
        "started_at": datetime.now(UTC).isoformat(),
        "detector": None,
        "index": None,
        "search": {
            "requested_backend": "cuda" if gpu else "cpu",
            "actual_backends": [],
            "reader_limits": READER_LIMITS.copy(),
            "margin_policy": "auto",
            "deep": False,
            "margin": None,
            "scope": "Eligible extracted sequences in the declared files, using the "
            "installed index and default backend-specific matcher limits.",
        },
    }
    native = run_dir / "native"
    try:
        if not eligible:
            raise ValueError("No available source matches its declared hash")
        # Resolving the interpreter symlink can leave its selected virtual environment.
        python = detector_python.expanduser().absolute()
        index = index.expanduser().resolve()
        report["detector"] = _detector(python)
        stamps = {}
        report["index"] = _index(index, stamps)
        args = _screen_args(python, index, eligible, native, gpu)
        report["search"]["command"] = args
        with (run_dir / "detector.log").open("xb") as log:
            result = subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, cwd=run_dir)
        report["search"]["exit_code"] = result.returncode
        if result.returncode:
            raise ValueError(f"Detector exited {result.returncode}; see detector.log")
        _collect(report, native, eligible)
        _precision_inventories(report, native, python)
        if any(_file_stamp(path) != stamp for path, stamp in stamps.items()):
            raise ValueError("Reference index changed during screening")
        statuses = {s["status"] for s in sources}
        requested = report["search"]["requested_backend"]
        fulfilled = report["search"]["actual_backends"] == [requested]
        if not fulfilled:
            report["errors"].append(f"Requested {requested} backend differs from observed backend")
        report["status"] = "completed" if statuses == {"screened"} and fulfilled else "partial"
    except (OSError, ValueError, KeyError, TypeError, EOFError, subprocess.SubprocessError) as exc:
        report["errors"].append(str(exc))
        report["candidates"] = []
        for source in eligible:
            if source["status"] not in {"pending", "error"}:
                source.update(status="indeterminate", error="Run evidence failed verification")
    for source in sources:
        if source["status"] == "pending":
            source.update(status="unrun", error="See run errors")
    report["runtime_seconds"] = round(time.monotonic() - started, 4)
    path = run_dir / "screen.json"
    write_json(path, report)
    return path


def validate_screen(screen_path: Path, *, recheck_environment: bool = True) -> dict:
    """Recheck receipt and local evidence without invoking the recorded detector command."""
    report = json.loads(screen_path.read_bytes())
    if report.get("schema_version") != 1 or report.get("status") not in {
        "completed",
        "partial",
        "blocked",
    }:
        raise ValueError("Unknown screen schema or status")
    if report["search"].get("reader_limits") != READER_LIMITS:
        raise ValueError("Missing or changed pinned reader limits")
    manifest = Path(report["manifest_path"])
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != report["manifest_sha256"]:
        raise ValueError("Source manifest changed")
    rows = _sources(json.loads(raw), manifest.parent)
    if len(rows) != len(report["sources"]):
        raise ValueError("Source inventory differs from the manifest")
    for actual, recorded in zip(rows, report["sources"], strict=True):
        for field in ("id", "article_id", "version", "sha256", "path", "locator"):
            if actual[field] != recorded[field]:
                raise ValueError("Source binding differs from the manifest")
        if actual["status"] != "pending" and actual["status"] != recorded["status"]:
            raise ValueError("Source coverage changed")
    index = report["index"]
    if index is not None and (
        content_hash(index["files_sha256"]) != index["sha256"]
        or (recheck_environment and _index(Path(index["path"])) != index)
    ):
        raise ValueError("Reference index contents differ from the receipt")
    detector = report["detector"]
    if detector is not None and (
        detector["version"] != PINNED_VERSION
        or detector["commit"] != PINNED_COMMIT
        or detector["code_sha256"] != PINNED_CODE_SHA256
        or (
            recheck_environment and _package_digest(Path(detector["package"])) != PINNED_CODE_SHA256
        )
    ):
        raise ValueError("Detector source identity differs from the pin")
    if report["status"] == "blocked":
        if not report["errors"] or report["candidates"]:
            raise ValueError("Blocked runs require a recorded error and no normalized candidates")
        for source in report["sources"]:
            if source["status"] not in {
                "missing",
                "hash_mismatch",
                "indeterminate",
                "error",
                "unrun",
            }:
                raise ValueError("A blocked run cannot report a completed source screen")
            if "native_output" in source:
                output = screen_path.parent / source["native_output"]
                if output.resolve().parent != (screen_path.parent / "native").resolve():
                    raise ValueError("Unexpected path to native results")
                if file_sha256(output) != source["native_sha256"]:
                    raise ValueError("Native output changed since the blocked run")
        return report
    if index is None or detector is None:
        raise ValueError("Executed screen requires index and detector identity")
    eligible = [row for row in rows if row["status"] == "pending"]
    expected = {"sources": rows, "search": {}, "candidates": []}
    native = screen_path.parent / "native"
    _collect(expected, native, eligible)
    for field in ("margin", "margin_sha256", "actual_backends"):
        if report["search"][field] != expected["search"][field]:
            raise ValueError(f"Native search evidence differs: {field}")
    if expected["candidates"] != report["candidates"]:
        raise ValueError("Candidate list differs from native results")
    search = report["search"]
    requested = search["requested_backend"]
    if requested not in {"cpu", "cuda"} or search["exit_code"] != 0:
        raise ValueError("Unknown backend or unsuccessful detector invocation")
    if search["deep"] is not False or search["margin_policy"] != "auto":
        raise ValueError("Unsupported search policy")
    command = _screen_args(
        Path(detector["python"]), Path(index["path"]), eligible, native, requested == "cuda"
    )
    if command != search["command"]:
        raise ValueError("Declared command differs from the frozen family and index")
    matched = {item["source_id"] for item in expected["candidates"]}
    for row, recorded in zip(rows, report["sources"], strict=True):
        if row["id"] in matched:
            path = native / (Path(row["native_output"]).stem + ".precision.txt")
            code = recorded["precision_exit_code"]
            if code is None or code != 0:
                row.update(
                    status="partial", error="Upstream extraction-precision inventory unavailable"
                )
            row.update(
                precision_inventory=f"native/{path.name}",
                precision_sha256=file_sha256(path),
                precision_exit_code=code,
            )
        if row != recorded:
            raise ValueError(f"Source coverage or native artifact differs for {row['id']}")
    complete = all(row["status"] == "screened" for row in rows) and (
        search["actual_backends"] == [requested]
    )
    errors = (
        []
        if search["actual_backends"] == [requested]
        else [f"Requested {requested} backend differs from observed backend"]
    )
    if report["errors"] != errors:
        raise ValueError("Run errors differ from observed backend and source coverage")
    if report["status"] != ("completed" if complete else "partial"):
        raise ValueError("Run status conflicts with source coverage or actual backend")
    return report
