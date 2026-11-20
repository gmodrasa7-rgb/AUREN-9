# AUREN Sync Mesh & Memory Audit — 2026-11-20 보충 기록

- 상태: DRAFT / EXISTING-PR-DEPENDENT
- 목적: 2026-11-20에 회수된 PR #10/#19 및 Sync Mesh 설계 상태를 Executive Intelligence 기록에 연결한다.

## 1. 기억 감사 구현 — PR #19

이전 작업 기록 기준:
- auren_memory_audit.py 384줄, 테스트 158줄의 SQLite·Python 표준 라이브러리 기반 Draft 구현.
- 기억 ID/버전/검색 순위·점수, 실제 주입 컨텍스트, 불일치, 수명주기, 실패 회귀 후보, 인간 승인, 행동 변화, ALLOW 권한을 기록하는 감사 원장.
- 2차 통합 후 GitHub Actions 114/114 통과(Python 3.12, 2.384초)라는 이전 결과가 기록되어 있다.
- 하네스 연결, 주입 기억 ID·버전·해시, 도구 호출 사전 차단, 승인 도구·인수 해시 검증, 상태 재조회 연결, 실패 Trace의 회귀 후보화가 포함되었다는 기록.
- 상태: PR #19 Draft, main 미수정으로 기록됨.

검증 경계:
- 114/114는 당시 저장소 테스트 결과이지 실제 서비스 효과나 외부 독립 검증이 아니다.
- 실제 Retriever 연결, 실제 LLM 컨텍스트 관측, 외부 서비스 검증은 HOLD.
- 자동 기억 승격은 UNSUPPORTED.
- 이번 세션에서 PR #19의 현재 HEAD·CI run·파일 내용을 재조회하지 못했으므로 위 항목은 기존 실행 기록으로만 보존한다.

## 2. 동기화 설계 — PR #10 및 Sync Mesh 2.0

이전 기록에서 확인된 설계 요소:
- append-only SQLite Event Ledger.
- Outbox/Inbox, 목적지별 cursor, 주기적 anti-entropy 및 reconciliation.
- 출처 계보, 권한·보안, 독립 백업 및 복원 시험.
- Sync Mesh 2.0 후보 구성: Event/State Registry, Anti-Entropy(Merkle), Reconciliation, Memory Security, Recovery Manager, Independent Verification.
- sync_registry, sync_cursor는 후보 스키마 이름으로 기록한다.

미완료/미검증:
- GitHub와 Google Drive의 실제 양방향 자동 동기화.
- ChatGPT와의 실제 연동 및 백그라운드 실행.
- 충돌 해결·중복/누락 복구·커서 재개·독립 복원 시험.
- 외부 저장소에 반영된 결과의 read-back 및 무결성 확인.

따라서 PR #10의 동기화 설계와 PR #19의 기억 감사 원장이 존재한다는 기록을 전체 시스템의 자동 동기화 완료로 해석하지 않는다.

## 3. 통합 설계 규칙

1. Event Ledger는 append-only로 유지하고 수정·철회는 새 이벤트(corrects, retracts, supersedes)로 표현한다.
2. 각 목적지는 자체 cursor와 idempotency key를 사용하고, 전송 성공과 목적지 read-back 성공을 구분한다.
3. Anti-entropy는 원본 이벤트 수·해시·버전·누락 범위를 대조하되, 자동 덮어쓰기보다 격리·충돌 보고를 우선한다.
4. 복구는 백업 생성 여부가 아니라 독립 환경에서의 복원 및 검증으로 판정한다.
5. 민감정보는 최소화·분류하고 외부 LLM/저장소로 무단 전송하지 않는다.
6. 자동화는 읽기 전용 shadow mode부터 시작하고, 쓰기 권한은 명시적 승인·범위 제한·감사 추적이 있을 때만 허용한다.
7. 기존 PR #10/#19와 기능이 겹치는 새 구현은 만들지 않는다. 먼저 현재 PR diff·테스트·스키마를 재조회해 공백만 보완한다.

## 4. Executive Intelligence와의 연결

- Principal Context / Decision Log / Commitments List는 Event Ledger의 provenance·revision과 연결한다.
- 실제 주입 컨텍스트는 Memory Audit의 injection record를 기준으로 추적한다.
- Commitment & Execution은 승인된 도구 호출, 인수 해시, 상태 재조회 및 완료 증거를 연결한다.
- Learning & Calibration은 실패 Trace를 회귀 후보로 만들되 자동으로 정본 기억에 승격하지 않는다.
- Calendar Rules와 Weekly Executive Update는 동기화 상태·누락 이벤트를 상태 보고에 반영하되, 캘린더 변경은 별도 권한으로 통제한다.

## 5. 우선 검증

1. PR #10/#19의 현재 브랜치·HEAD·diff·CI를 다시 읽는다.
2. event replay, 중복 전달, 순서 역전, 중간 실패, 재시작, 커서 손상, 충돌, 철회 이벤트를 시험한다.
3. GitHub/Drive 양쪽에서 실제 read-back 및 해시 일치를 검증한다. Drive 연결이 없으면 미실행으로 기록한다.
4. 백업에서 독립 복원하고 누락·중복·권한 누수를 점검한다.
5. 독립 평가 전에는 자동 동기화·자동 승격을 활성화하지 않는다.

## 변경 이력

- 2026-11-20: 기존 대화/실행 기록에서 PR #19 Memory Audit 및 PR #10/Sync Mesh 동기화 설계의 상태·검증 경계를 회수하여 보충.
