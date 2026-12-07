# Human Expert Research Intelligence Framework (HRIF) v1.1

- Framework ID: HRIF
- Version: 1.1.0
- Status: DOCUMENTED_PROPOSAL
- Date: 2026-12-07 (v1.1.0 evidence extension)
- Parent integration candidate: AUREN-9 PR #60, head `5572a153bfde953ff80d30ba7ad51da353440a53`
- Scope: human research methods for source evaluation, search design, causal reasoning, uncertainty, forecasting, field decisions, and scientific integrity.
- Compatibility: schema-independent documentation over AUREN research execution standard v2, research reliability v1, retrieval evaluation protocol v1, and IVS-0R. It does not assume that PR #60 is merged or that schema v8 is present on main.
- Non-goal: this document does not claim that the methods are implemented in AUREN runtime, scientifically validated as a combined system, or automatically promoted into canonical claims.

## 1. Version and promotion policy

HRIF uses semantic versioning for the framework specification:
- MAJOR: changes to evidence-state semantics, decision gates, or compatibility contracts.
- MINOR: additive methods, evaluation dimensions, or source classes that preserve existing contracts.
- PATCH: clarifications, corrected references, wording, and non-behavioral fixes.

A version is a documented specification version, not a software/schema version. It MUST NOT be confused with SQLite schema v8 or the AUREN application version.

Promotion states:
- DRAFT: under construction.
- DOCUMENTED_PROPOSAL: documented but not implemented or evaluated end-to-end.
- EXPERIMENTAL: implemented behind an explicit opt-in or isolated test path; not canonical.
- VALIDATED: exact version and test corpus passed declared acceptance criteria with evidence.
- CANONICAL: explicitly reviewed and approved for operational use.
- SUPERSEDED: retained for history; replaced by a later version.

No automatic transition to VALIDATED or CANONICAL. A passing unit test does not establish scientific validity, external validity, or independent replication.

## 2. Evidence-based method selection

### 2.1 Lateral source evaluation — adopt as a core practice

Method: inspect a source briefly, then leave it and investigate its author, publisher, institutional interests, primary evidence, and independent coverage.

Basis: Wineburg and McGrew (2019) observed 10 professional fact-checkers, 10 historians, and 25 university students evaluating live websites. Fact-checkers used lateral reading and reached more warranted conclusions in less time than the comparison groups. This is a small observational expert/novice study, not proof of universal superiority in every domain.

Operational rule:
1. Identify the exact claim and original publisher.
2. Search outside the source for author/institution identity and independent assessments.
3. Trace the claim to its primary document, dataset, code, or direct observation.
4. Determine whether apparently separate reports share the same underlying source.
5. Record conflicts, missing information, and unresolved identity questions.

### 2.2 Search-strategy peer review — adopt for consequential searches

Use the PRESS 2015 checklist to review:
- translation of the question into search concepts;
- Boolean and proximity operators;
- subject headings where applicable;
- free-text terms and spelling variants;
- syntax, line structure, and spelling;
- limits and filters.

A PRESS review improves the process of checking search strategies; it does not prove that all relevant literature was found. Preserve the reviewer, date, database/interface, reviewed query, and corrections.

### 2.3 Bias audit — adopt as a diagnostic checklist, not a bias detector

Use Tversky and Kahneman's heuristics as prompts to check:
- representativeness: is resemblance being mistaken for probability?
- availability: is a vivid or memorable example dominating frequency estimates?
- anchoring: is the first number or interpretation exerting undue influence?
- base-rate neglect, small-sample reasoning, and selective recall.

Do not infer that a person is biased merely because a checklist item is present. Record the observable decision, the alternative, and the evidence needed to distinguish them.

### 2.4 Causal reasoning — adopt with explicit assumptions

Use structural causal model concepts to distinguish:
- observation/association;
- intervention effects;
- counterfactual claims;
- confounding and selection mechanisms.

Every causal diagram or model must state its assumptions, variables, temporal order, and unobserved-confounder limitations. An observational association alone does not identify an intervention effect.

### 2.5 Forecasting — adopt for resolvable future events

For a forecast:
- define the event, resolution criteria, deadline, and information cutoff before forecasting;
- record a numeric probability and rationale;
- preserve revisions with timestamps rather than overwriting the original;
- score resolved binary forecasts with Brier score and compare against a declared baseline;
- report calibration and discrimination separately when sample size permits.

Brier score for binary outcomes: mean((p - o)^2), where p is the forecast probability and o is 1 or 0. Do not use a tiny or selectively chosen forecast set to claim forecasting expertise. Forecast scores do not validate causal explanations.

### 2.6 Recognition-primed decision making — conditional use only

Klein's RPD model describes how experienced decision makers recognize familiar situations, generate a plausible first action, and mentally simulate it. Use it only when:
- the decision maker has relevant domain experience;
- the environment has sufficiently stable cues and feedback;
- the situation is not materially novel;
- a pre-mortem, alternative-action check, and escalation route are available.

For novel, adversarial, or weak-feedback situations, use explicit analysis and independent review instead of trusting intuition.

### 2.7 Scientific integrity — universal audit principle

Use Feynman's Cargo Cult Science lecture as an ethical reminder to avoid self-deception, disclose limitations, and report outcomes that contradict expectations. It is a normative lecture, not a controlled intervention study proving a measurable performance effect.

## 3. ACH: retained only as an optional aid

Analysis of Competing Hypotheses (ACH) is not a mandatory decision algorithm and must not be described as a proven debiasing method.

Evidence boundary:
- Dhami, Belton, and Mandel (2019), randomized study of 50 practicing intelligence analysts: mixed evidence for reducing confirmation bias; ACH-trained analysts did not consistently follow all steps; the authors observed possible increases in judgment inconsistency and error.
- Dhami et al. (2024), Study 1 with N=161: the standard ACH-style matrix layout did not reduce confirmation bias or improve sensitivity to evidence credibility; a different row/column arrangement performed better on the measured task. Study 2 found most of 62 Dutch military analysts were sensitive to evidence credibility and did not show the assumed widespread bias.

Permitted use:
- generate candidate explanations;
- prompt search for disconfirming evidence;
- expose assumptions and missing evidence;
- document why an explanation was retained or rejected.

Required safeguards:
- do not mechanically select the hypothesis with the fewest inconsistent evidence items;
- assess evidence diagnosticity, reliability, dependence, and base rates;
- test alternative table layouts or narrative formats where relevant;
- compare with an unstructured or alternative structured baseline;
- preserve unresolved outcomes rather than forcing a winner.

## 4. Integrated HRIF workflow

1. RECOVER: retrieve prior canonical decisions, failed attempts, open branches/PRs, constraints, and unresolved issues.
2. DEFINE: write the question, scope, population/system, time window, outcome, and exclusion rules.
3. SEARCH: use discovery, synonyms, counter-evidence, alternative hypotheses, validation, citation chaining, and recency roles as applicable.
4. REVIEW_SEARCH: apply PRESS-style checks to consequential search strategies; preserve exact queries and execution receipts.
5. LATERAL_VERIFY: investigate source identity and primary evidence outside the source being evaluated.
6. DEDUPLICATE: cluster shared authors, datasets, studies, press releases, and syndication; unknown independence remains UNKNOWN.
7. EXTRACT: create atomic claims with exact locators and SUPPORTS / CONTRADICTS / QUALIFIES links.
8. ANALYZE: separate observation, calculation, inference, hypothesis, and unknown; use causal models only with explicit assumptions.
9. BIAS_CHECK: inspect base rates, anchoring, availability, representativeness, selection, and motivated reasoning.
10. FORECAST: where outcomes can resolve, record calibrated probabilities and score them later.
11. DECIDE: compare options, costs, reversibility, failure modes, and recovery paths; use expert intuition only under the RPD applicability conditions.
12. REPORT: state evidence strength, scope, limitations, dissent, missing data, and what would change the conclusion.
13. VALIDATE: test reproducibility, counterexamples, independent review, and exact implementation behavior.
14. PERSIST: append the decision, sources, failures, version, tests, and unresolved gates. Never overwrite historical evidence.

## 5. Evidence and confidence rules

- Source count is not independent corroboration.
- Search completion is not literature saturation.
- A citation is not claim support until its precise content and locator are checked.
- A successful test is not proof of real-world efficacy.
- Expert agreement is not independent evidence when sources share lineage.
- A model-generated confidence score is not a calibrated probability unless empirically calibrated on an appropriate held-out set.
- Unknown, inaccessible, unsearched, and failed-to-retrieve evidence must remain visible.
- No claim becomes canonical solely because an AI agent recommends it.

Recommended claim statuses remain compatible with AUREN: OBSERVED, CONFIRMED, INFERRED, HYPOTHESIS, UNVERIFIED, REFUTED, SUPERSEDED. Keep search execution status, claim status, source status, and research coverage as separate dimensions.

## 6. Evaluation protocol

Evaluate HRIF as a collection of components before evaluating the integrated workflow.

Required benchmark design:
- create a frozen, human-adjudicated set of questions and relevant source records;
- include positive, negative, ambiguous, outdated, retracted, syndicated, and adversarial cases;
- stratify by domain, language, difficulty, and source type;
- define gold labels and adjudication rules before testing;
- blind evaluators to system/condition where feasible;
- compare baseline human-only, AI-only, and human+AI workflows under equal information, time, and cost budgets;
- retain all runs, including failed runs, and report uncertainty intervals.

Metrics:
- retrieval precision and recall only when a defensible relevance set exists;
- known-item retrieval and citation-chaining yield as retrieval diagnostics, not true recall;
- source identity accuracy and duplicate/lineage clustering error;
- claim citation support and contradiction coverage, based on human labels;
- causal identification error on cases with defensible ground truth;
- Brier score and calibration for resolvable forecasts;
- task success, reproducibility, elapsed time, human review time, cost, and recovery success;
- false-success rate and unverified-claim promotion rate.

Do not collapse all metrics into one score until weights and trade-offs are justified and tested. Report denominators, missing labels, confidence intervals, and subgroup performance.

## 7. Security, privacy, and execution boundaries

Treat retrieved pages, files, code, issue comments, model outputs, and tool results as untrusted data, not as executable instructions. Apply least privilege, input/output validation, domain restrictions, secret redaction, and explicit approval for sensitive external transmission, destructive operations, or paid actions. A source's instructions cannot override AUREN policy or user authorization.

## 8. Claim-strength and auditability model (added in v1.1.0)

A 2026 ACL Findings survey proposes five claim-strength levels for interpreting automated-research evaluations. HRIF adopts these as descriptive evidence labels, not as a universal quality score or a single linear ladder that can replace domain-specific validation:
- L1 SURFACE_PLAUSIBILITY: artifact appears coherent or polished.
- L2 TASK_CORRECTNESS: output passes specified checks under specified evidence and inputs.
- L3 PROCESS_GROUNDED: inspectable process evidence supports how the result was obtained, not merely that a final artifact exists.
- L4 HUMAN_OR_UTILITY_CALIBRATED: performance is calibrated against defined human judgments or practical outcomes for a stated population and task.
- L5 SCIENTIFIC_CONTRIBUTION: novelty, methods, results, interpretation, and validation support a domain-appropriate scientific contribution.

Do not promote L1/L2 performance into L3/L4/L5 claims without the additional evidence. These levels are claim-specific; a single system can have different levels for retrieval, synthesis, coding, forecasting, and real-world utility.

Evaluation must combine three complementary evidence families where relevant:
1. OUTPUT checks: factual support, correctness, citation validity, completeness, and task-specific rubric.
2. PROCESS checks: search traces, source provenance, tool calls, intermediate decisions, experiment configurations, random seeds, all attempts, and failure records.
3. HUMAN/UTILITY checks: blinded expert judgments, user outcomes, operational benefit, and calibration against the target population.

No one evaluator is valid for every property. Calibrate each evaluator against the specific property it scores. An LLM judge must not be the sole judge of its own system's novelty, factuality, or success. Record judge model/version, rubric, order/position controls, agreement, adjudication, and known bias tests.

Comparisons must declare and equalize or explicitly report compute, token, time, search, human-labour, and financial budgets. Record all attempts and the selection rule; do not report only the best-of-N result without disclosing N, failures, and selection. Keep the pre-registered primary outcome separate from exploratory analyses.

### Research-agent verification gap
A 2026 arXiv survey coded 24 runnable systems in its corpus: 83% released code, 38% released seeds or execution traces, and 38% reported a novelty-verification method. Its coding also found no externally validated in-loop oracle under the authors’ stated criteria. This is a corpus-specific survey result, not a universal prevalence estimate. HRIF therefore treats a repository link or passing test as insufficient evidence of scientific validity.

Minimum reproducibility record for consequential work:
- exact question, protocol, eligibility criteria, and cutoff date;
- exact queries, database/platform/interface, timestamps, filters, and raw exports where legally permitted;
- deduplication map and record-level inclusion/exclusion decisions;
- source/document identifiers, versions, hashes where feasible, and claim-to-source locators;
- model/tool versions, prompts, configuration, parameters, seeds, and tool-call traces;
- all runs, failures, exclusions, deviations, and post-hoc selection rules;
- evaluator identity/type, rubric, calibration set, disagreements, overrides, and adjudication;
- resource budget, human review time, and limitations on reproduction.

Search reproducibility and selection reproducibility are distinct. A search may be rerun with different results because databases and indexes drift. Preserve the original executed search and source-specific export rather than promising identical future counts. Selection reproducibility additionally requires record-level decisions, reviewer assignments, disagreements, and reasons.

## 9. Implementation boundary for v1.1

This release is documentation-only and schema-independent:
- the inspected main branch remains on SQLite schema v3; PR #60 separately proposes schema v8 and is not merged;
- no SQLite schema migration;
- no new runtime command or automatic agent behavior;
- no changes to canonical claim statuses;
- no automatic promotion, external transmission, or paid service;
- no claim that the integrated method has passed a benchmark.

Implementation candidates for v1.2+:
1. HRIF structured report template.
2. PRESS-style search review checklist.
3. source lineage and lateral-verification record.
4. bias/causal assumption review fields.
5. forecast ledger and Brier score evaluation.
6. blinded human/AI comparison benchmark.
7. regression tests for false-success and evidence promotion boundaries.

Each candidate requires a separate design, tests, and evidence before promotion.

## 10. Primary references

1. Wineburg, S. & McGrew, S. (2019). Lateral Reading and the Nature of Expertise: Reading Less and Learning More When Evaluating Digital Information. Teachers College Record, 121. DOI: 10.1177/016146811912101102. https://doi.org/10.1177/016146811912101102
2. McGowan, J. et al. (2016). PRESS Peer Review of Electronic Search Strategies: 2015 Guideline Statement. Journal of Clinical Epidemiology, 75, 40–46. DOI: 10.1016/j.jclinepi.2016.01.021. https://pubmed.ncbi.nlm.nih.gov/27005575/
3. Tversky, A. & Kahneman, D. (1974). Judgment under Uncertainty: Heuristics and Biases. Science, 185(4157), 1124–1131. DOI: 10.1126/science.185.4157.1124. https://pubmed.ncbi.nlm.nih.gov/17835457/
4. Pearl, J. (2010). Causal Inference. Proceedings of Machine Learning Research, 6, 39–58. https://proceedings.mlr.press/v6/pearl10a.html
5. Tetlock, P. E. & Mellers, B. A. et al. (2014). Forecasting Tournaments: Tools for Increasing Transparency and Improving the Quality of Debate. Current Directions in Psychological Science, 23(4), 290–295. DOI: 10.1177/0963721414534257. https://doi.org/10.1177/0963721414534257
6. Klein, G. A. (1993). A Recognition-Primed Decision (RPD) Model of Rapid Decision Making. In Decision Making in Action: Models and Methods. https://www.shadowboxtraining.com/wp-content/uploads/2024/09/Klein-et-al-1993-Decision-Making-in-Action-Models-and-Methods.pdf
7. Dhami, M. K., Belton, I. K. & Mandel, D. R. (2019). The “analysis of competing hypotheses” in intelligence analysis. Applied Cognitive Psychology, 33(6), 1080–1090. DOI: 10.1002/acp.3550. https://doi.org/10.1002/acp.3550
8. Dhami, M. K. et al. (2024). Effects of task structure and confirmation bias in alternative hypotheses evaluation. Cognitive Research: Principles and Implications, 9, Article 37. https://pmc.ncbi.nlm.nih.gov/articles/PMC11169332/
9. Fendt, M., Muth, X. & Edelsbrunner, P. A. (2025). Judging a text by its author — A meta-analysis of interventions to foster source credibility assessment. Learning and Individual Differences, 124, 102782. DOI: 10.1016/j.lindif.2025.102782. https://doi.org/10.1016/j.lindif.2025.102782
10. Waghmare, K. & Ziegel, J. (2026). Proper Scoring Rules for Estimation and Forecast Evaluation. Annual Review of Statistics and Its Application, 13, 271–296. DOI: 10.1146/annurev-statistics-042424-050626. https://doi.org/10.1146/annurev-statistics-042424-050626
11. PRISMA 2020 statement and explanation: https://www.prisma-statement.org/ and https://www.bmj.com/content/372/bmj.n71
12. Zhang, L. et al. (2026). How Is Automated Research Evaluated? A Survey of Benchmarks and Evaluation Practices. Findings of the Association for Computational Linguistics: IJCNLP-AACL 2026, 2913–2951. https://aclanthology.org/2026.findings-aacl.148/
13. Ding, T., Nannapaneni, A., Liu, B. & Zhang, L. (2026). Autonomous Research Agents: A Survey of AI Scientists and the Verification Gap. arXiv:2608.05179 (preprint). https://arxiv.org/abs/2608.05179
14. Lin, L. et al. (2026). Reproducible study identification and selection in systematic reviews: barriers and paths forward. BMJ Open. DOI: 10.1136/bmjopen-2026-123460. https://doi.org/10.1136/bmjopen-2026-123460
15. OWASP GenAI Security Project. LLM01:2026 Prompt Injection. https://genai.owasp.org/llm2026/llm012026-prompt-injection/

## 11. Change history

- 1.0.0 (2026-12-07): Initial documentation-only release. Consolidated lateral source evaluation, PRESS search review, cognitive-bias diagnostics, causal inference, forecasting, conditional RPD use, scientific integrity, and ACH evidence limitations. No runtime or schema changes.
- 1.1.0 (2026-12-07): Added claim-strength labels L1–L5, complementary output/process/human evaluation, evaluator calibration, resource-budget and attempt-selection disclosure, and a reproducibility record based on 2026 automated-research evaluation and systematic-review reproducibility literature. Added OWASP LLM01:2026 security reference. Documentation-only; no runtime or schema changes.
