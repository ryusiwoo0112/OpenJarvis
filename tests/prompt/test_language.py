"""Tests for built-in language guidance ([system_prompt] language)."""

from __future__ import annotations

from openjarvis.core.config import MemoryFilesConfig, SystemPromptConfig
from openjarvis.prompt.builder import SystemPromptBuilder
from openjarvis.prompt.language import (
    is_korean,
    load_language_guidance,
    normalize_language,
)


def test_normalize_language() -> None:
    assert normalize_language("ko") == "ko"
    assert normalize_language("ko-KR") == "ko"
    assert normalize_language("ko_KR") == "ko"
    assert normalize_language(" Korean ") == "ko"
    assert normalize_language("한국어") == "ko"
    assert normalize_language("") == ""
    assert is_korean("ko-KR")
    assert not is_korean("en")


def test_korean_guidance_is_bundled() -> None:
    text = load_language_guidance("ko")
    assert "해요체" in text
    assert "관용구" in text


def test_unknown_or_unsafe_language_returns_empty() -> None:
    assert load_language_guidance("xx") == ""
    assert load_language_guidance("../builder") == ""
    assert load_language_guidance("") == ""


def _builder(language: str) -> SystemPromptBuilder:
    return SystemPromptBuilder(
        agent_template="You are Jarvis.",
        memory_files_config=MemoryFilesConfig(
            soul_path="", memory_path="", user_path=""
        ),
        system_prompt_config=SystemPromptConfig(
            language=language, include_current_time=False
        ),
    )


def test_builder_adds_korean_section_after_template() -> None:
    builder = _builder("ko")
    names = [s.name for s in builder.sections()]
    assert names.index("language") == names.index("agent_template") + 1
    prompt = builder.build()
    assert prompt.startswith("You are Jarvis.")
    assert "해요체" in prompt


def test_builder_without_language_is_unchanged() -> None:
    builder = _builder("")
    assert "language" not in [s.name for s in builder.sections()]
    assert "해요체" not in builder.build()
