import json
from pathlib import Path

import pytest

from qc.extractor import Extraction, build_prompt, extract
from qc.llm import LLMClient, LLMResult
from qc.rules import check_consistency

GOOD_ANSWER = json.dumps({
    "major": {"count": 0, "confidence": "high", "evidence": ["no critical defects"]},
    "minor": {"count": 12, "confidence": "medium", "evidence": ["a dozen units"]},
})


def run(text: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Extraction:
    """Run extract() with a client that always answers `text`."""
    client = LLMClient(api_key="", cache_path=tmp_path / "cache.json")
    monkeypatch.setattr(client, "complete", lambda prompt: LLMResult(text, "cache", 0.0))
    return extract("x", "y", client)


def test_valid_answer_is_parsed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = run(GOOD_ANSWER, tmp_path, monkeypatch)
    assert result.error is None and not result.needs_review
    assert (result.major, result.minor, result.confidence) == (0, 12, "medium")
    assert result.evidence["minor"] == ["a dozen units"]


def test_unusable_answers_go_to_review(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad_answers = [
        None,  # no LLM answer at all
        "not json",
        "[]",
        '{"major": {"count": 1, "confidence": "high", "evidence": []}}',  # minor missing
        GOOD_ANSWER.replace("12", "11.5"),  # half a unit
        GOOD_ANSWER.replace("12", "-3"),
        GOOD_ANSWER.replace('"medium"', '"sure"'),
    ]
    for text in bad_answers:
        result = run(text, tmp_path, monkeypatch)
        assert result.error is not None and result.needs_review, text


def test_null_count_needs_review(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unknown = json.dumps({
        "major": {"count": None, "confidence": "low", "evidence": ["several units"]},
        "minor": {"count": 0, "confidence": "high", "evidence": ["none"]},
    })
    result = run(unknown, tmp_path, monkeypatch)
    assert result.error is None and result.major is None and result.needs_review


def test_notes_are_quoted_in_the_prompt() -> None:
    prompt = build_prompt('say "hi"', "line1\nline2")
    assert '"say \\"hi\\""' in prompt and '"line1\\nline2"' in prompt


def test_consistency_check() -> None:
    assert check_consistency(3, 100, 59) != []
    assert check_consistency(0, 45, 166) == []
    assert check_consistency(10, 10, 20) == []
