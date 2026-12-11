"""Built-in language guidance for the system prompt.

``[system_prompt] language = "ko"`` adds the bundled guidance in
``prompt/locales/ko.md``: which language to answer in, which speech level
to use, and how to read idioms, indirect requests and colloquial speech.
Languages without a bundled file add nothing.
"""

from __future__ import annotations

from importlib import resources

_ALIASES = {
    "korean": "ko",
    "한국어": "ko",
}


def normalize_language(language: str) -> str:
    """Return the base language code, e.g. ``"ko-KR"`` -> ``"ko"``."""
    code = (language or "").strip().lower().replace("_", "-")
    if not code:
        return ""
    code = _ALIASES.get(code, code)
    return code.split("-", 1)[0]


def is_korean(language: str) -> bool:
    """True when ``language`` names Korean (``ko``, ``ko-KR``, ``korean``)."""
    return normalize_language(language) == "ko"


def load_language_guidance(language: str) -> str:
    """Return the bundled guidance for ``language``, or ``""`` if none."""
    code = normalize_language(language)
    if not code or not code.isalpha():
        return ""
    try:
        path = resources.files("openjarvis.prompt").joinpath("locales", f"{code}.md")
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8").strip()
    except (FileNotFoundError, ModuleNotFoundError, OSError):
        return ""


__all__ = ["is_korean", "load_language_guidance", "normalize_language"]
