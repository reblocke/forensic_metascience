# Review a manuscript

Use `appraise` to assess a protocol or manuscript with the sources available to you. The report gives the evidence for each material concern, its possible scientific consequence, an alternative explanation, and a proposed repair. It also retains supported claims and open questions. The workflow runs locally and is opt-in.

## Start with the sources you have

```sh
uv run --offline --locked python scripts/medical_review.py appraise \
  --study-id my-trial --manuscript draft.docx --design randomized --stage results
```

Add `--protocol PATH`, `--sap PATH`, `--supplement PATH` or `--analysis-output PATH` to review those sources as well. Use a stable local study ID. Direct intake copies only the named files into that study's ignored private source directory and returns the new review run path. Each source version is identified by its bytes. Use this route only in an environment approved to hold those copies.

For a study with multiple reports, comparisons or endpoints, supply its versioned `--bundle`. Supply `--extraction PATH` to review mapped study facts, results and claims. The ledger distinguishes exact source text, proposed meanings and independently reviewed inputs. With a manuscript alone, the workflow indexes its text, checks explicitly labelled counts for discrepancies, and identifies questions that require more evidence. A check requiring an extraction, independent source review or a participant-level analysis remains open until that evidence is available. The estimator and clinical importance of an effect still require scientific judgment. [Evidence format](APPRAISAL_EVIDENCE.md) · [Routing](APPRAISAL_ROUTING.md)

Use `--module` or `--check` for a focused review. The default includes all applicable domains. A review can use an analysis output or a data definition without receiving participant-level data. Source permissions, including any journal restrictions, apply to the actual documents.

## Read the output

The run contains `reports/appraisal/review.md` and `processed/appraisal/revision_ledger.json`. Add `--html --pdf` to request Quarto formats. Each issue links to its ledger. Search for the displayed 16-character identifier to find its full ID, review disposition and resolution status. The ledger retains original observations, disagreement, source versions and locators, incomplete coverage, and the results of each module. A reported-value discrepancy can establish that two displayed values differ. The proposed population, labels and analysis scope may still need verification to identify which value the manuscript should use.

Optional module inputs belong in the study's private source directory. Use `appraisal-evidence` to obtain the ledger identity, then pass `--assessments PATH` with `schema_version` set to `appraisal_review_inputs_v1`, the exact `ledger_id`, and any applicable `design`, `fidelity` or `statistics` input object. Each module validates its own evidence and scope. An attestation identifies the person who reviewed the original source and its meaning.

## Follow a revision

```sh
uv run --offline --locked python scripts/medical_review.py appraisal-example
uv run --offline --locked python scripts/medical_review.py compare-revisions \
  --previous PREVIOUS_RUN --current CURRENT_RUN
```

The example prints three run paths. The first two use identical manuscript bytes. The abstract and the table give different denominators for participants with an observed 30-day outcome. The second review adds a plan and generated output. The third reviews a revised abstract. In all three, the reported count of 16 and the use of the arithmetic mean for the stated spending question have support. The manuscript gives no count of events treated outside the study hospital. The comparison records the earlier and current assessments and gives the exact locations added to or removed from each issue. The example does not generate human attestations.

The comparator matches each issue by its scoped check and subject. A changed assessment or disappearance of a claim leaves resolution open. To confirm a repair, pass `--decisions` with the two exact review IDs and a `decisions` array. Each decision supplies `previous_issue_id`, `current_issue_id`, `reviewer`, `rationale`, current `evidence_ids`, and `decision` (`same_issue` or `resolved`). Resolution requires a supported reassessment and new evidence from a revised version of an originally cited source. For a previously missing checklist item, cite the new passage in a revised source that the earlier review inspected for that same item. An uncertain correspondence can remain unverifiable until a reviewer supplies a mapping. Prior appraisals remain readable at their original run paths.

## Evaluation and rollback

Compare outputs at matched source access before examining what a protocol, SAP or output added. The frozen protocol defines the reference issues, clean controls, comparison tracks and proposed adoption criteria. This offline workflow carries no medical-performance qualification. Use the existing medical-review commands for previously archived packets, dispositions, numerical receipts and historical replay. [Reproduce the matched plan comparison](APPRAISAL_BENCHMARK_COMPARISON.md) · [Frozen benchmark](../config/medical_review/benchmark_v1/protocol.md) · [Legacy medical review](MEDICAL_REVIEW.md)

