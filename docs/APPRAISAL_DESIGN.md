# Design and reporting appraisal

The design domain reads the local bundle, routing plan and proposed evidence ledger. It produces a study synopsis, planned and observed definitions for each endpoint and analysis, and a separate reporting checklist. All findings require review against the original sources. It produces neither a regulatory or journal compliance judgment nor an official RoB 2 determination.

## Offline use

Build the bundle and extraction described in the evidence guide. Use the same study, comparison and endpoint IDs in the optional assessment JSON. The command prints private JSON to the terminal and makes no provider requests.

```sh
PYTHONPATH=src uv run --offline --locked python -m research_project.medical_review.appraisal_design \
  --bundle data/private/medical_reviews/STUDY/bundle.json \
  --extraction data/private/medical_reviews/STUDY/extraction.json \
  --assessment data/private/medical_reviews/STUDY/design-assessment.json
```

Omit `--assessment` for the initial synopsis, source comparisons and applicable checklist. An empty row means that the item still needs inspection. Omit `--extraction` to inspect reporting requirements with no proposed study mappings. Scripts that already hold a freshly built ledger can call `assess_loaded_design` in the same process. For a retained ledger, `assess_design` rechecks the underlying source bytes.

For a synthetic example, run the following two cases from the checkout root. The first places a prospectively adopted amendment and a competing registry version against the same manuscript. The second checks that reporting the assignment method leaves its predictability visible.

```sh
uv run --offline --locked pytest -q tests/medical_review/test_appraisal_design.py \
  -k 'prospective_change or documented_assignment'
```

## Sources and rights

The two approved reporting packs use the publisher's JATS articles distributed through Europe PMC. Table 1 in each article supplies the official item identifiers and descriptions. Item locators use the original table-body row, including section rows. The loader joins text nodes and normalizes whitespace. The retained original XML preserves the published markup. The registry records each source URL, retrieval date, approval, edition, superseded edition, hash and license. [Source registry](../config/medical_review/guidance_2025/registry.json).

| Edition and scope | Attribution |
|---|---|
| CONSORT 2025, completed randomized trial reports. Supersedes CONSORT 2010. | Hopewell S, Chan AW, Collins GS, et al. *CONSORT 2025 statement: updated guideline for reporting randomised trials*. BMJ 2025;389:e081123. [Publisher's article and CC BY 4.0 notice](https://www.bmj.com/content/389/bmj-2024-081123.full). |
| SPIRIT 2025, randomized trial protocols. Supersedes SPIRIT 2013. | Chan AW, Boutron I, Hopewell S, et al. *SPIRIT 2025 statement: updated guideline for protocols of randomised trials*. BMJ 2025;389:e081477. [Publisher's article and CC BY 4.0 notice](https://www.bmj.com/content/389/bmj-2024-081477.full). |

Keep the attribution and [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/) with any reuse. Repository-authored source mappings, methodological signals and repairs are separate from the official wording. CONSORT Harms, ICH E9(R1), pragmatic, cluster, noninferiority/equivalence and TIDieR packs remain unavailable pending separate source review. The earlier medical-review registry and historical packets retain their original status.

## Source inspection and scope

`reporting` entries specify the study, comparison, endpoint, pack, official item ID, proposed status, evidence IDs, inspected source-version IDs and rationale. Reported, partial and inapplicable assessments require cited passages. Inspect all relevant accessible report versions before marking an item `not_found`. Missing, unreadable or uninspected material leaves an absence claim unverifiable. The output gives a repair location and separate source coverage for each item. A documented omission supports a reporting concern. It cannot establish flawed conduct. Supply known publication dates by report ID in `publication_dates` as ISO dates. An edition published after the report is used only for suggestions. Unknown dates remain explicit.

```json
{
  "reporting": [{
    "study_id": "study", "comparison_id": "trial", "endpoint_id": "primary",
    "pack": "consort_2025", "item_id": "17a", "status": "partial",
    "inspected_source_version_ids": ["EXACT_MANUSCRIPT_VERSION"],
    "evidence_ids": ["EXACT_ASSIGNMENT_PASSAGE"],
    "rationale": "The method is stated. The report does not identify the person who generated the sequence."
  }]
}
```

Operator-entered `signals` bind the same scope and a source-specific rationale to exact evidence IDs. Supported signals cover predictable assignment, selection after assignment, crossover or contamination, implementation fidelity and differential follow-up. A verbatim assignment mapping naming alternation or number parity also raises a proposed predictability concern. The domain records plausible alternatives, including pragmatic variation and treatment switching consistent with a treatment-policy estimand. Interpreting recruitment timing, concealment and treatment receipt requires source review. Missing passages alone never trigger a design defect.

## Reconciling a change

The chronology lists each source version, role, date precision, locator, literal source text and proposed mapped value. Protocols, SAPs, amendments and registry records describe planned choices. Manuscripts, supplements and analysis outputs can describe actual conduct. Historical versions remain visible. Endpoint, comparison and analysis IDs delimit comparisons. Differences in wording are candidates for review. Multiple competing current registry values remain unresolved. At protocol or SAP stage, absence of observed results is expected.

Use `change_events` to propose separately sourced readings of scientific adoption, timing relative to outcome access, ethics approval and disclosure. Each entry has the same scope plus `field`, optional `analysis_id`, the exact `plan_source_version_id`, `dimension`, `status` and `evidence_ids`. To identify a prospective amendment, the linked current plan must supersede the prior version, agree with the final mapped value, and have passages supporting both scientific adoption and adoption before outcome access. A document date alone cannot establish either. Unreported ethics approval and disclosure remain unknown. The native chronology distinguishes matching literal mapped values from semantic verification. The synopsis indexes the five estimand attributes separately from estimation and variance choices.
