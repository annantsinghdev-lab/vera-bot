"""Full expanded dataset (official generator): all 100 triggers, including 75 generated ones
with placeholder payloads, composed at today's wall clock. Every message must be grounded
and free of placeholder artefacts."""

from __future__ import annotations

import asyncio
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT, settings
from app.facts import build_fact_sheet
from app.service import VeraService
from app.timeutil import anchor_now, parse_iso
from app.validator import validate
from scripts.load_dataset import iter_contexts

GEN = ROOT / "magicpin-ai-challenge" / "dataset" / "generate_dataset.py"
WALL_CLOCK = "2026-09-28T02:00:00Z"


@unittest.skipUnless(GEN.exists(), "generate_dataset.py not present")
class ExpandedDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name) / "expanded"
        subprocess.run([sys.executable, str(GEN), "--seed-dir", str(GEN.parent), "--out", str(out)],
                       check=True, capture_output=True)

        async def go():
            svc = VeraService(settings())
            for scope, cid, payload in iter_contexts(out, include_triggers=True):
                await svc.handle_context({"scope": scope, "context_id": cid, "version": 1, "payload": payload})
            ids = [cid for cid, _ in svc.store.items("trigger")]
            actions = []
            for tid in ids:  # one per tick, like the judge's small batches
                actions += (await svc.handle_tick({"now": WALL_CLOCK, "available_triggers": [tid]}))["actions"]
            return svc, ids, actions
        cls.svc, cls.ids, cls.actions = asyncio.run(go())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        self.assertEqual(self.svc.healthz()["contexts_loaded"],
                         {"category": 5, "merchant": 50, "customer": 200, "trigger": 100})
        self.assertGreaterEqual(len(self.actions), 90)  # the rest: customers who opted out of reminders

    def test_every_message_is_grounded_and_clean(self):
        now = parse_iso(WALL_CLOCK)
        for a in self.actions:
            with self.subTest(trigger=a["trigger_id"]):
                body = a["body"]
                for junk in ("None", "placeholder", "metric or topic", "()", "Dr. Dr.", "  "):
                    self.assertNotIn(junk, body)
                bundle, _ = self.svc.resolver.resolve(a["trigger_id"])
                fs = build_fact_sheet(bundle, anchor_now(now, bundle.trigger["expires_dt"]))
                hard, _ = validate(body, fs)
                self.assertEqual(hard, [], body)


if __name__ == "__main__":
    unittest.main()
