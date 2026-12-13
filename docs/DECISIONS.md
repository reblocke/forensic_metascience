# Decisions (architecture + scientific choices)

## 2026-12-11 — Core trial reporting guidance and design reconciliation

For [issue #31](https://github.com/reblocke/forensic_metascience/issues/31), use
the owner-approved BMJ editions of CONSORT 2025 and SPIRIT 2025, with exact
hashes and original sources. The design domain tracks item-level reporting,
methodological concerns and chronology separately. A dated amendment can supply
a new plan version. Establishing its prospective adoption requires separate
evidence of adoption and timing relative to outcome access. Other reporting
packs and legal obligations require independent sources and approval.
[Source registry and operating guide](APPRAISAL_DESIGN.md).

## 2026-12-11 — Versioned, opt-in appraisal routing

Issue #29 gives each of the 43 catalogue v3 checks one primary domain. The new local planner distinguishes study design from data source, aim, stage and trial or endpoint features. Scope filters retain coverage rows for excluded or deferred questions. Historical plans and their prompts retain their original identities. The single generated set of questions has no live backend qualification. [Appraisal routing guide](APPRAISAL_ROUTING.md)

## 2026-12-11 — Bind shared manuscript evidence to its source version

The optional offline evidence command reads files explicitly listed in the
operator's study bundle. A separate extraction file proposes study facts,
results and claim links. Source hashes, typed locators, scoped record identities
and a separately attested mapping review retain the basis for each assertion.
The legacy medical and INSPECT-SR records retain their original contracts.
See the [operator instructions](APPRAISAL_EVIDENCE.md).

## 2026-12-11 — Separate estimator checks from claim interpretation

Issue #33 adds source-bound methodological questions and uses comparator
revision 2 for whole-interval assessments in the new workflow. The comparator
receives a single selected endpoint and the linked claim, result and source
references. Synthetic controls verify these mappings. New source-derived
scientific rules await review. See the [statistical appraisal guide](APPRAISAL_STATISTICS.md).

## 2026-12-11 — Freeze the unified manuscript review comparison at PR #26

[Issue #28](https://github.com/reblocke/forensic_metascience/issues/28) uses
`ef0c8e1` for both the strong single reviewer and the catalogue-v3 medical
adaptation. Each arm receives the baseline's assembled instructions. Use
separate frozen plans for the candidate revision and preserve the legacy
upstream-reviewer condition. The synthetic rubric, sources and answers have
separate hashes. Held-out study selection, scientific thresholds and adoption
require owner approval. [Benchmark protocol](../config/medical_review/benchmark_v1/protocol.md).

## 2026-12-11 — Evaluate substantive claims across reported confidence intervals

[Issue #25](https://github.com/reblocke/forensic_metascience/issues/25) and
the approved implementation plan place this check in the inference review.
[McCaskey and Rainey](https://doi.org/10.1515/spp-2015-0001) supply the
scientific principle. The repository defines the five classifications, the
medical scope and the requirements for threshold evidence. Catalogue
version 3 adds one conditional question to the same reviewer session.
The pinned upstream Reviewer assets and INSPECT-SR catalogue retain their
existing roles.

The reader supplies proposed transcriptions and scope. Offline code
compares the reported interval and claim region on their common scale.
Fresh generations and verification inputs use version 2 to retain
supported and indeterminate observations alongside source-linked proposed
concerns. Historical records keep their own schemas, plans and evidence.
A result can support direction and leave magnitude unresolved. Source
review, human disposition, no-issue coverage and medical qualification
each require their own evidence. See the [worked examples](MEDICAL_REVIEW.md#whole-confidence-interval-appraisal).

Review of the initial implementation led to comparator revision
`mccaskey_rainey_claim_interval_v2`. The revised rule checks which
quantity a source labels as the threshold, the effect scale, and the
sidedness of formal tests. Reports identify unconfirmed transcriptions
and show differences between the claim and interval scopes. Archived
results retain the rule and source inputs that produced them.

## 2026-12-06 — Statistical appraisal in medical catalogue version 2

The user approved integrating every manuscript-applicable item from the supplied
Harrell appraisal into the existing comparison-scoped medical review. Four new
conditional questions address design targets, procedure and estimand, variable
representation, and dependence. Existing responsibilities carry the other
topics. Scope comes from design and intended use. Clinical importance,
selection, bias direction and equivalence require evidence for the particular
claim. The audit author's priority ratings supply no score or automatic
disposition. The crosswalk records sources and exceptions, including the
distinction between probability calibration and rank preservation under
strictly increasing transformations. [Versioned crosswalk](../config/medical_review/statistical_appraisal_v1.md)

Fresh review plans bind the revised catalogue and prompt hashes. A protocol
can supply the primary text of its planned comparison. Recovery verifies the
original generation request, plan and packet and uses that plan in its derived
import. This prevents newly introduced questions from appearing as historical
coverage. Frozen evaluations use a separate plan in each revision.
[Medical review guide](MEDICAL_REVIEW.md#statistical-appraisal) · [Version comparison](MEDICAL_REVIEW_EVALUATION.md#comparing-statistical-appraisal-versions)

The follow-up review reproduced five cases. Planning now resolves the inherited
profile set before producing comparison questions and respects unsupported
designs declared at either level. A protocol supplies planned methods. Its
prespecification check also needs source-linked decision timing relative to
outcome access. The packet cache binds the stored bundle-level profiles so an
authorization always refers to a reproducible indexed bundle.

The held-out comparison is intended to evaluate the released workflow. Its
two adapted conditions therefore receive the frozen comparison-specific
questions, protocol stage and permitted source roles. Opaque scope identifiers
and track-specific source lists preserve blinding.

Selecting a design preserves a bundle's protocol stage in live and frozen
reviews. An untyped scope with only an unsupported neighbor receives the four
supported profiles. A published protocol may document its own amendment
history under either primary source role. When the manuscript supplies that
history, the comparison's timing citation must identify the manuscript.
Core-only reviews also compare estimates and intervals with justified clinical
thresholds. Fresh Codex packets expose the stage and permitted source roles.
Offline recovery checks the registered parent plan and its original packet
version in any supported private output directory.

Blinded packets assign staged sources to a comparison using reviewed study
mappings. The two-checkout comparison estimates the combined release effect
of routing, source assignments, packet changes and revised statistical rules.
Reviewer performance still requires held-out studies and blinded judgments.

Verification on a volume with a space in its name exposed a path error in
the native evaluation driver. On Unix, R opens the script with decoded
whitespace but retains escape sequences in its reported file argument. The
driver now decodes those sequences before locating the archived R source.
The same descriptive calculations run from either location.

## 2026-10-17: Versioned offline citation recovery

Use a finding-scoped citation namespace and an immutable transformation ledger rather than weakening the generic importer. Version-2 reading permits exact unique excerpts with source hashes and byte offsets; version-1 behavior stays unchanged. Retain multiple valid comparison associations on one proposal within a study. Offline recovery binds the completed source run and creates new private lineage without reauthorizing, regenerating, overwriting failures, or promoting human/numerical authority.

## 2026-10-17: Extend the controlled reader generation deadline

The user explicitly requested tripling the general deadline and authorized one additional attempt. The Codex policy default and ceiling are now 1800 seconds (30 minutes), previously 600. Limit validation reads the policy directly to avoid divergent defaults and ceilings. Smaller explicit limits remain supported. Astra/max, one session, zero retries, no tools/search and no fallback are unchanged. Policy/code hash changes require fresh operational qualification, packet preparation and an authorization bound to the changed policy; historical receipts remain immutable. A longer deadline is not a completion or medical-performance guarantee.


## 2026-10-17: Retain native token-loader metadata in credential snapshots

- The adopted CLI requires a non-null `last_refresh` to retrieve bearer token
  data even in `chatgptAuthTokens` mode. Local login status alone does not test
  this path. The production snapshot omitted that field while the qualification
  fixture supplied it, so synthetic qualification did not expose the mismatch.
- Date each disposable snapshot with a timezone-aware timestamp. This is native
  loader metadata, not a credential refresh: the operator file remains unchanged,
  the copied refresh token stays empty, and retry/fallback restrictions remain.
- A synthetic loopback reproduction with the adopted executable observed no
  Authorization header without the timestamp and the exact synthetic bearer
  with it. No study source or real credential was used in that reproduction.
- Code-bound qualification and packet preparation must be renewed after this
  fix. Prior receipts, failed attempts and source authorizations are not rewritten.

## 2026-10-17: Explicit source tables and conditional summary reconciliation

- The approved workflow pilot adds opt-in, hash-bound HTML/DOCX table input.
  Total is reconciliation-only, P-value columns are optional, and the same
  validated mapping feeds baseline and numeric preparation.
- Planned allocation comes from concordant source claims. Observed randomized
  counts and available-case denominators are separate; the legacy allocation_ratio
  field now aliases the planned ratio. No randomization-design gate is relaxed.
- A narrow base-R adapter enumerates crude OR tables, bounds conventional Wald
  uncertainty, reconciles declared Wald methods, runs full and collapsed exact
  contingency tests, and checks arithmetic against printed rounding intervals.
  It uses existing dependencies and preserves native and standardized outputs.
- Candidate calculations cannot produce human judgments or qualified INSPECT-SR
  receipts. Unknown coding/methods and zero eligible units remain unresolved.
- Source bytes, findings, operational authorization and logs remain ignored.
  The reader still requires the exact adopted runtime, fresh qualification and
  later approval of the concrete source packet. No CLI substitution is permitted.
- Contracts and limitations: [source table reconciliation](SOURCE_TABLE_RECONCILIATION.md).


## 2026-10-11: Adopt the exact recovery runtime and requalify

- **Authorization:** The user approved adopting the assessed exact replacement,
  requalifying and completing the reviewed integration merge.
- **Binding:** Pin `codex-cli-0.161.0-medical-no-tools-v2` to executable SHA-256
  `c0d71948258e737855dd365f2dca4d9d2fb8a8dc34465b382405deff76f75798`
  and combined patch SHA-256
  `e9da9f65663a633f7ae0652bf2055eeace9850af1bf3d66698578d8c4850256d`.
  Source commit, catalogue, third-party pins, platform and policy limits remain fixed.
- **Evidence:** A fresh operational v4 receipt passes all 20 actual checks; the
  401 and other mandatory request-count probes each issue one request. Assessment
  receipts are not promoted; prior receipts fail the changed policy binding.
- **Boundaries:** Preserve historical binaries, patches and evidence. Leave global
  CLI/PATH/app/configuration unchanged. Source authorization and medical qualification
  remain separate. Final reviewed-head and merged-main CI/artifact evidence belongs
  in [PR #15](https://github.com/reblocke/forensic_metascience/pull/15).

## 2026-10-11: Recovery assessment passes; exact adoption remains separate

- The reviewed combined patch built from the pinned source, preserving the original
  native-tool ceiling, catalogue and third-party dependency pins. The candidate
  executable SHA-256 is `c0d71948258e737855dd365f2dca4d9d2fb8a8dc34465b382405deff76f75798`.
- Seven native regressions passed. All 20 actual CLI assessment checks passed and
  raw-evidence reauditing agrees; the 401 probe makes one request, as do the other
  required request-count probes. Omitted-setting controls preserve identical
  default tool declarations, including nested namespaces.
- This result is assessment-only and cannot prepare sources or authorize execution.
  The original adopted identity is unchanged. Adopting this exact hash requires the
  separate decision promised when assessment was authorized, followed by fresh
  operational qualification and reviewed software acceptance.
- No installed CLI, PATH, user configuration, source permission, medical criterion
  or scientific validation status changes. Historical failed and passing receipts
  remain preserved. Implementation-head CI passed all three lanes with zero
  failures/errors/skips and verified artifact hashes; final-head receipts belong in
  [PR #15](https://github.com/reblocke/forensic_metascience/pull/15).

## 2026-10-11: Assess an isolated authentication-recovery remedy

- **Authorization:** The user approved assessing an isolated source patch after
  the adopted runtime made three requests on a synthetic 401. This authorizes
  construction and assessment, not adoption of a new hash or real transmission.
- **Scope:** Preserve the original native-tool patch, source, catalogue, locks,
  executable and failed evidence. Add a separate combined assessment patch whose
  unauthorized-response handler bypasses recovery only when both provider retry
  limits are explicitly zero. Preserve ordinary and partially configured behavior.
- **Provenance:** Accept only the two retained source patches for build assessment;
  arbitrary rehashed patches remain invalid. The operational runtime and patch
  hashes stay unchanged. All 20 actual CLI checks and raw-evidence validation
  remain mandatory before recommending an exact candidate for adoption.
- **Build controls:** Keep the isolated compiler/cache/build work on the external
  drive. Record serial compilation, codegen units and LTO controls rather than
  treating differing build settings as the same executable. The initial build
  and local tests interrupted by internal disk exhaustion are incomplete evidence,
  not native regression results or software acceptance.

## 2026-10-11: Restore dependency monitoring and repair surfaced vulnerabilities

- GitHub confirmed alerts/security proposals disabled, with no documented rationale.
  Enabled both; verified the graph discovers Python manifests, the lockfile and
  workflows. An initially empty graph/scan was not treated as reassuring coverage.
- Weekly uv/Actions configuration uses `open-pull-requests-limit: 0`, allowing
  security proposals while suppressing routine version updates. Automatic merging
  remains disabled and branch-protection settings remain unchanged by user choice.
- Incorporate Dependabot #16/#17 history and update existing helper dependencies:
  pypdf 6.19.0, cryptography 50.0.0, Pillow 12.3.0, pytest 9.0.3 and Pygments 2.20.0.
  Raise pypdf's minimum to its security-fixed version. Add no packages and preserve
  every other locked package record, custom R method pins and scientific criteria.
- PR #15 remains separate and draft: its new authentication-error qualification
  probe found retries in the unchanged adopted Codex executable. Security updates
  do not accept that runtime, authorize source transmission or establish medical
  performance. Requalify any future Codex adapter against its final dependencies.
- Treat each surfaced alert as pending until GitHub confirms its patched version
  on merged main; record any remaining alerts explicitly. R archives and external
  runtime dependencies require separate monitoring, review and qualification.

## 2026-10-11: Correct citation scope and disposable authentication after review

- **Review finding:** Packet aliases enforced study/comparison report scope, but
  retained upstream paths could bypass that gate. Apply the same scope check to
  every uniquely resolvable document path. Unknown or ambiguous citations remain
  unresolved; historical imports and their matching rules remain unchanged.
- **Credential ownership:** Do not copy a shared rotating refresh token into a
  disposable runtime home. Use the pinned CLI's non-refreshing `chatgptAuthTokens`
  mode with an empty refresh token and an access-token expiry beyond the session
  deadline plus 30 seconds. Run login status in that isolated home. Unknown or
  insufficient expiry fails before launch; the operator refreshes their own login
  separately. No durable shared credential store or new interface is introduced.
- **Acceptance:** Add regression coverage before fixes and an actual loopback
  authentication-error probe. A 401 must end after one request, without refresh,
  retry or fallback, alongside the existing server/context failures. All 20
  qualification checks remain mandatory. Changed adapter/audit bytes invalidate
  earlier receipts; preserve them and obtain fresh acceptance before merge.

## 2026-10-11: Restore dependency monitoring and consolidate main

- **Evidence:** GitHub reported dependency alerts and security updates disabled;
  neither tracked documentation nor available history explains who disabled them
  or why. The dependency graph initially returned no manifests. A disabled or
  empty scan is not evidence that dependencies have no known vulnerabilities.
- **Decision:** Enable dependency graph/alerts and security-fix PRs for the root
  `uv` environment and GitHub Actions. Weekly Dependabot configuration sets
  `open-pull-requests-limit: 0`, suppressing routine version-update PRs while
  retaining security proposals. Automatic merging remains disabled. Record and
  review every surfaced alert rather than dismissing it to clear acceptance.
- **Coverage:** Verify discovered manifests and locked package versions after
  activation. GitHub monitoring does not cover the custom R method archive
  contract or the separately built patched Codex executable. Preserve those
  pins and their independent provenance/qualification requirements. Scientific
  pin changes, runtime adoption and new packages need their existing approvals.
- **Consolidation:** Complete PR #15 with the human-facing workflow documentation;
  merge only the reviewed head after fresh Python/native-R/report receipts and
  actual offline runtime qualification. Close #14 and #9–12 only after verifying
  their changes are incorporated. Preserve branches, tags and historical evidence.
- **Repository policy:** The user chose to leave branch protection unchanged.
  `main` is the leading branch, with review and CI enforced by the operator's
  merge procedure. No direct push, force push, new scientific criterion, source
  permission or medical-performance qualification follows from this decision.

## 2026-10-08: Adopt the exact patched runtime through fresh operational qualification

- **Decision:** The user selected and approved adoption of the passing local build
  as `codex-cli-0.161.0-medical-no-tools-v1`, limited to this backend. Pin macOS
  ARM64, executable hash `8229baba8ad7387cbf2636b0116c8abd6d94cf87f503b327c78abc47b44c619a`,
  source commit and reviewed native patch. Do not change global installation, PATH,
  the app or user configuration; different bytes need a new adoption decision.
- **Interface:** Operational qualification requires paired `--runtime-executable`
  and `--runtime-build-manifest`, exclusive with assessment arguments. Validate
  runtime/provenance before probes. Retained construction manifests keep their
  historical classification; receipt v4 records operational adoption separately.
  No v1/v2/v3 receipt or relabeled assessment receipt authorizes revised code.
- **Execution:** Policy v3 requires the tool ceiling in the canonical production
  command. Default-tool comparisons are loopback-only assessment controls. Launch
  uses the receipt's executable for login and generation and revalidates inside
  the lock before credentials, then again before accepting output. Dependency
  changes preserve failed attempts without import, retry or fallback.
- **Authorization:** Reprepare from original bundles under the new policy and
  qualification hashes. Authorization v2 remains unchanged, with fresh source-
  specific approval required. A valid runtime receipt supplies neither human
  source permission nor scientific qualification. No real study run is included.
- **Acceptance:** The nine test-first adoption regressions failed against the
  preceding code and pass after implementation. Actual operational qualification
  passed all 20 checks; synthetic preparation preserved the original bundle and
  its unapproved authorization produced a blocked attempt with zero model calls.
  Focused verification passed 145 tests with zero failures/errors/skips. Fresh
  final-commit three-lane CI and artifact hashes remain required before PR #15
  becomes ready for review; record those final receipts in the PR without rewriting
  earlier acceptance evidence.

## 2026-10-07: Accept offline intake and prepare one backend contract

- **Checkpoint:** The user's instruction to consider the preceding work done
  accepts offline intake/planning. It does not supply human verification or
  dispositions, execute a review, authorize source transmission or establish
  medical qualification. PR #14 is ready for review with verified hosted receipts;
  it is not merged by this checkpoint.
- **Next implementation:** Prepare the concrete sequential plan in
  [MEDICAL_REVIEW_LIVE_BACKEND_PLAN.md](MEDICAL_REVIEW_LIVE_BACKEND_PLAN.md).
  Select exactly one backend before changing the intentionally blocked live path.
  Backend choice and source-specific authorization remain distinct decisions.
- **Enforcement evidence:** The installed Codex command sandbox passed a small
  synthetic read/write/escape probe after correcting rejected override syntax.
  A local listener received no sandboxed connection. Preserve both attempts;
  neither proves complete harness/tool isolation, model availability or an
  enforceable monetary ceiling. Refuse unsupported restrictions rather than
  inherit broader user configuration or silently change runtime.
- **Scope:** Initial bounded generation tests the backend and development
  walkthrough. It does not establish full specialist orchestration, comparator
  fidelity or scientific performance. No production code, dependency, CLI,
  numerical contract or historical evidence changes at this planning step.

## 2026-10-07: Merge the offline foundation and begin a development walkthrough

- **Merge authority:** The user explicitly confirmed PR #13 after the initially
  supplied PR number was resolved. Merge commit
  `a26c2f4e45734861618d7f1bf53ec6d1eefb4ff4` has the same file tree as verified
  integration head `0f3f8a0b6967ef4c02d47b03416a4b110ee4e7e3`. The merge preserves
  the original branches and PR history. Earlier no-merge statements describe
  their historical milestone; this decision supplies the later merge authority.
- **Development scope:** Begin a local CRASH-3 source-intake and planning
  walkthrough using licensed public documents. Keep it development-only, with
  distinct publication identities, exact source hashes, missing representations
  and amendment/registry gaps. A supplied role does not prove source completeness.
- **Authority boundary:** No compatible Reviewer output is available locally.
  Do not fabricate a payload, findings, human disposition or completed coverage.
  A readiness report describes intake/planning only. Live execution and medical
  qualification remain pending their separate operational/scientific gates.
- **Workflow:** Record the sequential operator steps in
  [MEDICAL_REVIEW_WALKTHROUGH.md](MEDICAL_REVIEW_WALKTHROUGH.md). Source bytes,
  excerpts and diagnostic artifacts remain ignored; no dependency, scientific
  assumption, production code, record schema or CLI interface changes.

## 2026-10-06: Correct comparison routing and label reconstructed report scopes

- **Routing:** Treat an empty comparison `profile_ids` list as unspecified,
  equivalent to omitting it. Inherit the plan's selected profiles, including all
  four supported profiles when the overall design is unresolved. Explicit
  nonempty comparison profiles retain their scope; `other`, unknown applicability
  and unsupported-method reporting keep their existing behavior. Test-first
  regressions reproduced both missing specialist checks and the resulting
  planned-check refusal before the one-line fallback correction.
- **Presentation:** Precede reconstructed study fields with their study ID, and
  comparison fields with their comparison and parent-study IDs. Apply the existing
  escaping/wrapping formatter to these identities. Keep field values, evidence,
  context ordering and per-scope unknown summaries intact; JSON identities are
  unchanged. A failing multi-study/comparison regression preceded the correction.
- **History:** Existing plans, reports and source records are immutable; these
  fixes affect newly generated outputs rather than rewriting earlier acceptance
  evidence. Numerical qualification, INSPECT-SR authority, scientific criteria,
  dependencies and record/CLI contracts remain unchanged. Live execution stays
  blocked and medical qualification remains pending.
- **Delivery:** Prepare one integration branch/PR against `main`, preserving the
  five original draft PRs and their branch tips. Earlier acceptance at `cca0efa`
  is historical evidence; the integration commit requires fresh Python, native-R
  and report receipts and a focused review. Merging requires a separate decision.

## 2026-10-06: Close full-ticket coverage, rollback and evaluation display checks

- **Audit:** `MEDICAL_REVIEW_REQUIREMENTS.md` maps all ticket sections beyond
  MED-01–MED-27. Existing numerical/INSPECT-SR contracts, the old runner, Python
  manifests/lock and original R engines remain unchanged from the inspected
  baseline. Four upstream originals and the immutable ticket match their hashes.
- **Presentation:** All-page inspection found six clipped identifier labels in
  the earlier evaluation PDF. A failing regression preceded narrower evaluation
  wrapping and separate ID/label values. Exact JSON identities are unchanged;
  the shared appraisal formatter retains its existing default. The corrected
  actual CLI/R/Quarto suite passed five cases, including every-page text bounds;
  all 70 synthetic PDF pages were visually inspected.
- **Rollback:** Two actual drills disable scoped feature code without altering
  historical data. Finalized synthetic INSPECT-SR histories still render and
  actual pinned R outputs still qualify through the unchanged adapter.
- **Required runtimes:** Empty executable search paths cause the actual required
  R/Quarto tests to fail with zero skips; the acceptance checker rejects both.
- **Gates:** Source head `3f2a291` passed all hosted lanes and downloaded artifact
  checks. The correction/rollback revision needs its own delivered-head gates.
  Live execution remains blocked; real human/source adjudication, criteria and
  held-out medical qualification remain pending. No promotion or merge occurred.

## 2026-10-06: Bind descriptive evaluation to released sources and every declared attempt

- **Canonical boundary:** Export seven fixed R tables only from a completed, validated condition-release chain. Hash model-selected source versions for source-access comparison; the fuller human assessment bundle cannot make an upstream main-only condition matched. Preserve study units, partitions, profile tags, case-local references, assessment phases and all attempts. Unknown, literal NA, false and zero remain distinct.
- **Attempt dependence:** Add explicit per-attempt/stage outcomes and retain all declared cross-condition attempt pairs within case/track/planned repetition. Keep the older artifact union separately labeled as a union, never as single-run performance. No best retry selection, independent-finding inference, pooled test or composite score. Failed/blocked/not-started usage remains observable, with unknown totals and currency boundaries intact.
- **R execution:** Use the reviewed base-R driver and current R source bound to table preparation. Archive code/inputs and register produced outputs/logs, recording actual runtime/interpreter/input/output checksums and duration. No new package, scientific assumption or random calculation. Source/code/runtime drift or missing R retains failure, without publishing an eligible analysis or using a substitute.
- **Reporting authority:** Build private evidence-linked Markdown and opt-in Quarto reports from the explicit completed analysis. A separate qualification record retains pending medical performance, no default enablement and no official assessment. Human free-text metric rules are not interpreted as executable qualification criteria. Source matching, descriptive execution and operator attestations do not establish live workflow fidelity, equal runtime, credentials, actual blinding or held-out success.
- **Recovery correction:** A recovery run is already terminal when the plan's recovery-index publication occurs. If index publication fails, preserve that completed run and surface the publication error; do not attempt to rewrite its manifest as failed. This fixes a reproduced terminal-state exception without rewriting the original failed attempt or release receipt.

## 2026-10-06: Separate human threshold approval from write-once condition release

- **Definitions:** Leave the original plan's threshold field null. Freeze separate, explicit human criteria with units, denominator, aggregation, scope and direction. Preserve unknown values and zero. Approval requires the four ticket domains and finite supplied cutoffs; code does not choose scientific cutoffs or interpret free text as executable metric rules. No dependency or existing numerical contract changes.
- **Authority:** Human identity, qualifications, date and prior blinding are operator attestations. Approval and release do not establish authenticated credentials, actual blinding, complete review coverage, medical performance or an INSPECT-SR judgment. Actual scientific criteria and qualification remain separately authorized human decisions.
- **Release:** Require approved thresholds and source-adjudicated synthesis from the exact frozen reference/plan lineage. Publish one complete plan-scoped private receipt atomically with exclusive creation. Historical approvals stay readable; newly proposed approvals after release are refused. A different request cannot replace the release.
- **Recovery:** Preserve raw input, code and parent/archive hashes. If publication succeeds before a later failure, retrying the identical request verifies the original receipt and creates a new recovery record; the failed/interrupted original is preserved. Concurrent publication fails rather than overwrites. The feature remains opt-in; R outcome analysis and qualification reporting remain required.

## 2026-10-06: Require explicit synthesis membership and distinguish missing from empty stages

- **Traceability:** Stage-paired human packets retain original finding content, summary/notes and global numerical caveats, with opaque input/output/attempt scopes. Existing candidate assessments remain unchanged. Group membership is supplied explicitly within one packet/attempt; every input/output item is accounted for and conflicting interpretations are preserved. The program does not infer semantic duplicates or independent evidence from agent agreement.
- **Availability:** Missing synthesis cannot be treated as observed loss or zero loss. Whole-finding and caveat losses require a supplied, operator-declared completed pair, including when an item's general disposition is unresolved. A supplied empty synthesis can support an explicit human loss judgment, but never reassuring completed review coverage. Reported stage completeness is not an execution or qualified method receipt.
- **Human judgments:** Record separate primary grouping decisions and adjudication, literal caveat quote anchors, source evidence, error-stage labels, unknown distortion, timing and assessor shortfalls. Literal occurrence is traceability rather than proof of semantic preservation; qualifications, source inspection and blinding remain operator attestations. Stage structure or style can reveal origin.
- **Recovery and authority:** New private canonical records retain raw/code/parent/source bindings and same-scope immutable supersession. Failed preparation/input drift publishes no completed decision. All numerical/INSPECT-SR authority boundaries remain unchanged; no dependency, scientific threshold or default enablement changes. Threshold adoption, R analysis and medical qualification remain pending.

## 2026-10-06: Separate blinded candidate assessment from medical qualification

- **Source truth and access:** Human assessment packets include all supplied case sources for claim verification and counterevidence, while separately listing the model's source versions. This does not change the common-input model comparison or reinterpret supplement access as better reasoning. Case-local reference labels retain their case namespace.
- **Blinding scope:** Remove administrative condition/runtime metadata, private benchmark annotations, prompts and finding ID/category/severity/confidence. Preserve substantive claims, caveats, proposed numerical checks and original outputs. Normalize known staged citation paths and consistently pseudonymize source-object IDs. Unmapped paths and stylistic clues remain; effective blinding requires human operational review and is not certified by metadata removal.
- **Human authority:** Record private, source-linked primary judgments and adjudication, preserving disagreement and exact observation membership. Qualifications, independence, blinding, source inspection and per-view verification/revision times are operator attestations. Unknown timings remain null. Below two primary observations, retain an explicit shortfall; never convert candidate assessments to numerical receipts or INSPECT-SR decisions.
- **Immutable history:** Explicit same-scope, same-adjudicator, later-date supersession creates a new private canonical run with raw/code/parent/source bindings; predecessors remain unchanged. Empty views retain unavailable coverage. Explicit synthesis loss/distortion accounting, thresholds, R analysis and medical qualification remain separate unfinished deliverables. No package, scientific threshold or default enablement changes.

## 2026-10-06: Keep supplied evaluation candidates distinct from qualified live runs

- **Offline boundary:** Bind candidate inputs to an explicit completed source-packet run. Preserve exact raw outputs, operator-reported runtime/usage, every declared attempt, and unreported packets. Ingestion invokes no backend or search and establishes no source-transmission permission, live execution, upstream-workflow fidelity, or medical performance.
- **Source resolution:** Resolve exact staged citations through existing canonical evidence identities using only selected source versions. An annotated but unselected supplement cannot become exact evidence. Original bundles and raw model fields remain unchanged; exact anchoring is still a proposed transcription.
- **Lossless accounting:** Preserve reviewer and synthesis findings independently, including failed/partial attempts. Do not infer semantic deduplication or synthesis membership; these require the later blinded source assessment. Repeated local imports are not independent model observations. Unknown usage remains null and failed-attempt reported costs remain available.
- **Authority and recovery:** Reject forged model human/official fields and invalid output schemas into preserved failed attempts; no eligible candidate artifact is published. Valid candidates remain human-pending with empty qualified-result IDs and null official assessment. Registered raw/code/parent/source bindings govern reuse. Existing method receipts, INSPECT-SR stores and human workflows are untouched.
- **Schema-less source leakage:** The upstream output contract has no schema-version field. A test-first regression reproduced staging a complete Reviewer output as an analysis source; reject its recognizable record vocabulary during bounded source privacy preflight, including nested copies. This adds no source-fidelity or arbitrary-prose confidentiality claim.
- **Remaining:** Blinded candidate assessment/adjudication, pre-unblinding threshold adoption, R analysis and explicit qualification reporting remain engineering work. Clinical qualification needs authorized held-out evaluation and an approved decision.

## 2026-10-06: Keep benchmark answers and unselected context out of source packets

- **Source equivalence:** Stage all declared conditions/tracks/repetitions from a frozen reference ledger, with common manuscript-only input and identical adapted full-bundle source bytes. Preserve main-only upstream as unmatched where appropriate. Opaque packet IDs and the declared seed provide reproducible administrative ordering; execution remains not requested.
- **Leakage boundary:** Reviewer roots contain exact sources, a minimal source index, and public instructions. Exclude private human/reference records, benchmark evidence annotations, original private paths, document-derived reconstruction and bundle override rationales. Adapted reviewers receive the same public questions/safeguards and reconstruct applicability from staged sources. Original-path aliases and condition/runtime mappings remain in the separate private administrative record; historical bundles and raw outputs are unchanged.
- **Comparator fidelity:** Retain exact upstream reference files without introducing medical prompts or pretending those originals form a complete executable workflow. Original comparator execution stays blocked until its full pinned workflow, effective runtime and permissions are separately established.
- **Mislabelled private inputs:** A valid bundle can still point an analysis-output role at a private record. Reject protected source-store locations and recognized private/control schemas in bounded JSON, including copied or nested records, before creating reviewer workspaces. This is a staging privacy floor; arbitrary prose/unknown formats still require operator corpus review and source-specific transmission approval. Existing bundles and historical records remain unchanged.
- **Mixed aims:** Generic packet questions preserve the plan's declared initial-profile union, including comparison-level aims. A test-first trial-plus-prediction regression caught primary-profile-only narrowing and now protects the prediction module. Profile hints remain distinct from document-derived context or evidence.
- **Enforcement scope:** Immutable private runs retain request/code/parent lineage and exact inventories. Files are read-only and non-executable; directories are read-only. Explicit byte/file/packet/JSON limits fail rather than truncate or change applicability. Copying drift preserves failure. File modes and a minimal workspace are not proof of a backend sandbox, no-egress enforcement, or successful assessor blinding; live backends remain blocked.
- **Remaining:** Blinded candidate packets/adjudication, threshold adoption, R analysis, explicit qualification reporting and the full exit audit remain open. Synthetic staging tests establish no medical detection performance or independent human reference truth.

## 2026-10-06: Preserve source-reference adjudication before candidate evaluation

- **Reference boundary:** Add private, operator-attested source-reference inputs and frozen ledgers bound to an explicit completed evaluation plan. Preserve independent observations, disagreements, plausible-but-wrong concerns, unresolved issues and exact canonical evidence. Every assessor observation must have one explicit adjudication disposition; shared quotes do not cause automatic deduplication.
- **Human limits:** Distinct private identities, domain qualifications, source-byte review and condition blinding are attestations, not authenticated credentials or proof of independence. A single-assessor shortfall requires an explicit reason and remains visible. Existing INSPECT-SR human contracts and stores are unchanged.
- **Coverage:** Empty reviewed reference scopes retain missing required source groups and never claim universal cleanliness. The ledger bounds the reference universe; it does not establish sensitivity to every possible scientific defect, medical performance or an official assessment.
- **Storage:** Canonical private runs preserve exact raw input, code and parent-plan manifest binding. Mid-freeze drift retains failed attempts; repeated freezing creates a new attempt. Registered artifact and semantic/source bindings govern reuse. Source/prompt changes require new dependent planning.
- **Bounded artifacts:** Plan and ledger size guards cover the actual indented JSON, generated record identity and trailing newline. Test-first regressions reproduced both omissions. Refuse oversized output before publishing a completed stage; ordinary plan identities and scientific content remain unchanged.
- **Remaining:** Model source packets and blinded candidate-adjudication packets, pre-unblinding threshold adoption, R analysis and explicit qualification reporting remain unfinished. No live evaluation or actual human reference adjudication was performed by synthetic acceptance tests.

## 2026-10-06: Freeze evaluation inputs before preparing blinded comparisons

- **Sequence:** WP4 source head `83e6252` passed the required hosted PR and push lanes. Start WP5 on a stacked branch without merging any earlier PR or implying operational/medical acceptance.
- **Comparison boundary:** Preserve all three conditions. Common-input source access is identical; full-bundle access is identical for the single-reviewer and medical adaptation. The pinned unmodified Reviewer remains explicitly unmatched when main-only access lacks supplied supplements. An unsupported multi-document adapter is refused rather than invented. Runtime equality is declared planning metadata, not an observed or isolated architecture comparison.
- **Dependence:** Bind declared groups, canonical study/report IDs and exact source bytes across versions/aliases. Prevent development/held-out partition crossings and relabeling analyzed/synthetic cases as held-out. These checks do not establish empirical novelty or independent study relationships.
- **Authority:** The initial plan/freezing increment preserves raw inputs, prompts/configuration, upstream attribution and code under canonical private runs. No transmission, search, live comparator, assessor decision or threshold is authorized. Threshold adoption and qualification remain unfinished; the strong single-reviewer template uses the same clinical evidence responsibilities rather than a deliberately weak baseline.
- **Delivery:** The full WP5 still requires blinded packets, source-ledger/adjudication tooling, pre-unblinding threshold adoption, actual R analysis and qualification reporting. Do not equate the planning stage's completion with medical performance evidence.

## 2026-10-06: Reject reassuring coverage with planned source gaps

- **Audit finding:** Routing and imports retain missing required source groups as `required_source_gaps`, while the no-issue validator checked only `unresolved_required_sources`. A simulated completed declaration could therefore pass despite the actual plan's source gap. Existing imports remain unassessed/unverifiable; this gap did not qualify their coverage.
- **Correction:** Check both fields before accepting `no_issue_identified`. Preserve the legacy field guard and historical artifacts. A real import-to-validator regression keeps the missing-source row, rejects a reassuring declaration, accepts a gap-free positive control and rejects the legacy-gap control without rewriting the imported coverage.
- **Authority:** This enforces the ticket's existing coverage rule, not a new scientific assumption. Source/evidence identity, numerical qualification and human contracts are unchanged.

## 2026-10-06: Add a byte-verified canonical CRAN fallback for environment preparation

- **Trigger:** Both WP4 hosted runs failed their native/report setup on attempts 1 and 2 with HTTP 429 before executing those tests. Python passed; missing native/report receipts remain failed acceptance. Another unchanged retry is not treated as a solution.
- **Correction:** Add `cran.r-project.org` as the third explicit source URL for the existing statcheck 1.5.0 and simdistr 1.0.1 archives. Independent retrieval matched the locked SHA-256 values `a7d9f97adfd2409e0facd9bc569ddd3851200e2275b1d089086816179101593f` and `2868bbb369dc07070f22dec1847b36efd8086da0e2e0804f894798fc0591da99`. Versions, hashes, runtime imports and installer behavior remain unchanged.
- **Boundary:** Existing preparation code still tries each configured URL once, refuses hash mismatches immediately and never overwrites an archive. New regressions exercise the actual lock's URL order after two simulated rate limits, with synthetic bytes. Those regressions test recovery; actual hash verification is a separate recorded download check. Production remains offline and gains no installation or retrieval path. New-head hosted native/report receipts are still required.

## 2026-10-06: Bind original-source navigation to protected versions and report roots

- **Scope:** New private report models include an additive navigation record derived only from their source bundle. Original sources are rechecked for hashes/containment before generating links; unavailable documents never receive a path. The scope/source index and exact evidence references open the original version, preserving source IDs, hashes and locators rather than replacing them with a hyperlink identity.
- **Paths:** Encoded repo-relative targets resolve from the canonical `<output-root>/<study>/<run>/reports/medical_review` layout, including custom private output depths. The stored root is validated against the actual report run on read. Model-supplied URLs, fuzzy references and unrelated filesystem paths cannot become link targets. No retrieval, execution or transmission is introduced.
- **Pages and history:** PDF targets use a declared zero-based page index only, converted to one-based navigation. An unknown index or non-PDF source has no invented page target; a link is not visual/source-semantic verification. Historical reports bound to an older renderer may lack navigation and remain readable without rewriting original artifacts. Existing proposal, source, numerical and human identities are unchanged.

## 2026-10-06: Pin verification/editor templates and exercise paired medical safeguards

- **Prompt scope:** Require reviewed counterevidence/editor template hashes alongside the existing module prompts. New plans/replays bind their bytes; tampering or omitted stage provenance fails closed. Templates grant no execution or search permission. Counterevidence remains supplied offline and reports remain deterministic; no editor backend is enabled.
- **Semantic evidence:** Paired synthetic supplied-response replays cover time-zero alignment, null-crossing/subgroup claims, precise nonsignificance, development versus deployment scope and missing harms ascertainment. A dated SAP amendment/supplement demotes a supplied criticism while the missing-amendment control stays unresolved. These prove routing, identity/history and report behavior, not model detection or medical reasoning.
- **Presentation:** Display explicit supplied `reporting_gap` groups separately from material concerns and optional improvements, preserving all original categories/proposals and group identities. This is not inferred semantic reclassification. Preserve exact JSON values while wrapping long displayed hashes and separating long field labels/values onto their own paragraphs; actual native-result HTML/PDF retains qualified/unqualified/blocked status and proposed input authority.
- **Verification boundary:** Real R producers are shared by native and report integration, avoiding fabricated positive receipts. Synthetic CI artifacts are explicitly allowlisted and required. Visual PDF inspection found clipped 64-character hashes despite successful text extraction; a failing regression preceded the display fix. Software checkpoint evidence remains separate from live and medical qualification, and final WP4 acceptance still needs its full audit/hosted gates.

## 2026-10-06: Link existing numerical qualifications without creating new authority

- **Read-only boundary:** Explicit terminal same-study numerical runs provide registered v4 receipts and v2 results. Apply the existing candidate qualifier to the medical bundle's scoped canonical evidence; do not alter routes or write results, receipts, candidates or human judgments. Missing source bindings remain unqualified, partial/failed/blocked coverage stays visible and no handoff supplies review reassurance.
- **Provenance:** Preserve original proposal/run, source/bundle, numerical manifest, parsed receipt/results and native output hashes. Distinguish native hashes captured at handoff from native files already registered in the original manifest. Archive the existing qualifier/identity code with the medical handoff adapter and request; later artifact/native drift fails closed.
- **Repeated references:** New passes declare `record_references_unique=true`, keeping identical arithmetic/method identities once while preserving every raw attempt and lineage. Historical passes without that setting keep their original representation. A fresh pass can normalize a historical dossier without rewriting any prior report.
- **Manual packet:** Include exact numerical and input-review IDs alongside proposal/evidence/human references. Archived older packet fields remain readable; the current renderer requires complete new numerical references. All automatic adoption and official assessment fields remain false/null.
- **Evidence boundary:** Synthetic native tests execute the pinned R engines; controlled partial/zero-evaluated negative fixtures test contract behavior only. Quarto tests retain proposed-transcription and unqualified-arithmetic labels in actual HTML/PDF. Remaining scenario audit, delivered-head hosted gates and WP5 are still required; no medical performance qualification is claimed.

## 2026-10-06: Preserve verification, human and report authority separately

- **Lineage:** Append counterevidence/arithmetic and report stages as fresh canonical runs bound to the exact parent manifest and original proposal. Preserve raw bytes and reviewed code, including failed attempts. Historical arithmetic is not silently recomputed under changed calculator code; its archived code/contract is checked without executing an arbitrary historical snippet.
- **Human boundary:** Explicit private operator attestations bind source bytes, locators, rationale and the full original proposal hash. Same-reviewer revisions supersede immutable prior records. Conflicting reviewers are displayed without automatic adjudication. Software validates declarations, not the independence or correctness of human reading.
- **Numerical inputs:** Keep source-semantic attestation separate from concern disposition and arithmetic execution. Every typed numerical input/semantic assumption needs an exact source binding. Original results retain proposed-transcription status; no arithmetic/input-review sidecar qualifies a method or INSPECT-SR candidate.
- **Reporting:** Deterministic conservative grouping accounts for every proposal and retains all originals, members, severity/confidence, alternatives and caveats. Source text is escaped before trusted current-run Quarto consumption. Markdown is default; real HTML/PDF are opt-in and retain runtime/log receipts. Compact source/context/coverage summaries coexist with exact JSON and full finding/provenance history. No editor model, new dependency, official judgment or automatic adoption is added.
- **Partial milestone:** Python, native-R and real report lanes pass locally at this checkpoint. Qualified existing R-result handoffs, remaining scenario audit and WP5 tooling are still required; no full WP4 or medical-performance acceptance is claimed.

## 2026-10-06: Keep bounded arithmetic separate from qualified R evidence

- **Scope:** WP4 begins with counts/percentages, mutually exclusive same-population/timepoint flow, unadjusted binary contrasts and diagnostic 2×2 arithmetic. Existing R engines, method receipts and INSPECT-SR mappings are untouched. Source transcriptions and semantic assumptions remain proposed, regardless of arithmetic correctness.
- **Contracts:** Exact typed requests bind study/comparison, bundle/evidence, population, horizon, orientation, raw inputs, reported precision/tolerance and calculator code. Results preserve raw requests and explicit 34-digit Decimal precision; qualified-result/candidate eligibility is false. Unknown authority fields and generated-code requests are rejected.
- **Guards:** Incompatible estimation/population/horizon/orientation/denominators are not comparable. Case-control/unknown-sampling PPV/NPV requires an explicit sourced target-prevalence assumption. Zero cells retain infinite/undefined states without continuity correction. Flow exclusivity remains an evidence-dependent assumption. No inferential-method or clinical threshold is invented.
- **Partial milestone:** Pure arithmetic tests pass; CLI/storage, verified-input records, qualified-reference handoff, counterevidence, human decisions and Markdown/Quarto reports remain required before WP4 acceptance.


## 2026-10-06: Keep live medical execution blocked while delivering bounded replay

- **Authority:** Source-scoped authorization binds exact bundle/source hashes, classifications, provider/backend/model, purpose, tools/search, time validity and a private human approver. Application offline mode wins. Authentication or registry-network permission does not authorize source transmission.
- **Backend gate:** No live backend has a verified filesystem/tool/egress restriction implementation, so every live request is refused and retained as a blocked attempt. This implements the ticket's explicit blocked-live alternative without an insecure fallback. No prompt-only or staging-only isolation claim is made. A live smoke test and sentinel isolation require a later approved backend.
- **Replay/recovery:** Run only the trusted offline importer in a bounded child process without inherited provider credentials. Retain exact bytes and canonical import lineage. Every requested attempt and final result is immutable; resume creates a fresh run and requires matching hashes/settings plus valid registered receipts. An interrupted import can be regenerated only as a new explicitly resumed attempt, preserving its earlier manifest/artifacts.
- **Resources:** Enforce a source-byte cap before replay and a subprocess timeout using the remaining duration allowance. Measure local setup rather than claim it has an OS-level hard deadline. Support one local session and no automatic retries; refuse unsupported settings. Record unknown token/cost values as null and preserve failed coverage. No paid fallback or spend-ceiling claim.
- **Verification:** Real local CLI/storage/worker tests cover offline precedence, source/runtime/search authorization, malicious instructions retained as data, actual worker timeout, incomplete-stage recovery, unsafe roots/symlinks, missing receipts and changed dependencies. These are engineering evidence, not live isolation or medical-performance evidence.


## 2026-10-06: Bind medical planning to evidence, comparison scope and reviewed prompts

- **Reconstruction:** Reported facts, competing interpretations and preferred designs are separate. Each asserted fact/interpretation requires evidence within a reviewed study/report mapping. Comparison context is reconstructed separately and does not inherit a study-level estimand. These are proposed transcriptions/interpretations, not source-semantic verification.
- **Routing:** Implement four initial profiles and an explicit conservative union for unknown design. Recognized systematic-review/methods scope remains unsupported. Protocol checks state their planned-stage remit. Every scoped check records required source gaps; a comparison cannot borrow a source assigned only to another report. Planned overrides that disappear outside selected catalogue scope fail explicitly.
- **History/extraction:** Source IDs can have multiple immutable canonical versions with acyclic supersession. Compare dates only at declared precision. Existing pypdf/UTF-8 extraction retains text and original private source references while marking table/reading-order/sign fidelity unsupported or unverified. Text files have no invented page counts; empty PDF pages are extraction limitations.
- **Prompts/guidance:** Narrowly adapt two pinned Reviewer prompts with exact originals and MIT attribution. Validate every shared/module prompt hash and reject unsafe paths. The plan/context/preflight bind import identity; mid-import code/source/plan drift preserves a failed raw attempt. External reporting packs remain unapproved/unavailable, with no guideline-specific assertions or model-memory reconstruction.
- **Limits:** No model calls or new dependencies. Planning profiles are implemented, but detection performance, authorized execution, counterevidence/human records and rendered reports require later work packages.


## 2026-10-06: Preserve native source pins when a CRAN mirror is rate-limited

- **Trigger:** WP1 hosted native-R and report jobs failed before tests because the existing CRAN source server returned HTTP 429. Their missing receipts correctly failed acceptance; local passes did not waive hosted gates.
- **Change:** Add the official `cloud.r-project.org` source URL as one explicit fallback for the already pinned statcheck and simdistr archives. Both fallback archives were retrieved and independently matched the existing SHA-256 values. Package versions, hashes, runtime imports, R method behavior and qualification requirements are unchanged.
- **Boundary:** The environment-preparation helper tries each configured URL once with a 30-second timeout. Transport/unavailability failures may reach the next locked URL; a hash mismatch immediately aborts. Existing destinations are never overwritten. This helper is used only by test-environment setup, never production pipeline execution.
- **Verification:** Three new regressions failed before implementation and passed after it; they cover a rate-limited primary, identical fallback bytes, immediate hash-mismatch refusal, exhausted sources and preserved destinations. Actual downloads of all three pinned archives passed their hashes locally. Hosted evidence on the corrective head remains required.


## 2026-10-06: Keep medical reading imports separate from qualified evidence

- **Scope:** Implement FM-MED-01 inside this repository as an optional feature. The accepted sequence starts with offline import, then adds bundles/profiles, controlled execution, verification/reporting and evaluation readiness. Existing numerical engines, method qualification and INSPECT-SR routes remain unchanged.
- **Offline boundary:** Preserve exact imported bytes and all finding fields. Pin the inspected upstream schema by SHA-256 because it has no version field. Preserve the upstream MIT notice. Adapter provenance does not establish an imported output's generating revision; absent model/backend/prompt data remains unknown. Unsupported shapes and identity conflicts fail closed.
- **Identity/storage:** Reuse existing source/evidence and `forensics_run_v3` helpers. Deterministic import identities bind the bundle, exact output bytes, adapter/reused-helper hashes and declared origin. Ignore-protected private roots are mandatory. Sources, completed artifacts and duplicate findings are never overwritten. An explicit 20 MiB JSON limit fails instead of truncating inputs.
- **Scientific boundary:** Upstream assessments and proposed numeric checks are retained original data. Imported coverage is unavailable, even for `ok` or empty findings. Declared exact-anchor resolution is separate from source transcription/visual verification. No new threshold, scientific method, official judgment or candidate route is introduced.
- **Delivery gates:** Software acceptance, authorized live operational testing and held-out medical performance qualification are tracked independently. WP1 does not authorize transmission/search or establish medical review performance. Live/human/report features remain pending until their sequential work packages are delivered and checked.
- **Verification:** Test-first importer cases failed because the new package was absent, then passed after implementation. Exact baseline and final receipts are recorded in `HANDOFF.md`; the acceptance map retains remaining scenario coverage explicitly.


## 2026-09-29: Use the locked Python runtime and record the completed FM-12 gate

- **Runtime decision:** Both shell entrypoints now invoke Python through `uv run --offline --locked python` for manifest operations and category stages. This removes their prior dependence on whichever system `python3` happened to be first on `PATH`. Registry network opt-in remains separate from dependency preparation; package resolution stays offline during execution.
- **Affected outputs and migration:** No schema, scientific method, package pin, or historical output changes. New run-scoped outputs use the same contracts with the declared locked Python environment. Existing artifacts and human submissions are preserved.
- **Acceptance status:** PR #5 merged at `ee121274f093df984803479fdce92385a9ad4596`; Python, native R, and report/review jobs passed on that merged commit in [run 36328679295](https://github.com/reblocke/forensic_metascience/actions/runs/36328679295). This supersedes older dated statements below that FM-12 or the PR is open. The blocked rounding-bias, sequence, and unimplemented SPRITE capabilities remain separate deferred items, not reasons to relabel the passed gate. See `docs/TODO.md`.

## 2026-09-27: Close follow-up evidence and validation findings before FM-12

- **Candidate/report contract:** Candidate evidence advances to `inspect_sr_candidate_evidence_v2`, its dossier to `inspect_sr_candidate_dossier_v3`, and the report model to `inspect_sr_report_model_v3`. Candidates retain result identity, metric, numeric value, P value, nullable anomaly flag, source scope/locator, details, and native-output reference. Candidate IDs bind these fields and linked evidence. Reports show source raw values, unresolved mapping reasons, and early-stop rationale. These remain candidate records and never set official responses.
- **Duplicate counts:** The existing candidate threshold remains two or more duplicated fields among x, SD, and n. `n_flagged`, standardized anomaly flags, and `duplicate_flag_rows` now count that same candidate predicate. `duplicate_any_field_rows` separately counts rows with any repeated field. No threshold was added; previous run receipts retain their historical meaning.
- **Receipt and human-record validation:** Python candidate ingestion and R receipt creation enforce declared applicability/execution/result states, integer counts, and state/count consistency. Reviewer/finalization validators reject null or non-text rationales and reject early-stop records without a nonblank reason plus serious-concerns overall and domain judgments. Existing v4 receipt and v3 human-record schemas remain unchanged; older records are not rewritten.
- **Registration wording:** Source claim output advances to `registration_source_claims_v4`. Non-randomized and quasi-randomized wording, mixed contradictory claims, and multiple registry mentions without an index-trial mapping remain indeterminate. A single unambiguous source ID may still match or mismatch its counterpart. Existing v3 claim files remain historical.
- **Affected outputs and migration:** New candidate dossiers, review models, duplicate receipts/summaries, and registration claims use the corrected contracts in fresh outputs. Historical artifacts and human records are preserved and are not upgraded in place. No default synthesis rule, new method threshold, dependency, or source-trial judgment is introduced.
- **Verification boundary:** The prior hosted pass on `51fa32a` is a checkpoint only. FM-14 changes require fresh Python, native R, and report/review receipts on one final PR head before FM-12 can close or PR #5 can merge.

## 2026-09-26: Keep rounding-bias blocked and close acceptance with fail-closed lanes

- **Decision:** The current numeric input contract supplies already-printed values and decimal precision, not independent higher-precision observations. Rounding-bias therefore uses method revision `rounding_bias_blocked_v1`, preserving the input count while returning `applicability=unknown`, `execution=blocked`, `result_status=indeterminate`, zero evaluated units, and null findings. The candidate adapter rejects that method ID even if a malformed or fabricated completed receipt is supplied. This supersedes the earlier execution/qualification proposal below; no inferential assumption or threshold is added.
- **Execution gate:** Python, native R, and report/review lanes run inside a network namespace after environment preparation. The namespace process drops back to the original runner UID/GID and receives only the required runtime variables. JUnit validation fails on empty, skipped, failed, or errored suites; artifact uploads fail when required receipts are absent. R/package and report versions remain pinned in the existing manifests.
- **Report behavior:** The assessment report converts different evidence/candidate records to fixed scalar table cells. Quarto intermediate outputs are staged in a private temporary subdirectory; final HTML/PDF writes are checked for containment, leaf symlinks, and collisions.
- **Migration and affected outputs:** No receipt/result/review schema changes are required for these repairs. New numeric runs carry the blocked rounding-bias receipt revision in `numeric_method_receipts.csv`; their rounding-bias raw file remains header-only and no `scrutiny_rounding_bias` candidate is created. Historical results and human records are unchanged. See `docs/INSPECT_SR_ACCEPTANCE.md` for test mapping.
- **Verification boundary:** Local lane passes do not complete FM-12. All three hosted lanes must pass on the final PR head and merged `main`, without skipped required tests and with retained JUnit, runtime/source hashes, native outputs, and synthetic reports.

## 2026-09-25: Repair INSPECT-SR review provenance and native result acceptance

- **Decision:** A private `inspect_sr_source_snapshot_v1` now binds one assessment to versioned source records and evidence records and rechecks the source bytes at review time. The local CLI creates and stores the manifest before reviewer submission. Finalized reports and actionable synthesis exports resolve the complete stored two-reviewer, adjudication, and finalization chain. A caller-supplied hash alone cannot establish currency. Human records remain append-only and private.
- **Identity and migration:** Reviewer submissions, adjudications, resolved reviews, and finalizations advance to v3 content identities. The assessment validator now checks its trial/guidance identity. Newly prepared local source versions use v2 with a private source path for byte rechecks. `method_receipt_v4` requires method-specific output fields and reconciliation of returned case/group identities before a completed no-finding state; `inspect_sr_synthesis_export_v3` requires a verified review chain. Older v1/v2/v3 records remain historical; no automatic upgrade or human-response conversion is performed.
- **Affected outputs:** New local private `snapshots/<sha256>.json`, `source-versions-v2/`, v3 human records, and `reports/<assessment-id>/<revision>/` models/HTML/PDF. New numeric runs write v4 `numeric_method_receipts.csv`; candidate mapping and run manifests require v4. New synthesis exports use v3. Historical run directories, source files, annotations, and `run-b2.html` are unchanged.
- **Report candidate acceptance at that checkpoint:** Report models had advanced to `inspect_sr_report_model_v2`, with candidate routes requiring exact evidence, locators, and one same-run evaluated v4 receipt. The 2026-09-27 decision above supersedes this output version with report model v3 and candidate evidence v2.
- **Execution boundaries:** CSV input retains printed text, leading-zero identifiers, and literal `NA`. Duplicate source filenames are unresolved unless a persistent source ID selects one. Optional scrutiny sequence diagnostics fail closed at the direct R entrypoint. Public payloads remain explicitly allowlisted, with approver identity only in a private approval record. No new dependency or scientific threshold was introduced.
- **Open scientific decision:** The current rounding-bias wrapper passes already printed values to `scrutiny::rounding_bias` using the same decimal precision. The package computes `reround(x, digits) - x`; synthetic printed values therefore yield zero by construction. Independent qualification of that default method remains open pending an approved input/method contract. Do not interpret its current no-finding result as evidence that original unrounded measurements were free of rounding bias.
- **Verification:** Regressions were written before the CSV/path/source and receipt fixes. Exact final test, render, and hosted CI receipts are recorded in `docs/HANDOFF.md`; FM-12 remains open until those lanes and the rounding-bias decision are resolved.

## 2026-09-25: Bind native numeric results to run and source evidence (FM-04/FM-05 repair)
- **Decision:** The numeric R runner accepts the active manifest `--run-id`, preserves its historical standardized CSV, and additionally writes `numeric_standardized_results_v2.csv` with a run-scoped result identity, exact source locator where available, and source evidence IDs. Numeric evidence identity is derived from a source-version SHA-256, exact locator, extracted raw value, and parser revision. If any source identity, raw value, or locator is missing, the record remains unresolved. Candidate mapping requires the v2 result contract and verifies evidence IDs against both the method receipt and source evidence content.
- **Context:** Earlier results exposed ordinal `case_id` values without a durable source identity, and the R runner generated a receipt run ID unrelated to the manifest. Candidate mapping checked that an evidence ID existed but not that the method had evaluated it.
- **Output impact and migration:** New runs add `metadata/source_versions.json`, `metadata/source_evidence.json`, and `numeric_standardized_results_v2.csv`; receipt schema is `method_receipt_v3`. The legacy standardized CSV remains unchanged for historical/compatibility consumers. No old ordinal case ID is promoted to evidence identity.
- **Verification:** Synthetic pinned-package integration passes a producer-to-candidate path and confirms run IDs, evidence membership, and exact locators. Missing-locator and missing-source cases remain unresolved. No source-paper analysis was run.

## 2026-09-25: Bind human review records to immutable identities (FM-10/FM-11 repair)
- **Decision:** Reviewer submissions, adjudications, resolved reviews, finalizations, and synthesis exports advance to v2 where identity or privacy validation changed. Submission/finalization content hashes are revalidated; resolved finalization preserves its resolved-review, both reviewer-submission, and adjudication IDs. Altered, incomplete, or stale finalizations cannot produce synthesis dispositions. Public export payloads omit reviewer/approver identity; the CLI stores its explicit approval identity in a separate private receipt.
- **Context:** Mutated review content could retain the old ID, finalization discarded adjudication provenance, and public exports serialized `public_reviewed_by`.
- **Workflow:** `scripts/inspect_sr.py` provides local-only preparation, evidence, independent review, adjudication, finalization, validation, candidate mapping, rendering, and explicitly allowlisted export. Human records are write-once under ignored `data/private/inspect_sr/`.
- **Verification:** Synthetic identity-tamper, adjudication-preservation, pending-check, privacy-canary, and CLI candidate-path tests pass. No public export or author contact was performed.

## 2026-09-25: Require complete method receipt accounting (FM-03 repair)
- **Decision:** Current native outputs use `method_receipt_v3`. A completed receipt requires every eligible evaluation unit to be evaluated with no failures; a partial receipt requires evaluated and failed counts to account for every eligible unit. Invalid or unknown statcheck result schemas fail, while a valid empty logical result schema means the report text was evaluated without a finding. Missing dependencies remain `dependency_missing`.
- **Context:** Receipt validation previously treated short output tables as complete, accepted unknown statcheck results, and allowed zero-row valid output to be confused with a missing package.
- **Output impact and migration:** Newly generated `numeric_method_receipts.csv` records use v3. Python candidate mapping and run manifests require v3; existing v2 files remain untouched and readable as historical data but are not implicitly promoted to current candidate evidence. Rounding-bias eligibility counts distinct eligible `(trial_id, digits_x)` groups; `n_input` continues to count input rows.
- **Verification:** Added R regressions for partial outputs without a `consistency` column, malformed statcheck types, missing dependencies, and valid empty statcheck results. A producer-path duplicate-group fixture reproduced incorrect completed/partial accounting before the fix. Pinned-package native verification is recorded in the active handoff after execution.

## 2026-09-25: Version negation-aware registry claim matching (FM-07 repair)
- **Decision:** Registry claim matching treats `non-`, `non`, `un`, and explicit negation before a matched term as indeterminate agreement. The expanded registry-claim schema advances to `registration_claims_v4`.
- **Context:** Substring matching incorrectly treated “non-randomized” and “nonrandomized” as a match to a registry value of `RANDOMIZED`.
- **Rationale:** Presence of a shared substring does not establish agreement when the source claim is negated. Source statements remain available for human interpretation.
- **Output impact:** New outputs from `legacy_claims_to_expanded` carry schema v4. Historical v3 files are unchanged and remain readable as historical records.
- **Verification:** New synthetic regressions for hyphenated, closed-form, and explicit negation failed before the fix and pass after it. No network retrieval or trial-paper analysis was used.

## 2026-09-25: Replace corrected meta composite with explicit evidence coverage
- **Date:** 2026-09-25
- **Decision:** The default meta workflow emits category coverage and source-linked screening-signal records. It does not normalize category metrics, impute missing values, combine them into a study score, assign a risk tier, or generate a judgment. The retired formula is available only with `--legacy-reproduction` and writes beneath isolated `legacy/` directories with schema `legacy_composite_v1` and label `NOT_INSPECT`.
- **Context:** The previous Python and R paths mapped missing values to reassuring constants and combined heterogeneous measures into a weighted tier; the randomization contribution used `1 - Fisher P`. Production R duplicated the scorer, so replacing one helper alone was insufficient.
- **Options considered:** Preserve the aggregate as a triage aid; replace it with a different score; or remove corrected-path scoring and report coverage plus source-linked signals.
- **Why this choice:** No calibrated composite is specified. Missing, failed, or unsupported evidence cannot be represented as reassuring, and candidate signals must remain visible without collapsing across categories.
- **Consequences / follow-ups:** Category extraction records report availability and retains source paths. Nonmissing summary metrics indicate evidence is present; missing category reports or all-missing metrics are unavailable. Existing sources do not reliably distinguish failed from unsupported categories, so both remain unknown. Existing flagged row results are passed as `screening_signal` records with their source file and unit. These are not INSPECT check responses or human judgments.
- **Methods/packages affected:** `src/research_project/meta_forensics.py`, `scripts/extract_meta.py`, `scripts/build_meta_inputs.py`, `scripts/run_meta_forensics.R`, `notebooks/lungtime_meta_audit.qmd`. No dependency was added.
- **Assumptions locked in:** Category-level assessment here means nonmetadata summary metrics are present; this is coverage, not method validity. Only preexisting explicit row flags are surfaced; the meta layer introduces no concern threshold.
- **Output impact and migration:** Corrected outputs are `category_summaries_v2_raw.csv`, `category_coverage_v1_raw.csv`, `candidate_concerns_v1_raw.csv`, `meta_evidence_coverage_v1.csv`, `meta_candidate_concerns_v1.csv`, `meta_evidence_coverage_v1_out.csv`, `meta_candidate_concerns_v1_out.csv`, and `meta_coverage_summary_v1.csv`; the report is versioned as `<study>_meta_audit_v2.pdf`. Prior `category_summaries_raw.csv`, `meta_category_scores*`, `meta_overall*`, and the old report PDF are deprecated in corrected mode and remain untouched on disk. Explicit legacy outputs move under `inputs/legacy/` and `reports/legacy/`; legacy scores and tiers are not consumed by corrected outputs or the report. The pipeline passes only explicitly requested categories; requesting `meta` alone does not force a category calculation.
- **Verification evidence:** Missing-only coverage, source-linked concerns, direct R corrected-run behavior, and a frozen legacy fixture were tested. Full Python tests, Ruff checks, R syntax parsing, and Python compilation passed. No category source-paper analyses or report render were run.

## 2026-09-25: Isolate forensic runs and separate pipeline stages (FM-05)
- **Decision:** Forensics and private manuscript-review runs use unique run directories with a manifest that records selected inputs, configuration, stage states, and output hashes. Extraction is the default; report rendering is opt-in. Network fetches require `--allow-network`, and `--offline` overrides that flag. Help and dry-run paths do not create outputs. Legacy nested meta-report lookup requires the explicit `--legacy-layout` option and is unavailable with run-manifest mode.
- **Context:** The previous orchestrator mixed preprocessing, method execution, diagnostics, and rendering in shared directories. It also required unrelated PDFs up front and could aggregate summaries from earlier executions.
- **Why this choice:** Run-scoped paths, input hashes, output receipts, and stage checks prevent stale cross-run aggregation while keeping method calculation independent of rendering. The private manuscript-review path remains independent of RCT category selection.
- **Consequences / follow-ups:** Runs are written beneath `data/processed/forensics_runs/<study>/<run-id>/` or `data/processed/reviews/<study>/<run-id>/`. Shared human manifests are not updated by these runners. Corrected meta extraction rejects source changes or availability changes and accepts only its active run's report tree. Network and report rendering now require per-run opt-in.
- **Methods/packages affected:** `scripts/run_pipeline.sh`, `scripts/run_manuscript_review.sh`, `scripts/extract_meta.py`, `scripts/extract_randomization_table1.py`, `src/research_project/run_manifest.py`, and `src/research_project/forensics_manifest.py`. No dependency was added.
- **Migration:** Prior shared outputs remain in place and are not overwritten. Consumers should read a run's own `processed/`, `reports/`, and `run_manifest.json`. `--legacy-layout` is an explicit read path for existing `reports/<category>/<study>/` files.
- **Verification evidence:** The regression for an input appearing after run initialization failed before the guard and passed after it. Full `PYTHONPATH=src .venv/bin/python -m pytest -q` passed (59 tests); scoped Ruff checks/format, shell syntax checks, changed Python byte-compilation, and `git diff --check` passed. Help/dry-run were verified output-free; the network-disabled transport stub and private-review dry-run passed. No source-paper analysis or Quarto render was run; FM-12 remains open pending native method/report integration gates.

## 2026-09-25: Gate baseline diagnostics by allocation design (FM-06)
- **Decision:** Separate reported variable-test records from recalculated level tests. Preserve one record per source P-value location, raw inequality, parent variable, and stable ID. Scope, method, tail, and analysis population remain `unknown` unless directly supplied; missing metadata prevents a computational comparison. One-versus-rest Pearson P values and `simdistr` require an explicit unstratified individual 1:1 design and expert opt-in. `simdistr` additionally requires a seed and source-reported percentage precision. Combined outputs are marked uncalibrated when variable dependence is unknown.
- **Allocation arithmetic:** The only supported allocation-count check is an unstratified single-list 1:1 fixed-block-of-four design. It requires explicit positive counts whose basis is randomized allocation, plus exactly one stratum and one list. Counts after post-randomization exclusions and multiple-stratum/list structures return unsupported status. This arithmetic record is separate from baseline hypothesis tests and does not produce a trustworthiness verdict.
- **Context:** The prior workflow repeated a variable-level P value across every categorical level, compared it with one-versus-rest Pearson tests, flagged absolute differences, pooled dependent P values, and ran `simdistr` with an invented three-decimal precision and no explicit seed/design.
- **Methods/packages affected:** `src/research_project/randomization.py`, `scripts/build_randomization_inputs.py`, `scripts/run_randomization_forensics.R`, `scripts/run_pipeline.sh`, and `notebooks/lungtime_randomization_audit.qmd`. No dependency was added.
- **Output impact and migration:** New inputs are `csf_input_v2.csv`, `reported_tests_v1.csv`, and `simdistr_input_v2.csv`. New run outputs are `row_level_results_v2.csv`, `reported_test_records_v1.csv`, `pooled_descriptive_v2.csv`, `allocation_arithmetic_v1.csv`, `randomization_run_receipt_v1.csv`, `simdistr_variable_pvalues_v1.csv`, and `simdistr_combined_descriptive_v1.csv`. The optional package input is `simdistr_runtime_input_v1.csv`. Earlier unversioned outputs and reports in old run directories are not rewritten.
- **Verification evidence:** Regression-first tests cover a multilevel factor, repeated and distinct source P-value rows, inequality preservation, canonical row-order stability, explicit design gating, fixed-block incomplete counts, post-exclusion/multiple-strata rejection, seed receipt, and no manufactured percentage precision. `PYTHONPATH=src .venv/bin/python -m pytest -q` passed (64 tests); scoped Ruff check and format, R syntax parsing, `bash -n scripts/run_pipeline.sh`, and `git diff --check` passed. Synthetic Quarto HTML and PDF renders passed using temporary inputs. R package `simdistr` is unavailable; the runner records `dependency_missing`, and same-seed package-native numerical reproducibility remains unverified. No source-paper analysis or dependency installation was performed.

## 2026-09-25: Distinguish numeric-method execution receipts from findings
- **Date:** 2026-09-25
- **Decision:** Emit one `method_receipt_v1` row per numeric method and optional sequence check. A completed no-finding result requires positive evaluated coverage; missing dependencies, blocked inputs, failures, partial runs, unrequested methods, and unimplemented methods remain distinct. Package probability is descriptive metadata, not an inferential p-value. SPRITE candidate arm differences remain descriptive until a method is implemented.
- **Context:** The numeric runner previously conflated package availability with execution, marked caught errors as available, treated an empty output table ambiguously, mapped GRIM probability to `p_value`, and generated anomaly flags from a fixed SPRITE placeholder threshold. Trial identity was also taken from the first categorical count-percent row.
- **Options considered:** Keep package-status notes and infer execution from table emptiness; or add explicit method-level receipts and preserve non-executed evidence separately.
- **Why this choice:** Method eligibility, execution coverage, findings, and human judgments need independent records. A missing or failed method must not be interpreted as a negative result.
- **Consequences / follow-ups:** `numeric_method_receipts.csv` is the execution record; `numeric_package_status.csv` is compatibility metadata only. `numeric_descriptive_arm_differences.csv` contains SPRITE candidate inputs without anomaly/severity fields. The lungtime numeric report requires receipts; the prediction-validation report displays them when present and labels their absence as unverified. Existing human annotations and stored historical outputs were not regenerated.
- **Methods/packages affected:** Numeric `scrutiny` methods, optional scrutiny sequence methods, `statcheck`, and unimplemented `rsprite2`/SPRITE path. No dependency or scientific threshold was added.
- **Assumptions locked in:** Statcheck evaluates the report text as one unit; each package map evaluates summary cases; duplicate checks evaluate summary cases; rounding-bias checks evaluate trial-by-precision groups. `not_implemented` means applicability is unknown; it does not mean ineligible.
- **Output impact:** Adds `numeric_method_receipts.csv` and `numeric_descriptive_arm_differences.csv`; changes `numeric_standardized_results.csv` by adding case IDs and removing fabricated SPRITE findings, and leaves package probabilities out of `p_value`; unavailable GRIM-family counts in `numeric_summary.csv` remain missing rather than zero. These versioned runner outputs are newly generated; historical files remain immutable.
- **Verification evidence:** Regression-first tests in `tests/test_forensics_categories.py`; synthetic execution of `scripts/run_numeric_forensics.R` wrote outputs only under a temporary directory. Full pytest and Ruff checks passed; R syntax parsing passed. The `scrutiny` package is not installed, so package-native execution and report rendering against generated package outputs remain open integration gates.

## 2026-09-25: Gate GRIM, GRIMMER, and DEBIT by documented summary semantics
- **Date:** 2026-09-25
- **Decision:** Introduce numeric eligibility method revision `numeric_eligibility_v2`; retain baseline medians as median observations and exclude them from GRIM/GRIMMER/DEBIT. Eligibility requires explicit statistic kind, supported measurement scale, raw status, unweighted analysis, matching analysis n, documented non-imputation/transformation status, and evidence. DEBIT additionally requires an explicitly Bernoulli scale.
- **Context:** Existing code routed continuous median/range observations to GRIM and treated bounded values as binary based on their numeric range.
- **Options considered:** Continue inferring semantics from numeric ranges; or fail closed when extraction metadata does not establish method applicability.
- **Why this choice:** Numeric values alone do not establish the statistic or measurement scale required by these methods. Unknown legacy metadata therefore remains unevaluated.
- **Consequences / follow-ups:** Existing stored study outputs are immutable and are not rewritten. New generated scrutiny cases and method inputs carry method revision and eligibility metadata. Missing metadata maps to method-specific ineligibility reasons and null method findings; it does not create an INSPECT response or study judgment.
- **Methods/packages affected:** Python numeric input builders; R `scrutiny::grim_map`, `grimmer_map`, and `debit_map` entry points.
- **Assumptions locked in:** Arithmetic mean means an explicitly reported arithmetic mean; `integer_valued` and `bernoulli` require source evidence. A granularity adjustment is accepted only when explicitly documented. No new transformation formula is introduced.
- **Output impact:** Affected generated artifacts are `scrutiny_input.csv`, `scrutiny_cases.csv`, and method-specific `scrutiny_{grim,grimmer,debit}_input.csv`; each case now includes `numeric_eligibility_v2` and per-method eligibility reasons. Historical reports and raw extraction records are unchanged.
- **Verification evidence:** Failing regressions were recorded before the fix. `PYTHONPATH=src .venv/bin/python -m pytest -q` passed (41 tests); `ruff check .` and `ruff format . --check` passed; R script syntax parsing passed. The direct R eligibility-boundary regression passed. R 4.6.0 and `readr`/`dplyr` were available; `scrutiny` was not installed, so package-native method execution was not tested.

## 2026-09-25: Preserve numeric source text and require denominator context
- **Date:** 2026-09-25
- **Decision:** Advance numeric methods to `numeric_eligibility_precision_v3`. Preserve source cells, raw statistic/count/percentage strings, printed decimals, P-value text/comparator, and source locators through Python and R CSV boundaries. Reject nonfinite or noninteger n/count inputs instead of rounding. Percentage compatibility requires an explicit denominator role, unweighted data, and one of the implemented rounding conventions (`nearest_half_up`, `nearest_half_even`, or `truncate`); otherwise report `indeterminate`.
- **Context:** Earlier numeric I/O stripped trailing zeros, rounded malformed n/count values, clipped P values, and used a fixed percentage-difference threshold as a finding.
- **Options considered:** Continue applying a tolerance to parsed floats; or retain the printed representation and compare only when data and reporting conventions are established.
- **Why this choice:** The source alone often does not say whether a table denominator is randomized, observed at a time point, or analyzed, and may omit its rounding convention. Those cases cannot support a compatibility verdict.
- **Consequences / follow-ups:** `abs_percent_delta` remains only as descriptive legacy metadata; the old `0.2` flag is retained under a legacy name and is not used as a finding. Existing raw inputs and stored reports remain unchanged. Current extraction defaults leave denominator role and rounding convention unknown, so the existing public trial outputs are indeterminate until source evidence explicitly resolves them.
- **Methods/packages affected:** `randomization.py` Table 1 parsing; Python numeric builders; R numeric CSV readers and method eligibility validation.
- **Assumptions locked in:** Only explicitly supported integer counts and positive integer denominators reach numeric method builders. `P<...` is stored as its displayed threshold plus the `<` comparator; no inequality is rewritten as equality in source records. Scientific notation in method-bound summary text is unsupported.
- **Output impact:** New generated extraction/summary records carry `raw_value`, `raw_count`, `raw_statistic_value`, `reported_decimals`, `reported_percent_raw`, `reported_p_raw`, `reported_p_comparator`, `source_locator`, `denominator_role`, `rounding_convention`, `compatibility_status`, and `input_status`. Method inputs carry the raw provenance fields and use `numeric_eligibility_precision_v3`. Historical CSVs and reports are not rewritten.
- **Verification evidence:** `PYTHONPATH=src .venv/bin/python -m pytest -q` passed (46 collected); `ruff check .`, `ruff format . --check`, and R syntax parsing passed. Python→readr→Python round-trip retained `1.20` versus `1.2`, and R boundary tests rejected noninteger n and mismatched printed precision. R package `scrutiny` remains unavailable; package-native methods were not run.

Record decisions that affect reproducibility and interpretation.

## Template
- **Date:** YYYY-MM-DD
- **Decision:** (what was chosen)
- **Context:**
- **Options considered:**
- **Why this choice:**
- **Consequences / follow-ups:**
- **Methods/packages affected:** (R package names + versions)
- **Assumptions locked in:** (effect size model, priors, exclusion rules, etc.)
- **Output impact:** (which tables/figures/reports change)
- **Verification evidence:** (tests, diagnostics, or sensitivity checks run)

## 2026-02-06: Multi-category forensic scaffolding
- **Date:** 2026-02-06
- **Decision:** Add five forensic categories to a shared `extract -> build -> run -> report` pipeline pattern (`randomization`, `numeric`, `registration`, `visual`, `meta`) and add a shared manifest contract.
- **Context:** The repository started with randomization forensics only. The project roadmap requires broader Heathers-aligned forensic coverage and a single orchestration flag.
- **Options considered:**
  - Keep randomization-only and add categories ad hoc later.
  - Implement all category scaffolds now with package-optional hooks.
- **Why this choice:** It establishes deterministic interfaces and output locations now, while preserving flexibility for later method depth.
- **Consequences / follow-ups:** Category methods currently prioritize deterministic baseline checks and package-ready inputs. Future work should deepen package-native execution where scientific assumptions are pre-specified.
- **Methods/packages affected:** `simdistr` (existing), package-ready stubs for `scrutiny`, `rsprite2`, `statcheck`; meta aggregation consumes summary metrics.
- **Assumptions locked in:** All category reports render as PDF; anomaly scores are screen-level diagnostics, not definitive misconduct claims.
- **Output impact:** New outputs under `data/processed/<category>/<study>/`, `reports/<category>/<study>/`, and `data/processed/manifests/<study>/forensics_manifest.csv`.
- **Verification evidence:** `uv run ruff check .`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics randomization,numeric,registration,visual,meta`.

## 2026-06-05: Add ScienceVerse-informed transparency layer
- **Date:** 2026-06-05
- **Decision:** Add a `transparency` category that creates a repo-owned `research_object_lite.json` and offline transparency evidence tables inspired by the ScienceVerse/MetaCheck research-object and module pattern.
- **Context:** ScienceVerse/MetaCheck provides a mature conceptual frame for machine-readable research descriptions and best-practice checks, but the public `metacheck` package is experimental, AGPL-licensed, broad in dependencies, and not needed for a deterministic v1 adapter.
- **Options considered:**
  - Add `metacheck` as a direct R dependency.
  - Borrow only the conceptual model in docs.
  - Add a narrow offline adapter category with explicit provenance.
- **Why this choice:** It improves conceptual clarity and review provenance without changing existing numeric, randomization, registration, or visual scientific results, and avoids introducing network/LLM behavior or licensing ambiguity into default runs.
- **Consequences / follow-ups:** Future citation-risk, repository-content, DOI, PubPeer, RetractionWatch, OSF/GitHub/Zenodo, or LLM-assisted checks must be opt-in and provenance-logged. Regex-based open-practice detection remains a screening aid with possible false positives.
- **Methods/packages affected:** No new transparency-specific R or Python dependencies; `metacheck` is not imported in v1.
- **Assumptions locked in:** Offline default; no LLM calls; no direct `metacheck` dependency; no automated quality, validity, misconduct, or ranking decision from transparency outputs. Software-use and package/vendor documentation links are provenance context, not open-code evidence unless paired with explicit code/script availability language.
- **Output impact:** Added `data/processed/transparency/<study>/inputs/research_object_lite.json`, transparency evidence CSVs, `reports/transparency/<study>/transparency_summary.csv`, a transparency PDF report, and a transparency row in the shared manifest.
- **Verification evidence:** `uv run ruff check .`, `uv run ruff format . --check`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics transparency`, `bash scripts/run_pipeline.sh --forensics all`.

## 2026-06-05: Declare PDF extraction dependency and uv-managed public pipeline runtime
- **Date:** 2026-06-05
- **Decision:** Add `pdfplumber` to the uv-managed Python environment and run all public `scripts/run_pipeline.sh` Python stages through `uv run python`.
- **Context:** The public all-category pipeline failed before analysis because system `python3` lacked `pandas`, while the uv environment lacked the already-used `pdfplumber` dependency required by randomization and numeric-summary extraction.
- **Options considered:**
  - Keep using system `python3` and rely on user-level packages.
  - Declare missing PDF dependencies and make the public pipeline use the project environment.
- **Why this choice:** The public pipeline should be reproducible from `pyproject.toml` and `uv.lock`, not dependent on machine-specific user Python state.
- **Consequences / follow-ups:** `scripts/run_manuscript_review.sh` still uses system `python3` and can be migrated separately. Public pipeline users should run `uv sync` before analysis.
- **Methods/packages affected:** Python extraction only; no R packages or scientific method assumptions changed.
- **Assumptions locked in:** `pdfplumber` is an extraction dependency already used by existing code, not a new forensic method.
- **Output impact:** No intended scientific output changes; regenerated public report artifacts may update due to rerunning the pipeline.
- **Verification evidence:** `uv sync`, `uv run python -c "import pandas, pypdf, pdfplumber"`, `uv run ruff check .`, `uv run ruff format . --check`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics transparency`, `bash scripts/run_pipeline.sh --forensics all`.

## 2026-02-06: Numeric package-native execution baseline
- **Date:** 2026-02-06
- **Decision:** Run `scrutiny::grim_map` and `statcheck::statcheck` directly in `scripts/run_numeric_forensics.R` when packages are available, and emit one standardized long-table output.
- **Context:** Numeric category previously produced only extraction/stub readiness artifacts.
- **Options considered:**
  - Keep package stubs only.
  - Add package-native execution with graceful fallback when packages are unavailable.
- **Why this choice:** It adds real package-level evidence without making the pipeline brittle on machines lacking those packages.
- **Consequences / follow-ups:** `rsprite2` remains stub-only pending explicit methodological assumptions for execution; add full execution in a later step.
- **Methods/packages affected:** `scrutiny`, `statcheck`, `rsprite2` (stub metric only).
- **Assumptions locked in:** GRIM output is treated as a screening signal and combined with rounding/statcheck outputs in standardized form.
- **Output impact:** New numeric report artifacts: `numeric_scrutiny_raw.csv`, `numeric_scrutiny_audit.csv`, `numeric_statcheck_raw.csv`, `numeric_standardized_results.csv`.
- **Verification evidence:** `uv run ruff check .`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics numeric`.

## 2026-02-07: Extend numeric scrutiny coverage with DEBIT/GRIMMER/duplicates
- **Date:** 2026-02-07
- **Decision:** Extend numeric forensics to run package-native `scrutiny` methods beyond GRIM, including `grimmer_map`, `debit_map`, duplicate checks, and rounding-bias checks, with deterministic empty-output behavior for ineligible datasets.
- **Context:** The numeric pipeline needed broader Heathers-aligned data-technique coverage and explicit eligibility handling for method-specific inputs.
- **Options considered:**
  - Keep GRIM-only scrutiny execution and postpone DEBIT/GRIMMER integration.
  - Integrate additional scrutiny methods now with a canonical case contract and package-ready input splits.
- **Why this choice:** It improves method coverage without changing scientific claims, and keeps the pipeline robust when methods have zero eligible rows.
- **Consequences / follow-ups:** Sequence-space checks (`*_map_seq`) remain optional behind `--scrutiny-seq`; interpretation stays screening-oriented and must be triangulated with context.
- **Methods/packages affected:** `scrutiny` (`grim_map`, `grimmer_map`, `debit_map`, `duplicate_detect`, `duplicate_tally`, `rounding_bias`, optional seq variants), `statcheck`.
- **Assumptions locked in:** DEBIT eligibility requires directly extracted binary-style `x` and `sd` (no SD derivation from counts/proportions); header-only outputs are valid when no rows are eligible.
- **Output impact:** Added `scrutiny_cases.csv`, `numeric_summary_long.csv`, method-specific scrutiny inputs, and report artifacts `numeric_scrutiny_grimmer_*`, `numeric_scrutiny_debit_*`, `numeric_scrutiny_duplicates.csv`, `numeric_scrutiny_rounding_bias.csv`.
- **Verification evidence:** `uv run ruff check .`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics numeric`.

## 2026-02-07: Add human-in-loop plot digitization pilot
- **Date:** 2026-02-07
- **Decision:** Add optional plot digitization using `metaDigitise` with a pilot target manifest, generated cache, and standardized digitized-point output consumed by visual forensics.
- **Context:** Visual forensics previously used caption/numbering heuristics only and did not capture numeric data from plots.
- **Options considered:**
  - Keep visual checks text-only.
  - Add interactive digitization as an opt-in workflow while preserving non-interactive default pipeline behavior.
- **Why this choice:** It adds reproducible data extraction from plots without breaking unattended runs.
- **Consequences / follow-ups:** Digitized outputs reflect operator calibration/click decisions and should be treated as measurement data with uncertainty; dual-rater workflows can be added later.
- **Methods/packages affected:** `metaDigitise` (interactive extraction), existing visual caption heuristics.
- **Assumptions locked in:** Pilot scope is one figure target; `--digitize-plots` defaults to `false`; empty digitization output is valid and represented explicitly.
- **Output impact:** Added `data/raw/figures/<study>/plot_digitization_targets.csv`, `data/generated/plot_digitization/<study>/metaDigitise/`, `data/processed/visual/<study>/inputs/plot_digitized_values.csv`, and new visual summary metrics (`n_digitized_figures`, `n_digitized_series`, `n_digitized_points`, `digitization_ready`).
- **Verification evidence:** `uv run ruff check .`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics visual`, `bash scripts/run_pipeline.sh --forensics visual --digitize-plots false`.

## 2026-03-19: Add nonrandomized prediction-validation manuscript review path
- **Date:** 2026-03-19
- **Decision:** Add a dedicated `prediction_validation` manuscript-review workflow for nonrandomized prediction-model papers, separate from the trial-oriented `randomization` and `registration` categories.
- **Context:** Some manuscripts need internal statistical screening even when there is no randomization process to audit. Prediction-model validation papers concentrate their high-yield checks in reported tables, confusion-matrix summaries, calibration summaries, and flow diagrams rather than trial allocation.
- **Options considered:**
  - Force the manuscript into the existing category pipeline only.
  - Add a dedicated review entrypoint that reuses shared numeric/visual screens and layers manuscript-specific checks on top.
- **Why this choice:** Prediction-model validation papers need different arithmetic and plausibility checks than randomized trials. A separate path avoids overloading the trial workflow while preserving shared package execution where it still applies.
- **Consequences / follow-ups:** High-yield tables are transcribed manually or semi-manually rather than auto-parsed from proof PDFs; future work can add more structured support for calibration plots, confusion-matrix interval reconstruction, or ROC digitization.
- **Methods/packages affected:** Shared `scrutiny`, `statcheck`, and visual-caption heuristics; new manuscript-specific checks for summary-statistic reproducibility, confusion-matrix compatibility, calibration-decile sums, and flow reconciliation.
- **Assumptions locked in:** This workflow is manuscript-only and screening-oriented; it does not claim full model reproduction without individual-level predictions or raw data. Manual transcription is the default for the key tables.
- **Output impact:** Added `scripts/run_manuscript_review.sh`, `scripts/extract_prediction_review.py`, `scripts/build_prediction_review_inputs.py`, `scripts/run_prediction_review_forensics.R`, `src/research_project/prediction_review.py`, `notebooks/prediction_validation_review.qmd`, and outputs under `data/processed/reviews/<study>/` and `reports/reviews/<study>/`.
- **Verification evidence:** `uv run ruff check .`, `uv run pytest -q`, `bash scripts/run_manuscript_review.sh --study-id <study_id> --report <local_pdf> --review-type prediction_validation`.

## 2026-03-25: Add config-driven public study selection and supplement baseline parsing
- **Date:** 2026-03-25
- **Decision:** Add `--study-id` support to `scripts/run_pipeline.sh`, move new public study sources under `data/raw/studies/<study>/`, and extend baseline-table parsing to support supplement-style hierarchical tables with dynamic arm labels.
- **Context:** A second public trial case (`pronto`) needed to run through the same category pipeline without duplicating the LungTIME-specific orchestration and without forcing all baselines to look like the original Table 1 layout.
- **Options considered:**
  - Add a one-off PRONTO script and study-specific report copies.
  - Parameterize the existing public pipeline with study configs and make the baseline parser accept both original and supplement table layouts.
- **Why this choice:** It keeps one public pipeline entrypoint, makes report rendering/output paths study-scoped, and reduces the amount of duplicated notebook/orchestration code.
- **Consequences / follow-ups:** Public study configs now live under `config/studies/`; notebooks are rendered with study ID environment variables; Quarto output filenames are moved into per-study report folders after render. Registration congruence checks now recognize `ISRCTN` and UK spelling/phrasing patterns.
- **Methods/packages affected:** `simdistr`, `scrutiny`, `statcheck`, Quarto report rendering, report/protocol congruence helpers.
- **Assumptions locked in:** When a richer baseline table is available in a supplement, that supplement can be the preferred source for baseline randomization forensics; missing manuscript-reported baseline p-values are valid and should not block report rendering.
- **Output impact:** Added `config/studies/lungtime.sh`, `config/studies/pronto.sh`, staged raw inputs under `data/raw/studies/pronto/`, and study-scoped outputs under `data/processed/<category>/pronto/` and `reports/<category>/pronto/`.
- **Verification evidence:** `uv run pytest -q tests/test_forensics_categories.py tests/test_randomization.py`, `uv run ruff check ...`, `bash scripts/run_pipeline.sh --study-id pronto --forensics all`.

## 2026-04-21: Add ClinicalTrials.gov current-record registration screening
- **Date:** 2026-04-21
- **Decision:** Expand the `registration` category to resolve NCT identifiers, optionally fetch ClinicalTrials.gov API v2 current records, normalize registry fields, and emit expanded claim-level registry screening rows alongside the existing report-versus-protocol congruence outputs.
- **Context:** Registration checks previously compared only manuscript/protocol text. Trial reviews also need screening for prospective registration, registry-publication congruence, results posting, and registry-field alignment when a ClinicalTrials.gov record is available.
- **Options considered:**
  - Keep registration checks source-text only.
  - Add registry-aware current-record checks with optional local history input and conservative indeterminate labeling.
- **Why this choice:** It adds high-yield registry screening without making tests depend on live network access or overstating automated text-matching confidence.
- **Consequences / follow-ups:** Registry history is supported through local staged CSV/JSON snapshots only unless a stable public history endpoint is later verified. Non-NCT registries remain source-text congruence checks only.
- **Methods/packages affected:** ClinicalTrials.gov API v2 current-record JSON; no new R or Python package dependencies.
- **Assumptions locked in:** Only NCT IDs trigger ClinicalTrials.gov-specific checks. Missing, ambiguous, or unsupported registry data are labeled `not_assessed` or `indeterminate`. Partial ClinicalTrials.gov dates are compared as possible intervals, not coerced to the first day of the period. Results-overdue screening uses a 365-day threshold after primary completion when registry results are absent.
- **Output impact:** Added `registration_claims_expanded.csv`, `registration_registry_current.csv`, `registration_registry_current.json`, `registration_registry_fetch_metadata.csv`, and `registration_history_events.csv`; existing `registration_claims.csv`, `registration_checks_input.csv`, `registration_row_results.csv`, and `registration_summary.csv` are preserved.
- **Verification evidence:** `uv run ruff check .`, `uv run ruff format . --check`, `uv run pytest -q`, `bash scripts/run_pipeline.sh --forensics registration`, `quarto render notebooks/lungtime_registration_audit.qmd --to pdf`.

## 2026-09-25: Version registry evidence and separate history from detected changes (FM-07)
- **Decision:** Emit source-linked registration claims under `registration_source_claims_v2` and `registration_claims_v2`. Preserve snippets, page references, negation, population, and role-specific masking claims. Allocation ratios require nearby allocation/randomization language; missing or ambiguous source evidence stays indeterminate.
- **Context:** Prior extraction could read a time such as `12:30` as a ratio, treat absent evidence as a mismatch, and collapse distinct masking roles. Registry screening also conflated first-posted with first-submitted dates, represented history absence as an event, and promoted metadata screens to mismatches.
- **Registry provenance:** Hash exact bytes read for a local JSON record or API v2 response. Label local JSON version as unverified. Distinguish a documented API 404 (`record_not_found`) from transport/parse failures. Keep first submission, first posting, registered start and its ACTUAL/ESTIMATED type, and actual recruitment start as separate fields. Direct extraction defaults to network disabled; fetching requires an explicit opt-in.
- **History:** Emit events only from dated snapshots with unambiguous order. Write a separate history status receipt with exact source hash, supplied/dated/undated counts, chronology status, detected-event count, and completeness marked unknown. Missing, malformed, undated, unchanged, or overlapping history does not create a change event or establish that no registration existed.
- **Interpretation:** Registration timing, 365-day results-posting, and publication-linkage checks are `screen_status` metadata. They do not become mismatch flags. `mismatch_flag` is missing unless the row is explicitly assessed as match/mismatch; only those two statuses enter the mismatch denominator.
- **Output impact:** Versioned claims carry evidence and screening fields into the registration runner and report. `registration_registry_current_raw.json` stores the exact fetched/local bytes covered by the source hash; the normalized JSON remains a separate convenience artifact. Updated `notebooks/lungtime_registration_audit.qmd` documents the separation and displays source evidence, date provenance, and history availability.
- **Verification evidence:** `PYTHONPATH=src .venv/bin/python -m pytest -q`; `.venv/bin/ruff check .`; `.venv/bin/ruff format --check .`; `git diff --check`; R script parse; synthetic native-R runner integration (assessed denominator 2, mismatch 1, unassessed flag NA); synthetic Quarto HTML and PDF renders. No live registry fetch or source-paper analysis was run.
- **Remaining limits:** History completeness remains unknown for local snapshots unless the source provides an independently verified completeness guarantee. Local JSON has no asserted upstream version. This ticket does not establish a trial judgment or a registry absence.

## Historical 2026-09-25 checkpoint: FM-08 source unavailable (superseded below)
- **Decision:** Do not create a frozen INSPECT-SR catalogue from the audit summary or memory. FM-08 requires exact official wording, immutable version/hash, retrieval date, citation, and separate license/terms; none is bundled in the supplied ZIP.
- **Evidence checked:** The packet's `SOURCES.md` points to the live INSPECT-SR site and changelog and reports v1.1.2 as latest on the audit date. The ZIP contains the ticket, contracts, crosswalk, acceptance material, and source register, but no official guidance snapshot or license text. The FM-08 target paths are absent locally.
- **Boundary:** The request prohibits network work without explicit opt-in. No network retrieval, catalogue fabrication, or code/schema edit for FM-08 was performed.
- **Smallest actionable blocker:** Supply a locally staged, exact v1.1.2 source snapshot with citation and license/terms, or explicitly opt in to retrieving those materials. Then verify the snapshot/hash and resume FM-08.
- **Downstream effect:** FM-09 depends on FM-08; FM-10 depends on FM-08 and FM-09; FM-11 depends on FM-08, FM-09, and FM-10. These tickets remain open and were not implemented against an unverified checklist.

## 2026-09-25: Resume INSPECT-SR against pinned sources and close local integration gate

- **Decision:** Pin the official INSPECT-SR v1.1.2 source snapshot at commit `a349c4f1ddd9d232dfc2632938aad31382a9a770`, retaining its source files, attribution, license terms, retrieval metadata, catalogue, and per-file SHA-256 receipt. This supersedes the earlier hold because the user authorized source retrieval and the exact source was verified.
- **R method pins:** Record the user-selected `scrutiny` 0.6.2 commit `2a8eeac3ca9f893b946e45409317afaf42a805e3`, `statcheck` 1.5.0, and `simdistr` 1.0.1 source archives and hashes in `config/inspect_sr/r_method_packages.lock.json`. Install them only into an isolated test library through `scripts/install_inspect_sr_r_methods.sh`; no Python project dependency or `uv.lock` change was made. Transitive imports are prepared from CRAN for testing and their session versions are printed, not separately frozen.
- **Corrections:** Repaired run-scoped pipeline artifact receipts and report destinations; updated meta consumers for current randomization contracts; made method receipts reject incomplete/unknown results; retained proportion precision for simdistr; fixed negation-aware registration matching; made manifests immutable with settings/code/worktree provenance; and fixed malformed history-date handling. The native method test found that scrutiny 0.6.2 requires numeric inputs, explicit printed-decimal arguments, and precision-grouped map calls; adapters now meet that API. The same production-path test found that statcheck's evaluation unit is report text, so its input count now matches its evaluated unit.
- **Records and outputs:** FM-08 through FM-11 now preserve the independent catalogue, persistent trial/report/source/evidence identities, candidate evidence, manual observations, reviewer submissions, adjudication, report model/history, and explicit synthesis policy/export. Human submissions are exclusive-write records. Historical files, old tiers, and annotations were not regenerated or converted. Changed runner contracts and report paths are versioned and documented with their affected outputs in this implementation's handoff.
- **Integration configuration:** CI now has a locked Python fast job, a required native-R job that asserts exact package versions and positive method coverage, and a Quarto job that renders synthetic current-run HTML/PDF reports. Tests remain offline after package/runtime preparation. A required native job fails if R or a pinned method is missing; Python-lane skips are not treated as gate passes.
- **Verification:** On the final code head, `PYTHONPATH=src uv run pytest -q -o addopts='' -ra` passed (114 passed, 2 expected native-package skips, 67.28s). With isolated pinned packages, `FORENSICS_REQUIRE_R_INTEGRATION=1 R_LIBS_USER=/tmp/fm-inspect-r.locked-library PYTHONPATH=src uv run pytest -q -o addopts='' -ra tests/test_r_integration.py` passed (3, 5.58s). Synthetic report tests passed (7, 43.72s, including HTML and PDF). `uv run ruff check .`, `uv run ruff format . --check`, shell syntax, R script parsing, guidance checksums, package-lock JSON, workflow YAML parsing, `uv sync --locked --dev`, and `git diff --check` passed. No source-paper analysis was run.
- **Open status:** FM-01–FM-12 implementation and local verification are complete; FM-13 remains deferred. The configured GitHub Actions jobs still need to run on the eventual committed head. Transitive R dependencies are not pinned independently, and human reviewer identities, ambiguous trial/report mappings, and review-specific synthesis policy remain explicit human inputs. No deployment or historical-results rewrite is authorized.

## 2026-10-07 — Codex reading policy and failed live qualification

- **Approved choice:** Implement opt-in `codex_cli` with `gpt-6-astra`, max reasoning,
  file-backed ChatGPT authentication, one concurrent session, a 600-second worker
  deadline and zero automatic retries/fallback. No new dependency or scientific
  criterion was added. Existing replay keeps its 120-second default and v1 records.
- **Qualification is behavioral:** An actual CLI loopback probe uses synthetic
  credentials/sources, audits nested wire tool definitions and model context, and
  exercises successful/error/context-error responses and cancellation. Filesystem
  and network tests require functioning positive controls. macOS, CLI bytes/version,
  catalogue, code, entrypoint, parser/Python versions and policy are bound to receipts.
- **Observed boundary:** CLI 0.157.0 passes the command sandbox and transport checks,
  but still exposes tools and emits skill/agent instructions with those features
  disabled. Its qualification is failed; source approval cannot override it. No
  real model/provider call or study transmission is approved or executed here.
- **Source/proposal authority:** Offline packet preparation creates a new indexed
  bundle revision with unverified exact text units and public review questions.
  V2 approval binds packet/policy hashes and leaves human approval fields unset in
  templates. Original generations/imports remain immutable; a registered scoped
  layer labels Codex origin without claiming original-Reviewer execution. Unknown
  runtime model identity/request count/cost stay unknown; empty findings remain
  incomplete coverage. Human dispositions reference the scoped layer, and numerical
  proposals cannot become qualified forensic receipts or INSPECT-SR judgments.
- **Recovery:** Bounded output/deadline failures retain partial bytes and terminate
  the process group. A guardian retains the concurrency lock and stops orphaned
  workers/cleans temporary credentials after controller death. Failed attempts need
  a new explicit attempt; success reuse requires identical validated dependencies.
- **Delivery gate:** Fresh Python, native-R and report CI plus artifact hashes verify
  software separately from the failed live gate. No existing acceptance receipt was
  rewritten. Merge, real source authorization/smoke testing and medical qualification
  remain separate. See [the operator workflow](MEDICAL_REVIEW_CODEX_BACKEND.md).


## 2026-10-08 — Bind local native-tool assessments to build and dispatch evidence

- **Completed assessment:** The isolated patched 0.161.0 build passed all 20 actual
  mandatory checks with unchanged Astra catalogue bytes. Reauditing its raw evidence
  passed; operational receipt validation rejects it. Baseline and patched default
  controls retain identical exposed tool declarations. The executable hash is
  `8229baba8ad7387cbf2636b0116c8abd6d94cf87f503b327c78abc47b44c619a`.
  This supersedes the pending status at the checkpoint below, not historical negative
  receipts. A passing local assessment does not adopt a supported runtime or grant
  source-transmission permission. Exact candidate adoption remains a separate decision.
- **Scope:** Continue the approved synthetic assessment after the version-only
  normalization. The preserved normalized baseline builds and still exposes model
  tools on its actual wire request. Original source/lockfile bytes, historical
  receipts and the installed CLI remain preserved.
- **Assessment interface:** Add `--probe-build-manifest` only with an explicit
  probe executable. Validate exact source/toolchain/lock/patch/build identities
  before sandbox or provider probes. Only that path adds `tools.enabled=false`.
  Default/live invocation and source-authorization contracts are unchanged.
- **Evidence contract:** Qualification receipts advance to v3; retain issued fake
  responses as well as requests and streams. Keep the 19 existing checks and add
  mandatory fatal rejection of unsolicited native and hosted tool calls without
  handlers or continuation. Recompute checks from raw evidence; old v1/v2 and
  assessment-only receipts cannot authorize preparation or execution.
- **Delivery boundary:** Source-patch compilation and full actual assessment are
  pending at this checkpoint. Build provenance and mocked tests do not qualify a
  runtime. No candidate installation/adoption, real sources, merge, dependencies
  or scientific criteria changes are authorized by this assessment.
- **Workspace correction:** An external-cache build was paused when the user
  reported access prompts. The user clarified the drive is pre-authorized and
  approved resumption there. The prompt cause remains unidentified; retain both
  interruptions and the resumed success without treating either pause as a test.

## 2026-10-08 — Stop the source-build assessment at the original-lockfile gate

- **Approved scope:** Assess a narrowly patched CLI 0.161.0 in isolation, starting
  with an unmodified baseline build pinned to official source commit
  `979011409de0a60b52f179721948e65531d26144`, its original lockfile and Rust 1.95.0.
  Candidate adoption and real-study transmission remain separate decisions.
- **Observed blocker:** The baseline locked dependency fetch exits 101 before
  compilation. The tagged manifests identify local packages as 0.161.0; the
  original lockfile identifies those same packages as 0.0.0. Source bytes remain
  unchanged and match Git. This is separate from the existing native-tool failure.
- **Recovery proposal:** Retain the original lockfile and an unapplied, auditable
  local-version-only normalization diff. Third-party package records are unchanged
  in that proposal. Application requires a scope extension because the approved
  plan explicitly pins the original lockfile and stops if the baseline cannot
  build. A proposed diff does not establish that the normalized baseline builds.
- **User-approved extension:** The user authorized applying only that normalization
  in a separate build checkout, while retaining the original source and lockfile.
  The normalized locked fetch passed without further changes. Native compilation
  and runtime assessment remain separate evidence requirements.
- **Authority at the original-lockfile checkpoint:** No tool-control implementation
  or qualification v3 was added;
  no candidate binary or passing assessment exists. Preserve negative evidence,
  keep PR #15 draft, and never use build metadata as execution authorization.

## 2026-10-07 — Reaudit Codex isolation and retain unsupported-runtime boundary

- **Decision:** Add explicit `agents.enabled=false`, bundled-skill/context suppression,
  app/collaboration/permission instruction suppression, `tools.update_plan.enabled=false`
  and disabled analytics. These controls are supported by the tested strict runtimes
  and the [official configuration schema](https://learn.chatgpt.com/docs/config-schema.json).
  Preserve Astra/max, authentication, session/deadline/retry limits and source authority.
- **Qualification v2:** Retain original request bodies/headers and all probe streams;
  audit every request across successful, server-error, context-error, cancellation
  and bounded-output modes. Allow only explicit instructions, exact source data and
  narrow temporary metadata. Recompute sandbox acceptance from raw return codes and
  stdout/stderr. Reject absent requests, inherited messages, nested native tools,
  configuration failures as denial evidence, altered artifacts/configuration and
  relabeled checks. Old receipts remain immutable but cannot authorize revised code.
  Complete-prompt preflight now counts source JSON escaping, output schema and the
  runtime-context reserve; oversize packets still fail before transmission.
- **Cancellation correction:** macOS can refuse a group signal while a sandbox leader
  is becoming a zombie. On that error, reap the exited leader within the existing
  cleanup interval, then require the process group to be absent. A surviving group
  or unreapable live process still fails; no live termination error is suppressed.
- **Candidate scope:** `--probe-executable` is synthetic assessment only. Even a passing
  candidate receipt cannot prepare sources or start a provider. Official 0.161.0,
  then 0.160.0 were downloaded separately with publisher digest verification and
  dedicated synthetic runtime homes. Installed CLI, PATH, user configuration and
  app remain unchanged. Original Astra catalogue bytes are identical throughout.
- **Observed blocker:** All three releases exclude inherited skill/agent context and
  pass 18/19 mandatory checks, but still expose `functions` native tools. Supported
  `features.code_mode.excluded_tool_namespaces` does not remove that wrapper. No
  fully passing candidate exists in this assessment. Do not mask the catalogue,
  rewrite wire declarations, substitute models or weaken the tool-free policy.
- **Acceptance:** Focused tests/lint/format/diff checks and fresh final-head Python,
  native-R and actual Quarto report CI are recorded separately in PR #15. Keep it
  draft while operational qualification is blocked. No source transmission, new
  dependency, scientific qualification or merge occurs. Next is a supported upstream
  runtime/configuration that passes every mandatory check, then separate exact-source
  preparation/authorization. Historical acceptance evidence is not rewritten.

## 2026-12-12 — Optional RNG provenance review

The forensic engine owns the pinned detector adapter, source evidence, native replay and benchmark scoring. The opt-in personal skill selects the workflow for the requested question. Statistical, registration and manuscript checks run through their existing entry points. The `assess` command records the supplied results, exact source locations and human dispositions. INSPECT-SR retains its own review and synthesis rules. The CPU qualification used development controls and a reduced index. The investigator selects the study sources, permitted use and acceptance criteria for a blinded evaluation. [Operating guide](SCIENTIFIC_INTEGRITY.md) · [Benchmark design](INTEGRITY_BENCHMARK.md)
