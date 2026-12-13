"""Independent native-stream replay against an independently checked source location."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import random
import re
import shutil
import struct
import subprocess
from decimal import Decimal, localcontext
from itertools import groupby
from pathlib import Path

import numpy as np
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import StreamObject

from research_project.integrity_records import (
    checked_file,
    file_ref,
    load_reference,
    now,
    required_text,
    write_record,
)
from research_project.integrity_screen import validate_screen
from research_project.medical_review.records import read_json
from research_project.run_manifest import sha256_file

VERIFIED = {"verified_exact", "verified_at_reported_precision", "verified_machine_precision"}
PDF_PROJECTION = "mupdf_page_binary32"
R_REPLAY = """
args <- commandArgs(TRUE)
RNGkind("Mersenne-Twister", "Inversion")
set.seed(as.integer(args[1]))
if (args[4] == "odd") invisible(runif(1))
draws <- if (args[2] == "normal") rnorm(as.integer(args[3])) else runif(as.integer(args[3]))
cat(R.version.string, "\\n", sep="")
cat(sprintf("%.17g", draws), sep="\\n")
"""


class UnsupportedReplay(ValueError):
    """An unsupported generator, mapping, or matching model remains unresolved."""


def native_draws(name: str, seed: int, size: int) -> tuple[list[float], str]:
    """Ask public native APIs for draws. Never read the detector's stream index."""
    generator, family, *variants = name.split(":")
    alignment = "odd" if "odd" in variants else "even"
    if family not in {"uniform", "normal"} or any(
        v not in {"even", "odd", "w1", "normalvariate"} for v in variants
    ):
        raise UnsupportedReplay(f"No independent replay for {name}")
    if size < 1 or size > 10_000_000:
        raise UnsupportedReplay("Requested stream length is outside local replay coverage")
    if generator == "r_mt":
        binary = shutil.which("Rscript")
        if not binary or "w1" in variants:
            raise UnsupportedReplay(f"Native R replay unavailable for {name}")
        result = subprocess.run(
            [binary, "--vanilla", "-e", R_REPLAY, str(seed), family, str(size), alignment],
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        )
        runtime, *lines = result.stdout.splitlines()
        return [float(line) for line in lines], runtime
    if generator == "python_random":
        stream = random.Random(seed)
        if "w1" in variants:
            stream.getrandbits(32)
        if alignment == "odd":
            stream.random()
        if family == "uniform":
            values = [stream.random() for _ in range(size)]
        else:
            normal = stream.normalvariate if "normalvariate" in variants else stream.gauss
            values = [normal(0.0, 1.0) for _ in range(size)]
        return values, f"Python {platform.python_version()}"
    if generator == "numpy_legacy":
        stream = np.random.RandomState(seed)
        if "w1" in variants:
            stream.randint(2**16)
        if alignment == "odd":
            stream.random_sample()
    elif generator in {"numpy_mt19937", "numpy_pcg64"} and not variants:
        bitgen = np.random.MT19937 if generator == "numpy_mt19937" else np.random.PCG64
        stream = np.random.Generator(bitgen(seed))
    else:
        raise UnsupportedReplay(f"Native recipe unavailable for {name}")
    draws = stream.random(size) if family == "uniform" else stream.standard_normal(size)
    return draws.tolist(), f"NumPy {np.__version__} / Python {platform.python_version()}"


def csv_hit_cells(source: Path, hit: dict) -> tuple[str, list[float]]:
    """Independently map finite-sequence indices to the original header and physical cells."""
    if source.suffix.lower() not in {".csv", ".tsv"} or hit["axis"] != "column":
        raise ValueError("Direct cell replay requires a delimited source column")
    values = []
    with source.open(encoding="utf-8-sig", newline="") as inp:
        reader = csv.reader(inp, delimiter="\t" if source.suffix.lower() == ".tsv" else ",")
        headers = next(reader, [])
        header = hit["family"]
        if headers.count(header) != 1:
            raise ValueError("Native column label is absent or ambiguous in the original header")
        col = headers.index(header)
        for rownum, row in enumerate(reader, 2):
            token = row[col].strip() if col < len(row) else ""
            if token.upper() in {"", "NA", "N/A", "NAN", "NULL"}:
                continue
            try:
                val = float(token)
            except ValueError as exc:
                raise ValueError(
                    "Cannot unambiguously map source column to numerical rows"
                ) from exc
            if math.isfinite(val):
                values.append((rownum, val))
    if hit["kind"] == "sorted":
        indices = hit["member_indices"]
    else:
        indices = range(hit["obs_start"], hit["obs_end"])
    if (
        len(indices) != hit["n"]
        or len(set(indices)) != len(indices)
        or any(type(i) is not int or i < 0 or i >= len(values) for i in indices)
    ):
        raise ValueError("Matched sequence indices do not identify the source cells")
    selected = [values[i] for i in sorted(indices)]
    column = ""
    number = col + 1
    while number:
        number, digit = divmod(number - 1, 26)
        column = chr(ord("A") + digit) + column
    ranges = []
    for _, cells in groupby(enumerate(selected), key=lambda item: item[1][0] - item[0]):
        rows = [cell[1][0] for cell in cells]
        label = f"{column}{rows[0]}"
        if len(rows) > 1:
            label += f":{column}{rows[-1]}"
        ranges.append(label)
    return f"{source.name}!{','.join(ranges)}", [v for _, v in selected]


def _original_values(
    source: Path, review: dict, review_path: Path, hit: dict
) -> tuple[str, list[float] | list[Decimal]]:
    if source.suffix.lower() in {".csv", ".tsv"} and hit["axis"] == "column":
        location, values = csv_hit_cells(source, hit)
        if review["locator"] not in {location, location.split("!", 1)[1]}:
            raise ValueError(f"Reviewed locator differs from native source cells: {location}")
        if review.get("csv_column", hit["family"]) != hit["family"]:
            raise ValueError("Selected column differs from native source column")
        if "first_data_row" in review:
            start = int(re.match(r"[A-Z]+([0-9]+)", location.split("!", 1)[1])[1]) - 1
            if review["first_data_row"] != start:
                raise ValueError("Reviewed first_data_row differs from matched original rows")
        return location, values
    if "source_projection" in review:
        ref = review["transcription"]
        raw = (review_path.parent / ref["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("Independent transcription hash differs")
        record = json.loads(raw, parse_float=Decimal)
    else:
        _, record = load_reference(review["transcription"], review_path.parent)
    if "source_projection" in record or "source_projection" in review:
        if record.get("source_projection") != PDF_PROJECTION or "source_projection" not in review:
            raise ValueError("Review and original transcription must both specify the projection")
        if record.get("coordinate_layer") != "original_pdf_operators":
            raise ValueError("PDF projection requires original PDF operator coordinates")
    for key in ("source_sha256", "candidate_id", "locator", "units"):
        if record.get(key) != review[key]:
            raise ValueError(f"Independent transcription differs on {key}")
    target = {k: hit.get(k) for k in ("locator", "axis", "family", "obs_start", "obs_end")}
    if record.get("native_target") != target:
        raise ValueError(
            "Transcription must identify the reviewed native panel, series, axis and block"
        )
    required_text(record, "extraction_method")
    required_text(record, "reviewer")
    data = record["values"]
    if not isinstance(data, list) or len(data) != hit["n"]:
        raise ValueError("Independent source row count differs from the candidate")
    if "source_projection" in review:
        if any(type(x) not in (int, Decimal) or not Decimal(x).is_finite() for x in data):
            raise ValueError("Nonfinite or nonnumeric transcribed PDF coordinate")
        return review["locator"], [Decimal(x) for x in data]
    try:
        values = [float(x) for x in data]
    except OverflowError as exc:
        raise ValueError("Source observation outside finite coordinate range") from exc
    if not all(map(math.isfinite, values)):
        raise ValueError("Nonfinite source observation")
    return review["locator"], values


def _check_pdf_projection(source: Path, review: dict, hit: dict) -> None:
    if review["source_projection"] != PDF_PROJECTION:
        raise ValueError("Unknown source projection")
    if (
        source.suffix.lower() != ".pdf"
        or hit.get("source_kind") != "pdf_vector"
        or hit.get("file") != str(source)
        or hit.get("axis") not in {"x", "y"}
        or hit.get("kind") != "ordered"
        or hit.get("n_clipped", 0)
        or review["units"] != "source_coordinates"
    ):
        raise ValueError("PDF projection requires an unclipped, ordered PDF vector coordinate axis")
    start, end = hit.get("obs_start"), hit.get("obs_end")
    page_match = re.fullmatch(r"page ([1-9][0-9]*)", hit.get("locator") or "")
    if (
        not page_match
        or not hit.get("family")
        or type(start) is not int
        or type(end) is not int
        or start < 0
        or end - start != hit["n"]
    ):
        raise ValueError("PDF projection requires a located series and a contiguous drawing order")
    decimals = review.get("decimals")
    if type(decimals) is not int or not 0 <= decimals <= 17:
        raise ValueError("PDF projection requires documented original decimal precision")


def _pdf_number(token: bytes) -> Decimal:
    if len(token) > 40 or not re.fullmatch(rb"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", token):
        raise UnsupportedReplay("PDF operator readback requires plain decimal operands")
    return Decimal(token.decode("ascii"))


def _pdf_rectangles(source: Path, hit: dict) -> list[dict]:
    """Read one homogeneous series from original decimal operands in a single content stream."""
    pageno = int(hit["locator"].split()[1])
    if hit.get("scope") != "family" or hit["family"] != f"p{pageno}-fam0":
        raise UnsupportedReplay("PDF operator readback requires the sole marker family on the page")
    with source.open("rb") as inp:
        if inp.read(5) != b"%PDF-":
            raise ValueError("PDF projection requires original PDF bytes")
        inp.seek(0)
        try:
            pdf = PdfReader(inp, strict=True)
            if pageno > len(pdf.pages):
                raise UnsupportedReplay("PDF operator readback cannot locate the selected page")
            page = pdf.pages[pageno - 1]
            box = list(page.mediabox)
            if (
                box[:2] != [0, 0]
                or list(page.cropbox) != box
                or any(not isinstance(v, int) for v in [*box[2:], *page.cropbox[2:]])
                or not all(0 < v <= 10**7 for v in box[2:])
                or not isinstance(page.get("/Rotate", 0), int)
                or page.get("/Rotate", 0) != 0
                or not isinstance(page.get("/UserUnit", 1), int)
                or page.get("/UserUnit", 1) != 1
                or page.get("/Annots")
                or page.get("/Group")
            ):
                raise UnsupportedReplay(
                    "PDF operator readback requires an unrotated, uncropped, unit-scale page"
                )
            content = page.get("/Contents")
            if content is None or not isinstance(content.get_object(), StreamObject):
                raise UnsupportedReplay("PDF operator readback requires one page content stream")
            stream = content.get_object()
            if "/F" in stream:
                raise UnsupportedReplay("PDF operator readback requires embedded page content")
            raw = stream.get_data()
        except UnsupportedReplay:
            raise
        except (PyPdfError, IndexError, KeyError, TypeError, ValueError) as exc:
            raise UnsupportedReplay(
                "PDF operator readback could not decode the original page"
            ) from exc

    # Parse the entire stream before selecting the native observation range. Anything outside
    # this grammar (including text, CTMs, clipping, XObjects or a second style) is unsupported.
    if len(raw) > 4_000_000:
        raise UnsupportedReplay("PDF operator readback exceeds the supported stream size")
    raw = re.sub(rb"%[^\r\n]*", b" ", raw)
    tokens = re.split(rb"[\x00\t\n\f\r ]+", raw.strip(b"\x00\t\n\f\r "))
    if tokens[0] == b"q" and tokens[-1] == b"Q":
        tokens = tokens[1:-1]
    for operands, op in ((1, b"g"), (3, b"rg")):
        if len(tokens) > operands and tokens[operands] == op:
            if any(not 0 <= _pdf_number(t) <= 1 for t in tokens[:operands]):
                raise UnsupportedReplay("PDF operator readback encountered an invalid fill color")
            tokens = tokens[operands + 1 :]
            break
    if not tokens or len(tokens) % 6 or hit["obs_end"] > len(tokens) // 6:
        raise UnsupportedReplay(
            "PDF operator readback cannot establish the rectangle series or range"
        )
    selected = []
    marker_size = None
    with localcontext() as ctx:
        ctx.prec = 128  # exact for bounded plain decimal operands and integer page dimensions
        for i in range(0, len(tokens), 6):
            args = tokens[i : i + 4]
            if tokens[i + 4 : i + 6] != [b"re", b"f"]:
                raise UnsupportedReplay(
                    "PDF operator readback requires individually filled rectangles"
                )
            x, y, w, h = map(_pdf_number, args)
            if (
                w <= 0
                or h <= 0
                or not 0 <= x <= box[2] - w
                or not 0 <= y <= box[3] - h
                or (marker_size is not None and marker_size != (w, h))
            ):
                raise UnsupportedReplay(
                    "PDF operator readback requires one uniform in-page marker size"
                )
            marker_size = (w, h)
            index = i // 6
            if hit["obs_start"] <= index < hit["obs_end"]:
                value = x + w / 2 if hit["axis"] == "x" else Decimal(box[3]) - y - h / 2
                selected.append(
                    dict(
                        drawing_index=index,
                        rectangle_operands=[a.decode("ascii") for a in args],
                        operator_decimal=format(value, "f"),
                    )
                )
    return selected


def _pdf_binding(
    originals: list[Decimal], native: list[float], rectangles: list[dict]
) -> tuple[dict, bool]:
    """Project original page coordinates only for binding to the pinned MuPDF extractor."""
    points = []
    if len(originals) != len(native):
        raise ValueError("PDF projection coordinate counts differ")
    for transcribed, extracted, rectangle in zip(originals, native, rectangles, strict=True):
        operator_value = Decimal(rectangle["operator_decimal"])
        original = float(operator_value)
        if type(extracted) not in (float, int):
            raise ValueError("Nonnumeric native PDF coordinate")
        try:
            extracted = float(extracted)
            projected = struct.unpack("!f", struct.pack("!f", original))[0]
        except (OverflowError, struct.error) as exc:
            raise ValueError("PDF coordinate exceeds the supported numeric range") from exc
        if not math.isfinite(extracted):
            raise ValueError("Nonfinite native PDF coordinate")
        if not math.isfinite(projected) or (original != 0 and projected == 0):
            raise ValueError("Original PDF coordinate overflows or underflows binary32")
        exact_source = transcribed == operator_value
        if exact_source and Decimal(str(original)) != operator_value:
            raise UnsupportedReplay(
                "PDF operator readback precision exceeds binary64 replay capacity"
            )
        points.append(
            {
                **rectangle,
                "transcribed_decimal": str(transcribed),
                "operator_equals_transcription": exact_source,
                "original": original,
                "projected": projected,
                "native": extracted,
                "projected_minus_original": projected - original,
                "native_minus_projected": extracted - projected,
                "exact": struct.pack("!d", projected) == struct.pack("!d", extracted),
            }
        )
    return {
        "source_projection": PDF_PROJECTION,
        "coordinate_layer": "original_pdf_operators",
        "native_layer": "mupdf_page_coordinates",
        "transformation": "Round original page points to IEEE 754 binary32, then widen to binary64",
        "points": points,
    }, all(p["operator_equals_transcription"] and p["exact"] for p in points)


def _compute(screen_path: Path, review_path: Path) -> dict:
    review = read_json(review_path)
    for key in ("reviewer", "candidate_id", "units", "locator", "precision_basis"):
        required_text(review, key)
    screen_path = checked_file(
        {"path": str(screen_path.resolve()), "sha256": review["screen_sha256"]}, Path(".")
    )
    screen = validate_screen(screen_path, recheck_environment=False)
    if screen.get("status") not in {"completed", "partial"}:
        raise ValueError("A blocked screen cannot support a retained numerical candidate")
    matches = [c for c in screen["candidates"] if c["candidate_id"] == review["candidate_id"]]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous candidate in the frozen screen")
    candidate = matches[0]
    rows = [r for r in screen["sources"] if r["id"] == candidate["source_id"]]
    if len(rows) != 1 or not (
        rows[0]["sha256"] == candidate["source_sha256"] == review["source_sha256"]
    ):
        raise ValueError("Source hash differs between review, candidate, and screen")
    source = checked_file(rows[0], screen_path.parent)
    row = rows[0]
    native_path = screen_path.parent / row["native_output"]
    hit = candidate["hit"]
    use_projection = "source_projection" in review
    if use_projection:
        _check_pdf_projection(source, review, hit)
    recipe = {key: hit[key] for key in ("generator", "seed", "offset", "n", "kind", "a", "b")}
    receipt = {
        "schema_version": "integrity_replay_v1",
        "screen": file_ref(screen_path),
        "review": file_ref(review_path),
        "source": file_ref(source),
        "native_result": file_ref(native_path),
        "candidate_id": candidate["candidate_id"],
        "margin_status": candidate["margin_status"],
        "source_id": row["id"],
        "article_id": row.get("article_id"),
        "version": row.get("version"),
        "locator": review["locator"],
        "units": review["units"],
        "reviewer": review["reviewer"],
        "recipe": recipe,
        "excess_bits": hit["excess_bits"],
        "precision_basis": review["precision_basis"],
        "coverage_status": screen["status"],
        "search_margin": screen.get("search", {}).get("margin"),
        "matching_location": {
            k: hit.get(k) for k in ("locator", "axis", "family", "obs_start", "obs_end")
        },
        "comparison": [],
        "replay_code_sha256": sha256_file(Path(__file__)),
    }
    if hit["kind"] not in {"ordered", "sorted"} or hit.get("n_clipped", 0):
        return {
            **receipt,
            "status": "unavailable",
            "reason": "This recipe covers unclipped ordered and sorted affine blocks",
        }
    n, offset = hit["n"], hit["offset"]
    if type(n) is not int or n < 3 or type(offset) is not int or offset < 0:
        raise ValueError("Invalid fitted block")
    indexed = hit["observed"]
    if review["units"] == "data_units":
        intercept, slope = hit.get("loc"), hit.get("scale")
        indexed = hit.get("observed_data_units")
    elif review["units"] in {"original", "source_coordinates"}:
        intercept, slope = hit["a"], hit["b"]
    else:
        raise ValueError("Unknown units for the inspected source")
    if indexed is None or intercept is None or slope is None:
        return {
            **receipt,
            "status": "unavailable",
            "reason": "Missing independently comparable coordinate calibration",
        }
    receipt["locator"], observed = _original_values(source, review, review_path, hit)
    if hit["kind"] == "sorted":
        observed.sort()
    # Differing source values require resolution before interpreting any reconstructed draws.
    if use_projection:
        receipt["reviewer_locator_annotation"] = receipt["locator"]
        receipt["locator"] = (
            f"{source.name}!{hit['locator']}, {hit['family']}, {hit['axis']} centers, "
            f"rectangles {hit['obs_start'] + 1}-{hit['obs_end']}"
        )
        try:
            rectangles = _pdf_rectangles(source, hit)
            receipt["source_binding"], bound = _pdf_binding(observed, indexed, rectangles)
        except UnsupportedReplay as exc:
            return {**receipt, "status": "unavailable", "reason": str(exc)}
        if any(not p["operator_equals_transcription"] for p in receipt["source_binding"]["points"]):
            return {
                **receipt,
                "status": "source_disagrees",
                "reason": "Transcription differs from original PDF rectangle operators",
            }
        observed = [float(row["operator_decimal"]) for row in rectangles]
    else:
        bound = len(indexed) == n and all(
            math.isclose(x, y, rel_tol=0, abs_tol=4 * math.ulp(x))
            for x, y in zip(observed, indexed, strict=True)
        )
    if not bound:
        return {
            **receipt,
            "status": "source_disagrees",
            "reason": (
                "Projected original PDF coordinates differ from native hit"
                if use_projection
                else "Independent observations differ from native hit"
            ),
        }
    if len(set(observed)) < 3 or not math.isfinite(slope) or slope == 0:
        return {
            **receipt,
            "status": "unavailable",
            "reason": "Insufficient variation for an affine reconstruction",
        }
    try:
        stream, runtime = native_draws(hit["generator"], hit["seed"], offset + n)
    except (UnsupportedReplay, subprocess.SubprocessError, OSError) as exc:
        return {**receipt, "status": "unavailable", "reason": str(exc)}
    expected = [intercept + slope * z for z in stream[offset:]]
    if hit["kind"] == "sorted":
        expected.sort()
    if not all(map(math.isfinite, expected)):
        raise ValueError("Nonfinite native reconstruction")
    comparisons = [
        {"observed": x, "reconstructed": y, "residual": x - y}
        for x, y in zip(observed, expected, strict=True)
    ]
    exact = all(x == y for x, y in zip(observed, expected, strict=True))
    decimals = review.get("decimals")
    tolerance = 0.0
    if decimals is not None:
        if type(decimals) is not int or not 0 <= decimals <= 17:
            raise ValueError("decimals must describe the reported precision (0 through 17)")
        tolerance = 0.5 * 10.0 ** (-decimals)
    status = "disagrees"
    min_observed, max_observed = min(observed), max(observed)
    if exact:
        status = "verified_exact"
    elif all(
        abs(x - y) <= min(8 * math.ulp(max(abs(x), abs(y))), (max_observed - min_observed) * 1.0e-8)
        for x, y in zip(observed, expected, strict=True)
    ):
        status = "verified_machine_precision"
    elif decimals is not None and all(
        x == round(x, decimals) and abs(x - y) <= tolerance
        for x, y in zip(observed, expected, strict=True)
    ):
        status = "verified_at_reported_precision"
    receipt.update(
        status=status,
        comparison=comparisons,
        comparison_order="sorted rank" if hit["kind"] == "sorted" else "source order",
        runtime=runtime,
        intercept=intercept,
        slope=slope,
        decimals=decimals,
        rounding_tolerance=tolerance,
        machine_tolerance_ulps=8,
        machine_tolerance_fraction_of_span=1.0e-8,
        max_abs_residual=max(abs(v["residual"]) for v in comparisons),
    )
    if sha256_file(source) != review["source_sha256"]:
        raise ValueError("Source hash changed during replay")
    return receipt


def _command(screen: Path, review: Path) -> list[str]:
    return [
        "python",
        "scripts/integrity_audit.py",
        "replay",
        "--screen",
        str(screen.resolve()),
        "--review",
        str(review.resolve()),
        "--out",
        "NEW_RECEIPT.json",
    ]


def replay(screen: Path, review: Path, out: Path) -> Path:
    receipt = _compute(screen, review)
    receipt.update(created_at=now(), command=_command(screen, review))
    return write_record(out, receipt)


def validate_replay(path: Path) -> dict:
    """Re-evaluate the frozen input and native recipe before using a claimed verification."""
    receipt = read_json(path)
    if receipt.get("schema_version") != "integrity_replay_v1":
        raise ValueError("Expected an integrity replay receipt")
    screen = checked_file(receipt["screen"], path.parent)
    review = checked_file(receipt["review"], path.parent)
    expected = _compute(screen, review)
    if {k: v for k, v in receipt.items() if k not in {"created_at", "command"}} != expected:
        raise ValueError("Replay receipt disagrees with independent recomputation")
    if receipt.get("command") != _command(screen, review):
        raise ValueError("Replay receipt disagrees with independent recomputation")
    return receipt
