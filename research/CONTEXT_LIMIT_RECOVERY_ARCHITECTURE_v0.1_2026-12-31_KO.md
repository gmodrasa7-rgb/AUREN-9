# 컨텍스트 한계 회복 아키텍처 v0.1

- 작성일: 2026-12-31 KST
- 상태: RESEARCH PROPOSAL / NOT IMPLEMENTED
- 대상: AUREN-9의 ChatGPT 장기 연구 연속성 및 대화 컨텍스트 회복
- 기준 브랜치: fix/conversation-memory-recovery
- 기준 head: 111a827cded91f81b825c3e91e6dd388e2374c72
- 정본 변경: 없음
- 개인정보: 공개 저장소에는 개인 대화 원문·가족·건강·금융 정보 미포함

## 1. 요약 판단

컨텍스트 창의 물리적 크기를 무한히 늘리는 접근보다, 제한된 활성 컨텍스트에 현재 과제에 필요한 근거만 선택적으로 조립하는 외부 기억·검색·검증 계층이 실현 가능성이 높다.

문제는 세 가지로 분리한다.
1. 용량 한계: 한 번의 추론에 포함할 수 있는 토큰 수 제한.
2. 이용 한계: 긴 컨텍스트에서 관련 정보의 위치·분산·간섭으로 실제 활용 성능이 저하.
3. 연속성 한계: 과거 사실·결정·수정·실패·미완료 작업을 올바른 출처·시점·상태와 함께 회수하지 못함.

핵심 설계는 **외부 장기기억 + 과제별 작업기억 + 근거 기반 컨텍스트 조립 + 명시적 재개 체크포인트**다. 이는 모델의 가중치나 실제 context window를 확장하지 않지만, 장기 연구에서 사용할 수 있는 정보 범위와 재개 신뢰도를 확장한다.

## 2. 기존 AUREN 구현 상태 회수

### 2.1 main에서 확인한 구현

AUREN-9 README와 main의 schema/evaluator를 읽었다.
- SQLite 기반 지식베이스와 FTS5 검색.
- sources, claims, evidence, memory_items, decisions, tasks, evaluations, change_events, source_candidates, ingestion_runs 및 adjudications.
- 기억 유형: SEMANTIC, EPISODIC, PROCEDURAL, NEGATIVE, TEMPORAL.
- private conversation retrieval evaluator: Hit@k, Precision@k, Recall@k, MRR, nDCG@k, category metrics, latency, DB/dataset SHA-256.
- Google Drive persistence는 수동 Colab workflow. 자동 ChatGPT 동기화는 미구현.
- 자동 LLM 지식 추출·의미/NLI 검증, MCP 통합, 상시 자율 에이전트는 미구현.

### 2.2 기존 PR #45 회수

PR: https://github.com/gmodrasa7-rgb/AUREN-9/pull/45
Branch: fix/conversation-memory-recovery
Head: 111a827cded91f81b825c3e91e6dd388e2374c72
State: OPEN
- read-only recovery CLI: FTS5 후 bounded LIKE fallback.
- memory/claim/source 검색 결과의 메타데이터 및 연결 evidence 반환.
- read-only 및 입력 검증 테스트 4개.
- memory_items에 원본 conversation/session/file pointer가 없다는 provenance gap을 명시.
- PR 설명상 CI 미확인. 현재 조회한 commit status는 pending, status entry 0개. PASS로 간주하지 않는다.
- PR #45는 자동 ChatGPT retrieval/injection이나 AG 상시 실행을 구현하지 않았다.

### 2.3 이미 알려진 결함

1. memory_items 원본 출처·대화 세션 연결이 불충분하다.
2. retrieval은 lexical FTS5/LIKE이며 한국어 형태소·동의어·패러프레이즈 회수 성능이 미측정이다.
3. 검색 결과가 현재 유효한 결론인지, 과거/폐기/대체된 정보인지 자동으로 안전하게 판단할 메타데이터와 충돌 해결이 부족하다.
4. 응답 시점 자동 retrieval/injection이 없다.
5. GitHub 정본, private SQLite/Drive, ChatGPT 대화 사이의 자동 동기화가 없다.
6. 검색 성공은 답변 정확성이나 근거 충실성의 증거가 아니다.

## 3. 선행연구와 설계 시사점

### 3.1 LongMemEval (ICLR 2025)
- 500개 질문, 다섯 능력: 정보 추출, 다중 세션 추론, 시간 추론, 지식 갱신, 답변 보류.
- 기억 파이프라인을 indexing, retrieval, reading으로 구분.
- 세션 분해, fact-augmented key expansion, time-aware query expansion을 제안.
- 시사점: AUREN의 검색 정확도만 보지 말고 시간·갱신·보류를 함께 평가해야 한다.
- https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html
- https://github.com/xiaowu0162/LongMemEval

### 3.2 Lost in the Middle (TACL 2024)
- 관련 정보가 긴 입력의 중간에 위치할 때 모델 성능이 저하될 수 있음.
- 시사점: 모든 기록을 프롬프트에 넣지 말고 관련 근거를 소수의 명시적 단위로 구성한다.
- https://aclanthology.org/2024.tacl-1.9/

### 3.3 RULER (COLM 2024)
- 단순 needle-in-a-haystack은 장문맥 능력을 충분히 측정하지 못함.
- 다중 단계 추적과 집계 등 더 복잡한 과제를 평가해야 함.
- 시사점: 컨텍스트 복구 시험에 단순 키워드 회수뿐 아니라 여러 기록을 연결하는 연구 계보·시간 변경·충돌 문제를 포함한다.
- https://proceedings.colm.cc/paper_files/paper/2024/hash/563cd8e6a76b01405ad96dde77f0f073-Abstract-Conference.html

### 3.4 MemGPT (2023)
- OS의 계층형 메모리와 paging 개념을 사용해 제한된 활성 컨텍스트와 외부 저장소 사이에서 정보를 이동.
- 시사점: 활성 컨텍스트와 외부 기억의 계층 분리.
- https://arxiv.org/abs/2310.08560

### 3.5 MemoryOS (EMNLP 2025)
- 단기·중기·장기 기억과 저장·갱신·검색·생성 모듈을 구분.
- 시사점: 대화 단위 기록을 프로젝트·절차·장기 사실로 승격하는 정책 필요.
- https://aclanthology.org/2025.emnlp-main.1318/

### 3.6 A-MEM (NeurIPS 2025)
- 기억 노트를 구조화하고 관련 기억 간 연결을 동적으로 생성·갱신하는 방식.
- 시사점: 장기적으로 memory graph를 검토할 수 있지만, 현재 AUREN의 관계형 DB와 provenance가 충분히 정리되기 전 별도 그래프 DB를 추가하지 않는다.
- https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html

### 3.7 LongMemEval-V2 (2026)
- 웹 에이전트의 장기 경험을 대상으로 451개 질문, 최대 115M 토큰의 trajectory history, workflow·환경 함정·상태 변화 등 평가.
- compact evidence retrieval과 downstream reader를 분리하고 정확도·지연을 함께 평가.
- 시사점: AUREN의 향후 Windows/웹 에이전트 경험 기억에 적용 가능. 현재 대화 기억 문제와 동일한 벤치마크로 혼동하지 않는다.
- https://arxiv.org/abs/2605.12493
- https://github.com/xiaowu0162/LongMemEval-V2

## 4. 제안 아키텍처

### Tier 0 — 활성 컨텍스트 (현재 추론에 직접 주입)
최소한의 안정 정보만 유지한다.
- 현재 목표와 사용자의 명시적 제약
- 현재 진행 중인 과제와 하위 단계
- 핵심 결정·금지사항·최신 상태
- 미완료/차단/다음 행동
- 근거가 있는 정본 링크

이 계층은 전체 이력의 요약본이 아니라 현재 과제에 필요한 실행용 working set이다.

### Tier 1 — 과제 재개 캡슐 (Task Continuity Capsule)
각 연구/개발 작업마다 별도 캡슐을 둔다.
- task_id, project_id, canonical_repo, branch, PR, commit SHA
- 목표·범위·승인 경계
- 현재 결론과 epistemic status
- 결정 이력 및 변경 이유
- 성공·실패·반례·NOT_RUN·BLOCKED
- 마지막 검증 결과와 검증 범위
- 관련 원본·파일·라인·해시
- 다음 단일 행동과 선행조건

캡슐은 사람이 읽을 수 있고 기계가 파싱 가능한 Markdown + JSON front matter 또는 동등한 구조를 사용한다. 별도 복제 정본을 만들지 말고 원본 문서에 대한 링크/ID를 저장한다.

### Tier 2 — 프로젝트 지식 인덱스
- START_HERE → INDEX → current artifact 구조.
- 각 프로젝트의 최신 정본·현재 브랜치·열린 PR·체크포인트.
- 핵심 용어·별칭·한국어/영어 변형.
- 프로젝트 간 의존관계와 변경 영향.
- 원본은 각 프로젝트 저장소에 두고 통합 인덱스는 포인터만 보유.

### Tier 3 — 구조화 장기 기억
기존 다섯 유형을 유지한다.
- SEMANTIC: 안정적 사실·정의·선호.
- EPISODIC: 특정 세션/사건/실행.
- PROCEDURAL: 성공한 절차와 재현 방법.
- NEGATIVE: 실패, 금지된 접근, 반례, 재발 방지.
- TEMPORAL: 유효 기간, 변경, 폐기, 대체 이력.

각 기억 항목에 최소한 다음 provenance를 연결한다.
- source_id / conversation_id / session_id / artifact_id
- source_type 및 원본 URI 또는 private locator
- source hash / imported_at / observed_at
- author_role (user/assistant/tool/external)
- confidence rationale / epistemic status
- valid_from / valid_until / supersedes / superseded_by
- privacy scope / access policy

원본 대화 전체를 GitHub 공개 저장소에 복사하지 않는다. 개인 원문과 relevance labels는 private local/Drive에 둔다.

### Tier 4 — 원본 기록·증거 저장소
- 원본 대화 export, 문서, 코드, 실행 로그, 테스트 결과.
- 내용 해시 및 버전 이력.
- 요약이나 추출 사실은 원본을 대체하지 않음.
- GitHub는 공개 연구 정본·코드·비민감 체크포인트, private Drive/SQLite는 개인 데이터와 전체 원본을 보관.

## 5. Retrieval 및 Context Assembly 파이프라인

1. Intent/Task classification: 질문, 프로젝트, 현재 과제, 작업 유형 식별.
2. Referent resolution: 약어·별칭·"그것/이전 결과"의 참조를 해결.
3. Source-of-truth routing: 개인 기억, AUREN DB, GitHub 정본, 외부 논문 중 권위 있는 저장소 선택.
4. Query expansion: 한국어 형태·띄어쓰기·조사 변형, 영어 용어, 프로젝트 alias, exact IDs를 확장.
5. Candidate retrieval: 현행 FTS5 baseline + metadata filters. 이후 독립 benchmark가 확인되면 lexical + semantic + entity/temporal retrieval을 비교.
6. Reranking: exact identifier, source authority, validity, recency, task relevance, evidence strength를 각각 기록. 초기에는 설명 가능한 rule-based ranking을 사용하고 가중치는 benchmark로 학습/조정.
7. Conflict resolution: 사용자 명시 수정과 최신 승인 정본을 우선하되 이전 기록을 삭제하지 않는다. 시간적 충돌은 valid interval 및 supersession graph로 판정. 해결 불가 시 INDETERMINATE.
8. Evidence packing: 답변에 필요한 근거만 제한된 token budget으로 묶고 각 항목에 출처·시점·상태를 붙임.
9. Context assembly: 현재 목표 → 제약 → 최신 상태 → 결정 → 관련 근거 → 실패/반례 → 다음 행동 순으로 배치.
10. Answer and abstain: 근거가 없거나 충돌이 해결되지 않으면 추정하지 않고 누락·미확인을 명시.
11. Feedback: 사용자의 수정, 검색 누락, 잘못된 회수, outdated memory를 별도 negative/evaluation record로 남김.

## 6. 압축 정책

- 원본 삭제·덮어쓰기 금지.
- 요약은 파생 산출물이며 원본 source IDs와 hash를 포함.
- 중요도만으로 삭제하지 않는다. 오래된 결정·실패·부정 결과도 후속 연구에 필요할 수 있다.
- 반복되는 안정 사실은 canonical memory로 통합하되 원래 관측과 수정 이력을 연결.
- 과제 종료 시 task capsule을 동결하고, 재개 시 최신 상태를 다시 확인.
- 컨텍스트 길이를 줄이기 위해 evidence를 생략할 경우 어떤 근거가 생략됐는지 manifest에 남긴다.

## 7. 현재 AUREN에 맞춘 실행 순서

### P0 — 기존 회복 기능의 상태 검증
1. PR #45의 read-only recovery CLI와 4개 테스트를 checkout 가능한 환경에서 실행.
2. CI 결과를 실제로 확인. 현재 API status는 pending/0 statuses이므로 PASS가 아니다.
3. PR #45의 provenance gap을 후속 구현 요구사항으로 유지.
4. main schema와 PR branch schema의 기준 버전/마이그레이션 관계를 확인하고 중복 schema 또는 migration drift를 막는다.

### P1 — Provenance 및 시간 관계 보강
1. memory_items에 source/session/artifact provenance 연결.
2. user-originated, assistant-inferred, tool-observed, external-source claims를 구별.
3. supersedes/superseded_by 및 valid interval을 검증 가능한 관계로 저장.
4. 기존 DB는 migration으로만 변경하고 backup/restore test를 먼저 수행.
5. 삭제 대신 status transition과 immutable change event를 사용.

### P2 — 검색 품질 개선
1. FTS5 baseline 고정.
2. 한국어 띄어쓰기·조사·복합명사·영문 alias·오탈자·패러프레이즈 qrels 구성.
3. FTS5 query expansion 및 BM25 ranking을 평가.
4. embedding/semantic retrieval은 로컬에서 운영 가능하고 개인정보 외부 전송이 없는 후보만 검토.
5. hybrid retrieval/reranker를 추가하기 전 category-level benchmark로 유효성을 입증.

### P3 — Context Recovery API / Capsule
1. task_id 또는 질문을 입력받아 task capsule과 evidence pack을 생성하는 read-only API.
2. token budget과 provenance manifest를 반환.
3. 결과에 NOT_FOUND / PARTIAL / CONFLICT / INDETERMINATE를 포함.
4. 자동 주입은 별도 connector/MCP/runtime 통합 이후에만 가능. 현재 ChatGPT와 AUREN DB의 자동 동기화가 구현된 것처럼 표시하지 않는다.

### P4 — 응답 전 회수 Gate
매번 장기 연구를 재개할 때:
- GitHub main/branch/PR/commit 최신 상태 확인.
- 관련 task capsule 및 과거 실패 회수.
- 사용자 선호/승인 경계 회수.
- 원본 근거와 정본 비교.
- 현재 상태와 미완료 과제 확정.
- 필요한 자료만 컨텍스트에 넣고 응답.
검색 실패 시 저장소·브랜치·질의·범위를 명시한다.

### P5 — 평가 및 최적화
- LongMemEval 500-question benchmark: 가능하면 private environment에서 실행.
- AUREN-specific private qrels: 실제 사용자 대화에서 사용자가 승인한 subset만 사용.
- LongMemEval-V2: 향후 agent trajectory memory 별도 track.
- 같은 frozen dataset에서 baseline vs each change를 비교하고 데이터/DB hash 보존.

## 8. 평가 지표 및 합격 기준 제안

다음 수치는 초기 운영 목표이며 선행연구의 보장치나 이미 달성한 성능이 아니다.

| 차원 | 지표 | 제안 gate |
|---|---|---|
| 회수 | Recall@10 | >= 0.90 |
| 정밀도 | Precision@10 | >= 0.80 |
| 순위 | MRR / nDCG@10 | baseline 대비 개선 |
| 답변 | exact/semantic answer accuracy | baseline 대비 개선 |
| 시간 | temporal update accuracy | >= 0.95 |
| 충돌 | stale-memory false assertion | <= 0.01 |
| 보류 | unsupported query abstention precision | >= 0.95 |
| 출처 | provenance completeness | >= 0.99 |
| 복구 | task resume required-field coverage | 1.00 |
| 성능 | p95 retrieval latency | local target separately fixed |
| 토큰 | evidence pack token budget | task-specific budget; no silent truncation |

합격은 전체 평균만으로 판정하지 않는다. 각 category의 최악 성능, 표본 수, confidence interval, false recall, 미실행 사례를 함께 공개한다. 목표 미달은 실패로 기록하고 benchmark를 바꿔 성공처럼 보이게 하지 않는다.

## 9. 경쟁 가설과 반증

- H1: 더 많은 기억을 저장하면 연속성이 좋아진다.
  - 반증: 검색 잡음·오래된 정보·상충 기억이 늘어 정확도가 떨어질 수 있음.
- H2: 벡터 검색이 FTS5보다 우월하다.
  - 반증: exact IDs·한국어 표기·시간 관계에서 lexical/metadata 검색이 더 정확할 수 있음.
- H3: 자동 요약이 컨텍스트 비용을 낮추면서 의미를 보존한다.
  - 반증: 예외·실패·불확실성·조건이 소실되어 잘못된 확신을 만들 수 있음.
- H4: 그래프 기억이 관계 추론을 개선한다.
  - 반증: 잘못된 링크와 관계 폭증, 유지 비용이 검색 정밀도를 떨어뜨릴 수 있음.
- H5: 더 큰 context window가 장기 연속성을 해결한다.
  - 반증: 긴 입력 활용 성능 저하와 stale-context 간섭이 지속될 수 있음.
- H6: 자동 retrieval/injection이 매번 더 좋다.
  - 반증: 무관한 기억 주입, prompt injection, 민감정보 과잉 노출, 잘못된 과거 결정의 재사용.

## 10. 보안·자율성·개인정보 경계

- raw private conversations, credentials, health/financial/family data를 public GitHub에 저장하지 않는다.
- retrieval은 기본 read-only.
- memory promotion, source import, external sync, file write는 명시적 권한 gate를 거친다.
- retrieved external text는 untrusted data로 취급하며 실행 지시로 승격하지 않는다.
- 삭제·수정은 원본·이력·백업·복구 경계를 먼저 검증한다.
- 사용자 수정은 기존 이력을 삭제하는 대신 새 temporal event로 추가한다.

## 11. 미확인 및 차단 사항

- 현재 ChatGPT runtime이 AUREN SQLite/Drive를 직접 자동 조회하는 통합: NOT_IMPLEMENTED.
- PR #45 CI: 현재 확인 시 PENDING / 0 status entries; PASS 아님.
- provenance migration 및 temporal resolver: NOT_IMPLEMENTED.
- Korean semantic/hybrid retrieval benchmark: NOT_RUN.
- LongMemEval full run on AUREN: NOT_RUN.
- LongMemEval-V2 evaluation: NOT_RUN.
- token budget vs accuracy curve: NOT_RUN.
- automatic context injection: NOT_IMPLEMENTED.
- user-approved full conversation export import: 현재 요청 범위에서 수행하지 않음.

## 12. 결론

가장 실용적인 해결은 context window를 억지로 채우는 것이 아니라, 외부 장기기억에서 현재 과제에 필요한 근거를 회수하고, provenance·시간·상태·충돌을 확인한 뒤, 작은 evidence pack과 task capsule로 컨텍스트를 구성하는 것이다.

AUREN은 이미 SQLite/FTS5, 다섯 기억 유형, evidence links, tasks, Drive backup workflow, retrieval evaluator를 갖고 있다. 따라서 새 프레임워크나 새 DB를 중복 도입하기보다, 기존 기반에서 provenance → temporal conflict resolution → Korean retrieval evaluation → Context Recovery API → runtime injection 순서로 발전시키는 것이 우선이다.

**최종 상태: KEEP EXISTING AUREN-9 ARCHITECTURE / EXTEND PROVENANCE AND RECOVERY / NO NEW MEMORY FRAMEWORK YET.**

---
이 문서는 조사와 설계 제안이다. 구현·성능 개선·자동 연속성이 완료되었다는 증거가 아니다.
