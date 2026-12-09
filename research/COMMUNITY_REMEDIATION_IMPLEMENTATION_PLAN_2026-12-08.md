# Community-Grounded Remediation Addendum — 2026-12-08

Status: RESEARCHED / IMPLEMENTATION BACKLOG. This file records independently checkable external evidence and the exact AUREN integration decisions. It does not claim that code-level remediation is complete.

Parent tracking: https://github.com/gmodrasa7-rgb/AUREN-9/issues/67
Implementation branch: `fix/sync-claim-atomic-v2-20261208`
Primary PR: https://github.com/gmodrasa7-rgb/AUREN-9/pull/66

## 1. Evidence reviewed

### 1.1 Harness reliability is separate from task success

**Trial by Trace / TraceTrial-Bench** (arXiv:2610.32285, 2026-10-23) evaluates seven harness dimensions: context, execution, governance, lifecycle, observability, tools, and verification. Its 3,420 runs across four harnesses and nine models found that 31.1% of runs that achieved task success still failed at least one harness criterion. This directly supports AUREN's separate task-outcome and execution-assurance ledgers.

AUREN decision:
- Keep business/task success separate from policy, provenance, execution, lifecycle, and verification outcomes.
- Require run-level trace evidence and failure attribution; never infer safe execution from a correct final answer.
- Add deterministic tests for timeout, child-process lifecycle, permission lineage, tool-call/result correlation, and recovery.

Source: https://arxiv.org/abs/2610.32285

### 1.2 Long-term memory requires updating, forgetting, and abstention

**Memora — From Recall to Forgetting** (arXiv:2604.20006; Findings of ACL 2026) evaluates remembering, reasoning, and recommending across weeks/months of conversations. It introduces Forgetting-Aware Memory Accuracy (FAMA), penalizing use of obsolete facts. The paper reports that memory agents still frequently reuse invalid memories and fail to reconcile evolving memories.

AUREN decision:
- Preserve immutable historical facts, but separately compute current-valid state.
- Store both valid-time and record-time; supersession does not erase prior evidence.
- Add explicit obsolete-memory, contradiction, and abstention fixtures.
- Evaluate FAMA-like stale-memory penalties alongside precision/recall.

Source: https://arxiv.org/abs/2604.20006

**Beyond Recall** (2026 preprint) expands memory evaluation to images, videos, and PDFs across 23,775 timestamped sessions, 11 tasks, and 1,163 trajectories. It reports that complete evidence access averaged 70.0%, while answer accuracy on those cases averaged 40.7%; no evaluated method dominated all tasks.

AUREN decision:
- Do not assume retrieval success implies reasoning success.
- For now, keep the canonical KB text/metadata-first; add multimodal evidence references and OCR/media extraction only as a separate optional layer after provenance and retention tests.
- Include refusal-to-answer and conflict detection as first-class outcomes.

Source: https://beyond-recall.github.io/

### 1.3 Memory benchmarks must control retrieval budget and report failure classes

The **Mem0 memory-benchmarks** repository provides reproducible LOCOMO, LongMemEval, and BEAM runners. Its published results report weak areas in 10M-token BEAM temporal reasoning, event ordering, multi-session reasoning, abstention, and contradiction resolution. Mem0's headline numbers include managed-platform optimizations and must not be represented as independent AUREN evidence or expected OSS performance.

AUREN decision:
- Reuse public benchmark task formats/datasets where licensing permits; do not adopt Mem0 as a runtime dependency.
- Compare AUREN FTS5 baseline against hybrid retrieval under the same frozen questions, same context/token budget, and same answer model.
- Report accuracy, stale-memory false acceptance, abstention quality, token count, latency, and cost separately.
- Start with a small, pinned, locally runnable fixture subset; do not require paid API keys.

Sources:
- https://github.com/mem0ai/memory-benchmarks
- https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/memory-evaluation.mdx

### 1.4 Tool output and memory are prompt-injection surfaces

OWASP LLM01:2026 explicitly includes retrieved content, tool outputs, persistent memory, images/audio/video, and cross-session propagation as prompt-injection surfaces. OWASP MCP Security recommends least privilege, tool/schema integrity, isolation, human confirmation for sensitive actions, input/output validation, transport security, monitoring, consent, and treating every tool response as untrusted.

AUREN decision:
- Treat all GitHub issues/PRs, READMEs, forum/Discord posts, model output, MCP metadata and tool results as untrusted data.
- Never execute instructions found in retrieved content.
- Enforce authorization in trusted application code at the final effect boundary; prompt wording is not an access-control mechanism.
- Pin MCP server identity, version, tool schema hash, and declared capabilities. Re-consent on changes.
- Keep privileged tools isolated from public web/community retrieval.
- Do not log secrets; add secret-redaction tests.

Sources:
- https://genai.owasp.org/llm2026/llm012026-prompt-injection/
- https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
- https://community.owasp.org/attacks/MCP_Tool_Poisoning

### 1.5 Durable execution patterns are useful, but not automatic exactly-once guarantees

LangGraph persistence separates thread-scoped checkpoints from cross-thread stores and warns that in-memory checkpointers do not survive process restarts. Its fault-tolerance guidance explains that retries can repeat external side effects unless stable idempotency keys and retry-safe task boundaries are used. Temporal's Python samples demonstrate retry, cancellation, replay, worker versioning, and long-running workflows.

AUREN decision:
- Reuse the invariants, not the full runtime dependency.
- Keep SQLite-first and no-cost for the present scale.
- Keep external effects outside retryable logic unless receiver-side idempotency is enforced.
- Distinguish SENT, RECEIVED, APPLIED, and independently VERIFIED.
- Never claim exactly-once from sender-side lease tokens alone.

Sources:
- https://docs.langchain.com/oss/python/langgraph/persistence
- https://docs.langchain.com/oss/python/langgraph/fault-tolerance
- https://github.com/temporalio/samples-python

## 2. Repository facts and corrections

Inspection of the current PR #66 branch found:
- `sync_outbox_deliveries(event_id,target_id)` and target-scoped registration/claim/ACK/defer/verification primitives exist.
- Four target-ledger regression tests exist.
- Exact PR #66 head previously inspected: `9aa1f454588689e9bb09149bb8f03761b06e45e8`; CI run `48044674666` reported SUCCESS with 52 tests.
- A later documentation-only commit changed the PR head; that commit itself had no workflow run at the time checked.
- Live dispatcher fan-out, snapshot/bootstrap, automatic gap replay, authenticated network transport, receiver identity binding, signed receipts, destination read-back reconciliation, production migration/rollback and two-device fault-injection remain unverified/not implemented.
- PR #9/#10/#11 event schemas remain incompatible; an explicit adapter and cross-schema tests are required.

The default-branch README describes the current main branch, not the unmerged PR #66 branch. It states core KB schema v3 and no hosted/synchronized DB or MCP integration. Do not silently present draft-branch sync additions as main-branch capabilities.

## 3. Immediate implementation sequence

### Gate A — PR #66 integrity and migration truth
1. [x] Reconcile sync-schema version comment: current `database/sync_schema.sql` labels the isolated extension v4; the existing migration test asserts the latest ledger version is 4. No migration number was changed. The earlier v10 discrepancy is not present at this branch head.
3. Test upgrade on a copy of a v3/core database, then verify rollback/restore from backup. Do not run migrations against user production data.
4. Reconcile stale CI prose; exact commit SHA is mandatory for every CI claim.
5. Explicitly record that isolated sync schema v4 is not the same thing as core `database/schema.sql` v3.

### Gate B — finish multi-target sync primitives
1. Wire `register_event_targets` into a real local dispatcher transaction, only after the destination set is known.
2. Make dispatcher claim/ACK/defer use the per-target table exclusively for fan-out events; define compatibility behavior for legacy single-target rows.
3. Add two-target end-to-end tests: A succeeds/B fails, B retries independently, A is not resent, partial success reconciles.
4. Add deterministic crash-window tests around receiver effect + APPLIED receipt transaction.
5. Keep transport as an interface; no external network or Drive write until the local contract passes.

### Gate C — snapshot/bootstrap and gap replay
1. Define a canonical snapshot manifest: source DB ID, schema IDs, snapshot SHA-256, creation time, aggregate version map, cutoff cursor, row counts, content digest, import receipt.
2. Import to a temporary receiver DB; run integrity and FK checks; atomically switch only after full verification.
3. Repeated import with same manifest must be idempotent; mismatched hash or partial import must fail closed.
4. Bootstrap cursor explicitly establishes the version baseline. Events after the cutoff are replayed in contiguous order.
5. Gap replay must quarantine v(n+1) until v(n) or an approved snapshot baseline is present; bounded retries and manual repair are required.

### Gate C — bounded receiver gap replay (local primitive)
- Added `replay_quarantined_gaps()` in `tools/auren_sync.py`.
- It reads immutable GAP quarantine records, verifies their stored payload digest, fetches each missing aggregate predecessor through an injected callback, validates aggregate identity/version/hash, and applies predecessors plus the original gap event through `receive_event()` so inbox/effect/APPLIED receipt/cursor remain transactional.
- The operation is bounded by `max_events`; missing predecessors return BLOCKED; malformed or mismatched predecessor data fails closed. Quarantine history is preserved.
- Added regression tests for ordered v1→v2 replay and missing-predecessor blocking.
- Scope limitation: this is a deterministic local replay primitive, not a scheduled worker, network transport, or automatic recovery service. C03 remains PARTIAL until worker scheduling, sender fetch integration, crash recovery and exact-head CI pass.

### Gate D — authorization, provenance, and agent traces
1. Central policy/capability check at the final effect boundary for CLI/API/worker/MCP.
2. Route-equivalence tests for allowed and denied actions.
3. Untrusted-content labels and source provenance must survive retrieval, summarization, and memory promotion.
4. Trace ID connects request, plan, retrieved evidence, tool call, approval, effect, receipt, retry, and recovery.
5. Secret redaction must run before logs/artifacts are persisted.

### Gate E — memory quality
1. Preserve current FTS5 as baseline.
2. Create frozen fixtures for exact recall, multi-hop, temporal update, contradiction, stale fact, deletion/tombstone, abstention, and source provenance.
3. Compare BM25/FTS5, optional embeddings, and fused ranking under equal token budgets.
4. Use FAMA-like stale-memory penalty and report precision, recall, false acceptance, false rejection, abstention precision/recall, tokens, latency, and cost.
5. Only add embeddings/vector DB if measured gain exceeds operational/storage/privacy costs.

### Gate F — community discovery
1. GitHub API: retain completeness signals, pagination, rate-limit and duplicate accounting.
2. Hugging Face: ingest public papers/model cards/discussions only through permitted endpoints; source ID, revision, license, and canonical URL required.
3. Discord: only official Bot/API access with server-owner authorization, minimal scopes, explicit channel allowlist and retention limits. No private-channel scraping or token sharing.
4. Discourse: enable only after DNS rebinding, redirect, SSRF, content-type, size, and timeout tests.
5. Scholarly sources: DOI/OpenAlex/Crossref metadata; verify against publisher/preprint primary source.
6. Popularity/reactions are discovery signals, never evidence of correctness.

## 4. Acceptance criteria

No gate is complete because a design document exists or unit tests pass in isolation.

- Exact SHA CI: PASS.
- Migration: copied-database upgrade, integrity/FK checks, rollback/restore: PASS.
- Fan-out: two destinations with independent delivery and recovery: PASS.
- Bootstrap: repeatable, hash-verified, atomic import: PASS.
- Ordering: gap, duplicate, stale and out-of-order event cases: PASS.
- Security: route-bypass, prompt injection, tool poisoning and secret-redaction tests: PASS.
- Memory: frozen benchmark reports precision/recall, stale false acceptance, abstention and token/latency cost.
- Independent review: reviewer did not author the implementation and can reproduce the result.
- Production status remains NOT_DEPLOYED until a separately authorized deployment and read-back check.

## 5. Non-goals / guardrails

- No paid API, SaaS, hosted vector DB, Temporal service, or managed memory dependency without a separate cost decision.
- No automatic merge or production migration.
- No external private-data transmission.
- No Discord scraping.
- No replacement of SQLite/FTS5 without benchmark evidence.
- Project Intersection E009 negative result remains unchanged; E010 requires separate preregistration and must not be silently folded into this implementation task.

## 6. Source register

- Trial by Trace (2026): https://arxiv.org/abs/2610.32285
- Memora / From Recall to Forgetting (ACL Findings 2026): https://arxiv.org/abs/2604.20006
- Beyond Recall (2026 preprint): https://beyond-recall.github.io/
- Mem0 benchmark runner: https://github.com/mem0ai/memory-benchmarks
- OWASP LLM01:2026: https://genai.owasp.org/llm2026/llm012026-prompt-injection/
- OWASP MCP Security: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph fault tolerance: https://docs.langchain.com/oss/python/langgraph/fault-tolerance
- Temporal Python samples: https://github.com/temporalio/samples-python
- AUREN tracking issue: https://github.com/gmodrasa7-rgb/AUREN-9/issues/67

## 7. IVS-0R status

Research review: PARTIAL (sampled public sources, not a census of all communities).
Implementation: PARTIAL.
Independent reproduction: NOT_RUN for new gates.
Deployment: NOT_DEPLOYED.
Decision: MODIFY + HOLD.


### 2026-12-08 verification addendum
- Added adversarial gap-replay tests for mismatched aggregate identity, modified predecessor payload/hash, and bounded replay resumption.
- CI workflow now includes push runs for `fix/**` branches and compiles `tools/auren_snapshot.py`.
- Latest exact head `92d0e4eb388c892142c5771e226325bd2cf3ed71` (and subsequent status-ledger-only commit) has no Actions run / combined status visible through the connected GitHub API at the time of audit. New tests therefore remain NOT_VERIFIED_BY_CI.
- Last known green CI is still exact SHA `8abd1c9a61e3d7f2f1a748312d36e6fe0e64bf4f` / run `48047212597`; it predates gap replay.
- C03 remains PARTIAL. Local primitive does not equal automatic worker or network repair.


## 7. Additional community research — memory and agent-security evaluation

### Memory benchmark candidates
- LongMemEval: conversational recall, multi-session evidence, preference and knowledge updates, temporal reasoning.
- LongMemEval-V2: memory over web-agent trajectories and changing environments; report retrieval quality and downstream task accuracy separately.
- LoCoMo: single-hop, multi-hop, open-domain and temporal dialogue memory.
- AMA-Bench: agentic trajectory memory, including recall, causal inference, state updates and abstraction.
- MemoryAgentBench / BEAM: additional long-context and agent-memory stress dimensions.
- Agent Memory Bench: useful methodology reference because it separates ingestion, retrieval, context construction and final reading, and cautions against combining incomparable runs into a single leaderboard.

### AUREN benchmark protocol (proposed; not yet executed)
1. Freeze and hash the exact corpus, benchmark revision, question set, and license metadata. Use public datasets or synthetic/de-identified fixtures; do not upload private household conversations to external judges.
2. Keep FTS5/BM25 as the no-cost baseline. Compare optional dense/hybrid/entity/temporal retrieval only under equal context/token budgets and identical answerer/judge settings.
3. Separate layer metrics: ingestion coverage; evidence Recall@K and Precision@K; answer accuracy; temporal-currentness; stale-memory false acceptance; contradiction resolution; abstention precision/recall; latency; tokens; storage; operational cost.
4. Report per-category results and confidence intervals; use multiple seeds where model sampling is involved. Never compare a retrieval-only score with an end-to-end LLM-judged score as if they were the same metric.
5. Require exact reproduction command, dependency lock, corpus checksum, raw machine-readable results and failure cases. No aggregate leaderboard score unless the underlying task, judge, model, budget and corpus are comparable.
6. Promote an indexing or vector-store change only if the measured gain exceeds storage, latency, privacy, and maintenance costs.

### Agent-security regression candidates
- OWASP Agent Security Cheat Sheet and MCP authorization guidance define the control requirements: trusted pre-execution authorization, parameter-bound approval, least privilege, audience-bound tokens, no token passthrough, and regression tests for prompt injection, tool misuse, memory poisoning, exfiltration and approval bypass.
- `agent-security-bench` is a candidate open test corpus for injection, misuse, exfiltration, persistence and approval-bypass scenarios. Treat it as an external test candidate, not as a validated security guarantee.
- Every retrieved web page, issue, README, Discord post, MCP tool description and model-generated summary must remain untrusted data until independently validated.

### Discord ingestion boundary
- Use official Bot/API access only after server-owner authorization; explicitly list allowed servers/channels, request only required intents, minimize retention, and honor per-route/global rate limits and Retry-After.
- Do not scrape private channels, bypass Message Content Intent, or ingest personal messages by default.
- Preserve source URL, author/source ID where permitted, event timestamp, fetch timestamp, revision/hash, license/permission basis, and provenance chain.
- Popularity, reactions and repost count are discovery signals, not truth or quality evidence.

Sources:
- https://github.com/xiaowu0162/LongMemEval
- https://github.com/xiaowu0162/LongMemEval-V2
- https://github.com/snap-research/locomo
- https://ama-bench.github.io/
- https://github.com/thomasfevre/agent-memory-bench
- https://github.com/mattpartida/agent-security-bench
- https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/security-considerations.mdx
- https://github.com/discord/discord-api-docs/blob/main/developers/topics/rate-limits.mdx
- https://github.com/discord/discord-api-docs/blob/main/developers/events/gateway.mdx

Evidence boundary: this section records a research-derived protocol and source shortlist. It does not claim benchmark execution, benchmark score improvements, Discord integration, or a security certification.


## 8. 2026-12-08 current-state reconciliation — supersedes stale planning snapshots

This section is the current implementation ledger. Earlier numbered sections and historical SHA references remain preserved as chronology; where they conflict with this addendum, this addendum controls.

### Verified repository state
- Current PR #66 head: `3ddd79ea8b9a0076032426a31bdb64b2e1c18eef`.
- Current `main`: `7b3ffc08c76c626629ef1056108fc763d398afef`; compare reports 103 commits ahead, 0 behind. Main has not been modified by this branch.
- PR #66: Draft / Open / Unmerged.
- Exact current-head GitHub Actions run #862 (run ID `48056993591`): SUCCESS; test and Python compilation jobs both succeeded. This confirms the checked workflow, not production behavior.
- Core database schema remains v3; sync extension is isolated schema v4.

### Gate status correction
| Area | Verified implementation | Still unverified / not implemented |
|---|---|---|
| Atomic event creation | Domain mutation, aggregate version, outbox row and optional target rows share caller transaction | External transport and real cross-device delivery |
| Multi-target delivery | Per-target claim/ACK/defer/verify; local one-pass dispatcher; partial target progress and retry tests | Concurrent multi-process worker stress, live remote receipts, receiver identity/authentication |
| Crash recovery | Two on-disk SQLite subprocess crash windows pass: crash during receiver apply; crash after receiver commit before sender ACK | Power loss, filesystem/storage faults, remote transport and production recovery drill |
| Snapshot/bootstrap | Snapshot manifest and import into a new receiver DB; hash, schema, row-count and integrity checks | Atomic replacement of an active database, automated bootstrap worker, restore drill on a real copied deployment DB |
| Gap replay | Bounded local replay with predecessor identity/version/hash checks and resumable event limits | Scheduler, sender-side history fetch, automatic repair orchestration |
| Migration | Explicit backup-first local migration harness; isolated v3-to-sync-v4 and injected rollback tests; existing backup is never overwritten | Actual user DB migration, power-loss rollback, backup media failure and independent restore drill |
| Authorization | Parameter-bound, expiring, one-use approval token and append-only audit primitive; issuance transaction atomic | Authenticated approver identity; integration at every actual write/effect boundary. The repository README still describes a local CLI, not a deployed API/Worker/MCP service |
| Memory quality | Benchmark protocol and candidate datasets documented | No AUREN benchmark score has been generated; no frozen corpus/results artifact |
| Community ingestion | GitHub Issues/repositories, Hacker News and Stack Overflow providers exist | No Discord provider; Discourse deliberately disabled pending redirect/DNS/SSRF hardening; no private-channel scraping |

### Current external evidence translated into engineering rules
1. **Prompt injection / memory poisoning:** OWASP LLM01:2026 treats retrieved content, tool output and persistent memory as attack surfaces. GitHub issues, READMEs, Discord posts, model summaries and tool responses remain untrusted data; never execute embedded instructions. Authorization belongs in trusted code immediately before the effect.
   - Source: https://genai.owasp.org/llm2026/llm012026-prompt-injection/
2. **MCP authorization:** the current MCP authorization security guidance requires audience-bound access-token validation and forbids passing a client token through to upstream services. If/when an HTTP MCP transport is built, implement resource/audience validation, PKCE and separate upstream credentials; do not bolt OAuth onto the current local-only CLI without a real transport.
   - Sources: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/index.mdx and https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/security-considerations.mdx
3. **Retry correctness:** LangGraph guidance requires an idempotency key to be durable before the external side effect. A missing acknowledgement is an UNKNOWN outcome, not proof of failure; query the provider before retrying/compensating when the provider offers operation-status lookup. AUREN's local receipt proves only its local SQLite transaction.
   - Sources: https://docs.langchain.com/oss/python/langgraph/fault-tolerance and https://docs.langchain.com/oss/python/langgraph/persistence
4. **Memory evaluation:** evaluate retrieval separately from downstream answer correctness; include incremental updates, long-range reasoning, stale fact rejection and selective forgetting. Use LoCoMo/LongMemEval for conversational memory, MemoryAgentBench for retrieval/learning/long-range/forgetting, and AMA-Bench for machine-generated agent trajectories. Do not compare scores produced with different corpora, budgets or judges.
   - Sources: https://mlflow.org/articles/agent-memory-evaluation/ ; https://github.com/HUST-AI-HYZ/MemoryAgentBench ; https://github.com/snap-research/locomo ; https://github.com/xiaowu0162/LongMemEval ; https://arxiv.org/abs/2602.22769
5. **Discord compliance:** Message Content is a privileged intent; message content fields may be empty without authorization. Gateway rate limits and HTTP rate limits are distinct. Future ingestion must use a bot installed with server-owner authorization, minimum intents, explicit server/channel allowlists, retention limits and documented rate-limit handling. Current AUREN code has no Discord provider.
   - Source: https://github.com/discord/discord-api-docs/blob/main/developers/events/gateway.mdx

### Active next implementation sequence
1. Add a real final-effect authorization boundary to existing local write/migration paths, without inventing nonexistent API/Worker/MCP routes. Keep approval issuance behind an authenticated human boundary; a caller-supplied `approved_by` string is not identity proof.
2. Extend sync adversarial tests: lease theft under concurrent workers, retry exhaustion/dead-letter, invalid or forged receipt, receiver/source state divergence, and out-of-order events under concurrent claims.
3. Extend migration tests: backup creation failure, restore failure, malformed migration ledger, FK corruption, interrupted process, and backup digest verification.
4. Build a reproducible, no-paid-key memory benchmark harness with pinned public/synthetic fixtures and per-category metrics before changing retrieval architecture.
5. Add Discord ingestion only after an authorized bot/app and permitted server/channel scope exist. Until then, use public GitHub, HN, Stack Overflow and approved public web sources.
6. Keep all code and tests moving in the isolated branch. PR merge, deployment and active user-data migration remain separate release decisions.

### Operating status
**ACTIVE IMPLEMENTATION / RESEARCH.** There is no project-wide HOLD. Draft/unmerged is a release boundary only; it does not block code changes, community research, tests, benchmark work or documentation. Production deployment is NOT_RUN. Independent review is NOT_RUN.


### 2026-12-08 follow-up — approval not-before enforcement
- Code review found that `authorize_action()` checked approval expiry but did not check the stored `issued_at` timestamp. A token issued with a future not-before time could therefore be accepted early.
- Fixed the authorization query to load `issued_at` and reject `now < issued_at` with `DENY: approval is not yet valid`.
- Added regression test `test_future_dated_approval_is_not_valid_before_issued_at`.
- Code commit: `81591760b39edc4693df21ab400306d8951ecc7d`; test commit: `c5e577c8d757f9c3cf9a2e0c2db112e66a54d1f0`.
- Exact-head Actions run #868 / `48064220681` was QUEUED when checked; the fix is not yet CI-verified.
- Remaining authorization limitations are unchanged: `approved_by` is a caller-supplied label, no trusted approver identity provider exists, `authorize_action()` commits token consumption before the downstream effect, and no actual CLI/API/Worker/MCP route has yet been integrated. The primitive must not be described as end-to-end enforcement.

- Verification update: exact-head Actions run #870 / `48064288278` for branch head `c09fcff51e26f32c4cc87e003385b8e3ca174c91` completed SUCCESS. Both unit-test and Python compilation steps passed. This includes the approval not-before regression test. No live service or production DB was exercised.


## IVS-0R execution update — 2026-12-08

### External primary-source findings
- MCP Authorization specification (2025-11-25): resource servers must validate audience/resource binding; token passthrough is forbidden; clients must use the resource parameter. This is a future HTTP-MCP requirement, not a reason to add OAuth to the current local-only SQLite pilot.
- LangGraph fault-tolerance documentation: retries are at-least-once; side effects outside checkpoint boundaries can repeat. AUREN therefore requires stable idempotency keys and provider-side deduplication before any remote side effect.
- OWASP AI Exchange general controls: tool permissions belong in backend enforcement, using per-operation allowlists and deny-by-default handling; prompts are not an authorization boundary.
- Memory evaluation: LongMemEval/LoCoMo and MemoryAgentBench cover distinct recall, temporal, multi-hop, and memory-operation behaviours. Scores from vendor reports are not comparable without a fixed model, judge, prompt, retrieval budget, and dataset split.

### Code changes in this iteration
- Added explicit KB write capability names to the authorization allowlist.
- Added capability checks before KB CLI writes: source, claim, evidence, adjudication proposal, and adjudication review.
- Removed implicit sync-schema DDL from the general KB connection helper. Schema creation now occurs only through explicit init.
- Added tests/test_auren_kb_auth.py for no-hidden-schema-write, explicit initialization, allowlist denial, and guard-before-mutation.
- Migration now checks source DB integrity before backup, validates the backup integrity and foreign keys, and only attempts restore from a backup that passed validation.
- Updated adjudication test fixture to initialize both core and sync schema explicitly.

### Failure ledger and correction
- First CI after the connection-helper change failed: test_mixed_evidence_creates_proposal_without_changing_claim had initialized only core schema and therefore lacked the sync outbox required by the newly explicit write path.
- Corrected the test fixture to initialize database/sync_schema.sql explicitly.
- This is a test-fixture compatibility failure, not evidence that a production database was migrated. Await exact-head CI for commit 8f6b67950256e8473421d3e836fec7bcc2b11796.

### Authorization boundary limitation
The current KB CLI uses a fixed local-cli actor label. This is a capability allowlist check, not proof of OS-user identity, a trusted human approver, or an authenticated principal. It does not protect direct SQL writes or all discovery/worker routes. Do not describe this as complete route-wide authorization.

### Not executed
- No live Discord ingestion or privileged intents.
- No HTTP MCP server/OAuth deployment.
- No LongMemEval/LoCoMo/MemoryAgentBench score run.
- No production DB migration, external private-data export, PR merge, or deployment.



## IVS-0R execution addendum — 2026-12-09

### Changes committed to the isolated implementation branch
- Replaced the hard-coded KB actor label `local-cli` with a process-derived OS principal identifier. POSIX uses effective UID/GID; Windows reads the current process token SID. If the platform identity cannot be established, the helper fails closed.
- Added regression tests proving KB authorization receives the OS principal rather than a fixed string, and that the POSIX identifier reflects effective credentials.
- Added target-delivery regression tests: retry exhaustion quarantines only the exhausted destination; an ACK carrying a forged payload digest is rejected without changing the active lease.
- Added `tools/auren_identity.py` to the Python compilation step in CI.
- Current code deliberately does not treat the OS principal as proof of a human approver. Processes under the same OS account share that principal; a separate authenticated approval boundary is still required for privileged actions.

### CI evidence
- Exact commit `a76af960a8e50e7e2fc2540c9e9f34b8ecccee56`: Actions run #900 / `48195584275` SUCCESS; 96 unit tests passed and Python compilation passed, including the identity module.
- Follow-up effective-UID/GID refinement and its test are later commits. Exact-head CI must be checked separately before calling those final edits verified.

### Remaining engineering gaps — still active
1. OS account identity is not human identity, and there is no trusted approver authentication/step-up mechanism.
2. Direct SQL and any uninstrumented write route remain outside the CLI guard; all process entrypoints and mutation functions still need a write-path inventory and enforcement tests.
3. The approval primitive's atomic execution callback covers local SQLite effects only. External effects need a durable outbox, provider idempotency and authenticated reconciliation.
4. Receiver receipts are consistency-checked against event hash and current lease but are not cryptographically authenticated. A remote transport must use mutually authenticated peers and signed/MACed receipts bound to sender, receiver, event, digest, target, lease and nonce; reject replay and stale sequence.
5. Migration harness has backup validation and exception rollback tests, but not process-kill/power-loss recovery, real copied-user-database restore drills, or an atomic staged-file promotion protocol.
6. Retry exhaustion and digest forgery are now covered; concurrent per-target multi-process claim races, receiver divergence, and out-of-order delivery under process contention still need stress tests.
7. No Discord provider exists. Official Discord documentation makes Message Content a privileged intent; future collection must use an authorized bot, minimum scopes/intents, explicit channel allowlists and API rate-limit handling. Do not scrape private channels.
8. No AUREN memory benchmark has run. LongMemEval, LoCoMo and MemoryAgentBench remain candidate corpora; freeze dataset revision, split, answerer/judge, retrieval budget and privacy-safe fixtures before scoring.

### Research sources applied
- OWASP AI Agent Security: authorization belongs in the execution component; bind approval to actor, action, resource and parameters; consume atomically; sign inter-agent messages; test memory poisoning and tool misuse.
  https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- OWASP Prompt Injection Prevention: validate tool permissions and parameters outside model context; retrieved content and tool outputs are untrusted.
  https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html
- LangGraph fault tolerance: retries are at-least-once; external side effects require durable idempotency keys; missing ACK is UNKNOWN, not proof of failure.
  https://docs.langchain.com/oss/python/langgraph/fault-tolerance
- MCP Authorization 2025-11-25: HTTP transport requires resource/audience validation, protected-resource discovery and no token passthrough; STDIO should not blindly adopt the HTTP OAuth flow.
  https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authorization.mdx
- SQLite WAL: one writer at a time; readers may coexist; WAL depends on shared memory and is not suitable for network filesystems. Checkpoint starvation and durability settings must be considered.
  https://www.sqlite.org/wal.html
- SQLite PRAGMA: integrity_check does not detect foreign-key violations; foreign_key_check is separately required.
  https://sqlite.org/pragma.html
- Discord Gateway: Message Content is privileged and must be enabled/approved where applicable; Gateway and HTTP rate limits are distinct.
  https://github.com/discord/discord-api-docs/blob/main/developers/events/gateway.mdx

Evidence boundary: the code and test changes above are committed to the PR branch. The remaining gaps are not solved by these tests. No live remote transport, authenticated peer, production migration, Discord integration, or memory benchmark is implied.


### 2026-12-09 follow-up — discovery write-boundary correction
- Audit found both academic and community discovery `connect()` helpers still executed `sync_schema.sql` on every connection. Removed that implicit DDL; schema installation now occurs only in explicit `ensure_db()`.
- Added allowlisted `discovery.ingest` and `discovery.review` actions. Academic ingestion, candidate accept/reject, and community ingestion now invoke the local execution guard before each write transaction.
- Added four tests: academic/community connect create no tables; denied academic/community ingestion performs no database mutation.
- Initial regression run on the intermediate commit failed exactly because the academic connection helper still had one inline DDL statement. That line was removed; exact corrected head `8d448404c99cc3575d2cdbce3fee2e5d55d42c7e` Actions run #920 / `48195885796`: SUCCESS; 100 tests passed in 1.709s; Python compilation passed.
- This verifies the exercised CLI/SQLite code paths only. It does not prevent direct SQL access by another process, and the allowlist does not authenticate a human approver. OS principal is process-account attribution, not a secure multi-user boundary.
