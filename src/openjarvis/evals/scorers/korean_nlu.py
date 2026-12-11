"""Korean NLU scorer -- LLM judge with per-item criteria.

Korean idioms, rhetorical questions and colloquial speech rarely have a
single canonical wording, so exact match is not useful.  The judge gets
the original utterance, the intended meaning, and item-specific criteria
(including speech-level rules for ``respond`` items) and returns yes/no.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, Tuple

from openjarvis.evals.core.scorer import LLMJudgeScorer
from openjarvis.evals.core.types import EvalRecord

LOGGER = logging.getLogger(__name__)

_JUDGE_PROMPT = """You are a native Korean speaker grading an AI assistant's understanding of Korean.

Item type: {item_type}
Task: {task}
{context_line}User utterance (Korean): {utterance}
Intended meaning / expected behaviour: {gold}
Grading criteria: {criteria}

Assistant answer:
{answer}

Decide whether the assistant answer satisfies the grading criteria. Wording
does not need to match; judge the meaning. For "respond" tasks also judge the
speech level (존댓말/반말) as the criteria describe.

Your response MUST use exactly this format:
reasoning: <brief explanation>
correct: <yes or no>"""

_CORRECT_RE = re.compile(r"^\s*correct:\s*(yes|no)\b", re.MULTILINE | re.IGNORECASE)


def parse_verdict(raw: str) -> Optional[bool]:
    """Extract the yes/no verdict from judge output, or None if absent."""
    match = _CORRECT_RE.search(raw or "")
    if not match:
        return None
    return match.group(1).lower() == "yes"


class KoreanNLUScorer(LLMJudgeScorer):
    """Score Korean interpretation / register-appropriate responses."""

    scorer_id = "korean_nlu"

    def score(
        self,
        record: EvalRecord,
        model_answer: str,
    ) -> Tuple[Optional[bool], Dict[str, Any]]:
        if not model_answer or not model_answer.strip():
            return False, {"reason": "empty_response"}

        meta = record.metadata or {}
        context = str(meta.get("context", "")).strip()
        prompt = _JUDGE_PROMPT.format(
            item_type=meta.get("type", record.subject),
            task=meta.get("task", "interpret"),
            context_line=f"Situation: {context}\n" if context else "",
            utterance=meta.get("utterance", ""),
            gold=record.reference,
            criteria=meta.get("criteria", ""),
            answer=model_answer.strip(),
        )

        try:
            raw = self._ask_judge(prompt, temperature=0.0, max_tokens=1024)
        except Exception as exc:  # noqa: BLE001 - judge backends vary
            LOGGER.error("Korean NLU judge failed: %s", exc)
            return None, {"match_type": "judge_error", "error": str(exc)}

        verdict = parse_verdict(raw)
        result_meta: Dict[str, Any] = {
            "match_type": "llm_judge",
            "raw_judge_output": raw,
            "type": meta.get("type", record.subject),
        }
        if verdict is None:
            result_meta["reason"] = "unparseable_judge_output"
        return verdict, result_meta


__all__ = ["KoreanNLUScorer", "parse_verdict"]
