import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/compare_appraisal_benchmark.py"


def test_matched_comparison_replays_frozen_instructions_and_bounds_scoring():
    raw = subprocess.check_output([sys.executable, str(SCRIPT)], cwd=ROOT)
    report = json.loads(raw)
    assert report["case_count"] == 10 and report["study_group_count"] == 6
    assert len(report["comparisons"]) == 20
    assert report["candidate_plan_id"] != report["legacy_plan_id"]
    domain_set = {"data_fidelity", "design_reporting", "statistical_validity", "interpretation"}
    assert {r["track"] for r in report["comparisons"]} == {"common_input", "full_bundle"}
    assert len({(r["case_id"], r["track"]) for r in report["comparisons"]}) == 20
    assert report["candidate_file_sha256"]["scripts/compare_appraisal_benchmark.py"] == (
        hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
    )
    for row in report["comparisons"]:
        assert set(row["conditions"]) == {"A", "B", "C"}
        assert len({arm["source_manifest_sha256"] for arm in row["conditions"].values()}) == 1
        assert (
            row["conditions"]["A"]["instruction_manifest_sha256"]
            != row["conditions"]["B"]["instruction_manifest_sha256"]
        )
        for arm in row["conditions"].values():
            assert set(arm["planned_checks_by_domain"]) == domain_set
            assert arm["planned_checks_by_domain"] == {
                k: len(v) for k, v in arm["selected_check_ids"].items()
            }
        assert row["conditions"]["A"]["planned_checks_by_domain"] == {
            "data_fidelity": 3,
            "design_reporting": 7,
            "statistical_validity": 11,
            "interpretation": 7,
        }
    common, full = sorted(
        (r for r in report["comparisons"] if r["case_id"] == "fm28-03"), key=lambda r: r["track"]
    )
    assert [s["role"] for s in common["sources"]] == ["manuscript"]
    assert {s["role"] for s in full["sources"]} == {"sap", "manuscript"}
    assert "trial.prespecification" in common["conditions"]["C"]["source_role_gaps"]
    assert "trial.prespecification" not in full["conditions"]["C"]["source_role_gaps"]
    assert "trial.prespecification" in full["conditions"]["C"]["required_evidence_gaps"]
    assert report["scoring"]["human_verification_minutes"] is None
    assert report["scoring"]["material_recall"] is None
    assert report["reviewer_calls"] == 0 and report["adoption"] == "pending"
    assert b"paired_case" not in raw


def test_changed_frozen_source_is_rejected_before_comparing_conditions(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import compare_appraisal_benchmark as benchmark

    shutil.copytree(benchmark.BENCH, tmp_path / "fixture")
    monkeypatch.setattr(benchmark, "BENCH", tmp_path / "fixture")
    (benchmark.BENCH / "sources.json").write_text("{}")
    with pytest.raises(ValueError, match="Frozen benchmark input changed: sources.json"):
        benchmark.compare()
