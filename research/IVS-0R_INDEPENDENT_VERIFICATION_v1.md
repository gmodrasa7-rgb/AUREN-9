# IVS-0R Independent Verification Standard v1.0

**Status:** IMPLEMENTED_IN_BRANCH / CI_REVALIDATION_PENDING  
**Scope:** AUREN-9 execution ledger, research claims, repository changes, and tool-mediated actions.

## 1. Decision rule

IVS-0R distinguishes:
- **PASS:** independently reproducible evidence supports every required acceptance criterion.
- **FAIL:** a criterion is contradicted, a required test fails, or ledger integrity is broken.
- **INDETERMINATE:** evidence is absent, self-attested, ambiguous, inaccessible, or not independently reproducible.

A generated plan, draft, tool-call intention, assistant assertion, or self-reported success is never execution evidence.

## 2. Evidence chain

For each material task preserve:
1. Request and acceptance criteria, with stable task/idempotency IDs.
2. Prior canonical state, prior failures, and incomplete work reviewed.
3. Search log: exact queries, sources, date, scope, access limits, and failed searches.
4. Competing hypothesis and a falsification test.
5. Implementation diff and changed-path list.
6. Test command, environment, exit code, and immutable test-output digest/reference.
7. Independent verification identity/role, method, evidence references, and criterion-by-criterion outcomes.
8. Commit SHA and canonical URL.
9. Persistence read-back from the target system, including expected and observed content digests.

Keep observations, source-reported facts, calculations, inferences, hypotheses, and unknowns separate. Preserve negative results and superseded evidence.

## 3. Independent verification

The implementer cannot serve as the sole independent verifier. A second agent/person or a deterministic verifier must use a separately obtained read-back, not merely the implementer's summary. The verifier records its identity/role, method, inputs, outputs, and evidence references.

A boolean such as `independent_check=true` is only a claim. Without independent verifier metadata and criterion-level evidence, the result is INDETERMINATE.

## 4. External state and persistence

A successful write response proves only that the write endpoint accepted a request. Re-fetch the exact object from the target system and compare canonical identifiers, version/commit SHA, and content digest. If the target cannot be read back, persistence is INDETERMINATE.

## 5. Failure and recovery

- Preserve failed attempts and their receipts; never overwrite them with a successful retry.
- Retry only after recording the failure condition and a changed remediation hypothesis.
- Re-run affected tests and regression tests after changes.
- A task is complete only when all acceptance criteria pass and external read-back matches.
- Missing evidence is not a pass; absence of a contradiction is not confirmation.
- No automatic merge, deployment, paid action, destructive change, or sensitive data transfer.

## 6. Known limits of AUREN execution ledger v1.1

The ledger enforces state order and required receipt fields, but the CLI currently accepts caller-supplied evidence. It does not itself execute tests, prove verifier independence, establish the truth of supplied receipts, or synchronize a remote database. IVS-0R audit therefore independently checks ledger integrity and evidence completeness; it cannot convert untrusted assertions into facts.

## 7. Required metrics

Report numerator, denominator, and sample window for:
- execution precision: externally verified successful actions / actions reported successful;
- acceptance recall: criteria verified / criteria required;
- unsupported-success rate: success claims without adequate external evidence / all success claims;
- regression rate: failed regression checks / regression checks run;
- recovery rate: failed tasks recovered without loss of history / failed tasks eligible for recovery;
- persistence match rate: successful read-backs with matching digest / persistence attempts.

Use UNKNOWN when the denominator or evidence is unavailable. Do not invent benchmark scores.
