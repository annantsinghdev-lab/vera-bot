# Spec notes (what the judge expects, and where the docs disagree)

## Endpoint contract
| Endpoint | Behaviour | Budget |
|---|---|---|
| `GET /v1/healthz` | `{status, uptime_seconds, contexts_loaded:{category,merchant,customer,trigger}}` | 2 s |
| `GET /v1/metadata` | team_name, team_members, model, approach, contact_email, version, submitted_at | 2 s |
| `POST /v1/context` | 200 accept · **409** same-or-lower version `{accepted:false, reason:"stale_version", current_version}` · 400 invalid scope/body | 5 s |
| `POST /v1/tick` | `{actions:[...]}` ≤ 20; empty is valid; never reuse a conversation_id | 10 s (30 s hard) |
| `POST /v1/reply` | `send{body,cta,rationale}` · `wait{wait_seconds,rationale}` · `end{rationale}` | 10 s (30 s hard) |
| `POST /v1/teardown` | optional; wipe all state | — |

Action fields (all required — missing ones = malformed, −2): conversation_id, merchant_id,
customer_id, send_as (`vera` | `merchant_on_behalf`), trigger_id, template_name, template_params,
body, cta, suppression_key, rationale.

## Judge lifecycle
Warmup: 5 categories + 50 merchants + 200 customers (0 triggers) → healthz counts must match.
Test window: 5-min simulated ticks; new contexts pushed before each tick; sub-LLM replies up to 5 turns.
Adaptive injection: new digest items (category v2), perf updates, ~15 new triggers, 5 new customers
with a recall 2 min later. Replay (top 10): auto-reply ×4, intent transition, hostile + off-topic.

## Trigger kinds seen
Seeds: research_digest, regulation_change, recall_due, perf_dip, renewal_due, festival_upcoming,
wedding_package_followup, curious_ask_due, winback_eligible, ipl_match_today, review_theme_emerged,
milestone_reached, active_planning_intent, seasonal_perf_dip, customer_lapsed_hard, trial_followup,
supply_alert, chronic_refill_due, category_seasonal, gbp_unverified, cde_opportunity,
competitor_opened, perf_spike, dormant_with_vera.
Brief-only: research_digest_release / category_research_digest_release, weather_heatwave,
local_news_event, category_trend_movement, customer_lapsed_soft, appointment_tomorrow,
scheduled_recurring, unplanned_slot_open. All mapped in `app/playbooks.py`; unknown kinds use the
generic playbook for their scope.

## Where the docs disagree (and what we chose)
| Topic | Conflict | Choice |
|---|---|---|
| URLs | brief §5 "allowed when valuable" vs api examples F.4 "−3 per URL" | never include URLs |
| Same-version re-push | testing brief "no-op" vs example 1.5 "409" | 409 with current_version |
| First auto-reply | example 2.5 `wait 14400` vs replay 4.1 `send` nudge | replay ladder: send → wait 24h → end |
| Hostile reply | `end` vs short apology + exit | apology + exit (cta none), then suppress 30 days; explicit "stop" → `end` |
| Trigger merchant_id | top-level (seeds) vs `payload.merchant_id` (brief §6) | accept both |
| Digest reference | `top_item_id` / `digest_item_id` / `alert_id` / embedded `top_item` | accept all |
| Taboo field | `voice.vocab_taboo` vs `voice.taboos` | union of both |

## Data quirks
- Seed "now" is 2026-04-26 (Diwali `days_until` 188 and Kavya's 196 days both match that date).
- 2026-04-26 is a **Sunday**; the IPL trigger's `is_weeknight: false` agrees; the digest finding is
  about Saturday matches, so messages say "same home-watch pattern" rather than claiming a Sunday stat.
- Priya's `last_visit` (2026-05-12) is after "now"; slots are in November — elapsed-time claims are
  dropped when negative.
- Case studies contain details not present in their inputs (office buildings, "complimentary
  fluoride", "22 of your customers") — the bot deliberately does not imitate those.
- `chronic_conditions` on customers are never put in the FactSheet.

## Not in the pasted brief (needs checking in the zip)
`generate_dataset.py`, `judge_simulator.py`, the expanded file layout and the 30 test-pairs file.
`scripts/load_dataset.py` and `scripts/make_submission.py` are tolerant of common layouts; confirm
against the real files.
