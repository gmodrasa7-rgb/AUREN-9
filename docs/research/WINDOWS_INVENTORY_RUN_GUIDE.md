# Windows 읽기 전용 점검 실행 안내

이 점검은 AUREN Issue #149의 G1 기준선을 수집하기 위한 것입니다.

## 실행 방법

1. GitHub에서 아래 두 파일을 같은 폴더에 다운로드합니다.
   - `RUN_INVENTORY.cmd`
   - `auren_readonly_inventory.ps1`
2. 두 파일이 같은 폴더에 있는지 확인합니다.
3. `RUN_INVENTORY.cmd`를 더블클릭합니다.
4. 검은 창에 완료 메시지가 나타나면 Enter를 누릅니다.
5. 바탕화면에 생성된 `AUREN_Windows_Inventory.json` 파일을 이 대화에 첨부합니다.

## 안전 범위

- Windows, CPU, RAM, GPU, 디스크 여유 공간을 읽습니다.
- Ollama 버전·모델 목록과 localhost API 상태를 읽습니다.
- Python 명령, 관련 설치 앱, 관련 프로세스와 일부 후보 폴더를 확인합니다.
- Ollama API 조회는 localhost의 GET 요청만 사용합니다.
- 설치, 삭제, 설정 변경, 서비스 변경, 관리자 권한 상승, 외부 네트워크 요청은 하지 않습니다.
- 사용자명·컴퓨터명·일련번호·문서 내용·인증정보는 수집하지 않습니다.
- 사용자 프로필 경로가 발견되면 `%USERPROFILE%`로 치환합니다.

## 결과 활용

JSON을 받으면 현재 PC 상태를 기준으로 다음을 결정합니다.
- 기존 Ollama와 모델을 그대로 유지할지
- 이미 설치된 Python/ComfyUI/에이전트 재사용 여부
- Windows 로컬 실행기의 최소 설치 경로
- 다음 단계에서 필요한 개별 승인

이 점검은 읽기 전용 조사이며, 결과를 받기 전에는 설치·수정 작업을 하지 않습니다.
