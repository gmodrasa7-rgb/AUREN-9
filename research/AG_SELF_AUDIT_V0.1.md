# AG repository self-audit v0.1

## Purpose

Add a deterministic, read-only self-inspection layer so AG can detect basic repository integrity drift before proposing larger changes. The first slice checks repository structure and documentation/code consistency; it does not claim scientific or semantic validation.

## Implemented checks

Run:

```bash
python tools/auren_repo_audit.py
```

The JSON report checks:

1. Presence of core governance, knowledge, research, security, tool, and CI files.
2. Python syntax across every file under `tools/` and `tests/`.
3. Repository-local Markdown links and heading anchors, without network requests.
4. Python tool paths documented in Markdown.
5. Schema migration version uniqueness and continuity.
6. CI presence of the full unit-test command and repository-wide Python compilation.

Exit code is 0 for PASS/WARN and 1 for FAIL. The tool does not mutate files, databases, branches, or external services.

## Research basis and adoption boundary

- NIST AI RMF 1.0, MEASURE 2.1 and 2.3: document test sets, methods, metrics, and demonstrated performance; MEASURE also emphasizes validity and reliability. Official source: https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf
- NIST AI RMF Playbook, MEASURE: identify appropriate metrics, document what cannot be measured, and track risks over time. Official source: https://airc.nist.gov/airmf-resources/playbook/measure/
- GitHub Actions documentation: run the same test commands in CI as in local development. Official source: https://docs.github.com/en/actions/tutorials/build-and-test-code/python

These sources motivate repeatable checks and explicit limits. They do not validate this implementation or establish AG capability gains.

## Validation

- Unit tests use temporary synthetic repositories and cover clean pass, missing links, missing documented tool paths, syntax failure, CI drift, migration gaps, and missing heading anchors.
- CI runs the complete unittest suite, compiles all Python files in `tools/` and `tests/`, and executes the repository self-audit.
- A passing self-audit confirms only the enumerated structural invariants.

## Explicit limitations / next work

- External URLs are not fetched; external-link liveness, redirects, and content changes remain unchecked.
- Markdown parsing is intentionally conservative and does not implement the full CommonMark specification.
- The audit does not inspect runtime behavior, source independence, factual correctness, prompt injection, credentials, database backup/restore, or model performance.
- A later version may add database snapshot/restore drills, source-provenance consistency, test-evidence manifests, and adversarial checks, each with separate tests and evidence.
