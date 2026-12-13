# Run a private scientific integrity audit

Use `scripts/integrity_audit.py` from the engine checkout, or the explicitly invoked `scientific-integrity-audit` skill from the personal skills repository. The three modes run independently. The skill launcher checks the engine's `scientific_integrity_v1` interface. The screen additionally checks its external detector and index. Store study sources and receipts in an authorized private workspace. For local manuscript work in this repository, use ignored `data/private/` or the existing private review output tree. A Box-synced checkout is suitable only for material authorized for that environment.

## External tools and reuse decisions

| Component | Use in this workflow | License or access |
|---|---|---|
| rngdetect | Runs out of process. Its native results are retained for independent replay. | Apache-2.0. Review dependency licenses for the intended deployment. [License](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector/blob/2c1b4ec4d4515b497adb8ceb5ad062de21d21d80/LICENSE) |
| fetchpdf | Optional backend of the existing acquisition job for one explicitly authorized public DOI at a time. | MIT. Each retrieved publication and deposit retains its own access and reuse terms. [License](https://github.com/The-Metascience-Observatory/fetchpdf/blob/78e2a02a150361effa22b46856d95f828a48a3eb/LICENSE) |
| scrutiny and INSPECT-SR | Reuse the native R consistency checks and the existing trial trustworthiness workflow. Reviewers determine applicability and adjudicate the trial evidence. | scrutiny is MIT. INSPECT-SR licenses its guidance under CC BY 4.0 and its site code under MIT. [scrutiny package](https://github.com/lhdjung/scrutiny/blob/main/DESCRIPTION) · [INSPECT-SR guidance](https://inspect-sr.com/) |
| Forensic Metascience AI Toolkit | Deferred. Deterministic checks overlap with local methods. Its image module is distributed separately. | Modified PolyForm Noncommercial terms include attribution for public use of results and written permission for more than 500 papers across an organization. [Terms](https://github.com/The-Metascience-Observatory/forensic-metascience-ai-toolkit/blob/main/LICENSE) |
| Academic Paper Forensic Auditor | Workflow reference for locating and recording evidence. | MIT. [Repository](https://github.com/IACBI/academic-paper-forensic-auditor) |
| Science-Skill | Workflow reference for tracing a manuscript claim to calculations. | MIT. [Repository](https://github.com/OIerYangJZ/Science-Skill) |
| geng-skills | Pre-submission review reference. The local provenance mode specifically tests the producing run and input identities. | MIT. [Repository](https://github.com/HoneyMeta/geng-skills) |

## Prepare an optional detector environment

The CPU environment pins rngdetect 0.2.0 at `2c1b4ec4d4515b497adb8ceb5ad062de21d21d80` and locks its dependencies for macOS ARM64 and Linux x86-64. Choose a working volume with space for the environment, cache, temporary files, reference streams and runs. The following commands use a small development index. Upstream estimates about 1.1 GB for its longer trial index and 12 GB for the full index. Measure the resulting artifacts on the selected host.

```sh
# Set WORK to an authorized, nonsynced directory and ENGINE to this checkout.
mkdir -p "$WORK/tmp"
export TMPDIR="$WORK/tmp" UV_CACHE_DIR="$WORK/uv-cache"
UV_PROJECT_ENVIRONMENT="$WORK/detector-env" uv sync --locked --python 3.12 --project "$ENGINE/config/integrity/detector"
"$WORK/detector-env/bin/rngdetect" build-index --out "$WORK/numpy-index" \
  --generators numpy_legacy --max-seed 49 --length 512 --jobs 1
```

The builder also indexes special seeds. The receipt records each actual stream and seed, raw and fingerprint lengths, and the hashes of the index files. To qualify R and Python streams separately, build another index with `--generators r_mt,python_random` and keep `Rscript` available. Reading a Stata, MATLAB, or SPSS file does not establish generator coverage. Some native streams require separately obtained exports and compatible licensed runtimes. The detector is Apache-2.0. Its required PyMuPDF dependency has separate licensing terms. [Generator coverage](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector/blob/2c1b4ec4d4515b497adb8ceb5ad062de21d21d80/docs/generators.md) · [PyMuPDF license](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)

For optional CUDA comparison, use an approved Linux NVIDIA host with a separately locked environment containing the same detector revision and its `gpu` extra. Record Python, PyTorch, Triton, driver and device versions. Use the same frozen sources and index, request `--gpu`, and compare the source-level actual matchers and search limits before reporting speed. CPU fallback produces a partial receipt. Only a run on a CUDA device can establish GPU performance.

On that host, create an empty optional project in the private work area and retain its resolved lock with the run. Use an engine interpreter for the final command.

```sh
uv init --bare --no-workspace --python 3.12 "$WORK/cuda-project"
uv add --project "$WORK/cuda-project" --no-sync \
  'rngdetect[gpu] @ git+https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector.git@2c1b4ec4d4515b497adb8ceb5ad062de21d21d80'
UV_PROJECT_ENVIRONMENT="$WORK/cuda-env" uv sync --locked --python 3.12 --project "$WORK/cuda-project"
"$WORK/cuda-env/bin/python" -c 'import torch, triton; print(torch.__version__, triton.__version__, torch.cuda.is_available())'
python scripts/integrity_audit.py screen --manifest "$WORK/sources.json" --out "$WORK/cuda-scan" \
  --detector-python "$WORK/cuda-env/bin/python" --index "$WORK/numpy-index" --gpu
```

For an authorized public DOI with missing supplements or linked deposits, reuse its acquisition job. Set `SKILLS` to the installed skills directory or the distribution checkout's `skills/` directory, `JOB` to the existing job, and `DOI` to the approved DOI. Its optional MIT-licensed fetchpdf backend is pinned at `78e2a02a150361effa22b46856d95f828a48a3eb`. Preserve each attachment's original bytes, article link, access limitations, and any derivative relationship. [fetchpdf API](https://github.com/The-Metascience-Observatory/fetchpdf/blob/78e2a02a150361effa22b46856d95f828a48a3eb/docs/python-api.md)

```sh
UV_PROJECT_ENVIRONMENT="$WORK/fetchpdf-env" uv sync --locked --python 3.12 --project "$ENGINE/config/integrity/fetchpdf"
python "$SKILLS/medical-lit-wiki/scripts/acquire.py" fetchpdf --job "$JOB" \
  --allow-public-doi "$DOI" --python "$WORK/fetchpdf-env/bin/python"
```

## Screen a source or collection

Use an engine Python with its ordinary project dependencies. In these examples, run `python scripts/...` from the engine checkout. Use `uv run --locked python` to select its environment when needed.

```sh
python scripts/integrity_audit.py manifest --source "$SOURCE_CSV" \
  --article-id "$ARTICLE_ID" --version "$VERSION" --out "$WORK/sources.json"
python scripts/integrity_audit.py screen --manifest "$WORK/sources.json" \
  --out "$WORK/scan-01" --detector-python "$WORK/detector-env/bin/python" --index "$WORK/numpy-index"
python scripts/integrity_audit.py validate --record "$WORK/scan-01/screen.json"
```

For multiple articles or an expected but missing supplement, supply the collection explicitly. Bind each available source to its actual SHA-256 before screening. Relative source paths resolve beside the manifest. A file-only job can use `unknown` for the article or version. Use a unique source ID per file and run the frozen collection as one search family.

If permission covers only selected figures, retain the original PDF and isolate the authorized artwork. Record the page, panel and hashes of the original and each derivative. Verify the plotted marks and their order against the publisher page, including any adjacent panels or tables that the reader might otherwise extract. Submit all figures assigned to one batch in a single manifest. Read the actual sequence count, CPU or GPU backend, and automatic margin from the resulting receipt.

```json
{"sources": [
  {"id":"study-a-table","article_id":"study-a","version":"publisher-v1","path":"table.csv","sha256":"<actual SHA-256>"},
  {"id":"study-b-supplement","article_id":"study-b","version":"publisher-v1","path":null,"sha256":null,"locator":"Data availability statement, supplement 2"}
]}
```

Each fresh run keeps the native results, extraction precision inventories for candidates, and `screen.json`. Exit 0 indicates a completed bounded screen. Exit 3 means a partial or blocked receipt is available. Exit 2 reports invalid arguments or an unusable request. Inspect per-source extraction counts, skipped data, limits and actual backend before interpreting a zero. A source at risk of truncation cannot serve as a completed negative. The upstream set-wide excess-bit margin depends on the number of extracted sequences. Below-margin candidates remain available. The score has no interpretation as the probability of intent. [Pinned search method](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector/blob/2c1b4ec4d4515b497adb8ceb5ad062de21d21d80/docs/method.md)

## Replay a candidate independently

Give a second operator the original bytes, native results, reviewed source locator, and the recorded environment and recipe. Check which cells or coordinates the paper describes as observations. Reading the values from the detector's own output cannot establish their source. The adapter supports independent affine replay with native NumPy, Python, and R APIs for unclipped ordered and sorted blocks. Proprietary streams, paired-coordinate models and trend models remain candidates until an appropriate independent native recipe has been verified.

Example review for a 30-row source column with a header:

```json
{
  "candidate_id":"<id from screen.json>", "screen_sha256":"<screen SHA-256>",
  "source_sha256":"<original CSV SHA-256>", "reviewer":"<person or development-control verifier>",
  "locator":"table.csv!A2:A31", "csv_column":"value", "first_data_row":1,
  "units":"original", "precision_basis":"Source cells printed to two decimal places", "decimals":2
}
```

The verifier derives the physical CSV/TSV column and rows from the original file and native sequence indices. It accounts for missing cells. For a non-tabular source, supply a separately obtained transcription via `transcription: {"path":"cells.json","sha256":"..."}` in the review. Its record must contain `source_sha256`, `candidate_id`, `locator`, `units`, `reviewer`, `extraction_method`, the independently read `values`, and the corresponding `native_target` object with `locator`, `axis`, `family`, `obs_start`, and `obs_end`. For a vector plot, identify the original page, panel, series, axis, coordinate system, marker order and range. Supply `source_coordinates` for graphical coordinates or `data_units` only for a calibrated axis. This route retains the reviewer's source attestation.

```sh
python scripts/integrity_audit.py replay --screen "$WORK/scan-01/screen.json" \
  --review "$WORK/review.json" --out "$WORK/replay-01.json"
python scripts/integrity_audit.py validate --record "$WORK/replay-01.json"
```

For a PDF vector plot, the detector may record single-precision page coordinates. If an independent reader has decoded the original PDF drawing operators, give both the review and its transcription `"source_projection":"mupdf_page_binary32"`. Set `"units":"source_coordinates"` in both records, identify the original precision, and give the transcription `"coordinate_layer":"original_pdf_operators"`. The automated check supports a page with one homogeneous series of individually filled rectangle markers and a known, untransformed coordinate system. It independently reads the decimal drawing operands from the original PDF and derives the center of each selected marker in drawing order. Every transcribed center must match its original decimal value and map exactly to the detector’s coordinate. The native RNG comparison uses those original centers and the documented precision. The receipt derives its authoritative locator from the file, page, family, axis and rectangle range, for example `original.pdf!page 1, p1-fam0, x centers, rectangles 1-32`. The reviewer’s description is retained as an annotation. Other shapes, transformations and multiple series require separate source verification.

The receipt includes the independently reconstructed values, residual for each point, transformation, source precision, native library version, and reproduction command. Read the result as exact, within the recorded binary64 tolerance, within source rounding, disagrees, or unavailable. Sorted blocks compare ranks. Several programs can produce the same stream. A compatible generator identifies a possible computational origin. Replay rechecks native files and the source manifest using their recorded paths. It runs without the detector environment or index. Full screen validation also checks the installed detector code and index bytes.

Preserve the engine revision with the receipts. Replay validation checks the stored implementation digest. When the verifier changes, re-run a previous source review into a fresh output path and compare statuses, coordinates and residuals. Keep the earlier source record and its producing revision available.

## Assess a study

Choose methods from the study design, reported quantity and source material. The companion skill can direct a reviewer to each workflow. An RNG `screen` runs the detector. The `assess` command takes the reviewer's completed checks and writes the private appendix.

| Question | Workflow and evidence to retain |
|---|---|
| Can the reported mean and SD arise on the stated scale? Are summaries repeated? | Run the `numeric` category. GRIM checks eligible means, GRIMMER checks SDs of eligible discrete measurements, and DEBIT checks binary summaries. The duplicate check identifies repeated entries among means, SDs and sample sizes. Verify the scale, analysis denominator and printed precision before interpreting a result. |
| Does the reported test statistic agree with its printed *p* value? | The same `numeric` category runs `statcheck` on recognizable test reports. Retain the matched passage, reported statistic and package output. A passage the parser cannot read has no assessed result. |
| Do manuscript statements agree with the protocol or registry? | Use `registration` to compare source passages about allocation, randomization and blinding. For a historical claim, identify the version in effect at the relevant date. For an interpretation of an estimate or confidence interval, use [manuscript appraisal](MANUSCRIPT_APPRAISAL.md). |
| Is the baseline distribution compatible with the allocation design? What do the figures and disclosures show? | Select `randomization`, `visual` or `transparency` for the specific question. Baseline inference requires a supported design. The visual workflow checks figure captions and numbering. The transparency workflow locates evidence such as data or code availability statements. |
| Does a randomized trial need a formal trustworthiness assessment? | Use [INSPECT-SR](INSPECT_SR.md) for its catalogue, two independent human reviews and adjudication. Cite the specific completed checks and the remaining gaps. |

For a configured study, preview the stages with the command below. Run the same command without `--dry-run` when the authorized inputs are available. Link the actual method output, its coverage record and the original source location to the relevant claim. The [forensic evidence contract](CREDIBILITY_CRITERIA.md) records which methods can issue results and which remain blocked.

```sh
bash scripts/run_pipeline.sh --study-id "$STUDY_ID" --forensics numeric,registration --offline --dry-run
```

For the private appendix, supply actual reviewer decisions. Withhold decisions as `unreviewed` when no reviewer has adjudicated the evidence. An investigator assessing a collection selects an article and version for each appendix. For a substantiated RNG finding, bind the original file and exact replayed location to a retained and independently verified candidate.

```json
{
  "study_id":"review-01", "article_id":"study-a", "version":"publisher-v1",
  "reviewer":null, "checks":[{
    "method":"rng", "claim":"Values in the measurement column of Table 1",
    "disclosure":"<what the article says and where>",
    "alternatives":["<applicable explanation, such as an imputed value>"],
    "consequence":"<specific estimate or claim to review>", "disposition":"unreviewed",
    "evidence":[{"path":"table.csv","sha256":"<original hash>","locator":"table.csv!A2:A31"}],
    "replay":{"path":"replay-01.json","sha256":"<verified receipt hash>"}
  }]
}
```

Add a top-level `screen` file reference to include whole-family coverage. Additional evidence can cite the primary article, disclosure, registration history or a method result with a precise locator. Supported methods are `rng`, `arithmetic`, `source_study`, `duplicates`, `registry`, `scrutiny`, `inspect_sr`, `baseline` and `provenance`.

```sh
python scripts/integrity_audit.py assess --input "$WORK/reviewed-checks.json" --out "$WORK/appendix-01"
```

The command writes private Markdown and JSON. Keep the human disposition, potential consequence, explanatory alternatives, and reproducible numerical evidence together. No automated status changes trial inclusion or initiates external reporting.

## Check a manuscript output against a production run

Supply two independent sources of evidence. The investigator identifies the intended data role, approved input snapshots, command and revision. The completed pipeline supplies a contemporaneous run manifest binding those items to a specific output. A retrospectively assembled statement about what should have run leaves production provenance unverified.

The portable producer record uses `schema_version: integrity_producer_v1`, `status: completed`, `role`, a full `code_revision`, a `command` argument list, an `inputs` list of file references, and an `outputs` list of file references with stable output IDs. All references identify a path and a SHA-256. Preserve explicit input IDs when distinct analytical roles consume the same bytes. Relative paths resolve against the file that declares them. An existing project with equally informative fields can map them from its original manifest with the optional `field_map` shown below.

```json
{
  "approved_by":"<investigator>", "outputs":[{
    "id":"table1","path":"submission/table1.csv","expected_role":"empirical",
    "approved_inputs":[{"id":"cohort","path":"approved/cohort.csv","sha256":"<approved snapshot hash>"}],
    "code_revision":"<approved full revision>","command":["Rscript","table1.R"],
    "producer":{"path":"run/manifest.json","sha256":"<original run manifest hash>"},
    "field_map":{"status":"/status","role":"/data_role","code_revision":"/commit",
      "command":"/argv","inputs":"/inputs","outputs":"/artifacts"}
  }]
}
```

Omit `field_map` for the portable producer format. Mapping selects whole existing properties and preserves every contributing input. A manifest that lacks the required evidence leaves the check unresolved.

```sh
python scripts/integrity_audit.py provenance --input "$WORK/approved-outputs.json" --out "$WORK/lineage-01.json"
python scripts/integrity_audit.py validate --record "$WORK/lineage-01.json"
```

Read the status of each output. `supported` means the supplied production evidence agrees with the approved identities and the current input and product bytes. A role, command, revision, input or product disagreement is a `mismatch`. Missing or unusable evidence is `unresolved`. The local record cannot authenticate who supplied an approval or reconstruct an unrecorded historical execution.

## Qualify a new environment or study application

Use the [benchmark protocol](INTEGRITY_BENCHMARK.md) for development controls, blinded packets, independent numerical and contextual scoring, and sampling a respiratory literature pilot. Re-run qualification when the source representation, index, code pin, runtime, or search settings change. Compare performance within the tested scope and report unassessed controls. A human investigator decides whether the evidence supports the proposed use.
