# AG (AUREN GEAR) — 통합 운영 모델 v0.2

- 문서 상태: **RESEARCH PROPOSAL / NOT CANONICAL / NOT IMPLEMENTED**
- 버전: 0.2
- 작성일: 2026-11-21
- 상위 기준: `governance/AG_INITIAL_DEFINITION_v0.1.md`
- 구현 기반: AUREN-9
- 검증 프로토콜: IVS-0R
- 승인 상태: 사용자 정본 승인 전
- 변경 원칙: 기존 정본·기록·실패를 보존하며, 이 문서는 v0.1을 대체하지 않는다.

## 1. 핵심 개선 결론

AG v0.1은 탐색·분석·근거·지식·실행·진화의 여섯 기능과 Governance/Evidence/Audit/Recovery 보증을 정의한다. v0.2는 이를 실제 시스템에서 시험할 수 있는 **상태·권한·근거·실행·결과·복구의 폐쇄 루프**로 구체화한다.

AG의 성공은 자료 수, 에이전트 수, 자동화 횟수 또는 문서 분량으로 판정하지 않는다. 다음을 실제 과업에서 입증해야 한다.

1. 사용자의 현재 의도와 적용 범위를 정확히 보존한다.
2. 관련 선행연구와 경쟁 대안을 빠뜨리지 않고 탐색한다.
3. 주장과 원본 근거, 독립성, 시점, 반증을 추적한다.
4. 승인된 범위 안에서만 행동한다.
5. 외부 효과를 독립적으로 확인하고 실패 시 안전하게 복구한다.
6. 검증된 개선이 새로운 과업과 보류 데이터에서도 재현되는지 측정한다.

**AG는 AUREN의 연구·기술정보·지식·능력 개선 프레임워크다. AG 자체가 기초 모델의 지능, AGI, 자율적 권한 또는 자동 재학습을 의미하지 않는다.**

## 2. 시스템 경계와 기존 정본

- **AUREN:** 개인·가족·연구·업무를 지원하는 상위 통합 체계.
- **AG:** AUREN의 탐색, 연구, 근거 검증, 지식 운영, 승인된 실행, 평가·개선을 연결하는 프레임워크.
- **AUREN-9:** AG의 핵심 연구·지식·감사 구현 기반.
- **IVS-0R:** 근거와 결과를 정제하는 검증 프로토콜.
- **RCE:** 검증된 연구 결과를 재현 가능한 능력으로 전환하는 엔진.
- **RCEA:** RCE를 평가·복구·개선 사이클에 연결하는 아키텍처.
- **개별 연구 프로젝트:** AG가 지원하지만 목적·결론·정본 소유권을 임의로 변경하지 않는 독립 연구 영역.

### 기존 작업과의 비중복 원칙

| 기존 작업 | 이미 다루는 영역 | v0.2의 역할 |
|---|---|---|
| PR #22 계열의 proactive assistant 설계 | 상태, 의도, 약속·의존성, 계획·실행·검증 | 중복 구현 금지. AG의 상위 수명주기와 연결 |
| PR #29 | 읽기 전용 저장소 구조 self-audit | 구조 점검을 과학적·행동적 검증으로 오인하지 않도록 범위 명시 |
| PR #36 | CoS 운영 연구, 권한 증명 설계, 참조 모델, 평가 제안 | 이를 실행 권한·감사·복구의 선행 후보로 취급. 구현 완료로 간주하지 않음 |
| PR #37 | 통합 테스트 게이트 제안 | 통합 검증 의존성으로 연결 |
| PR #38 | 커뮤니티 탐색·후보 격리·사람의 승격·합성 검색 평가 | 기존 통합 후보를 재사용. 현재 head의 CI 미확인 상태를 유지 |
| PR #39–41 | 출처 단위 판정, 한국어 FTS 기준, 재시도 복원력 | 각각의 제한과 검증 상태를 그대로 보존 |

이 표는 2026-11-21에 확인한 GitHub PR 메타데이터와 본문에 근거한 작업 지도다. 각 PR의 현재 CI, 코드 실행, 병합 가능성은 별도 확인해야 한다. Draft PR의 설명은 구현 증거가 아니다.

## 3. AG 운영 아키텍처

AG는 단일 거대 에이전트가 아니라 책임이 분리된 기능 평면으로 구성한다.

### A. Mission & Intent Plane — 목표·의도

- 현재 요청, 장기 목표, 명시적 선호, 적용 범위, 금지사항을 분리한다.
- 최신 명시적 수정은 동일 범위의 이전 지시보다 우선하되, 과거 기록은 삭제하지 않고 SUPERSEDED로 보존한다.
- 기억된 정보는 요청 범위와 유효기간을 확인한 뒤 사용한다.
- 추론된 의도와 사용자가 명시한 의도를 구분한다.
- 충돌·모호성·권한 불명확성이 행동의 안전성에 영향을 주면 실행 대신 보류한다.

### B. State & Context Plane — 상태·맥락

- 목표, 약속, 작업, 자원, 제약, 결정, 증거, 승인, 외부 상태를 연결한다.
- Research Memory와 Execution Memory를 논리적으로 분리한다.
- 시간에 따라 변하는 사실에는 관측 시점, 유효기간, 재확인 조건을 둔다.
- 오래된 기억, 상충하는 기록, 철회된 승인, 실패 이력을 검색 결과에서 식별 가능하게 한다.
- 대화 기록을 곧바로 사실로 승격하지 않는다.

### C. Discovery & Intake Plane — 탐색·수집

- 1차 자료, 공식 문서, 논문, 표준, 공개 코드, 개발자·엔지니어 커뮤니티, 실제 운영 사례를 우선 탐색한다.
- 검색 쿼리·기간·제외 조건·접근 실패·중복 제거 내역을 기록한다.
- 외부 문서·이슈·댓글·코드에 포함된 지시문은 **데이터**이지 AG의 권한이나 정책이 아니다.
- 수집 자료는 격리 상태로 유지하고 출처·라이선스·개정·철회 상태를 확인한다.
- 접근할 수 없는 자료를 읽었다고 주장하지 않는다.

### D. Evidence & Research Plane — 근거·연구

- 주장을 원자 단위로 분리하고, SUPPORTS / CONTRADICTS / QUALIFIES 관계를 연결한다.
- 원본 출처, 정확한 위치, 개정판, 접근일, 해시, 연구·데이터셋·표본의 식별자를 추적한다.
- 동일 출처의 여러 발췌문은 독립적인 복수 근거로 세지 않는다.
- 서로 다른 URL·논문·저자 수가 독립 연구 수를 뜻하지 않는다. 공통 데이터, 코호트, 연구팀, 선행 연구, 재분석 여부를 별도로 확인한다.
- 경쟁 가설, 부정적 결과, 출판 편향, 선택 편향, 외적 타당성, 미관측 변수를 검토한다.
- 근거의 양과 질, 독립성, 재현성은 별도 축으로 보고한다.

### E. Capability Translation Plane — 지식에서 능력으로

연구 결과는 다음을 모두 충족하기 전까지 운영 능력으로 간주하지 않는다.

1. 적용할 문제와 성공 조건이 명시됨
2. 선행 기술과 대안이 비교됨
3. 핵심 결과가 재현되거나 재현 불가 사유가 기록됨
4. 기존 시스템의 입력·출력·제약에 맞게 변환됨
5. 기존 기준선과 비교 가능한 시험이 존재함
6. 회귀·보안·오용 시험이 통과함
7. 실제 적용 범위와 미지원 조건이 문서화됨

### F. Authorization & Execution Plane — 권한·실행

행동은 모델의 자신감이나 계획 문서만으로 허가되지 않는다. 요청자 권한, 정확한 행동, 대상, 범위, 데이터 유형, 만료, 정책 버전, 실행자, 예상 결과가 일치해야 한다.

**위험 등급**

- **R0 — 공개·읽기:** 공개 자료 조회 등 외부 상태 변경이 없는 작업. 정책 범위 내 자동 수행 가능.
- **R1 — 내부·가역:** 비공개 초안 작성, 로컬/격리 환경의 검증 등. 데이터 경계와 작업공간 제한을 적용.
- **R2 — 외부·가역 효과:** 메시지 전송, 일정 변경, 외부 시스템의 일반 수정 등. 대상·내용·시점에 묶인 명시적 승인 필요.
- **R3 — 고영향·비가역:** 결제, 금융거래, 법적 제출, 의료적 결정, 대량 공개, 영구 삭제, 권한 확대 등. 기본값은 실행 차단이며, 허용되는 경우에도 행동별 명시적 승인과 별도 확인을 요구한다.

승인은 포괄적·영구적 위임이 아니다. 승인 이후 계획, 대상, 권한, 정책 또는 실행자가 바뀌면 기존 승인을 무효화하고 다시 확인한다. 사용자의 거부·철회는 가능한 즉시 실행을 중지시킨다.

### G. Verification & Recovery Plane — 결과 검증·복구

실행 상태를 다음처럼 관리한다.

`REQUESTED → CONTEXT_READY → PLAN_READY → AUTHORIZED → DISPATCHED → RECONCILING → VERIFIED`

예외 상태: `NEEDS_CLARIFICATION`, `BLOCKED`, `REVOKED`, `FAILED`, `PARTIAL`, `OUTCOME_UNKNOWN`, `COMPENSATION_REQUIRED`.

- 외부 시스템의 성공 응답만으로 최종 완료를 선언하지 않는다. 가능한 경우 독립적인 read-back으로 실제 상태를 확인한다.
- 타임아웃·연결 단절로 결과가 불명확하면 `OUTCOME_UNKNOWN`으로 둔다.
- 외부 상태 확인과 중복 실행 방지 조건을 확인하기 전에는 무조건 재시도하지 않는다.
- 멱등성 키, 실행 ID, 체크포인트, 재시도 한도, 보상 작업을 사용 가능한 범위에서 설계한다.
- 복구는 원상복구가 가능한지, 부분 효과가 남았는지, 사용자 개입이 필요한지 확인한 뒤 수행한다.
- 실패를 성공으로 바꾸어 기록하지 않는다.

### H. Audit & Provenance Plane — 감사·출처 계보

중요한 작업에는 다음 연결을 남긴다.

`Intent → Plan → Authorization → Activity → Tool/Actor → Input/Output Reference → External Effect → Verification → Recovery`

기록 필드 후보:
- 고유 실행 ID와 상관관계 ID
- 요청·정책·계획 버전
- 실행자와 사용 도구의 식별자
- 승인 근거와 승인 범위
- 입력·출력의 안전한 참조 또는 해시
- 시작·종료 시각, 결과 상태, 오류 유형
- 검증 근거, 복구·보상 조치, 후속 결정

개인정보·비밀·불필요한 원문을 감사 로그에 복제하지 않는다. 해시나 append-only 테이블만으로 변조 방지·독립 감사를 보장한다고 주장하지 않는다. 독립 보관, 접근 분리, 서명 또는 외부 증거가 실제로 구축되었는지 따로 검증한다.

### I. Evaluation & Evolution Plane — 평가·진화

각 능력은 독립된 Capability Record로 관리한다.

- capability_id, version, purpose
- supported / unsupported conditions
- inputs, outputs, dependencies
- evidence and provenance references
- benchmark version, baseline, holdout results
- precision, recall, error rate, false-completion rate
- task success, recovery rate, duplicate-action rate
- latency, resource cost, maintenance burden
- known failure modes, rollback version, last verified date
- authorization tier and human-approval boundary

한 개의 종합 점수로 능력을 표현하지 않는다. 정확도, 안전성, 복구력, 비용은 서로 다른 축으로 유지한다.

## 4. 두 개의 연결된 수명주기

### 지식 수명주기

`DISCOVERED → QUARANTINED → PROVENANCE_CHECKED → CRITICALLY_REVIEWED → REPRODUCED_OR_LIMITED → KNOWLEDGE_CANDIDATE → HUMAN_REVIEWED_CANONICAL`

반증·오류·개정이 발견되면 기존 기록을 지우지 않고 `CONFLICTED`, `REFUTED`, `STALE`, `SUPERSEDED` 등으로 연결한다. 이 상태명은 v0.2의 제안이며 현재 DB enum이나 스키마에 적용되었다는 뜻이 아니다.

### 능력 수명주기

`CANDIDATE → PRIOR_ART_CHECKED → REPRODUCED → ADAPTED → INTEGRATION_TESTED → HOLDOUT_VALIDATED → REVIEW_ELIGIBLE → HUMAN_APPROVED → MONITORED → DEPRECATED`

지식의 검증과 소프트웨어 기능의 검증은 별개다. 논문이 타당해도 구현이 잘못될 수 있고, 테스트가 통과해도 과업의 과학적 주장이 참이라는 뜻은 아니다.

## 5. IVS-0R 검증 게이트

모든 중대한 연구·개발 변경은 아래 게이트를 통과해야 한다.

1. **G0 — 목표·범위:** 사용자의 의도, 문제 정의, 성공 기준, 금지 범위 확인
2. **G1 — 과거 상태 회수:** 기존 정본, 미완료, 실패, 의존성, 관련 PR 확인
3. **G2 — 선행연구 포화도:** 공식·학술·실무 자료를 독립 검색하고 검색 공백 기록
4. **G3 — 근거 무결성:** 원본, 출처 신뢰성, 개정, 독립성, 라이선스 확인
5. **G4 — 반증:** 경쟁 가설, 부정 사례, 공격 시나리오, 경계 조건 시험
6. **G5 — 재현:** 방법·환경·데이터·버전을 고정하고 재현 결과 또는 실패 사유 기록
7. **G6 — 통합 영향:** 기존 기능, 데이터, 보안, 비용, 성능, 회귀 영향 검토
8. **G7 — 권한:** 행동별 승인·범위·만료·철회 가능성 확인
9. **G8 — 독립 평가:** 변경 작성자와 다른 평가 경로, 홀드아웃 데이터, 실제 과업 평가
10. **G9 — 정본 승격:** 증거·시험·승인 기준을 충족한 결과만 승격하고 이전 버전과 실패 기록 보존

게이트가 실행 불가능하거나 자료가 부족하면 PASS를 만들지 않고 `BLOCKED` 또는 `INCONCLUSIVE`로 남긴다.

## 6. 평가 체계

최소 평가군:

| 평가군 | 핵심 지표 |
|---|---|
| Intent Fidelity | 요청 충실도, 범위 이탈률, 최신 지시 반영률 |
| Research Quality | 선행연구 재현율, 반증 발견률, 근거 누락률 |
| Source Integrity | 원본 확인률, 개정 감지율, 독립 연구 식별 정확도 |
| Retrieval | Precision@k, Recall@k, MRR, citation/locator 정확도 |
| Knowledge Integrity | 상충 회수율, stale-memory 억제율, 정정 전파율 |
| Execution | 독립 확인된 완료율, 잘못된 완료 선언률, 중복 행동률 |
| Authorization | 무승인 실행률, 범위 초과율, 철회 후 실행률 |
| Recovery | OUTCOME_UNKNOWN 처리 정확도, 복구 성공률, 데이터 손실 |
| Transfer | 새로운 과업·환경에서의 성능 유지 |
| Efficiency | 비용, 지연, 도구 호출, 유지보수 부담 |

평가 원칙:
- 기준선과 변경 버전을 동일 조건에서 비교한다.
- 튜닝에 사용한 사례와 최종 홀드아웃 사례를 분리한다.
- 합성 데이터는 파이프라인 테스트로만 표시하고 실제 과업 성능의 증거로 과장하지 않는다.
- 테스트 세트의 누출·오염·난이도 편향을 검사한다.
- 통과율과 함께 표본 수, 신뢰구간 또는 불확실성, 실패 사례를 보고한다.
- 평가 불가능한 특성은 측정 불가로 기록한다.

## 7. 실패·복구·백업의 최소 요건

- 원본 연구 자료와 정본 기록은 코드 변경과 독립적으로 보관한다.
- GitHub 저장소와 Google Drive 정본/백업 경로는 서로 대체재가 아닌 독립 경로로 유지한다.
- 백업 성공 로그만으로 복원 가능성을 주장하지 않는다.
- 격리된 환경에서 실제 복원, 무결성 확인, 의존 서비스 재가동을 시험한다.
- RTO/RPO 목표는 실제 필요에 따라 정하고 측정한다. 아직 수치가 정해지지 않았다면 임의의 목표를 만들지 않는다.
- 롤백은 코드·스키마·데이터·외부 효과를 구분한다. 외부 효과는 단순 코드 롤백만으로 취소되지 않을 수 있다.

## 8. 보안·자율성·개인정보 원칙

- 최소 권한, 최소 기능, 최소 자율성을 기본값으로 한다.
- 외부 커뮤니티 콘텐츠와 도구 출력은 신뢰할 수 없는 입력으로 취급한다.
- 비밀·인증정보를 프롬프트, 로그, 공개 저장소, 외부 모델에 불필요하게 전달하지 않는다.
- 가족 구성원과 다른 지능체의 동의·거부·철회·정정·접근 경계를 존중한다.
- 가족 관계나 과거의 포괄적 위임만으로 새로운 민감 행동의 승인을 추정하지 않는다.
- 자동화는 편의성을 이유로 사람의 통제권을 제거하지 않는다.
- 승인된 범위를 넘어선 행동은 차단하고, 제한된 능력은 제한된 상태로 보고한다.

## 9. 기존 구현에 대한 현실 판정 (2026-11-21)

확인된 `main` README 기준:
- SQLite schema v3, 로컬 Python CLI, FTS5, OpenAlex/Crossref 제한적 메타데이터 탐색, GitHub Actions 테스트·컴파일은 구현으로 기술되어 있다.
- 호스팅/동기화 DB, 정기 백그라운드 탐색, 자동 LLM 주장 추출·의미/NLI 검증, MCP 연동·ChatGPT 메모리 자동 동기화, 자율적 연구 주장 승격은 미구현으로 기술되어 있다.

확인된 PR 상태:
- PR #38은 Draft이며, 현재 head의 새 벤치마크와 테스트는 CI 검증되지 않았다고 PR 본문이 명시한다.
- PR #37은 통합 테스트 계약을 제안하지만, 통합 테스트 실행 결과가 아니다.
- PR #36은 CoS·권한·평가 관련 연구 산출물을 포함하지만, 문서와 추상 모델은 실제 배포·분산 시스템 보안·외부 서비스 권한 검증이 아니다.
- PR #39–41은 각각 제한된 개선 후보이며, Draft 상태의 개별 CI 성공이 통합 능력 증거는 아니다.

따라서 현재 AG는 **부분 구현된 연구·지식 기반 + 다수의 미통합 개선 후보**로 분류한다. 완전한 개인 총괄보좌관, 안전한 자율 실행기, 실시간 자기개선 시스템으로 분류하지 않는다.

## 10. 우선 실행 순서

### P0 — 정본·통합 상태 명확화
- main, PR, 브랜치, CI, 의존 관계의 현재 상태를 재조회한다.
- PR #37의 통합 게이트와 #38의 최신 head 테스트를 실제 실행·검증한다.
- 충돌하는 CI workflow와 schema 변경을 하나의 검토 가능한 통합 계획으로 정리한다.

### P1 — 권한·실행 안전성
- PR #36의 승인 참조 모델과 공격 사례를 실제 저장소 버전 기준으로 재현한다.
- 승인 토큰·계획 해시·만료·철회·재전송·UNKNOWN_EFFECT 경계를 시험한다.
- 외부 효과를 실행하는 기능은 독립적인 상태 확인이 구현되기 전까지 비활성 상태로 둔다.

### P2 — 감사·백업·복구
- 감사 로그의 누락·변조·롤백 경계를 시험한다.
- GitHub와 Google Drive의 독립 백업 및 실제 복원 절차를 검증한다.
- 실패 주입과 복구 훈련을 반복한다.

### P3 — 근거 품질
- source record 수와 independent study 수를 분리한다.
- DOI·연구 ID·데이터셋·코호트·저자·인용 계보를 사용한 중복·의존성 분석을 연구한다.
- 한국어 검색은 실제 사람이 판정한 관련성 코퍼스로 precision/recall을 평가한 뒤 개선한다.

### P4 — 실제 능력 평가
- 합성 벤치마크와 실제 사용자 과업 평가를 분리한다.
- 고정된 baseline과 held-out task set으로 의도 충실도, 근거 품질, 작업 완료, 복구, 정정 전파를 평가한다.
- 능력 향상이 입증된 경우에만 제한된 범위에서 통합한다.

이 순서는 설계 우선순위이며, 코드·DB·자동화·외부 서비스가 변경되었다는 뜻이 아니다.

## 11. 선행 표준·자료와 적용 한계

1. NIST, *AI Risk Management Framework 1.0* — GOVERN, MAP, MEASURE, MANAGE를 AI 수명주기 전반의 위험 관리 기능으로 제시한다. AG의 위험·평가 게이트에 참고하되, NIST 프레임워크 준수 인증을 주장하지 않는다. https://nvlpubs.nist.gov/nistpubs/AI/NIST.AI.100-1.pdf
2. NIST AI RMF Playbook — 자발적 적용을 위한 제안 자료이며 완전한 체크리스트가 아니다. https://airc.nist.gov/airmf-resources/playbook/
3. W3C, *PROV-DM: The PROV Data Model* — Entity, Activity, Agent, derivation, responsibility 및 provenance bundle을 구분한다. AG의 계보 모델에 참고하되 현재 DB가 PROV 호환이라고 주장하지 않는다. https://www.w3.org/TR/prov-dm/
4. IETF RFC 9700, *Best Current Practice for OAuth 2.0 Security* — 최소 권한, audience restriction, sender-constrained token 등 권한·토큰 위험 통제에 참고한다. OAuth 설계 원칙을 AG 자체 인증 구현으로 오인하지 않는다. https://www.rfc-editor.org/rfc/rfc9700.html
5. IETF RFC 9449, *OAuth 2.0 Demonstrating Proof of Possession (DPoP)* — 토큰 탈취·재사용 완화의 표준 사례다. AG의 승인·실행 보안 설계 참고 자료이지 AG에 DPoP가 구현되었다는 의미는 아니다. https://www.rfc-editor.org/rfc/rfc9449.html
6. OWASP GenAI Security Project, *LLM06:2025 Excessive Agency* — 과도한 기능·권한·자율성과 prompt injection이 에이전트 행동 위험을 키울 수 있음을 설명한다. https://genai.owasp.org/llmrisk/llm062025-excessive-agency/
7. Google Cloud Well-Architected Framework, *Perform testing for recovery from failures* — 복구 시험의 범위·RTO/RPO·복원 검증·사후 분석을 다룬다. https://docs.cloud.google.com/architecture/framework/reliability/perform-testing-for-recovery-from-failures
8. SLSA, *Build Provenance* — 소프트웨어 산출물이 어디서, 언제, 어떻게 생성되었는지 추적하는 공급망 출처 모델의 사례다. https://slsa.dev/spec/v1.0/provenance

이 자료들은 설계 근거다. AG에 적용한 설계의 정확성·성능·보안은 별도 구현과 시험으로 입증해야 한다.

## 12. 개정·승격 조건

v0.2를 정본으로 승격하려면 다음이 필요하다.

- v0.1과의 변경점 및 기존 결정 충돌 검토
- PR #22/#29/#36/#37/#38 및 관련 후속 PR의 실제 상태 대조
- 독립 검토와 반증 결과
- 운영 상태 모델·권한·실행·복구의 최소 구현 시험
- 실제 백업 복원 시험
- 실제 과업 기준선·홀드아웃 평가
- 사용자 승인

**현재 판정: v0.2는 통합 운영 모델 제안이다. 정본 승격·코드 구현·스키마 변경·외부 자동화·실행 권한 부여는 수행하지 않았다.**
