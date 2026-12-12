import json
from pathlib import Path

import pytest

from qc.llm import LLMClient


def make_client(tmp_path: Path, api_key: str = "", cache: dict | None = None) -> LLMClient:
    cache_path = tmp_path / "cache.json"
    if cache is not None:
        cache_path.write_text(json.dumps(cache))
    return LLMClient(api_key=api_key, cache_path=cache_path, max_attempts=1)


def test_no_key_and_nothing_recorded_returns_unavailable(tmp_path: Path) -> None:
    result = make_client(tmp_path).complete("prompt")
    assert result.text is None and result.source == "unavailable"


def test_live_answer_is_recorded_then_replayed_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    online = make_client(tmp_path, api_key="fake-key")
    monkeypatch.setattr(online, "_call_gemini", lambda prompt: '{"major": 1}')
    assert online.complete("prompt").source == "live"

    offline = make_client(tmp_path)  # no key: must read what the live run recorded
    result = offline.complete("prompt")
    assert result.text == '{"major": 1}' and result.source == "cache"


def test_api_error_falls_back_to_recorded_answer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    online = make_client(tmp_path, api_key="fake-key")
    monkeypatch.setattr(online, "_call_gemini", lambda prompt: '{"major": 1}')
    online.complete("prompt")

    def no_network(prompt: str) -> str:
        raise ConnectionError("no internet")

    failing = make_client(tmp_path, api_key="fake-key")
    monkeypatch.setattr(failing, "_call_gemini", no_network)
    result = failing.complete("prompt")
    assert result.text == '{"major": 1}' and result.source == "cache"


def test_live_is_switched_off_after_a_failed_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def always_fails(prompt: str) -> str:
        calls.append(prompt)
        raise RuntimeError("404 model not found")

    client = make_client(tmp_path, api_key="fake-key")
    monkeypatch.setattr(client, "_call_gemini", always_fails)
    client.complete("report 1")
    client.complete("report 2")  # must not try the API again
    assert calls == ["report 1"]
