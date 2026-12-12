# Matched comparison of manuscript review plans

Run the frozen development panel locally from the repository root with the locked Python environment installed.

```sh
uv run --locked --offline python scripts/compare_appraisal_benchmark.py
```

The command writes JSON to standard output. Each row identifies a synthetic case, its study family, its input track, and the exact source versions and hashes available to all three plans. The comparison recreates both legacy instruction sets and verifies their 40 digests against the PR #26 inventory frozen in ticket #28. The candidate receives the same available documents and evidence anchors as the legacy plans. Its plan ID binds the candidate commit, implementation hashes and case plans. The synthetic reference answers stay outside the planning workspace. [Frozen protocol and assessment instructions](../config/medical_review/benchmark_v1/protocol.md)

## What the plans ask

Ten cases in six study families each have a manuscript-only track and a full-bundle track. The table counts questions across those 20 case-track combinations. A question appearing in both tracks counts twice. Each check is assigned to its primary domain using the candidate's published crosswalk. Arms A and B share the legacy questions and differ in their surrounding reviewer instructions. [Rule catalogue](../config/medical_review/appraisal_rules_v1.json)

| Planned questions | A · strong single reviewer | B · legacy medical adaptation | C · candidate appraisal |
|---|---:|---:|---:|
| Data fidelity | 60 | 60 | 180 |
| Design and reporting | 140 | 140 | 200 |
| Statistical validity | 220 | 220 | 300 |
| Interpretation | 140 | 140 | 180 |

Selection includes questions whose applicability requires reading the sources. The frozen clinical-trial profile leaves allocation mechanism unknown. For example, in case `fm28-03`, the manuscript-only plan asks for a prespecification source. The full-bundle plan has a statistical analysis plan (SAP) and still requests evidence of when the decision occurred relative to outcome access. The JSON retains both types of evidence gap. The separately preserved upstream reviewer and the proposed specialist experiment are outside this three-arm comparison.

## What remains to be measured

The offline comparison made zero model calls. Its reviewer-call cost was zero. Review precision, recall, high-severity false alarms, critical misses, source fidelity, repair usefulness, synthesis loss and review latency require completed readings. Human verification and revision time require timed assessments. All these measures remain `null` in the JSON.

For blinded adjudication, count each distinct material allegation once within a study, track, repetition, arm and output stage. Divide supported allegations by all allegations with an assessable truth state for precision. Divide detected eligible reference issues by all eligible reference issues for recall. Retain unresolved allegations, each numerator and denominator, additional supported issues, original assessor disagreements, and the time spent verifying and revising each output. A zero denominator leaves the proportion unavailable. The frozen protocol specifies the independent assessors, evidence permitted for each track and treatment of incomplete attempts. A decision about adoption awaits an authorized held-out evaluation and prespecified thresholds. [Frozen benchmark protocol](../config/medical_review/benchmark_v1/protocol.md)
