# AUREN Authorization Reference Model — Bounded State Exploration v0.1
작성일: 2026-11-20
상태: RESEARCH_MODEL / LOCAL_BOUNDED_RUN / NOT_TLC / NOT_PRODUCTION / NOT_CANONICAL
상위 설계: `research/AUREN_TRUSTED_AUTHORIZATION_PROOF_ARCHITECTURE_v0.1_2026-11-20.md`
모델 소스: `research/AUREN_AUTHORIZATION_REFERENCE_MODEL_v0.1.py`
변경 경계: 연구 전용 모델 파일만 추가. 제품 코드·DB·스키마·권한·provider·자동화는 변경하지 않음.

## 0. 결과 요약

유한 상태 전이 모델을 작성하고 로컬에서 breadth-first state exploration을 수행했다.

| 측정 | 결과 |
|---|---:|
| 도달 가능한 고유 상태 | 832 |
| 조사한 전이 | 3,098 |
| 최단 경로 기준 최대 깊이 | 11 |
| 불변조건 위반 | 0 |
| 의도적으로 주입한 unsafe mutant 탐지 | 5/5 |

판정: **이 추상 모델 안에서 정의한 불변조건은 전수 탐색 상태에서 유지됐다.** 이는 AUREN 구현이나 실제 외부 provider의 안전성을 입증하지 않는다.

## 1. 모델 범위

모델에 포함된 상태·행동:
- PREPARED → 인증 → 승인된 intent digest 고정
- intent / executor / policy drift
- grant revoke 및 expiry
- 승인·인증·digest·executor·policy·만료·철회 확인을 포함한 dispatch guard
- 단일 grant use 및 단일 dispatch
- provider receipt 주장: SUCCESS / PARTIAL / NO_EFFECT
- timeout 뒤 UNKNOWN_EFFECT 상태 유지
- 독립 read-back으로 VERIFIED_SUCCESS / PARTIAL / VERIFIED_NO_EFFECT 확정
- 같은 grant로 재시도하려는 시도는 기록하되 두 번째 dispatch는 생성하지 않음

상태 공간을 유한하게 만들기 위해 intent는 I0/I1, drift는 단방향, provider 결과는 세 가지로 제한했다. 모든 상태 전이는 추상적인 원자적 단계다.

## 2. 검증한 불변조건

1. **Approval requires authentication:** 인증되지 않은 주체는 승인 상태가 될 수 없다.
2. **Dispatch requires consumed grant:** dispatch는 인증된 승인과 1회 사용 권한 소비가 있어야 한다.
3. **Exact-scope dispatch:** 승인 intent, executor, policy가 dispatch 시점에 일치해야 한다.
4. **Freshness:** 철회되거나 만료된 grant로 dispatch할 수 없다.
5. **At-most-one dispatch:** 동일 grant의 dispatch는 최대 1회다.
6. **No false verified success:** provider receipt만으로 성공을 선언할 수 없고 read-back 상태가 SUCCESS여야 한다.
7. **Partial/no-effect fidelity:** PARTIAL과 VERIFIED_NO_EFFECT는 각 상태에 대응하는 read-back이 있어야 한다.

모델에서 검증되는 조건은 코드의 실제 원자성·저장소 일관성·provider 행위를 자동으로 보증하지 않는다.

## 3. 적대적 변형(Mutation checks)

다음 다섯 가지 잘못된 상태를 인위적으로 주입하고 invariant checker가 각각 거부하는지 확인했다.

| Mutant | 잘못된 조건 | 탐지 |
|---|---|---|
| M01 | 인증 없이 approved 상태 및 dispatch | 탐지 |
| M02 | 철회된 grant로 dispatch | 탐지 |
| M03 | 승인 intent digest drift 후 dispatch | 탐지 |
| M04 | read-back 없이 VERIFIED_SUCCESS | 탐지 |
| M05 | 동일 grant의 dispatch 횟수 2회 | 탐지 |

탐지율은 이 다섯 개의 의도적 변형에 대한 5/5이며, 일반적인 보안 취약점 탐지율을 의미하지 않는다.

## 4. 중요한 반증 경계와 누락

### 이 모델이 확인하지 않은 것
- 실제 WebAuthn assertion, signature, origin/RP ID 검증
- 실제 CIE canonicalization 및 hash collision/serialization 문제
- 실제 사용자 인증 UI가 사용자가 의도한 내용을 정확히 표시하는지
- 서로 다른 서버·DB·provider 사이의 분산 transaction 및 linearizability
- 실제 DB snapshot rollback, 외부 monotonic anchor, key custody
- provider의 idempotency-key 계약, 보존 기간, 중복 webhook, 늦은 응답
- provider receipt 위조·오류, 독립 read-back의 독립성
- 네트워크 분할, clock skew, crash/restart, 장애 조합
- fairness/liveness: 시스템이 안전하게 멈추는 것과 정상 작업이 결국 완료되는 것은 별도 성질
- 타 지능체의 권리·동의·철회 상태를 실제 권한 계층에서 강제하는지

특히 모델의 `independent_readback_success`는 독립 검증기가 정확한 결과를 관찰했다는 추상 이벤트다. 그 관찰 경로의 독립성·정확성은 이번 모델의 가정이지 검증 결과가 아니다.

### 분산 철회 경쟁의 한계
dispatch와 revoke는 이 모델에서 원자적 전이의 순서로 표현된다. 따라서 revoke가 먼저 일어난 순서에서는 dispatch guard가 막히며, dispatch가 먼저 일어난 뒤 revoke가 오면 이미 시작된 작업을 소급 취소하지 않는다. 실제 시스템에서 이 순서를 보장하려면 선형화 가능한 권한 원장 또는 동등한 동기화가 필요하다. 단일 프로세스 모델 결과를 분산 구현의 linearizability 증명으로 해석하면 안 된다.

## 5. 실행 재현

필요 환경: Python 3.10+ 표준 라이브러리만 사용.

```bash
python research/AUREN_AUTHORIZATION_REFERENCE_MODEL_v0.1.py
```

실행 출력:
```text
reachable_states=832
transitions_examined=3098
max_shortest_path_depth=11
invariants=PASS
unsafe_mutants_killed=5/5
```

검증 정직성 메모: 위 수치는 GitHub에 저장한 모델과 동일한 상태·전이·불변조건을 구현한 로컬 작업본을 실행해 얻었다. 이번 실행 환경에서는 GitHub에 저장된 파일을 바이트 단위로 내려받아 직접 실행하는 경로가 확보되지 않아, 저장소 파일 자체의 byte-identical execution은 아직 미확인이다. 따라서 다음 단계에서 저장소 checkout 후 정확한 파일을 실행해 결과를 재현해야 한다. 액션별 전이 수는 모델 소스가 출력한다. 모델을 수정하면 기존 숫자를 재사용하지 말고 새 commit SHA와 실행 출력을 함께 보존한다.

## 6. 도구 선택과 검증 수준

TLA+ / TLC는 유한 상태 시스템의 명세 및 상태 공간 탐색에 적합한 선행 도구다. 공식 TLA+ 프로젝트는 Java 11+에서 `tla2tools.jar`와 TLC를 실행하는 방법을 안내한다. 이번 실행 환경에는 Java 21이 있었지만, 외부 네트워크 DNS가 차단되어 공식 TLC JAR를 내려받지 못했다. 따라서 이번 결과는 TLA+ TLC 결과가 아니라 Python 표준 라이브러리로 작성한 별도 BFS 탐색이다.

다음 검증 단계에서는 동일한 상태·전이를 TLA+로 독립 재표현하고 TLC로 재검증해야 한다. Python 모델과 TLA+ 모델이 같은 결론을 내더라도 동일한 추상화 오류를 공유할 수 있으므로, 독립적인 구현 검토와 실제 하네스 매핑도 필요하다.

## 7. 다음 반증 우선순위

1. **TOCTOU:** 승인 검사와 실제 provider dispatch 사이에 intent/executor/policy가 바뀌는 경우.
2. **Crash window:** 권한 소비 후 dispatch 전 crash, provider 전송 후 receipt 저장 전 crash.
3. **Revoke race:** revoke와 dispatch가 서로 다른 프로세스/DB에서 경쟁하는 경우.
4. **Provider ambiguity:** timeout 뒤 성공·실패·부분 성공이 늦게 도착하는 모든 순서.
5. **Idempotency expiry:** provider의 key retention이 끝난 뒤 재시도되는 경우.
6. **Anti-rollback:** 유효한 이전 snapshot으로 복원했지만 내부 hash chain은 정상인 경우.
7. **Read-back independence:** receipt와 read-back이 같은 provider 응답/동일 장애 도메인에 의존하는 경우.

각 사례는 expected state와 반증 조건을 먼저 고정한 뒤 별도 모델로 추가한다.

## 8. 결정

- **KEEP:** 유한 상태 참조 모델과 7개 불변조건.
- **KEEP:** 5개 unsafe mutant가 모두 탐지된 사실과 원시 실행 수치.
- **MODIFY:** 분산 상태·crash window·TOCTOU를 추가한 모델로 확장.
- **HOLD:** TLA+ TLC 결과 주장, 실제 구현 안전성 주장, 실제 provider 연결.
- **REJECT:** 832개 상태의 통과를 실제 운영 안전성·AGI·완전한 보안 증명으로 일반화.

최종 분류: KEEP as bounded research evidence; NOT_CANONICAL; HOLD production implementation and external execution.
