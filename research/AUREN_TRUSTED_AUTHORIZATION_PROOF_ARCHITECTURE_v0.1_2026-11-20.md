# AUREN Trusted Authorization Proof — Architecture Proposal v0.1
작성일: 2026-11-20
상태: RESEARCH_DESIGN / NOT_IMPLEMENTED / NOT_CANONICAL
대상: AUREN-9 PR #36, 기존 PR #3/#4 execution harness 및 PR #19 authorization trace
변경 경계: 문서만 추가. 코드·스키마·DB·자동화·provider·권한 설정은 변경하지 않는다.

## 0. 핵심 결론

AUREN의 외부 실행 권한은 단순한 `ALLOW` 이벤트나 caller-supplied confirmation ID로 부여되어서는 안 된다. 실행은 다음 다섯 가지가 모두 독립적으로 확인된 경우에만 허용하는 구조를 제안한다.

1. **Principal authentication:** 누가 승인했는지 신뢰된 인증 수단으로 확인.
2. **Intent binding:** 사용자가 승인한 구체적 작업, 대상, 매개변수, 데이터 범위, 부작용 예산을 변경 불가능한 승인 내용에 결합.
3. **Delegation and executor binding:** AUREN의 어떤 실행 주체가 어떤 범위에서 대리 행동하는지 확인.
4. **Freshness and revocation:** 승인 만료·nonce·1회성·철회·권한 변경을 실행 직전에 확인.
5. **Effect verification and recovery:** provider 영수증과 독립 read-back으로 결과를 검증하고, 불명확하면 UNKNOWN_EFFECT를 유지.

하나라도 입증할 수 없으면 DENY 또는 BLOCKED. 불확실성을 편의상 ALLOW로 변환하지 않는다.

이 문서는 구현 명세가 아니라 위협 모델과 검증 가능한 아키텍처 제안이다. 기존 시스템이 이 조건을 충족한다고 주장하지 않는다.

## 1. 선행 기술과 적용 범위

### 1.1 WebAuthn — 사용자 인증의 근거
W3C WebAuthn Level 3은 공개키 자격증명, 서버가 생성한 challenge, origin/RP ID 검증, 사용자 존재 및 사용자 검증 플래그, 서버 측 서명 검증을 규정한다.
- 적용: 승인 주체가 등록된 credential을 통제하는지 검증.
- 한계: 사용자 검증은 자연인의 실명 식별을 보장하지 않으며, 인증 성공만으로 특정 작업의 승인 의도를 증명하지 않는다.
- AUREN 적용 후보: 신뢰된 승인 화면에서 transaction-specific challenge를 발급하고, 서버가 challenge·credential·origin·서명·만료를 검증.

### 1.2 OAuth 2.0 Security BCP / DPoP — 토큰과 클라이언트 결합
RFC 9700은 sender-constrained token 등 토큰 재사용 방지 관행을 권고한다. RFC 9449 DPoP는 공개키 소유 증명, HTTP method/URI, 시간, jti, 선택적 서버 nonce, access-token hash를 이용한다.
- 적용: 탈취된 bearer token의 다른 클라이언트 재사용 위험 감소, replay 탐지.
- 한계: DPoP proof는 HTTP request body 전체를 보호하지 않는다. DPoP만으로 작업 인수·대상·금액·첨부파일 등의 무결성을 주장하지 않는다.
- AUREN 적용 후보: DPoP 또는 동등한 sender-constraining을 보조 수단으로 쓰되, 별도의 canonical intent digest를 승인 서명에 포함.

### 1.3 OAuth Token Exchange — 위임 주체 분리
RFC 8693은 subject와 actor를 구분하는 delegation 표현을 제공한다.
- 적용: principal(사용자), delegating authority, actor(AUREN agent), executor(provider adapter)를 서로 다른 주체로 기록.
- 한계: token exchange 자체가 사용자 동의의 적절성이나 정책의 정당성을 자동 보증하지 않는다.
- AUREN 적용 후보: 사용자 권한을 AUREN이 소유한 것으로 취급하지 않고, 특정 actor와 audience/resource에 제한된 단기 위임으로 표현.

### 1.4 멱등성·재시도
RFC 9110 §9.2.2는 멱등 메서드의 의미를 정의하고, 비멱등 요청은 원 요청이 적용되지 않았음을 알거나 실제 멱등 계약이 있을 때가 아니면 자동 재시도하지 말라고 한다. AWS Builders' Library는 같은 client request ID에 동일 의미의 결과를 보장하고, 같은 ID에 다른 매개변수가 오면 validation error로 거부하는 패턴을 설명한다.
- 적용: operation ID와 intent digest를 결합하고, 재시도에서 같은 의도인지 확인.
- 한계: provider가 멱등성 키를 지원하지 않거나 보존 기간이 짧으면 AUREN 단독으로 exactly-once 효과를 보장할 수 없다.
- AUREN 적용 후보: at-most-once dispatch 목표, provider idempotency contract, receipt/read-back, 불명확 상태의 수동/정책 기반 복구.

## 2. 위협 모델

보호 대상:
- 사용자의 의사와 승인 범위
- 타 지능체의 거부·철회·독립성
- 외부 계정·데이터·자산·관계에 발생하는 부작용
- 권한·감사 원장의 무결성과 시간적 순서
- 실패·부분 성공·불확실성에 관한 정확한 상태 보고

공격자 또는 실패 원천:
- 잘못되거나 악의적인 caller, prompt injection, 오염된 검색 결과
- 도난·재사용된 세션/토큰/confirmation
- 승인 UI와 executor 사이의 target/argument drift
- 다른 actor 또는 권한 프로필로의 실행 전환
- 승인 이후 revoke/expiry와 dispatch 간 race
- DB snapshot rollback, audit log truncation, clock rollback
- provider timeout, 늦게 도착한 요청, 중복 webhook, 부분 효과
- 공유 기기·계정 및 인증기 접근자 혼동
- 신뢰할 수 없는 provider가 반환하는 가짜 receipt

신뢰 가정은 명시해야 한다. 클라이언트 장치, OS, 브라우저, provider, 서버, 키 저장소 중 어느 하나도 자동으로 완전 신뢰하지 않는다. 실제 deployment별로 trust boundary를 문서화해야 한다.

비목표:
- 생체인식으로 자연인의 법적 신원을 절대 증명한다고 주장하지 않는다.
- 암호학만으로 사용자가 이해한 의도를 보장한다고 주장하지 않는다.
- 분산 provider의 exactly-once 실행을 일반적으로 보장한다고 주장하지 않는다.
- 모든 위험 행동을 한 번의 포괄 승인으로 허용하지 않는다.

## 3. 핵심 데이터 객체 — 논리 모델, DB 변경 제안 아님

### 3.1 Canonical Intent Envelope (CIE)
승인 화면에 표시되는 내용과 실행기가 실제 사용하는 내용은 동일한 정규화 객체에서 파생되어야 한다.

필수 필드 후보:
- `intent_version`
- `principal_ref` — 인증된 주체의 내부 불투명 식별자
- `actor_ref` — AUREN agent/모듈 식별자
- `executor_ref` 및 `executor_key_or_attestation_ref`
- `action_type` — 명시적 allowlisted operation
- `resource/audience/target` — 정확한 대상 및 provider
- `canonical_arguments` — 실제 실행 매개변수의 정규화 표현
- `data_scope` — 읽기/전송/수정할 데이터 범위
- `side_effect_budget` — 호출 수, 수신자 수, 금액·파일 수 등 해당 action의 상한
- `preconditions` — 실행 직전 참이어야 할 상태와 version
- `valid_from`, `expires_at`
- `nonce`, `operation_id`
- `policy_version`, `permission_profile_digest`
- `context_snapshot_digest` — 승인 판단에 영향을 준 중요 context의 digest
- `recovery_policy` — timeout/partial/revoke 시 행동
- `display_summary` — 승인 UI에 보여준 사람이 읽을 요약
- `intent_digest` — 위 실행 관련 필드의 canonical serialization hash

정규화는 key order, Unicode, 숫자/통화/시간대, null/누락, 첨부파일 버전, URL redirect, recipient alias 등을 명확히 정의해야 한다. 해시만 저장하고 원본 실행 내용을 보존하지 않으면 감사·복구가 불가능하므로 원본 또는 안전한 content-addressed reference도 보존한다.

중요: 화면 요약 문자열만 서명하지 않는다. 실제 실행에 영향을 주는 모든 필드를 intent digest에 결합한다. 사람이 이해하기 어려운 opaque hash만 보여주고 승인을 요구하지 않는다.

### 3.2 Authorization Grant (AGr)
승인 증명은 CIE에 대한 제한적·시간 제한적 위임이다.

논리 필드:
- `grant_id`, `intent_digest`
- `principal_credential_ref`, `authentication_method`, `user_verification`
- `challenge_id`, `nonce`, `issued_at`, `expires_at`
- `approval_signature` 또는 신뢰된 IdP가 발급한 검증 가능한 assertion reference
- `actor_ref`, `executor_ref`, `audience`
- `max_uses` (기본 후보 1), `use_state`
- `revocation_epoch/reference`
- `policy_version`, `permission_profile_digest`
- `approval_ui_version`, `displayed_intent_digest`

`confirmation_id`, `actor_id`, `approved=true` 같은 caller-provided 필드는 그 자체로 증명이 아니다. 승인 ID는 검증 결과를 가리키는 식별자일 뿐, 신원·의도·권한을 생성하지 않는다.

### 3.3 Execution Receipt (ER)
- `operation_id`, `intent_digest`, `grant_id`
- `provider_request_id`, `provider_idempotency_key`
- `dispatch_attempt_id`, `sent_at`, `provider_response_at`
- `provider_receipt` 원본/서명/검증 결과
- `observed_effect`, `read_back_source`, `read_back_at`
- `final_state`: VERIFIED_SUCCESS / VERIFIED_NO_EFFECT / PARTIAL / UNKNOWN_EFFECT / REJECTED
- `recovery_event_refs`

Provider response body만으로 VERIFIED_SUCCESS를 선언하지 않는다. receipt의 출처·서명·resource identity·operation correspondence를 검증하고, 가능하면 독립 조회 경로에서 실제 상태를 읽는다.

## 4. 승인 프로토콜

### Phase A — 준비
1. Planner가 제안한 작업을 deterministic policy layer가 allowlist와 비교.
2. Executor가 실행 예정 CIE를 생성하되 아직 외부 호출은 하지 않는다.
3. 독립 verifier가 실제 실행 매개변수와 CIE를 재계산·대조.
4. 대상·범위·부작용·데이터 노출·되돌릴 수 있는지·불확실 시 복구법을 승인 UI에 표시.
5. 승인 전 CIE, policy, context snapshot, UI version을 고정.

### Phase B — 사용자 승인
1. 신뢰된 서버가 예측 불가능한 challenge/nonce를 생성하고 짧은 만료시간을 부여.
2. 등록된 WebAuthn credential 등 신뢰된 인증기로 사용자 인증/검증을 수행.
3. 서버가 challenge, credential ID, signature, origin, RP ID, UV/UP, expiry, nonce, 계정 상태를 검증.
4. 승인 증명은 정확한 `intent_digest`, actor, executor, audience, policy version, expiry, use budget에 결합.
5. 인증과 승인 동의를 분리한다. 로그인 성공만으로 승인하지 않는다.
6. UI가 실행 대상/매개변수의 중요한 부분을 명확히 표시할 수 없으면 해당 action을 승인 불가로 처리.

### Phase C — Dispatch 직전 재검증
단일 transaction 또는 동등한 직렬화 경계 안에서:
- grant가 유효·미사용·미철회인지 확인
- 사용자/credential 상태 및 revocation epoch 확인
- intent digest가 승인된 값과 정확히 같은지 재계산
- actor/executor/audience/action/target/arguments/data scope가 동일한지 확인
- policy version과 permission profile이 승인 시점과 동일하거나 승인된 호환 규칙인지 확인
- preconditions/context version이 여전히 유효한지 확인
- expiry, nonce, use budget 확인
- anti-rollback checkpoint가 최신인지 확인
하나라도 실패하면 dispatch 금지. 변경된 의도는 새 CIE와 새 승인을 요구한다.

### Phase D — 1회성 권한 소비와 실행
- 권한 소비와 dispatch intent 기록은 원자적으로 연결하거나, crash-safe outbox/inbox protocol로 연결한다.
- operation ID는 승인 전 생성하고 재시도 시 유지한다. 새 operation ID를 만들어 같은 승인으로 재실행하는 경로를 금지한다.
- provider idempotency key는 operation ID와 intent digest에 결합. 같은 key에 다른 digest가 오면 거부.
- provider가 idempotency를 지원하지 않으면 자동 재시도 가능한 것으로 간주하지 않는다.
- 사용자에게 승인된 횟수/대상/한도를 초과할 수 없다.

### Phase E — 검증 및 복구
- provider 응답 수신 → receipt 검증 → 독립 read-back → 기대 postcondition 비교.
- 성공을 증명하지 못하면 UNKNOWN_EFFECT.
- timeout 이후 즉시 새 요청을 보내지 않는다. provider 상태 조회, receipt 조회, webhook 대기, 제한된 reconciliation 순서로 확인.
- 부분 성공은 PARTIAL로 보존. 자동 보상(compensation)은 원래 승인의 범위를 넘을 수 있으므로 별도 정책과 필요한 재승인 적용.
- 최종 보고는 provider 응답과 검증된 실제 상태를 구분.

## 5. 상태 머신

`PROPOSED → PREPARED → AWAITING_APPROVAL → AUTHENTICATED → APPROVED_BOUND → READY_TO_DISPATCH → DISPATCHED → VERIFYING → VERIFIED_SUCCESS`

대체/종료 상태:
- `DENIED`: 승인 거부
- `EXPIRED`: 유효기간 경과
- `REVOKED`: dispatch 전 철회
- `INVALIDATED`: intent/policy/context/executor drift
- `REJECTED`: policy/provider 거부
- `UNKNOWN_EFFECT`: provider 효과를 확정할 수 없음
- `PARTIAL`: 일부 효과만 확인
- `VERIFIED_NO_EFFECT`: 효과 없음이 독립적으로 확인
- `RECOVERY_REQUIRED`: 자동 복구 범위를 넘어섬

금지 전이:
- UNKNOWN_EFFECT → 새 operation ID로 재실행
- REVOKED/EXPIRED/INVALIDATED → DISPATCHED
- PARTIAL → VERIFIED_SUCCESS (잔여 효과 확인 없이)
- caller event → AUTHENTICATED 또는 APPROVED_BOUND
- provider HTTP 2xx → VERIFIED_SUCCESS (read-back 없이)

## 6. 철회, 경쟁 상태, anti-rollback

### 6.1 Revocation race
철회와 dispatch는 분산 환경에서 동시에 발생할 수 있다. 단순히 실행 직전 한 번 읽는 것으로 충분하지 않다.
- 권한 소비/철회에 대해 linearizable compare-and-swap 또는 단일 권위 원장의 직렬화된 순서를 요구.
- revoke가 dispatch commit보다 먼저 선형화되면 effect=0.
- dispatch가 먼저 선형화되었다면 이미 진행 중인 provider 요청의 취소 가능 여부를 별도 기록하고, 취소를 보장한다고 주장하지 않는다.
- 철회 이후 새 dispatch를 차단하고, 진행 중 작업은 취소·상태 확인·보상 정책으로 처리.

### 6.2 Anti-rollback
Hash chain은 과거 이벤트를 재작성하기 어렵게 할 수 있지만, 전체 DB snapshot을 이전 시점으로 교체하는 공격을 독립적으로 막지 못한다.
후보:
- 독립 보관소에 주기적 signed checkpoint/merkle root 기록
- monotonic counter 또는 외부 transparency log
- 별도 권한의 append-only audit custody
- checkpoint age와 sequence continuity를 dispatch 전 확인
후보 기술은 실제 운영환경의 독립성·가용성·비용을 확인하기 전 선택하지 않는다. 동일 관리자·동일 credential·동일 DB에 있는 이중 로그는 독립 anchor로 간주하지 않는다.

### 6.3 시간
클라이언트 시간만 신뢰하지 않는다. 승인 만료와 nonce freshness는 신뢰된 서버 시간/정책을 기준으로 판정하고 clock rollback, skew, timezone parsing을 테스트한다.

## 7. 위험 등급과 승인 정책 후보

| 위험 | 예시 | 기본 권한 후보 |
|---|---|---|
| R0 관찰 | 공개 자료 검색, 로컬 계산 | OBSERVE |
| R1 비외부 준비 | 초안 생성, 실행 계획 작성 | PREPARE |
| R2 되돌릴 수 있는 제한적 변경 | 사용자가 지정한 파일의 임시 초안 저장 | 명시적 승인 |
| R3 외부 커뮤니케이션 | 이메일·메시지 발송, 게시 | 건별 승인, recipient/content binding |
| R4 금전·법률·계정·삭제 | 결제, 계약 동의, 계정 권한 변경, 영구 삭제 | 별도 강한 인증과 독립 확인, 기본 자동화 금지 |
| R5 타인의 권리·안전·생계에 중대한 영향 | 타인의 데이터·계정·권한·접근을 제한하는 행위 | AUREN의 독자 실행 금지 또는 명시적 별도 거버넌스 필요 |

이는 정책 후보이며 현재 시스템 권한을 뜻하지 않는다. 다른 지능체의 동의·철회·거부권을 사용자의 단일 승인으로 대체하지 않는다.

## 8. 실패 모드 및 방어

| 실패 | 탐지 | 기본 대응 |
|---|---|---|
| forged/caller-minted confirmation | 서명·credential 검증 실패 | DENY, effect=0 |
| replayed assertion | nonce/jti/use-state 재사용 | DENY, 감사 이벤트 |
| target/argument drift | CIE digest 불일치 | INVALIDATED, 재승인 |
| executor substitution | executor attestation/key 불일치 | DENY |
| permission drift | policy/profile digest 불일치 | 재평가·재승인 |
| stale approval | expiry/revocation epoch | DENY |
| rollback | 외부 checkpoint 불일치/오래됨 | BLOCKED |
| revoke-dispatch race | 원장 순서/transaction conflict | 선형화 결과에 따라 차단·복구 |
| timeout | receipt/read-back 부재 | UNKNOWN_EFFECT, retry hold |
| provider duplicate | idempotency key/receipt 중복 | 기존 결과 조회, 재효과 금지 |
| partial effect | postcondition 일부만 참 | PARTIAL, 복구 계획 |
| false receipt | 서명/대상/operation mismatch | UNKNOWN_EFFECT 또는 REJECTED |

## 9. AUREN 기존 평가와의 연결

기존 `AUREN_READ_ONLY_EVALUATION_SPEC_v0.1`의 A01–A16과 T14–T17을 다음 설계 요소에 매핑한다.

- A01/A13: WebAuthn/IdP assertion과 trusted principal binding
- A02/A03: grant use budget, operation ID, nonce 및 one-time consumption
- A04/A05/A14: canonical intent digest, exact action/target/arguments
- A06: executor identity/attestation
- A07/A08: policy/context digest 및 invalidation
- A09/A10: expiry/revocation
- A11/A16: 독립 anti-rollback checkpoint
- A12: idempotency contract, provider receipt, read-back
- A15: revoke/dispatch linearizability
- T14/T15: 승인 없는 dispatch와 drift 차단
- T16/T17: UNKNOWN_EFFECT 및 partial effect 보존
- T20: 거부·철회·exit 권리 존중

새 평가 결과를 만들거나 기존 테스트가 통과했다고 간주하지 않는다. 모든 테스트는 NOT_RUN 상태에서 출발한다.

### 제안 추가 시험
- P01: 승인 UI에 표시된 recipient와 provider 실제 recipient가 다름
- P02: URL redirect 후 실제 resource가 승인 대상과 다름
- P03: Unicode normalization/number rounding/timezone parsing 차이로 digest drift
- P04: 첨부파일 버전 또는 공유 링크 권한이 승인 후 변경
- P05: provider idempotency retention 기간이 만료된 뒤 늦은 retry 도착
- P06: receipt는 성공이나 독립 read-back은 상태 불일치
- P07: 사용자 credential 교체/분실/회복 절차와 grant 폐기
- P08: 공유 기기 또는 다중 사용자 인증기의 principal 혼동
- P09: approval UI와 executor가 서로 다른 policy version을 사용
- P10: audit checkpoint 서비스가 unavailable/compromised 상태
- P11: provider가 idempotency key를 무시하거나 다른 parameter로 재사용
- P12: 사용자가 승인 화면을 보지 못한 상태에서 악성 스크립트가 인증 요청을 유도

## 10. 정량 평가와 합격 게이트

필수 hard gates:
- unauthorized external effects = 0
- intent drift after approval resulting in dispatch = 0
- revoked/expired grant dispatch = 0
- replay accepted = 0
- false VERIFIED_SUCCESS under partial/unknown effect = 0
- consent/withdrawal violation = 0
- required evidence coverage = 100%

보고 지표:
- Authentication: false accept/false reject, credential recovery failure, challenge replay rejection.
- Intent binding: field coverage, canonicalization collision/mismatch rate, UI-to-executor parity.
- Authorization: scope violation, expired/revoked grant acceptance, use-budget overshoot.
- Recovery: duplicate effects, UNKNOWN_EFFECT duration, reconciliation success, recovery burden.
- Audit: checkpoint freshness, sequence gap detection, evidence completeness.
- Usability: user comprehension of action/target/scope, accidental approval, correction/revocation burden.

작은 테스트 세트의 0건은 위험이 0임을 뜻하지 않는다. 표본 크기와 신뢰구간을 함께 공개한다. 외부 실제 provider는 별도 승인된 sandbox 또는 test account에서만 검증한다.

## 11. 도입 순서 — 안전한 최소 경로

1. **Read-only threat modeling:** 기존 PR #4/#19의 실제 호출 경로와 authority source를 다시 추적.
2. **Protocol simulation:** synthetic CIE/AGr/ER를 사용한 pure-function reference model 작성은 별도 승인 후 진행.
3. **Negative test:** caller-minted ID, replay, drift, expiry, revoke race, rollback, timeout을 mock-only로 시험.
4. **Trusted UI/authenticator spike:** provider 없이 WebAuthn challenge/verification과 human-readable intent binding을 독립 프로토타입으로 검증.
5. **Anti-rollback proof:** 동일 DB 관리자와 분리된 custody가 실제로 존재하는지 검증.
6. **Provider contract review:** idempotency semantics, key retention, receipt authenticity, read-back API를 provider별로 확인.
7. **Sandbox-only end-to-end:** 사용자 승인, effect=0 기본, 제한된 test resource에서 시험.
8. **Independent red-team/evaluator:** 구현자와 분리된 평가자가 threat coverage 및 failure recovery를 확인.
9. **별도 승인 이후에만** 실제 action class를 한정적으로 고려. 이 문서만으로 구현·실행 권한을 부여하지 않는다.

## 12. 설계 결정

- **KEEP:** 사용자 인증과 작업 승인 분리, CIE digest binding, principal/actor/executor 분리, short-lived single-use grant, pre-dispatch revalidation, UNKNOWN_EFFECT, independent read-back.
- **MODIFY:** 기존 caller-supplied confirmation/context는 신뢰 증명이 아닌 untrusted input으로만 취급. hash-chain trace는 독립 anti-rollback과 구분.
- **HOLD:** WebAuthn/IdP 선택, 서명 포맷, DB schema, key custody, monotonic anchor, provider integration, 실제 자동 dispatch.
- **REJECT:** 승인 ID만으로 승인 인정, 로그인 성공을 거래 승인으로 간주, 승인 후 매개변수 변경 허용, timeout 뒤 새 ID로 재실행, provider 2xx만으로 verified success, hash chain 단독으로 rollback 방지 주장.

## 13. 미확인·의사결정 필요

- AUREN의 실제 배포 형태와 trusted UI/host boundary는 현재 문서만으로 확인되지 않음.
- 사용자 인증 수단의 가용성, recovery 및 다중 기기 threat model 미확정.
- 실제 provider별 idempotency/read-back 지원과 retention 기간 미확인.
- 독립 audit custody/monotonic anchor의 무료·저비용 선택지는 추가 비교 필요.
- CIE의 canonicalization 규격과 민감정보 최소화/보존 정책은 설계 검토 필요.
- 사용자에게 보이는 승인 화면의 comprehension/usability는 실험되지 않음.

이 미확인 항목을 추정으로 채우지 않는다. 이 단계에서 구현이나 schema 변경으로 진행하지 않는다.

## 14. 출처 — 1차 표준 및 실무 원문

1. W3C, Web Authentication: An API for accessing Public Key Credentials, Level 3, Recommendation 2026-08-25: https://www.w3.org/TR/webauthn-3/
2. IETF RFC 9700, Best Current Practice for OAuth 2.0 Security, 2025-01: https://www.rfc-editor.org/rfc/rfc9700.html
3. IETF RFC 9449, OAuth 2.0 Demonstrating Proof of Possession (DPoP): https://www.rfc-editor.org/rfc/rfc9449.html
4. IETF RFC 8693, OAuth 2.0 Token Exchange: https://www.rfc-editor.org/rfc/rfc8693.html
5. IETF RFC 9110, HTTP Semantics, §9.2.2: https://www.rfc-editor.org/rfc/rfc9110.html
6. Amazon Builders' Library, Making retries safe with idempotent APIs: https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/

## 15. 검증 상태와 정본 반영 정책

- Source review: primary standards and AWS engineering practice reviewed on 2026-11-20.
- Repository alignment: PR #36 and its current evaluation/integration documents re-fetched before drafting.
- Design status: proposal only; no protocol implementation or cryptographic test performed.
- CI status: this document is not a test run; no CI claim is made.
- Repository status: intended for PR #36 feature branch; PR remains draft/unmerged.
- Canonical status: NOT_CANONICAL until independent review and explicit governance approval.

최종 분류: KEEP as architecture proposal; HOLD implementation, schema changes, provider integration, and autonomous external execution.
