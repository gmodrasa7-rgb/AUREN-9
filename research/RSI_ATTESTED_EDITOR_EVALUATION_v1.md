# AUREN RSI: attested editor evaluation v1

## Why this change exists

The earlier meta-evaluator accepted `independent_validation_passed: true` as an ordinary JSON boolean. That records a claim; it does not authenticate who made the claim or whether the receipt was altered. This evaluator adds a cryptographically authenticated evidence boundary before calculating editor advantage.

## What is implemented

- HMAC-SHA256 receipt signing and constant-time verification using Python's standard library.
- Required receipt identity: receipt ID, evaluation ID, unique execution ID, target ID and target-input digest, task-family ID, editor ID, patch digest, validator fingerprint, benchmark digest, model fingerprint, tool-policy digest, environment digest, fixed budget, pass/fail, safety outcome, and cost.
- Rejects altered payloads, wrong keys, wrong validator/benchmark/evaluation/model/tool-policy/environment fingerprints, budget mismatch, duplicate receipt/execution/target identities, unmatched target sets, and receipts attributed to the wrong editor.
- Compares baseline and candidate editors on the same target set, aggregates outcomes within each `task_family`, then applies the exact paired sign test across families. This avoids treating correlated episodes from one family as independent samples. Safety and cost are still checked across all matched targets; the minimum-sample gate counts distinct families.
- Emits `ELIGIBLE_FOR_REVIEW`, never an automatic promotion.

## Trust boundary

The HMAC key and replay database MUST remain outside the candidate execution environment. Each signed receipt binds to one evaluation ID, one execution ID, target-input digest, benchmark, model, tool policy, environment, and fixed budget. Candidate code must not receive it, read its filesystem location, or access a signing service. A trusted evaluator/attester signs the receipt only after independently running the declared validator and binding the result to the target and patch digest.

HMAC uses a shared secret. It does not provide public verifiability or non-repudiation, and anyone holding the key can forge receipts. For multi-organization/public verification, replace this boundary with Ed25519 signatures and a separately governed public-key trust registry. A receipt marked verified means only that its HMAC is valid under the supplied key and its schema/expected validator match; it does not prove that the validator itself is honest or correctly implemented.

## Example

Create a key locally with at least 32 random bytes and keep it out of Git, candidate sandboxes, logs, and artifacts. The evaluator accepts a JSON input containing `benchmark_sha256`, `validator_fingerprint`, and exactly two editors. Each editor contains a `receipts` array of signed receipt envelopes.

```bash
python tools/auren_rsi_attest.py --input editor-receipts.json --key-file /private/path/attestation.key --replay-db /private/path/attestation-replay.sqlite3 --output editor-decision.json
```

The signer function is exposed as `sign_receipt(payload, key)` for a trusted attester integration. Do not use a key embedded in the repository or supplied to an untrusted candidate.

## Evidence status and limits

- Implemented: receipt schema, HMAC authentication, target matching, editor attribution, paired evaluation, safety/cost gates, unit tests.
- Not implemented: secure candidate generation, sandbox provisioning, external validator service, public-key rotation/revocation, a remotely anchored replay registry, or an end-to-end autonomous generation loop.
- Implemented locally: a required SQLite replay registry rejects reused evaluation IDs and receipt IDs. The database must remain durable and outside candidate sandboxes; deleting or rolling it back resets replay protection. It is not yet remotely anchored.
- HMAC validity is not equivalent to independent scientific replication. The trust root, validator code, benchmark split, and execution isolation still require separate audit.
- A statistically significant result on one target suite is not proof of AGI or general recursive self-improvement. The next required experiment compares parent and descendant editors on sealed, previously unseen target families, with matched budgets and a frozen independent validator. The statistical unit is the task family, not an individual correlated episode.

## Research basis

- Surina et al., *Waiting for Gödel: Do Self-Improving Agents Improve at Improving?* (2026-12-03): separates target improvement from editor advantage and warns that task-score gains do not establish improved improvement ability.
- Srikanth et al., *Recursive Self-Improvement of AI Research Agents* (2026): demonstrates a bounded agent-code optimization loop with held-out evaluation.
- Xue et al., *PAST-Bench* (2026): tests whether retained experience improves later fresh-session behavior and traces the save/retrieve/update pathway.

These works motivate the measurement design; they do not establish that AUREN has achieved recursive self-improvement or AGI.
