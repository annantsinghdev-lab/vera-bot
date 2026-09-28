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
- **2026-09-28 — OpenAI-compatible hosts (NVIDIA).** `OPENAI_BASE_URL` points the `openai` provider (and,
  via `scripts/run_judge.py`, the unmodified simulator) at any compatible API; `OPENAI_EXTRA_BODY` adds
  per-model params. On NVIDIA's free tier, reasoning models (`openai/gpt-oss-20b`,
  `nvidia/nemotron-3-super-120b-a12b`) returned empty or prose-only content within 700 tokens and ran 10–15 s;
  turning reasoning off (`reasoning_effort: low` / `enable_thinking: false`) gives 1–3 s clean JSON.
  Local judge (`full_evaluation`, gpt-oss-20b as judge): templates only 38/50; gpt-oss-20b composer 33/50;
  nemotron composer 34/50 (and 4 of 20 triggers dropped by the validator). The free models don't beat the
  templates yet, so compose quality — not latency — is the bottleneck on this provider.
- **2026-09-28 — Template wording for any judge.** Merchant messages name the business in the opening line;
  category-level facts are attributed in plain words ("magicpin data for gyms, Apr-Jun: …") instead of
  internal labels ("Category calendar:"); category search trends are no longer called "local searches";
  when a trigger's `days_until` contradicts the computed date, the message states the date, not a count;
  dormancy check-ins say how long it has been. Local judge (gpt-oss-20b): targeted messages up (Diwali
  27→38/43, dormancy 33→41/40); overall 37–38 → 38 — that judge swings ±9 on unchanged messages.
- **2026-09-28 — Gemini.** `LLM_PROVIDER=gemini` / `JUDGE_LLM_PROVIDER=gemini` use `GEMINI_API_KEY`. The judge
  wrapper caps Gemini thinking (`JUDGE_GEMINI_THINKING_BUDGET`, default 512 — uncapped thoughts truncated
  the score JSON) and retries 429/503. Free tier is 5 requests/min and 20/day per model: too little for a
  full run (21 calls) or for composing; needs billing enabled to be useful.
- **2026-09-28 — Hybrid LLM use (`LLM_COMPOSE=unknown`).** Proactive messages for trigger kinds with a
  hand-written template stay on the template (templates 38/50 vs free NVIDIA models 33–34 on the local
  judge); the LLM writes only kinds without a template and replies to open-ended merchant turns, where
  templates dodge questions or dead-end (a repeat guard ended conversations on still-engaged merchants).
  Reply model: `nvidia/nemotron-3-super-120b-a12b` (thinking off, 2–4 s), `gpt-oss-20b` fallback — the
  120B model follows the grounding/hand-off guidance noticeably better. Reply prompt now forbids claims
  about how magicpin/Google work and prefers a ready-to-forward message when the task is handed off.
- **2026-09-28 — Classifier fixes.** A hostile keyword inside a question not aimed at us ("won't it feel like
  spam to my regulars?") is a question, not hostility (it used to end the conversation). Hand-offs
  ("send it to my nephew instead") are no longer read as a yes.
- **2026-09-28 — Cross-provider fallback.** A model name may carry a route prefix (`groq:qwen/qwen3.8-27b`,
  `gemini:…`) that sends it to that host with its own key, so the fallback can live on another provider.
  Chain: Nemotron on NVIDIA (free, 2–4 s, occasionally overloaded) → Qwen 3.8 on Groq (0.3–0.7 s, but the free
  tier's 8k tokens/min ≈ 3 replies/min, too tight as primary) → templates. Hinglish template asks no longer
  splice English verb phrases into Hindi grammar; "kitne din lagenge" counts as a timing question.
