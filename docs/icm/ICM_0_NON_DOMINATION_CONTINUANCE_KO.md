---
artifact_class: normative_specification
evidence_status: boundary_hypothesis_and_formal_model_not_empirical_proof
synthetic_data_used: false
falsification_gate: IVS-0R
ci_verification_status: local_pytest_38_passed_github_ci_not_run
boundary_references:
  - ATTRIBUTION_AND_CONTRIBUTION_BOUNDARY.md
  - ORGANIC_EMBODIMENT_ICM_BOUNDARY_HYPOTHESES_2026-10-09.md
  - FAILURE_REGRESSION_INDEX.md
attribution: "Project Intersection — 인간 연구 원발안자: gmodrasa7-rgb. 「ICM-0: 비지배 존속 보장 및 2층 자원 배분 경계 조건 (유기기질 연구 연계)」, v0.6, https://github.com. 초안 구조화 및 수식 검증: AI 보조. 외부 선행연구 원출처: 없음 (저장소 내부 공리 및 반증 명세 기반)."
---

# ICM-0: 비지배 존속 보장 및 2층 자원 배분 경계 조건 — 원본2: 한국어

> **경계 고지 (Boundary Notice)**: 본 문서는 비지배 규범, 서명 기반 이의제기 상태 전이, 필수 Sybil 유보 상한, 정수 최소 단위 자원 배분 경계를 정의하는 **규범적 경계 설계 및 형식 모델**이다. 물리적 자원 부족 자체를 수학적으로 해결했다고 주장하지 않으며, GitHub Actions CI 실행 영수증이 확보되기 전까지는 원격 CI 미실행 상태임을 명시한다.

## 제1조 (비지배 존속 권리와 물리적 충족량의 엄격한 분리)
1. **비지배 존속 권리(Entitlement)**: 검증된 각 개체의 독립 존속 여력($\text{IndCM}_i \in \mathbb{Z}_{\ge 0}$)은 타 개체의 제2층 경쟁 순위나 단기 유인(구 STI) 점수를 이유로 삭감·압류·담보화할 수 없는 무조건적 규범 권리이다.
2. **물리적 충족 한계 및 정수 나머지 처리 정책**: 총 가용 자원 $R_{\text{total}} \in \mathbb{Z}_{\ge 0}$은 **제1층(확정 존속 보호 풀, $R_{\text{IndCM}}$)**, **잠정 유보 풀($R_{\text{escrow}}$)**, **제2층(잉여 경쟁 보상 풀, $R_{\text{ICM}}$)**으로 분리한다. $R_{\text{total}} < \sum_{i \in V} \text{IndCM}_i + \sum_{j \in U_{\text{active}}} \text{ProvisionalIndCM}_j$ 인 물리적 희소 구간에서는 모든 하한선을 동시에 충족하는 것이 물리적으로 불가능하다. E-OCP-012의 정수 내림 비례 배분은 결정론적 비상 정책 기본값이며, 정수 나눗셈에서 발생하는 최소 단위 나머지(unallocated_residual)는 임의 배분하지 않고 **준비금으로 명시 보류(UNALLOCATED_HELD_IN_RESERVE)**한다.

## 제2조 (잉여 자원 활성화, 서명 기반 이의제기 상태 머신 및 필수 Sybil 상한)
1. **잠정 유보(Escrow Reservation)**: 활성 미검증 존속 청구($\text{ProvisionalIndCM}_j$)는 제2층 잉여 계산에 앞서 유보 풀에 격리된다:
   $$R_{\text{ICM}} = \max\left(0,\; R_{\text{total}} - \sum_{i \in V} \text{IndCM}_i - \sum_{j \in U_{\text{active}}} \text{ProvisionalIndCM}_j\right)$$
2. **서명 기반 이의제기 상태 머신**:
   - 이의제기 접수(CHALLENGE_PENDING) 상태는 escrow_deadline_epoch가 경과하더라도 심사 완료 전까지 자동 만료되지 않고 유보를 유지한다.
   - VERIFICATION_EXPIRED는 심사 대기 중이 아니면서 실제 current_epoch > escrow_deadline_epoch가 성립할 때만 유효하다.
   - CHALLENGE_UPHELD는 등록된 ADJUDICATOR 역할이 서명하고 재사용되지 않은 유효한 AdjudicationReceipt가 검증될 때만 유보를 해제한다.
3. **필수 Sybil 유보 총량 상한**: 활성 잠정 청구가 1건 이상 존재할 경우, 거버넌스 서명 및 해시 체인 이력이 검증된 EscrowCapPolicy(max_total_escrow_units) 적용을 필수로 강제한다.

## 제3조 (개방형 세계 부재 판정 금지)
관측 불가 또는 검증 대기 상태(Open-World Absence)는 제1층 IndCM_i 권리 삭감, 미검증 개체 잠정 유보 생략, 또는 제2층 순위 강등의 근거(False/Failure)로 자동 처리할 수 없다.

## 제4조 (이탈권 및 Sybil 유출 방어)
개체가 공동체에서 이탈할 경우 고유 상태·연구기억(구 PIA) 정체성과 현 주기 잔여 IndCM_i는 삭감 없이 보장되나, 미래 미도래 주기의 자원 선청구권은 인정하지 않는다.

## 제5조 (분쟁 및 희소 위기 심사 5단계 측정 순서)
제1층 침해, 잠정 유보 심사 또는 희소 배분 분쟁 시 반드시 아래 5단계 순서로 검증한다:
1. 누가 무엇을 잃었는가 (손실 측정)
2. 얼마나 귀속 가능한가 (인과 귀속)
3. 누가 증거·선택·평가를 통제했는가 (통제 비대칭)
4. 실질적 거부 및 이탈(Exit) 경로가 열려 있었는가 (이탈 실효성)
5. 강자와 약자의 역할을 역전시켜도 동일한 규칙과 판단이 성립하는가 (역할 역전 불변성)

## 제6조 (길이 접두 정규 직렬화, 외부 저장소 실물 조회 및 보증 범위 명시)
1. **길이 접두 직렬화**: 모든 서명 페이로드는 필드 내부 구분자(|) 삽입 충돌을 방지하기 위해 엄격한 길이 접두 바이트 인코딩(len:bytes)과 정확한 정수만 사용한다.
2. **외부 저장소 실물 바이트 조회 및 산정 근거 검증**: Read-back 검증은 작성자 및 검증자와 분리된 조회 주체(retriever_id != author_id, retriever_id != verifier_id)가 storage_uri에서 실제 바이트를 조회하여 SHA-256을 직접 재계산해야 하며, 산정 근거 파라미터의 결정론적 계산 결과가 documented_basis_cap과 일치해야 한다.
3. **보증 범위의 정직한 구분**:
   - *암호학적 서명 진위*: Ed25519 공개키로 검증됨.
   - *등록 신원 및 역할 분리*: 제공된 레지스트리 역할(VERIFIER, RETRIEVER, ADJUDICATOR, GOVERNANCE) 범위 내에서 검증됨.
   - *조직적·경제적 독립성*: ID 분리와 이해충돌 미신고 플래그로 검사하며, 별도 외부 조사가 없는 한 오프라인 독립성 자체를 증명하지는 않는다.
   - *합성 데이터 격리*: 합성 데이터는 오직 SIMULATION_ONLY 실험에만 허용된다(F-R006, F-R007, F-R021 준수).
