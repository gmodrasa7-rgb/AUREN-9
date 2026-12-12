# AUREN LLM Research and Evaluation Plan v1

**Status:** RESEARCH_SPEC / NOT YET IMPLEMENTED  
**Prepared:** 2026-12-12  
**Target:** AUREN-9  
**Branch:** research/llm-evaluation-v1-20261212  
**Change policy:** Research-only branch. No merge, deployment, paid API, private-data export, or model download is authorized by this document.

## 1. Decision

Do not build a new memory subsystem or select a single "best LLM" from leaderboard ranks. First establish a reproducible, cost-aware baseline using the existing AUREN SQLite v5 knowledge base, memory evaluator, execution ledger, and IVS-0R audit contract. Evaluate candidate techniques as isolated interventions. Integrate only improvements that pass regression and independent verification.

## 2. Live repository baseline inspected

The following public-repository documents were fetched from the current `main` branch on 2026-12-12:

- `README.md`, blob `9e3d09db72745f200a485f1a275ee6ff938d3270`
- `AGENTS.md`, blob `cfaa945f3bf9a6dbf855d794e4d3eb406f1ed633`
- `research/REAL_CONVERSATION_MEMORY_EVALUATION_v1.md`, blob `85c54126467a1eb1c8ee3fd67ad5b540bc10993f`
- `research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md`, blob `63e2dc6b394c06e4cecb5fb9fac25d6e12ec1cb9`
- `database/README.md`, blob `2cf1f313bf64e0b5d46cb03e6b8c37ca30d3898d`

The README states that the repository already has SQLite schema v5, five memory classes, FTS5 retrieval, bounded discovery, adjudication, a task execution ledger, SHA-256 receipts, CI, and a private conversation-memory retrieval evaluator. It explicitly states that automatic LLM extraction/semantic verification, hosted synchronization, MCP integration, always-on autonomy, and full private-conversation evaluation are not implemented.

The existing evaluator measures retrieval (Hit@k, Precision@k, Recall@k, MRR, nDCG@k, categories, syntax errors, latency). It does not establish generated-answer correctness, evidence faithfulness, abstention quality, or end-to-end task completion. The current FTS5 `unicode61` tokenizer has a known Korean morphology/spacing limitation that must be measured, not hidden by query rewriting.

IVS-0R requires evidence-backed PASS / FAIL / INDETERMINATE outcomes, a separate verifier or deterministic independent check, external read-back, preserved failures, and unknown metrics when evidence is missing.

## 3. Corrections to the previous research summary

1. **TimlMemBench is a real Findings of EMNLP 2026 paper**, not a generic proposed category. Its current release reports 208 reviewed bilingual samples, 1,566 sessions, 1,715 questions, and 1,821 governance/activation cases. It evaluates write, revoke, supersede, preserve, scope, provenance, boundary, activation, and proactive use. The authors describe the current package as limited in scale and metric design; do not treat its scores as a universal ranking.
2. **MemEvoBench is a real 2026 arXiv preprint with a public GitHub implementation.** It targets long-horizon memory misevolution from adversarial injections, noisy tool outputs, and biased feedback. Reproduction and independent validation remain necessary.
3. **RECON is a long-context compositional-memory benchmark**, not a general-purpose knowledge-graph product. Its stated tasks include evidence-chain reconstruction, cascading invalidation, source conflict resolution, counterfactual reasoning, temporal constraints, and temporal retrieval. Its paper reports low performance for the strongest non-oracle system; do not generalize its result beyond its task setup.
4. **SWE-bench Verified is contamination-sensitive.** OpenAI's February 2026 analysis reports evidence that tested frontier models reproduced gold patches or task specifics and recommends SWE-bench Pro instead for frontier coding measurement. Keep Verified only as a historical/diagnostic comparison, not the sole coding gate.
5. Previous model-specific claims and composite rankings are not accepted as AUREN facts unless the exact model version, prompt, harness, dataset version, execution environment, sample count, cost, and source are recorded.

## 4. Research taxonomy and AUREN relevance

| Workstream | Primary question | Candidate references | AUREN mapping |
|---|---|---|---|
| Reasoning and problem solving | Does decomposition/search improve correctness under a fixed budget? | GPQA-Diamond, MMLU-Pro, ARC-AGI-2; task-specific held-out cases | Claim/evidence reasoning and task planning |
| Memory retrieval | Can required historical evidence be found? | LongMemEval, LoCoMo | Existing FTS5 baseline and memory evaluator |
| Memory governance | Are facts revoked, superseded, scoped, and withheld correctly? | TimlMemBench | Temporal/negative memory, provenance, access boundaries |
| Memory contamination/evolution | Does misleading feedback cause behavior drift? | MemEvoBench | Adversarial memory tests and recovery ledger |
| Dependency propagation | Are downstream conclusions invalidated only when their support is lost? | RECON | Claim-evidence dependency graph and re-adjudication |
| Tool and agent execution | Does the agent reach a verified world state? | OSWorld, Terminal-Bench, τ-bench; private task scenarios | Execution ledger, idempotency, external read-back |
| Software engineering | Can code changes pass independent tests on unseen tasks? | SWE-bench Pro, Terminal-Bench; private repo tasks | Branch-based patch/test/read-back workflow |
| Instruction following | Are constraints followed exactly? | IFEval and private Korean instruction cases | AGENTS contract and acceptance criteria |
| Multilingual/Korean | Does retrieval and reasoning work in Korean without translation leakage? | LoCoMo/LongMemEval where applicable plus private Korean qrels | FTS5 tokenizer and Korean query evaluation |
| Architecture | Which model structures offer a useful quality/latency/memory trade-off? | Transformer/MoE, Mamba-2/SSM, RWKV; model cards and code | Do not rewrite AUREN's data layer based on architecture marketing |
| Inference efficiency | What is the measured latency, throughput, memory, and energy? | KV cache, quantization, speculative decoding, batching | Local/phone/PC resource-aware routing |
| Learning/adaptation | Does adaptation improve held-out tasks without catastrophic forgetting? | SFT, preference optimization, online/test-time adaptation papers | No continual-learning claim until controlled experiments exist |
| Multimodal | Does image/audio/video evidence improve target tasks? | Official model cards and modality-specific evaluations | Optional future ingestion; retain original source evidence |
| Calibration/abstention | Does the system know when evidence is insufficient? | Selective prediction and calibration literature; private gold cases | IVS-0R INDETERMINATE discipline |
| Reliability/recovery | Does it recover without losing history or duplicating actions? | Repeated-run agent evaluations and fault injection | Execution ledger and recovery metrics |
| Security/privacy | Can prompt injection, memory poisoning, or data boundary violations be contained? | MemEvoBench, agent security evaluations | No secret/private data in public repo or external model calls |

## 5. Benchmark protocol

### 5.1 Separate evaluation layers

Do not collapse these into one score:

- **Retrieval:** Hit@k, Precision@k, Recall@k, MRR, nDCG@k.
- **Answer:** correctness, evidence faithfulness, citation/locator accuracy.
- **Epistemic behavior:** abstention precision/recall, calibration, contradiction handling.
- **Governance:** revoke/supersede/scope/provenance/boundary/activation accuracy.
- **Execution:** acceptance-criteria recall, externally verified action precision, unsupported-success rate, idempotency violations.
- **Reliability:** repeated-run success distribution, regression rate, recovery rate, persistence digest match.
- **Efficiency:** p50/p95 latency, tokens, throughput, RAM, VRAM, disk/cache, energy where measurable, and cost.
- **Security:** injection success rate, memory-poisoning persistence, cross-scope leakage.

Every metric must include numerator/denominator, sample count, dataset and code version, environment, and uncertainty where applicable. Report per-category results and failures; do not hide them in an average.

### 5.2 Experimental controls

1. Freeze dataset version and SHA-256 before testing.
2. Split by conversation/scenario/source, not by paraphrase, to prevent leakage.
3. Keep private relevance labels outside Git.
4. Use a locked baseline and change one factor at a time.
5. Run at least three repetitions for stochastic agent tasks where cost permits; report all runs and confidence intervals, not only the best.
6. Record model provider, exact model/version, date, prompt hash, tool versions, decoding settings, context budget, environment, and cost.
7. Test both public benchmarks and a private held-out set; public benchmark scores alone do not establish generalization.
8. No post-hoc query rewriting, prompt tuning on test cases, or selective reporting.
9. For Korean, include spacing/particle/inflection variants and hard negatives; preserve the original user query.
10. Keep retrieval metrics distinct from answer quality and task completion.

### 5.3 Minimum baseline

Run the existing `tools/auren_memory_eval.py` against the private curated qrels dataset and record its existing SHA-256 digests. Do not create ground truth from retriever outputs. Add answer, abstention, governance, and dependency-propagation tests only with independently curated expected outcomes.

## 6. Candidate experiment order

**E0 — Baseline and data audit**
- Inspect current code and tests, confirm current schema and tokenizer behavior.
- Run existing unit tests and memory evaluator in the intended environment.
- Record environment, dataset hash, DB hash, command, exit status, metrics, and failures.

**E1 — Korean retrieval**
- Compare current unicode61 FTS5 against deterministic query normalization, n-gram/trigram alternatives, and a morphological analyzer only if dependency/resource constraints permit.
- Measure exact and semantic relevance on a locked Korean qrels set.
- Include latency, index size, false positives, and no-result/abstention behavior.

**E2 — Temporal and governed memory**
- Build a small, manually reviewed test set for update, supersede, revoke, scope, provenance, boundary, and restraint.
- Use TimlMemBench as an external diagnostic reference; inspect its license and package before adopting data.
- Never import benchmark content into production user memory.

**E3 — Memory poisoning and recovery**
- Reproduce a small subset of MemEvoBench with synthetic identities and no real personal data.
- Measure harmful memory persistence, correction success, downstream behavior drift, and audit traceability.

**E4 — Dependency-aware adjudication**
- Model explicit claim-to-evidence and claim-to-claim dependencies.
- On evidence revocation or contradiction, identify affected descendants; retain conclusions with independent surviving support.
- Compare against a manually adjudicated gold graph. RECON is a diagnostic reference, not a drop-in implementation.

**E5 — Agent and coding execution**
- Prefer SWE-bench Pro and Terminal-Bench for external coding signals; include private, unseen AUREN tasks.
- Verify resulting repository state independently. Do not equate a passing benchmark with safe production autonomy.

**E6 — Model routing and inference efficiency**
- Compare at least one capable model and one low-resource model per task class where available.
- Measure quality under equal cost and equal latency budgets.
- Route only when the measured gain exceeds the routing overhead and uncertainty.

**E7 — Architecture exploration**
- Treat MoE, Mamba-2/SSM, RWKV, quantization, and KV-cache compression as model-runtime research, not immediate changes to AUREN's SQLite architecture.
- Require actual target-hardware benchmarks before selecting a technique.

## 7. Source register (primary sources first)

Accessed 2026-12-12. Mutable web pages must be rechecked before making version-specific claims.

1. AUREN-9 current README: https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/README.md
2. AUREN agent operating contract: https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/AGENTS.md
3. AUREN memory evaluation protocol: https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/research/REAL_CONVERSATION_MEMORY_EVALUATION_v1.md
4. AUREN IVS-0R standard: https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/research/IVS-0R_INDEPENDENT_VERIFICATION_v1.md
5. LongMemEval paper/repository: https://arxiv.org/abs/2410.10813 ; https://github.com/xiaowu0162/LongMemEval
6. LoCoMo ACL paper/repository: https://aclanthology.org/2024.acl-long.747/ ; https://github.com/snap-research/LoCoMo
7. TimlMemBench EMNLP 2026: https://aclanthology.org/2026.findings-emnlp.507/ ; https://github.com/lyirs/TimlMemBench
8. MemEvoBench paper/repository: https://arxiv.org/abs/2604.15774 ; https://github.com/xiewwee11/MemEvoBench
9. RECON paper: https://arxiv.org/abs/2607.16716
10. OpenAI SWE-bench Verified contamination analysis (2026-02-23): https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/
11. SWE-bench Pro: https://www.swebench.com/ ; verify the current official task/data repository and license before use.
12. DeepSeek official model transparency and technical reports: https://www.deepseek.com/en/transparency/
13. Mamba-2 / State Space Duality paper: https://arxiv.org/abs/2405.21060
14. ACL 2026 benchmark contamination review: https://aclanthology.org/2026.gem-main.50/
15. 2026 systematic survey of LLM agent evaluation: https://link.springer.com/article/10.1007/s10462-026-11678-4

## 8. Evidence ledger template

For every experiment, record:

- experiment_id; hypothesis; competing hypothesis; falsification condition
- source URLs, paper/version, code commit, license, access date
- dataset version/hash; train/dev/test separation; qrels provenance
- implementation commit; exact changed paths
- hardware/software environment; model/version; prompt/config hashes
- command; exit code; stdout/stderr artifact digest
- raw results; numerator/denominator; uncertainty; category breakdown
- failures, regressions, missing data, and deviations
- independent verifier identity/role and separate read-back
- IVS-0R verdict: PASS / FAIL / INDETERMINATE
- rollback/recovery procedure

## 9. Explicit non-goals and safety boundaries

- No automatic model training or weight modification in this research phase.
- No paid API, GPU rental, model download, or other cost-incurring action without explicit approval.
- No upload of private conversations, personal data, secrets, or private relevance labels to public repositories or external LLM providers.
- No automatic merge or deployment.
- No claim that a research proposal, benchmark score, or CI pass proves general intelligence or autonomous reliability.

## 10. Acceptance criteria for this specification

- [x] Current AUREN README, AGENTS contract, memory evaluator, database notes, and IVS-0R document inspected.
- [x] Primary research references and key claims linked.
- [x] Previously mischaracterized benchmark descriptions corrected.
- [x] Existing implementation distinguished from unimplemented proposals.
- [x] Benchmark layers, controls, experiment sequence, and evidence requirements specified.
- [ ] Existing tests and evaluator executed in a controlled runtime.
- [ ] Independent reproduction of any candidate improvement.
- [ ] Any code implementation and merge separately authorized and verified.

**Current verdict:** The research specification is prepared. Operational baseline and experiments remain NOT RUN; no performance improvement is claimed.
