import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from support.appraisal_fidelity_fixtures import fidelity_trial, mapping_review
from support.medical_review_fixtures import write_json

from research_project.medical_review.appraisal_fidelity import assess_fidelity


def compare(data, inputs=None):
    repo, _, _, bundle, plan, ledger = data
    return assess_fidelity(repo, bundle, plan, ledger, inputs=inputs)


def test_manuscript_alone_then_output_and_plan_definition(workspace):
    limited = compare(fidelity_trial(workspace, access="manuscript"))["observations"][0]
    assert limited["state"] == "unassessed"
    data = fidelity_trial(workspace)
    out = compare(data, {"mapping_review": mapping_review(data[-1])})
    item = out["observations"][0]
    assert item["state"] == "discrepant" and item["subject_key"] == limited["subject_key"]
    assert "14" in item["problem"] and "12" in item["problem"]
    assert "first event per participant" in item["repair"]
    assert item["human_input_review"] == "source_verified"
    assert {e["source_id"] for e in item["locations"]} == {"ms", "out", "sap"}
    assert item["deterministic_result"]["qualified_method_result"] is False
    assert compare(data)["observations"][0]["human_input_review"] == "proposed"


@pytest.mark.parametrize(
    "change",
    [
        {"arm_order": ["control"]},
        {"units": "encounters"},
        {"adjustment": "adjusted"},
        {"horizon": "90 days"},
        {"interval_type": "SD"},
        {"population": "complete cases"},
    ],
)
def test_semantic_mismatch_is_ambiguous(workspace, change):
    opt = {"interval_type": "CI"} if "interval_type" in change else None
    item = compare(fidelity_trial(workspace, manuscript=opt, output=change))["observations"][0]
    assert item["state"] == "uncertain"


def test_clean_control_and_proposed_state(workspace):
    data = fidelity_trial(workspace, reported="12")
    assert compare(data)["observations"][0]["state"] == "uncertain"
    assert (
        compare(data, {"mapping_review": mapping_review(data[-1])})["observations"][0]["state"]
        == "supported"
    )


def test_measurement_differences_do_not_establish_confounding(workspace):
    data = fidelity_trial(workspace)
    results = compare(
        data,
        {
            "measurement_pairs": [
                {
                    "topic": "surveillance",
                    "first": "active-window",
                    "second": "control-window",
                    "subject": "event-ascertainment",
                }
            ]
        },
    )["observations"]
    m = next(x for x in results if x["check_id"] == "rwd.capture")
    assert m["state"] == "uncertain" and "Daily chart review" in m["problem"]
    assert "direction" in m["consequence"] and len(m["evidence_ids"]) == 2


def test_rejects_stale_ledger_and_unknown_method_reference(workspace):
    data = fidelity_trial(workspace)
    damaged = copy.deepcopy(data[-1])
    damaged["results"][0]["numerator"] = "100"
    with pytest.raises(ValueError, match="ledger"):
        compare([*data[:-1], damaged])
    with pytest.raises(ValueError):
        compare(data, {"method_handoffs": [{"qualified": True}]})
    assert compare(data)["forensic_screening"] == "not_requested"


def test_fidelity_cli(workspace):
    data = fidelity_trial(workspace)
    repo, path, extraction = data[:3]
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "src/research_project", repo / "src/research_project")
    script = repo / "scripts/medical_review.py"
    script.parent.mkdir()
    shutil.copy(root / "scripts/medical_review.py", script)
    inputs = write_json(path.parent / "fidelity.json", {"mapping_review": mapping_review(data[-1])})
    raw = subprocess.check_output(
        [
            sys.executable,
            str(script),
            "appraisal-fidelity",
            "--bundle",
            str(path),
            "--input",
            str(extraction),
            "--checks",
            str(inputs),
            "--offline",
        ],
        cwd=repo,
    )
    assert json.loads(raw)["observations"][0]["state"] == "discrepant"


def test_same_manuscript_denominator_difference_persists_after_output(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    ids = []
    for access in ("manuscript", "full"):
        repo, path, extract, *_ = fidelity_trial(workspace, access=access)
        bundle = read_json(path)
        doc = bundle["documents"][0]
        source = repo / doc["path"]
        source.write_text(
            source.read_text() + "By day 30 there were 14 participants with events among 100.\n"
        )
        doc["sha256"] = sha256(source.read_bytes()).hexdigest()
        doc["source_version_id"] = source_version_id(doc["source_id"], doc["sha256"])
        write_json(path, bundle)
        rows = read_json(extract)
        for r in rows["results"]:
            r["raw_label"] = "participants under observation"
        rows["results"].insert(
            1,
            {
                **rows["results"][0],
                "key": "body-incidence",
                "denominator": "100",
                "references": [{"source_id": "ms", "locator": "line=3"}],
            },
        )
        write_json(extract, rows)
        docs = load_appraisal_evidence(repo, path, extract)
        obs = assess_fidelity(repo, *docs)["observations"]
        assert len(obs) == 1 and obs[0]["state"] == "discrepant"
        assert "denominator 80 versus 100" in obs[0]["problem"]
        ids.append(obs[0]["subject_key"])
        if access == "full":
            assert any(e["source_id"] == "out" for e in obs[0]["locations"])
    assert ids[0] == ids[1]


def test_decimal_precision_and_different_effect_scales(workspace):
    from support.appraisal_evidence_fixtures import appraisal_trial

    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    repo = workspace[0]
    path, extract = appraisal_trial(workspace)
    records = read_json(extract)
    for r in records["results"]:
        r.update(population="randomized", method="risk difference", precision=1)
    write_json(extract, records)
    obs = assess_fidelity(repo, *load_appraisal_evidence(repo, path, extract))["observations"]
    adjusted = next(r for r in obs if r["subject_key"] == "result:adjusted")
    assert adjusted["state"] == "discrepant" and "+1.0 versus -1.0" in adjusted["problem"]
    # Exact boundary overlap (2.0 +/- 0.05 and 2.10 +/- 0.005 do not overlap).
    from research_project.medical_review.appraisal_fidelity import _different_fields

    assert _different_fields({"point_estimate": "−2.0"}, {"point_estimate": "-2.0"}) == ([], [])
    b = {"point_estimate": "2.04", "precision": 2}
    assert _different_fields({"point_estimate": "2.0", "precision": 1}, b) == ([], [])
    assert _different_fields(
        {"point_estimate": "2.0", "precision": 1}, {**b, "point_estimate": "2.10"}
    )[0]
    records["results"][-1]["units"] = "percent"
    write_json(extract, records)
    obs = assess_fidelity(repo, *load_appraisal_evidence(repo, path, extract))["observations"]
    assert next(r for r in obs if r["subject_key"] == "result:adjusted")["state"] == "uncertain"


def test_percentage_uses_original_calculator_and_separate_input_state(workspace):
    data = fidelity_trial(workspace)
    args = {
        "arithmetic": [
            {"kind": "percentage", "subject": "day30-risk", "result_keys": ["abstract-incidence"]}
        ]
    }
    res = compare(data, args)["observations"][-1]
    assert res["deterministic_result"]["metrics"]["percentage"]["value"] == "17.5"
    assert res["deterministic_result"]["qualified_method_result"] is False
    assert res["state"] == "uncertain"
    checked = compare(data, {**args, "mapping_review": mapping_review(data[-1])})["observations"][
        -1
    ]
    assert checked["human_input_review"] == "source_verified" and checked["state"] == "supported"
    other = fidelity_trial(workspace, manuscript={"adjustment": "adjusted"})
    assert compare(other, args)["observations"][-1]["state"] == "unassessed"


def test_missing_zero_unsupported_visual_and_excluded_sources(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    repo, path, extract, *_ = fidelity_trial(workspace, access="manuscript", reported="0")
    b = read_json(path)
    base = {**b["documents"][0], "source_id": "vis", "role": "analysis_output"}
    f = path.parent / "sources/vis.pdf"
    f.write_bytes(b"not a PDF")
    sha = sha256(f.read_bytes()).hexdigest()
    b["documents"].append(
        {
            **base,
            "path": str(f.relative_to(repo)),
            "sha256": sha,
            "source_version_id": source_version_id("vis", sha),
        }
    )
    b["documents"].append(
        {
            "source_id": "raw",
            "role": "analysis_output",
            "report_ids": base["report_ids"],
            "availability": "excluded_by_permission",
            "date_precision": "unknown",
        }
    )
    write_json(path, b)
    result = assess_fidelity(repo, *load_appraisal_evidence(repo, path, extract))
    assert result["observations"][0]["state"] == "unassessed"
    statuses = {r["source_id"]: r["status"] for r in result["coverage"]}
    assert statuses["vis"] == "cannot_verify" and statuses["raw"] == "unavailable"


def test_measurement_topics_claims_lag_and_missingness(workspace):
    for topic, quotes in {
        "claims_runout": (
            "Active-arm paid claims matured for 30 days.",
            "Control-arm payments matured for 90 days.",
        ),
        "coverage": (
            "Active-arm benefits ended at disenrollment.",
            "Control benefits were observed to day 30.",
        ),
        "absence": (
            "No test result was available.",
            "The scheduled test confirmed a negative result.",
        ),
        "count_unit": (
            "The active column counts encounters.",
            "The control column counts unique people.",
        ),
    }.items():
        data = fidelity_trial(workspace, capture=quotes)
        row = compare(
            data,
            {
                "measurement_pairs": [
                    {
                        "topic": topic,
                        "first": "active-window",
                        "second": "control-window",
                        "subject": "follow-up",
                    }
                ]
            },
        )["observations"][-1]
        assert row["state"] == "uncertain" and row["check_id"] in {
            "rwd.capture",
            "rwd.denominators",
        }


def test_two_arm_and_flow_reference_values(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    repo, path, extract, *_ = fidelity_trial(workspace, access="manuscript", reported="8")
    b = read_json(path)
    d = b["documents"][0]
    f = repo / d["path"]
    f.write_text(f.read_text() + "Control events 16 among 80.\nTotal events 24.\n")
    d["sha256"] = sha256(f.read_bytes()).hexdigest()
    d["source_version_id"] = source_version_id(d["source_id"], d["sha256"])
    write_json(path, b)
    x = read_json(extract)
    a = x["results"][0]
    a["population"] = "randomized"
    x["results"].extend(
        [
            {
                **a,
                "key": "control",
                "numerator": "16",
                "arm_order": ["control"],
                "references": [{"source_id": "ms", "locator": "line=3"}],
            },
            {
                **a,
                "key": "total",
                "numerator": "24",
                "denominator": None,
                "arm_order": ["total"],
                "references": [{"source_id": "ms", "locator": "line=4"}],
            },
        ]
    )
    write_json(extract, x)
    docs = load_appraisal_evidence(repo, path, extract)
    out = assess_fidelity(
        repo,
        *docs,
        inputs={
            "arithmetic": [
                {
                    "kind": "binary_risk_contrast",
                    "result_keys": [a["key"], "control"],
                    "subject": "events",
                    "nnt": "adverse_event",
                },
                {
                    "kind": "participant_flow",
                    "result_keys": ["total", a["key"], "control"],
                    "subject": "event-counts",
                    "mutually_exclusive": True,
                },
            ]
        },
    )
    binary, flow = [
        o["deterministic_result"]
        for o in out["observations"]
        if o["subject_key"].startswith("arithmetic:")
    ]
    assert binary["metrics"]["risk_ratio"]["value"] == "0.5"
    assert binary["metrics"]["risk_difference"]["value"] == "-0.1"
    assert binary["metrics"]["odds_ratio"]["value"].startswith("0.444444")
    assert binary["absolute_risk_reciprocal"]["rounded_up"] == "10"
    assert flow["metrics"]["accounting_difference"]["value"] == "0"


def test_forensic_scale_does_not_activate_a_test(workspace):
    out = compare(
        fidelity_trial(workspace),
        {
            "forensic_scope": [
                {"method_id": "scrutiny_grim_map", "result_key": "abstract-incidence"}
            ]
        },
    )
    assert out["forensic_scope"][0]["applicability"] == "unresolved"
    assert out["forensic_scope"][0]["execution"] == "not_requested"


@pytest.mark.native_r
def test_read_only_link_to_actual_native_wald_comparison(workspace):
    import os
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import PRIVATE_RUNS, read_json
    from research_project.summary_reconciliation import bind_evidence

    if not shutil.which("Rscript") and os.environ.get("FORENSICS_REQUIRE_R_INTEGRATION") != "1":
        pytest.skip("Native R is unavailable")
    repo, path, extract, *_ = fidelity_trial(workspace, access="manuscript")
    b = read_json(path)
    d = b["documents"][0]
    f = repo / d["path"]
    line = "Adjusted OR 7.65; two-sided Wald 95% CI 2.04 to 28.76; Wald P 0.030."
    f.write_text(line + "\n")
    d["sha256"] = sha256(f.read_bytes()).hexdigest()
    d["source_version_id"] = source_version_id(d["source_id"], d["sha256"])
    write_json(path, b)
    x = read_json(extract)
    row = x["results"][0]
    for field in ("numerator", "denominator"):
        row.pop(field)
    row.update(
        point_estimate="7.65",
        lower="2.04",
        upper="28.76",
        interval_level="95",
        interval_type="CI",
        sidedness="two-sided",
        p_value="0.030",
        test="Wald",
        scale="odds ratio",
        units="odds ratio",
        adjustment="adjusted",
        method="logistic",
    )
    x["specification"] = []
    write_json(extract, x)
    docs = load_appraisal_evidence(repo, path, extract)
    src = {k: d[k] for k in ("source_id", "path", "sha256")}
    src["format"] = "text"
    req = {
        "request_id": "wald",
        "check": "wald_consistency",
        "assumption_status": "declared",
        "population": row["population"],
        "timepoint": row["horizon"],
        "orientation": "active versus control",
        "predictor_coding": "binary",
        "adjustment": "adjusted",
        "weighting": "unweighted",
        "estimator": "logistic",
        "se_method": "wald_2x2",
        "ci_method": "wald",
        "test_method": "wald",
        "reported": {"or": "7.65", "lower": "2.04", "upper": "28.76", "p": "0.030"},
        "evidence": [bind_evidence(src, "line=1", line)],
    }
    original = write_json(
        path.parent / "native-requests.json",
        {"schema_version": "summary_reconciliation_v1", "sources": [src], "requests": [req]},
    )
    root = Path(__file__).resolve().parents[2]
    for name in ("R/summary_reconciliation.R", "scripts/run_summary_reconciliation.R"):
        dest = repo / name
        dest.parent.mkdir(exist_ok=True)
        shutil.copy(root / name, dest)
    shutil.copytree(root / "src/research_project", repo / "src/research_project")
    dest = PRIVATE_RUNS / "synthetic/summary"
    code = (
        "from pathlib import Path;"
        "from research_project.summary_reconciliation import run_reconciliation;"
        "import sys;run_reconciliation(Path(sys.argv[1]),Path(sys.argv[2]),Path.cwd())"
    )
    subprocess.run(
        [sys.executable, "-c", code, str(original), str(repo / dest)],
        cwd=repo,
        env={**os.environ, "PYTHONPATH": str(repo / "src")},
        check=True,
        capture_output=True,
    )
    selection = {
        "native_summaries": [{"run": str(dest), "request_id": "wald", "result_key": row["key"]}]
    }
    native = assess_fidelity(repo, *docs, inputs=selection)["native_summaries"][0]
    assert (
        native["result"]["status"] == "incompatible" and native["qualified_method_result"] is False
    )
    (repo / dest / "reconciliation_results.json").write_text("{}")
    with pytest.raises(ValueError, match="hash"):
        assess_fidelity(repo, *docs, inputs=selection)


def test_direct_manuscript_repeated_denominator_without_extraction(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    repo, path, _, *_ = fidelity_trial(workspace, access="manuscript")
    bundle = read_json(path)
    d = bundle["documents"][0]
    file = repo / d["path"]

    def check(first, second):
        file.write_text("Abstract: " + first + "\nTable 2: " + second + "\n")
        d["sha256"] = sha256(file.read_bytes()).hexdigest()
        d["source_version_id"] = source_version_id(d["source_id"], d["sha256"])
        write_json(path, bundle)
        return assess_fidelity(repo, *load_appraisal_evidence(repo, path))["observations"]

    one = "16 events among 120 intervention participants with observed day-30 outcome."
    two = one.replace("120", "100")
    item = check(one, two)[0]
    assert item["state"] == "discrepant" and {e["locator"] for e in item["locations"]} == {
        "line=1",
        "line=2",
    }
    assert "120" in item["problem"] and "100" in item["problem"]
    assert not check(one, one)
    assert not check(one, two.replace("intervention", "control"))
    assert not check(one, two.replace("day-30", "day-60"))
    a = "At day 30, 16 of 120 randomized participants in the intervention arm had a readmission."
    assert check(a, a.replace("120", "100"))[0]["state"] == "discrepant"
    b = "16 of 120 participants had a readmission."
    assert check(b, b.replace("120", "100"))[0]["state"] == "uncertain"


def test_source_only_and_verified_repair_keep_the_same_subject(workspace):
    from hashlib import sha256

    from research_project.inspect_sr.records import source_version_id
    from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
    from research_project.medical_review.records import read_json

    subjects = []
    for revision, numerator in ((1, "14"), (2, "12")):
        repo, path, extract, *_ = fidelity_trial(workspace, reported=numerator, generated="12")
        bundle = read_json(path)
        bundle["revision"] = revision
        manuscript = bundle["documents"][0]
        source = repo / manuscript["path"]
        basis = "intervention participants with observed day-30 outcome"
        source.write_text(
            f"Abstract: {numerator} events among 80 {basis}.\n"
            f"Table 2: 12 events among 80 {basis}.\n"
        )
        manuscript["sha256"] = sha256(source.read_bytes()).hexdigest()
        manuscript["source_version_id"] = source_version_id("ms", manuscript["sha256"])
        write_json(path, bundle)
        extraction = read_json(extract)
        extraction["specification"] = []
        abstract, output = extraction["results"]
        table = {
            **abstract,
            "key": "manuscript-table",
            "numerator": "12",
            "references": [{"source_id": "ms", "locator": "line=2"}],
        }
        extraction["results"] = [abstract, table, output]
        write_json(extract, extraction)
        raw = assess_fidelity(repo, *load_appraisal_evidence(repo, path))["observations"]
        if revision == 1:
            assert len(raw) == 1 and raw[0]["state"] == "discrepant"
            subjects.append(raw[0]["subject_key"])
        else:
            assert raw == []
        docs = load_appraisal_evidence(repo, path, extract)
        checked = assess_fidelity(repo, *docs, inputs={"mapping_review": mapping_review(docs[-1])})
        [item] = checked["observations"]
        assert item["state"] == ("discrepant" if revision == 1 else "supported")
        subjects.append(item["subject_key"])
    assert len(set(subjects)) == 1
