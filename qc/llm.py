"""LLM access: live Gemini call, with a fallback on recorded responses.

Every live response is saved in mocks/llm_cache.json, keyed by a hash of the prompt.
When the live call is not possible (no API key, no network, quota exceeded, SDK not
installed), the recorded response for the same prompt is replayed. A prompt that was
never recorded returns text=None: the caller must send the report to human review
instead of guessing.
"""

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_PATH = PROJECT_DIR / "mocks" / "llm_cache.json"
DEFAULT_MODEL = "gemini-3.5-flash"


@dataclass
class LLMResult:
    text: str | None  # raw JSON text returned by the model, None if no answer
    source: str  # "live", "cache" or "unavailable" (used by the tool metrics)
    latency_s: float


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return  # variables can still come from the real environment
    load_dotenv(PROJECT_DIR / ".env")


class LLMClient:
    def __init__(self, api_key: str | None = None, model: str | None = None,
                 cache_path: str | Path = DEFAULT_CACHE_PATH,
                 max_attempts: int = 4, timeout_s: int = 30) -> None:
        _load_dotenv()
        self.api_key: str = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.model: str = model or os.getenv("GEMINI_MODEL") or DEFAULT_MODEL
        self.cache_path: Path = Path(cache_path)
        self.cache: dict[str, dict[str, str]] = json.loads(self.cache_path.read_text(encoding="utf-8")) if self.cache_path.exists() else {}
        self.max_attempts: int = max_attempts
        self.timeout_s: int = timeout_s
        self._client: object | None = None

    def complete(self, prompt: str) -> LLMResult:
        start = time.perf_counter()
        key = hashlib.sha256(prompt.encode()).hexdigest()

        if self.api_key:
            for attempt in range(1, self.max_attempts + 1):
                try:
                    text = self._call_gemini(prompt)
                except Exception as exc:  # network, quota (429), bad key, missing SDK: all handled the same way
                    log.warning("LLM call failed (attempt %d/%d): %s: %s",
                                attempt, self.max_attempts, type(exc).__name__, exc)
                    if attempt < self.max_attempts:
                        time.sleep(20 * attempt)  # free tier allows ~5 calls/minute, the API asks for ~40s
                    continue
                self.cache[key] = {"model": self.model, "prompt": prompt, "response": text}
                self._save_cache()
                return LLMResult(text, "live", time.perf_counter() - start)
            log.warning("Live LLM unavailable, using recorded responses for the rest of the run")
            self.api_key = ""  # bad key, retired model or daily quota: do not wait 2 minutes again for each report

        recorded = self.cache.get(key)
        if recorded:
            return LLMResult(recorded["response"], "cache", time.perf_counter() - start)
        log.warning("No recorded response for this prompt: report needs human review")
        return LLMResult(None, "unavailable", time.perf_counter() - start)

    def _call_gemini(self, prompt: str) -> str:
        from google import genai  # imported here so the pipeline runs offline without the SDK
        from google.genai import types

        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=self.timeout_s * 1000),  # milliseconds
            )
        response = self._client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0),
        )
        if not response.text:
            raise ValueError("empty response from the model")
        return response.text

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
