"""Freeze synthetic vector, rounding, order and parsing controls before a detector run."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def generate(output: Path) -> None:
    output = output.resolve()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    targets = {}
    count = 32

    def draws(target, seed, offset, intercept, slope):
        z = np.random.RandomState(seed).standard_normal(size=offset + count)[offset:]
        values = intercept + slope * z
        targets[target] = {
            "generator": "numpy_legacy:normal:even",
            "seed": seed,
            "offset": offset,
            "n": count,
            "intercept": intercept,
            "slope": slope,
            "native_values": values.tolist(),
        }
        return values

    x = draws("vector-cx", 1, 5, 100, 12)
    y = draws("vector-cy", 19, 11, 95, 9)
    dots = "\n".join(
        f'  <circle cx="{a:.17g}" cy="{b:.17g}" r="1.5"/>' for a, b in zip(x, y, strict=True)
    )
    (output / "vector.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">\n'
        "<title>Synthetic scatterplot with independently seeded coordinates</title>\n"
        + dots
        + "\n</svg>\n"
    )
    rounded = draws("rounded", 7, 3, 36, 5)
    (output / "rounded.csv").write_text("value\n" + "".join(f"{v:.2f}\n" for v in rounded))
    targets["rounded"]["absolute_tolerance"] = 0.005
    shuffled = draws("shuffled", 42, 0, 43, 6)
    order = np.random.RandomState(911).permutation(count)
    (output / "shuffled.csv").write_text(
        "value\n" + "".join(f"{v:.17g}\n" for v in shuffled[order])
    )
    targets["shuffled"]["source_to_stream_order"] = order.tolist()
    (output / "malformed.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"><circle cx="3"')
    cases = {
        "vector": "vector.svg",
        "rounded": "rounded.csv",
        "shuffled": "shuffled.csv",
        "malformed": "malformed.svg",
    }
    sources = [
        {
            "id": key,
            "article_id": "synthetic-format-" + key,
            "version": "1",
            "path": str(output / filename),
            "sha256": hashlib.sha256((output / filename).read_bytes()).hexdigest(),
        }
        for key, filename in cases.items()
    ]
    key = {
        "generator_recipe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "numpy": np.__version__,
        "targets": targets,
        "expected": (
            "Four full-length normal matches at the recorded seed, stream offset and "
            "source precision. The shuffled values require order-free matching. "
            "Malformed SVG has no eligible sequence."
        ),
        "scope": (
            "Selected development controls. Count coordinates separately. "
            "Report misses and extraction failures."
        ),
    }
    (output / "expectations.json").write_text(json.dumps(key, indent=2) + "\n")
    (output / "manifest.json").write_text(json.dumps({"sources": sources}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new external or scratch directory")
    generate(parser.parse_args().out)
