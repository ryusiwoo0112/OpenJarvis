"""MeloTTS backend — local Korean (and other languages) speech synthesis.

Kokoro, the default local backend, has no Korean pipeline. MeloTTS ships a
Korean model (``myshell-ai/MeloTTS-Korean``) that runs on CPU in real time,
so it is the local choice when ``speech.language`` is Korean.

Install: ``pip install git+https://github.com/myshell-ai/MeloTTS.git`` and
``python -m unidic download``. Voice IDs are MeloTTS language codes
(``KR``, ``EN``, ``JP``, ``ZH``, ``ES``, ``FR``); the default is ``KR``.
"""

from __future__ import annotations

import io
import os
import tempfile
import threading
from typing import Any, Dict, List

from openjarvis.core.registry import TTSRegistry
from openjarvis.speech.tts import TTSBackend, TTSResult

DEFAULT_VOICE_ID = "KR"
SUPPORTED_LANGUAGES = ("KR", "EN", "JP", "ZH", "ES", "FR")


def _import_melo() -> Any:
    from melo import api  # type: ignore[import-not-found]

    return api


@TTSRegistry.register("melo")
class MeloTTSBackend(TTSBackend):
    """MeloTTS — local open-source TTS with a native Korean model."""

    backend_id = "melo"

    def __init__(self, *, device: str = "auto") -> None:
        self._device = device
        self._models: Dict[str, Any] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _language_for_voice(voice_id: str) -> str:
        code = (voice_id or DEFAULT_VOICE_ID).strip().upper()
        if code in ("KO", "KO-KR"):
            code = "KR"
        if code not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unknown MeloTTS voice {voice_id!r}; "
                f"use one of {', '.join(SUPPORTED_LANGUAGES)}"
            )
        return code

    def _model(self, language: str) -> Any:
        with self._lock:
            model = self._models.get(language)
            if model is None:
                try:
                    api = _import_melo()
                except ImportError as exc:
                    raise RuntimeError(
                        "MeloTTS not installed. Install with: pip install "
                        "git+https://github.com/myshell-ai/MeloTTS.git && "
                        "python -m unidic download"
                    ) from exc
                model = api.TTS(language=language, device=self._device)
                self._models[language] = model
            return model

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = DEFAULT_VOICE_ID,
        speed: float = 1.0,
        output_format: str = "wav",
    ) -> TTSResult:
        language = self._language_for_voice(voice_id)
        if not text.strip():
            return TTSResult(
                audio=b"",
                format=output_format,
                voice_id=language,
                metadata={"backend": "melo", "language": language},
            )

        model = self._model(language)
        speaker_ids = model.hps.data.spk2id
        speaker_id = speaker_ids[language] if language in speaker_ids else 0
        sample_rate = int(getattr(model.hps.data, "sampling_rate", 44100))

        # MeloTTS writes to a path; use a temp file and read it back.
        fd, wav_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            with self._lock:
                model.tts_to_file(text, speaker_id, wav_path, speed=speed, quiet=True)
            with open(wav_path, "rb") as fh:
                audio = fh.read()
        finally:
            try:
                os.unlink(wav_path)
            except OSError:
                pass

        fmt = output_format.lower()
        if fmt != "wav":
            import soundfile as sf

            data, sr = sf.read(io.BytesIO(audio))
            buf = io.BytesIO()
            sf.write(buf, data, sr, format=fmt.upper())
            audio = buf.getvalue()

        return TTSResult(
            audio=audio,
            format=fmt,
            voice_id=language,
            sample_rate=sample_rate,
            metadata={"backend": "melo", "language": language},
        )

    def available_voices(self) -> List[str]:
        return list(SUPPORTED_LANGUAGES)

    def health(self) -> bool:
        try:
            _import_melo()
        except Exception:
            return False
        return True


__all__ = ["MeloTTSBackend", "DEFAULT_VOICE_ID", "SUPPORTED_LANGUAGES"]
