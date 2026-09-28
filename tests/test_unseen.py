"""Unseen-scenario tests: trigger kinds and shapes that appear in the briefs but not the seeds.
The judge's real exam is fresh scenarios, so these must compose grounded, specific messages."""

from __future__ import annotations

import unittest

from tests.helpers import NOW, loaded_service, run, tick
from app.facts import build_fact_sheet
from app.timeutil import parse_iso
from app.validator import validate

UNSEEN = [
    {"id": "t_heat", "scope": "merchant", "kind": "weather_heatwave", "source": "external",
     "merchant_id": "m_009_apollo_pharmacy_jaipur", "payload": {"temperature_c": 44, "city": "Jaipur", "date": "2026-04-26"},
     "urgency": 3, "suppression_key": "heat:m9", "expires_at": "2026-04-27T00:00:00Z"},
    {"id": "t_news", "scope": "merchant", "kind": "local_news_event", "source": "external",
     "merchant_id": "m_005_pizzajunction_restaurant_delhi",
     "payload": {"headline": "Ring Road closed near Sant Nagar for 3 hours", "impact": "delivery_delays"},
     "urgency": 2, "suppression_key": "news:m5", "expires_at": "2026-04-27T00:00:00Z"},
    {"id": "t_trend", "scope": "merchant", "kind": "category_trend_movement", "source": "external",
     "merchant_id": "m_001_drmeera_dentist_delhi", "payload": {"query": "clear aligners delhi", "delta_yoy": 0.62},
     "urgency": 2, "suppression_key": "trend:m1", "expires_at": "2026-05-27T00:00:00Z"},
    {"id": "t_appt", "scope": "customer", "kind": "appointment_tomorrow", "source": "internal",
     "merchant_id": "m_001_drmeera_dentist_delhi", "customer_id": "c_002_rohit_for_m001",
     "payload": {"appointment_iso": "2026-04-27T11:00:00+05:30", "service": "root_canal_session_2"},
     "urgency": 3, "suppression_key": "appt:c2", "expires_at": "2026-04-27T12:00:00Z"},
    {"id": "t_slot", "scope": "customer", "kind": "unplanned_slot_open", "source": "internal",
     "merchant_id": "m_003_studio11_salon_hyderabad", "customer_id": "c_004_sneha_for_m003",
     "payload": {"available_slots": [{"iso": "2026-04-28T16:00:00+05:30", "label": "Tue 28 Apr, 4pm"}], "stylist": "Priya"},
     "urgency": 2, "suppression_key": "slot:c4", "expires_at": "2026-04-28T00:00:00Z"},
    {"id": "t_soft", "scope": "customer", "kind": "customer_lapsed_soft", "source": "internal",
     "merchant_id": "m_006_southindiancafe_restaurant_bangalore", "customer_id": "c_008_dipti_for_m006",
     "payload": {"days_since_last_visit": 111}, "urgency": 2, "suppression_key": "lapse:c8",
     "expires_at": "2026-06-27T00:00:00Z"},
    {"id": "t_brief_style", "scope": "merchant", "kind": "research_digest", "source": "external",
     "payload": {"merchant_id": "m_001_drmeera_dentist_delhi", "category": "dentists",
                 "top_item": {"title": "Silver diamine fluoride arrests 81% of early lesions", "source": "IJDR Nov 2026, p.7",
                              "trial_n": 900, "patient_segment": "high_risk_adults"}},
     "urgency": 2, "suppression_key": "research:embedded", "expires_at": "2026-12-01T00:00:00Z"},
    {"id": "t_mystery", "scope": "merchant", "kind": "brand_new_kind_nobody_saw", "source": "internal",
     "merchant_id": "m_007_powerhouse_gym_bangalore", "payload": {"note": "Gym footfall sensor reports peak at 7pm"},
     "urgency": 1, "suppression_key": "mystery:m7", "expires_at": "2026-12-01T00:00:00Z"},
]
EXPECT = {
    "t_heat": ["44°C", "Jaipur"], "t_news": ["Ring Road"], "t_trend": ["62%", "Aligner Consultation"],
    "t_appt": ["Mon 27 Apr, 11am", "Rohit"], "t_slot": ["Tue 28 Apr, 4pm", "your usual"],
    "t_soft": ["4 months", "table"], "t_brief_style": ["IJDR", "81%", "900"], "t_mystery": ["Karthik"],
}


class Unseen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        async def go():
            svc = await loaded_service()
            for t in UNSEEN:
                await svc.handle_context({"scope": "trigger", "context_id": t["id"], "version": 1, "payload": t})
            out = {}
            for t in UNSEEN:
                res = await tick(svc, t["id"])
                out[t["id"]] = res["actions"][0] if res["actions"] else None
            return svc, out
        cls.svc, cls.actions = run(go())

    def test_all_compose(self):
        for tid, action in self.actions.items():
            with self.subTest(trigger=tid):
                self.assertIsNotNone(action, f"{tid} was not sent")

    def test_specific_and_grounded(self):
        now = parse_iso(NOW)
        for tid, action in self.actions.items():
            with self.subTest(trigger=tid):
                for needle in EXPECT[tid]:
                    self.assertIn(needle, action["body"])
                bundle, _ = self.svc.resolver.resolve_trigger(self.svc.resolver.trigger(tid))
                hard, _ = validate(action["body"], build_fact_sheet(bundle, now))
                self.assertEqual(hard, [], action["body"])

    def test_customer_facing_send_as(self):
        for tid in ("t_appt", "t_slot", "t_soft"):
            self.assertEqual(self.actions[tid]["send_as"], "merchant_on_behalf")


if __name__ == "__main__":
    unittest.main()
