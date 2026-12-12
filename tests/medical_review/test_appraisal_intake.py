from pathlib import Path

import pytest
from support.medical_review_fixtures import create_workspace

from research_project.medical_review.appraisal_intake import prepare_manuscript
from research_project.medical_review.bundle import load_bundle

ROOT = Path(__file__).resolve().parents[2]


def test_external_explicit_sources_are_snapshotted_once_and_revisions_survive(tmp_path):
    repo, *_ = create_workspace(tmp_path, ROOT)
    text = tmp_path / "manuscript.txt"
    text.write_text("Enrollment was 60.\n")
    output = tmp_path / "counts.csv"
    output.write_text("population,n\nrandomized,60\n")
    first = prepare_manuscript(repo, "test-study", text)
    full = prepare_manuscript(repo, "test-study", text, analysis_output=output)
    assert prepare_manuscript(repo, "test-study", text) == first
    a, _ = load_bundle(repo, first)
    b, _ = load_bundle(repo, full)
    assert a["documents"][0] == b["documents"][0]
    assert len(b["documents"]) == 2 and a["revision"] == 1
    text.write_text("Enrollment was 61.")
    third = prepare_manuscript(repo, "test-study", text, revision=2)
    assert load_bundle(repo, third)[0]["documents"][0]["sha256"] != a["documents"][0]["sha256"]
    assert load_bundle(repo, first)[0] == a


def test_directory_and_raw_participant_input_have_no_discovery_path(tmp_path):
    repo, *_ = create_workspace(tmp_path, ROOT)
    with pytest.raises(ValueError, match="regular file"):
        prepare_manuscript(repo, "demo", tmp_path)
    with pytest.raises(ValueError):
        prepare_manuscript(repo, "../demo", tmp_path)
