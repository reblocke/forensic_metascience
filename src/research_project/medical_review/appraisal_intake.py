"""Stage explicitly named local manuscript sources in the existing private study directory."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from research_project.inspect_sr.records import source_version_id

from .appraisal_sources import MAX_BYTES
from .bundle import _study_scope, validate_bundle
from .records import content_hash, private_path


def _published_file(repo, scope, relative, raw):
    """Make a completed file visible atomically, reusing only identical bytes."""
    destination = private_path(repo, scope / relative, scope)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent) as pending:
        pending.write(raw)
        pending.flush()
        try:
            os.link(pending.name, destination)
        except FileExistsError:
            if destination.read_bytes() != raw:
                raise ValueError(
                    "Immutable appraisal input conflicts with existing file."
                ) from None
    return destination


def prepare_manuscript(
    repo: Path,
    study: str,
    manuscript: Path,
    *,
    protocol=None,
    sap=None,
    supplement=None,
    analysis_output=None,
    design="unknown",
    stage="unknown",
    revision=1,
):
    """Create an immutable, single-report bundle from operator-selected files for local use."""
    repo = repo.resolve()
    bundle = {
        "schema_version": "medical_review_bundle_v1",
        "study_id": study,
        "revision": revision,
        "upstream_paper_id": study,
        "studies": [{"study_id": study, "trial_id": None}],
        "reports": [{"report_id": study, "study_ids": [study], "mapping_reviewed": True}],
        "documents": [],
        "evidence": [],
        "planned_checks": [],
        "appraisal_scopes": [{"study_id": study, "design": design, "stage": stage}],
    }
    scope = _study_scope(bundle)
    if type(revision) is not int or revision < 1:
        raise ValueError("Supply a positive manuscript revision.")
    roles = [
        ("manuscript", manuscript),
        ("supplement", supplement),
        ("protocol", protocol),
        ("sap", sap),
        ("analysis_output", analysis_output),
    ]
    size = 0
    for role, source in roles:
        if source is None:
            continue
        path = Path(source)
        if path.is_symlink() or not path.is_file():
            raise ValueError("Each supplied source must name a local regular file.")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES - size + 1)
        size += len(raw)
        if size > MAX_BYTES:
            raise ValueError("Source files exceed the offline appraisal intake limit.")
        digest = hashlib.sha256(raw).hexdigest()
        suffix = path.suffix.lower()
        if suffix not in {".pdf", ".docx", ".htm", ".html", ".txt", ".md", ".csv", ".tsv", ".json"}:
            raise ValueError("Unsupported manuscript or supporting document format.")
        stored = _published_file(repo, scope, Path("intake/sources") / (digest + suffix), raw)
        bundle["documents"].append(
            {
                "source_id": role,
                "role": role,
                "source_version_id": source_version_id(role, digest),
                "sha256": digest,
                "path": stored.relative_to(repo).as_posix(),
                "report_ids": [study],
                "availability": "supplied",
                "permissions": {"classification": "private", "local_processing": True},
                "date": None,
                "date_precision": "unknown",
            }
        )
    validate_bundle(repo, bundle)
    return _published_file(
        repo,
        scope,
        Path("intake/bundles") / (content_hash(bundle) + ".json"),
        (json.dumps(bundle, indent=2, sort_keys=True) + "\n").encode(),
    )
