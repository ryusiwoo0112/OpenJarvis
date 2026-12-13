"""Tests for hands-free wake-word detection (no audio hardware needed)."""

from __future__ import annotations

import io
import struct
import threading
import wave

import pytest

from openjarvis.core.config import SpeechConfig, WakeWordConfig
from openjarvis.speech.wake_word import (
    FRAME_SAMPLES,
    SttWakeDetector,
    UtteranceSegmenter,
    build_wake_detector,
    match_wake_phrase,
    normalize_for_match,
    parse_aliases,
    wait_for_wake,
)

ALIASES = parse_aliases(WakeWordConfig().aliases, WakeWordConfig().phrase)


def _frame(amplitude: int) -> bytes:
    return struct.pack(f"<{FRAME_SAMPLES}h", *([amplitude] * FRAME_SAMPLES))


LOUD = _frame(3000)
QUIET = _frame(10)


# -- text matching ----------------------------------------------------------


def test_normalize_strips_spaces_and_punctuation():
    assert normalize_for_match(" 자비스, 불 꺼줘!") == "자비스불꺼줘"
    assert normalize_for_match("Hey JARVIS.") == "heyjarvis"


def test_parse_aliases_dedupes_and_sorts_longest_first():
    aliases = parse_aliases("자비스, 자 비스,jarvis", "자비스")
    assert aliases == ["jarvis", "자비스"]


@pytest.mark.parametrize(
    ("text", "command"),
    [
        ("자비스", ""),
        ("자비스.", ""),
        ("자비스, 불 꺼줘", "불 꺼줘"),
        ("자비스야 오늘 날씨 어때?", "오늘 날씨 어때?"),
        ("자비스야, 음악 틀어줘", "음악 틀어줘"),
        ("야 자비스 지금 몇 시야", "지금 몇 시야"),
        ("헤이 자비스", ""),
        ("재비스 알람 맞춰줘", "알람 맞춰줘"),
        ("Jarvis, 일정 알려줘", "일정 알려줘"),
        ("자비스님 안녕하세요", "안녕하세요"),
    ],
)
def test_wake_phrase_at_start_matches(text, command):
    match = match_wake_phrase(text, ALIASES)
    assert match is not None
    assert match.command == command


def test_vocative_is_not_stripped_from_a_real_word():
    match = match_wake_phrase("자비스 아침 브리핑 해줘", ALIASES)
    assert match is not None
    assert match.command == "아침 브리핑 해줘"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "오늘 날씨 어때",
        "어제 자비스가 말한 거 기억나?",  # talking about Jarvis, not to it
        "서비스 센터에 전화해야 돼",
    ],
)
def test_no_wake_phrase(text):
    assert match_wake_phrase(text, ALIASES) is None


# -- segmentation -----------------------------------------------------------


def _feed(segmenter, frames):
    out = []
    for f in frames:
        pcm = segmenter.feed(f)
        if pcm is not None:
            out.append(pcm)
    return out


def test_segmenter_emits_utterance_after_silence():
    seg = UtteranceSegmenter(end_silence_seconds=0.24, pre_roll_seconds=0.16)
    utterances = _feed(seg, [QUIET] * 5 + [LOUD] * 10 + [QUIET] * 3)
    assert len(utterances) == 1
    # pre-roll (2) + speech (10) + trailing silence (3)
    assert len(utterances[0]) == len(LOUD) * 15


def test_segmenter_ignores_clicks():
    seg = UtteranceSegmenter(end_silence_seconds=0.24, min_speech_seconds=0.25)
    assert _feed(seg, [LOUD] + [QUIET] * 5) == []


def test_segmenter_drops_long_speech_then_recovers():
    seg = UtteranceSegmenter(end_silence_seconds=0.24, max_seconds=0.8)
    assert _feed(seg, [LOUD] * 30 + [QUIET] * 3) == []
    assert len(_feed(seg, [LOUD] * 5 + [QUIET] * 3)) == 1


# -- detectors --------------------------------------------------------------


def _wav_duration(wav: bytes) -> float:
    with wave.open(io.BytesIO(wav)) as wf:
        return wf.getnframes() / wf.getframerate()


def test_stt_detector_transcribes_utterances_and_returns_command():
    heard: list[float] = []
    replies = iter(["오늘 날씨 좋다", "자비스, 불 꺼줘"])

    def transcribe(wav: bytes) -> str:
        heard.append(_wav_duration(wav))
        return next(replies)

    seg = UtteranceSegmenter(end_silence_seconds=0.24)
    detector = SttWakeDetector(transcribe, ALIASES, segmenter=seg)
    frames = iter(([LOUD] * 6 + [QUIET] * 3) * 2 + [QUIET] * 100)
    match = wait_for_wake(detector, lambda: next(frames))
    assert match is not None and match.command == "불 꺼줘"
    assert len(heard) == 2


def test_stt_detector_survives_transcription_errors():
    def transcribe(wav: bytes) -> str:
        raise RuntimeError("model crashed")

    seg = UtteranceSegmenter(end_silence_seconds=0.24)
    detector = SttWakeDetector(transcribe, ALIASES, segmenter=seg)
    for f in [LOUD] * 6 + [QUIET] * 3:
        assert detector.process(f) is None


def test_wait_for_wake_honours_stop():
    stop = threading.Event()
    stop.set()
    detector = SttWakeDetector(lambda wav: "자비스", ALIASES)
    assert wait_for_wake(detector, lambda: LOUD, stop=stop) is None


def test_build_detector_defaults_to_stt():
    detector = build_wake_detector(WakeWordConfig(), lambda wav: "")
    assert isinstance(detector, SttWakeDetector)
    assert detector.supports_barge_in is False


def test_build_detector_openwakeword_requires_model():
    cfg = WakeWordConfig(backend="openwakeword")
    with pytest.raises(RuntimeError, match="model_path"):
        build_wake_detector(cfg, lambda wav: "")


def test_build_detector_auto_falls_back_when_openwakeword_missing(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.startswith("openwakeword"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    cfg = WakeWordConfig(model_path="/nope/jarvis_ko.onnx")
    detector = build_wake_detector(cfg, lambda wav: "")
    assert isinstance(detector, SttWakeDetector)


def test_build_detector_rejects_unknown_backend():
    with pytest.raises(ValueError):
        build_wake_detector(WakeWordConfig(backend="porcupine"), lambda wav: "")


# -- config -----------------------------------------------------------------


def test_speech_wake_section_loads_from_toml(tmp_path, monkeypatch):
    from openjarvis.core.config import load_config

    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        "[speech.wake]\n"
        'phrase = "프라이데이"\n'
        'aliases = ["프라이데이", "friday"]\n'
        "follow_up_seconds = 0\n"
        "barge_in = false\n",
        encoding="utf-8",
    )
    cfg = load_config(cfg_file)
    wake = cfg.speech.wake
    assert wake.phrase == "프라이데이"
    assert set(parse_aliases(wake.aliases)) == {"프라이데이", "friday"}
    assert wake.follow_up_seconds == 0
    assert wake.barge_in is False
    assert isinstance(SpeechConfig().wake, WakeWordConfig)
