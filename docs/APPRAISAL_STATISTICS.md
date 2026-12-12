# Statistical validity and claim interpretation

The statistical validity questions relate a target quantity to identification,
estimation and uncertainty. Interpretation questions relate a specific claim to
a linked estimate. Both use the same study, comparison and endpoint scope. A
supported comparison concerns the named question and the supplied evidence.
Independent review establishes whether the proposed interpretation of the
source is correct.

The [method questions](../config/medical_review/appraisal_method_questions_v1.json)
pair an explicit target with a potential mismatch and a justified alternative.
For example, skewed expenditure can be compatible with estimating arithmetic
mean spending. Interpreting a geometric mean as that arithmetic mean changes
the estimand. The question set builds on the [Harrell
crosswalk](../config/medical_review/statistical_appraisal_v1.md). Other routed
questions, including positivity, missingness and model specification, retain
their questions and applicability in the plan. Coverage identifies which
specific comparisons received an assessment.

## Offline input

The integrated workflow accepts an optional `appraisal_statistics_input_v1`
object bound to an exact `ledger_id`. Its two lists are `method_cases` and
`claim_intervals`. Each method case names a `rule_id`, a result or claim
`entity_id`, and the proposed `target` and `observed` facts. Each fact gives
its value, evidence ID and exact quote. If the value interprets the source,
also supply the matching `specification_id` from the evidence ledger. A case
with an unresolved fact can use null. Attach the strongest competing passages
as `counterevidence` with evidence IDs and exact quotes.

Without a separate case, matching typed specification fields in the ledger
can supply the same comparison. An incompatible pair yields a proposed
discrepancy. A supported alternative retains its source. Contradictory
mappings in the same analysis remain uncertain. The module does not infer
methods from a keyword in narrative text. A restricted module or endpoint
can only contribute observations from its selected checks and authorized
source versions.

A descriptive count is compared with its linked, separately located source
count for the same group, counting unit and observation window. The comparison
records agreement at the reported level. It flags conflicting counts and
identifies scope details that still need review. This comparison uses the
claim-to-evidence check.

Each `claim_intervals` row names an exact `claim_id`, linked `result_id` and
a [version 2 comparator request](MEDICAL_REVIEW.md#whole-confidence-interval-appraisal).
Copy source evidence IDs from the indexed claim and result. Any threshold
source must be among the claim's threshold references. The comparator reads
the supplied interval, scale, provenance, rounding and sidedness on their
original terms. It can retain a supported claim, identify a claim incompatible
with the interval, or show that a precise interval excludes a clinically
important effect that the discussion overlooked. The native record retains its
classification, exact anchors, suggested wording and rule hash. The report
keeps the underlying inputs available for human review.

## Reference and validation status

The [methodological bibliography](../config/medical_review/appraisal_method_bibliography_v1.json)
records publication metadata, passage locators, limitations, rights and
related questions for eight sources. It stores original commentary and
citation metadata. Each proposed source-derived addition awaits scientific
approval. The implemented question pairs derive from the approved project
scope and existing crosswalk. No stored reference can activate a rule or a
likelihood-ratio calculation.

The paired synthetic tests exercise the classifications and their exceptions.
Medical performance, source interpretation and changes in manuscript quality
require independent assessment.
