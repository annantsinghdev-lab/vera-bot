"""Contract tests — mirror every example in examples/api-call-examples.md."""

from __future__ import annotations

import copy
import time
import unittest

from tests.helpers import NOW, loaded_service, reply, run, seed_trigger, seeds, settings, tick
from app.service import VeraService

REQUIRED_ACTION_KEYS = {"conversation_id", "merchant_id", "customer_id", "send_as", "trigger_id", "template_name",
                        "template_params", "body", "cta", "suppression_key", "rationale"}
CTAS = {"binary_yes_no", "binary_confirm_cancel", "open_ended", "multi_choice_slot", "none"}


class ContextEndpoint(unittest.TestCase):
    def test_healthz_starts_empty(self):
        svc = VeraService(settings())
        h = svc.healthz()
        self.assertEqual(h["status"], "ok")
        self.assertEqual(h["contexts_loaded"], {"category": 0, "merchant": 0, "customer": 0, "trigger": 0})

    def test_accept_then_409_then_bump(self):
        async def go():
            svc = VeraService(settings())
            m = copy.deepcopy(seeds("merchant")[0])
            body = {"scope": "merchant", "context_id": m["merchant_id"], "version": 1, "payload": m, "delivered_at": NOW}
            s1, r1 = await svc.handle_context(body)
            s2, r2 = await svc.handle_context(body)
            m2 = copy.deepcopy(m)
            m2["performance"]["views"] = 2580
            s3, r3 = await svc.handle_context({**body, "version": 2, "payload": m2})
            s4, r4 = await svc.handle_context({**body, "version": 1})
            return svc, (s1, r1), (s2, r2), (s3, r3), (s4, r4), m["merchant_id"]
        svc, a, b, c, d, mid = run(go())
        self.assertEqual(a[0], 200)
        self.assertTrue(a[1]["accepted"])
        self.assertIn("ack_id", a[1])
        self.assertIn("stored_at", a[1])
        self.assertEqual(b, (409, {"accepted": False, "reason": "stale_version", "current_version": 1}))
        self.assertEqual(c[0], 200)
        self.assertEqual(d[1]["current_version"], 2)
        self.assertEqual(svc.store.get("merchant", mid)["performance"]["views"], 2580)

    def test_bad_requests_are_400(self):
        async def go():
            svc = VeraService(settings())
            return [await svc.handle_context(b) for b in (
                {"scope": "planet", "context_id": "x", "version": 1, "payload": {}},
                {"scope": "merchant", "context_id": "x", "version": "abc", "payload": {}},
                {"scope": "merchant", "context_id": "x", "version": 1, "payload": "nope"},
                "not-a-dict",
            )]
        results = run(go())
        self.assertEqual(results[0], (400, {"accepted": False, "reason": "invalid_scope",
                                            "details": "scope must be one of ['category', 'merchant', 'customer', 'trigger']"}))
        self.assertTrue(all(status == 400 for status, _ in results))

    def test_warmup_counts(self):
        svc = run(loaded_service(with_triggers=False))
        self.assertEqual(svc.healthz()["contexts_loaded"], {"category": 5, "merchant": 10, "customer": 15, "trigger": 0})


class TickEndpoint(unittest.TestCase):
    def test_research_digest_action_shape(self):
        async def go():
            svc = await loaded_service()
            return await tick(svc, "trg_001_research_digest_dentists")
        out = run(go())
        self.assertEqual(len(out["actions"]), 1)
        a = out["actions"][0]
        self.assertEqual(set(a), REQUIRED_ACTION_KEYS)
        self.assertEqual(a["send_as"], "vera")
        self.assertIsNone(a["customer_id"])
        self.assertIn(a["cta"], CTAS)
        self.assertEqual(a["suppression_key"], "research:dentists:2026-W17")
        self.assertTrue(a["conversation_id"].startswith("conv_m_001_drmeera"))
        self.assertIsInstance(a["template_params"], list)
        for fact in ("Dr. Meera", "JIDA", "38%", "2,100", "124"):
            self.assertIn(fact, a["body"])

    def test_restraint_unknown_and_suppressed_and_anchored_expiry(self):
        async def go():
            svc = await loaded_service()
            unknown = await tick(svc, "trg_does_not_exist")
            # judge lists it as available but the clock is past expiry (judge_simulator sends the
            # wall clock): compose as of just before expiry instead of dropping it
            late = await tick(svc, "trg_010_ipl_match_delhi", now="2026-09-28T02:00:00Z")
            first = await tick(svc, "trg_001_research_digest_dentists")
            again = await tick(svc, "trg_001_research_digest_dentists")
            return unknown, late, first, again
        unknown, late, first, again = run(go())
        self.assertEqual(unknown, {"actions": []})
        self.assertIn("tonight, 7:30pm", late["actions"][0]["body"])
        self.assertEqual(len(first["actions"]), 1)
        self.assertEqual(again, {"actions": []})

    def test_customer_recall_is_on_behalf_with_real_slots(self):
        async def go():
            svc = await loaded_service()
            return await tick(svc, "trg_003_recall_due_priya")
        a = run(go())["actions"][0]
        self.assertEqual(a["send_as"], "merchant_on_behalf")
        self.assertEqual(a["customer_id"], "c_001_priya_for_m001")
        self.assertIn("Wed 5 Nov, 6pm", a["body"])
        self.assertIn("Thu 6 Nov, 5pm", a["body"])
        self.assertIn("₹299", a["body"])
        self.assertEqual(a["cta"], "multi_choice_slot")

    def test_no_consent_customer_is_skipped(self):
        async def go():
            svc = await loaded_service()
            trg = {"id": "trg_x_refill_anon", "scope": "customer", "kind": "chronic_refill_due", "source": "internal",
                   "merchant_id": "m_010_sunrisepharm_pharmacy_lucknow", "customer_id": "c_015_anonymous_for_m010",
                   "payload": {"molecule_list": ["paracetamol"]}, "urgency": 3,
                   "suppression_key": "refill:anon", "expires_at": "2026-12-01T00:00:00Z"}
            await svc.handle_context({"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg})
            return await tick(svc, trg["id"])
        self.assertEqual(run(go()), {"actions": []})

    def test_missing_customer_context_is_skipped_not_hallucinated(self):
        async def go():
            svc = await loaded_service()
            trg = seed_trigger("trg_003_recall_due_priya")
            trg.update(id="trg_x_recall_ghost", customer_id="c_999_ghost", suppression_key="recall:ghost")
            await svc.handle_context({"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg})
            return await tick(svc, trg["id"])
        self.assertEqual(run(go()), {"actions": []})

    def test_per_merchant_cap_and_budget(self):
        async def go():
            svc = await loaded_service()
            ids = [t["id"] for t in seeds("trigger")]
            t0 = time.monotonic()
            out = await tick(svc, *ids)
            return out, time.monotonic() - t0
        out, elapsed = run(go())
        self.assertLess(elapsed, 3.0)
        self.assertLessEqual(len(out["actions"]), 20)
        merchant_facing = [a["merchant_id"] for a in out["actions"] if a["send_as"] == "vera"]
        self.assertLessEqual(max(merchant_facing.count(m) for m in merchant_facing), 3)
        self.assertEqual(len({a["conversation_id"] for a in out["actions"]}), len(out["actions"]))

    def test_adaptation_new_version_and_new_digest_item(self):
        async def go():
            svc = await loaded_service()
            m = copy.deepcopy(svc.store.get("merchant", "m_002_bharat_dentist_mumbai"))
            m["performance"]["views"] = 1234
            await svc.handle_context({"scope": "merchant", "context_id": m["merchant_id"], "version": 2, "payload": m})
            renewal = await tick(svc, "trg_005_renewal_due_bharat")
            cat = copy.deepcopy(svc.store.get("category", "dentists"))
            cat["digest"].append({"id": "d_new_implant_study", "kind": "research",
                                  "title": "Immediate implant loading shows 94% survival at 5 years",
                                  "source": "IJDR Nov 2026, p.33", "trial_n": 640, "summary": "Prospective study of 640 implants."})
            await svc.handle_context({"scope": "category", "context_id": "dentists", "version": 2, "payload": cat})
            trg = {"id": "trg_new_research", "scope": "merchant", "kind": "research_digest", "source": "external",
                   "merchant_id": "m_001_drmeera_dentist_delhi", "payload": {"category": "dentists",
                                                                             "top_item_id": "d_new_implant_study"},
                   "urgency": 2, "suppression_key": "research:dentists:new", "expires_at": "2026-12-01T00:00:00Z"}
            await svc.handle_context({"scope": "trigger", "context_id": trg["id"], "version": 1, "payload": trg})
            research = await tick(svc, "trg_new_research")
            return renewal, research
        renewal, research = run(go())
        self.assertIn("1,234", renewal["actions"][0]["body"])
        body = research["actions"][0]["body"]
        self.assertIn("IJDR Nov 2026", body)
        self.assertIn("94%", body)


class ReplyEndpoint(unittest.TestCase):
    def _start(self, trigger_id="trg_022_cde_webinar_dentists"):
        async def go():
            svc = await loaded_service()
            return svc, (await tick(svc, trigger_id))["actions"][0]
        return go

    def test_auto_reply_hell(self):
        canned = "Thank you for contacting Dr. Meera's Dental Clinic! Our team will respond shortly."

        async def go():
            svc, a = await self._start()()
            return [await reply(svc, a, canned, turn=n) for n in (2, 3, 4)]
        r1, r2, r3 = run(go())
        self.assertEqual(r1["action"], "send")
        self.assertIn("auto-reply", r1["body"].lower())
        self.assertEqual(r2, {"action": "wait", "wait_seconds": 86400, "rationale": r2["rationale"]})
        self.assertEqual(r3["action"], "end")

    def test_opt_out_ends_and_blocks_future_ticks(self):
        async def go():
            svc, a = await self._start()()
            r = await reply(svc, a, "Not interested. Stop messaging me.")
            later = await tick(svc, "trg_023_competitor_opened_dentist")
            return r, later
        r, later = run(go())
        self.assertEqual(r["action"], "end")
        self.assertEqual(later, {"actions": []})

    def test_off_topic_gst_is_declined_and_redirected(self):
        async def go():
            svc, a = await self._start("trg_001_research_digest_dentists")()
            return await reply(svc, a, "Btw can you also help me with my GST filing this month?")
        r = run(go())
        self.assertEqual(r["action"], "send")
        self.assertIn("CA", r["body"])
        self.assertIn("?", r["body"])

    def test_intent_transition_goes_to_action(self):
        async def go():
            svc, a = await self._start("trg_001_research_digest_dentists")()
            r1 = await reply(svc, a, "Ok, let's do it. What's next?")
            r2 = await reply(svc, a, "CONFIRM", turn=3)
            return r1, r2
        r1, r2 = run(go())
        self.assertEqual(r1["action"], "send")
        self.assertIn("CONFIRM", r1["body"])
        self.assertIn("draft", r1["body"].lower())
        self.assertNotRegex(r1["body"].lower(), r"would you say|can you tell me|which patients")
        self.assertEqual(r2["action"], "send")
        self.assertNotEqual(r1["body"], r2["body"])

    def test_hostile_gets_short_exit(self):
        async def go():
            svc, a = await self._start()()
            return await reply(svc, a, "Why are you bothering me. This is useless.")
        r = run(go())
        self.assertIn(r["action"], ("send", "end"))
        if r["action"] == "send":
            self.assertEqual(r["cta"], "none")

    def test_unknown_conversation_never_errors(self):
        async def go():
            svc = await loaded_service()
            return await svc.handle_reply({"conversation_id": "conv_001", "merchant_id": "m_001_drmeera_dentist_delhi",
                                           "from_role": "merchant", "message": "Yes please send the abstract",
                                           "received_at": NOW, "turn_number": 2})
        r = run(go())
        self.assertIn(r["action"], ("send", "wait", "end"))
        if r["action"] == "send":
            self.assertTrue(r["body"])

    def test_never_repeats_itself(self):
        async def go():
            svc, a = await self._start("trg_006_festival_diwali")()
            bodies = []
            for n, msg in enumerate(["What is this?", "What is this?", "hmm?", "ok?"], start=2):
                r = await reply(svc, a, msg, turn=n)
                if r["action"] == "send":
                    bodies.append(r["body"])
            return a["body"], bodies
        first, bodies = run(go())
        all_bodies = [first] + bodies
        self.assertEqual(len(all_bodies), len(set(all_bodies)))

    def test_customer_slot_pick_confirms_exact_slot(self):
        async def go():
            svc, a = await self._start("trg_003_recall_due_priya")()
            return await reply(svc, a, "2", role="customer")
        r = run(go())
        self.assertEqual(r["action"], "send")
        self.assertIn("Thu 6 Nov, 5pm", r["body"])

    def test_hinglish_reply_follows_language(self):
        async def go():
            svc, a = await self._start("trg_021_unverified_gbp_sunrise")()
            return await reply(svc, a, "kya fayda hoga isse? kitna time lagega?")
        r = run(go())
        self.assertEqual(r["action"], "send")
        self.assertRegex(r["body"].lower(), r"\b(main|aap|kya|hoon|lagega|karein)\b")

    def test_teardown_wipes_everything(self):
        async def go():
            svc = await loaded_service()
            await tick(svc, "trg_001_research_digest_dentists")
            svc.teardown()
            return svc
        svc = run(go())
        self.assertEqual(sum(svc.healthz()["contexts_loaded"].values()), 0)
        self.assertEqual(len(svc.state.convs), 0)


if __name__ == "__main__":
    unittest.main()
