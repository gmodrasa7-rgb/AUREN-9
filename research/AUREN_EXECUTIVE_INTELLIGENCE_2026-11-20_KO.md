# AUREN Executive Intelligence — 2026-11-20 통합 적용 기록

- 기준일: 2026-11-20 (KST)
- 상태: DRAFT / REVIEW_REQUIRED
- 목적: 개인 최고총괄보좌관(Chief of Staff) 및 AI 비서 연구에서 오늘 확보한 후보·운영 패턴을 AUREN/IVS-0R에 연결한다.
- 승격 규칙: 본 문서는 연구 후보와 운영 설계 기록이다. 실제 구축·지속 감시·외부 효과 검증·정본 승격을 의미하지 않는다.

## 1. 오늘의 연구 입력과 출처군

### 1.1 AI/에이전트 커뮤니티 후보

오늘 대화에서 AUREN 연구목적의 편집 후보로 다음 목록이 제시되었다. 이는 객관적 절대 순위가 아니라 학습 대상 후보이며, 각 커뮤니티의 현재 활동량·품질·접근성은 별도 재검증 대상이다.

- 1차 후보 5: r/LocalLLaMA, Hugging Face Forums, OpenAI Developer Community, r/MachineLearning, r/AI_Agents.
- 확장 후보 10: LocalLLaMA, Hugging Face Forums, AI_Agents, MachineLearning, Latent Space, OpenAI Developer Community, LangChain Community, EleutherAI, n8n Community, Hacker News.
- 별도 탐색 후보: The Colony, 봇마당.
- 평가 시 회원 수·홍보성 게시물·추천 수·활동량을 시스템 성능의 증거로 취급하지 않는다.

### 1.2 CEO/Chief of Staff·Executive Assistant 운영 지식 후보

- 탐색 후보: Chief of Staff Network, EA How To, EAN, Chief of Staff Association, Leader Assistant Community.
- 조사 대상은 단순 팁보다 실제 업무 산출물, 의사결정 프로토콜, 위임·후속조치 방식, 캘린더·주의력 관리, 주간 보고 관행이다.
- 각 커뮤니티의 공식성, 회원 접근 조건, 최신 운영 상태, 실제 자료 공개 범위는 미확인으로 남긴다.

### 1.3 GitHub 기술 후보

LangChain/LangGraph, AutoGen, Mem0, LlamaIndex, AutoGPT, Transformers, Dify, n8n, Browser Use, EleutherAI를 후보군으로 기록한다.
검토는 README만으로 끝내지 않고 Discussions, Issues, PR, Actions, Releases 및 실제 코드·테스트를 함께 본다. 이 목록은 선정·조사 계획이며, 지속 모니터링 자동화가 구축되었다는 뜻은 아니다.

## 2. Chief of Staff 운영 원자료 — AUREN 데이터 모델 후보

1. Leadership Context File: 주체의 목표, 역할, 선호, 제약, 관계, 권한 및 장기 맥락.
2. Decision Log: 결정, 근거, 대안, 불확실성, 책임자, 재검토 조건 및 변경 이력.
3. Commitments List: 약속·할 일·담당자·기한·상태·차단요인·후속조치.
4. Weekly Executive Update: 주간 목표 대비 진척, 핵심 변화, 위험, 결정 요청, 다음 주 우선순위.
5. Executive Brief: 의사결정 전에 목적, 배경, 사실, 쟁점, 대안, 권고, 미확인 사항을 압축.
6. Calendar Rules: 시간·주의력 예산, 우선순위, 준비시간, 이동·회복 버퍼, 충돌 및 취소 규칙.

각 항목은 출처·관측 시점·작성자·신뢰도·민감도·수정 이력·만료/재검토 조건을 보유해야 한다. 추정값을 확정 사실로 저장하지 않는다.

## 3. Executive Intelligence v0.2 — 기능 구조 후보

- Principal Context: 장기 목표·역할·선호·제약·권한·현재 상황.
- Decision Intelligence: 결정 기록, 대안 비교, 불확실성, 후속 결과 및 재검토 조건.
- Attention & Horizon: 시간·주의력·에너지 예산과 단기/중기/장기 목표 간 충돌 감지.
- Decision Dossier: 의사결정별 증거·가설·반증·대안·위험·결정 이력.
- Independent Sparring: 독립 검토, 반대 가설, 반증 질문 및 편향 점검.
- Commitment & Execution: 약속을 담당자·기한·상태·권한·실행 증거와 연결.
- Learning & Calibration: 예측과 결과를 비교하고 오차·확신도·재발 패턴을 보정.

기능명과 구조는 설계 후보이며, 실제 동작·성능·안전성이 검증된 제품 기능으로 표현하지 않는다.

## 4. AUREN/IVS-0R 운영 원칙

1. 검색 후보/순위와 실제 모델에 주입된 컨텍스트 ID를 분리 기록한다.
2. 성공 절차와 실패 절차를 별도 보존하고 실패를 삭제하거나 성공으로 재분류하지 않는다.
3. 기억 변경은 supersedes, corrects, retracts 관계로 계보를 보존한다.
4. 계획·승인·실행·외부 결과 read-back을 단계별로 검증한다.
5. 실제 주입 컨텍스트, 도구 호출, 반환값, 상태 변화 및 최종 행동을 독립 trace로 연결한다.
6. 명시적 승인 없이 실서비스 쓰기, 비용 발생, 자동 병합, 외부 공개, 민감정보 전송을 수행하지 않는다.
7. 자율 지식 공유·자기개선·광범위 자동 수집은 안전성·권한·출처 추적이 검증되기 전까지 HOLD한다.
8. 에이전트 활동량, 도구 호출량, 문서 생산량은 지능·효과·신뢰성의 대리 지표로 사용하지 않는다.

## 5. 기존 연구 연결 — 2026-11-20 회수 상태

- AUREN-9 main은 기존 정본으로 보존한다. 이전 회수 기록에서 기준 HEAD 620af350이 확인되었으나, 이번 세션 GitHub Contents API 경로 조회는 404를 반환해 현재 HEAD와 파일 트리를 재확인하지 못했다.
- research/real-model-evaluation-plan-2026-11-20 브랜치의 evaluation/REAL_MODEL_EVALUATION_PLAN_KO.md, 커밋 f207eb3 기록이 있다. 이번 세션에서 원문 재조회는 실패했다.
- research/MEMORY_OUTCOME_TRACE_INTEGRATION_V0.1.md 커밋 fac5d285, Draft PR #18 반영 기록이 있다. 실제 retriever 계측·모델 주입·기억→행동 연결·외부 독립 검증·블라인드 평가는 미완료.
- 기존 PR #2/#3/#4/#16의 구조·의존성 충돌 가능성이 있어 순차 병합하지 않는다. PR #4의 DurableRunStore·효과 원장·멱등성·재시작/동시성 검증을 중복 구현하지 않는다.
- 본 문서는 기존 구현을 재작성하지 않고 CoS/Executive Intelligence 운영 계층을 연결하기 위한 별도 연구 문서다.

## 6. 검증·반증 계획

| 주장/가설 | 필요한 관측 | 반증/실패 조건 | 상태 |
|---|---|---|---|
| CoS 산출물 6종이 업무 연속성을 개선한다 | 업무 표본의 누락·재질문·기한 준수·결정 재현 비교 | 개선 없음 또는 입력 부담이 이득 초과 | 가설 |
| Decision Log와 Commitment List가 실행 추적을 개선한다 | 결정→담당→기한→완료 증거 연결률 | 기록만 늘고 완료·정확도 개선 없음 | 가설 |
| Principal Context가 개인화 정확도를 높인다 | 실제 주입 ID와 행동 결과의 블라인드 평가 | 오주입·잘못된 개인화·권한 위반 | 미검증 |
| Independent Sparring이 판단 오류를 줄인다 | 사전등록 반대가설·오류 발견률·오경보율 | 오경보 증가 또는 결정 품질 저하 | 미검증 |
| Calendar Rules가 주의력 배분을 개선한다 | 일정 충돌·준비 누락·집중시간·취소율 | 사용자 통제 상실 또는 부담 증가 | 미검증 |

평가 전 기준선, 표본, 성공 기준, 제외 기준, 개인정보 처리, 독립 평가자를 사전 명시한다. 합성 테스트 통과는 실제 사용자 효용 증거와 구분한다.

## 7. 우선 실행 순서

1. 기존 AUREN-9 PR/브랜치의 관련 구현과 데이터 모델을 재조사하고 중복 기능을 제거한다.
2. 6개 CoS 산출물의 최소 스키마와 provenance 필드를 설계한다.
3. 기존 SQLite/기억 trace 설계와 호환성 매핑을 작성한다. 기존 스키마를 무단 변경하지 않는다.
4. 읽기 전용 shadow evaluation으로 기존 기록의 누락·정확도·재현성을 측정한다.
5. 독립 평가와 사용자 승인 후 제한된 파일럿을 제안한다.

## 8. 보류·미확인·접근 한계

- 커뮤니티 후보의 현재 활동·공식성·회원 접근 조건·실제 유용 자료는 전수 검증되지 않았다.
- 후보 프로젝트의 최신 코드·라이선스·보안 상태·CI·실제 성능은 확정하지 않는다.
- 저장소는 비공개이며 검색으로 존재는 확인했으나 Contents API 파일 조회는 404였다. 기존 main·Draft PR은 변경하지 않았다.
- 현재 연결 도구 목록에 Google Drive 커넥터가 없어 Google Drive 쓰기·동기화는 실행하지 못했다.
- ChatGPT Library는 기존 파일을 덮어쓰지 않고 별도 날짜 기록으로 추가한다.
- Dropbox 검색에서는 AUREN/IVS-0R 정본 후보가 검색되지 않았다.

## 9. 상태 레이블

- KEEP: 실행 trace, 승인·권한 경계, 모델/도구 독립성, 실패 보존, 결정·약속 추적.
- MODIFY: CEO/CoS 업무 관행을 AUREN의 비강압적·증거기반 개인 보좌 모델에 맞게 변환.
- HOLD: 무제한 자동 수집, 자동 공유, 자율 자기개선, 검증 전 자동 실행·정본 승격.
- UNVERIFIED: 커뮤니티 현재 품질·실제 효과, Executive Intelligence v0.2 실사용 성능.

## 변경 이력

- 2026-11-20: 오늘 대화에서 회수된 AI 커뮤니티·Chief of Staff 지식 후보·Executive Intelligence v0.2 구조와 기존 기억-행동/trace 연구 연결점을 초안으로 통합.
