# Windows 개발 환경 세팅 (한국어 · RTX 3070 8GB 기준)

이 문서는 **소스 코드를 고치면서 개발**하려는 사람을 위한 Windows 네이티브 세팅 가이드입니다.
앱을 쓰기만 할 거라면 [Native Windows](windows-native.md) 설치기를 쓰면 됩니다.

기준 PC: Windows 10/11 x64, NVIDIA RTX 3070 (VRAM 8GB), RAM 16GB 이상.

## 빠른 시작 (스크립트)

PowerShell을 **일반 권한**으로 열고 실행합니다. Build Tools 설치 때만 UAC 창이 뜹니다.

```powershell
git clone https://github.com/ryusiwoo0112/OpenJarvis.git $HOME\dev\OpenJarvis
cd $HOME\dev\OpenJarvis
Set-ExecutionPolicy -Scope Process Bypass
.\deploy\windows\setup-dev-ko.ps1
```

git이 아직 없다면 `winget install Git.Git` 를 먼저 실행하고 새 창을 여세요.
스크립트는 여러 번 실행해도 안전합니다. 이미 설치된 것은 건너뜁니다.

| 옵션 | 설명 |
|---|---|
| `-Model qwen3.5:4b` | 받을 Ollama 모델 변경 (기본 `qwen3.5:9b`) |
| `-SkipSpeech` | 음성(STT/TTS), FFmpeg, CUDA 라이브러리 생략 |
| `-SkipFrontend` | Node.js 와 `npm install` 생략 |
| `-SkipModel` | 모델 다운로드 생략 |
| `-SkipConfig` / `-ForceConfig` | 설정 파일 생성 생략 / 기존 파일을 백업하고 덮어쓰기 |
| `-From 7` | 중간에 실패했을 때 그 단계부터 다시 실행 (1·3단계 확인은 항상 실행) |

설치가 끝나면 **새 PowerShell 창**에서 확인합니다.

```powershell
cd $HOME\dev\OpenJarvis
uv run jarvis doctor     # 환경 점검
uv run jarvis chat       # 터미널 한국어 대화
uv run jarvis gui        # 브라우저 UI (API :8000 + Vite :5173)
```

단계별 실행·테스트 순서는 [실행 및 테스트 순서](windows-run-test-ko.md)를 보세요.

## 설치되는 것과 이유

저장소의 실제 요구사항(`pyproject.toml`, `rust/rust-toolchain.toml`, `frontend/package.json`)에 맞췄습니다.

| 도구 | winget ID | 왜 필요한가 |
|---|---|---|
| Git | `Git.Git` | 소스 관리. 버전은 git 태그에서 계산됨 (hatch-vcs) |
| uv | `astral-sh.uv` | Python 패키지/가상환경 관리. Python 3.12도 uv가 직접 받음 |
| Rustup | `Rustlang.Rustup` | 필수 Rust 확장(`openjarvis-rust`, Rust **1.89**)과 Tauri 빌드 |
| VS 2022 Build Tools (C++) | `Microsoft.VisualStudio.2022.BuildTools` | Rust의 MSVC 링커(`link.exe`). 없으면 `uv sync`가 실패 |
| Node.js LTS | `OpenJS.NodeJS.LTS` | React 프런트엔드 (**Node 22.22 이상**) |
| FFmpeg | `Gyan.FFmpeg` | 음성 파일 변환 |
| Ollama | `Ollama.Ollama` | 로컬 LLM 실행 (CUDA 자동 사용) |

Python은 따로 설치하지 않아도 됩니다. `uv sync --python 3.12` 가 프로젝트 전용 `.venv` 를 만듭니다.
Python 3.14는 numpy Windows 휠이 없어 지원하지 않습니다 (`requires-python = ">=3.11,<3.14"`).

스크립트가 실행하는 동기화 명령은 다음과 같습니다.

```powershell
uv sync --python 3.12 --extra dev --extra server --extra desktop --extra speech --group desktop-native
```

`--group desktop-native` 가 Rust 확장을 소스에서 빌드합니다. 첫 빌드는 5~10분 걸립니다.

## 8GB VRAM에 맞는 한국어 모델

`korean` 프리셋의 기본값인 EXAONE 4.0 32B(Q4_K_M)는 VRAM이 약 20GB 필요해서 RTX 3070에는 올라가지 않습니다.
8GB에서는 다음을 권장합니다. (비상업 프로젝트이므로 라이선스보다 성능 우선)

| 용도 | 모델 | 크기 | 비고 |
|---|---|---|---|
| **기본 (권장)** | `qwen3.5:9b` (Ollama) | 약 6.6GB | 8GB에 전부 올라가는 모델 중 다국어/한국어 성능 최상위권. 약 30~40 tok/s |
| 가볍고 빠르게 | `qwen3.5:4b` (Ollama) | 약 3.4GB | 컨텍스트를 길게 쓰거나 STT도 GPU에 올리고 싶을 때 |
| 한국어 특화 초경량 | EXAONE 4.0 1.2B (llama.cpp) | 약 1GB | 한국어 자연스러움은 좋지만 추론력은 약함 |
| 고성능 (RAM 32GB+) | EXAONE 4.0 32B Q4_K_M, 일부 GPU 오프로드 | 약 20GB | 품질 최고, 속도는 초당 몇 토큰 수준 |

참고 사항:

- **Qwen3.5는 thinking(추론 모드)을 꺼야 한국어 답이 잘 나옵니다.** 한국어 벤치마크(KBS)에서 기본 thinking 모드는 영어 추론만 길게 하다 답을 못 내는 경우가 많았습니다. OpenJarvis의 Ollama 엔진은 기본으로 `think: false` 를 보내므로 따로 설정할 필요는 없습니다.
- Gemma 4 12B(QAT Q4, 약 6.6GB)도 다국어 성능이 좋지만 8GB에서는 컨텍스트 여유가 거의 없습니다.
- 모델 비교는 `korean_nlu` 평가셋(관용구·존댓말·구어체)으로 직접 돌려 보고 고르는 것을 권합니다.

### llama.cpp로 EXAONE 돌리기 (선택)

Ollama 대신 llama.cpp를 쓰려면 [llama.cpp 릴리스](https://github.com/ggml-org/llama.cpp/releases)에서
`llama-*-bin-win-cuda-12.*-x64.zip` 과 `cudart-llama-bin-win-cuda-12.*-x64.zip` 을 받아 같은 폴더에 풉니다.

```powershell
uv run hf download LGAI-EXAONE/EXAONE-4.0-1.2B-GGUF EXAONE-4.0-1.2B-Q4_K_M.gguf chat_template.jinja --local-dir models
.\llama-server.exe -m models\EXAONE-4.0-1.2B-Q4_K_M.gguf -c 16384 -fa -ngl 99 `
    --jinja --chat-template-file models\chat_template.jinja --port 8080 -a LGAI-EXAONE/EXAONE-4.0-1.2B
```

llama.cpp는 b5932 이상이어야 EXAONE 4.0을 지원합니다. 드라이버가 CUDA 13을 지원하면 `cuda-13.*` 빌드를 써도 됩니다.

설정은 `[engine] default = "llamacpp"`, `[intelligence] default_model = "LGAI-EXAONE/EXAONE-4.0-1.2B"` 로 바꿉니다.
32B를 RAM과 나눠 쓰려면 `-ngl` 을 20~25 정도로 낮춰 VRAM 8GB 안에 맞추세요.

## 생성되는 설정 (`~/.openjarvis/config.toml`)

```toml
[engine]
default = "ollama"

[intelligence]
default_model = "qwen3.5:9b"

[system_prompt]          # 한국어 프롬프트 PR 병합 후 적용
language = "ko"
timezone = "Asia/Seoul"

[speech]
language = "ko"
model = "large-v3-turbo"
device = "cpu"           # LLM이 VRAM을 거의 다 쓰므로 STT는 CPU int8
compute_type = "int8"
```

**VRAM 배분이 핵심입니다.** `qwen3.5:9b` 가 약 6.6GB, Windows 화면이 0.5~1GB를 쓰므로
Whisper `large-v3-turbo`(GPU에서 약 1GB 이상)까지 올리면 넘칩니다. 그래서 기본은 STT를 CPU에서 돌립니다.
`qwen3.5:4b` 를 쓴다면 `device = "cuda"`, `compute_type = "int8_float16"` 으로 바꿔 STT도 GPU에서 돌릴 수 있습니다.

## 음성 (STT / TTS)

- **STT**: faster-whisper. 한국어는 `base`/`small` 인식률이 낮아 `large-v3-turbo` 를 씁니다.
  GPU로 돌리려면 CUDA 12용 cuBLAS와 cuDNN 9 DLL이 PATH에 있어야 합니다. 스크립트가 NVIDIA pip 휠
  (`nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`)을 `.venv` 에 설치하고 그 `bin` 폴더를 사용자 PATH에 추가한 뒤
  tiny 모델로 GPU 동작을 확인합니다. CUDA Toolkit을 따로 설치할 필요는 없습니다.
- **TTS**: 기본 Kokoro에는 한국어가 없습니다. 한국어 음성은 MeloTTS 백엔드(한국어 음성 PR)를 씁니다.

```powershell
uv pip install git+https://github.com/myshell-ai/MeloTTS.git
uv run python -m unidic download
```

MeloTTS는 `transformers==4.27.4` 등 오래된 버전을 고정하고 있어 프로젝트 의존성과 충돌할 수 있습니다.
설치가 실패하거나 다른 기능이 깨지면 우선 OpenAI/ElevenLabs TTS로 대체하고 알려 주세요. (Windows에서 아직 검증되지 않음)

## 프런트엔드 / 데스크톱 앱

```powershell
uv run jarvis gui                 # 가장 간단: API 서버 + Vite 개발 서버 + 브라우저
# 또는 따로:
uv run jarvis serve               # API (http://127.0.0.1:8000)
cd frontend; npm run dev          # UI (http://localhost:5173)
cd frontend; npm run tauri dev    # Tauri 데스크톱 창 (WebView2 필요, Windows 11엔 기본 포함)
```

## 개발 명령

```powershell
uv run maturin develop --manifest-path rust/crates/openjarvis-python/Cargo.toml   # Rust 확장 재빌드
uv run pytest tests/ -n auto -q -m "not live and not cloud and not hub"
uv run ruff check src/ tests/; uv run ruff format src/ tests/
```

`make` 는 Windows에 기본으로 없으므로 위 명령을 직접 씁니다 (`Makefile` 과 같은 내용).

## 문제 해결

| 증상 | 해결 |
|---|---|
| `error: linker 'link.exe' not found` | Visual Studio Installer → Build Tools 수정 → "C++를 사용한 데스크톱 개발" 선택 |
| 스크립트 실행이 막힘 | `Set-ExecutionPolicy -Scope Process Bypass` 후 다시 실행 |
| 설치 직후 `uv`/`cargo` 명령을 못 찾음 | 새 PowerShell 창을 열기 (PATH 갱신) |
| `Could not locate cudnn_ops64_9.dll` | 새 창에서 다시 시도. 그래도 안 되면 `[speech] device = "cpu"` 또는 [Purfview whisper-standalone-win](https://github.com/Purfview/whisper-standalone-win) 의 CUDA 라이브러리를 PATH 폴더에 복사 |
| 대화가 느리고 GPU 사용률이 낮음 | `ollama ps` 에서 PROCESSOR가 `100% GPU` 인지 확인. CPU가 섞였으면 더 작은 모델이나 짧은 컨텍스트 사용 |
| 한글이 깨져 보임 | Windows Terminal 사용 권장. 구형 콘솔은 `chcp 65001` |
| `npm error code EBADENGINE` (node/npm 버전) | frontend는 Node 22.22 이상, npm 11.19 이상을 요구합니다 (`engine-strict`). 스크립트가 Node를 최신 LTS로 올리고, npm이 낮으면 `npx npm@11.19.0 install` 로 설치합니다. 수동으로는 `winget upgrade OpenJS.NodeJS.LTS` 후 새 창에서 `-From 7` |
| `ollama pull` 이 중간에 실패 | 받은 부분은 이어받습니다. 스크립트가 5번까지 재시도하고, 그래도 안 되면 `ollama pull qwen3.5:9b` 를 직접 다시 실행. 모델이 "requires a newer version" 이라고 하면 `winget upgrade Ollama.Ollama` |
| 나중에 `uv sync` 를 다시 했더니 STT가 CPU로 돌아감 | `uv sync` 는 lock에 없는 패키지(cuBLAS/cuDNN 휠)를 지웁니다. 같은 옵션으로 동기화한 뒤 `-From 6` 으로 6단계를 다시 실행 |
| `huggingface_hub ... symlinks` 경고 | 동작에는 문제 없음. 디스크를 아끼려면 Windows 설정 → 개발자 모드 켜기 |
| `npm install` 중 경로 길이 오류 | `git config --global core.longpaths true` 및 저장소를 짧은 경로(예: `C:\dev`)에 클론 |
