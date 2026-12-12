# Import manuscript evidence offline

List the files you authorize in a private medical bundle under
`data/private/medical_reviews/<study>/`. The bundle identifies each file by
role, SHA-256, version and report. To include an amendment, analysis code,
data dictionary, analysis table or figure, add `appraisal_sources` with
`schema_version: appraisal_source_manifest_v1` and a `documents` list using the
same file, permission, date, lineage and report fields. A missing supplement
takes an availability state and has no file path. Only manifest files are read.
Code is indexed as text.

Run the command once to inspect source units and coverage. Add the optional
extraction file to propose study facts, results and claims.

```sh
uv run --offline --locked python scripts/medical_review.py appraisal-evidence \
  --offline --bundle data/private/medical_reviews/example/bundle.json
uv run --offline --locked python scripts/medical_review.py appraisal-evidence \
  --offline --bundle data/private/medical_reviews/example/bundle.json \
  --input data/private/medical_reviews/example/extraction.json
```

The printed directory contains the private Markdown report, the routed plan and
`ledger.json`. The ledger records source versions, a source index, the study
context, proposed specification fields, results, claims and coverage. A repeat
with identical inputs verifies and reuses the existing snapshot. A changed
source needs its own version and a new snapshot.

Use `appraisal_extraction_v1` with optional `specification`, `results` and
`claims` arrays. Each observation declares a study and its applicable
comparison, endpoint and analysis. Index references identify an evidence ID or
a source ID and locator. Add `source_version_id` when a locator could refer to
more than one version. Example locators include `line=2`, `page=4`,
`row=2:column=1` for CSV, and `html:effect:row=3:column=2` for an HTML cell.
Word notes use locators such as `footnote=4:paragraph=1`. Word coverage remains partial because images, layout and other document parts require inspection. The PDF page number is one-based. An empty page or an unreadable figure
requires inspection of the original. Text extraction cannot verify visual
layout, statistical interpretation or the fidelity of the underlying data.

A specification field can contain a verbatim value, an inference, a conflict,
an unknown or an explicit reason for inapplicability. Results preserve
reported decimal strings, signs (including Unicode minus), units, arm order, analysis, population and
horizon. P-value extraction requires the full reported comparator and digits. Name the uncertainty measure using `interval_type`, with the reported
limits, level and sidedness where available. Each claim retains its exact
wording, certainty, category, proposed links and threshold provenance. Link
results by their keys within the extraction file. A proposed clinical threshold needs a separate passage that names the threshold or margin and gives its magnitude and units. Independent review determines whether the clinical rationale is adequate. A result from another study,
comparison or endpoint cannot support the claim. Use an unmatched link with an
empty result list when evidence is missing. The [synthetic example](../tests/support/appraisal_evidence_fixtures.py)
uses the same manuscript with and without an amended SAP and analysis output.

To attest a mapping after inspecting the original, add `--review` with a
separate private `appraisal_mapping_review_v1` file. Supply the ledger ID,
human identity, timezone-qualified date, `source_bytes_reviewed: true` and
`source_semantics_reviewed: true`. Each entry in `records` gives the record
ID, exact evidence IDs (including threshold sources), a rationale and one of
`source_verified`, `disputed` or `cannot_verify`. The resulting snapshot
retains both the original proposal and the human review. Qualification of a
numerical method and adjudication of a scientific finding use their existing
workflows.
