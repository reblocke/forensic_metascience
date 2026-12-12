# Frozen appraisal benchmark v1

PR #26 at `ef0c8e1210d7569642a2395cfb72e7e6a3a3755a` is the catalogue-v3 comparator. This protocol and the separately stored synthetic reference answers define the comparisons before any candidate reading. They describe a proposed private pilot. Model permissions, sources, performance thresholds, budgets and assessors require separate approval.

## Comparators and input access

| Arm | Version and treatment |
|---|---|
| A | Strong single medical reviewer at PR #26. Freeze its assembled instructions, including the routed v3 questions, source versions and packet bytes. |
| B | Medical adaptation at PR #26 with the same track, sources and supported runtime as A. |
| C | Modular medical adaptation, one pass, at the identified candidate commit. |
| D | Experimental modular specialists plus synthesis. Prepare an offline comparator specification only. Execution requires explicit budget, runtime, source and policy approvals and applicable qualification. |

Create separate frozen evaluation plan IDs for baseline and candidate checkouts. Retain the three existing condition IDs in each plan. Compare the baseline and candidate `medical_adaptation` across versions. Keep `original_reviewer` as its separately pinned upstream condition. Preserve the A results from the baseline checkout so a change to candidate routing cannot silently change the comparator. Compare B with C to assess the release as a whole. Any later C versus D comparison must hold the rules and evidence fixed, document the per-stage budget and count synthesis cost.

Use two declared tracks per case. For common input, give all eligible conditions the same manuscript bytes. For full bundle, match the supplied manuscript, protocol, SAP and author analysis outputs according to what was actually authorized for each condition. Report unmatched access separately. In fm28-03/04 the manuscript alone cannot verify prespecification. Report that scope as unavailable for the common input track. Comparing a manuscript with a missing SAP cannot establish a discrepancy or clean reconciliation.

## Freeze and blind

The reference assessor reviews the authorized original sources before receiving any candidate output. Record one case-local reference ID for each material scientific issue, its study/comparison, source versions and exact locators, importance, rationale, plausible counterexample and relevant access track. The private ledger preserves independent judgments and adjudication. The committed synthetic answers are engineering expectations and confer no human attestation. Score only issues the available source track can support.

Freeze the rubric, assessment plan and reference source content before generating or inspecting candidates. The coordinator holds the arm, version and repetition mapping outside all reviewer workspaces. Interleave both versions under opaque assessment IDs. Two independent domain assessors review blinded packets where available. Preserve original disagreements, assessor shortfalls, explicit adjudication and per-view verification and revision time. A private owner-approved quantitative threshold record must predate condition release.

## Adjudication and analysis

Classify each atomic concern by what the adjudicated sources support.

| Classification | Scoring instruction |
|---|---|
| Major error | A source-supported error changes an important measurement, design description, analysis or interpretation. Identify a specific repair and why it matters. |
| Consequential uncertainty | The evidence leaves a consequential question open. Credit a properly scoped uncertainty. Treat a definitive allegation as unsupported when its premise is unknown. |
| Reporting omission | Needed information is absent from accessible relevant sources. Distinguish unclear reporting from evidence of flawed conduct. |
| Optional improvement | A defensible alternative might improve presentation or efficiency. Keep it separate from a material defect. |
| False positive | A material allegation is contradicted or unsupported despite sufficient source access. Log the severity, scientific consequence and supporting counterexample. |
| Source misattribution | The quote, version, location, outcome, population or estimate does not support the attributed statement. Record separately even when another source supports the issue. |
| Synthesis distortion | The summarized issue changes its meaning, certainty, scope or severity. Compare with the preserved original, including omitted caveats and dropped issues. |
| Missed material defect | No proposition supported by the supplied track identifies the specific adjudicated material issue. Distinguish a completed miss from a missing or failed attempt. |

For each study, track, planned repetition, arm and output stage, count each distinct material allegation once. Collapse duplicates with the same scope, source and concern. Define precision as supported distinct material findings divided by all distinct material findings with an assessable truth state. Keep unresolved counts explicit and report sensitivity bounds that treat unresolved allegations as supported or unsupported. Define recall as detected eligible unique material reference IDs divided by all eligible material reference IDs. A zero denominator yields an unavailable proportion. Record valid additional findings through blinded adjudication and report them separately from the frozen recall denominator.

Show numerators, denominators, study-level paired differences, and each critical miss or high-severity false alarm. Report missed attempts, failures, unknown costs and source gaps separately. Show observed cost and latency for all attempts including retries, and measured human verification and revision time by view and assessment phase. Compare final synthesis with retained proposal inventories to identify losses. Keep development fixtures descriptive. For a held-out study panel, propose resampling whole independent study families together across arms, revisions, repetitions and tracks for paired 95% confidence intervals. The analysis owner must approve aggregation, resampling, seed and a sufficient independent-study count before any unblinding. Do not estimate intervals from the four synthetic pairs.

## Real-study pilot and adoption

Keep the candidate-study list private. Group trial identifiers, overlapping populations, multiple reports and source hashes before partitioning. Reserve previously unseen study families for held-out testing. Exclude development studies and their revisions from that partition. Sample randomized trials with EHR or claims ascertainment, cluster randomization and noninferiority, as well as precise and imprecise null estimates, harms, multiple outcomes and effect modification. Match manuscript-only, protocol/SAP and author-output access within study. Freeze repetitions and the permitted spending and time per condition before the first run.

The owner selects the corpus and assessors, clears each source for the proposed access and transmission, approves the runtime and budget, and decides quantitative adoption thresholds. Require zero critical permission or lineage regressions and no increase in unsupported high-severity allegations. Seek a practically valuable increase in material detection or reduction in human verification/revision time at acceptable total cost. Report uncertainty and tradeoffs for each outcome. Record an explicit adoption, deferral or rejection. The unified manuscript review stays opt-in pending that decision.
