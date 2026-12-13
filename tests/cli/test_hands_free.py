"""Tests for the hands-free (``jarvis chat --listen``) turn-taking loop."""

from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from openjarvis.cli import _hands_free
from openjarvis.cli._hands_free import HandsFreeListener, _BargeInMonitor
from openjarvis.cli._voice_chat import VOICE_EXIT
from openjarvis.core.config import WakeWordConfig
from openjarvis.speech.wake_word import WakeMatch


class _Console:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def print(self, *args, **kwargs) -> None:
        self.lines.append(" ".join(str(a) for a in args))


class _Session:
    def __init__(self, texts: list[str]) -> None:
        self._texts = iter(texts)
        self.calls: list[dict] = []

    def get_stt_backend(self):
        session = self

        class _Backend:
            supports_hotwords = True

            def transcribe(self, audio, **kwargs):
                session.calls.append(kwargs)
                return SimpleNamespace(text=next(session._texts))

        return _Backend()

    def get_stt_language(self):
        return "ko"


@pytest.fixture
def no_audio(monkeypatch):
    """Stub the mic recorder and record its arguments."""
    recorded: list[float] = []

    def fake_record(**kwargs):
        recorded.append(kwargs.get("startup_silence_seconds"))
        return b"RIFF"

    monkeypatch.setattr("openjarvis.speech.voice_io.record_until_silence", fake_record)
    return recorded


def _listener(texts, wake_matches, **cfg):
    cfg.setdefault("chime", False)
    console = _Console()
    session = _Session(texts)
    listener = HandsFreeListener(console, session, WakeWordConfig(**cfg))
    matches = iter(wake_matches)
    listener._wait_for_wake = lambda: next(matches)  # type: ignore[method-assign]
    return listener, console, session


def test_wake_with_command_in_one_breath_skips_recording(no_audio):
    listener, _, _ = _listener([], [WakeMatch("자비스", "불 꺼줘")])
    assert listener.next_utterance() == "불 꺼줘"
    assert no_audio == []


def test_bare_wake_records_the_request(no_audio):
    listener, _, session = _listener(["오늘 날씨 어때"], [WakeMatch("자비스")])
    assert listener.next_utterance() == "오늘 날씨 어때"
    assert no_audio == [5.0]
    assert session.calls[0]["language"] == "ko"


def test_follow_up_needs_no_wake_phrase(no_audio, monkeypatch):
    listener, _, _ = _listener(["내일은?"], [], follow_up_seconds=4)
    monkeypatch.setattr(_hands_free, "speak", lambda *a, **k: None)
    listener.speak_reply("맑습니다.")
    assert listener.next_utterance() == "내일은?"
    assert no_audio == [4.0]


def test_silent_follow_up_falls_back_to_wake_word(no_audio, monkeypatch):
    listener, _, _ = _listener(
        ["", "음악 틀어줘"], [WakeMatch("자비스")], follow_up_seconds=4
    )
    monkeypatch.setattr(_hands_free, "speak", lambda *a, **k: None)
    listener.speak_reply("네.")
    assert listener.next_utterance() == "음악 틀어줘"
    assert no_audio == [4.0, 5.0]


def test_follow_up_disabled(no_audio, monkeypatch):
    listener, _, _ = _listener([], [WakeMatch("자비스", "고마워")], follow_up_seconds=0)
    monkeypatch.setattr(_hands_free, "speak", lambda *a, **k: None)
    listener.speak_reply("네.")
    assert listener.next_utterance() == "고마워"
    assert no_audio == []


def test_barge_in_records_next_request_immediately(no_audio, monkeypatch):
    listener, console, _ = _listener(["그만, 다른 거 하자"], [])

    def interrupted_speak(text, console, session, *, interrupt):
        interrupt.set()

    monkeypatch.setattr(_hands_free, "speak", interrupted_speak)
    listener.speak_reply("긴 대답...")
    assert listener.next_utterance() == "그만, 다른 거 하자"
    assert any("중단" in line for line in console.lines)


def test_ctrl_c_exits(no_audio):
    listener, _, _ = _listener([], [])

    def boom():
        raise KeyboardInterrupt

    listener._wait_for_wake = boom  # type: ignore[method-assign]
    assert listener.next_utterance() is VOICE_EXIT


def test_mic_error_exits(monkeypatch):
    listener, console, _ = _listener([], [WakeMatch("자비스")])

    def broken(**kwargs):
        raise OSError("no input device")

    monkeypatch.setattr("openjarvis.speech.voice_io.record_until_silence", broken)
    assert listener.next_utterance() is VOICE_EXIT
    assert any("no input device" in line for line in console.lines)


def test_stt_detector_gets_hotword_hint():
    listener, _, session = _listener(["자비스"], [])
    assert listener._transcribe(b"wav") == "자비스"
    assert session.calls[0]["hotwords"] == "자비스"


def test_barge_in_only_with_frame_level_detector():
    listener, _, _ = _listener([], [])
    listener._detector = SimpleNamespace(supports_barge_in=False)
    assert listener._start_barge_in_monitor(threading.Event()) is None


def test_barge_in_monitor_sets_interrupt_and_stops_playback():
    class _Mic:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return None

        def read(self):
            return b"\0\0"

    hits = iter([None, None, WakeMatch("hey_jarvis")])
    detector = SimpleNamespace(
        supports_barge_in=True,
        reset=lambda: None,
        process=lambda frame: next(hits),
    )
    interrupt = threading.Event()
    stopped = threading.Event()
    monitor = _BargeInMonitor(
        detector, interrupt, stop_playback=stopped.set, mic_factory=_Mic
    )
    monitor.start()
    assert interrupt.wait(2)
    assert stopped.wait(2)
    monitor.stop()
