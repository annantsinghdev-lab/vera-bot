"""Per-kind playbooks: how each trigger kind should be framed.

Adding a new kind = add one Playbook entry here (+ optionally a template in
templates.py). Unknown kinds fall back to the 'generic' family for their scope.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Playbook:
    kind: str
    family: str
    cta: str                      # default CTA type
    lever: str                    # primary compulsion lever (goes into rationale)
    guidance: str                 # instruction for the LLM composer
    consent_scopes: tuple = field(default_factory=tuple)  # customer-facing only


CTA_TYPES = ("binary_yes_no", "binary_confirm_cancel", "open_ended", "multi_choice_slot", "none")

# Aliases seen across the briefs / seeds, mapped to one canonical kind.
KIND_ALIASES = {
    "research_digest_release": "research_digest",
    "category_research_digest_release": "research_digest",
    "digest_release": "research_digest",
    "compliance": "regulation_change",
    "compliance_alert": "regulation_change",
    "regulation": "regulation_change",
    "cde": "cde_opportunity",
    "cde_webinar": "cde_opportunity",
    "recall_alert": "supply_alert",
    "drug_recall": "supply_alert",
    "scheduled_recurring": "curious_ask_due",
    "curious_ask": "curious_ask_due",
    "category_trend_movement": "category_trend",
    "trend_movement": "category_trend",
    "festival": "festival_upcoming",
    "weather_heatwave": "weather",
    "weather_alert": "weather",
    "heatwave": "weather",
    "monsoon": "weather",
    "local_news_event": "local_news",
    "news_event": "local_news",
    "bridal_followup": "wedding_package_followup",
    "wedding_followup": "wedding_package_followup",
    "customer_lapsed_soft": "customer_lapsed",
    "customer_lapsed_hard": "customer_lapsed",
    "customer_winback": "customer_lapsed",
    "subscription_expiring": "renewal_due",
    "renewal_reminder": "renewal_due",
    "ipl_match": "ipl_match_today",
    "match_day": "ipl_match_today",
    "seasonal_dip": "seasonal_perf_dip",
    "perf_drop": "perf_dip",
    "perf_surge": "perf_spike",
    "review_milestone": "milestone_reached",
    "planning_intent": "active_planning_intent",
    "unverified_gbp": "gbp_unverified",
    "appointment_reminder": "appointment_tomorrow",
    "slot_open": "unplanned_slot_open",
    "refill_due": "chronic_refill_due",
}

_P = Playbook
PLAYBOOKS: dict[str, Playbook] = {p.kind: p for p in [
    # ---- knowledge / external --------------------------------------------------
    _P("research_digest", "knowledge", "binary_yes_no", "curiosity + reciprocity + source credibility",
       "Lead with the digest item and its source citation (journal/issue/page as given). State the key "
       "finding with its real numbers (trial size, effect). Tie it to THIS merchant's cohort only if the "
       "fact sheet has a matching segment count. Offer one concrete deliverable (summary / patient-ed "
       "WhatsApp draft)."),
    _P("regulation_change", "knowledge", "binary_yes_no", "loss aversion (deadline) + effort externalization",
       "Compliance item: name the rule change, the source circular, what changes (with numbers) and the "
       "deadline with days left. Calm, precise, no alarmism. Offer an audit checklist or SOP update."),
    _P("cde_opportunity", "knowledge", "binary_yes_no", "professional growth + low effort",
       "Continuing-education event: title, date/time, credits and fee exactly as given. One line on why "
       "it matters to this practice. Offer to block the calendar / share details (no links)."),
    _P("category_trend", "knowledge", "binary_yes_no", "curiosity + loss aversion",
       "A demand/search trend in their category: give the query and the growth number, connect to the "
       "merchant's matching offer or service, propose one action (post / offer / description tweak)."),
    _P("supply_alert", "alert", "binary_yes_no", "urgency + specificity + end-to-end help",
       "Urgent supply/recall alert: molecule, batch numbers, manufacturer, source, risk framing exactly as "
       "in the digest (no alarmism, no extra claims). Reference the merchant's chronic-Rx count only as "
       "given. If the merchant already asked for something related in recent conversation, acknowledge "
       "it. Offer to draft the customer note + replacement workflow."),
    # ---- performance -----------------------------------------------------------
    _P("perf_dip", "performance", "binary_yes_no", "loss aversion + diagnosis",
       "Name the metric and the drop with the window. Give ONE likely cause from signals / peer "
       "comparison (stale posts, unverified profile, no live offer, CTR below peer). Offer one fix."),
    _P("perf_spike", "performance", "binary_yes_no", "momentum + reciprocity",
       "Celebrate briefly with the real delta, credit the likely driver if given, and propose one way to "
       "double down while it's working."),
    _P("seasonal_perf_dip", "performance", "binary_yes_no", "anxiety pre-emption + reframe",
       "Say clearly this dip is the expected seasonal pattern (cite the category seasonal beat / digest). "
       "Reframe: shift from acquisition to retention of existing members/customers (use their count). "
       "Offer one retention action."),
    _P("milestone_reached", "reputation", "binary_yes_no", "goal gradient + effort externalization",
       "Milestone near/at: state current value and the milestone gap. Propose the smallest action to close "
       "it (e.g., review ask to regulars) and offer to draft it."),
    _P("review_theme_emerged", "reputation", "binary_yes_no", "loss aversion + fix offer",
       "Review theme: count in 30 days, trend, one short quote if given. Balance with a positive theme if "
       "present. Offer a public reply draft + an operational fix note."),
    # ---- subscription / account -------------------------------------------------
    _P("renewal_due", "subscription", "binary_yes_no", "loss aversion + value recap",
       "Renewal due: days left, plan, amount (if given). Recap value with THEIR last-30-day numbers. "
       "One binary ask to continue without a gap."),
    _P("winback_eligible", "subscription", "binary_yes_no", "loss aversion with real numbers",
       "Lapsed subscriber: days since expiry, what has slipped since (perf dip %, lapsed customers). "
       "No guilt. One low-effort restart step."),
    _P("dormant_with_vera", "dormant", "binary_yes_no", "reciprocity + curiosity",
       "Merchant has gone quiet. Do NOT nag. Open with one genuinely useful, category-specific item "
       "(a digest item or trend with its number) and a tiny next step."),
    _P("gbp_unverified", "profile", "binary_yes_no", "loss aversion + effort externalization",
       "Google profile unverified: the estimated uplift given, the verification path, and an offer to "
       "walk them through it in a few minutes."),
    # ---- events ----------------------------------------------------------------
    _P("festival_upcoming", "event", "binary_yes_no", "timing + preparation",
       "Festival ahead: name, date, days to go (use derived). Connect to the category seasonal beat and the "
       "merchant's live offers/catalog. If far away, frame as early planning. One prep action."),
    _P("ipl_match_today", "event", "binary_yes_no", "judgment + existing-offer leverage",
       "Match today: teams, venue, time. APPLY JUDGMENT from the category digest (weekend vs weeknight "
       "effect on covers). Respect offer validity days (e.g., a Tue-Thu offer can't run on a weekend). "
       "Recommend the right move and offer to set it up."),
    _P("weather", "event", "binary_yes_no", "timeliness",
       "Weather event today: the real reading/condition, the category-relevant demand shift, one action."),
    _P("local_news", "event", "binary_yes_no", "timeliness + relevance",
       "Local event: what happened and why it matters for this merchant's footfall/delivery; one action."),
    _P("category_seasonal", "event", "binary_yes_no", "timeliness + specificity",
       "Seasonal demand shift: list the real % shifts, the shelf/offer action from the digest, and offer "
       "to draft the customer-facing piece."),
    _P("competitor_opened", "competition", "binary_yes_no", "curiosity + positioning",
       "New competitor: name, distance, their offer, open date — only as given. Don't advise a price war; "
       "position on the merchant's proven strengths (positive review theme, rating, offer). One action."),
    # ---- conversation-driven --------------------------------------------------
    _P("active_planning_intent", "planning", "binary_confirm_cancel", "effort externalization (ready draft)",
       "The merchant ALREADY said yes / asked what it would look like. Do NOT ask qualifying questions. "
       "Deliver a concrete first draft now (short bullet lines) built only from their offers, prices, "
       "conversation history and any derived tiers. End with one confirm-to-proceed ask."),
    _P("curious_ask_due", "curious", "open_ended", "asking the merchant + reciprocity",
       "Ask ONE easy, specific question about their business this week, with a grounded guess (from "
       "trend signals / offers / review themes). Promise a concrete deliverable in return (post, reply "
       "template). Takes them 30 seconds."),
    # ---- customer-facing -------------------------------------------------------
    _P("recall_due", "customer", "multi_choice_slot", "personal reminder + ready slots",
       "Speak as the business to its customer. Name the recall/service due, offer the real slots, the real "
       "price/offer if any. Match the customer's language preference. Reply-with-number is fine for slots.",
       ("recall_reminders", "appointment_reminders")),
    _P("appointment_tomorrow", "customer", "binary_confirm_cancel", "commitment + convenience",
       "Remind about the booked slot (real date/time), what to bring if relevant, one confirm ask.",
       ("appointment_reminders",)),
    _P("chronic_refill_due", "customer", "binary_confirm_cancel", "convenience + trust",
       "Refill reminder: medicine names exactly, run-out date, the merchant's real offers (discounts, free "
       "delivery). Never mention diagnoses. Respectful; address whoever reads the chat (e.g., family).",
       ("refill_reminders", "delivery_notifications")),
    _P("customer_lapsed", "customer", "binary_yes_no", "no-shame welcome back + low-friction trial",
       "Lapsed customer: warm, zero guilt. Reference their past focus/service, the time since last visit "
       "(derived), a real live offer, and one easy yes (hold a slot at their preferred time).",
       ("winback_offers", "promotional_offers", "renewal_reminders", "recall_reminders")),
    _P("trial_followup", "customer", "binary_yes_no", "continuity + ready slot",
       "After a trial: reference the trial date, offer the next real session option, one yes to hold it. "
       "If the customer is a child, address the parent.",
       ("kids_program_updates", "program_updates", "appointment_reminders", "promotional_offers")),
    _P("wedding_package_followup", "customer", "binary_yes_no", "timeline urgency + continuity",
       "Bride/groom follow-up: days to the wedding (derived), what was done (trial date), the next-step "
       "window. Only mention prices/programs present in the fact sheet. One yes to book at their preferred "
       "day/time.",
       ("bridal_package_followup", "appointment_reminders", "promotional_offers")),
    _P("unplanned_slot_open", "customer", "binary_yes_no", "scarcity (real) + convenience",
       "A real open slot: offer it with date/time and the live offer, one yes to grab it.",
       ("appointment_reminders", "promotional_offers", "recall_reminders")),
    # ---- fallbacks ---------------------------------------------------------------
    _P("generic_merchant", "generic", "binary_yes_no", "specificity + one next step",
       "Explain why you're messaging now using the trigger payload facts, tie to one merchant fact, and "
       "offer one concrete next step."),
    _P("generic_customer", "customer", "binary_yes_no", "personal relevance + one next step",
       "Speak as the business; use the trigger facts and the customer's history; one easy yes.",
       ()),
]}


def canonical_kind(kind: str | None, scope: str = "merchant") -> str:
    k = (kind or "").strip().lower()
    k = KIND_ALIASES.get(k, k)
    if k == "winback_eligible" and scope == "customer":
        return "customer_lapsed"
    return k


def playbook_for(kind: str | None, scope: str = "merchant") -> Playbook:
    k = canonical_kind(kind, scope)
    if k in PLAYBOOKS:
        pb = PLAYBOOKS[k]
        # a merchant-scoped kind used for a customer gets the customer fallback
        if scope == "customer" and pb.family != "customer":
            return PLAYBOOKS["generic_customer"]
        return pb
    return PLAYBOOKS["generic_customer" if scope == "customer" else "generic_merchant"]
