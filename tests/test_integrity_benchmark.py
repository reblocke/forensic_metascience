"""Independent scoring and custody of RNG provenance controls."""

import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from research_project.integrity_benchmark import freeze, score  # noqa: E402


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document(tmp_path):
    (tmp_path / "source.csv").write_text("value\n1\n2\n")
    (tmp_path / "notes.txt").write_text("Methods describe the source.\n")
    match = {
        "locator": "source.csv!A2:A3",
        "generator": "example",
        "seed": 42,
        "offset": 0,
        "n": 2,
        "reference": [1, 2],
        "atol": 1e-8,
    }
    cases = []
    for i, (numeric, context, coverage) in enumerate(
        [
            ("match", "unexplained_empirical", "complete"),
            ("match", "disclosed_simulation", "complete"),
            ("no_match", "empirical_control", "complete"),
            ("indeterminate", "insufficient_evidence", "missing"),
        ]
    ):
        cases.append(
            {
                "case_id": f"c{i}",
                "group_id": f"g{i}",
                "files": ["source.csv", "notes.txt"],
                "context_packet": "Independent source check supplied.",
                "numeric": numeric,
                "context": context,
                "coverage": coverage,
                "target": match if numeric == "match" else None,
            }
        )
    return {"purpose": "development", "protocol": {"search_scope": "fixed profile"}, "cases": cases}


def test_blinding_scoring_and_omissions(tmp_path):
    spec = document(tmp_path)
    bundle = tmp_path / "bundle"
    freeze(spec, tmp_path, bundle)
    assert "group_id" not in (bundle / "reviewer" / "manifest.json").read_text()
    assert not (bundle / "reviewer" / "key.json").exists()
    key = bundle / "owner" / "key.json"
    target = spec["cases"][0]["target"]
    candidate = {k: target[k] for k in ("locator", "generator", "seed", "offset", "n")}
    prediction = {
        "key_sha256": digest(key),
        "cases": [
            {
                "case_id": "c0",
                "coverage": "complete",
                "matches": [
                    {**candidate, "replay": [1, 2]},
                    {**candidate, "offset": 9, "replay": [1, 2]},
                ],
                "context": "unexplained_empirical",
                "wall_seconds": 4,
                "human_minutes": 1,
            },
            {
                "case_id": "c1",
                "coverage": "complete",
                "matches": [
                    {**candidate, "replay": [1, 4]},
                ],
                "context": "unexplained_empirical",
            },
            {
                "case_id": "c2",
                "coverage": "complete",
                "matches": [],
                "context": "empirical_control",
            },
        ],
    }
    result = score(bundle, prediction)
    assert result["enrolled"] == 4
    assert result["missing_predictions"] == 1
    assert result["candidate_sensitivity"]["numerator"] == 2
    assert result["replay_sensitivity"]["numerator"] == 1
    assert result["replay_sensitivity"]["denominator"] == 2
    assert result["negative_false_alert"]["denominator"] == 1
    assert result["unexpected_candidates"] == 1
    assert result["context_accuracy"]["numerator"] == 2
    assert result["context_accuracy"]["denominator"] == 4
    assert result["unsupported_concern_on_benign_case"] == 1
    assert result["resources"]["wall_seconds"] == {"reported": 1, "sum": 4}
    assert result["replay_sensitivity"]["group_event"]["groups"] == 2
    with pytest.raises(ValueError, match="hash"):
        score(bundle, {**prediction, "key_sha256": "stale"})
    with pytest.raises(ValueError, match="duplicate"):
        score(bundle, {**prediction, "cases": prediction["cases"] * 2})
    (bundle / "reviewer" / "c0" / "source.csv").write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        score(bundle, prediction)


def test_heldout_separation_and_no_replacement(tmp_path):
    spec = document(tmp_path)
    held = copy.deepcopy(spec)
    held.update(purpose="heldout", development_groups=["g0"])
    with pytest.raises(ValueError, match="overlap"):
        freeze(held, tmp_path, tmp_path / "held")
    freeze(spec, tmp_path, tmp_path / "bundle")
    with pytest.raises(FileExistsError):
        freeze(spec, tmp_path, tmp_path / "bundle")


def test_empty_prediction_keeps_denominators(tmp_path):
    spec = document(tmp_path)
    bundle = tmp_path / "run"
    freeze(spec, tmp_path, bundle)
    result = score(bundle, {"key_sha256": digest(bundle / "owner/key.json"), "cases": []})
    assert result["replay_sensitivity"]["denominator"] == 2
    assert result["negative_false_alert"]["proportion"] is None
    assert result["negative_false_alert"]["group_event"]["wilson95"] is None
    assert result["context_accuracy"]["denominator"] == 4
    assert result["missing_predictions"] == 4


@pytest.mark.native_r
@pytest.mark.skipif(shutil.which("Rscript") is None, reason="native empirical control requires R")
def test_smoke_cli(tmp_path):
    bundle = tmp_path / "smoke"
    subprocess.run(
        [sys.executable, ROOT / "scripts/integrity_benchmark.py", "smoke", "--out", bundle],
        check=True,
    )
    key = json.loads((bundle / "owner/key.json").read_text())
    assert len(key["cases"]) >= 10
    assert key["purpose"] == "development"
    family = json.loads((bundle / "reviewer/screen-families/all.json").read_text())
    assert [source["id"] for source in family["sources"]] == [f"c{i:02d}" for i in range(1, 10)]
    assert key["protocol"]["index_build"]["max_seed"] == 49
    assert key["provenance"]["R_version"]
    assert any(c["coverage"] == "unsupported" for c in key["cases"])
    positive = next(c for c in key["cases"] if c["context"] == "unexplained_empirical")
    assert positive["target"]["reference"][0] == pytest.approx(54.96714153011233)
    empirical = next(c for c in key["cases"] if c["context"] == "empirical_control")
    source = bundle / "reviewer" / empirical["case_id"] / "source.csv"
    assert source.read_text().splitlines()[1:4] == ["850", "740", "900"]
    current = json.loads((bundle / "reviewer/manifest.json").read_text())
    result = subprocess.run(
        [
            sys.executable,
            ROOT / "scripts/integrity_benchmark.py",
            "score",
            "--bundle",
            bundle,
            "--predictions",
            bundle / "reviewer/manifest.json",
        ],
        capture_output=True,
    )
    assert result.returncode != 0
    assert current["purpose"] == "development"


def test_independent_context_and_unknown_numeric(tmp_path):
    spec = document(tmp_path)
    freeze(spec, tmp_path, tmp_path / "bundle")
    bundle = tmp_path / "bundle"
    sha = digest(bundle / "owner/key.json")
    numeric = {"key_sha256": sha, "cases": []}
    contextual = {
        "key_sha256": sha,
        "cases": [
            {"case_id": "c3", "context": "insufficient_evidence", "human_minutes": 2},
        ],
    }
    result = score(bundle, numeric, contextual)
    assert result["context_accuracy"]["numerator"] == 1
    assert result["missing_numerical_predictions"] == 4
    assert result["negative_alert_rate_bounds"] == [0, 1]
    assert result["resources"]["human_minutes"] == {"reported": 1, "sum": 2}
    with pytest.raises(ValueError, match="numerical fields"):
        score(bundle, numeric, {**contextual, "cases": [{"case_id": "c0", "matches": []}]})


def test_empty_inventory_rejected_before_writing_partial_export(tmp_path):
    spec = document(tmp_path)
    with pytest.raises(ValueError, match="nonempty"):
        freeze({**spec, "cases": []}, tmp_path, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()
    with pytest.raises(FileNotFoundError):
        spec["cases"][-1]["files"] = ["absent"]
        freeze(spec, tmp_path, tmp_path / "bundle")
    assert not (tmp_path / "bundle").exists()


def test_refuses_self_declared_verification_and_unrun_hits(tmp_path):
    spec = document(tmp_path)
    freeze(spec, tmp_path, tmp_path / "bundle")
    bundle = tmp_path / "bundle"
    candidate = {
        "generator": "example",
        "n": 2,
        "locator": "source.csv!A2:A3",
        "offset": 0,
        "seed": 42,
    }
    row = {"case_id": "c0", "coverage": "unsupported", "matches": [candidate]}
    doc = {"key_sha256": digest(bundle / "owner/key.json"), "cases": [row]}
    with pytest.raises(ValueError, match="unassessed"):
        score(bundle, doc)
    row["coverage"] = "complete"
    candidate["verified"] = True
    with pytest.raises(ValueError, match="unexpected candidate"):
        score(bundle, doc)


def test_heldout_requires_source_bound_predictions(tmp_path):
    spec = document(tmp_path)
    spec.update(purpose="heldout", development_groups=["development-family"])
    spec["protocol"].update(
        multiplicity="frozen family",
        index_sha256="a" * 64,
        backend="cpu",
        acceptance="prespecified",
        investigator="test custodian",
        independent_reference_review="reader 2",
    )
    for case in spec["cases"]:
        case["screen_source"] = "source.csv"
    bundle = tmp_path / "bundle"
    freeze(spec, tmp_path, bundle)
    data = {
        "key_sha256": digest(bundle / "owner/key.json"),
        "cases": [
            {"case_id": "c0", "coverage": "complete", "matches": []},
        ],
    }
    with pytest.raises(ValueError, match="source-bound screen"):
        score(bundle, data)


def test_negative_group_with_unseen_second_target_stays_unresolved(tmp_path):
    spec = document(tmp_path)
    spec["cases"] = [spec["cases"][2], {**spec["cases"][2], "case_id": "c4"}]
    bundle = tmp_path / "bundle"
    freeze(spec, tmp_path, bundle)
    data = {
        "key_sha256": digest(bundle / "owner/key.json"),
        "cases": [
            {"case_id": "c2", "coverage": "complete", "matches": []},
        ],
    }
    result = score(bundle, data)
    assert result["negative_false_alert"]["denominator"] == 1
    assert result["negative_false_alert"]["group_event"]["groups"] == 0
    assert result["negative_false_alert"]["group_event"]["unresolved_groups"] == 1
    assert result["negative_alert_rate_bounds"] == [0, 0.5]


def test_heldout_import_revalidates_real_replay_of_synthetic_candidate(tmp_path):
    from test_integrity_audit import replay_case

    from research_project.integrity_records import file_ref
    from research_project.integrity_replay import replay

    screen, review, source = replay_case(tmp_path)
    run = json.loads(screen.read_bytes())
    review_record = json.loads(review.read_bytes())
    receipt = replay(screen, review, tmp_path / "replay.json")
    spec = document(tmp_path)
    case = spec["cases"][0]
    hit = run["candidates"][0]["hit"]
    identity = {k: hit[k] for k in ("generator", "n", "offset", "seed")}
    target = {
        **identity,
        "locator": review_record["locator"],
        "atol": 0,
        "reference": hit["observed"],
    }
    case.update(
        case_id=run["sources"][0]["id"],
        target=target,
        screen_source=source.name,
        files=[source.name],
    )
    spec.update(cases=[case], purpose="heldout", development_groups=["other"])
    spec["protocol"].update(
        multiplicity="fixed",
        index_sha256=run["index"]["sha256"],
        backend="cpu",
        acceptance="one expected hit",
        investigator="test custodian",
        independent_reference_review="test reader",
    )
    bundle = tmp_path / "bundle"
    freeze(spec, tmp_path, bundle)
    candidate = {
        **identity,
        "candidate_id": run["candidates"][0]["candidate_id"],
        "locator": target["locator"],
        "replay": hit["observed"],
        "replay_receipt": file_ref(receipt),
    }
    pred = {
        "key_sha256": digest(bundle / "owner/key.json"),
        "cases": [
            {
                "case_id": case["case_id"],
                "coverage": "complete",
                "screen": file_ref(screen),
                "source_id": run["candidates"][0]["source_id"],
                "matches": [candidate],
            }
        ],
    }
    assert score(bundle, pred)["replay_sensitivity"]["numerator"] == 1
    for field, value in [("backend", "cuda"), ("index_sha256", "f" * 64)]:
        alternate = copy.deepcopy(spec)
        alternate["protocol"][field] = value
        other = tmp_path / field
        freeze(alternate, tmp_path, other)
        with pytest.raises(ValueError, match="frozen protocol"):
            score(other, {**pred, "key_sha256": digest(other / "owner/key.json")})
    alternate = copy.deepcopy(spec)
    other_source = tmp_path / "secondary.csv"
    other_source.write_bytes(source.read_bytes())
    alternate["cases"].append(
        {
            **case,
            "case_id": "another",
            "screen_source": other_source.name,
            "files": [other_source.name],
        }
    )
    other = tmp_path / "family"
    freeze(alternate, tmp_path, other)
    with pytest.raises(ValueError, match="frozen protocol"):
        score(other, {**pred, "key_sha256": digest(other / "owner/key.json")})
    with pytest.raises(ValueError, match="separately submitted"):
        score(bundle, {**pred, "cases": [{**pred["cases"][0], "context": "unexplained_empirical"}]})
    with pytest.raises(ValueError, match="source ID"):
        score(
            bundle, {**pred, "cases": [{**pred["cases"][0], "source_id": "different-enrollment"}]}
        )
    family_manifest = json.loads((other / "reviewer/screen-families/all.json").read_bytes())
    assert len(family_manifest["sources"]) == 2
    assert len({r["id"] for r in family_manifest["sources"]}) == 2
    assert len({r["sha256"] for r in family_manifest["sources"]}) == 1
    # A candidate's recipe and asserted range can agree while native source mapping disagrees.
    alternate = copy.deepcopy(spec)
    wrong_range = source.name + "!B2:B13"
    alternate["cases"][0]["target"]["locator"] = wrong_range
    wrong = tmp_path / "wrong_column"
    freeze(alternate, tmp_path, wrong)
    claim = dict(candidate)
    claim.pop("replay")
    claim.pop("replay_receipt")
    claim["locator"] = wrong_range
    wrong_result = score(
        wrong,
        {
            "key_sha256": digest(wrong / "owner/key.json"),
            "cases": [{**pred["cases"][0], "matches": [claim]}],
        },
    )
    assert wrong_result["candidate_sensitivity"]["numerator"] == 0
    candidate.pop("replay_receipt")
    with pytest.raises(ValueError, match="native replay receipt"):
        score(bundle, pred)
    pred["cases"][0]["matches"] = []
    with pytest.raises(ValueError, match="all native hits"):
        score(bundle, pred)
