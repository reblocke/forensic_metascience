"""End-to-end publication, version, and cell-range binding across a valid replay."""

import json

import pytest
from test_integrity_audit import dump, invoke, ref, replay_case, sha


def assessment_fixture(tmp_path, multiple=False):
    from research_project.integrity_screen import _sources

    screen, review, source = replay_case(tmp_path)
    native = json.loads(screen.read_bytes())
    if multiple:
        manifest = tmp_path / "collection.json"
        frozen = json.loads(manifest.read_bytes())
        second = {"id": "b", "article_id": "other", "version": "v2", "path": None}
        frozen["sources"].append(second)
        dump(manifest, frozen)
        native["sources"].extend(_sources({"sources": [second]}, tmp_path))
        native.update(status="partial", manifest_sha256=sha(manifest))
        dump(screen, native)
    dump(
        review,
        {
            **json.loads(review.read_bytes()),
            "locator": "observations.csv!A2:A13",
            "screen_sha256": sha(screen),
        },
    )
    replay = tmp_path / "replay.json"
    invoke("replay", "--screen", screen, "--review", review, "--out", replay)
    row = {
        "method": "rng",
        "claim": "Synthetic test column",
        "disclosure": "Declared simulation",
        "alternatives": [],
        "consequence": "No clinical consequence",
        "disposition": "unreviewed",
        "replay": ref(replay),
        "evidence": [ref(source, locator="A2:A13")],
    }
    return {"study_id": "review-1", "checks": [row]}, screen


@pytest.mark.parametrize("explicit", [False, True])
def test_multistudy_replay_requires_correct_explicit_scope(tmp_path, explicit):
    request, screen = assessment_fixture(tmp_path, multiple=True)
    if explicit:
        request["screen"] = ref(screen)
    p = tmp_path / "request.json"
    for label, fields in (
        ("absent", {}),
        ("wrong-article", {"article_id": "other", "version": "v2"}),
        ("wrong-version", {"article_id": "test", "version": "v2"}),
        ("incomplete", {"article_id": "test"}),
    ):
        dump(p, {**request, **fields})
        error = invoke("assess", "--input", p, "--out", tmp_path / label, success=False)
        assert "article" in error.lower() or "version" in error.lower()
    dump(p, {**request, "article_id": "test", "version": "synthetic"})
    output = tmp_path / "good"
    invoke("assess", "--input", p, "--out", output)
    record = json.loads((output / "assessment.json").read_bytes())
    assert record["article_id"] == "test" and record["version"] == "synthetic"
    assert record["checks"][0]["adjudication"] == "pending human review"
    assert record["reviewer"] is None
    assert "observations.csv!A2:A13" in (output / "appendix.md").read_text()
    assert "test" in (output / "appendix.md").read_text()


def test_citations_need_same_hash_and_exact_original_range(tmp_path):
    request, _ = assessment_fixture(tmp_path)
    row = request["checks"][0]
    row["disposition"] = "explained"
    row["alternatives"] = ["Published measurement precision"]
    p = tmp_path / "request.json"
    dump(p, request)
    assert "reviewer" in invoke("assess", "--input", p, "--out", tmp_path / "owner", success=False)
    request["reviewer"] = "synthetic investigator"
    for label, locator in (
        ("shift", "A3:A14"),
        ("file", "different.csv!A2:A13"),
        ("label", "Figure 1A"),
    ):
        row["evidence"][0]["locator"] = locator
        dump(p, request)
        assert "locator" in invoke("assess", "--input", p, "--out", tmp_path / label, success=False)
    row["evidence"][0]["locator"] = "observations.csv!A2:A13"
    dump(p, request)
    out = tmp_path / "matched"
    invoke("assess", "--input", p, "--out", out)
    receipt = json.loads((out / "assessment.json").read_bytes())
    assert receipt["article_id"] == "test" and receipt["version"] == "synthetic"
    assert receipt["checks"][0]["adjudication"] == "supplied reviewer disposition"
