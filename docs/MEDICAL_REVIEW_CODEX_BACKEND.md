# Controlled Codex medical reading

## Current status

The opt-in `codex_cli` backend uses the user-approved exact locally patched macOS
ARM64 runtime `codex-cli-0.161.0-medical-no-tools-v2`, executable SHA-256
`c0d71948258e737855dd365f2dca4d9d2fb8a8dc34465b382405deff76f75798`.
Its combined native-tool/authentication-recovery patch SHA-256 is
`e9da9f65663a633f7ae0652bf2055eeace9850af1bf3d66698578d8c4850256d`.
The earlier adapter passed all 20 mandatory operational v4 checks. The claim-interval adapter requires fresh qualification against its own code hash before live use. Every required
request-count probe, including a 401, sends one request. Each environment must
qualify these exact bytes with the retained build manifest and matching catalogue;
separate source-specific human authorization is required before transmission.
Study execution outcomes are retained in private attempt records; operational
qualification does not establish medical performance.
Installed CLI, PATH, app and user configuration remain unchanged.

The inspected official 0.157.0, 0.161.0 and 0.160.0 releases remain unsupported:
actual requests exposed native tools. The previous patched v1 build passed an
earlier qualification, but the revised 401 probe found three requests despite zero
retry settings. Its historical receipts cannot authorize the current adapter or
policy. Original binaries, patches, catalogues, locks and failed evidence remain
preserved. The combined patch bypasses authentication recovery only when both
retry limits are explicitly zero; ordinary defaults remain unchanged. Its passing
assessment receipt remains assessment-only; a new operational receipt establishes
current eligibility. See [the adoption decision](DECISIONS.md#2026-10-11-adopt-the-exact-recovery-runtime-and-requalify)
and [the retained source-build materials](../tools/codex-no-tools/README.md).

The user selected `gpt-6-astra`, reasoning `max`, existing ChatGPT authentication,
one concurrent session, an 1800-second generation deadline and zero automatic
request/stream retries. There is no provider/model fallback, search or specialist
session orchestration. This workflow does not execute the original Reviewer;
that comparator remains a separate fidelity gate.

## Offline qualification

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py \
  qualify-codex --offline --catalogue "$MEDICAL_CODEX_CATALOGUE" \
  --runtime-executable "$MEDICAL_CODEX_ADOPTED_EXECUTABLE" \
  --runtime-build-manifest "$MEDICAL_CODEX_BUILD_MANIFEST"
```

`MEDICAL_CODEX_CATALOGUE` names the operator's local Codex model catalogue JSON.
Operational selection requires both explicit runtime arguments. The executable must
match the adopted SHA-256 and macOS ARM64 target; retained provenance must match
the source commit, normalization and native patch. Version strings alone are
insufficient. The default installed CLI cannot qualify, and there is no fallback.
It uses synthetic source/context canaries, synthetic ChatGPT tokens and a local
fake provider. The entire probe controller's network access is restricted to its
loopback server. It does not read the operator's authentication file or use a real
provider. Receipt JSON, wire requests and received streams are retained beneath
the ignored private runtime-qualification boundary. For operational selection,
exit 0 means qualified; exit 3 means failed qualification, never reassuring coverage.

Synthetic candidate assessment is explicit:

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py \
  qualify-codex --offline --catalogue "$MEDICAL_CODEX_CATALOGUE" \
  --probe-executable "$MEDICAL_CODEX_CANDIDATE"
```

The optional path permits assessment of 0.157.0, 0.161.0 or 0.160.0 on macOS;
it does not replace the installed CLI. Candidate receipts have
`assessment_only: true` and `qualified: false` even if `all_checks_passed: true`
(exit 0). They cannot prepare a packet or authorize execution. Operational and assessment arguments are mutually exclusive. CLI preparation/run
require a fresh operational receipt for the exact adopted runtime; assessment labels
cannot be promoted. Adopting different bytes requires a subsequent explicit decision.

For the isolated patched source build, provide its retained build manifest:

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py \
  qualify-codex --offline --catalogue "$MEDICAL_CODEX_CATALOGUE" \
  --probe-executable "$MEDICAL_CODEX_CANDIDATE" \
  --probe-build-manifest "$MEDICAL_CODEX_BUILD_MANIFEST"
```

The manifest requires an explicit candidate executable. Before any runtime probe,
validation binds the upstream commit, original and normalized lockfiles, toolchain,
reviewed native patch, build command/log, source ledger and executable hash. Both adopted operational qualification and production invocation require
`tools.enabled=false`. Unpatched/default-tool controls are restricted to offline
loopback assessment. Invalid provenance cannot start a provider. The 19 existing checks and
one aggregate native-dispatch check are all mandatory. Direct, namespaced, freeform,
Code Mode, wait, patch, user-input, nested, post-final, malformed tool-search and
hosted search/image probes require a fatal startup-policy error and exactly one
request. Configuration errors, timeouts and parser errors cannot substitute for
that evidence. Validation rechecks issued calls and raw rejection streams.
`validate_assessment` reaudits a passing candidate while keeping `qualified: false`;
source preparation and live execution still reject it.

Obtain candidates from official release assets in an isolated directory, verify
the archive against the publisher's SHA-256 digest before extracting/executing,
and retain the release metadata, archive and executable hashes. An adjacent
`distribution.json` (one directory above the executable's directory) is retained
in the candidate receipt when supplied. It records operator intake provenance;
assessment does not certify arbitrary supplied executables as official releases.
Keep the catalogue bytes identical across comparisons. Do not change global
installation, PATH, user configuration or app settings.

Checks include an allowed-read positive control and denied outside/symlink reads,
source/workspace writes and network access. A reachable unsandboxed socket is the
network positive control. Actual wire data must show Astra/max, no top-level or
nested tools, no inherited skill/agent/operator context and synthetic ChatGPT
authentication in non-refreshing token mode. Successful completion, server errors,
authentication errors, context-length errors and
cancellation exercise real CLI transport. Reduced event/final/stderr caps exercise
bounded-output failures. A deliberate unknown configuration key must fail before
any provider request. Configuration errors are failures,
not successful denials. The qualification rejects exposed tools even when the
code-mode host cannot execute them.

Receipts bind the executable bytes, OS, Python/parser versions, pinned catalogue,
entrypoint, medical/forensic code and effective policy. Live use copies the pinned
catalogue into the dedicated runtime; it does not adopt later model discovery.
Version-4 receipts bind the adopted runtime, policy v3, configuration and audit
rules through policy/code hashes. Historical v1/v2/v3 receipts remain preserved
but cannot authorize current preparation or execution. They retain raw request bodies/headers, issued fake-provider responses, all probe streams and raw sandbox
return codes/stdout/stderr. Validation verifies every artifact, reconstructed
invocation, source bytes and runtime metadata, then recomputes acceptance across
every outgoing request, including errors and cancellation. Only explicit medical
instructions, the exact synthetic source and narrow temporary-workspace metadata
are allowed. Source text mentioning tools remains source data. Complete prompt
budgets include runtime context and the structured output contract.

Changes require requalification. Historical version-1 and version-2 receipts remain preserved
but cannot authorize execution under this implementation. Changing booleans in a
receipt cannot bypass reauditing the raw wire/context/sandbox evidence. Catalogue
masking, tool-declaration removal or instructions not to call tools cannot prove
isolation. Receipts are local trusted operator
artifacts, not cryptographic protection against an operator who rewrites code.

The [Codex execution documentation](https://learn.chatgpt.com/docs/non-interactive-mode)
and [permission documentation](https://learn.chatgpt.com/docs/permissions) describe
the underlying controls. The runtime probes establish what this implementation
can actually enforce.

## Prepare a packet only after qualification passes

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py \
  prepare-codex --bundle data/private/medical_reviews/example/bundle.json \
  --qualification "$MEDICAL_CODEX_QUALIFICATION" --profile clinical_trial
```

The deterministic preparation directory contains a new indexed bundle revision,
packet, extracted artifacts and authorization template. Existing source bytes,
publication identities and original bundle files are retained. Exact bounded text
units retain parser provenance, zero-based PDF page indices and one-based physical
PDF page locators. Text sources have no invented page numbers. Version-2 reading lineage accepts whole units or literal excerpts that occur exactly
once within one identified unit. Matching records source/version hashes and UTF-8
byte offsets; ambiguous or inexact citations remain unresolved. Historical
version-1 lineage retains whole-unit matching.
Every uniquely resolvable citation, including retained legacy upstream paths,
must belong to the finding's declared study and comparison report scope.

New `medical_codex_generation_v2` output adds `claim_intervals` alongside
the pinned upstream review and scope associations. Readers cite the prepared
evidence unit and exact excerpt for each claim, interval, threshold and
applicable test. The local verifier supplies the interval relation. The
generation schema version and the citation transformation version identify
different contracts. Saved version-1 generations keep their original
output format and acquire no retrospective interval results.

The version-2 packet allowlists source text, source/version identities, scope IDs,
public catalogue questions and safeguards, the review stage and the permitted
source roles for each check. Operator reconstruction annotations, human
identities, dispositions, private filesystem paths and benchmark records are not
copied into model context. Existing source-document privacy checks run before
extraction. Missing sources, unsupported profiles and parser/visual limitations
remain explicit. Packet validation re-extracts the supplied sources and checks
public scope/questions, rather than trusting packet claims. Preparation and exact
quote matching do not verify source semantics, tables, figures or reading order.

Preparation includes the resolved bundle-level profiles in the cache key.
Selecting a design preserves the bundle's protocol stage. A comparison can
also designate that stage for its own questions.
Repeating an identical profile flag reuses the same preparation. Supplying an
explicit bundle-level design and inheriting that design from a comparison
produce distinct indexed bundles, even when the reviewer receives identical
questions. Each authorization template references the exact indexed bundle.

Offline recovery reads the plan registered in the parent run's manifest for
both default and custom private output directories. It checks the packet fields
for the version originally sent and verifies the generation request's plan,
bundle, context and packet hashes. New preparations use version 2.

An absent qualification can be used only through the Python helper for offline
synthetic packet tests. It does not qualify a packet for the CLI/live runner.
Incomplete preparation directories are preserved and rejected; do not repair or
reuse their artifacts by overwriting them.

The authorization template uses `medical_source_authorization_v2`, extending the
existing source contract with exact packet and execution-policy hashes. Its human
approver, rationale and validity dates are unset. An operator must separately
approve the exact indexed bundle, source versions/classifications, transmission
purpose, provider, backend and model, then store that approval in the study's
private `authorizations/` directory. Login or successful network access is not
transmission permission. Version-1 replay/import records remain unchanged.

## Execute only an explicitly authorized attempt

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py run \
  --bundle "$MEDICAL_CODEX_INDEXED_BUNDLE" --backend codex_cli \
  --qualification "$MEDICAL_CODEX_QUALIFICATION" \
  --authorization "$MEDICAL_CODEX_AUTHORIZATION" \
  --provider openai --model gpt-6-astra --allow-llm
```

Application `--offline` overrides every allow flag. Search is refused even with
source permission. Each attempt rechecks qualification, source/packet/plan hashes,
source authorization and resource limits inside a kernel concurrency lock before
launching. The generation worker has a dedicated temporary workspace, explicit
instructions and a separate private authentication home. It uses strict config,
stdin, structured output, JSON events, ephemeral execution, ignored user
configuration/rules and no shared daemon. Authentication must be file-backed
ChatGPT; API-key fallback is refused. Global user configuration is not modified.
The controller creates a non-refreshing access-token snapshot for that private
home and checks login there using the receipt's executable. The operator's refresh
token is never copied or consumed. Access-token expiry must be known and extend
beyond the requested generation deadline plus a 30-second startup margin;
otherwise the attempt fails before either CLI process starts. Refresh the operator
login separately, then request a new explicit attempt. Provider authentication
failure must preserve the failed attempt without refresh, retry or fallback;
the approved v2 runtime passes the one-request qualification. The historical v1
build fails that check and cannot authorize use under the current policy.

The source-byte cap is 64 MiB. The 512 KiB complete-input budget includes packet,
medical instructions, output schema and a qualified 64 KiB CLI-context reserve.
It is not a token-window guarantee. Automatic compaction is disabled by a
threshold above the pinned catalogue's context window; context failures fail the
attempt. Final JSON, event log and stderr caps are 2 MiB, 8 MiB and 1 MiB.
Oversize input is refused before transmission. Stream limits terminate generation
and retain received partial bytes, including the block that crossed the limit.
They never silently truncate a successful result or continue automatically.

Timeout, interruption or output failure terminates the process group. A separate
guardian holds the session lock and stops orphaned generation if the controller
dies; it removes the dedicated temporary credential directory. Partial artifacts
remain in the private attempt. A new explicit attempt is required after failure.
`--resume` reuses only a validated success with identical dependencies; it neither
regenerates nor overwrites history. Replay retains its existing 120-second default.

Usage is recorded when emitted by CLI events. Cost, effective model identity and
provider request count remain unknown when not observed. One CLI session is not
an assertion of one billable request. ChatGPT account limits still apply; there
is no guaranteed monetary spending cap.

## Import, verify, decide and report

The original generation envelope/events remain registered and byte-preserved.
The envelope uses the pinned upstream finding vocabulary with explicit study,
comparison and check associations. Unknown authority fields fail validation.
A deterministic version-2 derived payload namespaces model-local finding IDs and
finding-local citation IDs before the existing importer runs. Claim-evidence links
are remapped, and the original citation objects remain in a transformation ledger.
Duplicate citation IDs within a finding and dangling references still fail. A
finding may retain several explicit comparison associations within one study;
these remain attached to one proposal, not counted as independent findings. Transformation hashes and import-manifest bindings are
registered; no upstream generating revision is asserted.

A separate scoped reading layer references the immutable import. Dossier loading
reconstructs that layer from original generation bytes and scope associations;
historical import proposals are not rewritten. Numerical claims remain proposals,
qualified-result IDs remain empty and human dispositions remain pending. Empty
findings and process success leave check coverage incomplete.

Use the existing `verify`, `verify-inputs`, `decide`, `consolidate` and `render`
commands on the execution run. Human decisions bind the exact scoped reading
layer and require independent source/locator attestations. Markdown and actual
Quarto HTML/PDF reports retain source links, uncertainty and separate requested
versus observed Codex provenance. These outputs cannot become qualified numerical
receipts or official INSPECT-SR judgments through generation/import.

## Recover a completed response offline

```bash
PYTHONPATH=src uv run --offline --locked python scripts/medical_review.py \
  import-codex --from-run "$MEDICAL_SAVED_RUN" --offline
```

This operation never reads login credentials, invokes a provider, or retries generation.
It verifies the named run's registered artifacts, request/result and historical
approval/qualification bindings, immutable sources, packet re-extraction, and a
completed stream agreeing with the saved JSON. Historical receipts are provenance,
not current live qualification. A timeout or incomplete stream cannot be recovered.

Recovery creates a separate private run with versioned transformation and parent
manifest hashes. The failed parent and original generation stay unchanged. Exact
repetition reuses only a validated recovery; changed code produces a new recovery
identity. Dossier loading reconstructs citations, associations and import lineage.

After a medical catalogue revision, offline recovery matches the packet's
questions and scopes against the generation's registered review plan. The
request binds its digest, bundle and context. The derived import uses that same
plan for proposal provenance and coverage. For a fresh reading, prepare the
original source bundle with the current catalogue, qualification and packet-bound
authorization. An over-budget packet is refused before its extracted files are
published.

Exact excerpts require a unique packet unit and one literal match, including
Unicode and overlapping-occurrence checks. Unit and quotation hashes plus zero-based
UTF-8 byte offsets (exclusive end) distinguish excerpts from whole-unit matches.
All supplied locators must agree; all declared comparison scopes are checked.
Missing/ambiguous citations remain unresolved. This is textual resolution, not
visual/source-semantic verification, numerical qualification or human review.
The generic upstream importer and version-1 reading behavior remain unchanged.

## Acceptance and rollback

Python CI tests the policy, gate denials, bounded processes, actual child-group
cancellation, controller-crash recovery, exact evidence, scope, authority, replay
compatibility and human-disposition provenance. Its synthetic transport substitute
is explicitly not runtime qualification. The report CI lane additionally requires
Codex generation/import Markdown, HTML/PDF and model artifacts with companion
hashes; native-R receipts remain required independently. Real CLI qualification
runs separately on macOS against the final adapter revision, without pytest skips.

A reviewable software PR does not waive failed runtime qualification. Enabling
live use requires an enforceable tool-free/context-isolated CLI configuration and
fresh qualification under an explicitly reviewed runtime policy. Do not edit the
receipt, substitute a model/provider or relax restrictions to make it pass.

Rollback means stop new Codex attempts and retain their private original outputs,
imports, manifests, approvals and human records. Existing offline replay/import,
qualified forensic method receipts and historical reports remain available.
Merging, real-study smoke testing and medical qualification are separate gates.

## Adopted-runtime lifecycle and rollback

Preparation and execution consume the operational qualification receipt. Login
status and generation use its validated executable path, never a new PATH lookup.
Runtime/provenance/catalogue/code/policy are rechecked inside the session lock before
credentials or generation and again before accepting output. Moving or changing the
executable, updating the OS or changing any bound dependency requires qualification
again. Failed attempts preserve partial output and release the lock without retry.

The retained source-build manifest keeps its historical assessment classification;
the new qualification receipt records adoption separately. It is not an official
OpenAI distribution. Source construction evidence does not itself authorize a run.

Fresh policy hashes invalidate old prepared packets and source approvals for this
backend. Reprepare from the preserved original bundle; authorization v2 remains the
contract, with human approval fields initially unset. An operational receipt does
not supply source permission, numerical qualification or medical performance.

Rollback by disabling this opt-in backend or reverting its adoption changes. Preserve
all qualification receipts, packets, attempts and dispositions; never select an
unsupported official CLI as a fallback. No global CLI installation was changed.

Packet v1 does not bind URL locators. A citation supplying a non-null URL remains
unresolved even if its other fields match; that locator is never silently ignored.
