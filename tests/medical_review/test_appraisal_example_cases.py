"""Check the supported method and unanswered question in the public fictional example."""

from research_project.medical_review.appraisal_cli import appraise
from research_project.medical_review.appraisal_example import stage_example
from research_project.medical_review.appraisal_report import load_review_snapshot


def citations(row, evidence):
    return {(evidence[key]["source_id"], evidence[key]["locator"]) for key in row["evidence_ids"]}


def test_method_and_external_capture_in_both_evidence_sets(workspace):
    repo = workspace[0]
    manuscripts = []
    for supporting in (False, True):
        bundle, extract = stage_example(repo, supporting=supporting, corrected=False)
        run = appraise(repo, bundle, extraction=extract)
        review = load_review_snapshot(repo, run)
        sources = {source["source_id"]: source for source in review["sources"]}
        manuscripts.append(sources["manuscript"]["sha256"])
        issues = {row["subject_key"]: row for row in review["issues"]}
        evidence = {row["evidence_id"]: row for row in review["evidence"]}

        method = issues["spending_mean/result/mean-spending"]
        assert (method["check_id"], method["state"]) == (
            "inference.procedure_estimand",
            "supported",
        )
        assert method["endpoint_id"] == "spending-day30"
        assert citations(method, evidence) >= {("manuscript", f"line={n}") for n in (7, 8, 9)}
        assert len(method["result_ids"]) == 1
        assert {p["input_verification"] for p in method["proposals"]} == {"proposed"}
        assert all(not p["qualified_method_result"] for p in method["proposals"])

        unknown = issues["count/outside-hospital-events"]
        assert unknown["state"] == "unassessed"
        assert unknown["endpoint_id"] == "day30"
        assert not unknown["result_ids"]
        assert citations(unknown, evidence) == {
            ("manuscript", "line=10"),
            ("manuscript", "line=11"),
        }
        assert sources["outside-hospital-encounters"]["availability"] == "inaccessible"
        assert issues["count/events-recorded"]["state"] == "supported"
        assert any(
            i["check_id"] == "core.source_consistency" and i["state"] == "discrepant"
            for i in review["issues"]
        )
        report = (run / "reports/appraisal/review.md").read_text()
        assert "participant-level bootstrap" in report
        assert "recorded only outside the study hospital" in report
        assert review["model_calls"] == 0

    assert manuscripts[0] == manuscripts[1]
