"""Hands-free voice loop for ``jarvis chat --listen``.

Flow::

    wait for "자비스" ──► (chime) ──► record until silence ──► STT ──► reply
          ▲                                                           │
          └──── nothing said within follow_up_seconds ◄── follow-up ◄─┘

If the wake phrase and the request come in one breath ("자비스, 불 꺼줘"),
the request is used directly without a second recording. While a reply is
spoken, an openWakeWord detector (when configured) keeps listening so the
user can cut Jarvis off by saying the wake phrase again (barge-in).
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Optional

from openjarvis.cli._voice_chat import (
    VOICE_EXIT,
    VoiceSession,
    _terminal_safe_text,
    speak,
)

logger = logging.getLogger(__name__)

_CHIME_SECONDS = 0.12


class HandsFreeListener:
    """Turn-taking state for the hands-free chat loop."""

    def __init__(
        self,
        console: Any,
        session: VoiceSession,
        wake_config: Any,
        *,
        detector: Any = None,
    ) -> None:
        self._console = console
        self._session = session
        self._wake = wake_config
        self._detector = detector
        self._follow_up = False
        self._interrupted = False

    # -- setup -------------------------------------------------------------

    @property
    def phrase(self) -> str:
        return getattr(self._wake, "phrase", "") or "자비스"

    def detector(self) -> Any:
        if self._detector is None:
            from openjarvis.speech.wake_word import build_wake_detector

            self._detector = build_wake_detector(self._wake, self._transcribe)
        return self._detector

    def _transcribe(self, wav: bytes) -> str:
        backend = self._session.get_stt_backend()
        if backend is None:
            raise RuntimeError("No speech-to-text backend available")
        kwargs: dict[str, Any] = {
            "format": "wav",
            "language": self._session.get_stt_language(),
        }
        if getattr(backend, "supports_hotwords", False):
            kwargs["hotwords"] = self.phrase
        return (backend.transcribe(wav, **kwargs).text or "").strip()

    # -- turn taking -------------------------------------------------------

    def next_utterance(self) -> Optional[str] | object:
        """Block until the user says something to Jarvis.

        Returns the request text, ``None`` when nothing usable was heard (the
        caller just loops), or :data:`VOICE_EXIT` on Ctrl-C / mic failure.
        """
        try:
            if self._interrupted:
                # Barge-in already consumed the wake phrase.
                self._interrupted = False
                self._follow_up = False
                self._chime()
                return self._record_request()

            if self._follow_up:
                self._follow_up = False
                seconds = float(getattr(self._wake, "follow_up_seconds", 0) or 0)
                if seconds > 0:
                    self._console.print(
                        "[dim cyan]듣고 있어요… (이어서 말씀하세요)[/dim cyan]"
                    )
                    text = self._record_request(startup_silence_seconds=seconds)
                    if text:
                        return text

            self._console.print(
                f"[dim cyan]대기 중 — '{_terminal_safe_text(self.phrase)}'(이)라고 "
                f"불러 주세요. (Ctrl+C 종료)[/dim cyan]"
            )
            match = self._wait_for_wake()
            if match is None:
                return None
            self._chime()
            if match.command:
                self._console.print(
                    f"[bold]You (voice):[/bold] {_terminal_safe_text(match.command)}"
                )
                return match.command
            self._console.print("[dim cyan]네, 말씀하세요.[/dim cyan]")
            return self._record_request()
        except KeyboardInterrupt:
            return VOICE_EXIT
        except _MicError as exc:
            self._console.print(f"[red]Mic error: {_terminal_safe_text(exc)}[/red]")
            return VOICE_EXIT
        except Exception as exc:
            # A broken wake-word setup (missing model, no STT backend) cannot
            # recover inside the loop.
            self._console.print(
                f"[red]Hands-free listening failed: {_terminal_safe_text(exc)}[/red]"
            )
            return VOICE_EXIT

    def speak_reply(self, text: str) -> None:
        """Speak a reply, allowing barge-in, then open the follow-up window."""
        interrupt = threading.Event()
        monitor = self._start_barge_in_monitor(interrupt)
        try:
            speak(text, self._console, self._session, interrupt=interrupt)
        finally:
            if monitor is not None:
                monitor.stop()
        if interrupt.is_set():
            self._console.print("[dim cyan](말씀 중단 — 듣고 있어요)[/dim cyan]")
            self._interrupted = True
        else:
            self._follow_up = True

    # -- internals ---------------------------------------------------------

    def _wait_for_wake(self) -> Any:
        from openjarvis.speech.wake_word import wait_for_wake

        detector = self.detector()
        with _MicFrames() as mic:
            return wait_for_wake(detector, mic.read)

    def _record_request(self, *, startup_silence_seconds: float = 5.0) -> str:
        from openjarvis.speech.voice_io import record_until_silence

        try:
            audio = record_until_silence(
                startup_silence_seconds=startup_silence_seconds
            )
        except KeyboardInterrupt:
            raise
        except Exception as exc:
            raise _MicError(str(exc)) from exc
        try:
            backend = self._session.get_stt_backend()
            if backend is None:
                raise RuntimeError("No speech-to-text backend available")
            result = backend.transcribe(
                audio, format="wav", language=self._session.get_stt_language()
            )
            text = (result.text or "").strip()
        except Exception as exc:
            self._console.print(
                f"[red]Transcription error: {_terminal_safe_text(exc)}[/red]"
            )
            return ""
        if text:
            self._console.print(
                f"[bold]You (voice):[/bold] {_terminal_safe_text(text)}"
            )
        return text

    def _chime(self) -> None:
        if not getattr(self._wake, "chime", True):
            return
        try:
            import numpy as np
            import sounddevice as sd

            sr = 24000
            t = np.arange(int(sr * _CHIME_SECONDS)) / sr
            fade = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)
            tone = np.concatenate(
                [
                    0.2 * np.sin(2 * np.pi * 880 * t) * fade,
                    0.2 * np.sin(2 * np.pi * 1320 * t) * fade,
                ]
            ).astype("float32")
            sd.play(tone, sr)
            sd.wait()
        except Exception:
            logger.debug("Chime failed", exc_info=True)

    def _start_barge_in_monitor(
        self, interrupt: threading.Event
    ) -> Optional["_BargeInMonitor"]:
        if not getattr(self._wake, "barge_in", False):
            return None
        try:
            detector = self.detector()
        except Exception:
            return None
        if not getattr(detector, "supports_barge_in", False):
            return None
        monitor = _BargeInMonitor(detector, interrupt)
        monitor.start()
        return monitor


class _MicError(RuntimeError):
    pass


class _MicFrames:
    """Context manager yielding 80 ms 16 kHz mono int16 frames from the mic."""

    def __init__(self) -> None:
        self._stream: Any = None

    def __enter__(self) -> "_MicFrames":
        from openjarvis.speech.wake_word import FRAME_SAMPLES, SAMPLE_RATE

        try:
            import sounddevice as sd
        except ImportError as exc:
            raise _MicError(
                "sounddevice is required for voice input. "
                "Install with: pip install 'openjarvis[speech]'"
            ) from exc
        try:
            self._stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=FRAME_SAMPLES,
            )
            self._stream.start()
        except Exception as exc:
            raise _MicError(str(exc)) from exc
        return self

    def read(self) -> bytes:
        from openjarvis.speech.wake_word import FRAME_SAMPLES

        try:
            raw, _ = self._stream.read(FRAME_SAMPLES)
        except Exception as exc:
            raise _MicError(str(exc)) from exc
        return bytes(raw)

    def __exit__(self, *exc: object) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                logger.debug("Closing mic stream failed", exc_info=True)


class _BargeInMonitor:
    """Listen for the wake phrase while a reply plays; stop playback on it."""

    def __init__(
        self,
        detector: Any,
        interrupt: threading.Event,
        *,
        stop_playback: Callable[[], None] | None = None,
        mic_factory: Callable[[], Any] = _MicFrames,
    ) -> None:
        self._detector = detector
        self._interrupt = interrupt
        self._done = threading.Event()
        self._stop_playback = stop_playback or _stop_sounddevice
        self._mic_factory = mic_factory
        self._thread = threading.Thread(
            target=self._run, name="voice-barge-in", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._done.set()
        self._thread.join(timeout=0.5)

    def _run(self) -> None:
        from openjarvis.speech.wake_word import wait_for_wake

        try:
            with self._mic_factory() as mic:
                match = wait_for_wake(self._detector, mic.read, stop=self._done)
        except Exception:
            logger.debug("Barge-in monitor stopped", exc_info=True)
            return
        if match is not None and not self._done.is_set():
            self._interrupt.set()
            self._stop_playback()


def _stop_sounddevice() -> None:
    try:
        import sounddevice as sd

        sd.stop()
    except Exception:
        logger.debug("sounddevice.stop failed", exc_info=True)


__all__ = ["HandsFreeListener"]
