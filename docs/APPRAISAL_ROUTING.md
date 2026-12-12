# Appraisal routing and rule authoring

The local planner prepares one set of study-specific questions for a manuscript. Its four domains group questions about measurement, design, analysis and claims. A single scoped question has one primary owner. The same quotation can support separate checks of measurement and interpretation.

```sh
uv run --locked --offline python scripts/medical_review.py plan \
  --bundle data/private/medical_reviews/my_study/bundle.json --appraisal --offline
```

Select one domain with `--module data_fidelity`, `design_reporting`, `statistical_validity` or `interpretation`. Use `--check inference.claim_interval` to select one check. Other planned rows retain their applicability, source gaps and deferred status. Every row starts with execution `not_requested`. The generated text can be inspected locally. Execution with a changed packet requires separate qualification.

## Study and comparison characteristics

A bundle can declare `appraisal_scopes`. The example assumes the study, comparison and reports already exist in its manifest.

```json
[
  {"study_id": "trial", "design": "randomized", "stage": "results",
   "data_sources": ["trial_specific", "claims"], "trial_features": ["cluster"]},
  {"study_id": "trial", "comparison_id": "assigned_groups", "aim": "causal",
   "endpoint_id": "hospital_days", "report_ids": ["trial_report"],
   "endpoint_features": ["recurrent_counts"]}
]
```

The study declaration supplies defaults to its own comparisons. A comparison or endpoint can declare a more specific value. A report restriction can only narrow its enclosing scope. Include each endpoint you intend to scope separately. Missing characteristics and explicit `unknown` values retain unresolved applicability. An empty feature list declares that none of those features apply. An omitted allocation mechanism remains unknown even when an old bundle declares `clinical_trial`. Design and concealment require separate evidence. A protocol or SAP can address planned methods and lacks empirical results. An operator exclusion preserves its rationale and the independent rule applicability.

## Changing a rule

Each entry in the versioned catalogue records the prior check ID and owner, primary domain, question, rationale, evidence, exceptions and repair. The rationale explains why this domain owns the concern. The catalogue joins reusable applicability expressions and shared metadata to the rule on load. Within an expression, each branch lists conditions that must all hold. A matching branch is sufficient. The planner emits the question from this definition in each selected scope. [Canonical catalogue](../config/medical_review/appraisal_rules_v1.json)

A new version must account for every retained ID exactly once. Describe the evidence basis as a reporting standard, empirical finding, methodological argument or repository heuristic. Supply a specific reference, mark counterexamples and source requirements, identify any qualified verifier, and describe a repair tied to the potential consequence. Preserve existing catalogue bytes, crosswalks, hash pins, prompt templates and replay fixtures when introducing a successor. Test a justified exception and the corresponding actionable defect. A standard requires its own reviewed source and authorization before guideline-specific assertions can be enabled. [Statistical appraisal crosswalk](../config/medical_review/statistical_appraisal_v1.md)
