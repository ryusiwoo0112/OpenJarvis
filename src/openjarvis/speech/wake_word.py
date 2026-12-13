"""Wake-word detection for hands-free listening ("자비스, 불 꺼줘").

Two detectors share one microphone loop:

* :class:`SttWakeDetector` cuts the microphone stream into short utterances
  with an energy gate, transcribes each one with the configured STT backend
  and checks whether it *opens* with the wake phrase. It needs no training,
  so it works for Korean out of the box, and whatever follows the phrase in
  the same breath ("자비스, 오늘 날씨 어때?") is returned as the command.
* :class:`OpenWakeWordDetector` runs an `openWakeWord`_ model on every 80 ms
  frame. It is much cheaper than transcription and can run while Jarvis is
  speaking (barge-in), but needs a model trained for the phrase.

Everything except the microphone and model loading is pure Python so it can
be unit-tested without audio hardware.

.. _openWakeWord: https://github.com/dscripka/openWakeWord
"""

from __future__ import annotations

import io
import logging
import struct
import threading
import unicodedata
import wave
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional, Protocol

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
# openWakeWord consumes 80 ms frames; the energy gate uses the same size.
FRAME_SAMPLES = 1280
FRAME_SECONDS = FRAME_SAMPLES / SAMPLE_RATE

# Fillers people put before a name ("야 자비스", "헤이 자비스"). Anything else
# before the name means the user is talking *about* Jarvis, not to it.
_LEADING_FILLERS = frozenset(
    {"", "야", "아", "어", "음", "저기", "어이", "헤이", "hey", "오케이", "ok", "okay"}
)
# Korean vocative / honorific endings glued to the name ("자비스야", "자비스님").
_VOCATIVE_SUFFIXES = ("야", "아", "님", "씨")


# ---------------------------------------------------------------------------
# Text matching
# ---------------------------------------------------------------------------


def _is_word_char(ch: str) -> bool:
    return unicodedata.category(ch)[0] in ("L", "N")


def normalize_for_match(text: str) -> str:
    """Lower-case NFC text with every space and punctuation mark removed."""
    text = unicodedata.normalize("NFC", text).lower()
    return "".join(ch for ch in text if _is_word_char(ch))


def parse_aliases(aliases: str | Iterable[str], phrase: str = "") -> list[str]:
    """Normalized, de-duplicated aliases, longest first."""
    items = aliases.split(",") if isinstance(aliases, str) else list(aliases)
    if phrase:
        items.append(phrase)
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        norm = normalize_for_match(item)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return sorted(out, key=len, reverse=True)


@dataclass(frozen=True)
class WakeMatch:
    """A detected wake phrase and the command spoken after it, if any."""

    alias: str
    command: str = ""


def match_wake_phrase(text: str, aliases: Iterable[str]) -> Optional[WakeMatch]:
    """Return a :class:`WakeMatch` if ``text`` opens with a wake alias.

    ``aliases`` must already be normalized (see :func:`parse_aliases`). The
    alias may be preceded by a short filler ("야", "헤이")
    and followed by a vocative ending ("자비스야"). A name buried later in a
    sentence ("어제 자비스가 말한 거") does not count, so talking *about*
    Jarvis does not wake it.
    """
    norm = normalize_for_match(text)
    if not norm:
        return None
    for alias in aliases:
        idx = norm.find(alias)
        if idx < 0 or norm[:idx] not in _LEADING_FILLERS:
            continue
        command = _text_after_normalized(text, idx + len(alias))
        command = _strip_vocative(command)
        return WakeMatch(alias=alias, command=command)
    return None


def _text_after_normalized(text: str, consumed: int) -> str:
    """Original text after its first ``consumed`` normalized characters."""
    text = unicodedata.normalize("NFC", text)
    count = 0
    for pos, ch in enumerate(text):
        if count >= consumed:
            return text[pos:].strip()
        if _is_word_char(ch):
            # ``lower()`` can expand a character ("İ" -> "i̇"); count what
            # normalize_for_match would have produced for it.
            count += sum(1 for c in ch.lower() if _is_word_char(c))
    return ""


def _strip_vocative(command: str) -> str:
    stripped = command.lstrip()
    for suffix in _VOCATIVE_SUFFIXES:
        if stripped.startswith(suffix):
            rest = stripped[len(suffix) :]
            # Only a standalone ending: "야, 불 꺼줘" but not "아침 알려줘".
            if not rest or not _is_word_char(rest[0]):
                stripped = rest
                break
    return stripped.lstrip(" \t,.!?~…·:;").strip()


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------


def frame_rms(data: bytes) -> float:
    """RMS amplitude of 16-bit little-endian PCM."""
    n = len(data) // 2
    if n == 0:
        return 0.0
    shorts = struct.unpack(f"<{n}h", data[: n * 2])
    return (sum(s * s for s in shorts) / n) ** 0.5


def pcm_to_wav(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


class UtteranceSegmenter:
    """Cut a stream of PCM frames into utterances with an energy gate.

    Feed fixed-size frames with :meth:`feed`; it returns the PCM of an
    utterance once ``end_silence_seconds`` of quiet follow speech. A short
    pre-roll keeps the first syllable that crossed the threshold late.
    Utterances longer than ``max_seconds`` are dropped (returned as ``None``)
    because a wake phrase opens a short command.
    """

    def __init__(
        self,
        *,
        threshold: float = 500.0,
        end_silence_seconds: float = 0.6,
        min_speech_seconds: float = 0.25,
        max_seconds: float = 8.0,
        pre_roll_seconds: float = 0.3,
        frame_seconds: float = FRAME_SECONDS,
    ) -> None:
        self.threshold = threshold
        self._end_frames = max(1, round(end_silence_seconds / frame_seconds))
        self._min_frames = max(1, round(min_speech_seconds / frame_seconds))
        self._max_frames = max(1, round(max_seconds / frame_seconds))
        self._pre_roll: deque[bytes] = deque(
            maxlen=max(0, round(pre_roll_seconds / frame_seconds))
        )
        self._frames: list[bytes] = []
        self._speech_frames = 0
        self._silence = 0
        self._too_long = False

    @property
    def in_speech(self) -> bool:
        return bool(self._frames) or self._too_long

    def reset(self) -> None:
        self._pre_roll.clear()
        self._frames = []
        self._speech_frames = 0
        self._silence = 0
        self._too_long = False

    def feed(self, frame: bytes) -> Optional[bytes]:
        loud = frame_rms(frame) > self.threshold
        if not self.in_speech:
            if loud:
                self._frames = list(self._pre_roll) + [frame]
                self._pre_roll.clear()
                self._speech_frames = 1
                self._silence = 0
            elif self._pre_roll.maxlen:
                self._pre_roll.append(frame)
            return None

        if self._too_long:
            # Wait for the long stretch of speech to end, then start fresh.
            self._silence = 0 if loud else self._silence + 1
            if self._silence >= self._end_frames:
                self.reset()
            return None

        self._frames.append(frame)
        if loud:
            self._speech_frames += 1
            self._silence = 0
        else:
            self._silence += 1

        if len(self._frames) > self._max_frames:
            self._frames = []
            self._too_long = True
            self._silence = 0
            return None

        if self._silence >= self._end_frames:
            frames, speech = self._frames, self._speech_frames
            self.reset()
            if speech >= self._min_frames:
                return b"".join(frames)
        return None


# ---------------------------------------------------------------------------
# Detectors
# ---------------------------------------------------------------------------


class WakeDetector(Protocol):
    """Consumes 80 ms PCM frames; returns a match when the phrase is heard."""

    supports_barge_in: bool

    def process(self, frame: bytes) -> Optional[WakeMatch]: ...

    def reset(self) -> None: ...


class SttWakeDetector:
    """Transcribe short utterances and look for the wake phrase at the start."""

    supports_barge_in = False

    def __init__(
        self,
        transcribe: Callable[[bytes], str],
        aliases: Iterable[str],
        *,
        segmenter: UtteranceSegmenter | None = None,
    ) -> None:
        self._transcribe = transcribe
        self._aliases = list(aliases)
        self._segmenter = segmenter or UtteranceSegmenter()

    def reset(self) -> None:
        self._segmenter.reset()

    def process(self, frame: bytes) -> Optional[WakeMatch]:
        pcm = self._segmenter.feed(frame)
        if pcm is None:
            return None
        try:
            text = self._transcribe(pcm_to_wav(pcm))
        except Exception:
            logger.debug("Wake-word transcription failed", exc_info=True)
            return None
        match = match_wake_phrase(text or "", self._aliases)
        if match is None and text:
            logger.debug("Heard %r — no wake phrase", text)
        return match


class OpenWakeWordDetector:
    """Frame-level detection with an openWakeWord model."""

    supports_barge_in = True

    def __init__(self, model_path: str, threshold: float = 0.5) -> None:
        try:
            from openwakeword.model import Model
        except ImportError as exc:
            raise RuntimeError(
                "openwakeword is not installed. Install it with: "
                "pip install 'openjarvis[wakeword]'"
            ) from exc
        framework = "tflite" if model_path.endswith(".tflite") else "onnx"
        self._model = Model(wakeword_models=[model_path], inference_framework=framework)
        self._threshold = threshold
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            reset = getattr(self._model, "reset", None)
            if callable(reset):
                reset()

    def process(self, frame: bytes) -> Optional[WakeMatch]:
        import numpy as np

        samples = np.frombuffer(frame, dtype=np.int16)
        with self._lock:
            scores: dict[str, float] = self._model.predict(samples)
        for name, score in scores.items():
            if score >= self._threshold:
                self.reset()
                return WakeMatch(alias=name)
        return None


def build_wake_detector(
    wake_config: Any,
    transcribe: Callable[[bytes], str] | None,
    *,
    noise_threshold: float = 500.0,
) -> WakeDetector:
    """Pick a detector from ``[speech.wake]``.

    ``transcribe`` takes WAV bytes and returns text; it is required for the
    STT backend and for ``auto`` without a usable openWakeWord model.
    """
    backend = (getattr(wake_config, "backend", "auto") or "auto").lower()
    model_path = (getattr(wake_config, "model_path", "") or "").strip()

    if backend in ("openwakeword", "auto") and model_path:
        try:
            return OpenWakeWordDetector(
                model_path, float(getattr(wake_config, "threshold", 0.5))
            )
        except Exception:
            if backend == "openwakeword":
                raise
            logger.warning(
                "openWakeWord unavailable — falling back to STT wake detection",
                exc_info=True,
            )
    elif backend == "openwakeword":
        raise RuntimeError(
            "[speech.wake] backend = 'openwakeword' needs model_path to point "
            "at a trained .onnx or .tflite model"
        )
    elif backend not in ("auto", "stt"):
        raise ValueError(f"Unknown [speech.wake] backend: {backend!r}")

    if transcribe is None:
        raise RuntimeError("STT wake detection needs a speech-to-text backend")
    aliases = parse_aliases(
        getattr(wake_config, "aliases", ""), getattr(wake_config, "phrase", "")
    )
    segmenter = UtteranceSegmenter(
        threshold=noise_threshold,
        max_seconds=float(getattr(wake_config, "max_utterance_seconds", 8.0)),
    )
    return SttWakeDetector(transcribe, aliases, segmenter=segmenter)


def wait_for_wake(
    detector: WakeDetector,
    read_frame: Callable[[], bytes],
    *,
    stop: threading.Event | None = None,
) -> Optional[WakeMatch]:
    """Read frames until the detector fires; ``None`` if ``stop`` is set."""
    detector.reset()
    while stop is None or not stop.is_set():
        match = detector.process(read_frame())
        if match is not None:
            return match
    return None


__all__ = [
    "FRAME_SAMPLES",
    "SAMPLE_RATE",
    "OpenWakeWordDetector",
    "SttWakeDetector",
    "UtteranceSegmenter",
    "WakeDetector",
    "WakeMatch",
    "build_wake_detector",
    "match_wake_phrase",
    "normalize_for_match",
    "parse_aliases",
    "pcm_to_wav",
    "wait_for_wake",
]
