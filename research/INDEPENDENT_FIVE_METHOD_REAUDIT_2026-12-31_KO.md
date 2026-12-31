# 독립 5방법 재검수 및 종합 판단 v0.1

- 기록일: 2026-12-31 KST
- 대상: AUREN-9 PR #152, PR #153, main의 기억·검색·실행 연속성 구조
- 상태: AUDIT RECORD / 구현 수정은 별도 작업으로 분리
- 필수 순서: **조사 → 검증 → 정제 → 누적 → 연산**
- 목적: 이전 검수의 자기반복을 피하고 서로 다른 실패 모델로 재검수한 뒤, 결과와 미완료 과제를 정본 후보에 연결한다.

## 0. 범위와 증거 상태

이번 검수는 서로 다른 다섯 분석 방법을 적용했다. 다섯 검수는 서로 다른 분석 렌즈이지, 다섯 명의 독립 검토자나 통계적 독립 실험을 의미하지 않는다.

확인한 원격 대상:
- PR #152: https://github.com/gmodrasa7-rgb/AUREN-9/pull/152
- PR #153: https://github.com/gmodrasa7-rgb/AUREN-9/pull/153
- PR #152 HEAD: 2b3491a0ae499fd6faa905f5c61d51b11e16ae4c
- PR #153 HEAD: 04dba9d44c7acf6c8cc691c67a38f0009d0c33ab
- PR #152 CI run #1785: 52877950297, completed/success
- PR #153 CI run #1788: 52882104129, completed/success
- PR #153 원격 read-back: AGENTS.md 및 본 프로토콜 파일 성공
- PR #152 원격 read-back: tools/auren_memory_recovery.py 및 tests/test_memory_recovery.py 성공

CI 성공의 의미는 해당 workflow의 테스트/컴파일 작업 성공이다. 실제 대화 기록 복구, 프로덕션 DB, 자동 컨텍스트 주입, 검색 재현율 또는 장기 연구 성능의 성공을 뜻하지 않는다.

## 1. 방법 A — 아키텍처 역추적 (Architecture / Dependency Audit)

질문: 현재 기능이 실제로 어디에 구현되어 있고, 데이터가 어느 경로로 흐르는가?

확인:
- PR #153의 AGENTS.md는 조사→검증→정제→누적→연산을 운영 계약으로 정의한다.
- 상세 프로토콜은 기존 SQLite sources/claims/evidence/memory_items, FTS5, Discovery, execution ledgers를 재사용하도록 설계한다.
- PR #152는 기존 DB를 읽기 전용으로 열고 FTS5와 bounded LIKE를 병행한다.
- PR #152는 legacy tasks 및 decisions 후보를 추가로 검색한다.
- PR #152의 복구 코드는 execution_tasks, execution_events, execution_receipts를 복구 패킷에 포함하지 않는다.

판정:
- 중복 DB를 새로 만들지 않는 방향: 적절.
- 현재 복구 후보를 전체 작업 연속성으로 간주: 부적절.
- 실행 원장 복구와 세션/대화 원본 포인터는 미완료.

## 2. 방법 B — 적대적 반증 및 경계값 검수 (Adversarial / Counterexample Review)

질문: 정상적인 예시가 아닌 최소 반례에서 검색·복구가 실패하는가?

PR #152의 원격 코드에서 확인한 사항:
- LIKE fallback은 title/body 컬럼을 검색한다. task의 body는 checkpoint이며 next_action은 SELECT 결과 메타데이터일 뿐 검색 대상이 아니다. 따라서 다음 행동만을 포함하는 질의는 task를 찾지 못할 수 있다.
- decision fallback은 subject/rationale를 검색한다. evidence_refs는 결과 메타데이터로 반환되지만 검색 조건은 아니다. 증거 식별자만 주어진 질의는 해당 decision을 찾지 못할 수 있다.
- merge 단계는 decision과 task 각 1개를 먼저 예약한 뒤 FTS 결과와 나머지 fallback을 채운다. 작은 limit에서 카테고리 우선 정책이 높은 관련성 후보를 밀어낼 수 있다. 정책 자체는 명시되어 있으나 최적성은 입증되지 않았다.
- _search_fts는 일부 OperationalError를 계속 시도하거나 빈 결과로 처리한다. 상위 결과에는 어떤 검색식/경로가 실패했는지 진단 정보가 충분히 드러나지 않는다.
- fallback은 최대 6개 lexical term을 AND로 title/body에 매칭한다. 동의어, 재구성 문장, 한국어 형태 변화, 용어 누락은 회수하지 못할 수 있다.

기존 검수에서 언급된 결함 중 재확인:
- next_action 검색 누락: 코드에서 확인.
- evidence_refs 검색 누락: 코드에서 확인.
- limit=1 카테고리 예약 편향: merge 정책에서 확인.
- 검색 경로 오류 진단 부족: 오류 처리 구조에서 확인.

반증 결론:
- PR #152의 6개 테스트는 기본 경로의 회귀 방지에는 유용하지만 위 경계값과 실패 진단을 모두 검증하지 않는다.
- CI 성공을 검색 완전성이나 복구 정확성의 증거로 승격할 수 없다.

## 3. 방법 C — 데이터 계보·출처 추적 검수 (Provenance / Lineage Audit)

질문: 회수된 기억에서 원본·생성 활동·근거·수정 이력까지 되돌아갈 수 있는가?

W3C PROV-DM/PROV Primer의 entity, activity, agent, derivation, time 개념과 대조했다:
- https://www.w3.org/TR/prov-dm/
- https://www.w3.org/TR/prov-primer/

확인된 공백:
- PR #152의 memory 결과는 현재 스키마에 source/session pointer가 없다는 provenance_warning을 표시한다.
- claim은 evidence와 source를 연결할 수 있으나, 이 연결이 모든 memory/decision/task까지 포괄하지 않는다.
- 동일 원문을 복제한 웹페이지들이 독립 근거처럼 계산되지 않도록 하는 자동 계보 판정은 확인되지 않았다.
- 수정·폐기·대체 관계의 완전한 추적과 실행 주체/도구 버전 연결은 실제 데이터에 대해 입증되지 않았다.

판정:
- 출처 추적을 설계 원칙에 포함한 것은 타당.
- 현재 데이터 구조만으로 전체 지식 계보가 보장된다는 주장은 불가.
- 우선순위는 새 중복 테이블 생성이 아니라 기존 evidence/change_events/execution_receipts의 실제 연결 범위를 검증하는 것이다.

## 4. 방법 D — 장애모드·복구 분석 (FMEA / Fault-tree / Recovery Review)

질문: 외부 자원 또는 기억 계층 하나가 실패할 때 어떤 정보가 사라지고, 오류가 성공으로 오인되는가?

참조:
- NIST SP 800-160 Rev.1: https://csrc.nist.gov/pubs/sp/800/160/v1/r1/final
- NASA Software Failure Modes and Effects Analysis: https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695706/8.05%2B-%2BSW%2BFailure%2BModes%2Band%2BEffects%2BAnalysis
- Microsoft Well-Architected reliability testing: https://learn.microsoft.com/en-us/azure/well-architected/reliability/Testing-strategy

장애 시나리오:
1. FTS5 테이블 또는 색인 누락: 검색 경로별 실패가 빈 결과와 구별되지 않을 수 있음.
2. SQLite 파일 접근 불가/잠금/손상: 복구가 중단되어야 하며, 다른 소스의 빈 결과를 전체 기억 부재로 해석하면 안 됨.
3. 네트워크·외부 원문 접근 불가: 후보 메타데이터만으로 원문 검증 완료를 선언하면 안 됨.
4. 오래된 체크포인트 회수: 현재 상태와 다른 다음 행동을 실행할 위험.
5. GitHub 쓰기 후 read-back 누락: 성공 응답만으로 원격 정본 반영을 확정하면 안 됨.
6. 백업 손상 또는 복구 미시험: 백업 파일 존재가 복구 가능성을 보장하지 않음.
7. 요약/색인 손상: 요약을 원본처럼 사용하지 말고 원본 포인터로 복귀해야 함.

필수 복구 규칙:
- 단계별 오류 상태를 반환하고 NOT_FOUND와 ERROR/INDETERMINATE를 구분한다.
- 마지막 독립 검증 체크포인트, 데이터 버전, hash, 백업 검증 시점을 기록한다.
- 읽기 전용 회수 기능은 원본 DB의 바이트 동일성 테스트를 계속 유지한다.
- 백업 복구 및 외부 자원 단절 시험은 합성 데이터로 수행한다.
- 장애 주입 실험은 범위를 제한하고 복구 가능한 환경에서 수행한다.

## 5. 방법 E — 실험 설계·측정 타당성 검수 (Causal Ablation / Benchmark Audit)

질문: 외부 기억이 실제 문제 해결을 개선했는지, 아니면 검색 지표나 추가 도구 예산만 좋아진 것인지 구별할 수 있는가?

참조:
- LongMemEval: https://arxiv.org/abs/2410.10813
- LongMemEval-V2: https://arxiv.org/abs/2605.12493
- Cochrane Handbook, search and selection: https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04
- PRESS guideline: https://pubmed.ncbi.nlm.nih.gov/19230612/
- PRISMA-S: https://pmc.ncbi.nlm.nih.gov/articles/PMC8270366/

검수 결론:
- 검색 Hit@k/Recall@k와 답변 정확도, 근거 충실도, 전체 작업 성공률은 별도 지표여야 한다.
- 알려진 핵심 문헌/레코드 집합을 검색해 누락을 확인하는 known-item validation이 필요하다.
- 인용 추적 및 참고문헌 역추적 결과가 새 관련 자료를 많이 찾으면 검색 전략을 다시 확장해야 한다.
- 컨텍스트 길이뿐 아니라 도구 호출 수, 토큰 예산, 시간, 검색 가능한 자료 범위를 조건별로 통제해야 한다.
- 개발용 데이터와 최종 평가 데이터를 분리하고 relevance labels/qrels를 사전에 동결해야 한다.
- 단일 실행 또는 단일 CI 성공으로 성능 향상을 주장하지 않는다.

4조건 ablation 제안:
A. 내부 컨텍스트만.
B. 외부 검색/기억 회수만.
C. 검색 + 출처·반증 검증 + 정제, 영속 저장 없음.
D. 조사 + 검증 + 정제 + 영속 누적 + 체크포인트 복구.

각 조건은 같은 문제·모델·버전·자료 스냅샷·입력 예산·도구 예산·시간 예산으로 짝지어 반복한다. 컨텍스트 100/50/25/10%는 실제 토큰 수로 정의한다. 표본 수, 데이터셋 버전/hash, 실행 환경, 분자/분모, 분산 및 신뢰구간을 기록한다.

## 6. 다섯 검수의 종합 판단

공통 결론:
1. 외부 기억·검색·도구 활용은 작은 내부 컨텍스트를 보완할 합리적인 시스템 가설이다.
2. 핵심 병목은 저장 공간보다 정확한 회수, 근거 계보, 상태 갱신, 실패 감지, 복구 가능성이다.
3. 문서상 원칙과 실제 런타임 동작 사이에 간극이 있다.
4. 현재 PR #152는 lexical cross-category retrieval 후보이며 완전한 컨텍스트 복구 시스템이 아니다.
5. PR #153은 운영 프로토콜 문서와 에이전트 지침이며 자동 강제·성능 향상을 구현하지 않는다.
6. 새 DB나 중복 원장을 만들기보다 기존 SQLite/FTS5/evidence/execution ledger를 연결하는 방향을 유지한다.

## 7. 원격 상태 기록의 정정

이전 기록에 상태 불일치가 있었다. 이번 원격 재조회 기준으로 정정한다:
- PR #152 HEAD 2b3491a0...의 pull_request workflow run #1785는 completed/success.
- PR #153 HEAD 04dba9d4...의 pull_request workflow run #1788은 completed/success.
- 이 두 성공은 해당 커밋의 CI 테스트/컴파일 결과에 한정된다.
- 이전 프로토콜 본문에 남은 과거 시점의 HEAD/커밋 수/CI pending 기록은 현재 상태 기록으로 사용하지 않는다. 이 문서의 기준 시각과 SHA를 우선한다.
- PR #152와 #153은 모두 Draft/open/unmerged 상태로 확인했다.

## 8. 우선순위가 있는 후속 과제

P0 — 복구 정확도:
- task 검색 대상에 next_action을 포함하고 회귀 테스트 추가.
- decision 검색에 evidence_refs를 포함할지 검색 의미를 정의하고 테스트 추가.
- limit=1, limit=2 및 카테고리 과잉 예약 경계 테스트.
- FTS5/LIKE 각 경로의 성공·실패·미지원·미발견 상태를 진단 가능하게 반환.

P0 — 실행 연속성:
- execution_tasks/events/receipts에서 현재 상태와 다음 작업을 복원하는 읽기 전용 패킷 설계.
- task/decision/memory/evidence 간 식별자 연결과 중복 회수 정책 확인.
- 오래된 체크포인트 감지 및 현재 HEAD와의 일치 검사.

P1 — 증거 계보:
- memory/decision/task에서 원본 대화·파일·세션으로 돌아갈 수 있는 기존 필드가 있는지 전체 스키마 재조사.
- 없는 필드가 확인된 경우에만 최소 스키마 변경 제안. 마이그레이션은 별도 검토와 테스트 후 진행.
- source independence는 단순 URL 수가 아니라 원본 계보를 검토해 기록.

P1 — 검증·검색 품질:
- known-item set 및 수동 라벨 기반 검색 평가.
- 한국어 동의어/형태 변화/영문 약어/문장 재구성 테스트.
- citation/reference chasing 및 독립 검색 경로 비교.

P2 — 시스템 실증:
- 합성 데이터로 컨텍스트 축소·DB 단절·백업 복구·오래된 체크포인트 실험.
- 4조건 ablation을 실행하고 검색 지표와 최종 작업 성과를 분리 보고.

## 9. 다음 세션 복구 패킷

다음 작업은 이 문서를 다시 읽고 시작한다.

- 정본: https://github.com/gmodrasa7-rgb/AUREN-9
- PR #153: https://github.com/gmodrasa7-rgb/AUREN-9/pull/153
- PR #152: https://github.com/gmodrasa7-rgb/AUREN-9/pull/152
- 기준 PR #153 HEAD 당시: 04dba9d44c7acf6c8cc691c67a38f0009d0c33ab
- 기준 PR #152 HEAD 당시: 2b3491a0ae499fd6faa905f5c61d51b11e16ae4c
- 현재 목표: PR #152 복구 결함을 P0부터 수정하되, 먼저 최신 원격 HEAD와 기존 구현을 다시 회수한다.
- 금지: 이전 SHA를 최신 상태라고 가정, PR 병합, 새 DB/중복 원장 생성, 개인 대화 원문 공개 저장.
- 완료 기준: 코드 변경 → 경계/회귀 테스트 → CI → 독립 원격 read-back → 실제 한계 기록.

## 10. 상태 요약

- 5개 독립 분석 렌즈 적용: DONE (분석 수행)
- 원격 PR/코드/CI 재조회: DONE (기록한 SHA 범위)
- 종합 판단과 후속 과제 기록: DONE (이 문서)
- PR #152 P0 코드 수정: NOT_RUN
- 실제 AUREN DB end-to-end 복구: NOT_RUN
- 컨텍스트 축소 성능 실험: NOT_RUN
- 성능 향상 주장: NOT_ESTABLISHED


## 11. 재검수 이후 즉시 수정한 P0 검색 결함

5방법 검수에서 확인한 두 검색 누락은 PR #152의 기존 격리 브랜치에서 바로 수정했다. 별도 DB나 스키마 변경은 하지 않았다.

- task fallback 검색 본문: `checkpoint || ' ' || next_action`으로 확장.
- decision fallback 검색 본문: `rationale || ' ' || evidence_refs`로 확장.
- 회귀 테스트 2개 추가: `test_searches_task_next_action`, `test_searches_decision_evidence_refs`.
- 기존 6개 테스트와 합쳐 해당 파일의 테스트 함수 8개 확인.
- 수정 코드와 테스트를 GitHub 원격에서 다시 읽어 두 표현식 및 테스트 존재 확인.
- PR #152 최신 HEAD: `26ed5980f79693721f6830b0076ffe41977351d2`.
- CI run #1791 (52882470531): 마지막 조회 시 IN_PROGRESS. PASS/FAIL 미확정.
- 로컬 테스트 실행: NOT_RUN. 실제 AUREN DB 통합: NOT_RUN.

이 수정은 두 검색 경로의 누락을 보완한다. 검색 경로별 오류 진단, limit 편향 평가, 실행 원장 복구, 한국어 의미 검색, 실제 복구 정확도는 여전히 미완료다.
