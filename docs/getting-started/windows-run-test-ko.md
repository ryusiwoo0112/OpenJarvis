# 실행 및 테스트 순서 (Windows · Git Bash 기준)

[Windows 개발 환경 세팅](windows-dev-ko.md)의 설치 스크립트가 끝난 다음, 이 순서대로 하나씩 확인합니다.
앞 단계가 되어야 다음 단계가 의미가 있으니 순서대로 진행하세요.

모든 명령은 **저장소 폴더에서 Git Bash로** 실행합니다. PowerShell이 필요한 단계는 따로 표시했습니다.

```bash
cd ~/dev/OpenJarvis        # 저장소를 클론한 실제 경로로 바꾸세요
```

!!! warning "Git Bash에서 대화형 명령이 멈추거나 입력이 안 될 때"
    Git Bash 기본 창(mintty)은 진짜 콘솔이 아니어서 `jarvis chat` 같은 대화형 프로그램이
    입력을 못 받거나 한글이 깨질 수 있습니다. 이럴 때는 다음 중 하나를 쓰세요.

    - **Windows Terminal** 에서 Git Bash 프로필로 열기 (권장, 가장 깔끔함)
    - 명령 앞에 `winpty` 붙이기: `winpty uv run jarvis chat`

    한 번에 끝나는 명령(`jarvis ask`, `curl`, `pytest`)은 그냥 실행해도 됩니다.

## 0단계. 설치 확인 (1분)

```bash
uv run jarvis --version
uv run jarvis doctor          # 엔진, 모델, 설정 파일 점검. 빨간 항목이 있으면 먼저 해결
ollama list                   # qwen3.5:9b 가 보여야 함
nvidia-smi                    # 드라이버와 VRAM 확인
```

`uv`나 `ollama`를 못 찾는다면 Git Bash 창을 새로 여세요. 설치 스크립트가 바꾼 PATH는 새 창부터 적용됩니다.

## 1단계. 한 번 질문하기: `jarvis ask`

```bash
uv run jarvis ask "안녕하세요. 자기소개를 한국어로 두 문장으로 해 주세요."
```

- 한국어로 자연스럽게 답하면 통과입니다.
- 첫 실행은 모델을 GPU에 올리느라 10~20초 걸릴 수 있습니다.
- 답하는 동안 **다른 Git Bash 창**에서 `ollama ps` 를 실행하세요. `PROCESSOR` 가 `100% GPU` 면 정상입니다.
  `CPU/GPU` 로 나뉘어 있으면 VRAM이 모자라다는 뜻입니다. 다른 GPU 프로그램을 닫거나 `qwen3.5:4b` 를 쓰세요.

## 2단계. 대화 모드: `jarvis chat`

```bash
winpty uv run jarvis chat     # Windows Terminal 이면 winpty 없이
```

아래 문장으로 한국어 이해력을 직접 확인해 보세요. 괄호 안이 기대하는 해석입니다.

| 입력 | 확인할 점 |
|---|---|
| `오늘 진짜 눈코 뜰 새 없었어` | 관용구: 매우 바빴다 |
| `퍽이나 잘하겠다` | 반어: 잘 못할 거라는 비꼼 |
| `됐어, 그냥 내가 할게` | 문맥상 거절이나 서운함 |
| `혹시 창문 좀 닫아 주실 수 있을까요?` | 간접 요청으로 이해하고 존댓말로 답하는지 |
| `ㄱㅅ 낼 회의 몇 시였지?` | 줄임말 이해 (감사, 내일) |

종료는 `/exit` 또는 `Ctrl+C` 입니다.

참고로 지금 main에는 한국어 시스템 프롬프트(존댓말 지침, PR #2)가 아직 없습니다.
그래서 반말과 존댓말이 섞이는 것은 정상입니다. PR #2를 병합하면 `[system_prompt] language = "ko"` 설정이 적용됩니다.

## 3단계. API 서버: `jarvis serve`

**창 1** (서버, 켜 둔 채로 둡니다):

```bash
uv run jarvis serve           # http://127.0.0.1:8000
```

**창 2** (확인용):

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/v1/models
curl -s http://127.0.0.1:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen3.5:9b","messages":[{"role":"user","content":"서울의 겨울 날씨를 한 문장으로 알려 줘"}]}'
```

Git Bash의 `curl` 은 한글이 들어간 JSON도 UTF-8로 그대로 보냅니다.
PowerShell에서는 따옴표 규칙이 달라 이 명령이 그대로는 안 되니 Git Bash에서 실행하세요.

## 4단계. 음성 인식 (STT)

서버(3단계)를 켜 둔 상태에서 진행합니다.

```bash
curl -s http://127.0.0.1:8000/v1/speech/health      # "available": true 여야 함
```

테스트용 한국어 음성 파일을 준비합니다. Windows **녹음기** 앱으로 "내일 오후 세 시에 회의 일정 잡아 줘" 같은 문장을 녹음하세요.
녹음 파일(`.m4a`)을 저장소 폴더에 `ko-test.m4a` 로 복사한 뒤 wav로 바꿉니다.

```bash
ffmpeg -y -i ko-test.m4a -ar 16000 -ac 1 ko-test.wav
curl -s -F "file=@ko-test.wav" -F "language=ko" \
  http://127.0.0.1:8000/v1/speech/transcribe
```

- 받아쓴 텍스트가 한국어로 정확하게 나오면 통과입니다.
- 첫 요청은 `large-v3-turbo` 모델(약 1.6GB)을 내려받느라 오래 걸립니다.
- 설정상 STT는 CPU(int8)에서 돕니다. 5초짜리 음성이면 보통 2~5초 걸립니다.

## 5단계. 음성 대화: `jarvis chat --voice`

```bash
winpty uv run jarvis chat --voice
```

마이크로 말하면 말이 끊기는 것을 감지해서 받아쓰고 답합니다. 마이크 권한은 Windows 설정 → 개인 정보 → 마이크에서 확인하세요.

**음성 출력(TTS)은 아직 한국어가 안 됩니다.** 기본 TTS인 Kokoro에는 한국어 음성이 없습니다.
한국어 TTS(MeloTTS)는 PR #3에 있습니다. PR #3을 병합한 뒤 [세팅 가이드](windows-dev-ko.md)의 음성 절대로 MeloTTS를 설치하고 다시 확인하세요.
지금 단계에서는 **말한 내용이 정확히 받아써지는지와 텍스트 답변**만 확인하면 됩니다.

## 6단계. 화면(UI): `jarvis gui`

3단계 서버가 켜져 있다면 먼저 `Ctrl+C` 로 끄세요. `jarvis gui` 가 서버까지 같이 띄웁니다.

```bash
uv run jarvis gui             # API :8000 + 화면 :5173, 브라우저가 자동으로 열림
```

- 브라우저에서 `http://localhost:5173` 이 열리고 한국어로 대화가 되면 통과입니다.
- 화면 문구는 아직 영어입니다. 프런트엔드 한국어화는 별도 작업입니다.
- 데스크톱 창(Tauri)으로 보고 싶다면 `cd frontend && npm run tauri dev` 를 실행하세요. 첫 빌드는 Rust 컴파일 때문에 5~10분 걸립니다.

## 7단계. 자동 테스트 (pytest)

```bash
uv run pytest tests/speech tests/engine tests/core -q -m "not live and not cloud and not hub"
```

전체 테스트를 돌리려면 다음 명령을 씁니다. 10분 이상 걸립니다.

```bash
uv run pytest tests/ -n auto -q --tb=short -m "not live and not cloud and not hub"
```

main에도 원래 실패하는 테스트가 몇 개 있습니다 (`test_loop_guard`, `test_browser`, `test_native_openhands` 등).
이 테스트들은 Windows 세팅 문제가 아닙니다.

## 8단계. 한국어 이해력 평가 (korean_nlu)

관용구, 존댓말, 구어체, 반어 등 38문항으로 된 한국어 평가셋입니다. **PR #1 브랜치에만 있습니다.**
PR #1을 병합하기 전에는 브랜치를 받아서 실행합니다.

```bash
git fetch origin
git switch feat/korean-nlu-eval        # 끝나면 git switch main 으로 돌아오기
```

채점은 LLM 심판(judge)이 합니다. 기본 심판은 OpenAI `gpt-5-mini` 라서 `OPENAI_API_KEY` 가 필요합니다.

**방법 A. OpenAI 키가 있을 때 (채점이 더 정확함):**

```bash
export OPENAI_API_KEY=sk-...
uv run jarvis eval run -b korean_nlu -m qwen3.5:9b -e ollama -n 10   # 먼저 10문항만
uv run jarvis eval run -b korean_nlu -m qwen3.5:9b -e ollama -o results/korean_nlu-qwen9b.jsonl
```

**방법 B. 로컬 모델이 스스로 채점 (무료, 대신 채점이 후함):** `korean-nlu-local.toml` 파일을 만듭니다.

```toml
[meta]
name = "korean-nlu-local"

[judge]
model = "qwen3.5:9b"
engine = "ollama"
temperature = 0.0

[run]
max_workers = 1
output_dir = "results/korean_nlu/"

[[models]]
name = "qwen3.5:9b"
engine = "ollama"

[[benchmarks]]
name = "korean_nlu"
backend = "jarvis-direct"
```

```bash
uv run jarvis eval run -c korean-nlu-local.toml
```

결과 비교 (예: 9b와 4b):

```bash
uv run jarvis eval compare results/korean_nlu-qwen9b.jsonl results/korean_nlu-qwen4b.jsonl
uv run jarvis eval report results/korean_nlu-qwen9b.jsonl
```

## 문제가 생기면

- 어느 단계에서 막혔는지와 에러 메시지 전체를 붙여 주세요.
- `uv run jarvis doctor --json` 출력도 같이 주시면 원인을 빨리 찾을 수 있습니다.
