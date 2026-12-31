# 합법적 연산 인프라 확장: 5개 경로 및 독립 재검수 5회 v0.1

- 조사 기준일: 2026-12-31
- 상태: RESEARCH_DRAFT / IMPLEMENTATION_NOT_STARTED
- 대상: AUREN-9의 기존 로컬·Colab·Drive 구조
- 비용 정책: 무상 자원 우선. 유료 전환, 결제수단 등록, 자동 과금 가능성이 있는 작업은 실행하지 않음.
- 개인정보 정책: 비공개 대화, 가족·건강·금융 자료, 토큰·쿠키·OAuth 자격증명은 공개 GPU·GitHub에 전송하지 않음.
- 정본 후보: 이 브랜치의 연구 문서. main 승격 전 검토 필요.

## 0. 요약 판단

연산 인프라 확장은 다섯 경로로 분리한다.

1. **로컬 추론 최적화**: 기존 RTX 5070 Ti 16GB / RAM 64GB / Ryzen 5 9600X / Ollama를 재사용하고, 별도 런타임에서 양자화·GPU 오프로딩·배치·KV 캐시를 측정한다.
2. **무료 임시 GPU 노트북**: Kaggle 및 Google Colab의 무료 가용 자원을 공개 데이터의 배치 평가·실험에 사용한다. 상시 서비스로 간주하지 않는다.
3. **Hugging Face ZeroGPU 및 커뮤니티 GPU 지원**: 무료 ZeroGPU Space를 공개 연구 데모에 활용하고, 필요하면 공개 Space에 한정된 커뮤니티 GPU grant를 검토한다.
4. **자원 공유형 분산 추론**: Petals 같은 자원 공유 네트워크를 연구 후보로 검토하되, 현재 유지보수·신뢰성·개인정보 위험 때문에 AUREN의 기본 실행 경로로 채택하지 않는다.
5. **연구/오픈소스 크레딧**: Google/AWS 학술 연구 크레딧은 기관 소속 요건 때문에 현재 개인 독립연구자에게 직접 적용할 수 없다. 적격 비영리 연구기관 또는 대학 연구자와 실질적 공동연구가 성립할 때만 검토한다. Hugging Face 커뮤니티 GPU 지원은 공개 데모에 한해 더 현실적인 신청 후보이다.

**종합 결론:** 가장 먼저 실행할 것은 새 서버 확보가 아니라 기존 GPU의 성능·메모리·전력·지연시간 기준선을 측정하고, 무료 GPU 자원을 비민감 공개 작업에만 보조적으로 붙이는 것이다. 지속성은 이미 구현된 Drive API v2 스냅샷 브리지로 확보한다. Colab/Kaggle/HF는 임시 연산자원이지 AUREN의 영속 저장소가 아니다.

이 문서는 제안서이며 실제 성능 향상이나 외부 GPU 사용을 입증하지 않는다.

## 1. 확인된 기존 시스템 및 중복 방지

AUREN-9 main README와 문서를 원격 재조회했다.

- 저장소: https://github.com/gmodrasa7-rgb/AUREN-9
- 기본 브랜치: main
- 기존 구조: SQLite schema v5, 지식베이스, 실행 원장, 로컬 Python CLI, GitHub Actions
- 기존 Colab v1: 수동 Colab 런타임 + Drive 마운트 + 임시 /content 작업공간
- 기존 Colab v2: Drive API v3 resumable upload, 업로드 후 API로 다시 다운로드, SHA-256 비교, SQLite 검증
- 기존 브리지는 수동 세션이며 상시 GPU 서비스나 자동 ChatGPT 메모리 동기화가 아님.
- 기존 PR #150: Windows 로컬 어시스턴트 MVP. 로컬 Ollama 재사용이 목적이며 사용자 PC 변경 없이 초안 상태.
- 기존 PR #155: Rust 네이티브 제어면 연구. Python 전체 재작성 금지, 추가 DB/이벤트 원장 금지.
- 기존 PR #153: 외부 확장 지능 운영 프로토콜.
- 본 연구는 새 에이전트, 두 번째 DB, 두 번째 이벤트 원장, 별도 자동화 프레임워크를 만들지 않는다.

기존 문서:
- https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/README.md
- https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/AGENTS.md
- https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/docs/GOOGLE_DRIVE_COLAB_CONNECTION_v1.md
- https://github.com/gmodrasa7-rgb/AUREN-9/blob/main/docs/GOOGLE_DRIVE_API_BRIDGE_v2.md

## 2. 다섯 가지 연산 확장 경로

### 경로 A — 기존 로컬 GPU의 유효 연산량 확대

**관측된 기준 하드웨어(이전 사용자 제공 인벤토리; 이번 세션에서 실측하지 않음):**
- NVIDIA RTX 5070 Ti, VRAM 약 16GB
- 시스템 RAM 64GB
- AMD Ryzen 5 9600X, 6코어/12스레드
- Windows 11 Enterprise LTSC
- Ollama 사용, gpt-oss:20b 모델 보유
- OLLAMA_NO_CLOUD=1 설정 선호

**기술 후보**
- 기존 Ollama 상태와 성능을 보존한 채, 별도 폴더/런타임에서 llama.cpp CUDA 빌드와 GGUF 양자화 모델을 비교한다.
- 모델별로 GPU offload layer 수, context length, batch size, KV cache 정밀도, CPU/RAM offload를 단계별 측정한다.
- NVIDIA RTX PC 가이드가 제시하는 Ollama, llama.cpp, TensorRT 계열의 적용 조건을 확인한다.
- TensorRT-LLM / Model Optimizer는 지원 GPU·모델·OS 조합을 확인한 뒤 후보로만 둔다. Linux 우선 도구를 Windows에 무리하게 설치하지 않는다.
- 먼저 inference-only 기준선을 만들고, 학습·미세조정은 VRAM·시간·정확도 비용을 별도 산정한다.

**장점:** 이미 소유한 하드웨어를 활용하므로 추가 현금 지출이 없다. 로컬 비공개 데이터 유지에 가장 유리하다.

**제약/위험:** 양자화는 메모리와 처리량을 개선할 수 있지만 모델 품질 저하 가능성이 있다. 런타임 변경은 CUDA/PyTorch/Ollama/Forge 환경을 손상시킬 수 있으므로 격리 설치와 롤백이 필수다. 추정 성능을 실제 벤치마크처럼 보고하지 않는다.

**판정:** P0. 단, 현재 설치를 덮어쓰지 않는 격리 측정부터.

출처:
- NVIDIA RTX PC inference backends: https://developer.nvidia.com/ai-apps-for-rtx-pcs/inference-backends
- NVIDIA TensorRT-LLM: https://docs.nvidia.com/tensorrt-llm/index.html
- NVIDIA quantization guide: https://github.com/NVIDIA/TensorRT-LLM/blob/main/docs/source/features/quantization.md
- llama.cpp build guide: https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md

### 경로 B — Kaggle / Google Colab 무료 GPU의 임시 배치 연산

**Kaggle**
- 공식 문서는 무료 NVIDIA Tesla P100 GPU 사용을 설명한다.
- 주간 GPU 사용량은 30시간 또는 수요·자원에 따라 그 이상으로 표시된다.
- 바쁜 시간에는 대기열이 발생할 수 있다.
- GPU가 필요한 작업에만 활성화하고, 종료 전 세션을 중지해 낭비를 줄이라고 안내한다.

**Google Colab**
- 무료 GPU는 가용성이 보장되지 않고 사용 제한이 동적으로 변한다.
- GPU 종류, 런타임 수명, idle timeout 등이 변동하며 무료 런타임은 최대 12시간일 수 있다.
- 상시 서비스, 고정 성능, 영속 연산 서버로 취급하지 않는다.

**적합한 작업**
- 공개 벤치마크의 배치 추론
- 모델 양자화 품질 비교
- 공개 데이터셋 전처리
- 짧은 재현 실험 및 평가
- 결과 JSON/로그를 AUREN 연구 산출물로 가져오기

**부적합한 작업**
- 상시 에이전트 호스팅
- 비공개 사용자 대화·가족/건강/금융 자료 처리
- 런타임 디스크를 영구 저장소로 간주
- 무료 GPU가 항상 제공된다고 가정하는 예약 작업

**판정:** P1. 기존 Colab Drive API v2 브리지와 결합할 수 있지만, GPU 세션의 종료/재시작을 정상 상태로 취급하는 체크포인트형 배치만 허용한다. Kaggle과 Colab 계정의 실제 할당량은 로그인 후 UI에서 확인해야 하며 본 조사에서 계정별 quota는 확인하지 않았다.

출처:
- Kaggle Notebooks: https://www.kaggle.com/docs/notebooks
- Kaggle efficient GPU usage: https://www.kaggle.com/docs/efficient-gpu-usage
- Google Colab FAQ: https://research.google.com/colaboratory/faq.html

### 경로 C — Hugging Face ZeroGPU 및 커뮤니티 GPU grant

**확인된 공식 기능**
- 기존 ZeroGPU Spaces는 무료로 이용 가능하다.
- ZeroGPU는 동적 공유 GPU 인프라로, 문서상 RTX Pro 6000 Blackwell 기반 48GB(large) 또는 96GB(xlarge) 구성이 제시된다.
- 무료 개인 계정은 계정 상태 요건(이메일 인증 및 계정 30일 이상 등)을 충족하면 최대 2개 ZeroGPU Space를 호스팅할 수 있다.
- 무료 사용자의 일일 GPU quota가 존재하며 정확한 잔여량은 계정별 quota 도구로 확인한다.
- Hugging Face의 공개 skills 문서에는 공개 연구·교육·취미 프로젝트를 위한 커뮤니티 GPU grant 절차가 기술되어 있다. 무료 ZeroGPU 슬롯을 모두 썼거나 ZeroGPU로 처리할 수 없는 공개 데모 등 제한된 상황에서 신청한다.

**적합한 작업**
- 공개 AUREN 데모
- 민감정보가 없는 공개 모델 평가 UI
- 공개 연구 재현 앱
- 공개 코드·데이터·방법론을 제공하는 데모

**부적합한 작업**
- 비공개 AUREN DB나 사적 대화의 추론
- private/closed-source 전용 앱에 대한 grant 신청
- 무료 quota를 상시 GPU 서버로 간주
- 신청 승인을 이미 받은 것처럼 보고

**판정:** P1. 무료 ZeroGPU로 공개 데모를 먼저 구성할 수 있는지 조사한다. GPU grant는 공개 Space가 실제로 빌드되고 유효한 연구/교육 사용 사례를 갖춘 후에만 신청 후보가 된다. 본 작업에서는 Space 생성·게시·grant 신청을 하지 않았다.

출처:
- ZeroGPU docs: https://huggingface.co/docs/hub/main/spaces-zerogpu
- ZeroGPU quota CLI: https://huggingface.co/docs/huggingface_hub/package_reference/cli
- Community GPU grant procedure (Hugging Face skills repository): https://github.com/huggingface/skills/blob/main/skills/huggingface-spaces/references/grants.md

### 경로 D — 자원 공유형 분산 추론(Petals 계열)

**연구 근거**
- NeurIPS 2023 논문은 불안정하고 지리적으로 분산된 자원으로 대형 모델을 추론·미세조정하는 Petals 방식을 제시했다.
- 논문은 참여 장치의 이탈을 견디는 분할·로드밸런싱 기법을 연구했다.
- 이 방식은 단일 GPU의 VRAM 한계를 넘어서는 연구 가치가 있다.

**중대한 반증/위험**
- Petals 보안 문서는 공개 swarm의 원격 피어가 입력 텐서 및 출력에 접근하거나 결과를 조작할 가능성이 있으므로 민감정보를 보내지 말라고 명시한다.
- 2026년의 후속 연구는 Petals 저장소가 최근 2년간 유지보수되지 않았고 최신 NVIDIA CUDA에서 바로 빌드되지 않았다고 보고한다. 이 결과는 모든 포크/수정판이 동작하지 않는다는 뜻은 아니지만 현재 운영 적합성을 크게 낮춘다.
- 자원 공급자와 피어의 신뢰성, 지연시간, 가용성, 모델 라이선스, 데이터 노출을 별도 검증해야 한다.

**판정:** 기본 실행 경로에서 제외. 공개 데이터로 한정한 기술 검증 후보로만 보존한다. 사용자 비공개 데이터 처리, 장기 운영, 신뢰할 수 없는 피어에 대한 접근 허용은 금지한다. 현 시점에서 Petals 설치·실행을 권고하지 않는다.

출처:
- NeurIPS 2023 paper: https://proceedings.neurips.cc/paper_files/paper/2023/hash/28bf1419b9a1f908c15f6195f58cb865-Abstract.html
- Petals security/privacy: https://github.com/bigscience-workshop/petals/wiki/Security,-privacy,-and-AI-safety
- 2026 maintenance warning in research paper: https://www.mdpi.com/1424-8220/26/21/6976

### 경로 E — 기관 연구 크레딧 및 오픈소스 커뮤니티 지원

**Google Cloud Research Credits**
- 대한민국은 대상 국가 목록에 포함된다.
- 그러나 지원자는 공인된 고등교육기관 또는 적격 비영리 연구기관 소속 교수, 박사과정 학생, 박사후 연구자여야 한다.
- 일반 대학원생은 박사과정이 아니면 자격이 없다고 FAQ가 명시한다.
- 기관·프로젝트 정보, 연구 제안서, 비용 산정, Billing Account 등의 제출 요건이 있다.
- 크레딧은 비양도성이고 상업적 용도에 쓸 수 없으며 만료 및 후속 비용 계획을 고려해야 한다.

**AWS Cloud Credit for Research**
- 공인 연구기관의 전임 교수·연구원 또는 등록 대학원/박사후/박사과정 학생이 대상이다.
- 일반 개인 독립연구자는 현재 확인된 자격에 해당하지 않는다.
- 유한한 연구 프로젝트, 재현 가능한 공유 산출물 등이 요구되며 상시 운영비 지원과는 다르다.
- 크레딧 소진/만료 후 실제 과금이 시작될 수 있으므로 Billing Alert와 비용 통제가 필요하다.

**Hugging Face Community GPU grant**
- 공개 연구 데모·교육 도구·오픈소스 프로젝트가 더 직접적인 후보이다.
- 공개 Space 구축과 사용 사례 설명이 선행되어야 하며 승인 전 GPU가 배정된 것으로 계산하지 않는다.

**NVIDIA Inception**
- 무료 프로그램이나 공식 기업 설립, 웹사이트, 10년 미만 기업, 실제 운영 중인 창업자 등 기업 요건이 있다.
- 현재 개인 연구 계정에 바로 적용되는 일반 GPU 크레딧으로 간주할 수 없다.

**판정:** 개인 자격으로 Google/AWS 학술 크레딧을 신청하는 것은 현재 확인된 자격 요건과 맞지 않는다. 허위 기관 소속·학생 신분·법인 지위로 신청하지 않는다. 실질적인 대학/비영리 연구기관 공동연구가 성립하면 기관의 공식 절차로 재검토한다. 현시점 현실적인 비기관 경로는 공개 AUREN 데모를 통한 Hugging Face 커뮤니티 GPU grant 가능성 조사다.

출처:
- Google research credit eligibility: https://support.google.com/google-cloud-higher-ed/answer/10324705
- Google research credits: https://edu.google.com/programs/credits/research/
- AWS Cloud Credit for Research FAQ: https://aws.amazon.com/government-education/research-and-technical-computing/cloud-credit-for-research/faqs/
- NVIDIA Inception eligibility: https://www.nvidia.com/en-us/startups/

## 3. 독립 재검수 5회

각 검수는 서로 다른 실패 유형을 겨냥한다. 다섯 번의 검수는 다섯 개의 자원 경로를 반복해서 칭찬하는 절차가 아니다.

### 검수 1 — 1차 출처·자격·쿼터 검수
- Kaggle 무료 GPU는 공식 문서에 명시되어 있으나 대기열과 주간 quota가 존재한다.
- Colab 무료 GPU는 동적 제한, 비보장 가용성, 최대 12시간 제한이 명시되어 있다.
- ZeroGPU는 무료 이용과 일일 quota, 계정 요건을 문서화한다.
- Google/AWS 연구 크레딧은 기관 소속 자격이 명확하다.
- 결론: 무료 자원은 유효하지만 상시/보장 연산량이 아니다. 개인 연구자 자격을 과장하지 않는다.

### 검수 2 — 학술 근거·기술 재현성 검수
- Petals는 NeurIPS 2023의 동료심사 논문 근거가 있다.
- 다만 논문의 당시 성능 결과는 현재 운영 상태·현재 모델·현재 CUDA에서의 재현을 보장하지 않는다.
- llama.cpp와 TensorRT-LLM은 공식 소스/문서가 존재하지만, 모델·GPU·OS별 실측 없이는 성능 개선 수치를 선언할 수 없다.
- 결론: 학술적 가능성과 2026년 운영 적합성을 분리한다. 벤치마크 전 성능 향상은 UNKNOWN.

### 검수 3 — 보안·개인정보·법적 조건 검수
- 공개 분산 swarm에는 입력 데이터 노출 및 결과 변조 위험이 있다.
- 클라우드 노트북과 Space는 외부 사업자의 실행환경이므로 비공개 DB, 대화 내보내기, OAuth 토큰, 개인 식별 정보를 올리지 않는다.
- GPU 자원을 계정·조직의 약관과 quota를 우회해 확보하거나, 여러 계정으로 제한을 회피하거나, 타인의 장비를 동의 없이 사용하지 않는다.
- 크레딧은 양도·판매·상업적 사용 제한 및 만료 조건을 확인한다.
- 결론: 공개·합성 데이터만 외부 임시 GPU로 보낸다. 개인 데이터는 승인된 로컬/사설 인프라에 한정한다.

### 검수 4 — 사용자 실장비·비용·운영 현실성 검수
- 현재 알려진 RTX 5070 Ti 16GB와 RAM 64GB는 로컬 추론 최적화를 우선 시험할 충분한 근거다. 실제 성능/전력/온도/VRAM 사용량은 다시 측정해야 한다.
- 무료 GPU는 매일 동일하게 제공되지 않으므로 작업 큐는 재시도·중단·체크포인트를 지원해야 한다.
- 기존 Drive API v2 브리지가 영속 저장 역할을 하므로 임시 GPU 런타임에 영속 DB를 두지 않는다.
- 유료 GPU는 사용자 동의 없이 시작하지 않는다. 결제 수단 등록도 하지 않는다.
- 결론: 현금 지출 0원 조건에서 로컬 우선 + 무료 임시 GPU 보조가 가장 현실적이다.

### 검수 5 — AUREN 중복·연속성·실행 가능성 검수
- 이미 Colab Drive v1/v2, SQLite schema v5, execution ledger, PR #150, PR #155가 존재한다.
- 새 DB·새 agent framework·새 persistence layer를 만들 필요가 없다.
- GitHub는 공개 코드/연구 문서만 보존하고 개인 SQLite DB는 Drive에 둔다.
- PR Draft는 main 통합을 뜻하지 않는다. 외부 read-back, CI, 로컬 벤치마크가 각각 별도 상태로 기록되어야 한다.
- 컨텍스트 복구는 AUREN의 기존 실행 원장과 체크포인트를 재사용한다.
- 결론: 본 문서는 연구 문서 1개로 제한하고, 후속 구현은 측정 결과를 근거로 별도 승인한다.

## 4. 통합 아키텍처 판단

### 작업 분류 및 라우팅

| 작업 종류 | 기본 연산 위치 | 외부 GPU 사용 |
|---|---|---|
| 비공개 대화/개인 데이터 검색 | 로컬 Ollama + AUREN SQLite | 금지 |
| 공개 코드·논문 조사 | 로컬/현재 ChatGPT 웹 조사 | 공개 데이터만 |
| 공개 모델 벤치마크 | 로컬 우선, 부족 시 Kaggle/Colab | 허용 |
| 공개 연구 데모 | Hugging Face ZeroGPU | 허용 |
| 대형 모델 분산 추론 | Petals 등 연구 후보 | 현재 보류 |
| 학술기관 연구 프로젝트 | 승인된 기관 클라우드 | 기관 자격·승인 후 |
| AUREN 장기 기억/원장 | SQLite + Drive API v2 + GitHub 소스 | 임시 GPU와 분리 |

### 권장 실행 순서
1. 현재 로컬 GPU baseline 측정.
2. 동일한 공개 테스트셋으로 llama.cpp CUDA/GGUF 설정을 별도 경로에서 비교.
3. 품질 저하 없는 최적 설정만 선택.
4. 긴 배치 실험을 Kaggle/Colab으로 분리하고 checkpoint + Drive API v2 snapshot을 사용.
5. 공개 데모가 실제로 필요할 때 ZeroGPU Space를 만들고 커뮤니티 grant를 검토.
6. 기관 자격이 생기거나 실제 협력기관이 참여할 때 연구 크레딧 재평가.
7. Petals는 유지보수 상태와 프라이버시 위험이 해결될 때까지 채택 보류.

## 5. 성능·비용 검증 프로토콜

### 로컬 기준선 측정값
- model_id, model_hash, quantization
- runtime/version, driver/CUDA, OS
- prompt_tokens, output_tokens
- time_to_first_token_ms
- generation_tokens_per_second
- total_latency_ms
- peak_vram_mb, peak_ram_mb
- GPU utilization, CPU utilization
- power_watt 및 temperature (수집 가능할 때만)
- task correctness / benchmark score
- run_count, median, p95, variance
- exact command/config hash

### 비교 규칙
- 같은 모델 계열, 같은 prompt, 같은 context, 같은 output length, 같은 데이터셋 사용.
- 워밍업과 측정 실행을 분리한다.
- 최소 5회 반복하고 중앙값과 분산을 보고한다.
- 품질 점수가 기준 대비 허용 범위 밖으로 하락하면 속도 개선이 있어도 채택하지 않는다.
- 모델·런타임·GPU가 다르면 단순 tokens/s를 직접 비교하지 않는다.
- 외부 GPU에서 얻은 결과는 공급자, GPU 유형, quota, 세션 길이, 환경 버전을 기록한다.
- 측정하지 않은 값은 UNKNOWN, 실행하지 않은 항목은 NOT_RUN으로 남긴다.

### 성공 기준
- 기존 로컬 환경 비파괴
- 외부 GPU 사용 비용 0원
- 비공개 데이터 외부 전송 0건
- 결과 해시/모델 버전/환경 재현 가능
- 기준선 대비 성능·품질 변화 수치 확보
- Drive 원격 read-back 및 SHA-256 일치
- 실패 세션을 재시작해도 중복 작업/데이터 손실 없음

## 6. 현재 실행 상태

| 항목 | 상태 |
|---|---|
| GitHub main/README/AGENTS/Colab 브리지 원격 조회 | OBSERVED |
| 다섯 자원 경로 조사 | RESEARCHED |
| 독립 재검수 5회 | COMPLETED_AS_DOCUMENT_REVIEW |
| 로컬 RTX 5070 Ti 재측정 | NOT_RUN |
| llama.cpp 격리 설치/벤치마크 | NOT_RUN |
| Kaggle/Colab 계정별 quota 확인 | NOT_RUN |
| Hugging Face 계정 quota 확인 | NOT_RUN |
| 공개 ZeroGPU Space 생성 | NOT_RUN |
| GPU community grant 신청 | NOT_RUN |
| Google/AWS 기관 크레딧 신청 | NOT_ELIGIBLE_AS_INDEPENDENT_APPLICANT_BASED_ON_PUBLISHED_RULES |
| Petals 현행 설치/빌드 재현 | NOT_RUN; ADOPTION_DEFERRED |
| 사용자 PC 설정 변경 | NONE |
| 유료 서비스/결제수단/크레딧 구매 | NONE |
| main 변경 | NONE |

## 7. 미확인·실패·후속 질문

- RTX 5070 Ti의 현재 드라이버/CUDA/런타임 조합에서 llama.cpp의 실제 토큰 처리량과 VRAM 사용량은 측정하지 않았다.
- GPT-OSS 20B의 최적 GGUF 양자화 수준과 정확도 변화는 측정하지 않았다.
- Kaggle/Colab/HF 계정별 잔여 quota는 계정 로그인 없이 확인할 수 없으므로 UNKNOWN.
- ZeroGPU 공개 Space의 실제 동시성, 대기시간, 일일 GPU초는 계정·수요에 따라 달라질 수 있다.
- Hugging Face community grant의 승인 여부·처리시간은 보장되지 않는다.
- 기관 크레딧은 현재 개인 자격으로 직접 신청 가능한 것으로 간주하지 않는다.
- Petals의 2026년 유지보수 경고는 후속 논문 한 건에 기반한다. 저장소 활동/릴리스/이슈를 추가 점검해야 하며, 현재 운영 가능성을 확인한 것으로 표현하지 않는다.
- AMD Developer Program, Hanzo grant 등은 이번 우선순위에서 제외했다. 무료 혜택의 실제 크기, 지역/계정 자격, 개인정보·서비스 조건을 추가로 독립 검증하기 전에는 권장 자원으로 취급하지 않는다.

## 8. 다음 세션 복구 체크포인트

다음 작업은 이 문서와 PR 상태를 먼저 원격 재조회한다.

1. 이 브랜치의 최신 commit SHA와 문서 blob SHA를 확인한다.
2. PR 상태와 CI 결과를 확인한다.
3. main에 새로 병합된 연산·로컬 assistant·Colab 관련 작업이 있는지 확인한다.
4. 로컬 PC 인벤토리를 읽기 전용으로 다시 측정한다. 기존 설치/모델 디렉터리는 변경하지 않는다.
5. 측정 스크립트는 공개 프롬프트/합성 데이터만 사용하고, 별도 디렉터리에서 실행한다.
6. 첫 실험은 기존 Ollama 기준선과 격리 llama.cpp 후보 비교로 제한한다.
7. 결과를 AUREN 실행 원장에 기록하고, 문서에 실험 ID·해시·환경·실패 원인을 추가한다.
8. 유료 자원, 공개 게시, 계정 권한 변경, 외부 데이터 업로드, 사용자 PC 변경은 별도 명시적 승인 전까지 수행하지 않는다.

## 9. 최종 결론

현재 가장 효율적이고 안전한 확장 전략은 **로컬 RTX 5070 Ti 최적화 + 무료 임시 GPU 배치 연산 + 기존 Drive API v2 영속성**의 조합이다.

Hugging Face ZeroGPU는 공개 데모에 대한 확장 경로로 보존한다. 기관 크레딧은 현재 개인 자격과 맞지 않으므로 협력기관이 실제로 존재할 때만 재검토한다. Petals는 연구적으로 흥미롭지만 유지보수 및 프라이버시 근거 때문에 운영 채택을 보류한다.

이 연구는 연산 인프라 확보나 성능 향상을 완료한 것이 아니다. **법적으로 이용 가능한 경로와 검증된 제약을 분리하고, 다음 실험을 재현 가능하게 시작할 수 있는 연구 기준선을 만든 것**이다.


## 10. 명시적 데이터 경계

- 비공개 사용자 데이터 처리: 로컬 승인 환경에서만 수행한다. 공개 Kaggle/Colab/ZeroGPU/공개 분산 swarm에는 전송하지 않는다.
- 외부 GPU 작업 입력은 공개 라이선스가 확인된 데이터 또는 개인정보가 전혀 없는 합성 데이터로 제한한다.
- 비공개 대화 내보내기, SQLite 원장, Drive 스냅샷, 가족·건강·금융 정보, 인증 토큰 및 쿠키는 GitHub 공개 브랜치와 외부 GPU 런타임에 업로드하지 않는다.
- 공개 GPU에 업로드하기 전 파일 목록·메타데이터·로그에 비밀정보가 포함되지 않았는지 별도 검사한다.
- 데이터 경계 검증이 실패하거나 확인할 수 없으면 외부 GPU 작업은 HOLD 처리한다.


## 11. 후속 실행 준비: 읽기 전용 로컬 인벤토리

- 스크립트: `tools/diagnostics/READ_ONLY_LOCAL_GPU_INVENTORY.ps1`
- 목적: Windows PC의 OS/build, CPU, RAM, C: 여유 공간, NVIDIA GPU/VRAM/드라이버/현재 사용량, Ollama 버전·모델 목록, Python/Git 버전을 읽기 전용으로 수집한다.
- 설계 제한: 설치·설정 변경·외부 네트워크 요청·파일 쓰기·업로드 없음. 단, Ollama CLI는 기존 로컬 데몬에 loopback(localhost) 조회를 수행할 수 있다. 호스트명, 사용자명, 시리얼, IP, 자격증명, 토큰, 쿠키, 대화 기록은 수집하지 않는다.
- Ollama의 `list` 명령은 기존 로컬 Ollama 데몬에 조회를 수행할 수 있다. 데몬이 꺼져 있으면 해당 항목은 비어 있을 수 있다.
- 실행 방법(사용자 PC에서 직접): 저장소 브랜치의 스크립트를 내려받은 뒤 PowerShell에서 `./READ_ONLY_LOCAL_GPU_INVENTORY.ps1` 실행. 실행 정책에 의해 차단되면 정책을 변경하지 말고 결과를 공유해 별도 판단한다.
- 출력은 JSON이며, 외부 전송이나 자동 업로드를 하지 않는다. 공유 전 사용자가 내용을 검토하고 민감정보가 없는지 확인한다.
- 이 세션은 사용자의 Windows PC에서 스크립트를 실행하지 않았다. 실제 하드웨어 재측정 상태는 NOT_RUN이다.
