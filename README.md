# Vera — message engine for the magicpin AI Challenge

A stateful HTTP bot that decides **whether** to message a merchant (or their customer), **what** to
say, and **how** to carry the conversation — grounded only in the context it was given.

## Approach
**Code decides; templates and an LLM write, each where it is stronger.** Every decision that can be
wrong in a costly way is deterministic:

1. **Selector (restraint).** Skips expired, already-sent, opted-out, context-missing and no-consent
   triggers; caps messages per merchant (or customer) per tick; ranks by urgency, then expiry.
2. **FactSheet (grounding).** For each trigger the bot builds a compact sheet of only the relevant
   facts and computes every derived number in code — days to a deadline, CTR vs peer, price gap to a
   competitor, bulk tiers from the merchant's own price. A validator rejects any message containing a
   number that is not in the sheet, any URL, taboo word, or repeat.
3. **First messages: hand-written templates** for all 24 trigger kinds (merchant- and customer-facing),
   each built around one lever (loss aversion, curiosity, social proof, effort externalization) and
   one low-friction ask. Sources are named in plain words; the business is named up front.
4. **Replies and unseen situations: LLM.** Open-ended merchant replies (questions, doubts, hand-offs to
   someone else, Hinglish) and trigger kinds without a template are written by an LLM from the same
   FactSheet, then validated; if it fails, a template answers.
5. **Conversation rules.** Auto-reply ladder (one nudge → wait 24h → exit); "yes, let's do it" goes
   straight to delivering the draft; opt-out/hostility → graceful exit + 30-day suppression; off-topic →
   one-line decline, back to the thread; reply in the language the merchant just used.

## Model choice
Chain: **Qwen 3.8 27B** (Groq, reasoning off, <1 s) → **GPT-OSS 20B** (Groq) → deterministic template.
Temperature 0 throughout. (The original main model, Nemotron-3 Super on NVIDIA, was retired in October 2026.)
Any OpenAI-compatible host (OpenAI, Gemini, Groq, NVIDIA) or Anthropic is one `.env` change.

## Tradeoffs
- **Templates over LLM for first messages — measured, not assumed.** On the local judge, templates
  scored 38/50 against 33–34 for the available LLMs, which drifted off-voice and were more often
  stopped by the validator. The LLM is used where templates are weakest: free-form replies.
- **Precision over creativity:** a claim that can't be traced to the context is dropped, even if it
  would read better.
- **Latency over polish:** every tick and reply has a budget well under the 30 s limit; a slow model
  falls back instead of timing out, so the bot never goes silent.
- Merchant messages are in English unless the merchant writes Hinglish; customer messages follow
  `language_pref`. Consent is enforced leniently (opt-in present, reminders not disabled).
- State is in-process with a SQLite mirror: simple and fast, but it means exactly one worker.

## What would help most
Real open-slot calendars per merchant, appointment details on reminder triggers (several test pairs
carry only a placeholder, so the reminder can't name a time), per-customer consent scopes mapped to
trigger kinds, and a `last_messaged_at` per merchant to plan cadence across triggers.

---
Demo: run it and open `/` for a page where you can load the sample data and reply to Vera.

Run it: `make install && make test && make dev` · Developer guide: `CLAUDE.md` · Deploy: `docs/DEPLOY.md`
