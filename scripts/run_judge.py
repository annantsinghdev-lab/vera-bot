"""Run the official judge_simulator.py without editing it.

The simulator only reads its CONFIGURATION constants (BOT_URL, LLM_PROVIDER, LLM_API_KEY,
LLM_MODEL, TEST_SCENARIO). This wrapper sets them from .env / flags, optionally wipes the bot
first (so re-runs aren't rejected as stale versions or suppressed as already-sent), then runs it.

    python scripts/run_judge.py                              # scenario 'all' vs localhost
    python scripts/run_judge.py --scenario full_evaluation   # scores every composed message
    python scripts/run_judge.py --url https://your-bot.example.com --no-reset

Env: JUDGE_LLM_PROVIDER (default anthropic if ANTHROPIC_API_KEY is set, else openai),
     JUDGE_LLM_API_KEY (default: that provider's key from .env), JUDGE_LLM_MODEL.
Scenarios: warmup, phase2_short, auto_reply_hell, intent_transition, hostile, all, full_evaluation
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402  (loads .env into os.environ)

DEFAULT_MODELS = {"anthropic": "claude-sonnet-5", "openai": "gpt-4o-mini"}


def reset(url: str) -> None:
    req = urllib.request.Request(f"{url.rstrip('/')}/v1/teardown", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            print(f"bot reset: {json.loads(r.read())}")
    except Exception as e:  # noqa: BLE001 — a failed reset shouldn't block the run
        print(f"bot reset skipped ({e})")


def main() -> None:
    load_settings()
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("BOT_URL", "http://localhost:8080"))
    ap.add_argument("--scenario", default=os.environ.get("TEST_SCENARIO", "all"))
    ap.add_argument("--no-reset", action="store_true", help="don't POST /v1/teardown before running")
    args = ap.parse_args()

    provider = os.environ.get("JUDGE_LLM_PROVIDER") or ("anthropic" if os.environ.get("ANTHROPIC_API_KEY") else "openai")
    key = os.environ.get("JUDGE_LLM_API_KEY") or os.environ.get(
        {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}.get(provider, ""), "")
    model = os.environ.get("JUDGE_LLM_MODEL") or DEFAULT_MODELS.get(provider, "")

    path = ROOT / "magicpin-ai-challenge" / "judge_simulator.py"
    spec = importlib.util.spec_from_file_location("judge_simulator", path)
    judge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(judge)
    judge.BOT_URL, judge.LLM_PROVIDER, judge.LLM_API_KEY = args.url, provider, key
    judge.LLM_MODEL, judge.TEST_SCENARIO = model, args.scenario

    if not args.no_reset:
        reset(args.url)
    judge.main()


if __name__ == "__main__":
    main()
