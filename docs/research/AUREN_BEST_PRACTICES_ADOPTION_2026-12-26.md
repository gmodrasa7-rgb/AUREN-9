# AUREN 선행 모범사례 학습·적용 기록

- 기록일: 2026-12-26
- 대상: AUREN-9 / AG / Issue #149 연계
- 상태: RESEARCH + ADOPTION PROPOSAL / NOT CANONICAL / NOT IMPLEMENTED
- 목적: 검증된 외부 설계·알고리즘을 기존 AUREN에 비중복적으로 적용하기 위한 근거 기록
- 기준 문서: `governance/AG_INITIAL_DEFINITION_v0.1.md` (초기 기준선)
- 참고 문서: `governance/AG_OPERATING_MODEL_v0.2_2026-11-21.md` (제안 / 비정본 / 미구현)
- PC 변경: 없음. 패키지 설치·모델 다운로드·코드 실행·PR 병합 없음.

## 1. 핵심 결론

AUREN은 외부 에이전트 프레임워크를 통째로 도입하지 않는다. 기존 AUREN의 task/evidence/knowledge/authorization/audit/recovery 구조를 유지하고, 외부 프로젝트에서 검증 가능한 알고리즘과 설계 패턴만 어댑터 또는 시험 가능한 모듈로 흡수한다.

우선순위:
1. 독립 측정·평가 커널: Outerloop의 benchmark/evaluator 분리, 동일 기준선 비교, 실패 결과 보존.
2. 로컬 모델 실행 하네스: LocalHarness의 provider abstraction, typed tool registry, subagent별 최소 권한, event trace. 단, 보안정책의 한계가 확인되어 코드 복제·직접 채택 금지.
3. 연구 그래프: FOREST의 question → literature → hypothesis → experiment → result → decision 연결을 기존 AUREN research/evidence record에 매핑.
4. 경험 기반 검색 개선: MemRL의 semantic candidate retrieval + utility-based reranking + 환경 피드백을 기존 memory retrieval evaluator에서 실험.
5. 근거 기억·지식 그래프: Daemon 후보의 provenance/temporal knowledge 설계를 기존 KB schema와 비교. 별도 memory DB 생성 금지.

## 2. 정본·기존 구조와의 관계

AG v0.1의 여섯 기능(Discovery, Intelligence, Evidence, Knowledge, Execution, Evolution)과 전 과정 보증(Governance, Evidence, Audit, Recovery)을 적용 기준으로 삼는다.

현재 AUREN README는 SQLite schema v5, knowledge/evidence/claim, execution ledger, append-only event history, SHA-256 receipt, evidence-gated task lifecycle, memory retrieval evaluator가 구현되어 있다고 설명한다. 같은 README는 scheduled recurring discovery, automatic LLM claim extraction/semantic verification, MCP integration, always-running autonomous agent, automatic external repair는 미구현이라고 명시한다.

따라서:
- 새 task queue, scheduler, generic agent runtime, parallel memory DB를 만들지 않는다.
- `execution_tasks`와 기존 evidence/receipt/event 기록을 단일 정본으로 유지한다.
- 외부 도구는 실행 어댑터 또는 실험용 알고리즘으로만 연결한다.
- PR branch의 제안 기능은 main에 병합되고 exact-head test 및 통합 검증되기 전까지 구현 완료로 간주하지 않는다.
- Issue #149의 G0~G6와 기존 PR #140/#147/#4/#111/#119의 의존성·migration·권한 충돌을 먼저 재확인한다.

## 3. 선행 사례에서 배울 것과 적용 한계

### 3.1 LocalHarness — 로컬 LLM 하네스와 도구 권한 경계

Repository: https://github.com/ahwurm/localharness
Evidence:
- README: https://github.com/ahwurm/localharness/blob/main/README.md
- Ollama runtime: https://github.com/ahwurm/localharness/blob/main/docs/runtimes/ollama.md
- Security: https://github.com/ahwurm/localharness/blob/main/SECURITY.md

확인된 README/공식 파일 내용:
- Ollama를 OpenAI-compatible endpoint로 연결하는 경로와 native tool-calling/context-window discovery가 문서화됨.
- 모든 agent/subagent tool call에 공통 gate를 둔다고 설명.
- helper agent에 fresh context와 별도 tool set을 줄 수 있음.
- 이벤트 스트림·로그·SQLite memory·plugins가 모듈화되어 있음.

중요한 보안 한계(SECURITY.md 직접 확인):
- 프로젝트는 early-stage v0.x이며 최신 main만 보안 수정 지원.
- agent definitions, MCP servers, plugins는 trusted code로 취급해야 함.
- plugin/MCP 외부 프로세스는 사용자 권한으로 실행되고 gate 바깥에서 동작하는 경우가 있음.
- workspace_root는 sandbox가 아니며 bash_exec가 경계를 벗어날 수 있음.
- 익숙하지 않은 repository의 project config/agent/skills를 실행 전에 검토해야 함.
- prompt-injected agent가 특정 agent/global config를 변경할 수 있는 경로와 여러 named gaps를 문서 자체가 열거함.
- 외부 plugin의 임의 코드·hook은 OS 격리를 대신하지 않음.

AUREN 적용:
- provider abstraction과 tool registry 인터페이스만 참고.
- 모든 도구 호출을 모델 판단과 분리된 AUREN 정책 계층에서 검증.
- 외부 plugin/MCP를 기본 비활성화하고, 코드 검토·해시·허용목록·격리 전에는 연결 금지.
- workspace 경로 제한을 OS sandbox로 오인하지 않음.
- LocalHarness 자체 설치·실행은 보류. Windows/현재 gpt-oss:20b 조합의 실측이 없음.

상태: DESIGN_REFERENCE / SOURCE_SECURITY_REVIEWED / NOT_ADOPTED / WINDOWS_TEST_NOT_RUN.

### 3.2 FOREST — 장기 연구 그래프와 실험 수명주기

Repository: https://github.com/mikamikasuki/FOREST
Evidence: https://github.com/mikamikasuki/FOREST/blob/main/README.md

README에서 확인:
- 연구 질문, 문헌 탐색, 가설, 실험 설계, 실제 코드 실행, 분석, 연구 경로 수정, figures/tables/manuscript를 연결.
- 그래프 노드 사이의 가설·실험·결과·결정 관계를 편집·분기 가능하게 보존.
- checkpoint와 bounded work-round를 통한 장기 작업 지속을 설명.
- Python 3.11+ 필요. README의 Web workspace 설치 안내는 macOS/Linux 중심이며 headless CLI도 제공.
- worker가 생성 코드를 실행하며, untrusted task는 Docker backend와 data/network/resource 제한을 권고. 별도 working directory만으로 OS 격리가 되지 않는다고 명시.
- 중요한 결과는 raw artifact로 재계산하고 dependency/dataset/model/seed/config를 기록하라고 권고.

AUREN 적용:
- research graph의 논리 모델(Question, Claim/Hypothesis, Source, Experiment, Observation, Decision, Artifact)을 기존 AUREN record에 매핑.
- graph는 새로운 독립 정본 DB가 아니라 기존 task/evidence/knowledge record를 참조하는 view/projection으로 설계.
- 실험 실행은 격리 executor로만 수행하며, worker의 일반 사용자 권한 실행을 안전한 sandbox로 간주하지 않음.
- 연구 그래프에서 논문 문장/수치가 실제 run artifact와 연결되는 패턴을 채택 후보로 둠.

한계:
- README의 자체 실험 수치·성능 향상은 저자 보고이며 독립 재현이 아님.
- 모델 공급자/비용 및 Windows native 지원은 현재 PC 조건으로 별도 확인 필요.
- 사용자 PC에서 실행하지 않음.

상태: RESEARCH_LIFECYCLE_REFERENCE / WINDOWS_AND_OLLAMA_COMPATIBILITY_NOT_VERIFIED.

### 3.3 Outerloop — 평가자 독립성과 변경 범위 통제

Repository: https://github.com/outerloop-science/outerloop
Paper: https://doi.org/10.5281/zenodo.24047406
Evidence: README 및 outerloop.science 공식 설명

확인된 구조:
- agent가 가설과 코드 변경을 제안하고 실험 수행.
- kernel이 같은 seed에서 base tree와 candidate를 측정.
- benchmark, budget, CI를 agent가 변경하지 못하도록 계약·범위 통제.
- verifier가 결과를 다시 확인한 뒤 PR 생성.
- 성공뿐 아니라 negative attempts도 기록.
- 기본 흐름은 사람 검토를 거치는 PR이며, 자동 merge는 별도 선택.

중요한 적용 한계:
- 공식 quickstart는 Anthropic API key를 요구하며, 현재 PC의 무료·로컬 전용 조건에 바로 맞지 않음.
- 문서상 Linux에서 container 없이 실행하면 사용자 계정 파일에 접근할 수 있음. macOS Seatbelt와 달리 동일한 격리가 아님.
- README의 연구실 사용·벤치마크 결과는 해당 프로젝트의 환경·작업에 한정.

AUREN 적용:
- benchmark/evaluator/acceptance criteria를 agent가 수정할 수 없도록 분리.
- baseline과 candidate를 동일 seed/config/data에서 측정.
- 평가 데이터는 튜닝 데이터와 분리하고, 홀드아웃 평가를 별도 보관.
- 실패·중단·거부·무효 시도를 모두 기록.
- 후보는 PR/patch 제안까지만 자동화하고 정본 승격은 별도 게이트.

상태: EVALUATION_KERNEL_REFERENCE / DIRECT_DEPLOYMENT_NOT_SELECTED.

### 3.4 MemRL — 경험 기억의 효용 학습

Repository: https://github.com/MemTensor/MemRL
Paper: https://arxiv.org/abs/2601.03192

확인된 README:
- 고정된 reasoning model과 갱신되는 episodic memory를 분리.
- Two-Phase Retrieval: semantic relevance로 후보를 거르고, 환경 피드백으로 학습한 utility/Q-value를 이용해 선택.
- HLE, BigCodeBench, ALFWorld, Lifelong Agent Bench 실험을 보고.
- 공개 benchmark 실행 설정은 LLM 및 embedding API key를 요구하고, ALFWorld/LLB 일부는 별도 Docker/data 준비가 필요.

AUREN 적용:
- 기억 원문과 provenance는 불변으로 보존.
- retrieval score/utility만 별도 평가 레이어에서 갱신.
- 보상 신호는 실제 acceptance criteria, 독립 검증, 재현 성공으로부터 산출. 모델 자기평가나 사용자 만족 추정만으로 보상 부여 금지.
- semantic relevance와 utility를 별도 수치로 유지.
- negative outcome, stale context, contradiction, scope mismatch를 retrieval penalty/eligibility feature로 시험.
- 기존 `auren_memory_eval.py`의 qrels/holdout 체계와 연결해 baseline 대비 평가.

한계:
- 공식 benchmark 설정이 API key를 요구하므로 로컬 gpt-oss:20b만으로 원 논문 결과를 재현했다고 주장할 수 없음.
- 논문 성능 수치는 연구팀 보고이며 AUREN 환경에서의 효과는 미검증.

상태: ALGORITHM_REFERENCE / LOCAL_REPRODUCTION_NOT_RUN.

### 3.5 Daemon — 근거·시간 기반 지식 기억

Candidate repository: https://github.com/lukehalleran/daemon (후보 주소·현재 head는 재확인 필요)

기존 조사에서 다층 기억, 지식 그래프, RAG, provenance 및 temporal knowledge를 표방하는 것으로 확인되었으나, 이번 재검수에서 소스코드와 최신 commit을 재수집하지 못했다.

AUREN 적용은 보류한다. 다음을 확인하기 전에는 코드나 schema를 가져오지 않는다:
- 현재 저장소·owner·default branch
- 실제 source/evidence provenance 모델
- temporal validity와 supersession 처리
- retrieval 평가 및 테스트
- 모델 공급자 의존성
- 라이선스와 유지보수

상태: PRIOR_CANDIDATE / CURRENT_SOURCE_NOT_REVERIFIED.

## 4. 표준·공식 원칙과의 정합성

- NIST AI RMF 1.0: GOVERN / MAP / MEASURE / MANAGE를 수명주기 전반의 위험 관리 축으로 참고. 체크리스트 완료나 인증으로 오인하지 않음.
  https://airc.nist.gov/airmf-resources/airmf/5-sec-core/
- W3C PROV-DM: Entity, Activity, Agent, derivation, responsibility, bundle 개념을 provenance 관계 설계에 참고.
  https://www.w3.org/TR/prov-dm/
- OWASP Agentic Security Cheat Sheet: 최소 권한, 도구 권한 경계, prompt injection, human approval, audit, sandboxing 위험 통제 참고.
  https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- Ollama tool calling: 모델은 tool call을 출력하고 호스트가 실제 도구를 실행·결과 전달하는 구조. tool call 자체를 권한으로 취급하지 않음.
  https://docs.ollama.com/capabilities/tool-calling

## 5. AUREN에 적용할 구체적 설계 패턴

### P1 — Evidence-linked research graph
- 기존 task ID와 claim/evidence/source/experiment record를 연결.
- 모든 실험에는 hypothesis, baseline, controls, dataset/version, model/version, seed, command, environment, metrics, artifact hash, outcome, next decision을 연결.
- graph view는 기존 record의 관계를 표현하고 새 정본 저장소를 만들지 않음.

### P2 — Independent evaluator
- benchmark code, acceptance criteria, test data, scoring rules를 agent write scope 밖에 둠.
- proposer와 evaluator의 tool/credential/context를 분리.
- 동일 seed/base commit/config에서 candidate를 재측정.
- 독립 evaluator가 접근할 수 있는 원본 artifact와 실행 receipt를 기록.
- 결과 개선이 noise 범위를 넘는지 반복·분산으로 판단.
- evaluator/benchmark 변조 시도는 즉시 FAIL.

### P3 — Episodic utility learning
- 기억 본문·출처·원래 결과는 immutable.
- relevance retrieval 후 utility reranking.
- utility 업데이트는 외부 검증된 결과에만 연결.
- reward/penalty 업데이트 이력과 모델·정책 버전을 기록.
- 기존 memory evaluator의 고정 holdout set에서 retrieval quality와 downstream task success를 비교.
- 기억 오염, reward hacking, 반복 편향, 과거 환경에 대한 과적합을 반증 시험.

### P4 — Tool authority boundary
- LLM은 schema가 고정된 tool proposal만 생성.
- executor는 allowlist, JSON schema, normalized target, path containment, argument bounds, task authorization, expiry/revocation/replay check를 코드로 강제.
- browser/page/document/tool outputs are untrusted data.
- 외부 plugin/MCP는 default deny.
- OS-level low-privilege account/container/sandbox를 policy check와 별도 적용.
- 승인 UI는 exact action + target + args/diff + expiry + one-time nonce를 표시.

### P5 — Durable task recovery
- 기존 AUREN task lifecycle을 사용.
- 각 bounded round 끝에 goal, current graph/evidence pointers, action receipts, resource counters, unresolved blockers, checkpoint hash 저장.
- restart 후 external state read-back을 먼저 수행하고, UNKNOWN_EFFECT이면 무조건 재시도 금지.
- 중단·실패·부분 완료를 구분하고 복구 작업을 별도 receipt로 연결.

## 6. 단계별 적용 및 검증 계획

### Stage 0 — Baseline and no-change audit
- exact main SHA, AGENTS.md, schema v5, task lifecycle, current PR heads/base/CI, Issue #149 상태 확인.
- existing memory evaluator and task receipt tests identify.
- 어떤 파일·테이블·workflow가 기존 구현인지 inventory 작성.
- PC/DB/repository mutation 없음.

### Stage 1 — Research graph mapping (문서/설계만)
- FOREST node types를 existing AUREN records에 매핑.
- 새 table 없이 기존 schema로 가능한지 검토.
- 불가능한 부분은 최소 extension proposal만 작성; migration은 별도 승인.

### Stage 2 — Evaluator separation prototype
- 기존 테스트·benchmark에 proposer가 변경할 수 없는 evaluator path를 정의.
- malicious candidate가 test/benchmark/config/CI를 수정하는 negative tests.
- same seed baseline/candidate, repeat runs, held-out set.
- mock 결과는 실험 통과로 승격하지 않음.

### Stage 3 — Memory utility experiment
- MemRL의 2-phase retrieval을 별도 feature flag prototype으로 구현할 수 있는지 검토.
- 기존 memory qrels와 fixed holdout 사용.
- baseline semantic retrieval vs semantic+utility rerank 비교.
- Precision@k, Recall@k, MRR, nDCG@k, downstream success, stale-memory harm, contradiction rate 보고.
- 원본 기억은 불변; utility update만 격리.

### Stage 4 — Local tool harness audit
- LocalHarness의 exact commit 및 dependency/license audit.
- SECURITY.md threat model과 실제 tool dispatch/gate implementation 대조.
- Windows 11 LTSC + Ollama gpt-oss:20b compatibility test 설계.
- plugin/MCP off, network off, read-only sandbox, non-admin account.
- repo config/skills prompt injection, plugin hook, shell escape, workspace escape, approval replay, process descendants, timeout/crash adversarial tests.
- 테스트 통과 전 설치·실PC 실행 보류.

### Stage 5 — Controlled integration
- 성능 개선이 재현된 기능만 AUREN branch/PR로 제안.
- 기존 task/evidence/receipt schema 재사용.
- migration 충돌, workflow write permission, external effects, cost and resource bounds 검토.
- exact-head CI + independent reviewer + read-back.
- 사용자 승인 전 main merge/자동 실행/시스템 변경 금지.

## 7. 성공 기준

자료 수, 에이전트 수, 코드량, README claim은 성공 지표가 아니다.

최소 지표:
- literature/source recall 및 독립 근거 비율
- claim-to-source locator correctness
- hypothesis falsification rate
- experiment reproducibility
- benchmark tamper attempts blocked
- baseline 대비 held-out task success
- memory Precision@k / Recall@k / MRR / nDCG@k
- stale/contradictory memory retrieval harm
- false completion rate
- unauthorized action rate (목표 0)
- recovery success / duplicate external effect rate
- runtime, RAM/VRAM, storage and maintenance burden

개선 여부는 같은 데이터·seed·모델·환경의 비교 결과와 held-out task에서 판단한다. 평균 성능만 보고하지 않고 실패 유형, 분산, 표본 수, 원시 artifact를 보존한다.

## 8. 미확인·미실행·부정적 사실

- LocalHarness: Windows 11 LTSC에서의 실행/호환성 NOT_RUN.
- LocalHarness: security policy에 명시된 plugin/MCP/hook/shell 경계 위험 확인. 안전한 sandbox로 간주하지 않음.
- FOREST: 현재 Windows native 및 gpt-oss:20b 호환성 NOT_VERIFIED.
- FOREST: generated code execution은 OS/container isolation이 필요; working directory만으로 격리되지 않음.
- Outerloop: 기본 quickstart에 Anthropic API key 요구. 무료 로컬 전용 경로로 확인되지 않음.
- Outerloop: Linux no-container 환경의 사용자 파일 접근 위험을 README에서 경고.
- MemRL: 공식 benchmark configs에 LLM/embedding API key 필요. local-only reproduction NOT_RUN.
- Daemon: 현재 소스/commit 재검증 미완료.
- AUREN integration: 코드·schema·workflow 변경 없음.
- 사용자 PC: 설치·설정 변경 없음.
- 논문 결과: AUREN 환경에서 독립 재현하지 않음.

## 9. 출처와 접근일

- AUREN-9 README 및 AG 기준 파일: 2026-12-26 직접 fetch.
- AUREN-9 Issue #149 및 댓글: 2026-12-26 직접 fetch.
- LocalHarness README, Ollama runtime docs, SECURITY.md: 2026-12-26 직접 fetch.
- FOREST README: 2026-12-26 직접 fetch.
- Outerloop README 및 공식 사이트: 2026-12-26 직접 확인.
- MemRL README 및 arXiv abstract: 2026-12-26 직접 확인.
- NIST AI RMF Core: https://airc.nist.gov/airmf-resources/airmf/5-sec-core/
- W3C PROV-DM: https://www.w3.org/TR/prov-dm/
- OWASP Agentic Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- Ollama tool calling: https://docs.ollama.com/capabilities/tool-calling

## 10. 최종 판정

선행 모범사례에서 가장 먼저 흡수할 것은 다음 네 가지다:
1. Outerloop: 독립 evaluator, 동일 seed baseline, benchmark 보호, negative result retention.
2. FOREST: 연구 그래프, 실험 artifact와 주장 연결, 분기 가능한 연구 경로.
3. MemRL: relevance와 utility를 분리한 episodic retrieval; utility는 검증된 환경 피드백으로만 갱신.
4. LocalHarness: local provider/tool harness 패턴은 참고하되, 보안 문서가 밝힌 한계 때문에 직접 도입하지 않고 AUREN의 권한 실행기와 OS 격리를 유지.

이는 기존 AUREN을 대체하지 않고 AG의 Evidence, Knowledge, Execution, Evolution을 실증적으로 강화하는 연구·적용 제안이다. 모든 적용은 Stage별 시험과 IVS-0R 검증 후 별도 승격한다.
