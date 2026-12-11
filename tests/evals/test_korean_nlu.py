"""Tests for the Korean NLU benchmark dataset and scorer."""

from __future__ import annotations

from unittest.mock import MagicMock

from openjarvis.evals.datasets.korean_nlu import _ITEMS, KoreanNLUDataset
from openjarvis.evals.scorers.korean_nlu import KoreanNLUScorer, parse_verdict

_TYPES = {
    "idiom",
    "honorific",
    "rhetorical",
    "colloquial",
    "ellipsis",
    "ambiguity",
    "register",
}


def test_items_are_well_formed() -> None:
    for item in _ITEMS:
        assert item["type"] in _TYPES
        assert item["task"] in {"interpret", "respond"}
        for key in ("utterance", "gold", "criteria"):
            assert item[key].strip(), f"{key} empty in {item}"


def test_every_type_is_covered() -> None:
    assert {item["type"] for item in _ITEMS} == _TYPES


def test_load_all_records() -> None:
    ds = KoreanNLUDataset()
    ds.load()
    assert ds.size() == len(_ITEMS)
    records = list(ds.iter_records())
    assert len({r.record_id for r in records}) == len(records)
    first = records[0]
    assert first.metadata["utterance"] in first.problem
    assert first.category == "chat"


def test_split_filters_by_type_and_max_samples() -> None:
    ds = KoreanNLUDataset()
    ds.load(split="register")
    assert ds.size() > 0
    assert all(r.subject == "register" for r in ds.iter_records())

    ds.load(max_samples=3, seed=1)
    assert ds.size() == 3


def test_context_is_rendered_in_prompt() -> None:
    ds = KoreanNLUDataset()
    ds.load(split="ellipsis")
    for record in ds.iter_records():
        assert "상황:" in record.problem


def test_parse_verdict() -> None:
    assert parse_verdict("reasoning: ok\ncorrect: yes") is True
    assert parse_verdict("reasoning: no\nCorrect: NO") is False
    assert parse_verdict("no verdict here") is None


def _scorer(judge_output: str) -> KoreanNLUScorer:
    backend = MagicMock()
    backend.generate.return_value = judge_output
    return KoreanNLUScorer(backend, "judge-model")


def _record():
    ds = KoreanNLUDataset()
    ds.load(split="idiom", max_samples=1)
    return next(iter(ds.iter_records()))


def test_scorer_uses_judge_verdict() -> None:
    record = _record()
    ok, meta = _scorer("reasoning: fine\ncorrect: yes").score(record, "매우 바쁘다.")
    assert ok is True
    assert meta["match_type"] == "llm_judge"

    bad, _ = _scorer("reasoning: literal\ncorrect: no").score(record, "눈이 아프다.")
    assert bad is False


def test_scorer_passes_criteria_to_judge() -> None:
    record = _record()
    scorer = _scorer("correct: yes")
    scorer.score(record, "답변")
    prompt = scorer._judge_backend.generate.call_args.args[0]
    assert record.metadata["criteria"] in prompt
    assert record.metadata["utterance"] in prompt


def test_scorer_empty_answer_and_unparseable() -> None:
    record = _record()
    assert _scorer("correct: yes").score(record, "  ")[0] is False
    verdict, meta = _scorer("???").score(record, "답변")
    assert verdict is None
    assert meta["reason"] == "unparseable_judge_output"


def test_scorer_judge_error_returns_none() -> None:
    backend = MagicMock()
    backend.generate.side_effect = RuntimeError("boom")
    verdict, meta = KoreanNLUScorer(backend, "m").score(_record(), "답변")
    assert verdict is None
    assert meta["match_type"] == "judge_error"
