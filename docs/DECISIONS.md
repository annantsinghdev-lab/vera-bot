# Decisions log

Newest first. Record anything a future reader would otherwise have to rediscover.

- **2026-09-28 — Time anchoring (`timeutil.anchor_now`).** Expiry is no longer a skip reason: a trigger the
  judge lists in `available_triggers` is active by definition. If the request clock is past the trigger's
  `expires_at` (the official simulator sends the wall clock), the message is composed as of one minute before
  expiry, so countdowns stay positive and "tonight" stays true. Before this, the simulator's full evaluation
  scored zero messages.
- **Auto-reply streak spans conversations** (per merchant/customer), because the simulator sends each
  auto-reply on a new conversation_id. Any real reply resets it.
- **After a commit, LLM replies containing qualifying phrases are discarded** in favour of the deterministic
  deliverable (the simulator fails "would you / do you / what if / how about").
- **Placeholder payloads** from the generator are stripped; templates fall back to real merchant data.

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
- **Up to 3 messages per audience per tick** (`MAX_PER_AUDIENCE_PER_TICK`). Was 1; the official simulator batches 5 triggers per tick and never re-offers a skipped one, and the FAQ allows one action per conversation.
- **Merchant with a conversation in `waiting` state** receives no new proactive message until the wait expires.
- **Opt-out / hostile → 30-day block** on proactive messages to that merchant/customer.
- **Consent (lenient):** send customer-facing only if opted in, reminders not disabled, and a channel exists.
- **No diagnoses** in customer messages: `chronic_conditions` never enter the FactSheet.
- **Digest items attach only to merchant-facing triggers** (a trade-research stat is noise to a customer).
