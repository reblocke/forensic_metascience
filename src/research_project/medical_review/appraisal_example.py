"""Stage a fictional manuscript, its supporting sources and one corrected revision."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from research_project.inspect_sr.records import source_version_id

from .appraisal_intake import _published_file
from .records import PRIVATE_SOURCES, content_hash

STUDY = "synthetic-appraisal-example"
SUBJECT = {"study_id": STUDY, "comparison_id": "assigned", "endpoint_id": "day30"}
CLAIM = "Sixteen intervention participants had an event recorded by day 30."


def stage_example(repo, *, supporting, corrected):
    boundary = PRIVATE_SOURCES / STUDY
    documents = []

    def source(key, role, text):
        raw = text.encode()
        digest = hashlib.sha256(raw).hexdigest()
        path = _published_file(repo, boundary, Path("example/sources") / (digest + ".txt"), raw)
        documents.append(
            {
                "source_id": key,
                "role": role,
                "source_version_id": source_version_id(key, digest),
                "sha256": digest,
                "path": path.relative_to(repo).as_posix(),
                "report_ids": ["report"],
                "availability": "supplied",
                "date_precision": "unknown",
                "permissions": {"classification": "synthetic", "local_processing": True},
            }
        )

    basis = "intervention participants with observed day-30 outcome"
    denominator = "100" if corrected else "120"
    source(
        "manuscript",
        "manuscript",
        "Fictional randomized trial of follow-up strategies.\n"
        f"Abstract: 16 events among {denominator} {basis}.\n"
        f"Table 2: 16 events among 100 {basis}.\n" + CLAIM + "\n"
        "Events were ascertained from the study hospital's electronic records.\n"
        "The analysis describes observed counts by randomized arm.\n",
    )
    if supporting:
        source(
            "sap",
            "sap",
            "Summarize each participant's first recorded event within 30 days.\n"
            "Report the denominator with an observed day-30 outcome.\n",
        )
        source("output", "analysis_output", f"16 events among 100 {basis}.\n")
    bundle = {
        "schema_version": "medical_review_bundle_v1",
        "study_id": STUDY,
        "revision": 2 if corrected else 1,
        "studies": [{"study_id": STUDY, "trial_id": None}],
        "reports": [{"report_id": "report", "study_ids": [STUDY], "mapping_reviewed": True}],
        "comparisons": [{"comparison_id": "assigned", "study_id": STUDY, "report_ids": ["report"]}],
        "appraisal_scopes": [
            {
                **SUBJECT,
                "design": "randomized",
                "aim": "descriptive",
                "stage": "results",
                "data_sources": ["ehr"],
            }
        ],
        "documents": documents,
        "evidence": [],
        "upstream_paper_id": STUDY,
        "planned_checks": [],
    }

    def ref(source_id, line):
        return {"source_id": source_id, "locator": f"line={line}"}

    common = {
        **SUBJECT,
        "analysis_id": "observed",
        "estimand_id": "day30-events",
        "scale": "count",
        "units": "participants",
        "arm_order": ["intervention"],
        "population": "assigned intervention participants",
        "horizon": "30 days",
        "adjustment": "unadjusted",
        "method": "unweighted observed count",
        "raw_label": basis,
        "numerator": "16",
    }
    results = [
        {
            **common,
            "key": "abstract",
            "denominator": denominator,
            "references": [ref("manuscript", 2)],
        },
        {**common, "key": "table", "denominator": "100", "references": [ref("manuscript", 3)]},
    ]
    specs = [
        {
            **SUBJECT,
            "key": "capture",
            "field": "outcome_measurement",
            "status": "verbatim",
            "value": "Events were ascertained from the study hospital's electronic records.",
            "references": [ref("manuscript", 5)],
        }
    ]
    if supporting:
        results.append(
            {**common, "key": "export", "denominator": "100", "references": [ref("output", 1)]}
        )
        specs.append(
            {
                **SUBJECT,
                "key": "planned-definition",
                "field": "outcome_definition",
                "status": "verbatim",
                "value": "Summarize each participant's first recorded event within 30 days.",
                "references": [ref("sap", 1)],
            }
        )
    extraction = {
        "schema_version": "appraisal_extraction_v1",
        "specification": specs,
        "results": results,
        "claims": [
            {
                **SUBJECT,
                "analysis_id": "observed",
                "key": "events-recorded",
                "text": CLAIM,
                "category": "description",
                "certainty": "reported",
                "link_status": "matched",
                "result_keys": ["table"],
                "references": [ref("manuscript", 4)],
            }
        ],
    }

    def store(label, obj):
        return _published_file(
            repo,
            boundary,
            Path("example") / label / (content_hash(obj) + ".json"),
            (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode(),
        )

    return store("bundles", bundle), store("extractions", extraction)
