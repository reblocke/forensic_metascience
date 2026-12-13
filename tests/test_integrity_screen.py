"""Run the adapter's external-process contract on controlled synthetic detector output."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from research_project import integrity_screen as adapter


def dump(path, obj):
    path.write_text(json.dumps(obj))
    return path


@pytest.fixture
def resources(tmp_path, monkeypatch):
    index = tmp_path / "index"
    index.mkdir()
    np.save(index / "streams.npy", np.zeros((1, 20)))
    for suffix, dtype in [("keys", "int64"), ("ids", "int32"), ("pos", "int32")]:
        np.save(index / f"shard00_{suffix}.npy", np.zeros(1, dtype=dtype))
    dump(
        index / "meta.json",
        {
            "raw_length": 20,
            "fp_length": 15,
            "n_streams": 1,
            "n_fingerprints": 1,
            "streams": [{"id": 0, "seed": 42, "spec": "numpy_legacy:normal:even"}],
            "shards": [{"name": "shard00", "n": 1, "spec": "numpy_legacy:normal:even"}],
        },
    )
    package = tmp_path / "rngdetect"
    package.mkdir()
    (package / "__init__.py").write_text("# synthetic detector protocol fixture\n")
    h = hashlib.sha256(b"__init__.py\0" + (package / "__init__.py").read_bytes()).hexdigest()
    monkeypatch.setattr(adapter, "PINNED_CODE_SHA256", h)
    probe = {
        "package": str(package),
        "version": "0.2.0",
        "commit": adapter.PINNED_COMMIT,
        "dependencies": {},
        "python_version": sys.version,
    }
    stamp = {"version": "0.2.0", "code_sha256": h, "git_commit": adapter.PINNED_COMMIT}
    detector = tmp_path / "fixture-python"
    detector.write_text(
        f"#!{Path(sys.executable).resolve()}\n"
        + """
import json, math, sys
from pathlib import Path
if "-c" in sys.argv:
    print(json.dumps(PROBE))
    sys.exit(0)
args = sys.argv
if "extract" in args:
    print("1 sequences")
    print("csv column A precision=0.001")
    sys.exit(0)
sources = [Path(p) for p in args[args.index("screen")+1:args.index("--out")]]
out = Path(args[args.index("--out")+1])
out.mkdir(exist_ok=True)
kept = aside = total = 0
for i, path in enumerate(sources):
    mode = path.read_text().strip()
    hit = {"generator": "numpy_legacy:normal:even", "seed": 42, "n": 20, "offset": 3,
           "excess_bits": 50, "observed": [4.2], "extra": {"example": "preserve"}}
    hits, below = ([hit], [dict(hit, excess_bits=10.25)]) if mode == "hit" else ([], [])
    n = 0 if mode == "empty" else 1
    total += n
    kept += len(hits)
    aside += len(below)
    row = {"file": str(path), "hits": hits, "hits_below_margin": below, "n_sequences": n,
        "error": "parse error" if mode == "error" else None,
        "provenance": {"tool": STAMP},
        "options": {"gpu": False, "deep": False, "matchers": ["ordered","sorted","trend"]}}
    if mode == "skipped": row["rows_skipped"] = 3
    (out / (str(i) + ".json")).write_text(json.dumps(row))
(out / "margin.json").write_text(json.dumps({"mode":"auto", "n_files":len(sources),
    "bits": round(10+math.log2(max(total,1)),3), "n_sequences_total": total,
    "hits_kept": kept, "hits_below_margin": aside, "files_with_unknown_count": 0}))
""".replace("PROBE", repr(probe)).replace("STAMP", repr(stamp))
    )
    detector.chmod(0o700)
    return detector, index


def manifest(tmp_path, *modes):
    sources = []
    for i, mode in enumerate(modes):
        path = tmp_path / f"s{i}.csv"
        content = (mode + "\n").encode()
        if mode != "missing":
            path.write_bytes(content)
        sources.append(
            {
                "id": f"s{i}",
                "path": path.name,
                "version": "1",
                "article_id": "synthetic",
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )
    return dump(tmp_path / "sources.json", {"sources": sources})


def test_frozen_family_one_call_and_stable_candidates(resources, tmp_path):
    m = manifest(tmp_path, "hit", "clear")
    out = tmp_path / "run"
    data = json.loads(adapter.screen(m, out, *resources).read_text())
    assert data["status"] == "completed"
    assert data["search"]["margin"]["n_files"] == 2
    assert data["search"]["margin"]["n_sequences_total"] == 2
    assert len(data["index"]["sha256"]) == 64
    assert [r["margin_status"] for r in data["candidates"]] == ["retained", "below_margin"]
    assert all(r["hit"]["extra"] == {"example": "preserve"} for r in data["candidates"])
    assert all((out / s["native_output"]).is_file() for s in data["sources"])
    with pytest.raises(FileExistsError):
        adapter.screen(m, out, *resources)
    again = json.loads(adapter.screen(m, tmp_path / "other", *resources).read_text())
    assert again["candidates"] == data["candidates"]


def test_missing_changed_skipped_empty_failed_sources(resources, tmp_path):
    m = manifest(tmp_path, "hit", "missing", "changed", "skipped", "empty", "error")
    (tmp_path / "s2.csv").write_text("replacement\n")
    data = json.loads(adapter.screen(m, tmp_path / "run", *resources, gpu=True).read_text())
    assert data["status"] == "partial"
    assert [s["status"] for s in data["sources"]] == [
        "screened",
        "missing",
        "hash_mismatch",
        "partial",
        "no_sequences",
        "error",
    ]
    assert data["search"]["margin"]["n_files"] == 4
    assert data["search"]["requested_backend"] == "cuda"
    assert data["search"]["actual_backends"] == ["cpu"]
    assert all(c["source_id"] == "s0" for c in data["candidates"])


@pytest.mark.parametrize(
    "reason",
    ["altered-source", "wrong-commit", "missing-index", "corrupt-index", "missing-interpreter"],
)
def test_unqualified_resources_are_blocked(resources, tmp_path, reason):
    detector, index = resources
    if reason == "altered-source":
        (tmp_path / "rngdetect" / "__init__.py").write_text("# changed")
    elif reason == "wrong-commit":
        detector.write_text(detector.read_text().replace(adapter.PINNED_COMMIT, "f" * 40))
    elif reason == "missing-index":
        (index / "shard00_ids.npy").unlink()
    elif reason == "corrupt-index":
        (index / "streams.npy").write_bytes(b"not a numpy array")
    else:
        detector.unlink()
    data = json.loads(
        adapter.screen(manifest(tmp_path, "hit"), tmp_path / "run", detector, index).read_text()
    )
    assert data["status"] == "blocked"
    assert data["errors"] and not data["candidates"]
    assert all(s["status"] != "screened" for s in data["sources"])


def test_missing_without_location_or_digest(resources, tmp_path):
    path = manifest(tmp_path, "clear")
    data = json.loads(path.read_bytes())
    data["sources"].append(
        {"id": "supp", "article_id": "synthetic", "version": "v1", "path": None, "sha256": None}
    )
    dump(path, data)
    receipt = json.loads(adapter.screen(path, tmp_path / "run", *resources).read_bytes())
    missing = receipt["sources"][1]
    assert receipt["status"] == "partial"
    assert missing["status"] == "missing"
    assert missing["path"] is missing["sha256"] is None


def test_present_source_requires_digest(resources, tmp_path):
    path = manifest(tmp_path, "clear")
    data = json.loads(path.read_bytes())
    data["sources"][0]["sha256"] = None
    dump(path, data)
    with pytest.raises(ValueError, match="SHA-256"):
        adapter.screen(path, tmp_path / "run", *resources)


@pytest.mark.parametrize(
    "change",
    [
        "intact",
        "native",
        "reclassify",
        "source",
        "margin",
        "index",
        "wrong_backend",
        "status",
        "precision",
    ],
)
def test_revalidate_bound_native_evidence(tmp_path, resources, change):
    m = manifest(tmp_path, "hit", "clear")
    root = tmp_path / "run"
    receipt = adapter.screen(m, root, *resources)
    r = json.loads(receipt.read_bytes())
    if change == "intact":
        assert adapter.validate_screen(receipt)["status"] == "completed"
        return
    source = r["sources"][0]
    if change == "native":
        p = root / source["native_output"]
        obj = json.loads(p.read_bytes())
        obj["hits"][0]["offset"] = 99
        dump(p, obj)
    elif change == "reclassify":
        r["candidates"][-1]["margin_status"] = "retained"
    elif change == "source":
        Path(source["path"]).write_text("different")
    elif change == "margin":
        p = root / "native" / "margin.json"
        obj = json.loads(p.read_bytes())
        obj["bits"] = 1
        dump(p, obj)
    elif change == "index":
        np.save(resources[1] / "streams.npy", np.ones((1, 20)))
    elif change == "wrong_backend":
        r["search"]["actual_backends"] = ["cuda"]
    elif change == "status":
        r["status"] = "partial"
    elif change == "precision":
        (root / source["precision_inventory"]).write_text("altered")
    dump(receipt, r)
    with pytest.raises(ValueError):
        adapter.validate_screen(receipt)


def test_native_reclassification_requires_calibrated_margin(resources, tmp_path):
    detector, index = resources
    detector.write_text(detector.read_text().replace("excess_bits=10.25", "excess_bits=50"))
    receipt = adapter.screen(manifest(tmp_path, "hit", "clear"), tmp_path / "run", detector, index)
    assert json.loads(receipt.read_bytes())["status"] == "blocked"


def test_replay_validation_without_external_environment(tmp_path, resources):
    import shutil

    file = adapter.screen(manifest(tmp_path, "clear"), tmp_path / "run", *resources)
    shutil.rmtree(resources[1])
    shutil.rmtree(tmp_path / "rngdetect")
    assert adapter.validate_screen(file, recheck_environment=False)["status"] == "completed"
    with pytest.raises(FileNotFoundError):
        adapter.validate_screen(file)


@pytest.mark.parametrize(
    ("suffix", "content", "expected"),
    [
        (".csv", b"value\n" + b"1\n" * 99999, "screened"),
        (".csv", b"value\n" + b"1\n" * 100000 + b"1.42\n", "partial"),
        (".tsv", b"value\r" + b"2\r" * 100000, "partial"),
        (".xlsx", b"opaque workbook", "partial"),
    ],
    ids=["exact_cap", "past_cap", "cr_line_endings", "opaque_workbook"],
)
def test_row_limit_affects_coverage(resources, tmp_path, suffix, content, expected):
    path = tmp_path / ("values" + suffix)
    path.write_bytes(content)
    m = dump(
        tmp_path / "files.json",
        {
            "sources": [
                {
                    "path": path.name,
                    "article_id": "synthetic",
                    "id": "s1",
                    "version": "v1",
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            ]
        },
    )
    file = adapter.screen(m, tmp_path / "run", *resources)
    result = adapter.validate_screen(file)
    assert result["sources"][0]["status"] == expected
    assert result["search"]["reader_limits"]["tabular_rows"] == 100000
    if expected == "partial":
        assert result["status"] == "partial"
        assert result["sources"][0]["omissions"]["tabular_row_coverage"]
