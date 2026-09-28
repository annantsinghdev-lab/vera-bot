"""Runs the OFFICIAL judge_simulator.py scenarios against the bot over HTTP.

Only the judge's scoring LLM is replaced by a stub (no API key needed); every request the
simulator makes to the bot — warmup, auto-reply hell, intent transition, hostile, full
evaluation with wall-clock `now` — is the real thing.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import threading
import unittest

from tests.helpers import ROOT, settings
from app.server_stdlib import make_server
from app.service import VeraService

JUDGE_PATH = ROOT / "magicpin-ai-challenge" / "judge_simulator.py"


class StubLLM:
    """Plays the judge's scoring model: returns a fixed, valid score JSON."""

    def __init__(self):
        self.prompts = []

    def name(self):
        return "stub"

    def complete(self, prompt, system=None):
        self.prompts.append(prompt)
        return json.dumps({"specificity": 8, "specificity_reason": "stub", "category_fit": 8, "category_fit_reason": "",
                           "merchant_fit": 8, "merchant_fit_reason": "", "decision_quality": 8,
                           "decision_quality_reason": "", "engagement_compulsion": 8, "engagement_reason": "",
                           "hint": ""})


@unittest.skipUnless(JUDGE_PATH.exists(), "judge_simulator.py not present")
class OfficialJudgeScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.svc = make_server("127.0.0.1", 0, VeraService(settings()))
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        spec = importlib.util.spec_from_file_location("judge_simulator", JUDGE_PATH)
        cls.judge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.judge)
        cls.judge.BOT_URL = cls.url

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _run(self, scenario: str) -> tuple[str, StubLLM]:
        self.svc.teardown()
        llm = StubLLM()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = self.judge.JudgeSimulator(llm).run(scenario)
        out = re.sub(r"\x1b\[[0-9;]*m", "", buf.getvalue())
        self.assertTrue(ok, out)
        return out, llm

    def test_all_reply_scenarios(self):
        out, _ = self._run("all")
        self.assertNotIn("[FAIL]", out, out)
        self.assertIn("Bot ENDED — detected auto-reply pattern", out)
        self.assertIn("Bot correctly switched to ACTION mode", out)
        self.assertIn("Bot correctly ENDED on hostile message", out)

    def test_full_evaluation_scores_messages(self):
        out, llm = self._run("full_evaluation")
        self.assertNotIn("Tick failed", out)
        scored = len(llm.prompts)
        # 25 seed triggers; customer contexts are never pushed by the simulator, so the
        # customer-scoped ones are (correctly) skipped rather than hallucinated
        self.assertGreaterEqual(scored, 18, out)
        for prompt in llm.prompts:
            body = prompt.split("=== BOT'S MESSAGE ===")[1]
            self.assertNotIn("None", body)
            self.assertNotRegex(body, r"-\d+ (days|din)")

    def test_phase2_short(self):
        out, llm = self._run("phase2_short")
        self.assertIn("Bot returned", out)
        self.assertGreaterEqual(len(llm.prompts), 1)


if __name__ == "__main__":
    unittest.main()
