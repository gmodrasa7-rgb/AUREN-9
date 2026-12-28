# ICM-0 v0.5 저장 및 검수 인계 기록

기록일: 2026-12-28  
대상: Project Intersection ICM-0 v0.5 규범 명세 및 Python 구현  
저장 목적: AUREN 연구 계보·검수 결함·후속 작업의 지속성 확보

## 저장 경계
이 커밋에는 검수/인계 기록만 저장한다. 이번 실행 입력에 v0.5 영문·한국어 정본 전체, Python 구현 전체, 테스트 파일 전체가 포함되지 않았으므로 원본 패키지는 저장하지 않았다. 원본 파일을 추정해 재작성하거나 기존 파일을 덮어쓰지 않는다.

## 설계 요약
- IndCM 권리와 물리적 충족량 및 Tier-2 인센티브 분리
- 잠정 청구 유보: R_ICM = max(0, R_total - sum(IndCM_i) - sum(ProvisionalIndCM_j))
- 6개 ChallengeStatus
- Open-World Absence의 자동 권리삭감 근거화 금지
- 이탈 시 현 주기 잔여 권리 및 상태/연구기억 보장
- 5단계 분쟁 심사
- 정수 기반 직렬화, Ed25519 서명, ReadbackReceipt 메타데이터, 합성 자료 SIMULATION_ONLY 격리

## P0 결함 — 수정 전 채택 금지
1. VERIFICATION_EXPIRED 상태를 호출자가 지정하면 기한 전에도 유보 해제 가능.
2. 기한 경과 분기가 CHALLENGE_PENDING도 심사 없이 해제할 수 있음.
3. 상태 전이 검증이 없어 호출자 입력 CHALLENGE_UPHELD로 유보 해제 가능.
4. ReadbackReceipt의 서명/digest 검사는 실제 외부 URI 재조회와 동일하지 않음. 실제 재조회 바이트를 검증기가 직접 해시해야 함.
5. 활성 잠정 청구가 있을 때 aggregate escrow cap이 None이면 생략됨. 필수 상한으로 강제해야 함.

## P1 후속
- 자격·개별 상한·계산 근거를 인증 정책/증거 레지스트리에 연결
- 구분자 직렬화 대신 모호하지 않은 버전형 canonical encoding
- verifier 키 버전·회전·폐기·과거 유효성 정의
- author/retriever/verifier/adjudicator 독립성 정책
- 중복 원자료 해시 정책의 정당한 재사용 예외 검토
- 희소 배분의 정수 나눗셈 잔여 처리 명문화

## 회귀시험 T29–T38
T29 기한 전 만료 상태 거부; T30 기한 초과 CHALLENGE_PENDING 유보 유지; T31 서명 없는 CHALLENGE_UPHELD 거부; T32 활성 청구+총량 상한 누락 거부; T33 외부 재조회 바이트 변조 거부; T34 verifier/retriever 독립성; T35 계산 근거 불일치 거부; T36 구분자 필드 canonical 충돌 방지; T37 심사 영수증 재사용 거부; T38 유보 상한 변경 이력 검증.

## 검증 상태
- 제공된 문서/코드 설명을 기준으로 EN/KO 규범 조항 및 수식 일치: PASS.
- 정수 산술 설계 및 Ed25519 검증 구현: PASS(제공 코드 검토 범위).
- 외부 Read-back: FAIL.
- 상태 전이 강제: FAIL.
- 만료/CHALLENGE_PENDING 경계: FAIL.
- 필수 Sybil 총량 상한: FAIL.
- 계산 근거 검증: 불완전.
- 로컬 28 테스트 독립 재실행: NOT_RUN (기존 정본 메타데이터의 사용자 보고).
- GitHub CI: NOT_RUN.
- F-R021 실제 원장/색인 등록: 이번 작업에서 확인하지 못함.

## F-R021 기록 정정 제안
기존 요약의 과장 가능 표현을 다음처럼 제한한다.
- “6-state ChallengeStatus escrow reservation” → “6개 상태 열거, 상태 전이 강제는 미완료”
- “Sybil aggregate escrow cap” → “선택적 총량 유보 상한, 필수 강제 미완료”
- “independent signed ReadbackReceipt checks” → “서명된 ReadbackReceipt 메타데이터 및 digest 일치 검사; 외부 바이트 재조회 미구현”
- “28 local pytest tests executed and passed” → 독립 실행 영수증이 연결되기 전까지 “정본 메타데이터상 사용자 보고: 로컬 pytest 28개 통과; 실행 영수증 미첨부”

## 다음 구현 순서
1. 서명된 adjudication receipt 기반 상태 전이 강제.
2. 기한 경계 및 CHALLENGE_PENDING 유보 규칙 수정.
3. 활성 청구 시 aggregate cap 필수화.
4. 정책/자격/계산 근거 registry 연결.
5. 실제 외부 재조회 바이트를 통한 read-back 검증.
6. canonical serialization 교체.
7. T29–T38 추가 및 실행.
8. EN/KO TOC, F-R021 정정.
9. 원본 전체 파일을 확보한 뒤 두 저장소에 동일 내용과 해시로 복제하고 독립 read-back 수행.

## 보존 규칙
과거 실패는 삭제하거나 성공으로 재분류하지 않는다. 원본·검수·수정·테스트·CI 상태를 별도 증거로 유지한다. NOT_RUN/INDETERMINATE는 PASS로 승격하지 않는다. 외부 병합은 별도 검수 후 결정한다.
