# AUREN Personal Chief of Staff — PR #22 / PR #36 Reconciliation
작성일: 2026-11-20
상태: DESIGN_RECONCILIATION / NO_CODE_CHANGE
목적: 기존 선제적 개인 비서 설계(PR #22)와 Personal Chief of Staff 연구(PR #36)의 중복을 식별하고 단일 아키텍처로 통합하는 기준 제시.

## 1. 실제 확인한 기존 자료
- PR #22: https://github.com/gmodrasa7-rgb/AUREN-9/pull/22
- PR #22의 `research/PROACTIVE_LONG_TERM_PERSONAL_ASSISTANT_ARCHITECTURE_V1.md`를 해당 feature branch에서 직접 읽음.
- PR #22는 PR #21을 부모로 하고, PR #21은 PR #20, PR #19에 stacked된다고 PR 설명에 명시.
- PR #36: https://github.com/gmodrasa7-rgb/AUREN-9/pull/36
- PR #36은 main 기반 연구 후보 branch로 확인. 이번에 PR #36에 v0.2 설계와 구조화 데이터가 추가됨.
- main의 `database/schema.sql`과 `README.md`를 직접 읽어 SQLite v3의 실제 스키마 및 구현/미구현 경계를 확인.

## 2. 중복·보완 매핑

| 기능 영역 | PR #22 선행 설계 | PR #36 신규 연구 | 통합 판정 |
|---|---|---|---|
| 사용자 상태/컨텍스트 | User/life-state model, temporal facts | Principal Context, decision standards | PR22의 state foundation을 기반으로 PR36의 CoS context 운영 원칙을 적용 |
| 목표/약속 | Goal & commitment graph | Commitments register, executive follow-up | 중복 큼. 단일 commitments entity/ledger로 통합 |
| 선제성/주의력 | Prospective-intent compiler, trigger evaluator, attention utility | Attention & Horizon Engine, peripheral vision | PR22의 deterministic trigger를 실행 기반으로, PR36의 horizon scan을 신호 해석 방법으로 |
| 의사결정 | Planner/context compiler, evidence state | Principal Decision Model, Decision Dossier | PR36의 판단 사례/브리프를 PR22의 task-specific context와 연결 |
| 독립 반증 | Research/evaluation principles | Sparring, red-team/blue-team | PR36이 보강. PR22의 evaluation harness와 결합 |
| 실행/권한 | Planner/executor/verifier, capability ladder | CoS mandate, approval boundaries | PR22 권한 모델을 단일 원장으로 사용. PR36의 역할 경계는 정책 설명으로 |
| 기억/시간 | L0-L5 memory, temporal validity, prospective memory | Thinking trail, context lifecycle, decision history | 기존 memory layers 확장 후보로 표현; 중복 메모리 저장소 신설 금지 |
| 학습/자기개선 | Review/consolidation, regression tests | Decision debrief, judgment calibration | 하나의 learning loop로 통합 |
| 평가 | proactivity, memory, attention, execution, longitudinal metrics | decision readiness, commitment integrity, sparring independence | 단일 evaluation registry와 고정 benchmark set |
| 문서·운영 리듬 | Weekly review, state reconciliation | Weekly executive update, daily brief, meeting pre-read | CoS 템플릿은 사용자 출력 형식/운영 리듬으로 수용 |

## 3. 핵심 아키텍처 결정

### 단일 시스템, 두 관점
- PR #22는 '상태·이벤트·미래 의도·권한·실행·검증'을 정의하는 런타임/운영 기반이다.
- PR #36은 'Principal을 어떻게 이해하고, 어떤 맥락을 제공하며, 결정을 어떻게 준비하고, 약속과 판단을 어떻게 관리하는가'를 정의하는 CoS 운영·판단 계층이다.
- 둘을 별도 에이전트 또는 별도 메모리 DB로 구현하지 않는다.

### 통합된 상위 흐름
1. State & Evidence: 현재 상태, 원본 근거, temporal validity.
2. Principal Context: 목표, 선호, 제약, 명시적 decision rules.
3. Attention & Intent: drift, deadline, blocker, opportunity signal.
4. Decision Dossier: 질문, 선택지, trade-offs, 반대 근거, 권고.
5. Authority Gate: OBSERVE → ANALYZE → RECOMMEND → PREPARE → EXECUTE_APPROVED / EXECUTE_BOUNDED.
6. Execution & Verification: 승인 범위 실행, 외부 결과 독립 확인.
7. Debrief & Learning: 예상-결과 차이, 반복 오류, 수정 후보.
8. Weekly Principal Review: 결정 필요 사항, 약속 위험, 향후 2~4주.

## 4. 중복 방지 규칙
- commitments는 PR22의 goal/commitment graph를 확장하는 단일 개념으로 유지; PR36 전용 두 번째 commitments list DB를 만들지 않음.
- context는 PR22의 user/life-state model과 동일한 상태 원장을 사용; CoS context file은 그 상태의 읽기용 뷰.
- attention는 PR22의 trigger/utility engine을 사용; CoS horizon scan은 signal sources/interpretation layer.
- decision dossier는 새 독립 memory store가 아니라 decision_id에 연결된 dossier projection.
- learning/debrief는 PR22 review/consolidation pipeline을 사용.
- 평가 지표는 동일한 evaluation catalog에 합치고, 각 지표의 정의/분모/분자/측정 기간을 고정.

## 5. PR #36에서 보존할 고유 기여
1. CoS mandate와 Principal–assistant decision rights 합의.
2. Principal의 판단 기준을 explicit/repeated/tentative/unknown으로 나누는 방법.
3. Recommendation-first brief 및 weekly executive update.
4. CEO/Principal의 주변시야(horizon scanning)와 bad-news escalation.
5. Red-team sparring과 반대 논거의 보존.
6. '문서가 실제 결정을 바꾸는가'라는 template retirement test.
7. CoS trust, discretion, humility, influence-without-authority의 인간 실무 원칙을 AI에 맞게 안전하게 변환.

## 6. 충돌/주의 사항
- PR #22의 authority ladder가 실행 권한의 단일 기준이어야 한다. PR #36의 권고나 커뮤니티 관행이 권한을 확대하지 않는다.
- PR #36의 'principal decision model'은 사용자 판단을 복제하거나 추정 성격 프로필을 만드는 용도가 아니다.
- 사용자의 현재 명시 지시는 과거 패턴보다 우선한다.
- 과거 패턴을 학습해도 confidence, validity, source, counterexample을 보존한다.
- 사용자 침묵, 과거 허용, 광범위한 목표는 현재 작업 승인으로 간주하지 않는다.
- PR #22의 stacked dependency chain을 확인하지 않고 PR #36을 독립 merge하면 누락/충돌 위험이 있다. PR #36은 연구 자료로 유지하고, 통합은 부모 PR 순서와 base/head를 검토한 뒤 결정한다.

## 7. 권장 작업 순서
1. PR #19 → #20 → #21 → #22의 현재 상태와 의존성 재확인.
2. PR #22의 architecture v1과 PR #36의 executive intelligence v0.2를 기능별 crosswalk로 검토.
3. 단일 glossary와 entity model 작성.
4. 현 SQLite v3로 read-only prototype 수행.
5. 20개 고정 테스트에서 context retrieval, commitment classification, decision brief, proactive alert precision 측정.
6. v3가 병목이라는 증거가 생길 때만 schema v4 proposal을 별도 제출.
7. 코드/스키마 변경은 테스트, 백업, migration/rollback 설계와 명시적 승인 후에만 수행.

## 8. 판정
- KEEP: PR #22를 선제적 상태·의도·권한·실행 기반으로, PR #36을 CoS 판단·브리핑·운영 지식 계층으로 활용.
- MODIFY: PR #36의 독립형 엔진 7개를 새 구현 모듈로 만들지 말고 PR #22의 구성요소에 매핑.
- HOLD: branch retarget, merge, schema v4, code implementation, automation enablement.
- KILL: 두 개의 별도 사용자 프로필/약속 DB/알림 엔진/학습 루프를 중복 구축하는 방향.

## 9. 검증 범위
- PR #22 architecture file read: 완료.
- PR #22 runtime compatibility note read: 완료.
- main schema.sql v3 read: 완료.
- PR #36 v0.1/v0.2 markdown and JSON read-back: 완료.
- PR #22 dependency chain: PR 설명에 기록된 stacked 관계 확인. 모든 부모 PR의 현재 merge 상태와 최신 head compatibility는 이번 대조에서 완전 검증하지 않음.
- local SQLite runtime DB contents: 접근/검사하지 않음.
- code/tests: 변경하거나 실행하지 않음.
