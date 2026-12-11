"""Synthetic verification run exercising the ordinary import and verification paths."""

from support.claim_interval_fixtures import attach_claim_fixture
from support.medical_review_fixtures import write_json

from research_project.medical_review.audit import verify_review
from research_project.medical_review.importer import import_reviewer


def interval_run(workspace, **kwargs):
    repo, bundle_path, incoming, _, upstream = workspace
    request = attach_claim_fixture(workspace, **kwargs)
    write_json(incoming, {**upstream, "findings": []})
    source = import_reviewer(repo, bundle_path, incoming, profiles=["clinical_trial"])
    verification = write_json(
        bundle_path.with_name("interval-verification.json"),
        {
            "schema_version": "medical_verification_input_v2",
            "counterevidence": [],
            "numeric_requests": [],
            "claim_intervals": [request],
        },
    )
    return verify_review(repo, source, verification)
