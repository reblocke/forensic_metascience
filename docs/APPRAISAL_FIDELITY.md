# Data and measurement fidelity

Run the local check on the source bundle and its offline extraction. The command prints private JSON with the original source locators and values.

```sh
uv run --locked --offline python scripts/medical_review.py appraisal-fidelity \
  --bundle data/private/medical_reviews/my_study/bundle.json \
  --input data/private/medical_reviews/my_study/extraction.json --offline
```

With a manuscript alone, the checker can match repeated participant-count wording in explicitly labelled abstract, results and table sections. Count comparisons require matching population, arm, time and outcome wording. An under-specified repetition remains uncertain. The source-only check leaves a clean control without a concern.

With a structured extraction, the comparison starts from each manuscript result and looks for another manuscript location or a generated output for the same study, comparison, endpoint and analysis. Keep the first manuscript result key stable across revisions. Declare the estimand, population, horizon, units, scale, arm order, adjustment and method. The planner preserves differing or unknown definitions as unresolved. A discrepancy in two reported denominators requires the same explicit denominator basis in `raw_label`. Interval comparisons also require interval type, level and sidedness. Decimal rounding uses both reported precisions. The result records the mappings for author verification. Linked code and definitions help identify the calculation behind a value. Availability of a code file alone leaves that link unresolved.

In the synthetic trial, the manuscript reports 14 participants with events among 80. The generated CSV shows 12 participants with events. The SAP defines the endpoint as each participant's first event by day 30. The output links manuscript line 1, the CSV cells and SAP line 1 so the author can check whether the draft counted encounters. With only the manuscript, the output identifies the missing comparison. With a human attestation, the output also records which source mappings the reviewer verified. [Synthetic fixture](../tests/support/appraisal_fidelity_fixtures.py)

## Optional local checks

Use `--checks PATH` for private JSON containing any of the following entries. The [ledger guide](APPRAISAL_EVIDENCE.md) defines source mappings and their review.

| Entry | Inputs and interpretation |
| --- | --- |
| `mapping_review` | Original `appraisal_mapping_review_v1` human attestation bound to this exact ledger. Disputed mappings leave the comparison uncertain. |
| `measurement_pairs` | Each pair names a stable `subject`, two specification keys (`first`, `second`) for the same field and scope, and a `topic`. Compare the quoted definitions or procedures in context. A difference can warrant investigation without establishing a direction of bias. |
| `arithmetic` | Each item supplies `kind`, `subject` and ordered `result_keys`. `percentage` uses one row. `binary_risk_contrast` uses two distinct arms in exposed/control order. `participant_flow` uses the total followed by mutually exclusive component counts and requires `mutually_exclusive: true`. The existing bounded calculator requires explicit unweighted inputs, a shared analysis population and a common horizon. For a randomized causal fixed-horizon comparison, `nnt` may specify `beneficial_event` or `adverse_event` to request the reciprocal absolute risk difference, rounded up. |
| `native_summaries` | An existing private conditional R reconciliation supplies its `run`, `request_id` and a source-matched `result_key`. The code checks the original request, source versions, scope, native output and hashes. Wald CI/P consistency and exact tests retain their original applicability restrictions. |
| `method_handoffs` | Explicit `verification_run` and `handoff_id` load a previously validated same-bundle numerical handoff. Method receipts retain their original qualification and human judgments. |
| `forensic_scope` | A scoped `result_key` and supported `method_id` flag eligibility for manual checking. A displayed number alone supplies insufficient information about measurement scale and the underlying sampling process. |

Measurement topics cover phenotype and reference-standard validity, timing, linkage, out-of-network care, claims runout, benefit coverage, count unit, surveillance, missing versus absent data, adjudication, spending and justified negative controls. Use scoped literal descriptions from each group or source. When comparing claims runout, for example, identify the cutoff for paid claims in each arm and establish whether later claims could still arrive. A blank record cannot establish zero spending.

The `source_trace` shows linked source locations and identifies supplied artifacts awaiting mapping. Each observation preserves conditional calculations and the separate human input-review state. Coverage records retain unreadable figures and inaccessible documents. The module reads private inputs and can reference existing numerical results. Qualification of a method or an official INSPECT-SR judgment follows the original workflow. [Source table reconciliation](SOURCE_TABLE_RECONCILIATION.md)
