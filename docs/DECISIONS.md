# Decisions log

Newest first. Record anything a future reader would otherwise have to rediscover.

- **2026-09-28 — Core engine is stdlib-only.** LLM calls use urllib in a worker thread; FastAPI is only
  the HTTP adapter. `app/server_stdlib.py` serves the same service with zero dependencies (used by the
  HTTP end-to-end test and as an emergency fallback server).
- **Grounding by construction.** Derived numbers are computed in `facts.py`; the validator rejects any
  number in a message that isn't in the FactSheet (small integers ≤5 and short durations like
  "10 min" are allowed). Unfixable LLM output falls back to templates; unfixable template output is
  not sent at all.
- **Merchant-facing proactive messages are English** (with Hinglish replies when the merchant writes
  Hinglish). Case studies score pure-English merchant messages 10/10; forced code-mix read awkwardly.
- **Customer language** follows `language_pref`: `hi-en mix` → Hinglish, `hi` → Roman Hindi,
  regional mixes (`ta-en`, `te-en`, `kn-en`) → simple English.
- **Only triggers in `available_triggers` are considered** at tick time (the judge's definition of
  "active now"). Precompose covers any stored trigger so the LLM work is ready early.
- **One message per audience per tick** (merchant for merchant-facing, customer for customer-facing).
- **Merchant with a conversation in `waiting` state** receives no new proactive message until the wait expires.
- **Opt-out / hostile → 30-day block** on proactive messages to that merchant/customer.
- **Consent (lenient):** send customer-facing only if opted in, reminders not disabled, and a channel exists.
- **No diagnoses** in customer messages: `chronic_conditions` never enter the FactSheet.
- **Digest items attach only to merchant-facing triggers** (a trade-research stat is noise to a customer).
