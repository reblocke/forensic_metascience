"""End-to-end qualification fixture: a fresh, deterministic, source-bound scoring key."""

import csv
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np


def test_format_fixture_has_independent_truth_in_source_order(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "integrity_format_controls.py"
    output = tmp_path / "controls"
    command = [sys.executable, str(script), "--out", str(output)]
    subprocess.run(command, check=True)
    truth = json.loads((output / "expectations.json").read_text())
    rows = json.loads((output / "manifest.json").read_text())["sources"]
    assert {row["id"] for row in rows} == {"vector", "rounded", "shuffled", "malformed"}
    assert truth["generator_recipe_sha256"] == hashlib.sha256(script.read_bytes()).hexdigest()
    for row in rows:
        assert hashlib.sha256(Path(row["path"]).read_bytes()).hexdigest() == row["sha256"]
    points = ET.parse(output / "vector.svg").getroot().findall("{*}circle")
    for axis in ("cx", "cy"):
        spec = truth["targets"]["vector-" + axis]
        observed = [float(p.attrib[axis]) for p in points]
        rng = np.random.RandomState(spec["seed"])
        rng.normal(size=spec["offset"])
        native = rng.normal(size=len(points)) * spec["slope"] + spec["intercept"]
        assert observed == native.tolist()
    for case in ("rounded", "shuffled"):
        spec = truth["targets"][case]
        with (output / (case + ".csv")).open() as handle:
            observed = np.asarray([float(row["value"]) for row in csv.DictReader(handle)])
        native = np.random.RandomState(spec["seed"]).normal(size=spec["offset"] + len(observed))
        native = native[spec["offset"] :] * spec["slope"] + spec["intercept"]
        if case == "shuffled":
            assert not np.array_equal(native, observed)
            assert np.array_equal(native[spec["source_to_stream_order"]], observed)
        else:
            assert np.max(np.abs(observed - native)) <= 0.005
    assert subprocess.run(command, capture_output=True).returncode != 0
