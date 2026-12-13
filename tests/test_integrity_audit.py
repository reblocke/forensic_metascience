"""End-to-end controls for independent replay, private assessment, and output lineage."""

import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "integrity_audit.py"


def dump(path, obj):
    path.write_text(json.dumps(obj))
    return path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ref(path, **fields):
    return {"path": str(path), "sha256": sha(path), **fields}


def invoke(*args, success=True):
    result = subprocess.run([sys.executable, CLI, *map(str, args)], capture_output=True, text=True)
    if success:
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)
    assert result.returncode != 0, result.stdout
    return result.stderr


def replay_case(tmp_path, seed=10, kind="ordered"):
    from research_project import integrity_screen as protocol
    from research_project.medical_review.records import content_hash

    rand = random.Random(10)
    values = [2 + 3 * rand.random() for _ in range(14)][2:]
    source = tmp_path / "observations.csv"
    source.write_text("value\n" + "\n".join(map(str, values)) + "\n")
    hit = {
        "kind": kind,
        "generator": "python_random:uniform",
        "seed": seed,
        "offset": 2,
        "n": len(values),
        "obs_start": 0,
        "obs_end": len(values),
        "n_clipped": 0,
        "a": 2,
        "b": 3,
        "locator": "table",
        "axis": "column",
        "family": "value",
        "observed": values,
        "excess_bits": 22.0,
        # Reproduction must not use upstream generated values.
        "generated": [0.0] * len(values),
    }
    native_dir = tmp_path / "native"
    native_dir.mkdir()
    manifest = dump(
        tmp_path / "collection.json",
        {"sources": [{**ref(source), "id": "a", "version": "synthetic", "article_id": "test"}]},
    )
    sources = protocol._sources(json.loads(manifest.read_bytes()), tmp_path)
    engine = tmp_path / "synthetic-interpreter"
    index = tmp_path / "synthetic-index"
    stamp = {"version": protocol.PINNED_VERSION, "code_sha256": protocol.PINNED_CODE_SHA256}
    # Synthetic protocol, with original fixture bytes and independent native Python draws.
    dump(
        native_dir / "result.json",
        {
            "file": str(source),
            "provenance": {"tool": stamp},
            "options": {"gpu": False, "deep": False, "matchers": ["ordered", "sorted", "trend"]},
            "n_sequences": 1,
            "error": None,
            "hits": [hit],
        },
    )
    dump(
        native_dir / "margin.json",
        {
            "mode": "auto",
            "bits": 10.0,
            "n_sequences_total": 1,
            "n_files": 1,
            "hits_kept": 1,
            "hits_below_margin": 0,
            "files_with_unknown_count": 0,
        },
    )
    precision = native_dir / "result.precision.txt"
    precision.write_text("Synthetic precision inventory.")
    record = {
        "schema_version": 1,
        "status": "completed",
        "sources": sources,
        "candidates": [],
        "errors": [],
        "manifest_path": str(manifest),
        "manifest_sha256": sha(manifest),
        "index": {"files_sha256": {}, "sha256": content_hash({}), "path": str(index)},
        "detector": {**stamp, "commit": protocol.PINNED_COMMIT, "python": str(engine)},
        "search": {
            "reader_limits": protocol.READER_LIMITS.copy(),
            "requested_backend": "cpu",
            "exit_code": 0,
            "margin_policy": "auto",
            "deep": False,
            "command": protocol._screen_args(engine, index, sources, native_dir, False),
        },
    }
    protocol._collect(record, native_dir, sources)
    sources[0].update(
        precision_inventory="native/result.precision.txt",
        precision_exit_code=0,
        precision_sha256=sha(precision),
    )
    screen = dump(tmp_path / "screen.json", record)
    review = dump(
        tmp_path / "review.json",
        {
            "candidate_id": record["candidates"][0]["candidate_id"],
            "screen_sha256": sha(screen),
            "source_sha256": sha(source),
            "reviewer": "synthetic reviewer",
            "locator": "observations.csv!A2:A13",
            "csv_column": "value",
            "first_data_row": 1,
            "decimals": 14,
            "units": "original",
            "precision_basis": "14 recorded decimal places",
        },
    )
    return screen, review, source


def test_manifest_and_replay_from_source_then_complete_context(tmp_path):
    screen, review, source = replay_case(tmp_path)
    result = invoke("manifest", "--source", source, "--out", tmp_path / "sources.json")
    assert json.loads(Path(result["path"]).read_text())["sources"][0]["sha256"] == sha(source)
    verified = tmp_path / "verified.json"
    invoke("replay", "--screen", screen, "--review", review, "--out", verified)
    receipt = json.loads(verified.read_text())
    assert receipt["status"] == "verified_exact"
    assert len(receipt["comparison"]) == 12
    assert all(row["residual"] == 0 for row in receipt["comparison"])
    dossier = dump(
        tmp_path / "assessment_input.json",
        {
            "study_id": "fixture",
            "reviewer": "fixture owner",
            "checks": [
                {
                    "method": "rng",
                    "claim": "The supplied values were simulated.",
                    "disclosure": "The fixture explicitly declares simulation.",
                    "alternatives": ["The generator could also have provided graphical jitter."],
                    "consequence": "Used only for software testing.",
                    "disposition": "explained",
                    "evidence": [ref(source, locator="A2:A13")],
                    "replay": ref(verified),
                }
            ],
        },
    )
    out = tmp_path / "appendix"
    invoke("assess", "--input", dossier, "--out", out)
    assert "Used only for software testing." in (out / "appendix.md").read_text()
    source.write_text("value\n0\n")
    assert (
        "changed"
        in invoke(
            "replay",
            "--screen",
            screen,
            "--review",
            review,
            "--out",
            tmp_path / "new.json",
            success=False,
        ).lower()
    )


def test_wrong_seed_disagrees_and_unsupported_variants_stay_open(tmp_path):
    for seed, kind, expected in [(41, "ordered", "disagrees"), (10, "trend", "unavailable")]:
        case = tmp_path / kind
        case.mkdir()
        screen, review, _ = replay_case(case, seed=seed, kind=kind)
        dest = tmp_path / f"{kind}.json"
        invoke("replay", "--screen", screen, "--review", review, "--out", dest)
        assert json.loads(dest.read_text())["status"] == expected


def test_unverified_rng_cannot_be_substantiated(tmp_path):
    source = tmp_path / "paper.txt"
    source.write_text("Synthetic paper.")
    request = dump(
        tmp_path / "request.json",
        {
            "study_id": "s",
            "reviewer": "r",
            "checks": [
                {
                    "method": "rng",
                    "claim": "a",
                    "disclosure": "unknown",
                    "alternatives": ["test data"],
                    "consequence": "b",
                    "disposition": "substantiated",
                    "evidence": [ref(source, locator="p1")],
                }
            ],
        },
    )
    assert "replay" in invoke(
        "assess", "--input", request, "--out", tmp_path / "report", success=False
    )


def test_output_provenance_verifies_producer_receipt_and_detects_substitution(tmp_path):
    empirical, fixture, output = [
        tmp_path / x for x in ("observed.csv", "fixture.csv", "table.txt")
    ]
    for path, data in [(empirical, "measurements"), (fixture, "simulation"), (output, "table 1")]:
        path.write_text(data)
    commit = "7" * 40
    producer = {
        "schema_version": "integrity_producer_v1",
        "status": "completed",
        "role": "empirical",
        "code_revision": commit,
        "command": ["Rscript", "table1.R"],
        "inputs": [ref(empirical)],
        "outputs": [ref(output, id="table1")],
    }
    run = dump(tmp_path / "run.json", producer)

    def check(name):
        spec = dump(
            tmp_path / "policy.json",
            {
                "approved_by": "fixture investigator",
                "outputs": [
                    {
                        "id": "table1",
                        "path": str(output),
                        "expected_role": "empirical",
                        "producer": ref(run),
                        "approved_inputs": [ref(empirical)],
                        "code_revision": commit,
                        "command": ["Rscript", "table1.R"],
                    }
                ],
            },
        )
        target = tmp_path / name
        invoke("provenance", "--input", spec, "--out", target)
        return json.loads(target.read_text())["outputs"][0]["status"]

    assert check("verified.json") == "supported"
    dump(run, {**producer, "inputs": [ref(fixture)]})
    assert check("mismatch.json") == "mismatch"
    dump(run, {**producer, "status": "failed"})
    assert check("failed.json") == "unresolved"
    dump(run, producer)
    output.write_text("a replacement")
    assert check("stale.json") == "mismatch"


def test_contract_can_be_checked_without_native_tools():
    contract = invoke("contract")
    assert contract["api"] == "scientific_integrity_v1"
    assert {"screen", "assess", "replay", "provenance"} <= set(contract["commands"])


def test_provenance_does_not_accept_swapped_input_roles(tmp_path):
    a, b, output = [tmp_path / name for name in ("a", "b", "output")]
    for path in (a, b, output):
        path.write_text(path.name)
    commit = "a" * 40
    prod = dump(
        tmp_path / "run.json",
        {
            "schema_version": "integrity_producer_v1",
            "status": "completed",
            "role": "empirical",
            "code_revision": commit,
            "command": ["run"],
            "inputs": [ref(b, id="observations"), ref(a, id="lookup")],
            "outputs": [ref(output, id="result")],
        },
    )
    request = dump(
        tmp_path / "spec.json",
        {
            "approved_by": "reviewer",
            "outputs": [
                {
                    "id": "result",
                    "expected_role": "empirical",
                    "path": str(output),
                    "producer": ref(prod),
                    "code_revision": commit,
                    "command": ["run"],
                    "approved_inputs": [ref(a, id="observations"), ref(b, id="lookup")],
                }
            ],
        },
    )
    out = tmp_path / "receipt.json"
    invoke("provenance", "--input", request, "--out", out)
    assert json.loads(out.read_text())["outputs"][0]["status"] == "mismatch"


def test_blocked_screen_cannot_promote_candidate(tmp_path):
    screen, review, _ = replay_case(tmp_path)
    dump(screen, {**json.loads(screen.read_text()), "status": "blocked"})
    dump(review, {**json.loads(review.read_text()), "screen_sha256": sha(screen)})
    assert (
        "blocked"
        in invoke(
            "replay", "--screen", screen, "--review", review, "--out", tmp_path / "x", success=False
        ).lower()
    )


def test_printable_appendix_carries_numerical_evidence(tmp_path):
    screen, review, source = replay_case(tmp_path)
    replay_file = tmp_path / "replay.json"
    invoke("replay", "--screen", screen, "--review", review, "--out", replay_file)
    req = dump(
        tmp_path / "case.json",
        {
            "study_id": "S",
            "reviewer": "Review fixture",
            "checks": [
                {
                    "method": "rng",
                    "claim": "Table 1 uses simulated measurements",
                    "disclosure": "Declared",
                    "alternatives": ["Graphical noise"],
                    "consequence": "No effect on the primary effect estimate.",
                    "disposition": "explained",
                    "evidence": [ref(source, locator="A2:A13")],
                    "replay": ref(replay_file),
                }
            ],
        },
    )
    invoke("assess", "--input", req, "--out", tmp_path / "report")
    text = (tmp_path / "report" / "appendix.md").read_text()
    assert "python_random:uniform" in text and "Residual" in text and "A2:A13" in text


def test_false_physical_location_cannot_verify_the_same_numbers(tmp_path):
    screen, review, _ = replay_case(tmp_path)
    dump(review, {**json.loads(review.read_text()), "locator": "Unrelated Figure 19 panel Z"})
    assert (
        "locator"
        in invoke(
            "replay",
            "--screen",
            screen,
            "--review",
            review,
            "--out",
            tmp_path / "bad",
            success=False,
        ).lower()
    )


def test_csv_hit_locator_uses_real_column_and_which_numeric_rows_were_drawn(tmp_path):
    import pytest

    from research_project.integrity_replay import csv_hit_cells

    source = tmp_path / "original.csv"
    source.write_text("index,measurement,duplicate\n1,51,51\n2,NA,NA\n3,49,49\n4,55,55\n")
    hit = {
        "kind": "ordered",
        "n": 3,
        "obs_start": 0,
        "obs_end": 3,
        "axis": "column",
        "family": "measurement",
    }
    where, values = csv_hit_cells(source, hit)
    assert where == "original.csv!B2,B4:B5" and values == [51, 49, 55]
    with pytest.raises(ValueError, match="column"):
        csv_hit_cells(source, {**hit, "family": "absent"})


def test_existing_project_manifest_uses_explicit_evidence_field_mapping(tmp_path):
    data, output = tmp_path / "snapshot", tmp_path / "figure.png"
    data.write_bytes(b"generated empirical-input fixture")
    output.write_bytes(b"generated figure-identity fixture")
    revision = "b" * 40
    run = dump(
        tmp_path / "producer.json",
        {
            "schema_version": "example_pipeline_v3",
            "build": {
                "state": "completed",
                "args": ["run"],
                "sha": revision,
                "purpose": "empirical",
            },
            "inputs": [ref(data, id="cohort")],
            "files": [ref(output, id="figure")],
        },
    )
    mapping = {
        "status": "/build/state",
        "command": "/build/args",
        "code_revision": "/build/sha",
        "role": "/build/purpose",
        "inputs": "/inputs",
        "outputs": "/files",
    }
    spec = {
        "approved_by": "synthetic investigator",
        "outputs": [
            {
                "id": "figure",
                "path": str(output),
                "expected_role": "empirical",
                "approved_inputs": [ref(data, id="cohort")],
                "command": ["run"],
                "code_revision": revision,
                "producer": ref(run),
                "field_map": mapping,
            }
        ],
    }

    def verify(label):
        request = dump(tmp_path / "spec.json", spec)
        dest = tmp_path / label
        invoke("provenance", "--input", request, "--out", dest)
        return json.loads(dest.read_text())["outputs"][0]

    assert verify("ok.json")["status"] == "supported"
    mapping["role"] = "/build/missing"
    assert verify("missing.json")["status"] == "unresolved"
