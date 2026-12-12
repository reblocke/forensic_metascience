"""Synthetic manuscript, results export and optional verified event-count definition."""

from hashlib import sha256

from research_project.inspect_sr.records import source_version_id
from research_project.medical_review.appraisal_evidence import load_appraisal_evidence
from research_project.medical_review.records import read_json
from support.appraisal_evidence_fixtures import appraisal_trial
from support.medical_review_fixtures import write_json


def fidelity_trial(
    workspace,
    *,
    access="full",
    reported="14",
    generated="12",
    manuscript=None,
    output=None,
    method="unweighted observed count",
    capture=("Daily chart review.", "Review at discharge only."),
):
    repo = workspace[0]
    bundle_file, extraction_file = appraisal_trial(workspace, manuscript_only=True)
    bundle = read_json(bundle_file)
    report = bundle["reports"][0]["report_id"]
    private = bundle_file.parent
    bundle["documents"] = []
    bundle["appraisal_scopes"][0]["data_sources"] = ["claims", "ehr"]
    task = dict(study_id="synthetic", comparison_id="trial", endpoint_id="events")

    def source(key, role, text, name):
        p = private / "sources" / name
        p.write_text(text)
        digest = sha256(p.read_bytes()).hexdigest()
        bundle["documents"].append(
            dict(
                source_id=key,
                role=role,
                availability="supplied",
                permissions={"local_processing": True},
                sha256=digest,
                source_version_id=source_version_id(key, digest),
                path=str(p.relative_to(repo)),
                report_ids=[report],
                date_precision="unknown",
            )
        )

    source(
        "ms",
        "manuscript",
        f"By day 30 there were {reported} participants with events among 80.\n{capture[0]}\n",
        "count.txt",
    )
    src = {"source_id": "ms", "locator": "line=1"}
    row = {
        **task,
        "analysis_id": "incidence",
        "key": "abstract-incidence",
        "estimand_id": "day30",
        "arm_order": ["active"],
        "population": "assigned active arm",
        "horizon": "30 days",
        "units": "participants",
        "scale": "count",
        "adjustment": "unadjusted",
        "method": method,
        "numerator": reported,
        "denominator": "80",
        "references": [src],
        **(manuscript or {}),
    }
    specs = [
        {
            **task,
            "key": "active-window",
            "field": "outcome_measurement",
            "status": "verbatim",
            "value": capture[0],
            "references": [{"source_id": "ms", "locator": "line=2"}],
        }
    ]
    results = [row]
    if access != "manuscript":
        source(
            "out",
            "analysis_output",
            f"Participants,Denominator,Encounters\n{generated},80,14\n",
            "counts.csv",
        )
        results.append(
            {
                **row,
                "key": "table-incidence",
                "numerator": generated,
                "references": [
                    {"source_id": "out", "locator": "row=2:column=1"},
                    {"source_id": "out", "locator": "row=2:column=2"},
                ],
                **(output or {}),
            }
        )
    if access == "full":
        source(
            "sap",
            "sap",
            f"Count the first event per participant by day 30.\n{capture[1]}\n",
            "count-sap.txt",
        )
        specs.extend(
            [
                {
                    **task,
                    "key": "first-event",
                    "field": "outcome_definition",
                    "status": "verbatim",
                    "value": "Count the first event per participant by day 30.",
                    "references": [{"source_id": "sap", "locator": "line=1"}],
                },
                {
                    **task,
                    "key": "control-window",
                    "field": "outcome_measurement",
                    "status": "verbatim",
                    "value": capture[1],
                    "references": [{"source_id": "sap", "locator": "line=2"}],
                },
            ]
        )
    write_json(bundle_file, bundle)
    write_json(
        extraction_file,
        {
            "schema_version": "appraisal_extraction_v1",
            "results": results,
            "specification": specs,
            "claims": [],
        },
    )
    return (
        repo,
        bundle_file,
        extraction_file,
        *load_appraisal_evidence(repo, bundle_file, extraction_file),
    )


def mapping_review(ledger):
    return dict(
        schema_version="appraisal_mapping_review_v1",
        ledger_id=ledger["ledger_id"],
        human_identity="synthetic-reviewer",
        date="2026-12-11T12:00:00+00:00",
        source_bytes_reviewed=True,
        source_semantics_reviewed=True,
        records=[
            dict(
                record_id=r["result_id"],
                evidence_ids=r["evidence_ids"],
                disposition="source_verified",
                rationale="Synthetic mapping checked against cell and heading.",
            )
            for r in ledger["results"]
        ],
    )
