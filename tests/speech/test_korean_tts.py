"""Korean TTS selection and the MeloTTS backend."""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field

import pytest

from openjarvis.speech._tts_discovery import (
    default_voice_for,
    get_tts_backend,
    speech_language,
)


@dataclass
class _Healthy:
    backend_id: str
    kwargs: dict = field(default_factory=dict)

    def health(self) -> bool:
        return True


def _patch_registry(monkeypatch, healthy: set[str]):
    from openjarvis.core.registry import TTSRegistry

    created: list[_Healthy] = []

    def _get(key):
        def _factory(**kwargs):
            backend = _Healthy(key, kwargs)
            created.append(backend)
            return backend

        return _factory

    monkeypatch.setattr(TTSRegistry, "contains", lambda key: key in healthy)
    monkeypatch.setattr(TTSRegistry, "get", _get)
    return created


def test_korean_skips_kokoro_even_when_preferred(monkeypatch):
    _patch_registry(monkeypatch, {"kokoro", "melo", "openai_tts"})
    backend = get_tts_backend("kokoro", language="ko")
    assert backend.backend_id == "melo"


def test_korean_falls_back_to_cloud_without_melo(monkeypatch):
    _patch_registry(monkeypatch, {"kokoro", "openai_tts"})
    assert get_tts_backend("kokoro", language="ko-KR").backend_id == "openai_tts"


def test_korean_cartesia_gets_korean_language(monkeypatch):
    _patch_registry(monkeypatch, {"cartesia"})
    backend = get_tts_backend("cartesia", language="ko")
    assert backend.kwargs == {"language": "ko"}


def test_non_korean_order_unchanged(monkeypatch):
    _patch_registry(monkeypatch, {"kokoro", "melo"})
    backend = get_tts_backend("", language="")
    assert backend.backend_id == "kokoro"
    assert backend.kwargs == {}


def test_speech_language_helper():
    @dataclass
    class _Speech:
        language: str = " ko "

    @dataclass
    class _Config:
        speech: _Speech

    assert speech_language(_Config(_Speech())) == "ko"
    assert default_voice_for("melo") == "KR"


# --- MeloTTS backend (with a fake ``melo`` package) ------------------------


class _FakeTTS:
    def __init__(self, language: str, device: str) -> None:
        self.language = language
        self.hps = types.SimpleNamespace(
            data=types.SimpleNamespace(spk2id={language: 3}, sampling_rate=44100)
        )
        self.calls: list[tuple] = []

    def tts_to_file(self, text, speaker_id, path, speed=1.0, quiet=False):
        self.calls.append((text, speaker_id, speed))
        with open(path, "wb") as fh:
            fh.write(b"RIFFfake")


@pytest.fixture
def fake_melo(monkeypatch):
    api = types.ModuleType("melo.api")
    api.TTS = _FakeTTS
    pkg = types.ModuleType("melo")
    pkg.api = api
    monkeypatch.setitem(sys.modules, "melo", pkg)
    monkeypatch.setitem(sys.modules, "melo.api", api)
    return api


def test_melo_synthesizes_korean(fake_melo):
    from openjarvis.speech.melo_tts import MeloTTSBackend

    backend = MeloTTSBackend()
    assert backend.health()
    result = backend.synthesize("안녕하세요", voice_id="ko", speed=1.1)
    assert result.audio == b"RIFFfake"
    assert result.voice_id == "KR"
    model = backend._models["KR"]
    assert model.calls == [("안녕하세요", 3, 1.1)]


def test_melo_rejects_unknown_voice(fake_melo):
    from openjarvis.speech.melo_tts import MeloTTSBackend

    with pytest.raises(ValueError):
        MeloTTSBackend().synthesize("hi", voice_id="bm_george")


def test_melo_unhealthy_without_package(monkeypatch):
    from openjarvis.speech import melo_tts

    def _missing():
        raise ImportError("no melo")

    monkeypatch.setattr(melo_tts, "_import_melo", _missing)
    assert melo_tts.MeloTTSBackend().health() is False
