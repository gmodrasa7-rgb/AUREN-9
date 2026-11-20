# AUREN Personal Chief of Staff Research v0.1
작성일: 2026-11-20
상태: RESEARCH_CANDIDATE / NOT_CANONICAL
대상: 개인 최고총괄보좌관(Personal Chief of Staff), Executive Assistant, Executive Business Partner 운영 지식
범위: 공개된 전문 커뮤니티·공식 자료·무료 실무 가이드. 유료 멤버십 가입, 비공개 자료 접근, 자동 스크래핑은 수행하지 않음.

## 1. 요약 판단

AUREN에 가장 유용한 외부 지식은 특정 AI 에이전트 프레임워크가 아니라, 인간 Chief of Staff가 실제로 유지하는 운영 문서와 업무 리듬이다. 공개 자료에서 반복되는 중심 구조는 다음과 같다.

1. Context File: 사용자의 현재 우선순위, 제외된 목표, 선호 정보 형식, 결정 이력, 용어.
2. Decision Log: 결정·근거·기각 대안·결정권자·재검토 조건.
3. Commitments List: 누가 누구에게 무엇을 언제까지 약속했는지, 위험 상태와 다음 행동.
4. Executive Brief: 요청/결정사항과 권고를 먼저 제시하고 맥락·관계자·위험·후속조치를 압축.
5. Weekly Executive Update: 결정이 필요한 사항, 진척, 향후 2~4주 위험, 1:1 논의 주제.
6. Calendar & Attention Rules: 시간 예산, 예약 기준, 집중시간, 일정 수락·거절 권한.
7. Operating Rhythm: 일간 비동기 확인, 주간 검토, 월간·분기별 우선순위 재설정.

AUREN은 이 문서들을 별도 중복 저장소로 만들지 않고, 기존 SQLite v3의 sources/claims/evidence/memory_items/decisions/tasks/evaluations와 연결하는 것을 우선한다.

## 2. 조사한 전문 커뮤니티와 자료

### S1 — Chief of Staff Network
URL: https://www.chiefofstaff.network/
관련 공개 자료:
- Toolkit: https://www.chiefofstaff.network/guides/toolkit
- Context management: https://www.chiefofstaff.network/guides/chief-of-staff-context-file
- Operating cadence: https://www.chiefofstaff.network/guides/operating-cadence
- CEO briefing: https://www.chiefofstaff.network/guides/briefing

관측:
- 공개 Toolkit은 40개 이상의 무료 템플릿을 제시한다.
- 6개 핵심 운영 문서로 리더십 회의 의제, 결정 로그, 주간 업데이트, 브리프, 컨텍스트 파일, 캘린더 규칙을 제안한다.
- 2026 Pathways Report 관련 공개 페이지는 2026년 6~10월의 1,819개 채용공고를 분석했다고 설명한다. 페이지에 기재된 직무 요구 빈도는 operating cadence/OKR/KPI 61%, executive communications 46%, strategy/annual planning 43%, cross-functional initiatives 41%, decision thought partner 37%, board/investor work 33%다.
- 이 비율은 해당 기관이 분석한 채용공고 표본에서의 빈도이지, CoS 업무의 객관적 성과 기여도나 전체 노동시장 대표값으로 해석하면 안 된다.
- 공개 가이드는 템플릿을 먼저 정하고 도구를 나중에 선택하며, 실제 사용·의사결정에 영향을 주지 않는 문서는 폐기 또는 빈도 축소하라고 권한다.
- Context 관리 흐름은 Capture → Curate → Direct → Check. 결정은 24시간 내 기록, 회의 결정·담당자·기한은 2시간 내 공유하는 운영 규칙을 예시로 든다.
- 브리프는 요청과 권고를 첫머리에 두고, 중요한 2~3개 회의에만 상세 브리프를 만들며, 250단어 이내를 권장한다.

평가: AUREN의 개인 컨텍스트, 약속 추적, 의사결정 지원, 브리핑 템플릿 설계에 가장 직접적인 공개 자료. 기관이 제공하는 유료 PRO 네트워크·회원 전용 자료는 조사 범위 밖.

### S2 — Chief of Staff Association (CSA)
URL: https://www.csa.org/
Membership: https://www.csa.org/membership/

관측:
- 75개국 이상의 글로벌 네트워크, Slack 커뮤니티, 멘토링, 주간 온라인 세션, 저널·리포트·리소스 라이브러리를 공개적으로 안내한다.
- 공식 사이트는 24개 역량, 6개 영역, 3개 기여 방식으로 CoS 전문성을 구조화한 Impact Framework를 설명한다.
- 멤버십/인증 경로의 공개 가격은 USD 4,950부터 제시된다. 구매·가입하지 않았다.
- 리소스 라이브러리와 멤버십 커뮤니티의 실제 콘텐츠는 공개 웹에서 전부 확인할 수 없으므로, 프레임워크의 상세 내용은 별도 검증 전까지 수집 후보로만 둔다.

평가: 전문 역량 프레임워크와 커뮤니티 운영 구조를 파악하는 기준점. 무료 공개 자료만 사용하며 유료 가입은 하지 않는다.

### S3 — EA How To
URL: https://eahowto.mykajabi.com/

관측:
- Executive Assistant를 위한 전문 네트워크로 스스로 소개한다.
- Plus 멤버십은 실무 리소스, 베스트 프랙티스, 동료 조언, 웨비나 다시보기(사이트 표기 80개 이상)를 제공한다고 설명한다.
- 멤버십의 실제 가격·전체 강의 내용·효과는 이번 공개 조사만으로 확인하지 못했다.

평가: 일정·이메일·임원 지원·커뮤니케이션 등 EA 실무 관점의 추가 조사 후보. 유료 가입이나 콘텐츠 접근은 하지 않았다.

### S4 — Chief of Staff Network public toolkit series
URL: https://www.chiefofstaff.network/series/toolkit

관측:
- CEO 브리핑, CEO 목소리의 커뮤니케이션, 리더십 회의 운영, 캘린더·인박스, 컨텍스트 관리, 이해관계자 관리 등을 반복 업무 단위로 분류한다.
- 템플릿은 월 1회 이상 반복 사용되고, 다른 사람이 읽으며, 실제 결정 또는 대화를 바꾸는 경우에만 유지하라는 품질 기준을 제시한다.

평가: 문서 템플릿을 무분별하게 늘리지 않기 위한 유지·폐기 기준으로 활용 가능.

## 3. AUREN 적용 가능한 운영 지식 (후보)

### K1 — Principal Context File
필드 후보:
- 목표/우선순위와 순위
- 이번 기간에 하지 않기로 한 일(negative priorities)
- 완료 정의 및 성공 지표
- 사용자의 정보 형식·언어·톤 선호
- 중요한 과거 결정과 재검토 조건
- 프로젝트/관계자별 책임과 연결
- 용어집
- 각 섹션의 last_verified_at, source_ref, confidence

갱신 제안: 변경 발생 시 이벤트로 기록하고, 주간 검토에서 현재성을 재확인. 사용자가 명시한 선호와 시스템이 추론한 선호는 별도 구분한다.

### K2 — Decision Log
필드 후보:
decision_id, date, subject, decision, rationale, alternatives_rejected, decision_owner, contributors, revisit_trigger, source_refs, status.
규칙: 과거 결정을 덮어쓰지 않는다. 번복은 새 결정으로 추가하고 이전 결정을 SUPERSEDED로 연결한다. 근거가 불충분하면 결론을 만들지 말고 OPEN/UNVERIFIED로 둔다.

### K3 — Commitments Register
필드 후보:
commitment_id, made_at, promisor, recipient, deliverable, due_at, status(ON_TRACK/AT_RISK/MISSED/DONE/UNKNOWN), next_action, owner, source_ref.
규칙: 모든 약속에 담당자·기한·검증 가능한 완료 조건을 둔다. 위험 상태는 마감 전에 알려야 한다. 완료 선언은 외부 결과 또는 근거로 검증한다.

### K4 — Executive Brief
순서:
1. 결정/요청사항
2. 권고안과 이유
3. 핵심 사실·출처
4. 대안과 기각 이유
5. 위험·불확실성·미확인
6. 관련자 및 후속 행동
7. 필요한 승인/권한

긴 조사와 한 페이지 브리프를 분리한다. 숫자·이름·날짜를 원본 없이 생성하지 않는다.

### K5 — Weekly Principal Update
섹션:
- 사용자 결정이 필요한 항목(권고·기한 포함)
- 지난 보고 이후 실제 변경
- 향후 2~4주 일정·기회·위험
- 기한 임박/지연 약속
- 다음 대화에서 다룰 단일 핵심 주제
보고는 정보량이 아니라 의사결정과 행동의 개선으로 평가한다.

### K6 — Attention & Calendar Policy
필드 후보:
- 시간 예산 및 보호해야 할 집중 시간
- 일정 수락·거절 기준
- 준비시간·이동시간·회복시간
- 반복 일정의 목적과 산출물
- 사용자 승인 없이 일정 생성/변경/취소 금지 범위
주의: AUREN에 일정 자동 생성·변경 권한을 부여하는 것은 별도 권한 정책과 사용자 승인 전까지 HOLD.

### K7 — Operating Rhythm
일간: 약속·마감·긴급 위험 확인.
주간: 우선순위·결정·약속·컨텍스트 정합성 검토.
월간: 반복 업무/회의가 실제 가치를 만드는지 평가.
분기: 목표·비목표·자원·성공 조건 재설정.
원칙: 의사결정이 없는 회의/보고는 비동기 문서로 전환 후보.

## 4. AUREN 기존 DB와 매핑

현재 main의 README와 database/schema.sql에서 확인한 SQLite v3 구조에 대한 문서 수준 매핑이다. 이번 작업에서 SQLite 파일을 직접 열거나 변경하지 않았다.

- sources: S1~S4 공개 자료의 canonical URL, publisher, access date, title, summary.
- claims: 공개 자료에서 직접 관측된 개별 방법론 주장과 AUREN 적용 가설을 분리.
- evidence: 각 claim에 SUPPORTS/CONTRADICTS/QUALIFIES 방향으로 source 및 locator 연결.
- memory_items: K1~K7 중 검증·채택된 운영 원칙을 PROCEDURAL 또는 SEMANTIC로 저장. 현재는 candidate.
- decisions: KEEP/MODIFY/HOLD/KILL 판정 및 이유 기록.
- tasks: 후속 조사·벤치마크·DB 적재 상태 추적.
- evaluations: 브리프 유용성, 약속 누락률, 정보검색 정확도, 잘못된 선제 행동률, 사용자 수정률 등을 측정.

## 5. 검증과 반증 기준

공개 가이드의 권고를 AUREN에 적용했을 때 실제 이득이 생기는지는 아직 입증되지 않았다. 다음 실험이 필요하다.

- E1 Context retrieval: 과거 목표/선호/결정 질문의 정확도와 근거 연결률을 측정.
- E2 Commitment recall: 일정 기간의 실제 약속 중 누락·오탐·기한 오류 측정.
- E3 Brief utility: 사용자가 결정에 도달하는 시간, 추가 질문 수, 사실 오류를 측정.
- E4 Proactivity precision: 선제 알림 중 실제 유용한 비율과 불필요한 방해 비율 측정.
- E5 Calendar protection: 집중시간 침해, 일정 충돌, 승인되지 않은 변경을 측정.
- E6 Staleness: 변경된 선호·목표·결정이 오래된 메모리에 남는 비율과 수정 전파 지연 측정.

대조군 없이 "더 똑똑해졌다"고 결론 내리지 않는다. 소규모 사용자 승인 테스트, 고정된 과제 세트, 사전 정의된 성공 기준을 사용한다.

## 6. 경쟁 가설 및 제한

- H1: 명시적인 context/decision/commitment 기록이 비정형 대화 요약만 쓰는 것보다 회수 정확도를 높인다. 반증: 통제된 테스트에서 유의미한 개선이 없거나 stale context 오류가 증가.
- H2: 권고 우선 브리프가 긴 요약보다 의사결정 효율을 높인다. 반증: 결정 정확도·시간·사용자 수정률이 개선되지 않음.
- H3: 일정 규칙과 주간 운영 리듬이 선제적 보좌의 누락을 줄인다. 반증: 불필요한 알림·일정 변경·업무 부하가 증가.
- 표본 편향: CoS Network의 직무공고 분석은 해당 사이트의 방법론과 기간에 종속된다.
- 생존자/자기보고 편향: 커뮤니티 콘텐츠는 성공 사례를 과대표현할 수 있다.
- 외적 타당성: 기업 CEO를 지원하는 인간 CoS의 방식이 개인·가족 연구 보좌 환경에 그대로 적용된다는 보장은 없다.
- 개인정보: 사람에 대한 주관적·민감한 평가를 공유 컨텍스트 파일이나 외부 AI에 저장하지 않는다. 관찰 가능한 업무 사실과 명시적 선호만 기록한다.
- 자동화: 공개 자료 열람은 근거 수집이지, 사용자 대신 외부 연락·게시·일정 변경·구매를 승인하는 것이 아니다.

## 7. 현재 판정

- KEEP: 출처 추적 가능한 Context File, Decision Log, Commitments Register, Brief, Weekly Update의 문서 패턴.
- MODIFY: 기업형 주간/분기 운영 리듬을 개인 연구자와 가족·생활 맥락에 맞게 축소하고, 사용자 일정·권한 정책을 우선.
- HOLD: 자동 일정 변경, 자동 외부 연락, 사람에 대한 추정형 stakeholder profiling, 유료 커뮤니티 접근.
- UNSUPPORTED: 공개 커뮤니티 자료만으로 개인화 CoS의 성과 향상이나 자율적 지능 향상을 주장하는 것.

## 8. 미완료 사항

- EA How To의 무료 공개 자료와 실무 글 추가 조사.
- Chief of Staff Association의 공개 저널·리포트 중 무료 원문 검토.
- 한국어 CEO 비서/임원 비서/수행비서 커뮤니티의 공개 자료 탐색.
- K1~K7에 대한 AUREN 기존 메모리·기능과 중복/충돌 분석.
- JSON seed를 실제 SQLite v3에 안전하게 적재하는 importer 또는 수동 검토 절차 구현.
- AUREN 기준선 과제와 측정 지표 확정.

## 9. 주요 출처
1. Chief of Staff Network, Tools and templates for Chiefs of Staff, updated 2026-11-12: https://www.chiefofstaff.network/guides/toolkit
2. Chief of Staff Network, How a Chief of Staff manages context, updated 2026-11-12: https://www.chiefofstaff.network/guides/chief-of-staff-context-file
3. Chief of Staff Network, How to build an operating rhythm, updated 2026-11-12: https://www.chiefofstaff.network/guides/operating-cadence
4. Chief of Staff Network, How to brief your CEO, updated 2026-11-12: https://www.chiefofstaff.network/guides/briefing
5. Chief of Staff Association, Membership and professional framework: https://www.csa.org/membership/
6. EA How To, public membership description: https://eahowto.mykajabi.com/

저작권: 원문 전체를 복제하지 않고 사실 요약과 출처 링크만 보존. 이 문서는 독립 연구 요약이며 각 커뮤니티의 유료 회원 전용 자료를 포함하지 않는다.
