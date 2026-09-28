"""LLM path with a fake provider: validation, repair, fallback, timeout and caching."""

from __future__ import annotations

import asyncio
import json
import unittest

from tests.helpers import loaded_service, run, seeds, tick
from app.llm import LLMError


class FakeLLM:
    """Stands in for LLMClient.complete_json; scripted responses per call."""

    def __init__(self, responses, delay: float = 0.0):
        self.responses = list(responses)
        self.delay = delay
        self.calls = 0

    async def __call__(self, system, messages, model, timeout):
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if not self.responses:
            raise LLMError("no more scripted responses")
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


GOOD = {"body": "Dr. Meera, JIDA Oct 2026 p.14 just landed: a 2,100-patient trial found 3-month fluoride varnish "
                "recall cut caries recurrence 38% vs 6-month in high-risk adults — that's your 124 high-risk adult "
                "patients. Want the 3-line summary and a patient WhatsApp draft?",
        "cta": "binary_yes_no", "rationale": "Research digest with citation; cohort match.", "next_step": "send the summary"}
FABRICATED = {**GOOD, "body": GOOD["body"].replace("124", "22 of your 124").replace("38%", "57%")}


def _svc_with(fake: FakeLLM, **overrides):
    async def go():
        svc = await loaded_service(llm_disabled=False, anthropic_api_key="test", precompose=False, **overrides)
        svc.llm.complete_json = fake
        return svc
    return go


class LLMPath(unittest.TestCase):
    def test_valid_llm_output_is_used(self):
        async def go():
            svc = await _svc_with(FakeLLM([GOOD]))()
            return await tick(svc, "trg_001_research_digest_dentists")
        a = run(go())["actions"][0]
        self.assertEqual(a["body"], GOOD["body"])

    def test_fabrication_is_repaired(self):
        fake = FakeLLM([FABRICATED, GOOD])

        async def go():
            svc = await _svc_with(fake)()
            return await tick(svc, "trg_001_research_digest_dentists")
        a = run(go())["actions"][0]
        self.assertEqual(a["body"], GOOD["body"])
        self.assertEqual(fake.calls, 2)

    def test_unfixable_output_falls_back_to_template(self):
        async def go():
            svc = await _svc_with(FakeLLM([FABRICATED, FABRICATED]))()
            return await tick(svc, "trg_001_research_digest_dentists")
        a = run(go())["actions"][0]
        self.assertNotIn("57%", a["body"])
        self.assertIn("38%", a["body"])

    def test_provider_errors_fall_back(self):
        async def go():
            svc = await _svc_with(FakeLLM([LLMError("HTTP 500"), LLMError("HTTP 500")]))()
            return await tick(svc, "trg_001_research_digest_dentists")
        self.assertIn("JIDA", run(go())["actions"][0]["body"])

    def test_slow_llm_respects_tick_budget(self):
        async def go():
            svc = await _svc_with(FakeLLM([GOOD], delay=3.0), tick_budget_s=0.5)()
            loop = asyncio.get_running_loop()
            t0 = loop.time()
            out = await tick(svc, "trg_001_research_digest_dentists")
            return out, loop.time() - t0
        out, elapsed = run(go())
        self.assertLess(elapsed, 1.5)
        self.assertIn("JIDA", out["actions"][0]["body"])  # template fallback

    def test_precompose_on_push_is_reused_at_tick(self):
        fake = FakeLLM([GOOD])

        async def go():
            svc = await loaded_service(llm_disabled=False, anthropic_api_key="test", precompose=True, with_triggers=False)
            svc.llm.complete_json = fake
            trg = next(t for t in seeds("trigger") if t["id"] == "trg_001_research_digest_dentists")
            await svc.handle_context({"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg,
                                      "delivered_at": "2026-04-26T10:32:00Z"})
            await asyncio.sleep(0.05)  # background composition finishes
            return await tick(svc, trg["id"])
        a = run(go())["actions"][0]
        self.assertEqual(a["body"], GOOD["body"])
        self.assertEqual(fake.calls, 1)  # composed once, at push time

    def test_same_inputs_same_output(self):
        async def go():
            outs = []
            for _ in range(2):
                svc = await _svc_with(FakeLLM([GOOD]))()
                outs.append((await tick(svc, "trg_001_research_digest_dentists"))["actions"][0])
            return outs
        a, b = run(go())
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))



class ProviderRouting(unittest.TestCase):
    """A '<route>:<model>' fallback goes to that host with its own key; plain names use the main host."""

    def test_route_prefix(self):
        from app.llm import LLMClient
        from tests.helpers import settings
        client = LLMClient(settings(openai_base_url="https://main.example/v1", openai_api_key="main-key",
                                    openai_routes={"groq": ("https://groq.example/v1", "groq-key")}))
        self.assertEqual(client._route("groq:qwen/qwen3.8-27b"), ("https://groq.example/v1", "groq-key", "qwen/qwen3.8-27b"))
        self.assertEqual(client._route("nvidia/nemotron"), ("https://main.example/v1", "main-key", "nvidia/nemotron"))
        # an unknown prefix is part of the model name (e.g. OpenRouter's ':free' suffix style)
        self.assertEqual(client._route("gemini:x")[1], "main-key")


if __name__ == "__main__":
    unittest.main()
