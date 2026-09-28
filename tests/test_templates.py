"""Grounding tests: every template, for every seed trigger, must pass the validator —
no number that isn't in the fact sheet, no URL, no taboo word, correct salutation."""

from __future__ import annotations

import unittest

from tests.helpers import NOW, loaded_service, run, seeds
from app.facts import build_fact_sheet
from app.templates import compose_template, deliverable
from app.timeutil import parse_iso
from app.validator import taboo_hits, ungrounded_numbers, validate


class TemplateGrounding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.svc = run(loaded_service())
        cls.now = parse_iso(NOW)

    def _sheets(self):
        for t in seeds("trigger"):
            bundle, why = self.svc.resolver.resolve(t["id"])
            self.assertIsNotNone(bundle, f"{t['id']} unresolved: {why}")
            yield t["id"], bundle, build_fact_sheet(bundle, self.now)

    def test_every_seed_template_is_grounded(self):
        for tid, bundle, fs in self._sheets():
            with self.subTest(trigger=tid):
                out = compose_template(fs)
                hard, soft = validate(out["body"], fs, expect_salutation=bundle.customer is None)
                self.assertEqual(hard, [], out["body"])
                self.assertEqual(soft, [], out["body"])
                self.assertLess(len(out["body"]), 900)
                self.assertTrue(out["rationale"])

    def test_every_deliverable_is_grounded(self):
        for tid, _bundle, fs in self._sheets():
            with self.subTest(trigger=tid):
                out = deliverable(fs, "do the next step", "yes")
                self.assertEqual(ungrounded_numbers(out["body"], fs, ("yes",)), [], out["body"])
                self.assertEqual(taboo_hits(out["body"], fs), [])

    def test_fact_sheet_excludes_diagnoses(self):
        bundle, _ = self.svc.resolver.resolve("trg_019_chronic_refill_grandfather")
        fs = build_fact_sheet(bundle, self.now)
        customer = str(fs["customer"]).lower()
        for diagnosis in ("diabetes", "hypertension", "dyslipidemia", "chronic_conditions"):
            self.assertNotIn(diagnosis, customer)
        self.assertNotIn("diabetes_t2", str(fs).lower())

    def test_stale_counter_is_replaced_by_computed_days(self):
        bundle, _ = self.svc.resolver.resolve("trg_006_festival_diwali")
        fs = build_fact_sheet(bundle, parse_iso("2026-10-01T10:00:00Z"))
        self.assertEqual(fs["derived"]["days_until_event"], 30)
        self.assertNotIn("days_until", fs["trigger"]["payload"])
        body = compose_template(fs)["body"]
        # the trigger's own counter (188) is stale, so neither count is printed; the date is
        self.assertNotIn("188", body)
        self.assertNotIn("30 days", body)
        self.assertIn("31 Oct", body)


if __name__ == "__main__":
    unittest.main()
