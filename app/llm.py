"""LLM client with zero third-party dependencies (stdlib urllib in a worker thread).

Providers: Anthropic Messages API (default) and OpenAI Chat Completions. Calls are
bounded by a timeout and a concurrency semaphore. temperature=0 is sent for determinism;
if a model rejects the parameter, the call is retried once without it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import urllib.error
import urllib.request

from .config import Settings

log = logging.getLogger("vera.llm")


class LLMError(Exception):
    pass


def extract_json(text: str) -> dict:
    """Parse the first JSON object in a model response (tolerates code fences / prose)."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start:end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    raise LLMError("model did not return a JSON object")


class LLMClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self._sem: asyncio.Semaphore | None = None
        self._no_temperature: set[str] = set()
        self.stats = {"calls": 0, "errors": 0, "timeouts": 0, "total_latency_s": 0.0}

    @property
    def enabled(self) -> bool:
        return self.s.llm_enabled

    def _semaphore(self) -> asyncio.Semaphore:
        if self._sem is None:
            self._sem = asyncio.Semaphore(max(1, self.s.llm_concurrency))
        return self._sem

    async def complete_json(self, system: str, messages: list[dict], model: str, timeout: float) -> dict:
        if not self.enabled:
            raise LLMError("LLM disabled")
        async with self._semaphore():
            t0 = time.monotonic()
            self.stats["calls"] += 1
            try:
                text = await asyncio.wait_for(
                    asyncio.to_thread(self._call, system, messages, model, timeout), timeout=timeout + 0.5)
            except asyncio.TimeoutError:
                self.stats["timeouts"] += 1
                raise LLMError(f"timeout after {timeout}s")
            except LLMError:
                self.stats["errors"] += 1
                raise
            finally:
                self.stats["total_latency_s"] += time.monotonic() - t0
        return extract_json(text)

    # ------------------------------------------------------------------ transport
    def _call(self, system: str, messages: list[dict], model: str, timeout: float) -> str:
        if self.s.llm_provider == "openai":
            return self._call_openai(system, messages, model, timeout)
        return self._call_anthropic(system, messages, model, timeout)

    def _post(self, url: str, headers: dict, body: dict, timeout: float) -> dict:
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            raise LLMError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise LLMError(f"network error: {e}") from None

    def _call_anthropic(self, system: str, messages: list[dict], model: str, timeout: float) -> str:
        headers = {"x-api-key": self.s.anthropic_api_key, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
        body = {"model": model, "max_tokens": self.s.llm_max_tokens, "system": system, "messages": messages}
        if model not in self._no_temperature:
            body["temperature"] = 0
        try:
            data = self._post("https://api.anthropic.com/v1/messages", headers, body, timeout)
        except LLMError as e:
            if "temperature" in str(e) and "temperature" in body:
                self._no_temperature.add(model)
                body.pop("temperature")
                data = self._post("https://api.anthropic.com/v1/messages", headers, body, timeout)
            else:
                raise
        parts = [c.get("text", "") for c in data.get("content", []) if c.get("type") == "text"]
        if not parts:
            raise LLMError("empty completion")
        return "".join(parts)

    def _call_openai(self, system: str, messages: list[dict], model: str, timeout: float) -> str:
        headers = {"Authorization": f"Bearer {self.s.openai_api_key}", "content-type": "application/json"}
        body = {"model": model, "messages": [{"role": "system", "content": system}] + messages,
                "response_format": {"type": "json_object"}, "max_tokens": self.s.llm_max_tokens}
        if model not in self._no_temperature:
            body["temperature"] = 0
        try:
            data = self._post("https://api.openai.com/v1/chat/completions", headers, body, timeout)
        except LLMError as e:
            if "temperature" in str(e) and "temperature" in body:
                self._no_temperature.add(model)
                body.pop("temperature")
                data = self._post("https://api.openai.com/v1/chat/completions", headers, body, timeout)
            else:
                raise
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise LLMError("unexpected OpenAI response shape") from None
