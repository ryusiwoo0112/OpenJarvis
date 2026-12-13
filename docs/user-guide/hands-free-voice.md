# Hands-free voice (wake word) / 핸즈프리 음성 대화

`jarvis chat --listen` turns the chat into an always-listening assistant:

1. Jarvis waits for the wake phrase (default **자비스**).
2. A short chime plays and Jarvis records until you stop talking.
3. The reply is spoken sentence by sentence.
4. For a few seconds after the reply Jarvis keeps listening, so a follow-up
   ("내일은?") needs no wake phrase. If nothing is said, it goes back to
   waiting for the wake phrase.

The wake phrase and the request can come in one breath:
`자비스, 오늘 날씨 어때?` is answered without a second recording.
Fillers before the name (`야 자비스`, `헤이 자비스`) and vocative endings
(`자비스야`, `자비스님`) are understood. Mentioning Jarvis in the middle of a
sentence (`어제 자비스가 말한 거`) does not wake it.

```bash
pip install 'openjarvis[speech]'
jarvis chat --listen
```

## 한국어 빠른 설정 (Windows, 8GB GPU)

`~/.openjarvis/config.toml`:

```toml
[speech]
language = "ko"          # 자동 감지보다 정확하고 빠릅니다
model = "small"          # base보다 한국어 인식이 확실히 좋습니다
device = "cpu"           # GPU(VRAM)는 LLM에 양보
compute_type = "int8"

[speech.wake]
phrase = "자비스"
follow_up_seconds = 6    # 대답 후 호출어 없이 이어서 말할 수 있는 시간
```

## Wake-word backends

| `backend` | How it works | Pros | Cons |
|---|---|---|---|
| `stt` | Cuts the mic stream into short utterances and transcribes each with the configured STT backend, then checks whether it opens with one of `aliases`. | No training, works in Korean immediately, picks up the request in the same breath. | Uses CPU while people talk nearby; no barge-in. |
| `openwakeword` | Runs an [openWakeWord](https://github.com/dscripka/openWakeWord) model on every 80 ms frame. | Very cheap; can listen while Jarvis is talking, so saying the wake phrase cuts the reply off (barge-in). | Needs a model trained for your phrase. |
| `auto` (default) | `openwakeword` when `model_path` is set and the package is installed, otherwise `stt`. | | |

### All options (`[speech.wake]`)

| Key | Default | Meaning |
|---|---|---|
| `backend` | `"auto"` | `auto`, `stt` or `openwakeword` |
| `phrase` | `"자비스"` | Wake phrase; also passed to Whisper as a hotword hint |
| `aliases` | `"자비스,쟈비스,재비스,자비쓰,jarvis,자 비스"` | Spellings STT may produce (string or TOML array) |
| `model_path` | `""` | openWakeWord `.onnx` / `.tflite` model |
| `threshold` | `0.5` | openWakeWord detection score |
| `follow_up_seconds` | `6.0` | Follow-up window after a reply; `0` disables it |
| `barge_in` | `true` | Stop playback when the wake phrase is heard (openWakeWord only) |
| `chime` | `true` | Tone when Jarvis starts listening |
| `max_utterance_seconds` | `8.0` | Longer utterances are not checked for the wake phrase |

If the STT backend keeps writing the name some other way, look for
`Heard '…' — no wake phrase` in the debug log (`jarvis --verbose chat --listen`) and
add that spelling to `aliases`.

## Custom "자비스" model for openWakeWord

openWakeWord ships English models only. To train a Korean one:

1. Collect positives: 50–200 short recordings of yourself (and ideally other
   people) saying "자비스" at different distances, 16 kHz mono WAV. Synthetic
   samples from a Korean TTS (e.g. MeloTTS) with varied speed help.
2. Collect negatives: a few minutes of everyday room audio and speech that
   does not contain the phrase, including similar words ("서비스", "자비").
3. Train with the openWakeWord training notebook or a community tool such as
   `openwakeword-train`, export `.onnx`.
4. Install and point the config at it:

```bash
pip install 'openjarvis[wakeword]'
```

```toml
[speech.wake]
backend = "openwakeword"
model_path = "C:/Users/<you>/.openjarvis/wakeword/jarvis_ko.onnx"
threshold = 0.5   # raise if it wakes by itself, lower if it misses you
```

Training needs a GPU only briefly; detection runs on CPU and leaves the GPU
to the LLM.
