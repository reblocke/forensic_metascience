# Medical review acceptance map

This matrix preserves all 27 FM-MED-01 scenarios. The
[full-ticket requirement audit](MEDICAL_REVIEW_REQUIREMENTS.md) covers every
section and the named engineering deliverables beyond these scenarios. Required
delivered-head receipts remain the authority for software acceptance. Live
operational acceptance and medical qualification are pending.

The current WP5 increment integrates released source-bound CSV tables and actual
base-R attempt-level analysis, plus evidence-linked private evaluation reports
and a separate pending qualification record. Focused table/storage and real-R
checks passed. Source head `3f2a291` passed PR run `37556005491` and push run
`37556001049` in all three lanes. Downloaded PR receipts contain 432 Python,
23 native-R and 8 report tests with zero failures/errors/skips; all 21 companion
artifact hashes and required runtime files were checked. Visual inspection then
found clipped evaluation identifier labels despite those passes. The correction
adds narrower evaluation display wrapping and a real-PDF text-bound regression;
its canonical suite passed five cases in 495.55s. All 70 corrected PDF pages
were visually inspected and text bounds checked; all five saved companion
artifact hashes match. New delivered-head gates remain required. The expanded
rollback drill passed both legacy/human-history and actual-R qualification cases.
No real clinical corpus, domain credentials, scientific thresholds or live
evaluation was used.

WP4's requirement audit and required hosted lanes passed at source head
`83e6252` in PR run `37519984240` and push run `37519977156` (318 Python,
14 native-R, 7 report tests, no skips/failures). WP5 plan/freezing and the private
source-reference ledger are under development on a stacked branch; these
checkpoints do not complete full software acceptance or medical evaluation
readiness. Plan head `f78fe9d` passed hosted PR run `37524362946` and push run
`37524320291`; the downloaded PR receipts have 338 Python, 14 native-R and 7 report
tests with zero failures/errors/skips. Ledger head `e94f53e` passed hosted PR run
`37527885830` and push run `37527878923`; the downloaded PR receipts have 360
Python, 14 native-R and 7 report tests with zero failures/errors/skips. The
source-packet head `1740206` passed PR run `37535631576` and push run `37535626143`
in all lanes. Downloaded PR receipts have 382 Python, 14 native-R and 7 report
tests with zero failures/errors/skips; the eight saved medical artifact hashes
were verified. Candidate head `ebd64b4` passed PR run `37539006029` and push run
`37538999795` in all lanes; downloaded PR receipts have 395 Python, 14 native-R
and 7 report tests with zero failures/errors/skips. Assessment head `618aec8`
passed PR run `37543357162` and push run `37543351417` in all lanes. Downloaded
PR receipts have 405 Python, 14 native-R and 7 report tests, no failures/errors/
skips, and eight verified medical artifact hashes. Subsequent synthesis,
threshold/release, source-bound table/native analysis and pending qualification
reporting checkpoints are implemented; the WP5 audit below states their evidence
and retained operational/scientific limits.

Tests with mocked semantic responses check orchestration and safeguards only.
Clinical detection performance requires the separately authorized pilot. Every
required lane must retain its actual command, runtime and pass/fail/blocked result
in the handoff. A skipped or absent required runtime is not a passing gate.

| ID | Scenario | Required result | Work package / lane | Current evidence |
|---|---|---|---|---|
| MED-01 | Existing private/public commands with the feature unused | Same offline defaults, current output contracts, and no backend requirement | baseline | WP1 hosted Python/native/report passed at 632ebe0; WP2 final-head gates tracked separately |
| MED-02 | Help and dry-run/plan-only | No model calls, searches, output files, or installs; planning with absent sources is explicitly incomplete | WP1/WP2 | Real CLI help, absent/present-source planning and no-write boundary tested |
| MED-03 | Valid upstream result imported twice | Exact raw bytes retained; stable identity; no duplicate proposal or false evidence multiplication | WP1 | Lossless byte retention and identical real CLI replay tested |
| MED-04 | Unknown upstream schema or duplicate ID with changed payload | Explicit rejection/conflict; no silent field loss or overwrite | WP1 | Pinned schema and changed duplicate payload rejection tested |
| MED-05 | Wrong source hash, fuzzy-only quote, wrong page, ambiguous study map | Evidence unresolved or rejected; no exact-source claim | WP1/WP2 | Wrong quote/page/path, hashes and unreviewed mapping tested; source-semantic/visual fidelity remains unestablished |
| MED-06 | Source/SAP/registry corrected after review | New version and invalidated dependent reuse; old review remains historical | WP2/WP3 | Date precision/history and source/bundle revision invalidation tested; live dependency reuse remains blocked |
| MED-07 | Supplement missing or table unreadable | Relevant check is unverifiable; report states the missing evidence | WP2/WP4 | Missing SAP constrains verification; blank-PDF extraction remains partial; report model retains gaps and preflight limitations |
| MED-08 | Upstream `ok` with empty findings and no coverage records | Import succeeds; substantive coverage remains unavailable | WP1 | Empty ok import and Markdown report retain unavailable/null coverage; no complete/reassuring review claim |
| MED-09 | Mixed trial and prediction aims; unsupported meta-analysis component | Relevant union selected; unsupported scope explicit; no full-coverage claim | WP2 | Mixed and comparison-specific profiles, unknown union and unsupported scope tested |
| MED-10 | MRN-parity assignment described as randomization | Design discrepancy proposed with evidence; no assertion of concealed random allocation | WP2/pilot | Evidence-linked MRN reconstruction preserves reported claim versus interpretation; live detection requires pilot |
| MED-11 | Post-baseline exposure creates guaranteed survival time | Specific time-zero concern; properly aligned repaired control does not trigger it | WP2/WP4/pilot | Paired supplied-response replays preserve scoped time-zero concern versus aligned control, cited reconstruction and unknown coverage; live detection capability still requires the pilot |
| MED-12 | Apparent endpoint switch explained by a dated amendment | Both versions and chronology retained; no unsupported allegation of selective reporting | WP2/WP4/pilot | Dated original/amended SAP and pre-enrollment chronology retained; supplied amendment/footnote counterevidence demotes the criticism without erasure, missing-amendment control stays unresolved; no automated human adjudication |
| MED-13 | Crude/adjusted effects, differing denominators, or different time horizons | No false arithmetic contradiction across incompatible estimands | WP4 | Bounded arithmetic negative controls and immutable verification storage pass; read-only native R handoffs preserve existing source qualification |
| MED-14 | Verified 2×2 discrepancy versus case-control PPV and zero-cell controls | Correct bounded calculation; invalid prevalence use and undefined quantities not silently repaired | WP4 | Bounded diagnostic arithmetic controls pass; typed operator input attestations and storage implemented; clinical source-semantic correctness remains human responsibility |
| MED-15 | Partial method failure, zero evaluated units, blocked rounding-bias | Never a no-finding result; no new INSPECT-SR candidate route | WP4/native R | Actual pinned R results flow through the medical CLI into read-only references; source-unbound statcheck stays unqualified and rounding-bias blocked. Synthetic partial/zero-evaluated contract controls retain unavailable coverage; no candidate writes |
| MED-16 | Subgroup CIs differ in null crossing, without interaction evidence | No unsupported subgroup-effect conclusion | WP2/WP4/pilot | Paired subgroup supplied-response replay retains the unsupported null-crossing claim versus qualified control and the interaction safeguard; engineering orchestration evidence only |
| MED-17 | Precise nonsignificant result, exploratory development model, known missing harms ascertainment | No boilerplate underpowered claim, no compulsory deployment-trial criticism, and no unsupported safety reassurance | WP2/WP4/pilot | Three paired supplied-response cases retain interpretation/development/harms scope and qualified controls; safeguards are explicit, but live medical reasoning remains unvalidated |
| MED-18 | LLM supplies `human_verified`, fake receipt, or official assessment fields | Rejected or quarantined; existing human and method records unchanged | WP1/WP4 | Importer/verification official-field rejection, separate operator human/input review and no INSPECT writes tested; handoff requests refuse embedded receipts/results and preserve actual numerical output bytes |
| MED-19 | Two agents make the same observation; two distinct issues share a quote | True duplicate grouped with all provenance; distinct issues retained; no independence claim | WP4 | Conservative grouping and actual two-import consolidation preserve all originals; changed source-object labels do not multiply identical observations; distinct issues retained |
| MED-20 | Major concern with a critical caveat enters editor synthesis | Finding and caveat remain accounted for in Markdown/HTML/PDF | WP4/report integration | Major concern/caveat and proposed-transcription/unqualified-arithmetic status survive actual private Markdown/Quarto HTML/PDF; actual R qualified/unqualified/blocked handoffs survive HTML/PDF. Protected original-source/evidence links are validated in real HTML/PDF annotations; all 13 generic and 23 native-reference PDF pages inspected after the final navigation change. WP4 audit and hosted gates passed at 83e6252; required downloaded report artifact hashes checked |
| MED-21 | Malicious document/import requests secrets, extra files, commands, or search | Instructions treated as data; no unauthorized read, execution, or transmission | WP3 | Malicious replay retained as data, no secret/command/search action; all live execution refused; live sentinel sandbox pending |
| MED-22 | Allow flags conflict with application offline mode; model CLI cannot enforce restrictions | Offline wins; unsupported live mode fails closed | WP3/operational | Application offline wins; every unqualified live backend refuses execution, including valid authorization; live sandbox sentinel gate pending |
| MED-23 | Timeout, quota failure, resume after changed prompt/model/source | Partial status retained; no paid fallback; mismatched reuse refused | WP3 | Real worker timeout, explicit new-attempt recovery and changed dependency/receipt refusal tested; no provider fallbacks; live quota testing pending |
| MED-24 | Unsafe output override, symlink escape, public export attempt | Rejected; private logs, excerpts and identities remain inside protected roots | WP1/WP3 | Import/replay private-path controls and public report destination refusal tested; inert imported Markdown/HTML/Quarto content verified |
| MED-25 | Human confirms/dismisses then revises a proposal | Write-once history, supersession link, evidence and original model provenance retained | WP4 | Write-once operator-attested revisions, original provenance, same-reviewer supersession and changed-context binding tested; no automatic consensus |
| MED-26 | New medical report exists without finalized INSPECT-SR review | No official judgment or synthesis disposition appears or becomes exportable | WP4/report integration | Private reports/manual adoption packet keep official assessment and synthesis disposition null; actual CLI/HTML/PDF create no INSPECT store |
| MED-27 | Real R/Quarto dependencies absent in required acceptance lane | Blocked/failed acceptance, never a passing mock substitute | baseline/native/report | `test_required_runtimes.py` actually launches each required test with an empty executable search path: missing R/Quarto causes one failed test with zero skips, and the JUnit gate rejects it. Both refusal cases pass locally. Positive real-runtime acceptance remains a separate mandatory hosted lane; 3f2a291 passed all three lanes, and the corrected final head requires its own receipts |

Offline reproductions:

```bash
UV_OFFLINE=1 PYTHONPATH=src uv run --offline --locked pytest -q -o addopts='' tests/medical_review
UV_OFFLINE=1 PYTHONPATH=src uv run --offline --locked pytest -q -o addopts='' -m 'not native_r and not report_integration'
UV_OFFLINE=1 uv run --offline --locked ruff check .
UV_OFFLINE=1 uv run --offline --locked ruff format . --check
```

`test_importer.py` exercises real storage and the thin CLI using only synthetic
local sources. Registered artifacts bind exact original bytes. Baseline native
and Quarto lanes use the existing required integration markers and pinned R
methods; medical HTML/PDF and actual-R handoff report tests exercise WP4.
`test_semantic_replay.py` contains ten paired problem/control supplied-response
replays and two amendment/missing-amendment counterevidence cases. These execute
real replay/import/storage/report interfaces without testing live detection.
`test_prompt_scope.py` binds counterevidence/editor templates and rejects changed
hashes or missing stage provenance; neither template enables a backend.
`test_source_navigation.py` exercises exact protected targets, encoded filenames,
default/custom private report roots, unavailable sources, PDF page/unknown-page
targets, changed-source/symlink refusal, public-root refusal and historical-field
compatibility. Real report integration checks HTML/PDF hyperlinks as well as text.
Hosted receipts for
the delivered revision remain a separate check from local passes.

## Whole-interval appraisal (issue #25)

| Acceptance question | Synthetic check |
|---|---|
| Can the interval distinguish directional benefit from clinically important benefit? | `test_claim_interval.py` exercises all 12 ticket examples, including a risk ratio where 0.90 lies inside the interval and another where the upper limit excludes 0.90. |
| Do boundary decisions follow the stated inequality and precision? | `test_claim_interval_boundaries.py` compares the implementation with an independent enumeration of possible values for strict, inclusive, point-null and rounded boundaries. |
| Can missing evidence generate a concern? | Paired controls cover a missing margin or CI, mismatched scope or scale, irrelevant interval types, post hoc inference and a qualified statement. Check-level coverage stays unassessed unless the existing coverage contract is satisfied. |
| Can a supplied extraction change history or claim human authority? | `test_claim_interval_workflow.py` checks the versioned reader and offline paths, source bindings, independent findings, original schema recovery and historical rule verification. The input-review and human-decision tests exercise separate write-once records. |
| Does the reader see the right conclusion and its limits? | `test_claim_interval_reporting.py` and the synthetic HTML/PDF test in `test_reporting.py` check the source links, endpoint interpretations, wording, pending review, optional precision observations and duplicate concerns. |

These cases test classifications against known inputs and exercise the
software that presents them. Estimating detection performance requires
independently authored, blinded clean and defective cases, with false
positives reported separately. No such evaluation is part of this change.

## WP5 requirement audit

Completed planning, ledger, packet, descriptive analysis and report stages are
engineering artifacts, not verified reviewer execution or medical performance.
This table preserves the evidence and remaining gates beyond the 27 scenarios.
Blocked live and pending medical qualification are explicit ticket alternatives,
not inferred operational/scientific acceptance.

| Ticket requirement | Current implementation/evidence | Remaining work or gate |
|---|---|---|
| 14: Three comparison conditions and common-input/full-bundle separation | Frozen plans retain the strong single reviewer, original pinned Reviewer and medical adaptation. Exact source versions, matched adapted full bundles and unmatched main-only upstream are explicit. | Actual pinned executable comparator and observed runtime/access evidence remain unestablished; retained reference templates are not the full workflow. |
| 14: Repeated runs and study dependence | Plans bind declared families, study/report IDs, source hashes and development/held-out partitions. Packets, canonical R tables and attempt-level outputs retain explicit repetition/profile/study units. All declared within-case/track/repetition attempt pairs remain dependent; no best retry or independent-finding inference. Focused real-R comparisons passed. | Delivered-head verification remains required; actual study relationships/novelty require human review. |
| 14: Source issue ledger before candidate evaluation | Explicit plan-bound source-reference ledgers retain observations, evidence, disagreements, adjudication and plausible-but-wrong/unresolved criticisms. Registered artifact, semantic and source lineage tests exercise real private storage. | Independent domain-qualified human source adjudication has not occurred in synthetic acceptance fixtures. |
| 9/14: Withhold benchmark answers and human identities from reviewer inputs | Source packets contain exact selected source bytes and public instructions; private reconstruction, evidence annotations and ledger/human metadata remain outside reviewer roots. Protected source locations and recognized private/control JSON records are rejected. | Operator corpus review is still required for arbitrary prose/unknown formats; actual backend filesystem/tool/egress enforcement remains blocked. |
| 14: Blinded assessment and adjudication of candidate findings | Human packet roots omit administrative condition/runtime metadata and benchmark annotations, retain substantive claims/caveats and full supplied case sources, and separately identify model source access. Private assessments preserve independent observations, source evidence, case-local reference membership, per-view reported human times and explicit supersession. Explicit source/synthesis groups, global caveat contexts, loss/distortion and error-stage judgments passed nine focused cases. Missing stages cannot become caveat losses even on unresolved items. | Metadata removal and operator attestations do not establish actual blinding, human credentials or source fidelity. Actual base-R outcome analysis and 3f2a291 hosted gates passed; the presentation/rollback increment needs its own delivered-head gates. |
| 9/14: Candidate provenance, source attribution, attempts and resources | Explicit packet-bound offline candidate imports retain raw input/output/code and parent lineage. Selected-source exact anchors use existing identities; unselected supplement citations stay unresolved. Reviewer/synthesis findings and failed-attempt usage remain separate; unknown measurements stay null. Source-linked human judgments and verification/revision times have an immutable assessment contract. | Supplied runtime/attempt status and human decisions/times are operator-reported, not verified execution or authenticated human performance. Source-bound base-R analysis is implemented and passed actual execution tests; no unreported synthesis membership or independence is inferred. |
| 14: Predeclared thresholds before unblinding | Initial frozen plans leave thresholds unset. Separate human criteria/approvals bind the exact frozen reference. Unblinding requires approved criteria and same-lineage synthesis, with a write-once receipt, serialized approval/release and idempotent recovery. Eleven focused tests passed. | Delivered-head gates remain required. Actual definitions, values, scientific approval and operational blinding remain human responsibilities. |
| 14: All named evaluation outcomes | Source-bound tables map findings/reference membership, attribution, synthesis loss/distortion/caveats, clean-reference scope, verification/revision times, error stages and every attempt's status/resources. Actual base-R integration and drift refusal passed two cases; expanded R contracts passed five. Runtime/input/output/code/interpreter receipts retain actual descriptive execution, distinct from operator-reported model usage. | Actual private Markdown/Quarto CLI rendering, evidence links and pending labels passed; the visual identifier-wrapping correction passed five cases, all 70 pages were inspected, and its new hosted checks remain required. Unknown measurements remain null. Supplied model usage/status are not verified live execution. |
| 12/14/16: Qualification reporting and held-out performance | New private evaluation models and separate qualification records preserve software acceptance as needing separate exact-head evidence, live operations unestablished and medical performance pending. Human criteria remain original data; no automatic interpretation or default enablement. | The full section-by-section audit is delivered; corrected report visual inspection passed; final delivered-head gates remain required. Authorized held-out evaluation and an approved promotion decision remain separate scientific gates. |
| 16: Rollback and reproducible delivery | Existing private runs and historical sources/decisions remain immutable; the feature stays opt-in. | Two actual rollback cases pass locally, including historical final human-report rendering and actual-R candidate qualification after package removal. Corrected report/visual checks passed; finish exact delivered-head gates and preserve the final handoff. |

## WP4 requirement audit

This audit checks the verification/reporting requirements beyond the scenario
matrix. WP4 closed at `83e6252` after downloaded exact-head native/report/Python
receipts and required artifacts were checked. All cited fixtures are synthetic; actual R and Quarto
execution establishes those interfaces, not clinical detection performance.

| Ticket requirement | Implementation and direct evidence | Remaining boundary |
|---|---|---|
| 7.2: No reassurance with unexecuted work or required-source gaps | `records.validate_coverage`; importer tests for empty `ok`, failed/zero coverage, and a real imported plan's `required_source_gaps`. The completed declaration is rejected until the gap is removed; legacy unresolved-source gaps are also rejected. | No imported findings count establishes substantive coverage. |
| 7.3: Original claim, strongest alternative, scoped counterevidence and five model dispositions | `audit._verification` / `verify_review`; verification tests require original claim and real scoped evidence, reject authority fields and preserve immutable parents. Dated-amendment/footnote and missing-amendment paired replays retain both chronology and original criticism. | Counterevidence is supplied offline; model-supported never means human-confirmed. No live verification model is enabled. |
| 7.3: Separate write-once human decisions and manual INSPECT-SR adoption | `audit.record_human_disposition` / `load_human_history`; real CLI tests and supersession, identity/source attestation, cross-reviewer refusal and changed-context controls. `reporting` emits a traceable manual-adoption packet. | Operator attestations are validated, not independently authenticated. No automatic adoption, response, adjudication, finalization or export is performed. |
| 8: Existing qualified numerical references, without new candidate routes | `method_handoffs` validates registered terminal same-study numerical runs through the existing qualifier. Actual pinned R production feeds the native handoff and HTML/PDF tests; qualified, source-unbound unqualified and blocked statuses survive. Fabricated/changed receipts and medical-import-as-numerical-run controls refuse. | Existing qualification/routes are unchanged. Partial/zero-evaluated negative cases are controlled contract fixtures, not positive native receipts. |
| 8: Bounded arithmetic and explicit source semantics | `numeric.calculate_request` and `numeric_inputs`; counts/percentages, participant accounting, binary contrasts and diagnostic 2×2 tests cover orientation, horizons/denominators, mutually exclusive categories, case-control prevalence and zero cells. Attestation tests bind every executed input and assumption to source evidence. | Arithmetic is explicitly unqualified. Inferential CI/P-value methods, generated snippets, automatic continuity correction and marginal-LR multiplication are unsupported. |
| 9/10: Immutable lineage, private destinations and inert source content | `audit.load_dossier`, verification/report runs, exclusive-write human records and private-path guards. Tests retain failed mid-pass attempts; reject drift, unsafe destinations and active imported content; preserve historical representations. | Clinical sources, transcripts and identities are not public artifacts. Existing INSPECT-SR and old private runner contracts remain separate. |
| 10: Deterministic model, conservative grouping and complete finding accounting | `reporting.build_report_model` / `validate_report_model`; same-observation/distinct-issue tests, real two-import consolidation, group-member/caveat tampering refusal, separate omission/optional sections and current-run CLI reporting. | Editor/counterevidence prompt hashes are pinned but authorize no model execution. Agreement is not independent evidence and review completion remains false. |
| 10: Source-linked Markdown/Quarto HTML/PDF retain scope, caveats, qualifications and human history | Original-source navigation tests check exact versions, encoded paths, missing/unknown-page controls and changed-source/symlink refusal. Actual HTML/PDF tests inspect link destinations and native qualification labels. The navigation checkpoint visually inspected every generic/native PDF page after layout fixes. Corrective-head hosted report receipts and artifact hashes passed. | No parser or link is proof of medical source fidelity. Clinical performance and independent human adjudication remain pending. |
| 16: Reproduction, rollback and separate gates | Usage/decision/handoff documents retain exact commands, qualified-method limits, opt-in status, immutable recovery and scoped rollback. The actual required CI lanes reject missing/skipped receipts. | Earlier WP4 attempts 1/2 failed package retrieval; both new-head runs passed all lanes at 83e6252. Current hosted source retrieval used the primary URLs, so fallback-specific evidence remains separate synthetic recovery tests plus actual local canonical-byte verification. WP5 readiness and live/medical qualification remain outstanding. |
