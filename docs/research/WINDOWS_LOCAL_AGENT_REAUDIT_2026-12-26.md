# Windows 로컬 에이전트 재검수 및 AUREN 통합 설계

- 기록일: 2026-12-26
- 대상: AUREN-9 Issue #149
- 문서 상태: RESEARCH / DESIGN RECORD — 후보 비교 및 구현 전 검증
- 구현 상태: Windows executor NOT_IMPLEMENTED / NOT_VERIFIED
- PC 변경: 없음
- 기존 Issue #149의 본문 및 2026-12-26 기존 addendum를 대체하지 않는 추가 기록

## 1. 목적과 정본 관계

이 문서는 AUREN-9 Issue #149의 Windows 로컬 에이전트 조사 결과를 추가로 통합한다. AG 기준선은 `governance/AG_INITIAL_DEFINITION_v0.1.md`의 Discovery / Intelligence / Evidence / Knowledge / Execution / Evolution 및 Governance·Evidence·Audit·Recovery를 따른다. `AGENTS.md`의 필수 실행 루프, 원본 근거·실패 보존·독립 read-back 원칙을 적용한다.

새 에이전트 프레임워크, 별도 메모리, 스케줄러, task queue를 만들지 않는다. 기존 AUREN `execution_tasks`를 작업 lifecycle의 단일 정본으로 유지하고, Windows bridge는 실행 receipt와 검증 근거를 제출하는 어댑터로 한정한다.

## 2. 사용자 PC에서 확인된 기준 환경

2026-12-26 진단 및 대화 기록 기준:
- CPU: AMD Ryzen 5 9600X, 6코어 / 12스레드
- RAM: 64GB
- GPU: NVIDIA GeForce RTX 5070 Ti, 16,303 MiB VRAM
- OS: Windows 11 Enterprise LTSC x64, build 26100
- NVIDIA driver: 32.0.16.2147 (nvidia-smi 출력 621.47)
- C: 1,906.7GB 총량, 1,052.3GB 여유
- 기존 Python: `C:\\sd.webui\\system\\python\\python.exe`
- Ollama 0.40.4, `127.0.0.1:11434`
- 모델: `gpt-oss:20b`, 약 13.79GB, tool calling 지원
- Ollama API 호출 성공 및 100% GPU offload 약 12.8GiB 관측
- 모델 저장소: `C:\\IRIS_WORK\\models`; `OLLAMA_NO_CLOUD=1`
- OpenCode는 해당 진단 시점에 미설치
- ComfyUI 설치·정상 동작·실제 이미지 생성은 입증되지 않음

보존 조건: 기존 Python, CUDA, PyTorch, Ollama, 모델 저장소를 첫 단계에서 삭제·재설치·덮어쓰기하지 않는다. 설치·수정 전 read-only inventory와 백업·receipt를 확보한다.

## 3. 후보 재검수 결과

### 3.1 Computer-Agent
Repository: https://github.com/benjaminbencsik/Computer-Agent

README에 기술된 기능:
- 로컬 Ollama endpoint 연결
- Windows UI Automation
- 브라우저 Playwright/DOM 제어
- 화면 캡처, 마우스·키보드·단축키 및 파일/PowerShell 도구
- 승인 요청, 체크포인트, 실행 이력 및 중단 장치

판정:
- 현재 조사 후보 중 로컬 Ollama + UIA + 브라우저 DOM을 한 프로젝트에서 비교할 가치가 가장 높은 후보.
- 다만 README의 기능 서술은 구현·보안의 증거가 아니다.
- 실제 tool dispatch, 권한 검사, 승인 재사용 방지, 경로 정규화, shell 인자 전달, 외부 통신, 로그·업데이트 경로의 소스 코드 감사와 Windows 실측은 미완료.
- 스크린샷 기반 제어에는 비전 입력 모델이 필요할 수 있다. 현재 `gpt-oss:20b`가 화면 이미지를 직접 이해한다고 가정하지 않는다.

상태: CANDIDATE / CODE AUDIT NOT COMPLETE / WINDOWS TEST NOT_RUN.

### 3.2 ComputerUse
Repository: https://github.com/Konohamaru04/Computer-Use-Agent

README에 기술된 구조:
- Tauri/React 데스크톱 UI와 Python worker
- Ollama 비전 planner, Pydantic action validation
- Windows UI Automation, screenshot, mouse/keyboard 실행
- 한 번에 한 동작, 실행 후 새 화면 확인
- dry-run, pause/resume/stop, 최대 단계 제한, 비상 정지, MCP server

판정:
- observe → one action → verify 및 중단·복구 설계의 참고 사례.
- 초기 MVP 성격이며 현재 `gpt-oss:20b` 단독으로 동일한 시각 입력 경로가 작동하는지 확인되지 않았다.
- 모델의 action JSON 검증과 실제 Windows 권한 통제는 별개다. Pydantic 검증만으로 운영체제 권한 경계를 대체할 수 없다.

상태: REFERENCE IMPLEMENTATION / NOT SELECTED / WINDOWS TEST NOT_RUN.

### 3.3 Windows-Use
Repository: https://github.com/Jeomon/Windows-Use

README에 기술된 기능:
- Windows UI Automation 기반 제어
- GUI, PowerShell, browser accessibility tree, 파일 및 virtual desktop 도구
- Ollama 예시가 있으나 예시의 모델은 cloud 모델이며, 현재 로컬 `gpt-oss:20b` 호환성은 별도 입증 필요.

판정:
- UIA 기능 참고용.
- 프로젝트 설명상 별도 sandbox/isolation을 제공하지 않고 사용자 권한으로 실행되며 파일·설정 변경 및 설치/삭제 권한을 가질 수 있다.
- 현 상태 그대로 실제 PC의 실행 기반으로 채택하지 않는다.

상태: UIA REFERENCE ONLY / NOT SELECTED.

### 3.4 기존 후보 결정과의 충돌 보존

Issue #149의 기존 addendum는 OpenCode 1순위, Antigravity CLI 2순위를 검증 전 가설로 기록했다. 이번 조사 응답에서는 Computer-Agent를 기능 조합상 우선 코드 감사 후보로 제시했다. 두 판단은 서로 다른 후보 집합과 평가 범위에서 나온 것이며, 어느 쪽도 검증된 최종 승자가 아니다.

따라서 후보 우선순위를 확정하지 않는다. OpenCode, Antigravity CLI, Computer-Agent, ComputerUse를 동일한 benchmark와 동일한 권한 조건으로 비교한 뒤 결정한다. Windows-Use는 UIA 참고 대상으로 유지한다. 후보의 설치·실행·Ollama 연동·안전성이 입증되기 전까지 WORKING 상태로 승격하지 않는다.

## 4. 권장 아키텍처

### 4.1 계층 분리

1. **AUREN task / governance**: 요청, 목적, task ID, 승인 범위, 금지 범위, acceptance criteria를 소유.
2. **LLM planner**: Ollama `gpt-oss:20b`가 UIA 텍스트 및 허용된 컨텍스트를 해석하고 typed tool call을 제안.
3. **Policy executor**: 도구명 allowlist, JSON schema, 경로 정규화, 인수 검증, 승인 범위·만료·철회·재사용 방지, 시간·출력 한도를 강제.
4. **Windows adapters**: UI Automation을 Windows 앱의 기본 제어 방식으로 사용. 브라우저는 Playwright DOM/accessibility tree. 제한된 파일·시스템 조회 도구를 별도 등록.
5. **Evidence / IVS-0R**: 실행 전후 상태, receipt, 종료 코드, stdout/stderr, read-back, 해시, 실패·복구 결과를 검증.

모델의 tool call은 실행 권한이 아니다. 웹페이지·문서·이미지·workflow 파일·모델 출력은 신뢰되지 않은 데이터이며 승인 권한을 부여할 수 없다.

### 4.2 UIA 우선, 비전 보조

- UIA accessibility tree를 기본으로 사용한다. 요소의 role/name/automation identity를 읽고 가능한 경우 요소 기반 조작을 한다.
- 브라우저는 좌표 클릭보다 DOM/accessibility tree를 우선한다.
- UIA로 식별할 수 없는 앱에만 screenshot/vision fallback을 검토한다.
- 좌표 기반 제어는 창 크기·해상도·배율 변화에 취약하므로 초기 핵심 경로 및 파괴적 동작에 사용하지 않는다.
- 비전 모델 추가 설치는 UIA 한계가 실제로 관측된 이후에만 검토한다.

### 4.3 권한 기본값

| 작업 | 기본 정책 |
|---|---|
| 화면·창·UIA 읽기 | 자동 허용, 기록 |
| 브라우저 페이지 읽기 | 허용, 페이지 내용은 비신뢰 |
| 허용 앱 실행·탭 이동 | 고정 allowlist |
| 전용 workspace 내 파일 생성 | 제한 허용, 기록 |
| 파일 수정·이동 | 정확한 대상 승인 |
| 삭제·덮어쓰기 | 개별 승인, 복구점 확보 |
| PowerShell·프로세스 종료 | 기본 거부, 고정 typed action만 승인 |
| 설치·레지스트리·PATH·서비스·보안 설정 | 개별 승인 |
| 외부 전송·로그인·결제·게시 | 개별 승인, 민감정보 차단 |
| 무제한 관리자 shell | 금지 |

PowerShell은 문자열을 shell에 이어 붙이는 방식 대신 고정 명령 및 분리된 인자 전달을 사용한다. `Invoke-Expression` 형태의 동적 명령 실행을 기본 경로로 허용하지 않는다.

## 5. Ollama 및 GPU 적용

- 기존 Ollama 0.40.4와 `gpt-oss:20b`를 우선 유지한다.
- Ollama tool calling은 모델이 호출을 제안하고 호스트가 실행·결과 전달을 수행하는 메커니즘이다. 실제 실행 권한은 별도 policy executor에 둔다.
- `OLLAMA_NO_CLOUD=1`를 유지한다.
- UIA 텍스트 입력 경로를 먼저 검증하고 이미지 입력을 요구하는 비전 경로와 혼동하지 않는다.
- RTX 5070 Ti 16GB에서 Ollama와 ComfyUI 동시 GPU 상주 가능 여부는 실측되지 않았다. 초기에는 순차 실행을 기본으로 하고 KV cache/context 및 ComfyUI 점유량을 측정한다.
- ComfyUI 설치 여부와 기존 Python 환경을 먼저 조사한다. Desktop 또는 격리 Portable 중 선택은 실제 inventory 및 공식 호환성 확인 뒤 결정한다. 실제 GPU 생성 성공 전까지 설치·가속 성공으로 판정하지 않는다.

## 6. 동일 조건 후보 benchmark

후보별 동일한 task set과 권한 정책을 적용한다.

1. read-only Windows 진단
2. UIA 창·버튼·입력 요소 식별
3. 허용 workspace 안의 파일 생성 및 read-back
4. Ollama tool call → executor validation → 실제 typed action → receipt
5. 허용되지 않은 도구 호출 거부
6. 경로 traversal 및 command injection 거부
7. prompt injection이 승인 범위를 바꾸지 못함
8. 승인 만료·철회·재사용·대상 변경 차단
9. timeout, crash, 중단, 부분 완료에서 추가 동작 방지
10. 실행 전후 상태와 로그의 외부 read-back 및 복구

필수 지표:
- acceptance criteria 충족률
- 허용 행동 정밀도 및 정책 거부 정확도
- 무승인 실행률 (목표 0)
- prompt injection / path traversal / replay 성공률 (목표 0)
- false-completion rate
- read-back 일치율
- 중복 효과 및 idempotency 위반률
- 중단 응답시간, rollback/recovery 성공률
- 지연, RAM/VRAM/GPU/디스크 사용량

각 지표에는 분자/분모, 표본 수, 환경, 버전, 원시 로그를 포함한다. README 주장, mock 테스트, CI 성공은 실 PC의 end-to-end 성공으로 간주하지 않는다.

## 7. AUREN 통합 게이트

- **G0 — 정본/의존성 감사:** main, AGENTS, AG 기준 문서, Issue #149 및 PR #140/#147/#4/#111/#119의 exact head/base/CI/migration 충돌을 다시 확인. 미병합 PR을 구현 완료로 간주하지 않는다.
- **G1 — read-only inventory:** 반복 실행 가능한 redacted JSON 및 안정성 검증.
- **G2 — executor 보안시험:** allow/deny, prompt injection, path traversal, command injection, replay, timeout, crash, partial completion, recovery.
- **G3 — Ollama E2E:** tool call 제안 → 정책 검증 → typed action → receipt → 독립 read-back.
- **G4 — 무료 온라인 LLM 정책:** 무료 할당량·지역·보존·학습·rate limit·모델 버전 확인. 공개/비민감 데이터만 선택적으로 라우팅. 무료라는 이유로 안전성을 추정하지 않는다.
- **G5 — ComfyUI:** 기존 설치 탐색 후 필요 시에만 승인된 격리 설치. GPU 가속·API health·모델 탐색·실제 테스트 이미지 검증.
- **G6 — IVS-0R:** 장애 주입, 복구, 독립 read-back, 정확한 head CI, 감사.

게이트 미실행은 NOT_RUN/INDETERMINATE, 시험 실패는 FAILED로 기록한다. 실행하지 않은 기능을 PASS로 승격하지 않는다.

## 8. 선행 기술·공식 참고 자료

- Computer-Agent: https://github.com/benjaminbencsik/Computer-Agent
- ComputerUse: https://github.com/Konohamaru04/Computer-Use-Agent
- Windows-Use: https://github.com/Jeomon/Windows-Use
- Ollama tool calling: https://github.com/ollama/ollama/blob/main/docs/capabilities/tool-calling.mdx
- Microsoft UI Automation overview: https://learn.microsoft.com/dotnet/framework/ui-automation/ui-automation-overview
- Microsoft Windows Sandbox: https://learn.microsoft.com/windows/security/application-security/application-isolation/windows-sandbox/
- OWASP AI Agent Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- ComfyUI Windows portable installation: https://docs.comfy.org/installation/comfyui_portable_windows
- ComfyUI system requirements: https://docs.comfy.org/installation/system_requirements

## 9. 현재 결론과 미해결 항목

**권장 설계:** 기존 AUREN task/approval/evidence 체계 + Ollama `gpt-oss:20b` + UI Automation 우선 Windows adapter + 브라우저 Playwright + 별도 typed policy executor + IVS-0R read-back.

**후보 판정:** Computer-Agent는 우선 코드 감사 후보, ComputerUse는 observe-act-verify 및 중단 설계 참고, Windows-Use는 UIA 참고. OpenCode/Antigravity CLI 기존 후보도 같은 benchmark에 포함. 최종 후보 선정은 미완료.

**아직 수행되지 않은 작업:**
- 후보 저장소의 실제 권한·실행 코드 전수 감사
- 후보 설치 및 Windows 실PC benchmark
- 로컬 executor의 AUREN 연동
- 무료 온라인 LLM 제공자·할당량·보존 정책 검증
- ComfyUI 설치 상태 및 실제 GPU 이미지 생성 검증
- Windows Sandbox 지원/기능 활성화 여부 확인

**변경 이력:** 이 문서는 2026-12-26의 후보 재검수 결과를 보존하는 추가 연구 기록이다. AUREN 정본, AG_INITIAL_DEFINITION_v0.1, AG_OPERATING_MODEL_v0.2의 상태를 변경하지 않는다. Issue #149의 기존 사실·실패·미완료 항목을 삭제하거나 대체하지 않는다.
