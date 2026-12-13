# Qualifying an RNG provenance audit

The development controls exercise detection, replay, source checking and interpretation independently. The public recipes make them suitable for debugging. A blinded performance estimate requires a fresh, privately labelled cohort, a frozen search protocol and an independent reference reviewer. Published discovery cases belong in the development set.

## Generate and inspect the development controls

Run from the forensic repository in its existing Python environment with NumPy, pypdf and base R available. No detector, index or network access is needed to generate the sources.

```sh
uv run --frozen python scripts/integrity_benchmark.py smoke \
  --out data/generated/integrity_controls_development
```

The command requires a new output directory. It prints the SHA-256 of the owner's key. To repeat the nine-source numerical development run, pass the generated `reviewer/screen-families/all.json` to `integrity_audit.py screen --manifest` with the NumPy index from the [operator guide](SCIENTIFIC_INTEGRITY.md). The remaining three cases test coverage and source checking. The bundle contains three directories.

| Directory | Who receives it | Contents |
|---|---|---|
| `reviewer/` | Numerics team and context readers | Opaque case IDs, source files, methods and an artifact inventory |
| `context_packets/` | Context readers only | The same preset numerical evidence for each reader, including source-check failures |
| `owner/` | Reference custodian and scorer | Answer key, native truth arrays, source hashes, reference provenance and expected dispositions |

The development search targets the first data column in source order. Controls c01–c10 share a group because their recipes reuse a NumPy construction, Michelson observations, or both. The primary positive has 30 transformed NumPy legacy normal draws in `c01/source.csv!A2:A31`, indexed from the first data cell below the header. The expected generator is `numpy_legacy:normal:even`, with seed 42, zero-based offset 0, intercept 50 and slope 10. Reproduce it independently of the detector and compare all 30 values within the frozen absolute tolerance.

```sh
uv run --frozen python -c 'import numpy as np; print((50 + 10*np.random.RandomState(42).normal(size=30)).tolist())'
```

| Controls | Numerical reference | Context reference |
|---|---|---|
| c01, c06 | Indexed seeded draws | Unexplained reported measurements or a hash-confirmed fixture substitution |
| c02, c03, c05, c08 | Indexed seeded draws | Disclosed simulation, synthetic replication data, stochastic imputation, random assignment |
| c04, c07 | Indexed seeded draws | Horizontal graphical jitter on measured responses, or an unused demonstration column |
| c09 | Historical empirical measurements with no injected stream | All 100 speed observations in `datasets::morley$Speed` in distributed row order |
| c10 | Derived CSV deliberately contradicts the source PDF | Reject the extracted values as evidence about the paper |
| c11, c12 | Supplement unavailable or native stream outside the NumPy-only search profile | Incomplete evidence |

The empirical control uses Michelson's observations from 1879 as distributed with base R. Its original unit is km/s with 299,000 subtracted. The bundle records the exported bytes' hash and the installed R version. A chance match in the frozen search counts as an alert on a benchmark negative. Document its numerical evidence and examine its explanation. [R dataset documentation](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/morley.html) · [Michelson, Table 24](https://ui.adsabs.harvard.edu/abs/1882USNAO...1..109M)

## Freeze a held-out evaluation

The investigator selects the review question, permissible inputs, cohort size, precision target, budgets and decision thresholds before enrolling cases. The reference custodian uses primary documents and independent native code to establish expected locations, sequences, transformation, source provenance and context. Freeze grouping by paper, source dataset or shared generating family before assigning groups to development or evaluation. Use opaque IDs and filenames. Give readers the evidence they would receive in practice, including the manuscript's actual disclosures.

1. Prepare a private JSON specification next to the source files. The development `owner/key.json` illustrates the fields. Each case describes **one predeclared target** and its parent group. A paper with multiple targets contributes multiple cases in one group. Keep source paths relative to the specification. Files from different cases may have the same basename. Within a case each basename must be unique.
2. Set `purpose` to `heldout` and enumerate `development_groups`. Record `protocol.search_scope`, `multiplicity`, `acceptance`, `investigator` and `independent_reference_review`. Include the index and tool hashes, generator/seed/offset ranges, search methods, numeric tolerance and precision, evidence threshold and batch adjustment across all enrolled sequences, strata and exclusion rules. Record source and reference provenance. Choose resource and human-review targets with the investigator. The custodian must review differently named versions of a shared source for leakage.
3. For a `match` target supply the normalized generator name, seed, zero-based offset, block length `n`, source locator, native recipe, expected transformed values in order and absolute tolerance `atol`. Use `no_match` for reference negatives and `indeterminate` for unavailable, unreliable or unsupported inputs. Choose among the coverage and context labels in the development key. Explicit reviewer abstention is recorded as `abstain`.
4. Freeze to a new private directory and retain the printed key hash independently. Give the numerical team `reviewer/`, that hash and the approved search settings. The emitted `reviewer/screen-families/<family>.json` supplies its native screen manifest. Each enrolled source uses its opaque case ID even when two cases have byte-identical files. Give independent context readers `reviewer/`, that hash and `context_packets/`. Withhold the owner key from both teams. Lock and hash their submissions before reconciliation. Any changes to sources, scope, thresholds or labels require a newly identified freeze and a recorded reason.
5. Compare native reconstructed values with the original source cells or coordinates. Re-rendered graphics, rounded transcriptions and raw measurements require separate locators. Preserve the exact command, software versions, extraction evidence and residuals with each consequential result. The benchmark scorer checks submitted arrays against the private reference. Executable native replay receipts belong with the prediction evidence.

```sh
uv run --frozen python scripts/integrity_benchmark.py freeze \
  --spec data/private/integrity_evaluation/spec.json \
  --out data/private/integrity_evaluation/frozen
```

## Score submitted predictions

Submit a JSON object with `key_sha256` and a `cases` list. One numerical row may report multiple detector candidates. Normalize each candidate to the original cell range or figure coordinates. Preserve the native output alongside the normalized record. Use `matches: []` for a completed scan with zero candidates. A reported candidate without independent replay can earn candidate credit. Add `replay` only after running the native recipe. The array contains the reconstructed values in original source order. Keep resources in seconds, minutes and bytes as named. Preserve full index build cost and actual batch search counts separately in the execution receipt.

```json
{
  "key_sha256": "<frozen key hash>",
  "cases": [{
    "case_id": "c01",
    "coverage": "complete",
    "matches": [{
      "locator": "source.csv!A2:A31", "generator": "numpy_legacy:normal:even",
      "seed": 42, "offset": 0, "n": 30
    }]
  }]
}
```

Use the same envelope for a separate context submission with rows such as `{"case_id":"c01","context":"unexplained_empirical","human_minutes":4}`. Each context reviewer scores the preset evidence even when another team's detector missed the target. Score multiple readers in separate invocations before adjudication. A held-out numerical submission can be scored while the contextual arm is missing. The scorer rejects contextual labels mixed into that numerical submission. Context accuracy compares each reader’s recorded decision with the custodian’s frozen reference. Reader agreement alone cannot establish that a manuscript statement or numerical reconstruction is correct. For development only, a combined submission may carry the contextual fields in each numerical row.

```sh
uv run --frozen python scripts/integrity_benchmark.py score \
  --bundle data/private/integrity_evaluation/frozen \
  --predictions data/private/integrity_evaluation/numerical.json \
  --contexts data/private/integrity_evaluation/context_reader_1.json
```

The scorer validates the key and source hashes and reports the prediction-file hashes. Copy its JSON output to an approved project evidence directory if a report is required. Interpret its endpoints as follows.

| Endpoint | Denominator and handling of missing evidence |
|---|---|
| Candidate sensitivity and replay sensitivity | All enrolled indexed positive targets, including missed and unrun cases. Candidate credit requires the expected source, generator, seed, offset and length. Replay credit additionally requires every reconstructed value within tolerance. |
| Negative false-alert rate | Reference negatives with an observed alert or a complete scan. The report also gives the enrolled negative denominator, unresolved count and lower/upper rates if unresolved negatives were all alert-free or all alerts. |
| Unexpected candidates | Count of additional reported matches that fail the target identity, including matches on indeterminate cases. Inspect these against the actual search scope and source. |
| Coverage and context agreement | All enrolled cases. Missing predictions, abstentions, parse failures and unsupported coverage remain visible. The confusion tables show each expected/observed pair, including concerns attributed to benign controls. |
| Uncertainty | A 95% Wilson interval across independent, evaluable groups. A positive group succeeds if all its targets are detected or replayed. A negative group has an event if any evaluable target alerts. The group endpoint has its own denominator. An incomplete negative group with no observed alert remains unresolved. Small development groups provide limited precision. |
| Resource use | Per-case wall time, human review minutes and output bytes summed across available measurements. Index size and peak resident memory report maxima. Missing measurements have a count and contribute no zeroes. Parallel-case sums measure aggregate case time. |

The investigator approves the blinded cohort, performance thresholds and assignments for each reader. The public controls can establish that detector and scoring workflows operate on these cases. They cannot estimate authenticity, general fraud sensitivity or field prevalence.

## Source evidence for held-out scoring

The private protocol binds `index_sha256` to the 64-character index digest in the qualified screen receipt and sets `backend` to `cpu` or `cuda`. The scorer checks both and the complete mapping from enrolled case ID to source hash for the submitted search family. The default family includes all eligible cases. Give cases a shared `screen_family` identifier when the approved multiplicity plan calls for separate batches. Each eligible case in the private specification sets `screen_source` to an exact member of its `files` list. Numerical submissions for a complete or partial screen identify the production screen receipt by `screen: {"path":"run/screen.json","sha256":"<digest>"}` and the corresponding `source_id`, which equals the frozen case ID. Paths are relative to the prediction file unless absolute. Each hit includes the production `candidate_id` as well as its normalized locator and recipe. The scorer binds the enrolled source hash to that scan and requires all hits retained by the batch margin, including unexpected hits. CSV/TSV candidate credit requires the physical cells independently reconstructed from the native hit to agree with the submitted and reference locators, such as `source.csv!A2:A31`. Other formats require a validated source-specific replay or transcription-backed replay to establish exact locator credit. A source with zero evaluable sequences cannot count as a completed negative. Cases with missing, failed or unsupported coverage can contribute an abstention or coverage error.

For held-out replay credit, add `replay_receipt: {"path":"run/replay.json","sha256":"<digest>"}` alongside the reconstructed `replay` array. The scorer re-executes the production native replay against the source and checks the receipt, locator, candidate identity and reconstructed values. It then compares the whole block with the independent, frozen reference. Keep the screen, native result, source review, input and replay files available locally to the scoring process. A missing receipt cannot substantiate a submitted replay. Context readers never receive these owner scores before their submissions are locked.

A custodian can practice the freeze and scoring commands with this complete, unblinded example in a scratch directory. It intentionally scores an unrun control. Use a new scratch directory for each attempt.

```sh
mkdir -p data/generated/integrity_freeze_example
cd data/generated/integrity_freeze_example
printf 'Source table unavailable.\n' > methods.txt
cat > spec.json <<'JSON'
{
  "purpose": "development",
  "protocol": {"search_scope": "one declared source"},
  "cases": [{
    "case_id": "A1", "group_id": "demo", "files": ["methods.txt"],
    "numeric": "indeterminate", "target": null, "coverage": "missing",
    "context": "insufficient_evidence", "context_packet": "No source table is available."
  }]
}
JSON
python ../../../scripts/integrity_benchmark.py freeze --spec spec.json --out frozen
python -c 'import hashlib,json,pathlib; h=hashlib.sha256(pathlib.Path("frozen/owner/key.json").read_bytes()).hexdigest(); print(json.dumps({"key_sha256":h,"cases":[]}))' > predictions.json
python ../../../scripts/integrity_benchmark.py score --bundle frozen --predictions predictions.json
cd ../../..
```

## Sampling a respiratory literature pilot

Use a versioned systematic-review deposit as the sampling frame. Before examining numerical values, record the eligible clinical settings, their order, the deposited row order and the inventory limit in the private protocol. Start with the first eligible study per setting, then take the next row from each setting in turn. Skip duplicate studies. The proposed inventory allows up to nine distinct studies.

Select one distinct study per available source type, in this order:

1. A public supplement with paired measurements.
2. A native vector paired-measurement or Bland–Altman plot.
3. A table-only study or a documented incomplete source.

Resolve ties using the frozen order. Record unavailable files and leave a slot open if the inventory limit is reached. Preserve the measurement units, denominator and number of repeats per participant when reconciling reported means and limits of agreement.

The investigator authorizes retrieval and then identifies the specific artifacts, backend, index and batch margin for screening. Keep the publication identities, versions, source hashes, permission, completed screens and unfilled slots in the private pilot ledger. Preserve the dated inventory as the record of what was available when sampling began. Decisions about study inclusion and pooled estimates belong to the investigator.
