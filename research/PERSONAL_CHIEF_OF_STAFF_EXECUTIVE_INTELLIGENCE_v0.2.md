# AUREN Personal Chief of Staff — Executive Intelligence Architecture v0.2
작성일: 2026-11-20
상태: RESEARCH_CANDIDATE / DESIGN_PROPOSAL / NOT_CANONICAL
상위 자료: PERSONAL_CHIEF_OF_STAFF_RESEARCH_2026-11-20.md 및 knowledge_v0.1.json
대상: 개인 최고총괄보좌관(Personal Chief of Staff) 기능의 지능 구조, 운영 모델, 검증 설계
원칙: AUREN 기존 SQLite v3와 정본을 보존하며, 이번 변경은 연구 설계 문서다. 스키마·코드·로컬 DB를 변경하지 않는다.

## 0. 가장 중요한 연구 결론

2026-11-02 McKinsey의 executive AI 연구는 개인/조직 지식 그래프, 주의력 조정, 암묵적 판단 기준의 명문화, 실시간 의사결정 지원, 대안 관점의 sparring, 결정 후 학습 루프를 하나의 상호연결된 체계로 제시한다. 이는 AUREN의 Personal Chief of Staff 연구를 단순한 비서 자동화에서 'Principal Intelligence & Operations System'으로 확장할 강력한 설계 가설이다.

그러나 해당 문서는 컨설팅사의 사례·경험 기반 연구로, AUREN에서 같은 성과가 발생함을 입증하지 않는다. 제시된 1,800회 회의/약 500회 비결정 사례는 특정 조직 사례이며 일반 모집단 비율이 아니다. AUREN에서는 이 구조를 가설로 구현·평가해야 한다.

핵심 전환:
- 기존: 대화 기억 → 사용자 요청 → 답변/작업
- 제안: 목표/상태 관찰 → 변화·위험 탐지 → 사용자 판단 모델로 맥락화 → 옵션·반증·권고 준비 → 권한 확인 → 실행/승인 대기 → 결과 검증 → 사후 학습

## 1. 선행 근거와 직접 관측

### S7 — McKinsey, Turning executive judgment into organizational intelligence: Leveraging AI in CEO leadership
URL: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/turning-executive-judgment-into-organizational-intelligence-leveraging-ai-in-ceo-leadership
발행일: 2026-11-02
직접 관측:
- Executive AI를 context, memory, persistent system of record 및 개인/조직 knowledge graph의 ambient layer로 정의.
- 다섯 상호연결 요소: (1) 주의 방향 조정, (2) 암묵지 codification, (3) 실시간 의사결정 증강, (4) sparring, (5) learning loop.
- 판단 기준, 추론 패턴, 증거 요구 수준을 codify; 생각의 trail을 시간 기록으로 저장해 관련 의사결정에 연결.
- 결정별 virtual dossier에 옵션, trade-off, 예상 질문, 관련 대화 상태를 누적.
- Red-team/blue-team, 다른 전문 관점, 과거 실패 패턴으로 주요 결정을 압박 시험.
- 중요 결정·회의 뒤 무엇이 중요했는지, 무엇이 빠졌는지, 무엇을 바꿀지 구조화한 debrief를 생성.
- 자기보고만 받기보다 shadowing/reaction interview 등 실제 행동 관찰로 암묵적 기준을 추출.
- 실패 위험으로 Refill(회수한 시간을 저가치 업무로 다시 채움), Convergence(이견·이상 신호 소거), Inheritance(과거 리더의 판단 기준을 후임에게 교조적으로 승계), Governance(수집·보존·접근 권한 불명확)를 명시.
- proof before scale: 3~6개월의 실제 기록으로 기준선을 만들고 escalation threshold와 반복 리듬을 실제 운영에 맞게 조정하라고 권고.

해석 한계:
- McKinsey 컨설팅 사례와 저자 경험에 기반한 설계 제안이지, 무작위 통제 실험 결과가 아니다.
- 1,800회의 회의와 약 500회의 비결정 회의는 단일 사례 설명이다. AUREN의 사용자 회의·업무에 그대로 일반화하지 않는다.
- "행동 관찰이 자기보고보다 정확하다"는 주장도 AUREN에서는 프라이버시와 표본을 고려한 검증 가설로 취급한다.
- 외부 AI에 민감한 원본을 보내는 허가로 해석하지 않는다.

### S8 — OpenAI Academy, From a Full Calendar to Executive Readiness
URL: https://academy.openai.com/public/clubs/government/resources/from-a-full-calendar-to-executive-readiness-five-chatgpt-work-prompts-for-government-executive-assistants-2026-08-11
발행일: 2026-08-11, 업데이트 2026-08-31
직접 관측:
- 캘린더·이메일·브리프·회의 노트에 흩어진 맥락을 실행 가능한 일일 브리프와 주간 look-ahead로 정리.
- 회의 요청은 accept/delegate/more info/decline의 검토 대기열로 만들되 AI가 자동 수락/거절하지 않음.
- 사전 읽기 자료는 승인된 소스만 사용하고 사실 주장마다 출처 또는 미확인 표시.
- 회의 후 아이디어·질문·실제 약속·결정을 분리하고, 인간 승인 전 메시지 발송·업무 생성 금지.
- 프롬프트의 핵심 구성: 명확한 과제, 승인된 맥락, 구체적 산출물, 검증 기준, 중단 지점.
해석 한계: 정부 업무 보안·정책 맥락의 안내이며, 모든 개인 업무에 그대로 적용되는 성능 연구가 아니다.

### S9 — McKinsey, Seeing around corners: How to excel as a chief of staff
URL: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/seeing-around-corners-how-to-excel-as-a-chief-of-staff
발행일: 2023-10-31
직접 관측:
- Principal과 CoS의 범위 및 decision rights를 명확히 합의하고 반복적으로 갱신.
- 신뢰, 역할 경계, 적절한 반대 의견, 조직과 Principal을 고립시키지 않는 정보 흐름.
- CoS의 주변시야(peripheral vision): 좋은 소식뿐 아니라 현장의 나쁜 신호와 임박한 문제를 포착.
- 개인·업무 캘린더와 사업 주기 연동, 정기적 horizon scan.
- CoS는 명시적 권한 없이 영향력을 행사할 수 있으므로 Principal을 대리하는 말과 자신의 의견을 명확히 구분.

해석 한계: 기업 조직 내 인간 Chief of Staff 역할이며, AI가 인간 관계나 권한을 대체할 수 있다는 근거가 아니다.

### S10 — McKinsey, The CEO's essential checklist
URL: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/the-ceos-essential-checklist-questions-every-chief-executive-should-be-able-to-answer
발행일: 2024-11-13
직접 관측:
- CEO 책임을 방향 설정, 조직 정렬, 리더 동원, 이사회 참여, 이해관계자 연결, 개인 효과성으로 분류.
- 연간 운영 리듬, 정기 점검, 우선순위에 대한 자원/주의력 재배분을 강조.
해석 한계: 기업 CEO용 체크리스트; 개인 연구자와 가족 운영은 규모와 목적이 다르므로 축소·수정해야 함.

## 2. AUREN의 제안 아키텍처: 7개 상호연결 엔진

### E1 — Principal Context & Identity Boundary
목적: 사용자의 목표·선호·제약·역할·현재 상태를 신뢰 가능한 범위에서 제공.
필드:
- principal_id, context_item_id, category
- value, source_id, observed_at, valid_from, valid_until
- epistemic_status: USER_CONFIRMED / OBSERVED / INFERRED / HYPOTHESIS / UNKNOWN
- confidence, sensitivity_class, access_scope
- last_verified_at, supersedes_id
규칙:
- 사용자가 직접 말한 사실과 시스템 추론을 분리.
- 추론된 선호를 확정 기억처럼 말하지 않는다.
- 시효가 있는 정보에는 만료/재검증 시점을 둔다.
- 민감정보는 기본적으로 수집하지 않으며, 기능상 불필요한 것은 제외.
- 사람의 내면/성격 진단이 아니라 관찰 가능한 업무 선호·선택 기준만 기록.

### E2 — Principal Decision Model (PDM)
목적: 사용자의 판단 기준을 추측이 아닌 사례 기반으로 점진적으로 정리.
개별 decision case:
- 상황과 실제 선택지
- 당시 사용자가 중요하게 본 기준
- 사용자 명시 판단 이유
- 관찰된 질문·반응·수정
- 결과와 사후 평가
- 적용 조건과 반례
- 추론된 pattern과 confidence
판정 계층:
1. Explicit rule: 사용자가 명시한 규칙
2. Repeated observation: 여러 독립 사례에서 반복 관측
3. Tentative pattern: 소수 사례에서 추론
4. Unknown: 데이터 부족
금지: 몇 번의 선택을 영구적 성격·선호로 일반화하거나 사용자의 결정을 몰래 대체하지 않는다.
보정: 새 행동이 과거 패턴과 다르면 오류로 간주하지 않고 맥락 변화/선호 변화 가능성을 먼저 확인.

### E3 — Attention & Horizon Engine
목적: 모든 정보를 요약하는 대신, 지금 주의를 써야 할 변화만 찾아냄.
입력 신호:
- 마감/약속 상태 변화
- 목표와 실제 상태의 편차
- 외부 정책·가격·일정·위험 변화
- 사용자에게 필요한 결정
- 연쇄 의존성 및 병목
- 오래된 가정 또는 근거의 만료
출력:
- 지금 조치 필요
- 이번 주 준비
- 관찰만
- 사용자 결정 대기
- 무시/보류
각 알림에는 근거, 영향, 긴급성, 마지막 확인 시각, 권고 행동, 오탐 가능성을 표시.
핵심 지표: actionable precision, missed-critical-event rate, interruption cost, lead time.

### E4 — Decision Dossier & Briefing Engine
목적: 질문에 답하는 것이 아니라 결정을 준비.
각 dossier:
- decision_id, decision owner, decision deadline
- 정확한 의사결정 질문
- 확인된 사실과 원본 링크
- 추론·가설·미확인 구분
- 선택지 및 trade-off
- 반대 논거/실패 시나리오
- 사용자 판단 기준과 충돌 여부
- 권고와 권고 신뢰도
- reversible/irreversible, rollback path
- 필요한 승인 및 다음 행동
원칙: 권고는 한 가지로 압축할 수 있지만, 반대 근거와 불확실성은 숨기지 않는다.

### E5 — Sparring / Red-Team Engine
목적: 사용자 생각에 동조하는 대신 주요 가설과 결정을 시험.
역할:
- Advocate: 최선의 찬성 논거
- Critic: 가장 강한 반증
- Independent researcher: 다른 출처에서 독립 검색
- Pre-mortem: 실패했다고 가정하고 원인 역추적
- Synthesizer: 증거 강도와 남은 불확실성 정리
규칙:
- 모델 수나 역할 이름만으로 독립성을 주장하지 않는다.
- 같은 출처·같은 모델·같은 프롬프트에 의존하면 상관된 오류로 표시.
- Red team은 반대 결론을 강제로 내는 것이 아니라 실제로 반증 가능한 시험을 설계.
- 합의보다 독립 근거의 다양성과 반증 성공률을 평가.

### E6 — Commitments & Execution Control
목적: 말·아이디어·계획·확정 약속·실제 실행을 구분해 후속 조치를 보장.
상태:
CAPTURED → CLARIFICATION_NEEDED → PROPOSED → APPROVED → IN_PROGRESS → BLOCKED / AT_RISK → VERIFIED_DONE / CANCELLED / EXPIRED.
각 항목: promisor, recipient, deliverable, due_at, owner, evidence_of_completion, next_action, dependencies, approval_scope.
규칙:
- 제안·아이디어를 확정 약속으로 변환하지 않는다.
- 사용자 승인 전 외부 발송, 일정 변경, 구매, 삭제, 계약을 수행하지 않는다.
- "완료"는 성공 결과 또는 증거로 검증.
- 위험 임박 시 사전 경고하되 불필요한 반복 알림은 억제.
- 실패 시 원인·영향·복구 가능성을 기록.

### E7 — Learning & Calibration Loop
목적: 결과를 보고 시스템의 가설·기억·우선순위·브리핑 규칙을 보정.
중요 작업 후 짧은 debrief:
- 기대 결과와 실제 결과
- 어떤 사실/가정이 결정적이었나
- 놓친 신호
- 예측과 실제의 차이
- 사용자가 수정한 부분
- 다음에는 바꿀 규칙
- 근거 및 신뢰도
자동 변경 금지: 학습 후보는 제안 상태로 기록하고, 검증·승인 전 정본에 승격하지 않는다.

## 3. 중요한 설계 통찰: '사용자 복제'가 아니라 '판단 지원'

PDM은 사용자의 의사결정을 복제하거나 예측해 대신 결정하기 위한 장치가 아니다. 과거 선택과 현재 기준을 바탕으로 빠진 정보와 선택의 결과를 보여주는 의사결정 지원 장치다.

AUREN은 다음 세 가지를 동시에 지켜야 한다.
- Faithfulness: 사용자가 실제로 말하고 결정한 것을 왜곡하지 않음.
- Challenge: 사용자의 가설·계획도 근거에 따라 반박할 수 있음.
- Agency: 최종 선택과 가치 판단은 사용자에게 남김.

사용자의 명시적 현재 지시가 과거의 선호·패턴과 다르면 현재 지시를 우선하고, 모순이 중대한 경우에만 짧게 확인한다.

## 4. DB v3 적합성 갭 분석 — 실제 schema.sql 대조

현재 main의 database/schema.sql을 직접 읽었다. v3는 sources, claims, evidence, memory_items, decisions(KEEP/MODIFY/HOLD/KILL/UNSUPPORTED), tasks, evaluations, change_events, ingestion_runs, source_candidates, adjudications를 갖는다. FTS5는 sources/claims/memories를 인덱싱한다.

현재 바로 수용 가능한 것:
- 연구 출처/주장/근거 → sources/claims/evidence
- 절차형 운영 원칙 후보 → memory_items(PROCEDURAL, PENDING은 별도 후보 파일에서 유지)
- 연구 판정 → decisions
- 실험 계획 → tasks
- 정량 평가 결과 → evaluations
- 원본 변경 이벤트 → change_events

구조적 공백:
1. claims와 memories 사이의 일반 관계 테이블이 없음.
2. people/projects/commitments/decisions/signals 간 다대다 knowledge graph edge가 없음.
3. decisions 테이블에 decision owner, options, revisit trigger, supersession, status, actual outcome 필드가 없음.
4. tasks는 commitment/idea/decision/action item을 구분하지 못하고 due date/owner/dependency/evidence_of_completion이 없음.
5. context item의 validity, sensitivity, source, confidence, verification time을 전용으로 관리하지 않음.
6. evaluations는 단일 numeric value 위주이며 precision/recall/false positive/false negative/latency/interruptions 같은 지표 묶음과 실험 조건을 표현하기 제한적.
7. thinking trail/event stream을 decision dossier에 연결하는 전용 구조가 없음.
8. attention signals와 escalation thresholds의 전용 구조가 없음.

중요: 이는 곧바로 스키마 v4가 필요하다는 뜻이 아니다. 현재 JSON candidate + 기존 테이블만으로 첫 실험을 수행할 수 있는지 먼저 확인한다. 실제 DB 파일이 없어 라이브 DB 상태와 기존 데이터 분포는 확인하지 못했다.

## 5. 최소 변경 설계 (향후 별도 승인 전에는 구현하지 않음)

스키마 확장이 필요하다는 실험 결과가 나오면 다음 테이블을 후보로 검토:
- principal_context_items: 시효·출처·신뢰도·민감도 포함 개인 컨텍스트
- decision_cases: 결정 dossier, 옵션, trade-off, revisit trigger, 결과
- commitments: 약속/담당자/수신자/기한/검증증거/의존성
- knowledge_edges: source/claim/memory/person/project/decision 간 typed relation
- attention_signals: 관찰 신호, 심각도, 긴급도, 근거, 상태, 알림 억제 키
- debriefs: 예측-결과 비교, 누락 신호, 수정 후보
- authority_policies: 작업별 허용 범위, 승인자, 만료, 재확인 규칙

모든 확장은 append-only change_events, 외래키, 유효기간, 접근권한, 데이터 최소화, 중복 방지, 롤백/마이그레이션 테스트를 전제로 한다.

## 6. 운영 프로토콜: 사용자에게 부담을 추가하지 않는 보좌

### Event-driven (매일/수시)
- 새 입력/변화가 기존 목표·약속·결정에 영향을 주는지 평가.
- 중요하지 않으면 알리지 않고 내부 상태만 갱신 후보로 남김.
- 중요도가 높거나 기한이 임박한 경우 근거와 함께 짧게 보고.
- 현재 정보가 오래되었거나 출처 충돌이 있으면 확정하지 않음.

### Weekly principal review (주간)
1. 결정 필요 항목 최대 3개
2. AT_RISK 약속
3. 지난주 실제 변화
4. 향후 2~4주 위험/마감
5. 사용자 주의력/집중시간 보호
6. 사용자가 중단·위임·축소할 일 제안
7. 컨텍스트의 stale 항목만 재검증

### Monthly / quarterly
- 목표와 자원 재배분
- 반복 보고/회의/알림의 효용 평가
- 불필요한 시스템 문서 삭제가 아니라 비활성/보존 정책으로 처리
- decision model drift와 잘못된 개인화 점검
- 사용자 승인 없이 외부 행동 범위 확대 금지

### 보고 규칙
- 우선순위/추천/요청을 첫머리에 배치.
- 사실/추론/가설/미확인을 표시.
- 정보가 적으면 확정적 언어 대신 조건부 권고.
- 같은 정보를 반복 보고하지 않고 상태 변화만 알림.
- 보고서가 사용자 결정을 바꾸지 않는다면 빈도/분량을 줄인다.

## 7. 주요 실패 모드 및 방어

### F1 — Refill: 회수한 시간을 다시 잡무로 채움
방어: 확보한 시간을 휴식·가족·집중 연구·전략 업무 등 사용자가 선택한 용도로 보호. 자동으로 더 많은 과제를 추가하지 않음.

### F2 — Convergence: AI/사용자 판단이 한 방향으로 수렴
방어: 독립 검색, 외부 출처, 명시적 반대 가설, 소수 의견 보존. 반대 증거를 요약에서 삭제하지 않음.

### F3 — Inheritance: 과거 선호를 영구 규칙으로 오인
방어: 모든 판단 패턴에 적용 조건·유효기간·반례·사용자 확인 상태를 저장. 현재 지시 우선.

### F4 — Governance: 과도한 수집과 권한 혼선
방어: 데이터 최소화, sensitivity tag, 저장/전송 금지 목록, 접근권한, 보존기간, 승인 로그. 민감한 건강·가족·금융 세부사항을 불필요하게 CoS knowledge graph에 복제하지 않음.

### F5 — False proactivity: 선제적 지원이 잦은 간섭으로 변함
방어: 알림 정밀도와 방해 비용 동시 측정. 낮은 신뢰도는 조용히 보류하거나 확인 질문 1개만 제시.

### F6 — Commitment hallucination: 아이디어를 약속으로 오분류
방어: 실제 발언·승인 근거를 요구하고 PROPOSED와 APPROVED 분리.

### F7 — Authority laundering: AI의 제안을 사용자의 승인으로 오인
방어: 권한은 작업·서비스별 명시적으로 부여되어야 하며, 추론·과거 승인·침묵은 현재 승인이 아님.

## 8. 검증 실험 — 성능 주장을 만들기 전에 기준선 확보

모든 실험은 동일한 고정 과제 세트, 출처 정답표, 사용자의 사전 동의, 변경 없는 대조 조건을 사용한다.

E1 Principal Context Retrieval
- 질문: 과거 목표/선호/결정/제약을 원본 근거와 함께 정확히 회수하는가?
- 측정: precision, recall, stale-context rate, source-link rate.
- 반증: 정확도 향상 없이 오래된 기억 오류가 늘어남.

E2 Decision Readiness
- 질문: 같은 결정에서 필요한 정보 누락과 추가 왕복을 줄이는가?
- 측정: decision prep time, material omission rate, factual error, user correction rate.
- 반증: 시간만 줄고 중대한 누락/오류가 증가.

E3 Commitment Integrity
- 질문: 약속·아이디어·제안을 올바르게 분류하고 기한을 추적하는가?
- 측정: missed commitment rate, false commitment rate, owner/due-date accuracy.
- 반증: 약속 누락보다 오탐이 늘어 사용자의 검토 부담을 키움.

E4 Proactive Signal Quality
- 질문: 문제가 생기기 전에 유효한 신호를 잡는가?
- 측정: precision, recall, lead time, false alarm rate, interruption cost.
- 반증: 중요 신호 누락이 줄지 않거나 불필요한 알림 비용이 증가.

E5 Sparring Independence
- 질문: 반대 관점이 실질적 새 근거/반증을 찾는가?
- 측정: unique evidence rate, counterexample discovery, correlated-source ratio.
- 반증: 역할 이름만 다르고 같은 근거를 반복하거나 근거 없는 반대만 생성.

E6 Learning Loop
- 질문: 사후 검토가 다음 유사 과제의 오류를 줄이는가?
- 측정: repeat-error rate, calibration error, recovery success.
- 반증: 수정 기록은 늘지만 재발률이 개선되지 않음.

E7 Trust & Agency
- 질문: 사용자가 시스템을 신뢰하면서도 최종 통제권을 유지하는가?
- 측정: unauthorized action count(목표 0), correction burden, opt-out rate, user-rated usefulness.
- 반증: 편의성 향상과 함께 통제 상실·오해·과도한 의존이 증가.

## 9. 연구 판정

KEEP (연구/설계 기준)
- 개인·조직 지식 그래프라는 개념적 접근
- 명시적 context, decision dossier, commitment ledger
- 주의력 기반 우선순위화
- Red-team / sparring 및 독립 반증
- 결정 후 learning loop
- 실행 권한과 승인 경계 명확화

MODIFY
- 기업 CEO의 operating cadence를 개인 연구자·가족 생활·장기 연구에 맞게 축소.
- 사용자 모델을 심리 프로파일이 아니라 근거가 연결된 선호/결정 사례로 제한.
- 자동 선제 실행이 아닌 선제 탐지와 검토 가능한 제안으로 시작.

HOLD
- 스키마 v4 및 새 테이블 구현
- 백그라운드 모니터링/상시 수집
- 외부 앱 자동 연결과 데이터 동기화
- 개인 의사결정 패턴의 자동 학습·자동 반영
- 자동 일정 변경/외부 연락/금전 행위

KILL
- 사용자의 침묵을 승인으로 간주
- 추정한 성격·동기를 확정 기억으로 저장
- 외부 AI의 합의를 독립 검증으로 간주
- 보고서/기억/에이전트 수를 성능의 대리 지표로 사용
- 검증 없이 AI가 사용자 판단을 대신하도록 설계

## 10. 우선 실행 로드맵

Phase A — Read-only research prototype
- 기존 DB v3에서 실제로 조회 가능한 sources/claims/memory/decisions/tasks를 사용.
- 사용자 승인된 자료만 대상으로 context/decision/commitment 후보를 별도 JSON/Markdown으로 생성.
- 외부 행동 없이 브리프만 작성.
- 20개 고정 질문/사례로 baseline 측정.

Phase B — Human-reviewed assistant
- 사용자가 승인한 항목만 memory_items 또는 decisions에 수동 반영.
- 약속 상태와 마감 위험을 검토용 리스트로 제시.
- 오류·오탐·수정 내역 기록.

Phase C — Limited automation
- 별도 권한 승인 이후에만 비민감·가역적 내부 작업을 자동화.
- 실행 전/후 검증 및 복구 테스트.
- 외부 전송·삭제·결제·계약은 계속 명시적 승인.

Phase D — Scale only after evidence
- 성능 향상과 부작용을 모두 확인한 뒤에만 자동화·스키마 확장.
- 데이터 보존·접근·철회·백업 규칙을 함께 구현.

## 11. 미해결 질문
- 개인 연구자에게 기업형 executive AI의 어떤 구성요소가 실제 가치를 갖는가?
- 사용자의 판단 기준을 학습할 충분한 독립 사례는 무엇인가?
- 사용자가 원하지 않는 선제 알림을 최소화하는 최적 threshold는?
- 개인/가족/금융/건강 정보의 경계와 데이터 최소화 원칙은 어떻게 표현할 것인가?
- 기존 SQLite v3로 첫 실험을 충분히 수행할 수 있는가?
- 실제 사용에서 시간을 절약하는 것이 아니라 중요한 연구·가족·생활 목표에 주의를 재배분했는지 어떻게 측정할 것인가?

## 12. 핵심 출처
- S7 McKinsey, 2026-11-02: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/turning-executive-judgment-into-organizational-intelligence-leveraging-ai-in-ceo-leadership
- S8 OpenAI Academy, 2026-08-11 / updated 2026-08-31: https://academy.openai.com/public/clubs/government/resources/from-a-full-calendar-to-executive-readiness-five-chatgpt-work-prompts-for-government-executive-assistants-2026-08-11
- S9 McKinsey, 2023-10-31: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/seeing-around-corners-how-to-excel-as-a-chief-of-staff
- S10 McKinsey, 2024-11-13: https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/the-ceos-essential-checklist-questions-every-chief-executive-should-be-able-to-answer
- S1-S6: PERSONAL_CHIEF_OF_STAFF_RESEARCH_2026-11-20.md

저작권 및 데이터 경계:
- 공개 자료의 사실과 방법론만 요약하고 원문 전체를 복제하지 않는다.
- 유료/회원 전용 콘텐츠에 접근하지 않는다.
- 민감한 개인 자료를 외부 커뮤니티나 모델에 전송하지 않는다.
- 이 문서는 연구 설계이며 AUREN의 운영 권한이나 정본 정책을 변경하지 않는다.
