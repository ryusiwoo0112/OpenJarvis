"""Auto-discover available text-to-speech backends.

Mirrors ``speech/_discovery.py``, which does the same for speech-to-text. The
selection rules used to live in ``cli/_voice_chat.py``; they moved here so the
API server can reuse them instead of importing from the CLI package.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Optional

from openjarvis.speech.elevenlabs_tts import _DEFAULT_VOICE_ID as _ELEVENLABS_VOICE_ID

if TYPE_CHECKING:
    from openjarvis.core.config import JarvisConfig

logger = logging.getLogger(__name__)

# Priority order: local first, then cloud.
TTS_BACKEND_ORDER = ("kokoro", "melo", "openai_tts", "cartesia", "elevenlabs")

# Kokoro has no Korean pipeline, so Korean output prefers MeloTTS locally and
# then cloud backends that speak Korean.
KOREAN_TTS_BACKEND_ORDER = ("melo", "openai_tts", "elevenlabs", "cartesia")
_NO_KOREAN_TTS = frozenset({"kokoro"})

# Voice IDs are backend-specific and NOT portable. ``speech.voice_id`` applies
# only to ``speech.tts_backend``; if synthesis falls back to another backend we
# use that backend's own default rather than passing an unrecognized ID through.
BACKEND_DEFAULT_VOICE = {
    "kokoro": "bm_george",  # British male
    "melo": "KR",  # MeloTTS Korean
    "openai_tts": "onyx",  # deepest OpenAI preset
    "cartesia": "",  # no safe static default; let Cartesia choose
    "elevenlabs": _ELEVENLABS_VOICE_ID,
}


def default_voice_for(backend_id: str) -> str:
    """Return the fallback voice ID for *backend_id*, or an empty string."""
    return BACKEND_DEFAULT_VOICE.get(backend_id, "")


def get_tts_backend(
    preferred: str = "",
    *,
    attempted: Optional[set[str]] = None,
    language: str = "",
) -> Optional[Any]:
    """Return the first healthy TTS backend, preferring *preferred*.

    ``attempted`` lets a caller carry state across calls so a backend that
    already failed is not retried; it is mutated in place. ``language`` is
    ``speech.language``: for Korean, backends without a Korean voice are
    skipped even when preferred, and Korean-capable backends are tried first.
    """
    # Import triggers built-in backend registration only when voice output is
    # actually requested.
    import openjarvis.speech  # noqa: F401
    from openjarvis.core.registry import TTSRegistry
    from openjarvis.prompt.language import is_korean

    seen = attempted if attempted is not None else set()
    korean = is_korean(language)
    order = KOREAN_TTS_BACKEND_ORDER if korean else TTS_BACKEND_ORDER

    for key in dict.fromkeys((preferred, *order)):
        if not key or key in seen:
            continue
        seen.add(key)
        if korean and key in _NO_KOREAN_TTS:
            logger.info("TTS backend %s has no Korean voice; skipping", key)
            continue
        if not TTSRegistry.contains(key):
            continue
        kwargs: dict[str, Any] = {}
        if korean and key == "cartesia":
            kwargs["language"] = "ko"
        try:
            candidate = TTSRegistry.get(key)(**kwargs)
            if candidate.health():
                return candidate
        except Exception:
            logger.debug("TTS backend %s unavailable", key, exc_info=True)
            continue
    return None


def speech_language(config: "JarvisConfig") -> str:
    """Return the configured ``speech.language`` ("" means auto-detect)."""
    speech = getattr(config, "speech", None)
    return (getattr(speech, "language", "") or "").strip()


def voice_preferences(config: "JarvisConfig") -> tuple[str, str, float]:
    """Resolve ``(tts_backend, voice_id, speed)`` from *config*."""
    speech = getattr(config, "speech", None)
    return (
        getattr(speech, "tts_backend", "kokoro") or "kokoro",
        getattr(speech, "voice_id", "") or "",
        float(getattr(speech, "voice_speed", 1.0)),
    )


__all__ = [
    "BACKEND_DEFAULT_VOICE",
    "TTS_BACKEND_ORDER",
    "default_voice_for",
    "get_tts_backend",
    "voice_preferences",
]
