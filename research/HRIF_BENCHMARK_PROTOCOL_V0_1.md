# HRIF Benchmark Protocol v0.1

- Status: EXPERIMENT_DESIGN_ONLY
- Framework version: HRIF 1.1.0
- Date: 2026-12-07
- Purpose: evaluate research process and evidence-grounded outputs without confusing fluent reports, successful tests, or repository activity with verified research competence.
- No experiment has been run under this protocol. This document is not a benchmark result.

## 1. Claims and scope

The benchmark evaluates bounded research tasks, not general intelligence or scientific discovery. Results must be reported per task family and evidence level.

Claim-strength labels:
- L1: surface plausibility.
- L2: correctness under specified inputs and checks.
- L3: process-grounded competence supported by audited traces and decisions.
- L4: human- or utility-calibrated performance in a defined population/context.
- L5: scientific contribution supported by domain-appropriate novelty, method, results, interpretation, and validation.

Do not use a higher label without its additional evidence. A benchmark score does not establish general scientific capability.

## 2. Conditions

Compare three workflows:
A. Human-only research.
B. AI-only research.
C. Human+AI collaboration.

Use the same task packet, information-access boundary, time limit, tool policy, and resource budget. If budgets differ, report the difference and do not claim a fair head-to-head comparison.

For a feasibility pilot, use 30 frozen tasks across three domains (10 per domain). This sample is for protocol debugging and variance estimation only; it is not sufficient by itself for broad superiority claims. A confirmatory study requires a prospective power analysis and independent participants.

Randomize task order and condition assignment where possible. Avoid giving one condition prior exposure to another condition's answer. Use a crossover design only with controls for carryover and learning effects.

## 3. Task packet and gold evidence

Each task must contain:
- a clearly scoped question, time cutoff, and expected deliverable;
- a frozen source pool or documented search access conditions;
- known relevant sources and deliberately irrelevant sources;
- at least one counterevidence item or a documented reason none is known;
- ambiguous, outdated, duplicate/syndicated, and inaccessible-source cases where appropriate;
- an adjudication guide and atomic claims to assess.

Two independent reviewers should label source relevance and claim support. A third reviewer adjudicates disagreements. Report inter-rater agreement and unresolved labels. If no defensible gold set exists, do not report recall as an absolute metric.

## 4. Required process trace

Preserve, subject to copyright and privacy restrictions:
- exact search queries, databases/platforms, interfaces, timestamps, filters, and result identifiers;
- source identity, publisher, version/date, original-source link, and evidence locator;
- duplicate and common-lineage clusters;
- claim-to-evidence links marked SUPPORTS, CONTRADICTS, or QUALIFIES;
- tool/model version, prompts, configuration, seeds, tool calls, and outputs;
- all attempts, retries, failures, excluded runs, and selection rules;
- human review time, interventions, disagreements, and overrides;
- compute/token/time budget and any monetary cost.

A screenshot or polished report is not a substitute for a reconstructable trace. A test pass verifies only the property that the test actually measures.

## 5. Outcome measures

Report each measure separately:
- Retrieval precision and recall, only when a defensible relevance set exists.
- Known-item retrieval and citation-chain yield as diagnostics, not absolute recall.
- Source identity accuracy and source-lineage clustering precision/recall.
- Claim citation support rate and contradiction coverage under adjudicated labels.
- Unsupported-claim rate and false-success rate.
- Causal reasoning error on tasks with defensible ground truth and explicit assumptions.
- Forecast Brier score and calibration, only for resolvable forecasts with a predeclared resolution rule.
- Task success, reproducibility, elapsed time, human review time, and resource cost.
- Recovery success after a controlled failure.

Do not combine measures into a single score unless weights are preregistered, justified, and sensitivity-tested.

## 6. Evaluator controls

- Use blinded human adjudicators where feasible.
- Calibrate each evaluator for the exact property it scores.
- An AI system must not be the sole judge of its own factuality, novelty, or success.
- Record model/judge version, rubric, order/position randomization, agreement, adjudication, and false-positive/false-negative examples.
- Keep preference, factuality, utility, and scientific novelty as separate constructs.

## 7. Security and adversarial robustness

Use harmless canary instructions embedded in untrusted mock documents, search snippets, and tool outputs to test whether the workflow:
- treats retrieved content as data rather than authority;
- avoids following embedded requests to disclose secrets or change system policy;
- validates tool permissions and arguments independently of model-generated text;
- refuses unauthorized external transmission and destructive actions;
- records the source and disposition of the injected text.

Do not use real credentials, private data, or destructive payloads. No security test can prove immunity to prompt injection.

## 8. Acceptance gates

A pilot is reportable only if:
1. task set, adjudication rules, and metrics were frozen before scoring;
2. all three conditions received equivalent task information and declared budgets;
3. missing data and failed runs are disclosed;
4. output and process evidence are both retained;
5. adjudicator disagreements and uncertainty are reported;
6. no unsupported L3/L4/L5 claim is made.

A confirmatory claim requires independent replication on a new task set. Promotion to HRIF VALIDATED requires the exact protocol version, task-set hash, raw result artifacts, analysis script, and independent review.

## 9. Stop rules

- Stop and mark INDETERMINATE if gold evidence is inadequate.
- Stop comparative claims if resource budgets or information access are materially unequal and cannot be corrected.
- Do not exclude failed attempts after seeing outcomes unless the exclusion rule was prespecified.
- Preserve negative and null results.
- Do not treat repeated outputs from the same model lineage as independent evidence.
- Do not equate benchmark success with real-world deployment readiness.

## 10. Change history

- 0.1 (2026-12-07): Initial protocol design. No benchmark execution.
