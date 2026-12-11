# Statistical appraisal crosswalk, version 1

This is the source map for catalogue version 2. Each row names a manuscript question, the check responsible for it, and a case where the same observation is scientifically justified. Use the population, comparison, estimand, timing and intended use in the actual source. Several rows can inform one proposal. Completing a parent check does not attest to inspection of every example in this table.

The numbers follow the supplied *Statistical methods appraisal: Harrell's Author Checklist* (received 2026-12-06, SHA-256 `086e9b171843b7bafa1a41e7cdd3abc86d11c7bd73e2ef198353a8c8c828fc20`). **H** denotes Harrell's original post. **Discussion** identifies a forum reply. Named papers supply additional reasoning. **Audit** denotes a qualification or extension in the supplied appraisal. The wording and comparison cases below are repository adaptations. The priority ratings in Part IX and the reasoning sequence in Part XI are the audit author's synthesis. Neither supplies a validated score, a severity threshold or a study-level verdict. [H]

## Design, measurement and choice of analysis

| Item | Basis | Owning check | When to ask | Justified counterexample |
|---|---|---|---|---|
| 1 | [H], [Lenth], Audit | inference.sample_size | What clinically important or otherwise justified target underlies power or precision? Was a noisy pilot effect the only justification? | Prior data estimate control risk or variance. A design can use several plausible efficacy scenarios or a precision target. |
| 2 | [H], [Lenth] | inference.sample_size | If the target is standardized, what absolute change does it represent and whose variability supplies the denominator? | A cross-instrument contrast has a justified interpretation, or investigators give the effect and SD in original units. |
| 3a | [H], [Royston], Audit | inference.variable_representation | Did modeling a continuous outcome, exposure or confounder in bins impose a step function, lose precision or leave residual confounding? | A category defines an eligibility decision, disease prevalence or a clinically justified endpoint. Reporting bins can accompany a continuous fit. |
| 3b | [H], [Royston] | inference.variable_representation | Was a cutpoint selected by inspecting outcomes in the same data used for its estimate or interval? | A threshold specified before outcome access, or independently validated after selection, has different evidential support. |
| 4 | [H], [Rochon], Audit | inference.procedure_estimand | Did a normality test determine which final test and target were used? | Residual diagnostics accompany a prespecified mean comparison. A mention of Shapiro–Wilk alone establishes no switch or error rate. |
| 5 | [H], Audit | inference.procedure_estimand | What quantity is of interest, and how do skew, influence, ties or the sample size affect the procedure and its uncertainty? | An arithmetic mean targets expected spending. A rank correlation can target monotone association without a linear model. |
| 6 | [H], [Campbell], Audit | inference.procedure_estimand | For a sparse binary table, how do sampling, conditioning and discreteness bear on the claimed inference and estimated effect? | A conditional exact analysis can fit the inferential question. Its conservatism alone does not invalidate the result. |
| 7a | [H], [Assel], Audit | core.source_consistency | Do the summaries reveal scientifically important skew, spread, ties or a mass at zero? | A mean answers an aggregate resource-use question. A zero proportion and distribution of positive values can add relevant detail. |
| 7b | [H], [Assel], Audit | core.source_consistency | Are SD, SE, interval level and error bars identified so readers can distinguish dispersion from precision? | A clearly labeled SD describes variation among participants. |
| 7c | [H], Audit | inference.procedure_estimand | Is a two-sample Wilcoxon–Mann–Whitney result called a difference in medians or means? Examine the distributional assumptions, ties and the reported effect estimate. | A justified common-shape location shift supports a shift interpretation. A probabilistic index can describe pairwise ordering. |
| 7d | [H], [Discussion-NNT], Audit | inference.effects | Is NNT tied to arm-specific risks, population, time and uncertainty? Is net benefit misread as the probability of personal benefit? | With a specified horizon and risk difference, NNT can summarize a population contrast. An interval spanning zero complicates its reciprocal. |
| 8 | [H], [Greenland], Audit | inference.effects | Does each conclusion-driving estimate have uncertainty appropriate to its estimand, design and analysis? | A suitable credible interval or justified one-sided bound can address a stated question. Descriptive counts need no automatic interval. |
| 9 | [H], Audit | inference.procedure_estimand | Does a difference, ratio or percentage change match the scale? Consider small or zero baselines and mathematical coupling to baseline. | A log ratio of strictly positive measurements can represent proportional change. Absolute changes can be interpretable in original units. |
| 10 | [H], [Vickers-baseline], Audit | inference.procedure_estimand | In a parallel trial, how are baseline, follow-up, allocation and adjustment used in the between-arm contrast? | Randomized unadjusted change can estimate the target with lower precision. Baseline-adjusted change can yield the same treatment coefficient as adjusted follow-up. |
| 11a | [H], [Discussion-dependence], [Kass] | inference.dependence | Are repeated visits, serial outcomes, matched pairs or observations within a site treated as independent when calculating uncertainty? | Patient-level resampling, an appropriate covariance model or a single participant summary can preserve the relevant unit. |
| 11b | [H], [Discussion-dependence], Audit | trial.clustering | In a cluster-allocated trial, does inference account for the randomization unit? | An individual-level outcome model can use design-consistent cluster-level inference. The number of rows alone does not quantify information loss. |
| 12 | [H], [Greenland], Audit | inference.effects | Is nonsignificance used to claim no effect, equivalence, safety or a need for more participants? Inspect the interval against justified bounds. | A sufficiently precise interval can rule out a clinically important effect. A prespecified equivalence analysis can support equivalence. |

## Selection, missing observations and modeling

| Item | Basis | Owning check | When to ask | Justified counterexample |
|---|---|---|---|---|
| 13a | [H], [Wicherts] | inference.multiplicity | Were participants, treatments or subgroups omitted after results were available? | A prespecified eligibility rule or pairwise contrast explains the subset. |
| 13b | [H], [Wicherts] | trial.prespecification | Across dated trial versions, did endpoint, status, arm or follow-up window change? Which decisions preceded outcome access? | A documented prospective amendment can explain a change. A missing historical SAP leaves the chronology unresolved. |
| 13c | [H], [Wicherts], Audit | inference.multiplicity | Did selection among predictors, thresholds, model specifications, transformations or censoring rules affect the reported finding and uncertainty? | Transparently labeled exploratory work reports the search and can test its result independently. A discrepancy alone does not establish intent. |
| 14a | [H], [Sterne], Audit | outcomes.missingness | For complete cases, which records and variables are missing and under what assumptions does the analysis estimate the target? | Complete cases can give a valid conditional estimate under suitable missingness and model assumptions. |
| 14b | [H], [Sterne] | outcomes.missingness | Are amounts, reasons, denominators and patterns described by variable, group and time? How much observation was intended? | Planned subsampling changes the eligible denominator. An inaccessible supplement leaves the handling unknown. |
| 14c | [H], Audit | outcomes.missingness | Does a missing category or indicator distort a covariate-adjusted causal contrast? | Whether a lab was ordered can itself be an available, informative predictor at deployment. |
| 14d | [H], [Sterne], Audit | outcomes.missingness | Does carrying forward a last observation require an implausible trajectory or treat an imputed response as certain? | A protocol may define the last measured response as its endpoint. A measurement after death may have no scientific definition. |
| 14e | [H], [Sterne], Audit | outcomes.missingness | Are imputation assumptions, predictors, uncertainty and sensitivity analyses appropriate for the missingness mechanism? | Imputation and complete-case approaches can serve different targets. A fixed percentage missing does not select a valid method. |
| 15a | [H], [Discussion-NNT], [Cook], Audit | inference.multiplicity | Which set of confirmatory hypotheses can independently trigger success? Was an ordered sequence, stopping rule or interim boundary followed? | Valid fixed-sequence gatekeeping can use the full alpha at each permitted step. A published order alone does not implement the rule. |
| 15b | [H], [Cook], Audit | inference.multiplicity | Does the claim concern any success, all co-primary endpoints, discovery, simultaneous coverage or descriptive estimates? | Requiring all co-primary endpoints to succeed can control the joint decision error without dividing alpha. Pointwise intervals can serve separate descriptive targets. |
| 16 | [H], [Royston], Audit | inference.variable_representation | Is linearity on the chosen scale consequential over the supported range? | A prespecified linear approximation can be adequate locally. A small sample may give little support for fitting a more flexible curve. |
| 17 | [H], Audit | inference.variable_representation | What restrictions do change-only models, ratios, proportional hazards, omitted interactions or composite definitions impose on the claim? | A validated, clinically meaningful change can be the target. Suggest a more complex specification only when a plausible departure matters. |
| 18a | [H], [Heinze], Audit | inference.variable_representation | Was stepwise or univariable screening used to choose terms, followed by inference as though the model were fixed? | Outcome-blinded dimensionality reduction or a prespecified model can avoid that particular selection step. Penalization alone does not validate post-selection intervals. |
| 18b | [H], [Heinze], Audit | observational.confounding | Did P values determine which variables were needed to identify a causal contrast? | A variable can be needed for identification despite weak statistical evidence of association in the sample. Prediction is a different aim. |
| 19 | [H], [Heinze], Audit | inference.multiplicity | If all displayed coefficients are significant, what do the candidate specification, selection account and complete results establish? | Strong prespecified predictors can all be significant. The table alone cannot identify a selection mechanism. |
| 20a | [H], [Riley], Audit | prediction.validation | Compare candidate parameters, including discarded terms and tuning, with effective outcome information and claimed precision. | A context-specific development rationale can be adequate even when a crude events-per-variable heuristic suggests otherwise. Large samples still need evidence for claimed performance. |
| 20b | [H], [Riley], Audit | prediction.leakage | Within each resample or split, were imputation, transformations, feature selection and tuning learned using training data? | A preprocessing rule fixed in an independent population can be applied unchanged. |
| 20c | [H], Audit | prediction.validation | Does apparent, internal, temporal or external validation support the stated use and population? | A development study can make bounded internal-performance claims. Explanatory coefficient estimation has a different target. |
| 21a | [H], [Van-Calster], Audit | prediction.performance | For absolute probabilities, is calibration assessed across the supported risk range and horizon with enough observations, accounting for censoring when needed? | Grouped summaries can supplement a calibration curve. Sparse tails warrant uncertainty. A ranking-only aim can use discrimination. |
| 21b | [Van-Calster], [ROC], Audit | prediction.performance | Could a recalibration alter absolute probabilities despite identical AUROC? | A strictly increasing transformation preserves order and AUROC at fixed event orientation. A strictly decreasing transformation reverses the order. |
| 22a | [H], [Van-Calster], Audit | prediction.performance | Does classification accuracy at one threshold or AUROC alone stand in for probability accuracy, incremental performance or clinical utility? | A proper score such as the Brier or log score evaluates probability predictions. A decision analysis can evaluate specified trade-offs. |
| 22b | [H], Audit | diagnosis.sampling | Is an operating threshold part of the actual diagnostic or fixed-resource decision? | Sensitivity and specificity can be appropriate for a fixed diagnostic threshold. The question differs from estimating an individual's probability. |

## Interpretation, presentation and extensions

| Item | Basis | Owning check | When to ask | Justified counterexample |
|---|---|---|---|---|
| 23a | [H], Audit | inference.effects | Is a conditional OR interpreted as a marginal risk ratio or risk reduction? | Separately standardized risks at the stated horizon can justify a marginal risk contrast. |
| 23b | [H], Audit | inference.effects | Is a hazard ratio, rate or percentage interpreted as a cumulative risk at a particular time? | A horizon-specific risk difference estimated from survival or cumulative incidence can support that risk statement. |
| 23c | [H], Audit | core.statistical_interpretation | Are multiple outcomes confused with multiple predictors, or conditional association with independent causal effect or predictive improvement? | A plainly defined multivariable association may be exactly what was estimated. Only consequential wording merits a substantive concern. |
| 23d | Audit | core.statistical_interpretation | Does observed improvement define individual causal response? | A prespecified observed response criterion can define an endpoint without establishing which individuals benefited from treatment. |
| 23e | Audit | harms.interpretation | Are recorded adverse events described as attributable to treatment without an appropriate comparison? | Reporting all events or presenting justified comparative harms estimates can address the intended question. |
| 24a | [H], [Weissgerber], Audit | core.source_consistency | Does an aggregate display conceal skew, pairing, small-sample variability, trajectories or uncertainty relevant to the claim? | Privacy-preserving distributional summaries or paired changes can be sufficient. Choice of bars, dots or lines alone establishes little. |
| 24b | [H], [Vickers-figures], Audit | core.source_consistency | Are groups, panels, scales, error bars and continuous patterns readable and comparable? | A labeled aggregate plot can answer the displayed question without displaying every participant. |
| 24c | Audit §24D | inference.subgroups | Does a forest plot invite or support a subgroup-difference claim based solely on which intervals cross the null? | A claim using an appropriate interaction contrast or a purely descriptive subgroup display is a different case. |
| 25 | [H], [Assel], [Vickers-figures], Audit | core.source_consistency | Can the reader identify eligible, observed and analyzed denominators, definitions, missingness, units, population, comparator, direction, time, statistic, interval and adjustment from table and notes? | A clear shared footnote can define several rows. Prose can highlight a key estimate without reproducing the full table. |
| 26 | Audit extension, [Van-Smeden] | core.claim_evidence | Does the objective concern description, diagnosis, explanation, prediction, intervention or decision? Is that objective identified and estimated? | ICU admission can predict mortality without the authors claiming that intervening on admission changes mortality. |
| 27 | Audit extension, [Van-Smeden] | core.claim_evidence | Is improvement after enrollment during an extreme episode attributed to treatment or placebo? | A descriptive before-after trajectory or an appropriate concurrent between-group contrast avoids that uncontrolled causal attribution. |
| 28a | Audit extension, [Van-Smeden] | core.statistical_interpretation | Could measurement error alter the contrast, including through differential error or error in a confounder? | A validation study can support a particular error model. State bias direction only if the mechanism supports it. |
| 28b | Audit extension, [Van-Smeden] | rwd.phenotype | Does the measured phenotype or the process selecting who is tested represent the target in this population and period? | Setting-specific validation and sensitivity analysis can support the measurement claim. Missing codes may represent incomplete capture. |
| 29a | Audit extension, [Van-Smeden] | observational.confounding | Does the adjustment set identify this contrast, including timing, confounding by indication, and the role of mediators or unmeasured causes? | For an explicitly identified direct effect, adjusting for a mediator can be appropriate. |
| 29b | Audit extension, [Van-Smeden] | observational.selection | Does conditioning on testing, follow-up or another shared consequence induce selection for this contrast? | Eligibility can legitimately define the target population. A causal argument connects conditioning to the result. |
| 30 | Audit extension, [Van-Smeden], [Westreich] | observational.confounding | Are coefficients of adjustment variables interpreted as separately identified causal exposures (the Table 2 fallacy)? | Showing the full model for transparency with clearly labeled conditional associations can be appropriate. |
| 31 | Audit extension, [Brembs] | Reader guidance. Journal prestige is a property of the outlet. | If reputation is offered as a reason to trust or discount a result, return to the actual source evidence. | The same well-documented comparison deserves the same appraisal in two different journals. |

## Journal recommendations

These rows follow the twelve journal recommendations in Harrell's original order. The manuscript questions and exceptions are adaptations from Part VII of the audit.

| Item | Basis | Owning check | When to ask | Justified counterexample |
|---|---|---|---|---|
| J1 | [H], [Assel], Audit | core.reporting | Can the reader reconstruct the material design, method, parameters and rationale? | A sufficiently detailed accessible SAP or supplement can provide the specification. |
| J2 | [H], Audit | core.reporting | Identify software, version, package and relevant options where differences could affect estimation or design calculations. | An unambiguous fully stated analytic calculation can be reproduced independently of software. |
| J3 | [H], Audit | core.reporting | What data, code or controlled route is available to verify a material analysis? | A protected-data enclave with a documented access route can support reproducibility. Public release of individual records is unnecessary. |
| J4 | [H], Audit | Editorial policy. The journal controls statistical peer review. | Reviewers can seek statistical expertise for a consequential unresolved question. | Absence of a named journal statistician in the paper says nothing about the analysis. |
| J5 | [H], [Greenland], Audit | core.reporting | Is a rounded or threshold-only P value adequate for the interpretation and test in question? | A bound for an extremely small P value can be informative. A descriptive analysis may need no P value. |
| J6 | [H], [Lenth], Audit | inference.sample_size | Are the target, nuisance inputs, test or precision rule, allocation and attrition assumptions sufficient to reproduce the calculation? | A fixed database can justify the available information and relevant precision without a power calculation. |
| J7 | [H], Audit | inference.effects | Is a percentage change relative or absolute, and which denominator or reference risk is used? | Giving both arm-specific risks and the absolute percentage-point difference resolves the interpretation. |
| J8 | [H], Audit | core.reporting | Can the reader actually access and interpret the methods needed for the claim? Typography is an editorial choice. | Legible methods in an accessible supplement can supply the needed evidence. |
| J9 | [H], [Assel], Audit | inference.effects | Is there a justified measure of uncertainty for each main estimate supporting a conclusion? | A prespecified interval at another level or a suitable Bayesian interval can be appropriate. |
| J10 | [H], [Assel], Audit | core.reporting | Can each consequential test or interval be linked to its result, contrast and analysis population? | A shared table footnote suffices if the mapping is unambiguous. |
| J11 | [H], [Assel], Audit | core.reporting | Are statistical method names consistent enough to identify the analysis? | A new method can be fully defined by its algorithm and estimand. |
| J12 | [H], Audit | core.reporting | Are analytical responsibility and sponsor involvement described where relevant to transparency? | Sponsor analysis with documented roles and verifiable methods does not establish distortion. |

## Priority ratings in the supplied audit

Part IX rates the potential importance of particular observations. These judgments belong to the audit author. For example, a confirmed selection mechanism and the appearance of a coefficient table receive different ratings. Reviewers determine the consequence and disposition from the evidence for each claim.

| Audit rating | Observations rated in Part IX |
|---|---|
| Very high | Undisclosed selection after observing outcomes (13), significance-based confounder selection (18b), a causal attribution vulnerable to regression to the mean (27), confounding or collider errors (29). |
| High | An inappropriate design target (1), dichotomization and outcome-optimized cutpoints (3), a misinterpreted rank test (7c), missing uncertainty (8), ignored dependence (11), a null claim from nonsignificance (12), unjustified complete cases or last observation carried forward (14), unaddressed confirmatory multiplicity (15), consequential model-shape errors (16–17), unsupported prediction or absolute-risk claims (20–22), effect-scale errors (23), unclear denominators or definitions (25), and causal interpretations of secondary coefficients (30). |
| Moderate | Generic standardized targets (2), normality-driven test switching (4), inadequate descriptive summaries (7a–b), poorly justified percentage change (9), and obscured data in graphics (24). |
| Low to moderate | Unadjusted change scores in a randomized trial (10) and a table showing only significant coefficients (19). |
| Low | Fisher's exact test (6) and reporting NNT (7d). |
| Variable | Parametric inference with skewed observations (5). |

## Source key

H refers to Harrell's original post. In the discussion, pmbrown raised journal NNT requirements and pointed to Cook and Farewell on multiplicity. bweaver raised dependence among related observations, and Harrell pointed back to his serial-data section. Topics 26–31 come from the audit's reading of the linked literature. An audit-only label identifies the supplied section as the source of the adaptation. The review packet contains the scoped questions. The study bundle supplies the evidence for findings. [Discussion-NNT] · [Discussion-dependence]

[H]: https://discourse.datamethods.org/t/author-checklist/3407/1
[Discussion-NNT]: https://discourse.datamethods.org/t/author-checklist/3407/2
[Discussion-dependence]: https://discourse.datamethods.org/t/author-checklist/3407/4
[Lenth]: https://doi.org/10.1198/000313001317098149
[Royston]: https://doi.org/10.1002/sim.2331
[Rochon]: https://doi.org/10.1186/1471-2288-12-81
[Campbell]: https://www.iancampbell.co.uk/twobytwo.htm
[Assel]: https://doi.org/10.1016/j.eururo.2018.12.014
[Greenland]: https://doi.org/10.1007/s10654-016-0149-3
[Vickers-baseline]: https://doi.org/10.1136/bmj.323.7321.1123
[Kass]: https://doi.org/10.1371/journal.pcbi.1004961
[Wicherts]: https://doi.org/10.3389/fpsyg.2016.01832
[Sterne]: https://doi.org/10.1136/bmj.b2393
[Cook]: https://doi.org/10.2307/2983471
[Heinze]: https://doi.org/10.1002/bimj.201700067
[Riley]: https://doi.org/10.1136/bmj.m441
[Van-Calster]: https://doi.org/10.1186/s12916-019-1466-7
[ROC]: https://doi.org/10.1007/s10994-021-06114-3
[Vickers-figures]: https://doi.org/10.1097/JU.0000000000001096
[Weissgerber]: https://doi.org/10.1371/journal.pbio.1002128
[Van-Smeden]: https://doi.org/10.22454/PRiMER.2022.511416
[Westreich]: https://doi.org/10.1093/aje/kws412
[Brembs]: https://doi.org/10.3389/fnhum.2018.00037
