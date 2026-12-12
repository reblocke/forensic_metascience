# Optional medical manuscript reading layer

The [design and reporting guide](APPRAISAL_DESIGN.md) covers the modular local
workflow, approved CONSORT and SPIRIT editions, and planned-versus-observed
endpoint reconciliation. The legacy workflow below retains its original guidance contracts.

## Status and authority

FM-MED-01 is being delivered sequentially in this repository. The immutable
[implementation ticket](MEDICAL_REVIEW_TICKET.md) is the requirements source;
its proposed commands are not statements of current support. The accepted
implementation sequence is baseline → offline import → medical adaptation →
controlled execution → verification/reporting → evaluation readiness.

WP1–WP2 implement lossless offline upstream import, multi-document source
validation, structural extraction preflight, evidence-linked reconstruction,
comparison-specific medical routing and a deterministic private report model.
WP3 adds bounded local replay, source-specific authorization validation and
immutable recovery attempts. The later opt-in `codex_cli` backend is implemented,
and the approved exact patched macOS ARM64 v2 runtime passed fresh operational
qualification, including the authentication-error probe. Each environment needs a
current matching receipt and separate source-specific transmission authorization.
Historical receipts cannot authorize the revised adapter or runtime.
Standard installed CLI releases remain
unsupported. See [the current Codex operator guide](MEDICAL_REVIEW_CODEX_BACKEND.md);
runtime qualification establishes neither source permission nor medical performance.
WP4 adds offline counterevidence/arithmetic passes, private human dispositions,
numeric source-review attestations, read-only qualified R-reference handoffs and
Markdown/Quarto reports.
WP4's requirement audit and required hosted Python/native/report gates passed at
`83e6252`. WP5 offline evaluation tooling is implemented: paired plan validation and
immutable freezing, operator-attested source-reference ledgers and offline
minimum-content source packets, offline candidate ingestion, metadata-blinded
human packets and operator-attested candidate assessment/adjudication are available.
Explicit synthesis memberships, caveat/error annotations and loss accounting are
implemented. Human threshold freezing and write-once unblinding passed focused
checks. Canonical source-bound table export and native base-R analysis are
implemented, preserving explicit attempt-level comparisons and unknown usage.
Private evaluation Markdown/Quarto reports and a separate pending qualification
record passed real CLI/R/Quarto integration verification. The full
[requirement audit](MEDICAL_REVIEW_REQUIREMENTS.md), rollback drill and visual
inspection of all 70 corrected synthetic evaluation PDF pages are complete
locally. Final delivered-head CI is a separate gate recorded in the handoff/PR.
See the [evaluation guide](MEDICAL_REVIEW_EVALUATION.md) for the
separate criteria and release contracts.
Planning profiles encode review questions;
they do not establish live medical detection performance.
The feature is opt-in. No medical performance qualification is claimed.

The shared/module prompt catalogue also pins counterevidence and bounded-editor
templates. Hash changes or missing stage provenance refuse new planning/replay;
historical plans retain their recorded hashes. These templates authorize no model
execution or search. Counterevidence is supplied offline, and report assembly is
deterministic; the editor template has no enabled execution/adoption interface.

Existing `forensics_run_v3`, `method_receipt_v4`, numerical routes and INSPECT-SR
human contracts retain their semantics. Imported `assessment`, `numeric_check`,
confidence and suggested fixes remain model proposals. They never create a
qualified method result, an official response or a human judgment. Rounding-bias
and sequence diagnostics remain blocked; SPRITE remains unimplemented.

A `no_issue_identified` coverage declaration requires completed applicable work,
positive inspected units, cited evidence, and no missing materials or required
source gaps. Both planned `required_source_gaps` and legacy
`unresolved_required_sources` prevent reassurance. A process completing or an
empty findings list does not establish this coverage.

## Offline interface

Prepare the existing locked environment separately from production execution.
The importer and planner do not install anything, retrieve sources, transmit
content, execute supplied commands or call a model. JSON inputs have an explicit
20 MiB limit; oversized inputs fail instead of truncating evidence. This is an
input-size boundary, not a model token or spending limit.

```bash
uv run --offline --locked python scripts/medical_review.py --help
uv run --offline --locked python scripts/medical_review.py plan \
  --bundle data/private/medical_reviews/example/bundle.json \
  --profile clinical_trial --dry-run
uv run --offline --locked python scripts/medical_review.py import-reviewer \
  --bundle data/private/medical_reviews/example/bundle.json \
  --input data/private/medical_reviews/example/upstream.json --offline
```

Help and planning write no files, including Python bytecode. An absent bundle
produces `status=incomplete`, never an affirmative review-readiness result.
An existing bundle produces a deterministic context and check plan, plus
structural extraction diagnostics. It remains incomplete because checks have
not run. The four profiles are implemented planning scopes, not qualified
clinical review capability. Import is always offline, even without
the compatibility `--offline` flag. `run --backend replay` uses existing local
output. `run --backend codex_cli` requires the qualified adopted runtime,
prepared packet and matching source authorization described in the Codex guide.
Application `--offline` overrides live allow flags; unsupported or unauthorized
live requests remain blocked.

An import prints its run root. Repeating identical source bundle and exact input
bytes and unchanged adapter code reuses the same completed run only after checking its registered artifact
hashes. Adapter/reused-helper hashes are part of the import key. Inputs are parsed
from the same byte snapshot retained as the original output; a changed input or
bundle during import fails while preserving the attempted raw output. Changed findings under a previously imported finding identity conflict
before creating another run. Failed runs remain historical and require explicit
recovery; they are never overwritten or called successful replays.

## Source bundle boundary

`medical_review_bundle_v1` includes `study_id`, positive `revision`, `studies`,
`reports`, `documents`, `evidence`, `upstream_paper_id` and `planned_checks`.
Use stable local study identities for non-trial studies; `trial_id` is optional.
Reuse `stable_report_id`, `source_version_id` and `evidence_id` from the existing
record utilities where their semantics apply.

A report declares its `report_id`, related `study_ids` and `mapping_reviewed`.
A document declares its source ID/version, role, availability, report relationships,
path/hash when supplied, parser, date/date precision and private permissions.
Supplied sources require explicit `permissions.local_processing=true`.
Unavailable sources have null paths and remain unavailable, never empty files.
Initial roles are manuscript, supplement, protocol, SAP, registry snapshot/history,
correction and supplied analysis output. Changes require new source versions and
bundle revisions; old runs retain their originals.

Inputs and their parsed artifacts currently belong beneath
`data/private/medical_reviews/<study-id>/`. Stage authorized local immutable
copies there; the importer does not traverse the operator's wider filesystem.
All source and parsed-artifact hashes are checked on each import/replay.

Evidence declares its canonical ID, source version, locator, exact `raw_value`,
parser ID/version, parsed path/hash, zero-based `page_index`, original
`upstream_page` convention, printed page label and section. No implicit page
number conversion occurs. Quote presence in a hash-checked parsed artifact is
not proof that parsing preserved a PDF table, sign or reading order.
`visual_inspected` remains separate; imported links retain
`input_verification=proposed_transcription`.

Map upstream source paths explicitly with a document's `upstream_paths` aliases.
Paths in upstream objects are reference data, not paths to open. Resolution
requires one supplied source, one exact quote/declared locator match and an
unambiguous reviewed study mapping. Wrong pages, fuzzy quotes and ambiguous
mappings remain unresolved. Path traversal is rejected. External references
remain unresolved; importing a URL does not fetch it.

The synthetic workspace fixture in `tests/support/medical_review_fixtures.py`
illustrates the contract. Corrections can share a source ID but require a new
canonical source-version ID, an optional `supersedes_source_version_id` and a
bundle revision. Supersession references must be declared and acyclic. Dates
use explicit year/month/day precision; overlapping date windows cannot establish
which event occurred first. Current registry text does not establish past intent.

### Reconstruction and comparison scopes

Optional `context_fields` maps study IDs to reported fields. Each field separates
`reported` (known/unknown/conflicting/not_applicable), `interpretations` and
`preferred_design`. Known/conflicting values require scoped evidence IDs; unknown
or inapplicable states require a reason. Interpretations require cited evidence
and rationale, and remain proposals. Source-semantic verification is false;
specialists may challenge every shared premise.

Declare `comparisons` with comparison/study IDs, optional report IDs and
`profile_ids`. `comparison_context_fields` supplies separate reconstruction
per comparison; it never silently inherits a study-level estimand. A report may
contain both a trial contrast and a prognostic model. Explicit report scope
prevents a comparison from borrowing another report's SAP/supplement.
An empty `profile_ids` list means unspecified, just like an omitted list: it
inherits the plan's selected profiles rather than disabling specialist checks.
An unresolved overall design selects all four supported profiles; explicit
nonempty comparison profiles retain their narrower scope. Rendered reconstruction
labels every study and every comparison, including the comparison's parent study,
before its fields and unknown summary. Exact identities remain in the JSON model.

The four initial scopes are clinical_trial, observational_rwd, diagnostic_accuracy
and prediction_model. Unknown design uses a conservative union; systematic-review
and specialized-methods modules remain unsupported. Protocol checks explicitly
review the planned approach rather than demand observed results. Every planned
check records applicability/rationale, reviewer responsibility, required source
roles/gaps and disabled model/search permissions. Bundle check overrides outside
the selected catalogue scope cause explicit refusal rather than disappearance.

### Extraction, prompts and guidance

Preflight uses existing pypdf for PDFs and UTF-8 for text. Retained page text and
original private source references remain separate from visual inspection. Empty
PDF pages produce extraction shortfalls, not manuscript defects. Text files have
null page counts. Reading order/table structure are unsupported; signs, units,
formulas and cross-references remain unverified. No OCR repair is performed.

The versioned check catalogue encodes the approved ticket's review questions,
the statistical appraisal below and their false-positive safeguards. Shared
evidence rules adapt two pinned Reviewer prompts. The repository retains their
originals, hashes, upstream commit and MIT notice. Planning verifies each prompt
hash and rejects symlinks, traversal and missing files. Context/plan/preflight hashes bind
import identities, and mid-import plan drift preserves a failed raw attempt.

External CONSORT/SPIRIT, STROBE/RECORD, STARD, TRIPOD+AI and PRISMA packs remain
unapproved and unavailable. No guideline-specific claims are enabled. Flipping
approval flags alone is refused; activating future guidance requires verified
source bytes, version/applicability/license review and a tested loading path.

### Statistical appraisal

For each comparison the reviewer asks, **“Does the reported analysis support
this particular claim?”**
Catalogue version 3 routes 43 checks across the four supported designs. Select
the medical workflow and the relevant comparison profiles as usual. Each new
question is conditional. The reviewer determines its applicability from the
study materials.

| Check | Evidence to compare |
|---|---|
| `inference.sample_size` | The target effect or precision, the actual design inputs, and the power or precision claimed. For a fixed cohort, assess what the available information can resolve. |
| `inference.procedure_estimand` | The quantity in the claim and the quantity addressed by the analysis, including the test-selection rule, rank or mean contrast, conditioning and baseline handling. |
| `inference.variable_representation` | The role of a threshold, functional form or selected model term, the data used to choose it, and consequences for the particular estimate or interval. |
| `inference.dependence` | The sampling or assignment unit, repeated or paired observations, and the unit used to calculate uncertainty. The trial allocation check separately addresses cluster randomization. |

Existing checks cover the remaining applicable topics, including causal
adjustment, missingness, validation and calibration, uncertainty, figures,
denominators and reproducibility. The crosswalk identifies each question's
owner, evidence basis, and a scientifically justified exception.
[Statistical appraisal crosswalk](../config/medical_review/statistical_appraisal_v1.md)

For a proposed concern, quote the claim and the passage or table specifying its
analysis, retain both locators, explain the consequence for that comparison, and
check the strongest supported alternative. For example, an adjusted OR of 0.70
can support a statement about odds. A 30% lower risk at 90 days needs a risk
contrast for that population and horizon. Look for separately standardized risks
in the supplement before retaining the concern. Record an unavailable
supplement as missing material.

A protocol review considers the planned approach. Either a supplied protocol
or its manuscript can serve as the primary text at this stage. A
comparison-specific protocol designation applies to that comparison. A
comparison declaring only `protocol` uses the bundle-level design if supplied. An
explicit systematic-review or specialized-methods design receives the five core
questions. A comparison with omitted or empty profiles inherits the plan's
selected designs, including all four when the overall design is unresolved. A comparison
with its own design receives its design-specific questions.

Selecting a design with `--profile` overrides the bundle's design defaults
and preserves its protocol stage. Selecting only `protocol` uses the bundle's
designs, when supplied. An unclassified comparison or study with only an
unsupported neighbor receives all four supported profiles for applicability
review. The explicitly unsupported neighbor receives its five core questions.
These include comparing the estimate and interval with a justified clinical
threshold when the claim concerns clinical importance.

For `trial.prespecification`, record when the authors made the decision relative
to first access to relevant outcomes. A dated amendment log in the protocol
can answer this question on its own. A published protocol supplied as a
manuscript can serve both roles when the cited passage in that manuscript
establishes the sequence for the comparison. A document date or the label “prespecified”
leaves the sequence unresolved. In the existing `prespecified_exploratory`
context field, use a known reported value such as
`{"timing_relative_to_outcome_access": "before"}` with evidence IDs for the
supporting passage. The other supported relations are `at_access` and `after`.
Use comparison context for a named comparison and study context for a
study-level check. For a check with applicable or unresolved scope, a missing
or conflicting account leaves an explicit timing gap in coverage. The reviewer
can still inspect the sources, review the planned
methods and submit counterevidence. A source-linked sequence makes the timing
available for review. Human assessment determines what it supports.

New packets carry the scoped questions and safeguards. An updated catalogue
requires a newly prepared packet.
[Version comparison procedure](MEDICAL_REVIEW_EVALUATION.md#comparing-statistical-appraisal-versions)

### Whole-confidence-interval appraisal

A mortality risk ratio of 0.80 with a 95% confidence interval of 0.72 to
0.96 supports a reduction in risk on that comparison. An assertion that the
reduction was **at least 10%** requires every compatible risk ratio to be at
or below 0.90. The interval also allows a reduction of about 4%, so the
claimed magnitude remains uncertain. The 10% bound comes from the example
claim. Clinical importance requires a justification specific to the outcome,
population and follow-up. When a passage reports both a clinical threshold
and an observed effect, the verifier needs the value identified as the threshold.

The conditional `inference.claim_interval` check applies
[McCaskey and Rainey's whole-interval principle](https://doi.org/10.1515/spp-2015-0001).
It compares the reported confidence interval with the values implied by one
definitive statement. A protocol without observed results receives
`not_applicable`, including when an operator previously selected the check.
A source shared across studies can satisfy a required source role once its
study mapping has been reviewed. Read the lower and upper limits alongside their
source, scale, units, comparator and benefit direction. Separate direction,
magnitude and clinical importance when a sentence claims all three.

| Relation | Interpretation for this claim |
|---|---|
| `supported_across_interval` | Every compatible value satisfies the claim under the stated analysis. |
| `not_established` | Compatible values fall on both sides of the claim boundary. |
| `incompatible_at_reported_level` | The confidence interval contains no value satisfying the claim. |
| `cannot_assess` | A required source, threshold, precision or inferential assumption is missing or ambiguous. |
| `not_applicable` | The passage makes no definitive empirical claim of this kind, or the scope is a protocol without results. |

For example, an absolute mortality reduction with an interval of −1 to +1
percentage points excludes a 3-point benefit and a 3-point harm if those
are justified bounds for this comparison. Smaller effects in either
direction remain compatible. “No statistically significant difference” can
accurately describe the test. “No effect whatsoever” makes a stronger
claim. A suggestion to discuss effects excluded by this interval is an
optional improvement. The interval alone cannot establish overall safety.

New reader output and offline verification accept the same structured
`claim_intervals` rows. Each row identifies the quoted claim, interval
and margin sources, the analysis behind the interval and any linked
finding. The point estimate is retained for interpretation. The local
verifier computes the classification from the endpoints and the claim
boundary. Use the original decimal displays, including trailing zeros.
A rounded limit whose possible values straddle the decision boundary
leaves the classification unresolved. Report prespecified, sourced,
illustrative and missing thresholds separately. A sample-size alternative
does not establish clinical importance. A claim can supply its own numerical
bound when the quoted units, direction and wording match. For example,
“more than a 10% reduction in risk” implies RR < 0.90. That claim supplies
neither an absolute risk difference nor a clinical importance threshold.

Use the reported confidence level and method. For example, conventional
equivalence testing with two one-sided tests at alpha 0.05 can use a
90% equal-tailed interval. Suitable margins and a matching analysis still
matter. Separate subgroup intervals cannot establish an interaction. A
credible interval or a prediction interval answers a different question.
The verifier neither reconstructs intervals nor converts an odds ratio or
hazard ratio to a risk ratio.

An exact quotation establishes what text was located. A human still needs
to check which table cells, estimand, units and margin it describes. The
report shows provisional relations and keeps human review of those inputs
separate from disposition of a proposed concern. Empty extractions leave
coverage unknown. Interval containment does not establish causal validity,
absence of bias or a probability that the claim is true.

## Upstream contract and attribution

The adapter pins `Ingar30/reviewer` commit
`c591f4a498f6dc5083153811d6f678339cfb7c78` and schema SHA-256
`9399e39d1be1b6584bd452086bcb6f2f80a90b34826b8467658c3c88c8742641`.
The exact schema and MIT license are retained under
`config/medical_review/upstream/`; `provenance.json` records retrieval metadata,
checksums and reviewed extension references. Neither copied file was modified.

The upstream schema has no declared version field. Only its pinned shape is
accepted; unsupported fields/versions, duplicate JSON keys, nonfinite values,
conflicting source objects and duplicate finding IDs fail closed. Unknown
schema migrations require separate review and tests. The validator implements
only the vocabulary present in this pinned schema, using existing dependencies.

`adapter_upstream_revision` identifies the contract examined for compatibility.
`output_upstream_revision` is unknown unless the operator supplies a compatible
`--upstream-commit`; that declaration is provenance, not independently established
origin. Model/backend/prompt identities absent from the input remain unknown.
Exact raw input bytes, the original summary/notes and each complete original
finding are retained, including fields that have no qualified local counterpart.

## Coverage and artifacts

`medical_review_coverage_v1` keeps applicability, execution and assessment separate.
An upstream `run_status=ok` does not establish completion of any planned medical
check. Imported checks have unavailable coverage, `execution=not_requested`,
`assessment=not_assessed` and unknown (null) unit counts. The import itself may
complete. An empty finding list has precisely the same coverage limitation.

A no-issue assessment requires completed applicable execution, positive inspected
coverage, relevant evidence and no unresolved required-source gap. Failed,
blocked, unsupported and unrequested checks cannot provide reassurance.

The importer reuses the existing private forensic run root:

```text
data/private/medical_reviews/<study-id>/
  sources/                 # immutable authorized copies and parsed artifacts
  bundle.json
  upstream.json
  import_origins/           # immutable finding-conflict references

data/processed/forensics_runs/private_reviews/<study-id>/<run-id>/
  run_manifest.json
  generated/medical_review/raw/reviewer.json
  processed/medical_review/bundle.json
  processed/medical_review/study_context.json
  processed/medical_review/review_plan.json
  processed/medical_review/parser_preflight.json
  processed/medical_review/coverage.json
  processed/medical_review/proposals.json
  processed/medical_review/report_model.json
```

Each output is registered and hashed with existing run helpers. Override roots
must remain inside the same ignored private run boundary. Public destinations,
path traversal, symlinks, tracked private files and missing ignore protection
are rejected. Import-origin records carry their own content identity.
Medical records remain separate from `data/private/inspect_sr/`. Public export
is outside initial scope. No source excerpts or private logs belong in commits
or CI uploads.

## Acceptance, recovery and rollback

[MEDICAL_REVIEW_ACCEPTANCE.md](MEDICAL_REVIEW_ACCEPTANCE.md) tracks MED-01–27.
The [complete ticket audit](MEDICAL_REVIEW_REQUIREMENTS.md) maps the other named
requirements and distinguishes implemented engineering from approval gates.
Run focused and baseline Python checks with the locked offline environment;
required native-R and synthetic Quarto lanes establish their own evidence.
Missing dependencies/skips do not pass a required lane. Mocked model responses
cannot establish clinical reasoning performance.

At WP1, failed runs are preserved and refused for replay; auditable attempt-level
recovery arrives in WP3. Do not delete a failed run to conceal its status. Preserve
raw outputs and use a new authorized import after resolving a real source/input
problem. Changed payload under an existing identity requires explicit conflict
resolution, not editing the historical record or bypassing the conflict index.

Rollback disables use of the new CLI and reverts its scoped code/config changes.
Existing workflows and historical numerical, medical and human records remain
readable. Preserve the ignored medical stores and import-origin references;
rollback must not erase an unsuccessful pilot.

`tests/medical_review/test_rollback.py` exercises actual code disablement in an
isolated synthetic checkout, byte-preserved histories, legacy CLI boundaries,
finalized INSPECT-SR report reading and actual-R candidate qualification.
`test_required_runtimes.py` proves required R/Quarto tests fail rather than skip
when the executable search path contains neither runtime. These negative checks
complement the mandatory positive real-runtime lanes; they do not replace them.


## Controlled replay and the live gate

```bash
uv run --offline --locked python scripts/medical_review.py run \
  --bundle data/private/medical_reviews/example/bundle.json \
  --backend replay --input data/private/medical_reviews/example/upstream.json \
  --offline --max-duration-seconds 120 --max-source-bytes 67108864
# Explicit recovery creates a fresh attempt; all dependencies must still match.
uv run --offline --locked python scripts/medical_review.py run \
  --bundle data/private/medical_reviews/example/bundle.json \
  --backend replay --input data/private/medical_reviews/example/upstream.json \
  --offline --resume data/processed/forensics_runs/private_reviews/example/PRIOR_RUN
```

A replay creates a fresh canonical forensic run with immutable
`generated/medical_review/attempt_requested.json` and `attempt_result.json`.
The request binds bundle/context/plan/code, raw bytes, requested runtime/permissions,
authorization and limits. The result links a validated import run rather than
copying its proposals under a competing identity. Completed import stages can be
reused; incomplete imports require explicit resume and get a new suffixed import
attempt. Historical failed/interrupted output and manifests remain unchanged.
The attempt's own completed status never establishes substantive check coverage.

A trusted Python importer worker has a minimal environment, with no inherited
provider credentials. It accepts only fixed local importer operations, never
source-supplied commands. Immutable replay snapshots are hash-checked and local.
The source-byte cap is checked before worker execution. The replay worker gets
an enforced timeout using the remaining duration budget; local validation/setup
is measured but is not an OS-level hard deadline. One local session and zero
automatic retries are supported; other concurrency/retry settings are refused.
No provider fallback, quota escalation or claimed hard monetary cap exists.
Token/cost values absent from the input remain null. No model process runs.

The replay worker is **not a live model sandbox**. Offline replay remains usable
without credentials. The separate Codex execution path requires the exact adopted
runtime, a matching operational qualification receipt, a prepared packet and
source-specific authorization; see [the Codex guide](MEDICAL_REVIEW_CODEX_BACKEND.md).
Other live backends remain blocked. Synthetic isolation qualification does not
establish real-provider behavior or medical detection performance.

### Source authorization contract

`medical_source_authorization_v1` contains exactly: schema_version,
bundle_sha256, sources, provider, backend, model, purposes, tools,
allow_web_search, valid_from, valid_until, approver and rationale. Each source
includes its canonical source_version_id, exact sha256 and classification.
The authorization must cover all supplied documents in the scoped bundle;
create a reduced explicit bundle if only some documents may be transmitted.
`purposes` must include medical_review. `tools` may name source_read/web_search;
search additionally requires allow_web_search=true and a separate CLI allow flag.
Provider/backend/model must match; dates require timezones and current validity.
The private approver and rationale are required. Authentication, registry-network
permission, publication licenses and authorization flags alone cannot enable a
live backend. No authorization is inferred from the implementation goal.

Codex requires `medical_source_authorization_v2`, which additionally binds packet
and execution-policy hashes. Its search requests are always refused in this
version, even with allow flags. Historical version-1 contracts remain unchanged;
the [Codex guide](MEDICAL_REVIEW_CODEX_BACKEND.md) describes its separate approval.

Application offline mode overrides every allow flag. `uv --offline` only controls
package resolution. A blocked or failed `run` returns exit code 3 with a private
run-root/status reference; validator/path errors return 2. Blocked/failed coverage
preserves applicability, null unknown unit counts and the stopping reason.
Public output roots, symlink references, corrupted receipts and changed resume
dependencies are refused. Successful/failed manifests are never reopened for edits.


## WP4 arithmetic and verification

`research_project.medical_review.numeric.calculate_request` implements the pure
`medical_numeric_check_request_v1` → `medical_arithmetic_result_v1` transform.
CLI/storage and separate human input-review attestations are implemented below;
read-only qualified-reference handoffs are described below. This core does not create a
numerical-method receipt or candidate.
Every result remains a proposed transcription until independently verified.

Requests declare run/proposal/study/comparison IDs, bundle hash, scoped evidence,
population, horizon, orientation, kind, typed inputs and optional reported comparison.
Supported kinds are percentage, participant_flow, binary_risk_contrast and
diagnostic_2x2. Unknown fields (including human/official/receipt fields) are refused.
Counts are nonnegative integers; reported values, tolerances and target prevalence
are bounded decimal strings. Results retain the exact request, calculator code
hash/version, explicit Decimal precision (34 digits), denominators and assumptions.
Participant accounting uses exact integer sums/differences even beyond the
decimal precision used for ratios. No source data is mutated and no supplied
code is executed.

Flow sums require explicitly mutually exclusive categories with the same population
and timepoint. Binary contrasts use unadjusted raw risks, exposed minus control;
adjusted/weighted/survival reconstructions are unsupported. Diagnostic sensitivity,
specificity and LRs use declared TP/FN/FP/TN counts. PPV/NPV from case-control or
unknown sampling requires a sourced target-prevalence assumption; cohort PPV/NPV
retains the declared representativeness assumption. Infinite/undefined ratios are
separate statuses with null values, never continuity-corrected or converted to
finite numbers. Joint marginal LR multiplication and inferential CI/P-value
reconstruction are unsupported here.

A reported comparison must match population, horizon, orientation, denominator
and unadjusted estimation. Incompatible estimates yield not_comparable, never a
false arithmetic contradiction. Finite comparisons use the supplied absolute
tolerance plus half a unit at the declared reported decimal precision (0–24).
Undefined/infinite values remain unassessed. Arithmetic agreement/disagreement
is not verification of extraction, estimand mapping or clinical interpretation.

### Offline verification and human boundaries

```bash
uv run --offline --locked python scripts/medical_review.py verify \
  --run data/processed/forensics_runs/private_reviews/example/IMPORT_RUN \
  --input data/private/medical_reviews/example/verification/pass.json
uv run --offline --locked python scripts/medical_review.py consolidate \
  --run data/processed/forensics_runs/private_reviews/example/METHODS_RUN \
  --run data/processed/forensics_runs/private_reviews/example/CLINICAL_RUN
uv run --offline --locked python scripts/medical_review.py decide \
  --run data/processed/forensics_runs/private_reviews/example/VERIFICATION_RUN \
  --input data/private/medical_reviews/example/verification/human.json
uv run --offline --locked python scripts/medical_review.py verify-inputs \
  --run data/processed/forensics_runs/private_reviews/example/VERIFICATION_RUN \
  --input data/private/medical_reviews/example/verification/numeric-review.json
uv run --offline --locked python scripts/medical_review.py render \
  --run data/processed/forensics_runs/private_reviews/example/VERIFICATION_RUN
# Add --html --pdf only after preparing the existing Quarto/R/TeX environment.
```

For an interval check, use `medical_verification_input_v2` with
`claim_intervals`, `counterevidence` and `numeric_requests` arrays. An
offline row uses the existing proposal ID for `finding_id` when linked
and null for an independent assessment. The reader uses its local finding
ID. The [synthetic example](../tests/support/claim_interval_fixtures.py)
shows the same fields used by both paths. Keep the actual input and all
source excerpts in the study's private directory. The verification run
registers `processed/medical_review/claim_interval_results.json` and
the comparator source used for that run. Reports retain the proposed
transcription and display the review status separately. To attest the
inputs, use the existing `verify-inputs` command with
`medical_claim_interval_input_review_input_v1`, the result ID and
field bindings to the cited sources. To adjudicate a proposed manuscript
concern, use `decide` with its proposal ID. Corrected transcriptions
belong in a new verification run.

`medical_verification_input_v1` contains schema_version, counterevidence
and numeric_requests, with optional method_handoffs. Other fields are rejected;
older inputs without method_handoffs remain supported. Each counterevidence row declares proposal_id, disposition,
the unchanged reviewed_claim, strongest_alternative, rationale,
supporting_evidence_ids, contradicting_evidence_ids, missing_materials,
change_summary, model, backend and prompt_sha256. Unknown identities remain null.
Supported candidates require cited support; contradicted/already-addressed
dispositions require cited counterevidence. All five model dispositions remain
unverified by a human. Tests use supplied synthetic semantic responses; they do
not demonstrate clinical detection or counterevidence reasoning capability.

Each pass creates a fresh forensic run linked to its exact parent manifest and
original proposal snapshot. Raw input and calculator/audit code are archived and
registered. Parent inputs/manifests remain unchanged; mid-pass source/input/code
drift preserves a failed run. A historical arithmetic result whose code differs
is retained after archive/contract checks and explicitly labeled not reexecuted.
Archived arbitrary code is never executed to read historical results.

### Existing qualified method references

Each optional `method_handoffs` request contains exactly schema_version
(`medical_method_handoff_request_v1`), proposal_id, numeric_run_reference,
receipt_artifact, result_artifact, method_id, result_ids and rationale. Name an
existing terminal same-study numerical run beneath `data/processed/forensics_runs/`,
and its exact registered JSON/CSV receipt/result artifact paths relative to that
run. The numerical stage must be terminal; no newest-run search occurs. At most
64 requests per pass and 256 unique result IDs per request are supported. An
empty result-ID list can retain a method's unavailable/blocked coverage receipt.

This handoff reads the existing `method_receipt_v4` and `numeric_result_v2`
contracts and invokes the unchanged candidate qualifier against scoped canonical
bundle evidence. It creates a `medical_method_handoff_v1` reference, never a new
numerical result, method receipt or INSPECT-SR candidate. Missing source IDs or
locators remain unqualified; wrong identities, changed artifact hashes and unsafe
paths are refused. Partial failure and zero evaluated units remain visible, and
every reference has `review_reassurance=false`. Rounding-bias stays blocked.

References bind the original proposal, bundle, numerical manifest, full parsed
receipt/results and native-output bytes. A native output already registered in
the original numerical manifest has `binding=existing_run_receipt`; otherwise
its hash is explicitly `captured_at_handoff`, not claimed as an earlier receipt.
Later source/native-byte drift refuses reuse. The verification run archives the
existing qualifier/source-identity code as well as its medical adapter and raw
request. Production handoff does not invoke R; native integration tests execute
the existing pinned R engine to establish the real interoperability boundary.

New verification runs set `record_references_unique=true`: identical arithmetic
or method content identities appear once in the dossier while every attempt's
raw output, stage and lineage remain. Older runs without that setting retain
their historical representation; a new verification pass can normalize their
references without rewriting the old run or report.

### Consolidation and operator attestations

`consolidate` links 2–16 explicit compatible review branches. Bundle, context,
plan and parser-preflight snapshots must match exactly; differing snapshots and
duplicate/conflicting run/proposal identities are refused. Every original run
remains immutable. Repeated identical proposal/arithmetic identities do not
multiply evidence, and agent agreement remains non-independent. Human and
counterevidence records keep each proposal's original import reference, even when
reviewed from a consolidated dossier. Nested consolidation is unsupported; choose
explicit original review branches instead. No newest-run discovery is used.

`medical_human_disposition_input_v1` contains exactly schema_version, proposal_id,
disposition, human_identity, date, rationale, reviewed_evidence,
source_bytes_reviewed, locators_reviewed and supersedes. Each reviewed-evidence
row binds evidence_id, source_sha256, locator and raw_value. Require an explicit
timezone-qualified human date, identity, rationale and source/locator attestations.
Private write-once records live in the study's human_dispositions directory.
Revisions explicitly supersede the current same-reviewer/proposal record; old
bytes and original model provenance remain. Different reviewers' conflicting
decisions are shown as conflicts, never automatically adjudicated. A new context
does not inherit a decision bound to an older full proposal hash.

Software validates the declarations, identities and source hashes; it cannot
prove that the operator independently read or correctly interpreted the source.
Model verification cannot write these records or name a human reviewer. The
separate `decide` entrypoint is for an explicit human operator decision.

`medical_numeric_input_review_input_v1` separately binds an exact executed
result_id, human_identity, date, rationale, source_bytes_reviewed,
source_semantics_reviewed and field_bindings. Enumerate every non-null typed input
and population/horizon/orientation/kind/reported-comparison assumption. Each
binding supplies field, exact typed value, evidence_id, source_sha256, locator,
raw_value and interpretation. Every field must match the original request and
declared source. This creates a write-once `operator_attested_source_review`
sidecar; it never rewrites the original proposed-transcription result or creates
method/candidate eligibility. Corrected inputs require a new request. Confirming
a manuscript concern alone does not verify numerical extraction.

### Private reports and manual adoption

`render` creates a fresh report run with an explicit parent-manifest binding,
registered renderer code, deterministic report model, Markdown and manual
adoption packet. HTML/PDF are opt-in and record real Quarto/R versions and private
render logs; missing runtimes or failed renders preserve a failed run. Nothing is
installed during production execution. Quarto reads only its explicit current-run
JSON path and the trusted notebook template; it never discovers a newest report.

Every original proposal is displayed in exactly one conservative group. Exact
concern, claim, classification, scope, repair and resolved evidence identity must
match for grouping; a quote alone is insufficient. All member provenance,
conflicting severity/confidence and complete original finding fields remain in
the appendix/model. Summary notes and caveats cannot be dropped by validation.
Imported active Markdown, HTML, inline R and Quarto directives are escaped. Source
text cannot request commands, files or search. Large reports fail at the explicit
20 MiB JSON boundary instead of truncating evidence. Long display identifiers
wrap for PDF readability; machine-readable values remain exact.
Explicit upstream `category=reporting_gap` groups have a separate Reporting
omissions section. Optional improvements remain separate; mixed-category groups
stay among material proposals with their original categories displayed. This is
presentation of supplied labels, not automatic source-semantic classification.
Long display values include 64-character hashes; wrapping preserves every
character and never changes the JSON identity or original source bytes.
Long field labels or unbroken values use separate paragraphs so the label does
not consume the value's available PDF width.

New reports include protected original-source links and links beside exact cited
evidence. Targets are derived only from the rechecked bundle, retain the original
source version/hash, and use encoded paths relative to the private report layout.
Custom private output-root depth is recorded and validated; public destinations
remain refused. A declared zero-based PDF page index adds a one-based `#page=`
target; unknown page indices and non-PDF sources do not acquire invented pages.
Missing or permission-excluded sources stay explicitly unavailable without links.
Links neither fetch a source nor establish extraction fidelity or human review.
Historical renderer-bound reports may predate this additive navigation record;
they remain historical and are not rewritten on read.

All formats distinguish model dispositions from operator-attested human decisions,
retain unknown coverage and show numerical input-review status separately from
execution. They use the title **AI-assisted manuscript audit: unverified proposals**.
The manual packet retains proposals, evidence, human dispositions, arithmetic,
method-handoff and numeric-input-review IDs plus required
source/locator/wording/rationale checks. No INSPECT-SR store, official response,
finalized assessment, synthesis disposition or public export is written.

## Shared manuscript evidence

Use the [offline evidence command](APPRAISAL_EVIDENCE.md) to index authorized sources and review proposed study facts, results and claim links.

The [statistical appraisal guide](APPRAISAL_STATISTICS.md) describes source-bound method questions and whole-interval assessment of linked claims.
