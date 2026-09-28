"""Run the official judge_simulator.py without editing it.

The simulator only reads its CONFIGURATION constants (BOT_URL, LLM_PROVIDER, LLM_API_KEY,
LLM_MODEL, TEST_SCENARIO). This wrapper sets them from .env / flags, optionally wipes the bot
first (so re-runs aren't rejected as stale versions or suppressed as already-sent), then runs it.

    python scripts/run_judge.py                              # scenario 'all' vs localhost
    python scripts/run_judge.py --scenario full_evaluation   # scores every composed message
    python scripts/run_judge.py --url https://your-bot.example.com --no-reset

Env: JUDGE_LLM_PROVIDER (default anthropic if ANTHROPIC_API_KEY is set, else openai),
     JUDGE_LLM_API_KEY (default: that provider's key from .env), JUDGE_LLM_MODEL,
     OPENAI_BASE_URL (redirects the simulator's OpenAI calls to a compatible host, e.g. NVIDIA).
Scenarios: warmup, phase2_short, auto_reply_hell, intent_transition, hostile, all, full_evaluation
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402  (loads .env into os.environ)

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5", "openai": "gpt-4o-mini", "gemini": "gemini-2.5-flash", "groq": "openai/gpt-oss-120b"}


def reset(url: str) -> None:
    req = urllib.request.Request(f"{url.rstrip('/')}/v1/teardown", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            print(f"bot reset: {json.loads(r.read())}")
    except Exception as e:  # noqa: BLE001 — a failed reset shouldn't block the run
        print(f"bot reset skipped ({e})")


def _redirect_openai(judge, base: str) -> None:
    """Point the simulator's hard-coded api.openai.com calls at an OpenAI-compatible host."""
    original = judge.urlrequest.Request

    class Request(original):
        def __init__(self, url, *a, **kw):
            if isinstance(url, str) and url.startswith("https://api.openai.com/v1"):
                url = base + url[len("https://api.openai.com/v1"):]
            super().__init__(url, *a, **kw)

    judge.urlrequest.Request = Request


def _add_user_agent(judge) -> None:
    """Some hosts (e.g. Groq) reject urllib's default User-Agent with a 403; send a normal one."""
    original = judge.urlrequest.Request

    class Request(original):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            if not self.has_header("User-agent"):
                self.add_header("User-Agent", "vera-bot-judge/1.0")

    judge.urlrequest.Request = Request


def _cap_gemini_thinking(judge, budget: int) -> None:
    """Gemini 2.5+ thinks by default and the thoughts count against the simulator's 1500-token output cap,
    truncating the score JSON. Cap the thinking budget on generateContent calls."""
    original = judge.urlrequest.Request

    class Request(original):
        def __init__(self, url, data=None, *a, **kw):
            if isinstance(url, str) and ":generateContent" in url and data:
                body = json.loads(data)
                body.setdefault("generationConfig", {})["thinkingConfig"] = {"thinkingBudget": budget}
                data = json.dumps(body).encode("utf-8")
            super().__init__(url, data, *a, **kw)

    judge.urlrequest.Request = Request


def _retry_rate_limits(judge) -> None:
    """Free-tier keys (e.g. Gemini: 5 requests/min) return 429/503 in bursts; the simulator would then fall
    back to heuristic scores. Wait and retry instead so every message gets a real judge score."""
    def wrap(complete):
        def complete_with_retry(self, *a, **kw):
            for attempt in range(6):
                try:
                    return complete(self, *a, **kw)
                except judge.urlerror.HTTPError as e:
                    if e.code not in (429, 500, 503) or attempt == 5:
                        raise
                    time.sleep(min(60, 15 * (attempt + 1)))
        return complete_with_retry
    for obj in vars(judge).values():
        if isinstance(obj, type) and issubclass(obj, judge.LLMProvider) and obj is not judge.LLMProvider:
            obj.complete = wrap(obj.complete)


def main() -> None:
    load_settings()
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("BOT_URL", "http://localhost:8080"))
    ap.add_argument("--scenario", default=os.environ.get("TEST_SCENARIO", "all"))
    ap.add_argument("--no-reset", action="store_true", help="don't POST /v1/teardown before running")
    args = ap.parse_args()

    provider = os.environ.get("JUDGE_LLM_PROVIDER") or ("anthropic" if os.environ.get("ANTHROPIC_API_KEY") else "openai")
    key = os.environ.get("JUDGE_LLM_API_KEY") or os.environ.get(
        {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}.get(provider, ""), "")
    model = os.environ.get("JUDGE_LLM_MODEL") or DEFAULT_MODELS.get(provider, "")

    path = ROOT / "magicpin-ai-challenge" / "judge_simulator.py"
    spec = importlib.util.spec_from_file_location("judge_simulator", path)
    judge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(judge)
    judge.BOT_URL, judge.LLM_PROVIDER, judge.LLM_API_KEY = args.url, provider, key
    judge.LLM_MODEL, judge.TEST_SCENARIO = model, args.scenario
    base = (os.environ.get("OPENAI_BASE_URL") or "").rstrip("/")
    if provider == "openai" and base:
        _redirect_openai(judge, base)

    if provider == "gemini":
        _cap_gemini_thinking(judge, int(os.environ.get("JUDGE_GEMINI_THINKING_BUDGET") or 512))
    _add_user_agent(judge)
    _retry_rate_limits(judge)

    if not args.no_reset:
        reset(args.url)
    judge.main()


if __name__ == "__main__":
    main()
