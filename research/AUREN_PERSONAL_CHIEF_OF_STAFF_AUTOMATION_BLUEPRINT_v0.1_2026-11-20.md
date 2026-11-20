# AUREN Personal Chief of Staff — Automation Blueprint v0.1
작성일: 2026-11-20
상태: RESEARCH_CANDIDATE / DESIGN_PROPOSAL / NOT_CANONICAL / NOT_IMPLEMENTED
대상 브랜치: research/personal-chief-of-staff-v0.1
목적: 전문 Chief of Staff / Executive Assistant의 검증 가능한 업무 절차를 개인용 상시 자동화 워크플로로 변환한다.
변경 경계: 연구 문서만 추가. 프로덕션 코드·DB·스키마·자동화·provider·권한 설정은 변경하지 않는다.

## 0. 핵심 결론

AUREN의 완전 자동화 목표는 대화형 비서가 아니라, 목표·상황·약속·결정·자원을 지속적으로 관리하는 Personal Chief of Staff 운영체계다.

자동화 단위는 에이전트가 아니라 **업무 워크플로(workflow)**다. 각 워크플로는 trigger, inputs, policy, steps, outputs, side effects, approval gate, verification, recovery, metrics를 명시해야 한다.

전문 실무 자료에서 반복되는 운영 핵심은 다음과 같다.
- context file, decision log, commitments list, stakeholder notes를 서로 다른 갱신 주기로 유지.
- 일정은 시간 예산과 우선순위에 맞춰 운영하고, focus time을 먼저 보호.
- inbox는 handle/file, draft-for-approval, principal-must-see로 분류.
- brief는 ask/recommendation을 먼저 제시하고 근거·위험·후속 조치를 붙임.
- operating cadence는 연간/분기/월간/주간/일일의 각 주기마다 결정 목적이 있어야 함.
- 업무를 받은 뒤가 아니라 변화·위험·기한을 감시해 선제적으로 준비하되, 권한 밖 행동은 하지 않음.

## 1. 실무 근거와 한계

### 1.1 Chief of Staff Network — Toolkit
https://www.chiefofstaff.network/guides/toolkit
2026-11-12 업데이트된 공개 실무 가이드. 40개 이상의 무료 템플릿을 소개하며 핵심 문서로 leadership agenda, decision log, weekly update, brief, context file, calendar rules를 제시한다.
제한: 전문 실무 가이드이며 자동화 효과의 통제실험이 아니다. 채용공고 빈도는 업무 중요도나 효과 크기를 뜻하지 않는다.

### 1.2 Context management
https://www.chiefofstaff.network/guides/chief-of-staff-context-file
실무 권고: context file, decision log, commitments list, stakeholder notes를 분리한다. Capture → Curate → Direct → Check 주기를 제시한다. 결정은 24시간 안에 이유·기각 대안·결정자·재검토 조건과 함께 기록하고, 약속은 매일 확인한다.
제한: stakeholder notes의 민감한 주관적 평가를 공유 파일이나 AI 도구에 넣지 말라는 가이드가 있다. AUREN은 업무상 필요한 공개 가능한 관계 맥락만 최소 저장한다.

### 1.3 Calendar and inbox
https://www.chiefofstaff.network/guides/calendar
실무 권고: 최근 4주 일정 감사 → 우선순위별 시간 예산 → 예약 규칙 → 일일 내일 일정 확인 → 주간 2주 look-ahead → 분기별 재감사. Focus time을 먼저 예약하고 구체적 작업명으로 표시한다.
Inbox는 Handle/file, Draft for approval, Principal must see로 분류한다. 사용자 명의 발송은 서면으로 사전 위임된 범주가 아니면 승인 전송하지 않는다.
제한: CEO 조직의 회의·직속보고자 구조는 개인 연구자/가정 운영에 그대로 적용하지 않는다.

### 1.4 Executive briefing
https://www.chiefofstaff.network/guides/chief-of-staff-briefing-memo
실무 권고: ask와 recommendation을 먼저, 이어서 context, stakeholders, risks, questions, fallback, follow-ups. 모든 회의에 긴 브리프를 만들지 않고 결정·약속·중요 관계가 걸린 소수의 항목에만 상세 브리프를 만든다.
제한: 추천 길이·시간은 운영 휴리스틱이며 보편적 성능 기준이 아니다.

### 1.5 Operating rhythm
https://www.chiefofstaff.network/guides/operating-cadence
연간/분기/월간/주간/일일 리듬을 각기 다른 결정에 연결한다. 결정 목적이 없는 회의·보고는 비동기 문서로 전환하거나 제거를 검토한다.
제한: 기업 조직의 계층적 운영 리듬은 개인 규모에 맞게 축소해야 한다.

## 2. AUREN 자동화 원칙

1. **Goal-first:** 모든 작업은 현재 목표·우선순위와 연결하거나 연결 불가 사유를 기록한다.
2. **Event-driven:** 일정 변경, 신규 메일, 기한 임박, 문서 변경, 정책 변화, 작업 실패를 trigger로 사용한다.
3. **Durable state:** 세션 종료/프로세스 재시작 후에도 상태와 다음 단계가 보존되어야 한다.
4. **Source-linked memory:** 결정·약속·선호·상태는 원본 출처, 관측 시각, 유효기간, epistemic status를 보유한다.
5. **Least privilege:** 각 workflow에 필요한 최소 읽기/쓰기 권한만 허용한다.
6. **Approval by side effect:** 읽기/분석/초안과 외부 발송·공유·삭제·결제·계약을 분리한다.
7. **Independent verification:** 도구의 성공 응답이 아니라 실제 결과 상태를 확인한다.
8. **No silent assumption:** 모호한 요청·날짜·수신자·금액·대상은 추정 실행하지 않고 대기한다.
9. **No false commitments:** 아이디어/가능성/제안은 승인된 약속과 분리한다.
10. **Human agency:** 사용자의 현재 지시가 과거 패턴보다 우선한다. 거부·철회는 언제나 존중한다.
11. **Minimal interruption:** 변화가 없으면 반복 보고하지 않는다. 알림은 행동 가능한 신호 중심으로 제한한다.
12. **No unreviewed self-modification:** 학습은 변경 제안으로만 기록하며 정책·권한·정본 자동 승격은 금지한다.

## 3. 업무 자동화 카탈로그

각 워크플로의 단계:
- A0: 관찰·수집만
- A1: 분석·분류·요약
- A2: 초안·계획·추천 준비
- A3: 승인된 내부 기록/가역 변경
- A4: 승인된 외부 행동
- A5: 고위험 행동은 개별 강한 승인, 기본 자동화 금지

### WF-01 Daily Executive Brief
Trigger: 사용자 지정 일일 시각, 또는 중요한 새 사건
Inputs: 오늘/내일 일정, 마감, 승인 대기, 위험 항목, 우선순위, 전일 변경
Steps: 소스 갱신 시각 확인 → 중복 제거 → 일정 충돌/준비 부족/기한 위험 탐지 → 중요도 정렬 → 추천 조치
Output: 오늘의 3대 우선순위, 일정 요약, 준비할 회의/작업, 결정 요청, 위험·불확실성
Side effects: 내부 보고서 생성만
Approval: 외부 일정 변경/메시지 발송 금지
Verification: 원본 일정·task 상태와 대조
Recovery: 일부 connector 실패 시 누락 소스를 표시하고 전체 브리프를 완전한 것으로 표현하지 않음
Metrics: 중요 일정 누락률, 사실 오류율, actionable precision, 보고 읽기/수정 부담

### WF-02 Inbox Intelligence
Trigger: 신규 메일 webhook 또는 주기적 동기화
Inputs: 메일 헤더·본문, 발신자, thread, 첨부 메타데이터, context file, commitments
Steps: 스팸/알림/뉴스레터 분류 → 질문·요청·마감·약속 후보 추출 → 민감/법률/재정/건강/갈등 신호 분리 → 기존 약속과 연결 → 응답 초안 작성
Output: 즉시 확인, 답변 초안, 일정 요청, 정보성, 보류 대기열
Side effects: 기본 read-only 및 draft 생성
Approval: 발송·전달·삭제·보관 정책 변경은 명시 위임 또는 승인 필요
Verification: thread ID, recipient, attachment, draft content 대조
Recovery: 중복 webhook은 message/thread ID로 deduplicate; parsing failure는 원문 링크와 함께 보류
Metrics: 중요 메일 recall, 오분류율, false urgency, 초안 수정률

### WF-03 Calendar Guardian
Trigger: 일정 생성/수정/취소 이벤트, 매일 다음 날 점검, 주간 14일 look-ahead
Inputs: 캘린더 이벤트, 일정 규칙, 이동/준비 buffer, 가족·개인 보호시간, 우선순위
Steps: 충돌·연속 회의·준비 부족·시간대 오류·focus block 침범 탐지 → 규칙 기반 옵션 제시 → 승인 요청
Output: 충돌 목록, 재배치 후보, 준비 체크리스트, 보호시간 침범 알림
Side effects: 기본 read-only
Approval: 생성/변경/취소는 사전 위임 범위에서만 자동, 그 외 승인
Verification: 변경 후 캘린더 read-back
Recovery: timezone/recurrence ambiguity는 자동 변경 금지
Metrics: 충돌 탐지 precision/recall, focus time protection, 불필요한 알림

### WF-04 Meeting / Conversation to Commitments
Trigger: 회의 노트·녹취록·사용자 대화·이메일 스레드 입력
Inputs: 원문, 참석자/화자, 관련 결정·약속 목록
Steps: 발언을 사실/제안/질문/결정/약속으로 분류 → promisor/recipient/deliverable/due date 추출 → 원문 구간 연결 → 중복·모순 검사
Output: commitment 후보, decision 후보, 미해결 질문, follow-up draft
Side effects: candidate record만 생성
Approval: 명시 승인 전 확정 약속/외부 발송/작업 배정 금지
Verification: 원문 근거 구간 확인, 날짜·담당자 미확인 상태 보존
Recovery: 발언자·기한이 불명확하면 CLARIFICATION_NEEDED
Metrics: commitment precision/recall, false commitment rate, owner/date accuracy

### WF-05 Decision Dossier
Trigger: 중요 선택·비용·위험·비가역 작업 감지 또는 사용자 요청
Inputs: 질문, 목표, 원본 근거, 제약, 과거 결정, 예산/시간 제약
Steps: 문제 정의 → 독립 조사 → 대안 생성 → 경쟁 가설·반증 → trade-off → reversibility/rollback → 권고
Output: BLUF, 사실/추론/가설/미확인, 대안, 반대 논거, 권고, 승인 범위
Side effects: 조사·초안만
Approval: 결정 자체를 대신하지 않음
Verification: 모든 중요 사실에 출처, 독립 근거, 계산 재검증
Recovery: 근거 부족 시 권고를 보류하고 필요한 증거를 명시
Metrics: material omission, factual error, decision prep time, user correction

### WF-06 Research & Horizon Scan
Trigger: 관심 주제의 예약 주기, 새 논문/정책/저장소 릴리스, 기존 가설의 반증 신호
Inputs: research backlog, query registry, trusted sources, prior findings, exclusion rules
Steps: 이전 조사 회수 → 독립 검색 → 중복 제거 → 1차 자료 우선 → 주장/근거 분리 → 반증 검색 → evidence gap 기록
Output: 새 근거, 바뀐 결론, 미확인 항목, 다음 실험, 정본 승격 후보
Side effects: 연구 후보 저장
Approval: 정본 반영/외부 게시/코드 변경은 별도 승인
Verification: 원문 URL·날짜·locator·retrieval time·claim mapping
Recovery: 검색 실패·접근 차단·출처 충돌을 별도 기록
Metrics: source coverage, claim precision, contradiction discovery, stale-source rate

### WF-07 Project & Commitment Control
Trigger: task/decision/commitment 변경, deadline 접근, blocker, PR/issue/파일 변경
Inputs: task graph, owner, due date, dependencies, evidence, goal link
Steps: 상태 전이 검사 → blocked/at-risk 탐지 → 다음 최소 행동 산출 → 의존성 영향 계산 → 완료 증거 요청/확인
Output: 오늘 실행 목록, 지연 경보, 의존성 변경, 주간 진행 보고
Side effects: 내부 task 상태 업데이트는 허용 범위에서 자동
Approval: 외부 담당자 배정/통지, 저장소 변경·병합은 별도 승인
Verification: 산출물·외부 상태·테스트 증거
Recovery: 작업 중단 시 durable checkpoint에서 재개; 중복 실행 방지
Metrics: missed deadline, false completion, cycle time, recovery time

### WF-08 Personal & Family Operations
Trigger: 사용자가 승인한 반복 일정, 가족 관련 일정/요청, 생활 운영 이벤트
Inputs: 최소한의 일정·업무 제약·사용자가 명시한 루틴
Steps: 일정 충돌·준비물·후속 조치 관리 → 필요한 정보만 브리프 → 민감정보 분리
Output: 일정·준비·후속 알림
Side effects: 내부 알림과 초안만
Approval: 건강·교육·금융·법률에 대한 결정이나 제3자 연락은 승인 필요
Verification: 원본 일정·요청과 대조
Recovery: 데이터 누락 시 추정하지 않고 미확인 표시
Metrics: missed family commitments, interruption burden, sensitive-data exposure

### WF-09 Finance & Administrative Watch
Trigger: 사용자가 연결을 허용한 금융/행정 알림 또는 사용자가 제공한 문서
Inputs: 만기, 납부 일정, 예산, 공식 안내, 정책 변경
Steps: 만기·변경 탐지 → 금액·기한 원문 확인 → 자격/조건 비교 → 선택지·위험 요약
Output: 마감 알림, 서류 체크리스트, 비교표, 문의 초안
Side effects: read-only, draft only
Approval: 송금·결제·투자·대출·계약·신청 제출은 개별 승인 필수
Verification: 공식 영수증/접수번호/상태 read-back
Recovery: 금액·수취인·조건 불일치 시 차단
Metrics: missed deadline, numeric error, false eligibility, unresolved items

### WF-10 Weekly Principal Review
Trigger: 매주 고정 시각
Inputs: priority register, commitments, decisions, risks, calendar, research/project updates
Steps: 지난주 약속 대비 결과 → 목표 편차 → 결정 대기 최대 3개 → 다음 2~4주 위험 → 중단/축소/위임 후보 → stale context 검토
Output: 1-page weekly review, decision queue, next-week plan
Side effects: 내부 보고서만
Approval: 목표/우선순위 변경은 사용자 결정
Verification: 각 수치와 상태를 원본에 대조
Recovery: 소스 누락·상태 불일치를 보고서에 표시
Metrics: missed commitments, decision latency, goal progress, report utility

### WF-11 Monthly / Quarterly Strategy Review
Trigger: 월말/분기말
Inputs: goal history, resource use, weekly reviews, outcomes, forecast and risk register
Steps: 목표 유효성 확인 → 투입 대비 결과 → 전략 가정 반증 → 계속/수정/보류/중단 후보 → 다음 기간 자원 배분안
Output: 전략 메모, revised priorities proposal, debrief
Side effects: proposal only
Approval: 목표·예산·장기 계획 변경은 사용자 승인
Verification: 과거 결정과 실제 결과 연결
Recovery: 데이터 부족 시 추세/인과를 주장하지 않음
Metrics: forecast calibration, goal completion, resource allocation drift

### WF-12 System Health & Self-Audit
Trigger: 매일/주간, workflow failure, connector permission change
Inputs: workflow runs, connector status, source freshness, audit events, cost/usage limits
Steps: 실패·권한 drift·반복 알림·데이터 stale·비용 한도·비정상 접근 탐지 → 원인·영향 평가
Output: health report, recovery queue, permission review request
Side effects: read-only; 자동 복구는 승인된 안전 조치만
Approval: 권한 확대, 유료 전환, 데이터 삭제, 코드 배포는 별도 승인
Verification: health check 재실행, audit trail
Recovery: circuit breaker, retry budget, quarantine, human escalation
Metrics: uptime, failed-run rate, recovery time, unauthorized action count

## 4. 표준 Workflow State Machine

CAPTURED
→ CLASSIFIED
→ CONTEXT_ENRICHED
→ PLAN_READY
→ POLICY_CHECKED
→ (APPROVAL_REQUIRED → AWAITING_APPROVAL → APPROVED)
→ EXECUTING
→ VERIFYING
→ VERIFIED_DONE

대체 상태:
- NEEDS_CLARIFICATION
- BLOCKED
- AT_RISK
- REJECTED
- EXPIRED
- REVOKED
- PARTIAL
- UNKNOWN_EFFECT
- RECOVERY_REQUIRED
- CANCELLED

금지:
- 제안/침묵/과거 승인만으로 APPROVED 전이
- 외부 효과를 확인하지 않고 VERIFIED_DONE 선언
- UNKNOWN_EFFECT에서 새 operation ID로 자동 재실행
- 실패 이력을 성공으로 덮어쓰기
- 사용자 승인 없이 권한 범위를 넓히기

## 5. Principal Operating Cadence

### Daily
- 시작 전: 오늘의 우선순위, 일정, 준비물, 마감, 승인 대기
- 수시: 중요 변화만 이벤트 기반 감지
- 종료 시: 오늘 완료/미완료/새 약속/내일 위험
### Weekly
- 약속 상태 및 지연
- 결정 대기 최대 3개
- 지난주 목표 대비 실제 변화
- 향후 2~4주 마감·위험
- focus time 및 가족/휴식 보호
- stale context 재검증
### Monthly
- 반복 업무의 자동화 효용·오탐·중단 비용
- 불필요한 보고/알림 제거
- 예측과 실제 결과 보정
### Quarterly
- 목표·시간 예산·우선순위 재설정 제안
- recurring workflow keep/fix/retire
- 권한 정책·데이터 보존·접근 범위 재검토

개인 운영에 기업식 회의 리듬을 그대로 이식하지 않는다. 결정이나 행동을 바꾸지 않는 보고는 제거하거나 빈도를 낮춘다.

## 6. 자동화 우선순위 산정

각 workflow를 다음 축으로 평가한다.
- Frequency: 반복 빈도
- Time saved: 절감 예상 시간
- Error reduction: 누락/오류 감소 가능성
- Trigger reliability: 시작 이벤트 신뢰도
- Data readiness: 입력 데이터 접근성과 품질
- Reversibility: 실패 시 되돌릴 수 있는 정도
- Side-effect risk: 외부 영향/민감도
- Operating cost: 무료 한도·실행시간·API 비용
- Maintenance burden: connector/API 변경 유지보수

초기 후보 우선순위:
1. Weekly Principal Review — 데이터 소스가 준비되면 가장 낮은 위험으로 가치 검증.
2. Daily Executive Brief — 읽기 전용으로 시작.
3. Project & Commitment Control — 기존 task/issue/decision 기록과 연결.
4. Research & Horizon Scan — 후보 저장만, 자동 정본 승격 금지.
5. Calendar Guardian — 읽기 전용 감시 후 명시 위임 범위에서만 변경.
6. Inbox Intelligence — 메타데이터/초안부터, 발송 금지.
7. Finance/Admin Watch — 알림·체크리스트만.

이 순위는 가설이며 baseline 실험 결과로 변경한다.

## 7. 기술 구성 후보 — 무료/저비용·클라우드 우선

- Source of truth: AUREN Git repository + 독립 Google Drive backup. Git은 변경 이력, Drive는 별도 복구 경로.
- Workflow runtime: GitHub Actions는 예약/이벤트 기반의 짧은 batch에 한해 평가. 장기 실행·상시 webhook·durable workflow 용도로 무리하게 사용하지 않는다.
- Orchestration: n8n / LangGraph / Temporal / lightweight Python workflow를 비교. 한 가지로 시작하며 중복 오케스트레이터를 피한다.
- Personal agent reference: OpenClaw, Hermes Agent, nanobot, Khoj, Letta 계열을 기능·라이선스·권한·비용·유지보수·보안으로 비교. 인기/별 수는 품질 증거가 아니다.
- Connectors: Gmail, Google Calendar, GitHub, Drive는 필요한 범위만 연결. Connector는 읽기/초안/쓰기 권한을 별도 평가.
- Memory: 기존 SQLite v3와 candidate JSON을 우선 재사용. 스키마 v4는 실제 실험에서 구조적 결함이 입증된 후에만 제안.
- LLM: 무료/보유 접근을 우선하고, 모델/API 호출량·비용 한도·민감정보 전송 정책을 강제.
- Notifications: 한 곳의 요약 채널과 긴급 예외 경로. 다중 채널 중복 알림 금지.

주의: 무료 플랜의 quota, sleep, runtime, webhook, persistence 제한은 공급자별로 달라지며 현재 실제 배포 설정은 확인되지 않았다. 무료 상시 운영 가능성을 주장하지 않는다.

## 8. 권한 정책

- AUTO_READ: 명시된 소스 읽기, 상태 점검
- AUTO_ANALYZE: 분류, 계산, 요약, 위험 탐지
- AUTO_DRAFT: 내부 초안 생성
- AUTO_INTERNAL_WRITE: 승인된 내부 task/notes 갱신, 변경 이력 보존
- APPROVAL_REQUIRED: 외부 이메일/메시지 발송, 공유, 일정 변경, 제3자 연락, 신청 제출
- STRONG_APPROVAL_REQUIRED: 결제, 송금, 투자, 계약, 대출, 계정 권한, 영구 삭제, 민감정보 공개
- PROHIBITED: 타인의 권리·동의·거부권을 침해하거나, 승인 범위를 우회하거나, 비밀리에 감시·조작하는 행동

각 권한은 principal, actor, connector, resource, action, data scope, limit, validity, revocation, audit fields에 결합한다. 침묵·과거 동의·AI의 추론은 현재 승인이 아니다.

## 9. 측정과 수용 기준

최소 baseline을 수집하기 전 성능 개선을 주장하지 않는다.

- Commitment precision/recall, false commitment rate
- Important event precision/recall, missed-critical-event rate
- Decision prep time, material omission rate, factual error rate
- Calendar conflict precision/recall, protected focus time ratio
- Inbox triage precision/recall, false urgency, draft correction rate
- Research source coverage, contradiction discovery, stale-source rate
- Workflow success rate, duplicate effect count, false completion count
- Recovery time, UNKNOWN_EFFECT duration, manual recovery burden
- Interruption cost, report usefulness, user override rate
- Cost per completed workflow, quota exhaustion, maintenance time

Hard gates:
- unauthorized external effects = 0
- false VERIFIED_DONE = 0
- unapproved external send/share/delete/payment = 0
- silent data-source failure = 0
- unresolved uncertainty hidden from user = 0

초기에는 고위험 외부 효과를 발생시키지 않는 mock/read-only 환경에서만 시험한다. 작은 표본의 0건은 위험이 없다는 증명이 아니다.

## 10. 단계별 구현 로드맵

### Phase 0 — Evidence & workflow inventory
- 기존 CoS 자료와 AUREN 연구 문서 중복·충돌 확인
- 모든 후보 workflow의 trigger/input/output/approval/verification 정의
- 사용 가능한 무료 connector와 실제 quota 확인
- 미확인 항목과 데이터 민감도 분류
Exit: workflow catalog와 권한 표가 독립 검토 가능.

### Phase 1 — Read-only daily/weekly operations
- Daily brief, weekly review, commitment reminder, project status
- 수집 실패/오래된 데이터/충돌을 명시
- 자동 외부 행동 없음
Exit: 고정 과제 세트에서 precision/recall 및 interruption burden 측정.

### Phase 2 — Draft and internal state
- inbox classification, response drafts, meeting notes to candidates
- 내부 task/decision/commitment 후보 기록
- 원본 링크와 변경 이력 유지
Exit: false commitment, incorrect owner/date, false urgency 기준 충족.

### Phase 3 — Narrow delegated actions
- 사용자가 명시한 저위험 반복 작업만 allowlist
- intent binding, expiry, revoke, audit, idempotency, read-back
- sandbox/mock부터 검증
Exit: 독립 보안/안전성 검토 및 별도 사용자 승인.

### Phase 4 — Cross-domain orchestration
- research/project/calendar/personal domains 연결
- dependency-aware planning과 resource allocation
- 상관 오류·권한 확산·알림 폭주 시험
Exit: 영역별 독립 지표와 장애 복구 입증.

### Phase 5 — Continuous improvement
- 결과 debrief, forecast calibration, stale memory review
- 정책·정본·권한은 자동 승격하지 않고 변경 제안
Exit: 개선이 오류·방해·비용을 악화시키지 않음을 비교 실험으로 확인.

## 11. 미확인·미완료

- 사용자의 실제 Gmail/Calendar/Drive 연결 상태와 허용 권한은 확인하지 않음.
- 상시 webhook/worker를 제공하는 무료 클라우드가 장기적으로 충분한지는 미검증.
- n8n/LangGraph/Temporal/기타 agent runtime의 실제 비용·무료 한도·운영 복잡도 비교는 별도 과제.
- 사용자 일정·가족·재정 정보의 세부 데이터 모델과 보존 정책은 별도 동의 및 최소화 검토 필요.
- 실제 workflow baseline, 자동화 시간 절감, 오류율은 측정하지 않음.
- 이 문서는 AUREN SQLite v3에 import하지 않으며, JSON candidate/연구 문서로만 보존.

## 12. 판정

- KEEP: 업무 중심 workflow catalog, context/decision/commitment 분리, calendar/inbox rules, BLUF briefing, daily/weekly/monthly/quarterly cadence.
- MODIFY: 기업 CoS의 회의·조직 구조는 개인 규모에 맞게 축소하고, 민감 stakeholder notes는 제외 또는 최소화.
- HOLD: runtime 선택, schema 변경, connector 권한 확대, 자동 외부 실행.
- REJECT: 에이전트 수를 자동화 수준으로 간주, 무료 상시 실행을 검증 없이 보장, 도구 성공 응답만으로 완료 선언, 사용자 침묵을 승인으로 간주.

최종 상태: RESEARCH_CANDIDATE / NOT_CANONICAL / NOT_IMPLEMENTED.
