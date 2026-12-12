"""Synthetic author materials with two analyses; no private study inputs."""

from hashlib import sha256

from research_project.inspect_sr.records import source_version_id
from research_project.medical_review.records import read_json
from support.medical_review_fixtures import write_json


def appraisal_trial(workspace, *, manuscript_only=False):
    repo, original, _, _, _ = workspace
    bundle = read_json(original)
    private = original.parent
    report = bundle["reports"][0]["report_id"]
    bundle.update(
        evidence=[],
        planned_checks=[],
        documents=[],
        comparisons=[{"comparison_id": "trial", "study_id": "synthetic", "report_ids": [report]}],
        appraisal_scopes=[
            {
                "study_id": "synthetic",
                "comparison_id": "trial",
                "endpoint_id": "events",
                "design": "randomized",
                "stage": "results",
                "aim": "causal",
            }
        ],
    )
    extra = []
    manuscript = "Patients had fewer events by day 30.\nPrimary endpoint: events by day 30.\n"
    manuscript += "Crude difference -2.0 percentage points; adjusted difference +1.0.\n"

    def add(key, role, name, value, *, extension=False, available=True, **metadata):
        row = dict(
            source_id=key,
            role=role,
            report_ids=[report],
            date_precision="unknown",
            availability="referenced_but_missing",
            **metadata,
        )
        if available:
            path = private / "sources" / name
            path.write_text(value, encoding="utf-8")
            digest = sha256(path.read_bytes()).hexdigest()
            row.update(
                availability="supplied",
                path=str(path.relative_to(repo)),
                sha256=digest,
                source_version_id=source_version_id(key, digest),
                permissions={"local_processing": True},
            )
        (extra if extension else bundle["documents"]).append(row)
        return row

    add("ms", "manuscript", "appraisal.txt", manuscript)
    add("sup", "supplement", "sup.txt", "", available=False)
    if not manuscript_only:
        sap = add("sap", "sap", "sap.txt", "Primary endpoint: events by day 28.\n")
        add(
            "amend",
            "amendment",
            "amend.txt",
            "Primary endpoint: events by day 30.\n",
            extension=True,
            supersedes_source_version_id=sap["source_version_id"],
        )
        add(
            "output",
            "analysis_output",
            "table.html",
            '<table id="effect"><tr><th>Analysis</th><th>RD (pp)</th></tr>'
            "<tr><td>Crude</td><td>-2.0</td></tr><tr><td>Adjusted</td><td>-1.0</td></tr>"
            "<tr><td>Note</td><td>CI; not SD.</td></tr></table>",
        )
        add(
            "code",
            "analysis_code",
            "analysis.R",
            "stop('never execute this file')\n",
            extension=True,
        )
    bundle["appraisal_sources"] = {
        "schema_version": "appraisal_source_manifest_v1",
        "documents": extra,
    }
    name = "manuscript" if manuscript_only else "full"
    path = write_json(private / f"bundle-{name}.json", bundle)
    scope = {"study_id": "synthetic", "comparison_id": "trial", "endpoint_id": "events"}

    def ref(key, loc):
        return {"source_id": key, "locator": loc}

    ms_result = ref("ms", "line=3")
    detail = {
        "estimand_id": "risk-difference",
        "units": "percentage points",
        "horizon": "30 days",
        "scale": "risk difference",
        "arm_order": ["active", "control"],
    }
    results = [
        {
            **scope,
            **detail,
            "analysis_id": label,
            "key": label,
            "adjustment": label,
            "point_estimate": point,
            "references": [ms_result],
        }
        for label, point in [("crude", "-2.0"), ("adjusted", "+1.0")]
    ]
    specs = [
        {
            **scope,
            "field": "outcome_definition",
            "status": "verbatim",
            "value": "Primary endpoint: events by day 30.",
            "references": [ref("ms", "line=2")],
        }
    ]
    if not manuscript_only:
        specs.append(
            {
                **scope,
                "field": "outcome_definition",
                "status": "conflict",
                "value": "28 days vs 30 days",
                "references": [ref("sap", "line=1"), ref("amend", "line=1")],
            }
        )
        results.append(
            {
                **results[-1],
                "key": "adjusted-output",
                "point_estimate": "-1.0",
                "references": [
                    ref("output", "html:effect:row=3:column=2"),
                    ref("output", "html:effect:row=4:column=2"),
                ],
            }
        )
    claims = [
        {
            **scope,
            "key": "central",
            "text": "Patients had fewer events by day 30.",
            "category": "effect",
            "certainty": "definitive",
            "references": [ref("ms", "line=1")],
            "result_keys": ["crude", "adjusted"],
            "link_status": "ambiguous",
        }
    ]
    extraction = {
        "schema_version": "appraisal_extraction_v1",
        "specification": specs,
        "results": results,
        "claims": claims,
    }
    return path, write_json(private / f"extraction-{name}.json", extraction)
