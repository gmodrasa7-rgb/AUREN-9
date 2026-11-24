# AG-EVOLVE-001 — P0 Experience-to-Capability Loop

Status: IMPLEMENTED ON FEATURE BRANCH; CI VALIDATION PENDING
Branch: `feat/ag-evolve-p0-experience-loop`
Scope: local, dependency-free SQLite/Python workflow

## Purpose

Connect task state, recorded outcomes, reusable strategy candidates, and evaluation history. This is a deterministic substrate for learning; it is not an autonomous LLM, and it does not infer lessons or strategies without explicit input.

## Implemented components

- `experiences`: records task-linked SUCCESS, FAILURE, or PARTIAL outcomes, context, action, observed result, lesson, and tags.
- `strategies`: stores reusable procedures with CANDIDATE, VERIFIED, REJECTED, or DEPRECATED state.
- `experience_strategy_links`: preserves extracted-from, supporting, and contradicting experience links.
- `task_strategy_uses`: records use of verified strategies in later tasks.
- `evolution_fts`: FTS5 search over experiences and strategies.
- `evaluations`: reuses the existing evaluation ledger for task-scoped metric observations.
- `change_events`: records task, experience, strategy, and evaluation events in the existing append-only audit log.

## Promotion and use safeguards

A strategy starts as CANDIDATE. Promotion to VERIFIED is blocked unless there are supporting SUCCESS experiences associated with at least two distinct task IDs. A VERIFIED strategy may then be applied to a task. This is a minimal software gate, not proof of statistical independence, causal effectiveness, or generality. Human review and appropriately designed replication remain necessary.

Evaluation comparison reports the two latest observations and their absolute/percentage delta. It deliberately does not label positive delta as improvement: metric direction, sample size, conditions, uncertainty, and test comparability require interpretation.

## Commands

Initialize the database using the existing schema:

```bash
python tools/auren_kb.py init
```

Create and update a task:

```bash
python tools/auren_evolution.py task-create --title "Research task" --next-action "Define baseline"
python tools/auren_evolution.py task-update --task-id TASK_ID --status RUNNING --checkpoint "Baseline measured"
```

Record and search experience:

```bash
python tools/auren_evolution.py experience-record --task-id TASK_ID --outcome SUCCESS --title "Baseline run" --context "Task context" --action "Method used" --result "Observed result" --lesson "Candidate lesson" --tags "baseline retrieval"
python tools/auren_evolution.py experience-search --query "baseline retrieval"
```

Extract, cross-check, review, and apply a strategy:

```bash
python tools/auren_evolution.py strategy-extract --experience-id EXPERIENCE_ID --title "Candidate strategy" --procedure "Steps to repeat" --scope "Applicable conditions"
python tools/auren_evolution.py strategy-link --strategy-id STRATEGY_ID --experience-id EXPERIENCE_ID --relation SUPPORTS --notes "Replication result"
python tools/auren_evolution.py strategy-review --strategy-id STRATEGY_ID --decision VERIFIED --reason "Two distinct successful tasks reviewed"
python tools/auren_evolution.py strategy-search --query "candidate strategy" --status VERIFIED
python tools/auren_evolution.py strategy-use --task-id NEXT_TASK_ID --strategy-id STRATEGY_ID
```

Record and compare measurements:

```bash
python tools/auren_evolution.py evaluation-record --task-id TASK_ID --metric success_rate --value 0.75 --sample-size 20 --version v1 --conditions "Same benchmark conditions"
python tools/auren_evolution.py evaluation-compare --task-id TASK_ID --metric success_rate
```

## Test coverage

The new tests cover task lifecycle updates, experience FTS search, strategy verification blocking, cross-task support requirements, candidate-use blocking, verified strategy application, evaluation comparison semantics, and foreign-key integrity.

Full repository CI must pass before this feature is considered merged or promoted.

## Known limits / next work

1. Experience and strategy content is supplied explicitly; no LLM reflection or autonomous extraction is implemented.
2. FTS5 is lexical search, not semantic retrieval.
3. The two-task promotion rule is a conservative minimum gate, not a substitute for independent datasets, pre-registered protocols, or statistical analysis.
4. The evaluation ledger does not yet encode metric direction or uncertainty distributions.
5. No background agent, scheduler, remote database, model runtime, or automatic self-modification is included.
6. The local SQLite database remains machine-local; GitHub stores the schema and code, not live user memory.
7. Next P1 candidates: strategy outcome feedback, benchmark manifests with metric direction, and an isolated skill test runner with regression suites.
