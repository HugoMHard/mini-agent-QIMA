import pytest

from qc.rules import evaluate, ratio


def test_exactly_at_threshold_is_not_an_alert() -> None:
    assert evaluate(10, 0, 1000) == {}  # 1.0% major
    assert evaluate(0, 30, 1000) == {}  # 3.0% minor
    assert evaluate(10, 25, 1000) == {}  # 3.5% overall


def test_one_unit_above_threshold_is_an_alert() -> None:
    assert list(evaluate(11, 0, 1000)) == ["major"]
    assert list(evaluate(0, 31, 1000)) == ["minor"]


def test_overall_alone_can_trigger() -> None:
    # 0.9% major + 2.8% minor: each is under its own threshold, the sum is 3.7%
    assert list(evaluate(9, 28, 1000)) == ["overall"]


def test_na_chi_sample_triggers_minor_and_overall() -> None:
    assert list(evaluate(0, 1300, 6100)) == ["minor", "overall"]


def test_invalid_data_is_refused() -> None:
    with pytest.raises(ValueError):
        ratio(5, 0)
    with pytest.raises(ValueError):
        ratio(-1, 100)
    with pytest.raises(TypeError):
        ratio(1.5, 100)
