import json

from qc.extractor import build_prompt, extract
from qc.llm import LLMResult
from qc.rules import check_consistency

GOOD_ANSWER = json.dumps({
    "major": {"count": 0, "confidence": "high", "evidence": ["no critical defects"]},
    "minor": {"count": 12, "confidence": "medium", "evidence": ["a dozen units"]},
})


class FakeClient:
    def __init__(self, text: str | None, source: str = "cache") -> None:
        self.text = text
        self.source = source

    def complete(self, prompt: str) -> LLMResult:
        return LLMResult(self.text, self.source, 0.0)


def test_valid_answer_is_parsed() -> None:
    result = extract("none", "a dozen units", FakeClient(GOOD_ANSWER))
    assert result.error is None and not result.needs_review
    assert result.major is not None and result.major.count == 0
    assert result.minor is not None and result.minor.count == 12


def test_unusable_answers_go_to_review() -> None:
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
        result = extract("x", "y", FakeClient(text))
        assert result.error is not None and result.needs_review, text


def test_null_count_or_low_confidence_needs_review() -> None:
    unknown = json.dumps({
        "major": {"count": None, "confidence": "low", "evidence": ["several units"]},
        "minor": {"count": 0, "confidence": "high", "evidence": ["none"]},
    })
    result = extract("several units", "none", FakeClient(unknown))
    assert result.error is None and result.needs_review


def test_notes_are_quoted_in_the_prompt() -> None:
    prompt = build_prompt('say "hi"', "line1\nline2")
    assert '"say \\"hi\\""' in prompt and '"line1\\nline2"' in prompt


def test_consistency_check() -> None:
    assert check_consistency(3, 100, 59) != []
    assert check_consistency(0, 45, 166) == []
    assert check_consistency(10, 10, 20) == []
