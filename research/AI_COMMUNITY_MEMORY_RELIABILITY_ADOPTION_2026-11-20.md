# AI Community Memory Reliability Review and AUREN Adoption

Date: 2026-11-20
Status: RESEARCH / IMPLEMENTATION CANDIDATE
Scope: Public GitHub projects, issue reports, and a recent preprint. No user data used.

## Executive finding

Long-term assistant reliability is constrained less by raw storage capacity than by write-path quality, temporal conflict handling, provenance, and abstention. A semantic retriever can return a highly similar but obsolete fact. Repeated extraction can also amplify noise and duplicate memories. Therefore, memory must be treated as versioned evidence, not as a bag of timeless text snippets.

## Community evidence

### 1. OpenClaw memory architecture

Source: https://github.com/openclaw/openclaw/blob/main/docs/concepts/memory-architecture.md

The published architecture separates:
- curated core memories from episodic notes and transcripts;
- prospective intents from factual memory;
- deterministic lifecycle gates from model-based language judgment;
- trusted owner-origin facts from agent-derived, untrusted, and system-origin material.

Its documented security posture treats provenance as structured metadata, not a phrase embedded in memory text. Untrusted/system-origin material is structurally excluded from curated memory and automatic injection. Standing intents have explicit expiry, cooldown, fire budget, and lifecycle states.

AUREN adoption:
- keep factual memory and prospective intents separate;
- preserve source and origin class as structured fields;
- quarantine untrusted/system-origin facts;
- require a deterministic gate before a fact can be treated as trusted current state;
- keep trigger evaluation deterministic and side-effect-free.

Limit: these are OpenClaw's documented design claims, not independent proof that every deployment meets them.

### 2. Mem0 community issue reports

Sources:
- https://github.com/mem0ai/mem0/issues/4573
- https://github.com/mem0ai/mem0/issues/5867
- https://github.com/mem0ai/mem0/issues/4956

Issue #4573 reports a production audit of 10,134 entries, with 97.8% classified by the reporter as junk after manual and scripted review. The reported categories include repeated boot/system prompt content, heartbeat/cron noise, transient task state, duplicates, and hallucinated profiles. This is a single user's audit, not a generalizable rate for Mem0 deployments.

Issues #5867 and #4956 report ADD-only extraction accumulating contradictory versions of mutable facts and preferences rather than superseding older facts. These are issue reports and reproduce a plausible failure mode; they are not by themselves controlled benchmark results.

AUREN adoption:
- do not automatically promote every extracted sentence;
- do not store transient task state as stable user facts;
- keep mutable attributes under stable fact keys;
- preserve old versions but select the current version by explicit time semantics;
- abstain on unresolved same-time conflicts.

### 3. OpenClaw memory-lancedb issue

Source: https://github.com/openclaw/openclaw/issues/59130

The report describes "latest" queries answered from stale semantically similar memory because the retrieval path lacked recency/source provenance and did not distinguish recalled memory from a live source query.

AUREN adoption:
- distinguish valid time from record/ingestion time;
- freshness-sensitive reads must use both time dimensions;
- include source references in returned facts;
- never represent recalled context as a live lookup.

### 4. StaleBench preprint

Source: https://arxiv.org/abs/2611.19752

The preprint evaluates 892 updating facts and shows that retrieval ranking metrics can misrepresent reader accuracy when stale versions remain in context. It argues for same-fact/entity resolution on both write and read paths, and for measuring stale contamination rather than relying only on top-k retrieval scores.

AUREN adoption:
- deterministic fact keys are the first low-cost identity mechanism;
- do not infer equivalence between unrelated keys;
- later add alias/entity resolution only behind explicit confidence and ambiguity checks;
- evaluate stale-answer rate and safe abstention, not retrieval recall alone.

Limit: this is a recent preprint, not yet treated as settled consensus.

### 5. Engram benchmark

Source: https://github.com/Ubundi/engram-benchmark

Engram tests a memory-enabled agent after the original conversation context has disappeared, using a fresh session. It evaluates grounded recall, partial recall, abstention, and hallucination. Its published reference run is system- and configuration-specific; it should not be read as a universal ranking.

AUREN adoption:
- test across-session recovery, not only unit-level database correctness;
- include explicit "not present" and conflict cases;
- reward correct abstention rather than forced answers.

## Implemented in this PR

The module tools/auren_temporal_memory.py adds a standard-library SQLite ledger:
- append-only fact and event tables;
- observed_at (valid time) separate from recorded_at (transaction/knowledge time);
- explicit origin_class and source_ref;
- untrusted and system-origin facts quarantined from automatic recall;
- latest fact selected only within the same explicit fact key;
- late-arriving older observations retained as history without replacing newer state;
- same-valid-time contradictory values produce CONFLICT, not a guessed winner;
- retractions are append-only and cause abstention instead of silently falling back to an older fact;
- reads require both valid_at and known_at, enabling bitemporal reconstruction.

Trust boundary: origin_class is provided by the caller/adapter. The core validates the vocabulary and enforces query filtering, but it cannot authenticate a sender or prevent a compromised caller from falsely labeling data as owner. A production adapter must derive origin from authenticated channel metadata, never from message prose.

## Not implemented / open work

- No integration with ChatGPT's native memory or current conversation history.
- No embedding/vector retrieval or alias/entity resolution.
- No model-based extraction, consolidation, or memory promotion.
- No automatic background processing, scheduler, notifications, or external actions.
- No claim of measured improvement to GPT's weights or response quality.
- No cross-device sync or independent tamper-proof storage.
- No live user data in fixtures.

## Evaluation plan

Before any production integration, compare:
1. append-only naive history;
2. latest-write snapshot;
3. temporal fact ledger;
4. temporal ledger plus reviewed aliases;
5. hybrid temporal + lexical/vector retrieval.

Report separately:
- current-fact exact accuracy;
- historical as-of accuracy;
- stale answer rate;
- unresolved conflict rate;
- correct abstention rate;
- false abstention rate;
- provenance completeness;
- retrieval latency and storage cost.

Synthetic tests in this PR establish deterministic behavior only. They do not establish real-world memory extraction quality or end-to-end assistant performance.

## References

- OpenClaw memory architecture: https://github.com/openclaw/openclaw/blob/main/docs/concepts/memory-architecture.md
- Mem0 issue #4573: https://github.com/mem0ai/mem0/issues/4573
- Mem0 issue #5867: https://github.com/mem0ai/mem0/issues/5867
- Mem0 issue #4956: https://github.com/mem0ai/mem0/issues/4956
- OpenClaw issue #59130: https://github.com/openclaw/openclaw/issues/59130
- StaleBench: https://arxiv.org/abs/2611.19752
- Engram benchmark: https://github.com/Ubundi/engram-benchmark
