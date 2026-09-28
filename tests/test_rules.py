from __future__ import annotations

import unittest

import tests.helpers  # noqa: F401  (sets sys.path)
from app.classifier import classify
from app.validator import taboo_hits, ungrounded_numbers, validate

SHEET = {
    "merchant": {"performance_30d": {"views": 2410, "ctr": "2.1%"}, "customer_aggregate": {"retention_6mo": "38%"}},
    "category": {"taboos": ["guaranteed", "doctor recommended (without disclosure)"],
                 "digest_item": {"trial_n": 2100, "title": "caries 38% better"}},
    "derived": {"days_to_deadline": 233},
    "directives": {"salutation": "Dr. Meera"},
}


class Validator(unittest.TestCase):
    def test_grounded_numbers_pass(self):
        self.assertEqual(ungrounded_numbers("Dr. Meera, 2,100 patients, 38% better, CTR 2.1%, 233 days", SHEET), [])

    def test_fabricated_numbers_fail(self):
        self.assertEqual(ungrounded_numbers("22 of your patients saw 57% gains", SHEET), ["22", "57"])

    def test_small_numbers_and_durations_are_fine(self):
        self.assertEqual(ungrounded_numbers("Reply 1 or 2. Takes 10 min, done in 24h.", SHEET), [])

    def test_url_and_taboo_are_hard_failures(self):
        hard, _ = validate("Dr. Meera, see www.example.com — guaranteed results", SHEET)
        self.assertTrue(any("URL" in h for h in hard))
        self.assertTrue(any("taboo" in h for h in hard))
        self.assertEqual(taboo_hits("This is doctor recommended", SHEET), ["doctor recommended"])

    def test_repeat_is_hard_failure(self):
        hard, _ = validate("Dr. Meera, same text.", SHEET, prior_bodies=("Dr. Meera, same text!",))
        self.assertTrue(any("repeat" in h for h in hard))

    def test_missing_salutation_is_soft(self):
        _, soft = validate("Your CTR is 2.1%.", SHEET, expect_salutation=True)
        self.assertTrue(any("Dr. Meera" in s for s in soft))


class Classifier(unittest.TestCase):
    CASES = [
        ("Thank you for contacting Dr. Meera's Dental Clinic! Our team will respond shortly.", "auto_reply"),
        ("Aapki jaankari ke liye bahut-bahut shukriya. Main aapki yeh sabhi baatein hamari team tak pahuncha deti hoon.", "auto_reply"),
        ("Not interested. Stop messaging me.", "opt_out"),
        ("Why are you bothering me. This is useless. Stop sending these.", "opt_out"),
        ("This is useless, you people are spam", "hostile"),
        ("Ok, let's do it. What's next?", "commit"),
        ("Yes please send the abstract. Also draft the patient WhatsApp.", "commit"),
        ("haan kar do", "commit"),
        ("Mujhe magicpin judna hai", "commit"),
        ("Btw can you also help me with my GST filing this month?", "off_topic"),
        ("Busy right now, call me tomorrow", "defer"),
        ("No", "negative"),
        ("How much will it cost?", "question"),
        ("thanks", "ack"),
        # a worry about customers is a question, not hostility; hostility aimed at us still is
        ("kitne din lagenge isme? aur regulars ko spam jaisa toh nahi lagega?", "question"),
        ("Will my customers find this annoying?", "question"),
        ("why do you keep spamming me??", "hostile"),
        # handing the task to someone else is not a yes
        ("My nephew handles our Google page, can you send it to him instead?", "question"),
    ]

    def test_cases(self):
        for msg, expected in self.CASES:
            with self.subTest(msg=msg):
                self.assertEqual(classify(msg)["intent"], expected)

    def test_repeated_text_is_auto_reply(self):
        msg = "We are glad to hear from you, someone will get in touch."
        self.assertEqual(classify(msg, prior_inbound=[msg])["intent"], "auto_reply")

    def test_customer_slot_pick(self):
        slots = ["Wed 5 Nov, 6pm", "Thu 6 Nov, 5pm"]
        self.assertEqual(classify("2", from_role="customer", slot_labels=slots)["slot"], "Thu 6 Nov, 5pm")
        self.assertEqual(classify("Wed works", from_role="customer", slot_labels=slots)["slot"], "Wed 5 Nov, 6pm")


if __name__ == "__main__":
    unittest.main()
