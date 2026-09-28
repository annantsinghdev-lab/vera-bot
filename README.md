# Vera — message engine for the magicpin AI Challenge

A stateful HTTP bot that decides **whether** to message a merchant (or their customer), **what** to
say, and **how** to carry the conversation — grounded only in the context it was given.

## Approach
**Code decides, the LLM writes.** Every decision that can be wrong in a costly way is deterministic:

1. **Selector (restraint).** Skips expired, already-sent, opted-out, context-missing and no-consent
   triggers; one message per merchant (or customer) per tick; ranks by urgency then expiry.
2. **FactSheet (grounding).** For each trigger the bot builds a compact sheet of only the relevant
   facts and computes every derived number in code — days to a deadline, CTR vs peer, price gap to a
   competitor, bulk tiers from the merchant's own price, weekday of a match. Stale counters in payloads
   are recomputed from dates.
3. **Composer.** An LLM (Claude Sonnet 5, temperature 0) writes one message from the sheet, guided by
   a per-kind playbook (≈30 kinds + a generic fallback). Output is validated: **every number must
   exist in the sheet**, no URLs, no taboo words, single ask, no repeats. One repair round, then a
   fallback model, then a deterministic template. Results are cached by a hash of the sheet, so the
   same input always yields the same message, and composition starts in the background the moment a
   trigger arrives (so ticks stay fast).
4. **Reply engine.** Rule-based intent routing for the replay scenarios: auto-reply ladder (one nudge
   → wait 24h → exit), "yes / let's do it" switches straight to delivering the draft (never another
   qualifying question), opt-out/hostile → graceful exit + 30-day suppression, off-topic → one-line
   decline and back to the thread, per-turn language following (Hinglish in, Hinglish out).

## Model choice
Claude Sonnet 5 for composition (voice quality, natural Hinglish, reliable JSON), Claude Haiku 4.5
as the latency/availability fallback. Both are env-configurable (OpenAI also supported). Without a
key the bot runs entirely on templates — still grounded, just less fluent.

## Tradeoffs
- Precision over creativity: a claim that can't be traced to the context is dropped, even if it
  would read better. Some templates are plainer than the best LLM output for that reason.
- Proactive sends are English for merchants (case studies score these highest); Hinglish/Hindi is used
  for customers whose preference says so and whenever a merchant replies in Hinglish.
- Consent is enforced leniently (opt-in present and reminders not disabled) rather than by exact scope
  matching, to avoid silently dropping valid judge scenarios.
- State is in-process with a SQLite mirror: simple and fast, but it means exactly one worker.

## What would help most
Real open-slot calendars per merchant, per-customer consent scopes mapped to trigger kinds, and a
`last_messaged_at` per merchant so cadence (3-5 touches/week) could be planned across triggers.

---
Run it: `make install && make test && make dev` · Developer guide: `CLAUDE.md` · Deploy: `docs/DEPLOY.md`
