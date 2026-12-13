"""Development controls only. Each source can be generated without the detector or its index."""

import csv
import hashlib
import io
import subprocess
from pathlib import Path

import numpy as np
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)


def source_pdf(path: Path, values: list[float]) -> None:
    """Make a one-page numeric source table with extractable text for a parsing-error control."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=700)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    rows = [f"({v:.6f}) Tj 0 -16 Td" for v in values]
    stream.set_data(("BT /F1 11 Tf 40 660 Td " + " ".join(rows) + " ET").encode())
    page[NameObject("/Contents")] = stream
    writer.write(path)


def generate(root: Path) -> dict:
    # Independent published measurements from the R-distributed historical source.
    r_native = subprocess.check_output(
        [
            "Rscript",
            "--vanilla",
            "-e",
            'cat(as.character(getRversion()), "\\n"); cat(datasets::morley$Speed, sep="\\n")',
        ],
        text=True,
    ).splitlines()
    measured = [int(v) for v in r_native[1:]]
    if len(measured) != 100:
        raise ValueError("unexpected dimensions for datasets::morley")
    cases = []
    strata = [
        ("c01", "unexplained_empirical", "Methods describe direct instrumental measurements."),
        ("c02", "disclosed_simulation", "Methods describe a simulation experiment."),
        ("c03", "synthetic_replication", "The release README labels this a synthetic example."),
        ("c04", "graphical_jitter", "The plot caption describes random horizontal displacement."),
        ("c05", "imputation", "The analysis log labels these rows as stochastic imputations."),
        ("c06", "fixture_substitution", "The manuscript describes this result as empirical."),
        ("c07", "incidental", "A demonstration column is excluded from the analysis."),
        ("c08", "assignment", "A randomization schedule uses continuous draws for assignment."),
        ("c09", "empirical_control", "These are the 100 speed measurements in Michelson's table."),
        ("c10", "parsing_error", "The supplied PDF table is the authoritative source."),
        ("c11", "insufficient_evidence", "The cited supplement is unavailable."),
        (
            "c12",
            "insufficient_evidence",
            "The source uses base R's Mersenne-Twister and Inversion normal draws.",
        ),
    ]
    for i, (case_id, label, note) in enumerate(strata):
        loc = root / case_id
        loc.mkdir()
        numeric = "match"
        coverage = "complete"
        seed = 42 + i
        offset = i
        target = None
        packet = ""
        if i < 8:
            rng = np.random.RandomState(seed)
            values = (50 + 10 * rng.normal(size=offset + 30)[offset:]).tolist()
            rows = [[format(v, ".17g")] for v in values]
            header = ["value"]
            if label == "graphical_jitter":
                # These 30 rows represent one category, with a measured vertical response.
                header = ["plotted_x", "measured_y"]
                rows = [
                    [format(x, ".17g"), str(y)] for x, y in zip(values, measured[:30], strict=True)
                ]
                dots = "".join(
                    f'<circle cx="{x:.17g}" cy="{y}" r="1"/>'
                    for x, y in zip(values, measured[:30], strict=True)
                )
                (loc / "plot.svg").write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 1200">{dots}</svg>\n'
                )
            if label == "fixture_substitution":
                note += " The run log identifies the approved input and the development fixture."
            target = {
                "generator": "numpy_legacy:normal:even",
                "seed": seed,
                "offset": offset,
                "n": len(values),
                "locator": "source.csv!A2:A31",
                "reference": values,
                "atol": 1e-10,
                "native_recipe": f"50 + 10*np.random.RandomState({seed}).normal(size={offset + 30})"
                f"[{offset}:]",
                "intercept": 50,
                "slope": 10,
            }
            packet = "The 30 values in column A replay independently to source precision."
        elif label == "empirical_control":
            header, rows = ["speed"], [[str(x)] for x in measured]
            numeric = "no_match"
            packet = (
                "The reference measurements are published in Michelson (1882), Table 24. "
                "There is no seeded component in the benchmark recipe."
            )
        elif label == "parsing_error":
            header = ["extracted_value"]
            fabricated = np.random.RandomState(42).normal(size=30)
            rows = [[format(x, ".17g")] for x in fabricated]
            source_pdf(loc / "table.pdf", measured[:30])
            numeric, coverage = "indeterminate", "parse_error"
            packet = (
                "The derivative CSV matches a seeded stream. Its first three entries "
                "differ from 850, 740 and 900 in the source PDF."
            )
        elif case_id == "c11":
            numeric, coverage = "indeterminate", "missing"
            packet = "The paper cites a supplement that the supplied bundle does not contain."
        else:
            header = ["value"]
            # R's Inversion normal draw convention is outside the declared NumPy-only profile.
            unsupported = subprocess.check_output(
                [
                    "Rscript",
                    "--vanilla",
                    "-e",
                    """RNGkind("Mersenne-Twister","Inversion","Rejection");set.seed(42);
                   cat(sprintf("%.17g",rnorm(30)),sep="\\n")""",
                ],
                text=True,
            ).splitlines()
            rows = [[x] for x in unsupported]
            numeric, coverage = "indeterminate", "unsupported"
            packet = "The declared NumPy-only search excludes the stated R stream."
        if case_id != "c11":
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
            data = buf.getvalue().encode()
            (loc / "source.csv").write_bytes(data)
        if label == "fixture_substitution":
            approved = ("value\n" + "\n".join(str(x) for x in measured[:30]) + "\n").encode()
            (loc / "run_log.txt").write_text(
                f"Approved empirical input sha256 {hashlib.sha256(approved).hexdigest()}\n"
                f"Development fixture sha256 {hashlib.sha256(data).hexdigest()}\n"
                f"Input used for exhibit sha256 {hashlib.sha256(data).hexdigest()}\n"
            )
        (loc / "methods.txt").write_text(note + "\n", encoding="utf-8")
        # The development recipes overlap through a shared NumPy construction or through
        # Michelson observations used for the graphical, provenance and extraction controls.
        group = "numpy_michelson_development" if i < 10 else case_id
        cases.append(
            {
                "case_id": case_id,
                "group_id": group,
                "files": [p.relative_to(root).as_posix() for p in sorted(loc.iterdir())],
                "screen_source": f"{case_id}/source.csv" if i < 9 else None,
                "numeric": numeric,
                "coverage": coverage,
                "context": label,
                "context_packet": packet,
                "target": target,
            }
        )
    return {
        "purpose": "development",
        "protocol": {
            "search_scope": (
                "Scan eligible sequences in the nine numerical CSVs. Score the declared "
                "first-column targets. Use the screen receipt for actual stream, seed, "
                "extraction and matcher coverage."
            ),
            "index_build": {"generators": "numpy_legacy", "max_seed": 49, "length": 512},
            "multiplicity": "Freeze actual index/profile and case, sequence and method totals "
            "before interpreting search-adjusted evidence.",
        },
        "provenance": {
            "numpy_version": np.__version__,
            "R_version": r_native[0].strip(),
            "empirical_reference": "https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/morley.html",
            "original_reference": "https://ui.adsabs.harvard.edu/abs/1882USNAO...1..109M",
            "empirical_locator": "datasets::morley$Speed; Michelson (1882), Table 24",
        },
        "cases": cases,
    }
