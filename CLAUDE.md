# CLAUDE.md — Vera message engine (magicpin AI Challenge)

A stateful HTTP bot that composes WhatsApp messages for merchants (and, on their behalf, their
customers). An LLM judge scores it on unseen scenarios. Full spec: `magicpin-ai-challenge/`
(start with `challenge-testing-brief.md`, then `examples/api-call-examples.md`).

## Commands
```bash
make install          # venv + deps
make test             # full test suite (stdlib unittest; ~2s)
make dev              # FastAPI on :8080 (single worker)
make dev-stdlib       # zero-dependency server on :8080 (same logic)
make simulate         # in-process mini-judge: all seed triggers + scripted replies
make review           # compose every trigger -> out/review.md (read this!)
make dataset          # generate expanded/ with the official generator
make load             # push dataset into a running bot (BOT_URL, default localhost)
make reset            # POST /v1/teardown (wipe bot state between runs)
make judge            # official judge_simulator.py, scenario 'all' (reply flows) — needs a running bot
make judge-full       # official simulator 'full_evaluation': scores every composed message
make submission       # build submission.jsonl from expanded/test_pairs.json
```
LLM mode needs a provider key in `.env` (current setup: NVIDIA via `OPENAI_API_KEY` + `OPENAI_BASE_URL`,
Groq fallback via `GROQ_API_KEY` and `FALLBACK_MODEL=groq:<model>`). `LLM_COMPOSE=unknown` keeps first messages
on templates and uses the LLM for replies and template-less kinds. Without a key (or with `LLM_DISABLED=1`)
every path falls back to deterministic templates — the bot still works end to end.

## Architecture (request -> response)
```
/v1/context -> store.py (versioned, 409 on stale) -> precompose hook (service._on_context_change)
/v1/tick    -> selector.py (restraint) -> resolver.py (join contexts) -> facts.py (FactSheet)
            -> composer.py (LLM, deadline-bounded) -> validator.py -> templates.py (fallback) -> action
/v1/reply   -> replies.py -> classifier.py (rules) -> deterministic route or LLM wording -> validator
```
| File | Responsibility |
|---|---|
| `app/service.py` | Endpoint logic, framework-agnostic. `main.py` (FastAPI) and `server_stdlib.py` are thin adapters. |
| `app/facts.py` | **Grounding layer.** Builds the compact FactSheet; computes every derived number (days left, % vs peer, price gaps, tiers). |
| `app/validator.py` | Every number in a message must exist in the FactSheet; no URLs; no taboo words; no repeats. |
| `app/playbooks.py` | One entry per trigger kind: framing, lever, default CTA, consent scopes. Aliases map variant kind names. |
| `app/templates.py` | Deterministic message per kind + reply building blocks (deliverables, auto-reply nudge, exits). |
| `app/prompts.py` | Versioned LLM prompts (`PROMPT_VERSION` is part of the cache key). |
| `app/composer.py` | LLM -> validate -> repair once -> fallback model -> template. Cached by fact-sheet hash. |
| `app/classifier.py` | Reply intents: opt_out > hostile > auto_reply > slot_pick > negative > commit > off_topic > defer > question > ack. |
| `app/replies.py` | Conversation flow: auto-reply ladder (nudge -> wait 24h -> end), commit -> deliver (no re-qualifying), exits. |
| `app/selector.py` | Skips unknown/expired/suppressed triggers, opted-out merchants, missing contexts, no-consent customers; 1 msg per audience per tick. |
| `app/state.py` | Conversations, suppression keys, opt-out blocks (SQLite-mirrored). |

## Invariants — do not break these
1. **Never send an ungrounded fact.** If a number/name isn't in the FactSheet, it doesn't go in the message. Compute new derived facts in `facts.py`, never in prompts or templates.
2. **No URLs in bodies** (api-call-examples F.4: −3 per URL; overrides the brief's softer wording).
3. **Time comes from the request** (`now`, `received_at`, `delivered_at`), never the wall clock. The dataset lives
   in April 2026 but the official simulator sends the real clock — `timeutil.anchor_now` composes an expired
   trigger as of just before its expiry. Never re-add "skip if expired".
4. **One uvicorn worker.** State is in-process; SQLite is only a restart mirror.
5. **Deterministic.** temperature 0 + fact-hash cache; templates are pure functions.
6. **Budgets.** tick/reply finish in `TICK_BUDGET_S`/`REPLY_BUDGET_S` (8 s) — slow LLM -> template.
7. **Never special-case the 30 canonical pairs.** The exam is fresh scenarios; generalize.
8. **Don't copy case-study wording** (the judge runs a similarity check).

## Adding a new trigger kind (3 steps)
1. `playbooks.py`: add a `Playbook` (family, CTA, lever, guidance) and any aliases in `KIND_ALIASES`.
2. `templates.py`: add a template function and register it in `MERCHANT_TEMPLATES` / `CUSTOMER_TEMPLATES`
   (+ a branch in `deliverable()` if "yes" should hand over something specific).
3. If it needs a computed fact (a countdown, a comparison), add it to `derived_section()` in `facts.py`.
Then `make test` — `tests/test_templates.py` fails if any template prints an ungrounded number.

## Dataset quirks already handled (see docs/SPEC_NOTES.md)
- Trigger payload is nested: context push `payload` = trigger object, which has its own `payload`.
- `merchant_id` may be top-level or inside the trigger payload; digest refs use `top_item_id` / `digest_item_id` / `alert_id` or an embedded `top_item`.
- `voice.vocab_taboo` vs `voice.taboos`; `customer_aggregate` keys differ per category.
- Stale counters (e.g. festival `days_until`) are recomputed from dates relative to `now`.
- Priya's `last_visit` (2026-05-12) is after the dataset's "now" — elapsed-time claims are omitted when negative.
- Customer `chronic_conditions` are excluded from the FactSheet (never mention diagnoses).

## Open items / next steps
- [ ] Set `ANTHROPIC_API_KEY` in `.env`, run `make review` and `make review DATA=expanded NOW=2026-09-28T00:00:00Z`
      in LLM mode, and compare with template mode (`docs/SAMPLE_OUTPUTS.md`). Tune `prompts.py` on the weakest
      dimension (bump `PROMPT_VERSION`).
- [ ] `make dev` in one terminal, `make judge` and `make judge-full` in another; use `/judge-loop`.
- [ ] Deploy (docs/DEPLOY.md), then `make judge-full BOT_URL=https://...` against the public URL.
- [ ] `make submission` → `submission.jsonl` if the portal asks for it.

## Working style for this repo
- Run `make test` after every change; keep it green.
- When tuning quality, change prompts/playbooks/templates generally, then re-read `out/review.md`.
- Record non-obvious decisions in `docs/DECISIONS.md`.
