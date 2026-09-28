"""Deterministic, grounded message templates — one per trigger kind.

Two jobs:
  1. The fallback when the LLM is off, slow, or fails validation (the bot's quality floor).
  2. Fixed-shape replies (auto-reply nudge, opt-out, deliverables) in the reply engine.

Rule: every number printed here must come from the fact sheet (tests enforce this by running
the validator over every template for every seed trigger).
"""

from __future__ import annotations

import re

from .textutil import first_sentence, humanize_token, join_human, split_sentences, truncate
from .timeutil import short_day


# --------------------------------------------------------------------------- accessors
class F:
    """Thin read-only view over a fact sheet."""

    def __init__(self, fs: dict, lang_override: str | None = None):
        self.fs = fs
        self.lang_override = lang_override
        self.M = fs.get("merchant", {})
        self.C = fs.get("category", {})
        self.T = fs.get("trigger", {}).get("payload", {})
        self.R = fs.get("trigger", {}).get("readable", {})
        self.D = fs.get("derived", {})
        self.CU = fs.get("customer")
        self.dir = fs.get("directives", {})
        self.kind = fs.get("meta", {}).get("kind", "")

    @property
    def sal(self) -> str:
        return self.dir.get("salutation") or self.M.get("owner_first_name") or self.M.get("name") or "there"

    @property
    def name(self) -> str:
        return self.M.get("name") or "your business"

    @property
    def lang(self) -> str:
        return self.lang_override or self.dir.get("language", "english")

    @property
    def hindi(self) -> bool:
        return self.lang in ("hinglish", "hindi_roman", "hi")

    def active_offer(self, keyword: str | None = None) -> str | None:
        offers = self.M.get("active_offers") or []
        if keyword:
            for o in offers:
                if keyword.lower() in o.lower():
                    return o
        return offers[0] if offers else None

    def catalog_service(self) -> str | None:
        for o in self.C.get("offer_catalog") or []:
            if "@ ₹" in o:
                return o
        return (self.C.get("offer_catalog") or [None])[0]

    def positive_theme(self) -> dict | None:
        pos = [t for t in self.M.get("review_themes") or [] if t.get("sentiment") == "pos"]
        return max(pos, key=lambda t: t.get("count_30d") or 0) if pos else None

    def agg(self, key: str):
        return (self.M.get("customer_aggregate") or {}).get(key)


def _strip_end(s: str) -> str:
    return (s or "").strip().rstrip(".").strip()


def _abs_pct(p: str | None) -> str:
    return (p or "").lstrip("+-")


CATEGORY_NOUNS = {"dentists": "dental clinics", "salons": "salons", "gyms": "gyms",
                  "restaurants": "restaurants", "pharmacies": "pharmacies"}


def _cat_source(f: F) -> str:
    """Name category-level data by where it comes from, never by internal field names."""
    return f"magicpin data for {CATEGORY_NOUNS.get(f.C.get('slug', ''), 'your category')}"


def _window(w: str | None) -> str:
    return {"7d": "this week", "1d": "yesterday", "30d": "this month", "14d": "the last two weeks"}.get(
        str(w or ""), f"over {w}" if w else "this week")


DAY_WORDS = re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)


def cap_days(text: str | None) -> str:
    return DAY_WORDS.sub(lambda m: m.group(1).capitalize(), text or "")


def _pick(f: F, en: str, hi: str | None = None) -> str:
    return hi if (hi and f.hindi) else en


def _result(body: str, cta: str, rationale: str, next_step: str) -> dict:
    body = re.sub(r"[ \t]+", " ", body).replace(" .", ".").replace(" ,", ",").strip()
    return {"body": body, "cta": cta, "rationale": rationale, "next_step": next_step, "source": "template"}


def _recent_vera_mentions(f: F, word: str) -> bool:
    for t in f.M.get("recent_conversation") or []:
        if t.get("from") == "vera" and word.lower() in (t.get("body") or "").lower():
            return True
    return False


def _last_merchant_msg(f: F) -> dict | None:
    for t in reversed(f.M.get("recent_conversation") or []):
        if t.get("from") == "merchant":
            return t
    return None


# --------------------------------------------------------------------------- merchant-facing
def t_research(f: F) -> dict:
    item = f.C.get("digest_item")
    if not item:
        return t_generic(f)
    src = item.get("source", "this week's digest")
    title = _strip_end(item.get("title"))
    summ = first_sentence(item.get("summary", ""))
    n = f.D.get("trial_n")
    lines = [f"{f.sal}, one item from {src} worth your time: {title}" + (f" (n={n})." if n and not summ else ".")]
    if summ:
        lines.append(f"{_strip_end(summ)}" + (f" (n={n})." if n and n not in summ else "."))
    seg = f.D.get("segment_match")
    if seg:
        lines.append(f"This maps directly to your {seg}.")
    lines.append(_pick(f, "Want me to send a 3-line summary plus a patient WhatsApp draft you can forward?",
                       "Want me to send a 3-line summary aur ek patient WhatsApp draft jo aap forward kar sakein?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"Research digest ({src}) anchored on the study's own numbers"
                   + (f" and the merchant's {seg}" if seg else "")
                   + "; reciprocity offer with a single yes/no ask.",
                   "send a 3-line summary and a patient WhatsApp draft")


def t_regulation(f: F) -> dict:
    item = f.C.get("digest_item")
    if not item:
        return t_generic(f)
    src = item.get("source", "the regulator")
    sents = split_sentences(item.get("summary", ""))[:2]
    lines = [f"{f.sal}, compliance heads-up ({src}): {_strip_end(item.get('title'))}."]
    lines += sents
    days, label = f.D.get("days_to_deadline"), f.D.get("deadline_label")
    if isinstance(days, int) and days >= 0 and label:
        lines.append(f"{days} days to go — deadline {label}.")
    lines.append(_pick(f, "Want me to turn this into a quick audit checklist and SOP note for your team?",
                       "Main ise ek quick audit checklist aur SOP note mein badal doon for your team?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"Regulation change from {src} with the concrete change and deadline countdown; "
                   "loss aversion (deadline) + effort externalization (checklist).",
                   "send an audit checklist and SOP note")


def t_cde(f: F) -> dict:
    item = f.C.get("digest_item") or {}
    title = _strip_end(item.get("title") or humanize_token(f.kind))
    when = f.D.get("event_label")
    bits = [f"{f.sal}, CDE opportunity" + (f" on {when}" if when else "") + f": {title}."]
    extras = []
    credits = f.T.get("credits") or item.get("credits")
    if credits:
        extras.append(f"{credits} CDE credits")
    fee_line = item.get("actionable") if re.search(r"free|₹|fee", str(item.get("actionable", "")), re.I) else None
    fee = _strip_end(fee_line) if fee_line else (f.R.get("fee_readable") or f.T.get("fee"))
    if fee:
        extras.append(str(fee)[0].lower() + str(fee)[1:])
    if extras:
        bits.append("; ".join(extras) + ".")
    if item.get("summary"):
        bits.append(first_sentence(item["summary"]))
    bits.append(_pick(f, "Want me to save the date and send you the registration details?",
                      "Date save kar doon aur registration details bhej doon?"))
    return _result(" ".join(bits), "binary_yes_no",
                   "CDE opportunity with exact date, credits and fee; low-effort yes to register.",
                   "save the date and share registration details")


def t_supply(f: F) -> dict:
    item = f.C.get("digest_item") or {}
    mol = f.T.get("molecule") or "the affected medicine"
    batches = f.T.get("affected_batches") or []
    mfr = f.T.get("manufacturer")
    src = item.get("source")
    opener = (f"{f.sal}, following up on the {mol} recall — " if _recent_vera_mentions(f, mol)
              else f"{f.sal}, urgent: ")
    head = f"voluntary recall on {mol}" + (f" batches {join_human(batches)}" if batches else "")
    head += f" ({mfr})" if mfr else ""
    head += f", per {src}" if src else ""
    lines = [opener + head + "."]
    summ = item.get("summary", "")
    if "sub-potency" in summ.lower() or "sub-potency" in item.get("title", "").lower():
        lines.append("Flagged for sub-potency.")
    risk = next((s for s in split_sentences(summ) if "risk" in s.lower()), None)
    if risk:
        lines.append(risk)
    chronic = f.agg("chronic_rx_count")
    if chronic:
        lines.append(f"I can filter your {chronic} chronic-Rx customers for anyone dispensed these batches.")
    lines.append(_pick(f, "Want me to draft the customer WhatsApp note and a replacement-pickup plan?",
                       "Customer WhatsApp note aur replacement-pickup plan draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Urgent recall: batch numbers, manufacturer and source-cited risk framing; ties to the "
                   "merchant's chronic-Rx base; offers the complete customer workflow.",
                   "draft the customer WhatsApp note and replacement-pickup plan")


def _dip_causes(f: F) -> list[tuple[str, str]]:
    causes = []
    for sig in f.M.get("signals") or []:
        s = str(sig)
        if s.startswith("unverified_gbp") or (s == "unverified" and not f.M.get("verified_on_google")):
            causes.append(("your Google profile is still unverified",
                           "start your Google verification"))
        elif s.startswith("no_active_offers"):
            svc = f.catalog_service()
            causes.append(("there's no live offer on your listing",
                           f"put '{svc}' live on your listing" if svc else "put a service+price offer live"))
        elif s.startswith("stale_posts"):
            m = re.search(r"(\d+)d", s)
            causes.append((f"your last Google post was {m.group(1)} days ago" if m else "your Google posts are stale",
                           "publish 3 fresh Google posts this week"))
        elif s.startswith("ctr_below_peer") and f.D.get("ctr_vs_peer"):
            causes.append((f.D["ctr_vs_peer"], "refresh your photos and description to lift CTR"))
    return causes


def t_perf_dip(f: F) -> dict:
    weakest = f.D.get("weakest_7d") or {}
    metric = humanize_token(f.T.get("metric") or weakest.get("metric") or "calls")
    delta = _abs_pct(f.R.get("delta") or weakest.get("delta"))
    window = _window(f.T.get("window") or "7d")
    if delta:
        lines = [f"{f.sal}, your {metric} are down {delta} {window}"
                 + (f" (baseline {f.T['vs_baseline']})" if f.T.get("vs_baseline") else "") + "."]
    elif f.D.get("ctr_vs_peer") and "(below)" in f.D["ctr_vs_peer"]:
        lines = [f"{f.sal}, your listing is converting below the category: {f.D['ctr_vs_peer']}."]
    else:
        perf = f.M.get("performance_30d") or {}
        if perf.get("views") and perf.get("calls") is not None:
            lines = [f"{f.sal}, quick performance check: {perf['views']:,} profile views turned into {perf['calls']} calls "
                     "in the last 30 days — there's room to convert more of that traffic."]
        else:
            lines = [f"{f.sal}, quick performance check on {f.name} this week."]
    causes = _dip_causes(f)[:2]
    if not causes and not f.M.get("active_offers") and f.catalog_service():
        causes = [("there's no live offer on your listing", f"put '{f.catalog_service()}' live on your listing")]
    if not causes and f.D.get("ctr_vs_peer") and delta:
        causes = [(f.D["ctr_vs_peer"], "refresh your photos and description to lift CTR")]
    if causes:
        lines.append("Likely reasons: " + join_human([c[0] for c in causes]) + ".")
    fix = causes[0][1] if causes else "refresh your listing with a live offer and new posts"
    lines.append(_pick(f, f"Want me to {fix} for you today?", f"Main aaj hi {fix} kar doon? Bas YES bhej dijiye."))
    return _result(" ".join(lines), "binary_yes_no",
                   f"Performance dip on {metric}{' (' + delta + ')' if delta else ''}; diagnosis from the merchant's own "
                   "signals and peer benchmark; one fix, one yes/no.", fix)


def t_perf_spike(f: F) -> dict:
    strongest = f.D.get("strongest_7d") or {}
    metric = humanize_token(f.T.get("metric") or strongest.get("metric") or "calls")
    delta = (f.R.get("delta") or strongest.get("delta") or "").lstrip("+")
    driver = f.R.get("likely_driver_readable") or (humanize_token(f.T["likely_driver"]) if f.T.get("likely_driver") else None)
    head = (f"{f.sal}, nice — {metric} at {f.name} are up {delta} {_window(f.T.get('window') or '7d')}" if delta
            else f"{f.sal}, nice — {metric} at {f.name} are climbing {_window(f.T.get('window') or '7d')}")
    lines = [head + (f" (baseline {f.T['vs_baseline']})" if f.T.get("vs_baseline") else "") + "."]
    if driver:
        lines.append(f"The likely driver is your {driver}.")
    elif f.D.get("ctr_vs_peer") and "above" in f.D["ctr_vs_peer"]:
        lines.append(f"And you're converting well: {f.D['ctr_vs_peer']}.")
    lines.append(_pick(f, "Want me to line up two more posts in the same style while it's working?",
                       "Isi style mein 2 aur posts ready kar doon jab tak momentum hai?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"Perf spike on {metric} with the likely driver credited; momentum lever + one yes/no.",
                   "draft two more posts in the same style")


def t_seasonal_dip(f: F) -> dict:
    metric = humanize_token(f.T.get("metric", "views"))
    delta = _abs_pct(f.R.get("delta"))
    beat = (f.C.get("seasonal_now") or [None])[0]
    lines = [f"{f.sal}, {metric} at {f.name} are down {delta} {_window(f.T.get('window'))} — that's the expected "
             "seasonal pattern, not a problem with your listing."]
    if beat:
        lines.append(f"{_cat_source(f)}, {beat}.")
    seasonal_item = next((d for d in f.C.get("other_digest_items") or [] if d.get("kind") == "seasonal"), None)
    if seasonal_item and seasonal_item.get("actionable"):
        act = _strip_end(seasonal_item['actionable'])
        lines.append(f"{seasonal_item.get('source', 'Category data')} suggests: {act[0].lower() + act[1:]}.")
    members = f.agg("total_active_members")
    if members:
        lines.append(f"Best use of this window is keeping your {members} active members engaged.")
    lines.append(_pick(f, "Want me to draft a summer attendance challenge for them?",
                       "Unke liye ek summer attendance challenge draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Expected seasonal dip reframed with the category calendar; shifts focus to retention of the "
                   "existing member base; one retention action.", "draft a summer attendance challenge")


def t_milestone(f: F) -> dict:
    metric = humanize_token(f.T.get("metric", "reviews")).replace("review count", "Google reviews")
    now_v, target, gap = f.T.get("value_now"), f.T.get("milestone_value"), f.D.get("milestone_gap")
    perf = f.M.get("performance_30d") or {}
    if now_v is not None:
        lines = [f"{f.sal}, you're at {now_v} {metric}" + (f" — just {gap} short of {target}." if gap else ".")]
    elif perf.get("views"):
        lines = [f"{f.sal}, {f.name} crossed {perf['views']:,} profile views in the last 30 days"
                 + (f", with {perf['calls']} calls." if perf.get("calls") else ".")]
    else:
        lines = [f"{f.sal}, {f.name} just hit a new milestone on Google."]
    pos = f.positive_theme()
    if pos:
        lines.append(f"Guests keep praising your {pos['theme']} ({pos.get('count_30d')} mentions this month), so the asks will land.")
    lines.append(_pick(f, "Want me to draft a short review request you can send to regulars this week?",
                       "Regulars ke liye ek chhota review request message draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Milestone moment framed with the merchant's real numbers; goal-gradient lever; ready-to-send ask.",
                   "draft a review request for regulars")


def t_review_theme(f: F) -> dict:
    theme = f.R.get("theme_readable") or (humanize_token(f.T["theme"]) if f.T.get("theme") else None)
    n, trend, quote = f.T.get("occurrences_30d"), f.T.get("trend"), f.T.get("common_quote")
    if not theme:  # no theme in the payload: fall back to the merchant's own negative review theme
        neg = next((r for r in f.M.get("review_themes") or [] if r.get("sentiment") == "neg"), None)
        if neg:
            theme, n, quote = neg["theme"], neg.get("count_30d"), neg.get("quote")
    if not theme:
        lines = [f"{f.sal}, a quick one on your Google reviews — what's the one thing customers praise most at {f.name}?",
                 "Tell me and I'll turn it into a ready reply template so every new review gets a warm, personal answer."]
        return _result(" ".join(lines), "open_ended",
                       "Review trigger without a specific theme: asks the merchant (low effort) and offers a reusable reply template.",
                       "draft a review reply template")
    lines = [f"{f.sal}, " + (f"{n} reviews in the last 30 days mention {theme}" if n else f"recent reviews mention {theme}")
             + (f", and it's {trend}" if trend else "") + (f" — one says “{quote}”." if quote else ".")]
    pos = f.positive_theme()
    if pos:
        lines.append(f"The good news: {pos['theme']} still earns praise ({pos.get('count_30d')} mentions).")
    team = "delivery team" if "deliver" in theme else "team"
    lines.append(_pick(f, f"Want me to draft a calm public reply plus a quick fix note for your {team}?",
                       f"Ek calm public reply aur aapki {team} ke liye fix note draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"Review theme '{theme}' surfacing with count and trend; balanced with a positive theme; "
                   "reply + fix offer.", "draft a public reply and a fix note")


def t_renewal(f: F) -> dict:
    sub = f.M.get("subscription") or {}
    days = f.T.get("days_remaining", sub.get("days_remaining"))
    plan = f.T.get("plan") or sub.get("plan") or "current"
    amt = f.T.get("renewal_amount")
    status = str(sub.get("status", "")).lower()
    if status == "expired" and sub.get("days_since_expiry"):
        head = f"{f.sal}, your {plan} plan expired {sub['days_since_expiry']} days ago"
    elif status == "trial" or plan.lower() == "trial":
        head = f"{f.sal}, your trial ends in {days} days" if days else f"{f.sal}, your trial is ending soon"
    else:
        head = f"{f.sal}, your {plan} plan renews in {days} days" if days else f"{f.sal}, your {plan} plan is up for renewal"
    lines = [head + (f" (₹{amt:,})" if isinstance(amt, int) else "") + "."]
    v = f.D.get("value_last_30d") or {}
    parts = [f"{v[k]:,} {lbl}" for k, lbl in (("views", "profile views"), ("calls", "calls"), ("leads", "leads"))
             if isinstance(v.get(k), int) and v.get(k)]
    if parts:
        lines.append(f"Over the last 30 days your listing brought {join_human(parts)}.")
    calls_change = (f.M.get("change_7d") or {}).get("calls")
    if calls_change and calls_change.startswith("-"):
        lines.append(f"Calls are already down {calls_change.lstrip('-')} this week, so a gap now would hurt more.")
    ask = ("Shall I restart it so your listing gets back to work? Reply YES." if status == "expired" else
           "Shall I move you to the full plan so nothing pauses? Reply YES." if status == "trial" or plan.lower() == "trial" else
           "Shall I renew it on the same plan so nothing pauses? Reply YES.")
    lines.append(ask)
    return _result(" ".join(lines), "binary_yes_no",
                   "Subscription moment with value recap from the merchant's own 30-day numbers; loss aversion; one yes.",
                   "renew on the same plan")


def t_winback(f: F) -> dict:
    d = f.T.get("days_since_expiry") or (f.M.get("subscription") or {}).get("days_since_expiry")
    lines = [f"{f.sal}, it's been {d} days since {f.name}'s plan lapsed." if d else f"{f.sal}, {f.name}'s plan has lapsed."]
    slips = []
    if f.R.get("perf_dip"):
        p = f.R["perf_dip"]
        slips.append(f"calls are {'down ' + p.lstrip('-') if p.startswith('-') else 'at ' + p}")
    if f.T.get("lapsed_customers_added_since_expiry"):
        slips.append(f"{f.T['lapsed_customers_added_since_expiry']} more customers have gone quiet")
    if slips:
        lines.append("Since then " + join_human(slips) + ".")
    lines.append(_pick(f, "Want me to restart with a quick profile refresh this week? Reply YES.",
                       "Is hafte ek quick profile refresh se restart karein? YES reply kar dijiye."))
    return _result(" ".join(lines), "binary_yes_no",
                   "Win-back with the real post-expiry slippage (perf dip, lapsed customers); no guilt; one low-effort restart.",
                   "restart with a profile refresh")


def t_dormant(f: F) -> dict:
    items = f.C.get("other_digest_items") or []

    def score(d: dict) -> int:  # prefer concrete, numeric, easy-to-act-on items
        sc = 2 if re.search(r"\d+%", d.get("title", "")) else 0
        sc += 2 if re.search(r"GBP|Google|listing|profile", d.get("actionable", ""), re.I) else 0
        sc += {"trend": 1, "seasonal": 1}.get(d.get("kind"), 0)
        return sc
    hook = max(items, key=score) if items else None
    if not hook:
        return t_generic(f)
    gap = f.T.get("days_since_last_merchant_message")
    lead = f"it's been {gap} days since we last spoke, so " if isinstance(gap, int) and gap > 0 else ""
    lines = [f"{f.sal}, {lead}one quick thing worth 2 minutes: {_strip_end(hook.get('title'))}"
             + (f" ({hook['source']})." if hook.get("source") else ".")]
    if hook.get("actionable"):
        act = _strip_end(hook['actionable'])
        lines.append(f"Suggested move: {act[0].lower() + act[1:]}.")
    lines.append(_pick(f, f"Want me to set it up for {f.name}? Reply YES.",
                       f"{f.name} ke liye set up kar doon? YES reply kar dijiye."))
    return _result(" ".join(lines), "binary_yes_no",
                   "Dormant merchant re-engaged with one useful, source-cited category item instead of a nag; tiny yes.",
                   "set up the suggested change")


def t_gbp_unverified(f: F) -> dict:
    uplift = f.R.get("estimated_uplift")
    path = f.R.get("verification_path_readable")
    lines = [f"{f.sal}, {f.name} is still unverified on Google"
             + (f" — verified profiles see roughly {uplift.lstrip('+')} more visibility (our estimate)." if uplift else ".")]
    if path:
        lines.append(f"Verification is by {path.replace(' or ', ' or ')}.")
    lines.append(_pick(f, "Want me to walk you through it now? Takes about 5 min.",
                       "Abhi 5 min mein step-by-step karwa doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Unverified profile: estimated uplift + verification path; effort externalization.",
                   "walk through Google verification")


def t_festival(f: F) -> dict:
    fest = f.T.get("festival")
    days, label = f.D.get("days_until_event"), f.R.get("date_label")
    offer = f.active_offer() or f.catalog_service()
    if not fest:  # no festival named: use the category calendar's next season instead of inventing one
        nxt = (f.C.get("seasonal_next") or f.C.get("seasonal_now") or [None])[0]
        if not nxt:
            return t_generic(f)
        rng, note = nxt.split(": ", 1)
        lines = [f"{f.sal}, next up on your category calendar ({rng}): {note}."]
        if offer:
            lines.append(f"A '{offer}' package set up early would catch it.")
        lines.append("Want me to draft the seasonal post now so it's ready to go live on time?")
        return _result(" ".join(lines), "binary_yes_no",
                       "Seasonal planning from the category calendar (no specific festival in the payload); early-prep ask.",
                       "draft a seasonal post")
    if f.D.get("days_until_disputed") and label:  # don't print a count that contradicts the trigger
        lines = [f"{f.sal}, {fest} falls on {label} — time to plan {f.name}'s festive push."]
    elif isinstance(days, int) and days >= 0:
        lines = [f"{f.sal}, {fest} is {days} days away" + (f" ({label})" if label else "") + f" — time to plan {f.name}'s festive push."]
    else:
        lines = [f"{f.sal}, {fest} is coming up — time to plan {f.name}'s festive push."]
    beats = f.D.get("event_month_seasonal_beats") or []
    if beats:
        lines.append(f"{_cat_source(f)}, {beats[0]}.")
    if offer:
        lines.append(f"Your '{offer}' could anchor a festive package.")
    lines.append(_pick(f, f"Want me to draft a {fest} package post now so it's ready well before the date?",
                       f"{fest} package post abhi draft kar doon taaki time pe ready rahe?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"{fest} countdown computed from the date; ties to the category's seasonal beat and the "
                   "merchant's live offer; early-planning ask.", f"draft a {fest} package post")


def t_ipl(f: F) -> dict:
    match, venue, time_l = f.T.get("match"), f.T.get("venue"), f.R.get("match_time_label")
    when = time_l.split(", ", 1)[-1] if time_l else "tonight"
    lines = [f"{f.sal}, {match} at {venue} tonight, {when}." if venue else f"{f.sal}, {match} tonight, {when}."]
    item = f.C.get("digest_item") or {}
    summ = split_sentences(item.get("summary", ""))
    weekend = f.D.get("match_is_weekend") or f.T.get("is_weeknight") is False
    validity = f.D.get("offer_validity") or []
    offer = f.active_offer()
    if weekend:
        if summ:
            lines.append(f"Heads-up from {item.get('source', 'our order data')}: {summ[0]}")
        lines.append(f"Today's a {f.D.get('match_weekday', 'weekend')}, so expect the same home-watch pattern — push "
                     "delivery tonight rather than a dine-in match promo.")
        if validity:
            lines.append(f"Your {validity[0].split(' runs ')[0]} runs {validity[0].split(' runs ')[1]}, so keep it for the next weeknight match.")
        ask = "Want me to put up a delivery-only match-night post for tonight?"
    else:
        wk = next((s for s in summ if "weeknight" in s.lower()), None)
        if wk:
            lines.append(f"{wk}")
        if offer:
            lines.append(f"Good night to push your '{offer}'.")
        ask = "Want me to put up a match-night post with it before the evening rush?"
    lines.append(ask)
    return _result(" ".join(lines), "binary_yes_no",
                   "IPL match trigger with a data-backed call from the category digest (weekend vs weeknight covers) "
                   "and offer-validity awareness; one concrete setup offer.", "post a match-night promo")


def t_category_seasonal(f: F) -> dict:
    trends = f.R.get("trends_readable") or []
    item = f.C.get("digest_item") or {}
    lines = [f"{f.sal}, the seasonal shift is showing up: {join_human(trends)}." if trends
             else f"{f.sal}, seasonal demand is shifting in your category."]
    if item.get("actionable"):
        lines.append(f"Suggested move: {_strip_end(item['actionable'])}.")
    lines.append(_pick(f, "Want me to draft a counter display note and a WhatsApp for your repeat customers?",
                       "Counter display note aur repeat customers ke liye WhatsApp draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Seasonal demand shift with the real % moves and the digest's shelf action; ready drafts offered.",
                   "draft a counter note and a repeat-customer WhatsApp")


def t_competitor(f: F) -> dict:
    comp, dist, their = f.T.get("competitor_name"), f.D.get("distance"), f.T.get("their_offer")
    if not comp:  # no named competitor: never invent one — position against the peer benchmark instead
        loc = f.M.get("locality") or "your area"
        lines = [f"{f.sal}, quick competitive check for {loc}: " + (f"{f.D['ctr_vs_peer']}." if f.D.get("ctr_vs_peer")
                                                                    else "listings around you are competing on offers.")]
        svc = f.active_offer() or f.catalog_service()
        pos = f.positive_theme()
        if pos:
            lines.append(f"Your edge is {pos['theme']} ({pos.get('count_30d')} positive mentions this month) — lead with it.")
        elif svc:
            lines.append(f"A clear service+price offer like '{svc}' is the fastest way to stand out in search.")
        lines.append("Want me to draft a Google post that puts it front and centre?")
        return _result(" ".join(lines), "binary_yes_no",
                       "Competition trigger without a named competitor: positions on the merchant's own CTR vs peers and "
                       "a concrete offer; no invented rival.", "draft a Google post")
    opened = f.R.get("opened_date_label")
    lines = [f"{f.sal}, {comp} opened" + (f" {dist} from you" if dist else " nearby") + (f" on {opened}" if opened else "")
             + (f", leading with '{their}'" if their else "") + "."]
    if f.D.get("price_gap"):
        lines.append(f"That's {f.D['price_gap']}.")
    pos = f.positive_theme()
    if pos:
        praise = f" (“{pos['quote']}”)" if pos.get("quote") else ""
        lines.append(f"Don't chase the price — {pos.get('count_30d')} reviews this month are positive on {pos['theme']}{praise}; that's the edge to lead with.")
    lines.append(_pick(f, "Want me to draft a Google post that leads with it?",
                       "Usi ko lead karte hue ek Google post draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   "Competitor opened nearby (name, distance, offer as given); positions on proven strength instead of "
                   "a price war.", "draft a Google post leading with your strength")


def t_curious(f: F) -> dict:
    trend = (f.C.get("top_search_trends") or [None])[0]
    guess = re.search(r"'([^']+)'", trend).group(1) if trend and "'" in trend else None
    lines = [f"{'Hi ' if not f.sal.startswith('Dr.') else ''}{f.sal}, quick one — which service is getting asked about most at {f.name} this week?"]
    if guess:
        lines.append(f"{_cat_source(f)[0].upper() + _cat_source(f)[1:]} shows '{guess}' searches "
                     f"{trend.split(' searches ', 1)[-1].split(' YoY')[0]} YoY — is that what you're seeing too?")
    lines.append(_pick(f, "Tell me and I'll turn it into a Google post plus a ready WhatsApp reply for price questions.",
                       "Bata dijiye, main use Google post aur price questions ke liye ready WhatsApp reply bana dungi."))
    return _result(" ".join(lines), "open_ended",
                   "Curious-ask cadence: one easy question with a grounded guess from search trends; reciprocity "
                   "(post + reply template) in return.", "turn the answer into a Google post and reply template")


def t_planning(f: F) -> dict:
    topic = f.R.get("intent_topic_readable") or humanize_token(f.T.get("intent_topic", "plan"))
    tiers = f.D.get("draft_bulk_tiers")
    if tiers:
        lines = [f"{f.sal}, here's a first draft of the {topic} — edit anything:"]
        base = f.D.get("draft_base_offer")
        if base:
            lines.append(f"• Base: {base}")
        lines += [f"• {t}" for t in tiers]
        lines.append("• Orders by the previous evening; delivered in the lunch window")
        lines.append(_pick(f, "Reply CONFIRM and I'll turn it into a 3-line WhatsApp for office admins nearby.",
                           "CONFIRM reply karein, main ise office admins ke liye 3-line WhatsApp bana dungi."))
        return _result("\n".join(lines), "binary_confirm_cancel",
                       "Merchant already asked what it would look like, so a ready tiered draft built from their own "
                       "base price; confirm to proceed.", "turn the draft into an outreach WhatsApp")
    proposal = None
    for t in reversed(f.M.get("recent_conversation") or []):
        if t.get("from") == "vera" and re.search(r"\d", t.get("body", "")):
            proposal = next((s for s in split_sentences(t["body"]) if re.search(r"\d", s)), None)
            break
    if proposal:
        outline = re.sub(r"^(suggest|suggested|propose)\s+", "", _strip_end(proposal), flags=re.IGNORECASE)
        items = [p.strip() for p in re.split(r",\s+", outline) if p.strip()]
        lines = [f"{f.sal}, here's the {topic} outline we discussed, ready to publish:"]
        lines += [f"• {i[0].upper() + i[1:]}" for i in items]
        lines.append(f"Next I'll draft the Google post and an Insta carousel from this for {f.name}.")
        lines.append("Reply CONFIRM and I'll send both drafts.")
        return _result("\n".join(lines), "binary_confirm_cancel",
                       "Planning intent: merchant asked what it should look like; delivered the concrete outline from "
                       "the prior thread instead of re-qualifying; confirm to proceed.", "draft the Google post and Insta carousel")
    offer = f.active_offer()
    lines = [f"{f.sal}, here's a starting point for the {topic}:",
             f"• Anchor it on your {offer}" if offer else "• Anchor it on one clear service + price",
             "• One Google post + one WhatsApp broadcast to past customers",
             "Reply CONFIRM and I'll draft both."]
    return _result("\n".join(lines), "binary_confirm_cancel",
                   "Planning intent: action-first draft built from live offers; confirm to proceed.",
                   "draft the Google post and WhatsApp broadcast")


def t_generic(f: F) -> dict:
    kind_h = humanize_token(f.fs.get("meta", {}).get("kind_raw") or f.kind or "update")
    lead = next((str(f.T[k]) for k in ("headline", "title", "note", "summary", "message", "description", "detail")
                 if isinstance(f.T.get(k), str) and f.T.get(k).strip()), None)
    facts = []
    if not lead:
        for k, v in f.R.items():
            if k.endswith("_days_from_today") or k == "expires_label":
                continue
            if isinstance(v, (str, int, float)) and len(str(v)) < 60:
                facts.append(f"{humanize_token(k.replace('_readable', '').replace('_label', ''))}: {v}")
        for k, v in f.T.items():
            if len(facts) >= 3:
                break
            if isinstance(v, (str, int, float)) and not isinstance(v, bool) and len(str(v)) < 60 and not k.endswith("_id") \
                    and not any(humanize_token(k) in fx for fx in facts):
                facts.append(f"{humanize_token(k)}: {v}")
    if lead:
        lines = [f"{f.sal}, quick heads-up: {_strip_end(lead)}."]
    else:
        lines = [f"{f.sal}, quick heads-up on {kind_h}" + (f" — {'; '.join(facts[:3])}." if facts else ".")]
    offer = f.active_offer()
    if offer:
        lines.append(f"Your '{offer}' is the natural hook here.")
    lines.append(_pick(f, "Want me to draft a post around it for you?", "Iske around ek post draft kar doon?"))
    return _result(" ".join(lines), "binary_yes_no",
                   f"{kind_h} trigger summarized from its payload; tied to the merchant's live offer; one yes/no.",
                   "draft a post around it")


def t_weather(f: F) -> dict:
    temp = next((f.T[k] for k in ("temperature_c", "temp_c", "temperature", "max_temp_c") if f.T.get(k) is not None), None)
    city = f.T.get("city") or f.M.get("city")
    cond = f.R.get("condition_readable") or f.T.get("condition") or humanize_token(f.fs.get("meta", {}).get("kind_raw", "weather"))
    head = f"{f.sal}, it's {temp}°C in {city} today" if temp is not None and city else f"{f.sal}, {cond} alert for {city or 'your area'} today"
    lines = [head + (" — heatwave conditions." if "heat" in str(cond).lower() and temp is not None else ".")]
    beat = (f.C.get("seasonal_now") or [None])[0]
    if beat:
        lines.append(f"Category pattern right now: {beat.split(': ', 1)[-1]}.")
    delivery = f.active_offer("deliver")
    if delivery:
        lines.append(f"People will stay indoors, so your '{delivery}' is the right thing to lead with.")
        ask = "Want me to send your repeat customers a short 'stay in, we deliver' note?"
    else:
        ask = "Want me to post a quick weather-ready update on your Google profile today?"
    lines.append(ask)
    return _result(" ".join(lines), "binary_yes_no",
                   "Weather trigger with the real reading; tied to the category's seasonal pattern and a live offer.",
                   "send a weather-ready customer note")


def t_local_news(f: F) -> dict:
    headline = _strip_end(f.T.get("headline") or f.T.get("title") or humanize_token(f.fs.get("meta", {}).get("kind_raw", "")))
    impact = f.R.get("impact_readable") or (humanize_token(f.T["impact"]) if f.T.get("impact") else "")
    lines = [f"{f.sal}, heads-up: {headline}."]
    if "deliver" in impact:
        lines.append("Expect slower deliveries while it lasts — a short heads-up to customers keeps ratings safe.")
        ask = "Want me to post an 'orders may take a little longer today' update?"
    elif impact:
        lines.append(f"Likely impact for you: {impact}.")
        ask = "Want me to post a quick update so customers know what to expect?"
    else:
        ask = "Want me to post a quick update so customers know you're open?"
    lines.append(ask)
    return _result(" ".join(lines), "binary_yes_no",
                   "Local event with its concrete impact on this merchant; one protective action.", "post a customer update")


def t_trend(f: F) -> dict:
    query = f.T.get("query") or f.T.get("search_query")
    delta = f.R.get("delta_yoy") or f.R.get("delta")
    item = f.C.get("digest_item") or {}
    if not query and item:
        return t_generic(f)
    lines = [f"{f.sal}, '{query}' searches are {delta.lstrip('+')} higher than last year" + (f" in {f.M.get('city')}" if f.M.get("city") and f.M.get("city", "").lower() in str(query).lower() else "") + "."
             if query and delta else f"{f.sal}, '{query}' is trending in your category."]
    words = set(re.findall(r"[a-z]{4,}", str(query).lower())) - {"near", "delhi", "mumbai", "price", "best"}
    match = next((o for o in (f.M.get("active_offers") or []) + (f.C.get("offer_catalog") or [])
                  if any(w.rstrip("s") in o.lower() for w in words)), None)
    if match:
        mine = match in (f.M.get("active_offers") or [])
        lines.append(f"Your '{match}' is exactly what they're looking for." if mine
                     else f"Putting '{match}' up front is the natural way to catch that demand.")
    lines.append("Want me to add it to your Google description and draft a post around it?")
    return _result(" ".join(lines), "binary_yes_no",
                   "Search-trend trigger with the real growth number, matched to a relevant service/offer.",
                   "update the description and draft a post")


# --------------------------------------------------------------------------- customer-facing
def _cust(f: F) -> tuple[str, str, str]:
    cu = f.CU or {}
    name = cu.get("name") or ""
    addressee = cu.get("addressee")
    speak = f.dir.get("speak_as") or f.name
    return name, addressee, speak


def _greet(f: F, addressee: str | None) -> str:
    if f.lang == "hindi_roman":
        return "Namaste" + (f" {addressee} ji" if addressee and not addressee.startswith("Mr") else "")
    return f"Hi {addressee}" if addressee else "Hi"


def c_recall(f: F) -> dict:
    name, addr, speak = _cust(f)
    emoji = f.dir.get("emoji_hint", "")
    default_service = {"dentists": "routine check-up", "salons": "next appointment", "gyms": "next session",
                       "pharmacies": "refill", "restaurants": "next visit"}.get(f.C.get("slug"), "next visit")
    service = (f.R.get("service_due_readable") or (humanize_token(f.T["service_due"]) if f.T.get("service_due") else default_service))
    service = re.sub(r"^(\d+) month", r"\1-month", service)
    due = f.R.get("due_date_label")
    slots = f.D.get("slot_labels") or []
    offer = f.active_offer("clean") or f.active_offer()
    months = ((f.CU or {}).get("relationship") or {}).get("months_since_last_visit")
    pref = ((f.CU or {}).get("preferences") or {}).get("preferred_slots", "")
    evening_ok = "evening" in pref and slots and all(s.endswith("pm") for s in slots)
    if f.lang == "hinglish":
        lines = [f"{_greet(f, addr)}, {speak} se {emoji}".strip()]
        if months:
            lines.append(f"Aapki last visit ko {months} mahine ho gaye —")
        lines.append(f"Aapki {service} due hai" + (f" ({due})." if due else "."))
        if slots:
            lines.append(f"Aapke liye {len(slots)} slot{'s' if len(slots) > 1 else ''} rakhe hain: {join_human(slots, 'ya')}.")
            if evening_ok:
                lines.append("Dono weekday evening hain, jaisa aapko pasand hai.")
        if offer:
            lines.append(f"{offer}.")
        if len(slots) >= 2:
            lines.append(f"{short_day(slots[0])} ke liye 1, {short_day(slots[1])} ke liye 2 reply karein — ya apna time bata dijiye.")
        elif slots:
            lines.append(f"{slots[0]} book karne ke liye YES reply karein.")
        else:
            lines.append("Slot chahiye toh YES reply karein, hum timing bhej denge.")
        body = " ".join(lines).replace("— aapki", "— aapki")
    else:
        lines = [f"{_greet(f, addr)}, {speak} here {emoji}".strip()]
        if months:
            lines.append(f"It's been {months} months since your last {'session' if f.C.get('slug') == 'gyms' else 'visit'}.")
        lines.append(f"Your {service} is due" + (f" ({due})." if due else "."))
        if slots:
            lines.append(f"We've kept {'two slots' if len(slots) == 2 else 'a slot' if len(slots) == 1 else 'slots'} for you: {join_human(slots, 'or')}.")
            if evening_ok:
                lines.append("Both are weekday evenings, as you prefer.")
        if offer:
            lines.append(f"{offer}.")
        if len(slots) >= 2:
            lines.append(f"Reply 1 for {short_day(slots[0])}, 2 for {short_day(slots[1])}, or tell us a time that suits you.")
        elif slots:
            lines.append(f"Reply YES to book {slots[0]}.")
        else:
            lines.append("Reply YES and we'll share available times.")
        body = " ".join(lines)
    return _result(body, "multi_choice_slot" if len(slots) >= 2 else "binary_yes_no",
                   "Customer recall sent on the merchant's behalf: service due, real slots matching stated "
                   "preference, real offer, in the customer's language.", "book the chosen slot")


def c_refill(f: F) -> dict:
    slug = f.C.get("slug")
    if slug and slug != "pharmacies" and not f.T.get("molecule_list"):
        # only a pharmacy dispatches medicine refills; elsewhere a "regular follow-up due" is a check-up recall
        return c_recall(f) if slug == "dentists" else c_generic(f)
    name, addr, speak = _cust(f)
    mols = f.T.get("molecule_list") or []
    runout = f.R.get("stock_runs_out_label")
    days = f.D.get("days_until_runout")
    cu = f.CU or {}
    person = cu.get("honorific_hindi") or name or "aap"
    senior = next((o for o in f.M.get("active_offers") or [] if "senior" in o.lower()), None) if cu.get("senior_citizen") else None
    delivery = next((o for o in f.M.get("active_offers") or [] if "deliver" in o.lower()), None)
    loc = f.M.get("locality")
    if f.lang in ("hindi_roman", "hinglish"):
        lines = [f"Namaste — {f.name}" + (f", {loc}" if loc else "") + " se."]
        lines.append((f"{person} ki {len(mols)} regular dawaiyan ({join_human(mols, 'aur')})" if mols
                      else f"{person} ki regular dawaiyon ka refill")
                     + (f" {runout} tak khatam ho jayengi" if runout else (" khatam hone wali hain" if mols else " due hai"))
                     + (f" — {days} din baaki." if isinstance(days, int) and days >= 0 else "."))
        lines.append("Wahi dose, wahi pack ready rakh sakte hain.")
        perks = [p for p in (senior, delivery and f"{delivery} (saved address par)") if p]
        if perks:
            lines.append("Aapke liye: " + " + ".join(perks) + ".")
        lines.append("Dispatch ke liye CONFIRM reply karein, ya dose mein koi badlav ho toh bata dijiye.")
    else:
        lines = [f"Hello from {f.name}" + (f", {loc}" if loc else "") + "."]
        lines.append((f"{name}'s {len(mols)} regular medicines ({join_human(mols)})" if mols
                      else f"{name or 'Your'}{chr(39) + 's' if name else ''} regular medicines")
                     + (f" run out on {runout}" if runout else " are due for a refill")
                     + (f" — {days} days from now." if isinstance(days, int) and days >= 0 else "."))
        lines.append("Same dose, same pack can be kept ready.")
        perks = [p for p in (senior and f"{senior} applies", delivery and f"{delivery} to your saved address") if p]
        if perks:
            lines.append(join_human(perks) + ".")
        lines.append("Reply CONFIRM to dispatch, or tell us if the dose has changed.")
    return _result(" ".join(lines), "binary_confirm_cancel",
                   "Chronic refill reminder on the pharmacy's behalf: exact molecules and run-out date, the pharmacy's "
                   "real offers, respectful Hindi for a senior's family; no diagnoses mentioned.", "dispatch the refill")


def c_lapsed(f: F) -> dict:
    name, addr, speak = _cust(f)
    weeks = f.D.get("weeks_since_last_visit") or ((f.CU or {}).get("relationship") or {}).get("weeks_since_last_visit")
    months = f.D.get("months_since_last_visit") or ((f.CU or {}).get("relationship") or {}).get("months_since_last_visit")
    focus = f.R.get("previous_focus_readable") or ((f.CU or {}).get("preferences") or {}).get("training_focus")
    offer = f.active_offer()
    pref = ((f.CU or {}).get("preferences") or {}).get("preferred_slots")
    slug = f.C.get("slug")
    unit = "session" if slug == "gyms" else "visit"
    gap_en = f"about {months} months" if months and (not weeks or weeks > 12) else f"about {weeks} weeks" if weeks else None
    gap_hi = f"lagbhag {months} mahine" if months and (not weeks or weeks > 12) else f"lagbhag {weeks} hafte" if weeks else None
    hold_en = {"restaurants": "reserve a table", "gyms": "hold a spot",
               "pharmacies": "keep your regular order ready"}.get(slug, "hold a slot")
    hold_hi = {"restaurants": "ek table reserve kar dein", "gyms": "ek spot rakh dein",
               "pharmacies": "regular order ready rakh dein"}.get(slug, "ek slot rakh dein")
    when = f" for {cap_days(pref)}" if pref else ""
    if f.lang == "hinglish":
        lines = [f"Hi {addr or name} 👋 {speak} se.",
                 (f"Aapki last {unit} ko {gap_hi} ho gaye — koi baat nahi, sabke saath hota hai." if gap_hi
                  else "Kaafi time ho gaya — koi baat nahi, sabke saath hota hai.")]
        if offer:
            lines.append(f"Hamara '{offer}' offer abhi live hai" + (f" — {focus} goal pe wapas aane ka easy tareeka." if focus else "."))
        lines.append(f"Is hafte aapke liye{when} {hold_hi}? YES reply karein — koi commitment nahi.")
    else:
        lines = [f"Hi {addr or name} 👋 {speak} here.",
                 (f"It's been {gap_en} since your last {unit} — happens to everyone, no pressure." if gap_en
                  else "It's been a while — happens to everyone, no pressure.")]
        if offer:
            lines.append(f"Our '{offer}' offer is live right now" + (f" — an easy way to restart your {focus} goal." if focus else "."))
        lines.append(f"Want us to {hold_en}{when} this week? Reply YES — no commitment.")
    return _result(" ".join(lines), "binary_yes_no",
                   "Lapsed-customer win-back: no-shame tone, time since last visit, past goal, real live offer, "
                   "preferred time; single yes.", hold_en)


def c_trial(f: F) -> dict:
    name, addr, speak = _cust(f)
    trial = f.R.get("trial_date_label")
    opts = f.D.get("slot_labels") or []
    service = next((s for s in ((f.CU or {}).get("relationship") or {}).get("services_received") or []), "trial class")
    them = name if addr and addr != name else "you"
    lines = [f"Hi {addr or name}, {speak} here 🙏",
             f"Hope {them} enjoyed the {service}" + (f" on {trial}" if trial else "") + "!"]
    if opts:
        lines.append(f"The next session is {join_human(opts, 'or')}.")
        lines.append(f"Shall we keep a spot for {them}? Reply YES.")
    else:
        lines.append(f"Shall we keep a spot for {them} in the next batch? Reply YES.")
    return _result(" ".join(lines), "binary_yes_no",
                   "Trial follow-up addressed to the parent: trial date, next real session, one yes.", "hold the next session")


def c_wedding(f: F) -> dict:
    name, addr, speak = _cust(f)
    days = f.D.get("days_to_wedding")
    trial = f.R.get("trial_completed_label")
    step = f.R.get("next_step_window_open_readable") or ""
    m = re.match(r"^(.*?)\s*(\d+)\s*day$", step)
    program = f"{m.group(2)}-day {m.group(1)}".replace("skin prep", "skin-prep") if m else step
    pref = ((f.CU or {}).get("preferences") or {}).get("preferred_slots")
    lines = [f"Hi {addr or name} 💍 {speak} here."]
    if isinstance(days, int) and days > 0:
        lines.append(f"{days} days to your wedding" + (f" — since your bridal trial on {trial}, now's the right window to start the {program}." if program
                                                       else " — a good time to plan your pre-bridal sessions."))
    lines.append((f"Want me to block a {pref.capitalize()} slot for your first session? " if pref else "Want me to block a slot for your first session? ")
                 + "Reply YES.")
    return _result(" ".join(lines), "binary_yes_no",
                   "Bridal follow-up: countdown computed from the wedding date, continuity from the trial, next-step "
                   "window, preferred day; no invented price.", "book the first session")


def c_generic(f: F) -> dict:
    name, addr, speak = _cust(f)
    slots = f.D.get("slot_labels") or []
    offer = f.active_offer()
    appt = f.R.get("appointment_label") or f.R.get("slot_label") or (slots[0] if slots else None)
    kind_h = humanize_token(f.fs.get("meta", {}).get("kind_raw") or "update")
    if f.lang == "hinglish":
        lines = [f"Hi {addr or name}, {speak} se."]
        lines.append(f"Aapke liye {appt} ready hai." if appt else f"Aapke liye ek quick update: {kind_h}.")
        if offer:
            lines.append(f"{offer}.")
        lines.append("Confirm karne ke liye YES reply karein.")
    else:
        lines = [f"Hi {addr or name}, {speak} here."]
        lines.append(f"We have {appt} for you." if appt else f"A quick update for you: {kind_h}.")
        if offer:
            lines.append(f"{offer}.")
        lines.append("Reply YES to confirm.")
    return _result(" ".join(lines), "binary_yes_no",
                   f"Customer {kind_h} on the merchant's behalf with real slot/offer; single yes.", "confirm")


def c_appointment(f: F) -> dict:
    name, addr, speak = _cust(f)
    label = next((f.R[k] for k in f.R if k.endswith("_label") and ("appointment" in k or "slot" in k or "booking" in k)), None) \
        or (f.D.get("slot_labels") or [None])[0]
    service = f.R.get("service_readable") or (humanize_token(f.T["service"]) if f.T.get("service") else "appointment")
    if f.lang == "hinglish":
        body = (f"Hi {addr or name}, {speak} se. Reminder: aapka {service} appointment kal hai — {label}. "
                "Confirm karne ke liye CONFIRM reply karein, ya time badalna ho toh bata dijiye.") if label else \
               f"Hi {addr or name}, {speak} se. Aapka {service} appointment kal hai. CONFIRM reply karein."
    else:
        body = (f"Hi {addr or name}, {speak} here. Reminder: your {service} is tomorrow — {label}. "
                "Reply CONFIRM to keep it, or tell us if you need a different time.") if label else \
               f"Hi {addr or name}, {speak} here. Reminder: your {service} is tomorrow. Reply CONFIRM to keep it."
    return _result(body, "binary_confirm_cancel",
                   "Appointment reminder with the exact booked time; confirm-or-reschedule in one reply.", "confirm the appointment")


def c_slot_open(f: F) -> dict:
    name, addr, speak = _cust(f)
    slots = f.D.get("slot_labels") or []
    stylist = f.T.get("stylist") or f.T.get("staff")
    pref_stylist = ((f.CU or {}).get("preferences") or {}).get("preferred_stylist")
    who = f" with {stylist}" + (" — your usual" if pref_stylist and stylist and pref_stylist.lower() == str(stylist).lower() else "") if stylist else ""
    if not slots:
        return c_generic(f)
    if f.lang == "hinglish":
        body = f"Hi {addr or name}, {speak} se. Ek slot abhi khula hai{who}: {slots[0]}. Chahiye toh YES reply karein, aapke liye hold kar denge."
    else:
        body = f"Hi {addr or name}, {speak} here. A slot just opened up{who}: {slots[0]}. Want it? Reply YES and we'll hold it for you."
    return _result(body, "binary_yes_no",
                   "Real open slot offered to a relevant customer (preferred stylist honoured when it matches); one yes.",
                   "hold the slot")


MERCHANT_TEMPLATES = {
    "research_digest": t_research, "regulation_change": t_regulation, "cde_opportunity": t_cde,
    "supply_alert": t_supply, "perf_dip": t_perf_dip, "perf_spike": t_perf_spike,
    "seasonal_perf_dip": t_seasonal_dip, "milestone_reached": t_milestone,
    "review_theme_emerged": t_review_theme, "renewal_due": t_renewal, "winback_eligible": t_winback,
    "dormant_with_vera": t_dormant, "gbp_unverified": t_gbp_unverified, "festival_upcoming": t_festival,
    "ipl_match_today": t_ipl, "category_seasonal": t_category_seasonal, "competitor_opened": t_competitor,
    "curious_ask_due": t_curious, "active_planning_intent": t_planning, "category_trend": t_trend,
    "weather": t_weather, "local_news": t_local_news,
}
CUSTOMER_TEMPLATES = {
    "recall_due": c_recall, "chronic_refill_due": c_refill, "customer_lapsed": c_lapsed,
    "trial_followup": c_trial, "wedding_package_followup": c_wedding,
    "appointment_tomorrow": c_appointment, "unplanned_slot_open": c_slot_open,
}


def has_template(fs: dict) -> bool:
    """True when this trigger kind has a hand-written template (not the generic fallback)."""
    f = F(fs)
    return f.kind in (CUSTOMER_TEMPLATES if f.CU is not None else MERCHANT_TEMPLATES)


def compose_template(fs: dict) -> dict:
    f = F(fs)
    if f.CU is not None:
        fn = CUSTOMER_TEMPLATES.get(f.kind, c_generic)
    else:
        fn = MERCHANT_TEMPLATES.get(f.kind, t_generic)
    try:
        return fn(f)
    except Exception:  # a template must never crash the tick
        fallback = c_generic if f.CU is not None else t_generic
        return fallback(f)


# --------------------------------------------------------------------------- reply building blocks
def _loc(f: F) -> str:
    return f", {f.M.get('locality')}" if f.M.get("locality") else ""


def _confirm(f: F, en: str, hi: str) -> str:
    return _pick(f, en, hi)


def deliverable(fs: dict, next_step: str | None, message: str = "") -> dict:
    """What the bot hands over when they say yes: the actual artifact, no more questions.
    Every branch uses only fact-sheet content (plus the merchant's own words)."""
    f = F(fs)
    if f.CU is not None:
        return _result(_pick(f, "Done — you're all set. We'll send a reminder before your visit. Reply here if anything changes.",
                             "Ho gaya — aap set hain. Visit se pehle reminder bhej denge. Kuch badalna ho toh yahin reply karein."),
                       "none", "Customer confirmed; closing the loop with a clear confirmation.", "done")
    item = f.C.get("digest_item") or {}
    k = f.kind
    offer = f.active_offer() or f.catalog_service()
    pos = f.positive_theme()
    publish = _confirm(f, "Reply CONFIRM and I'll publish it.", "CONFIRM reply karein, main publish kar dungi.")

    def done(body: str, why: str, nxt: str, cta: str = "binary_confirm_cancel") -> dict:
        return _result(body, cta, why, nxt)

    if k == "research_digest" and item:
        summ = first_sentence(item.get("summary", ""))
        draft = (f"From {f.name}: new research ({item.get('source')}) — {_strip_end(summ)}. "
                 "If this sounds like you, reply here to book a quick check-up.")
        return done(f"Here's the 3-line summary:\n• {_strip_end(item.get('title'))}\n• {_strip_end(summ)}\n"
                    f"• Suggested action: {_strip_end(item.get('actionable', 'review your recall intervals'))}\n\n"
                    f"Patient WhatsApp draft:\n\"{draft}\"\n\nReply CONFIRM and I'll queue it for your patient list.",
                    "Merchant said yes: delivered the summary and patient draft in one turn; confirm to queue.",
                    "queue the patient message")
    if k == "regulation_change" and item:
        points = split_sentences(item.get("summary", ""))[:3] + ([item["actionable"]] if item.get("actionable") else [])
        return done("Here's your checklist:\n" + "\n".join(f"• {_strip_end(p)}" for p in points)
                    + "\n\nReply CONFIRM and I'll add this to your SOP notes.",
                    "Merchant said yes: delivered the audit checklist immediately.", "save to SOP notes")
    if k == "cde_opportunity":
        when = f.D.get("event_label")
        fee = item.get("actionable") or f.R.get("fee_readable") or ""
        body = (f"Saved: {_strip_end(item.get('title') or 'the session')}" + (f" on {when}" if when else "") + "."
                + (f" Fee: {_strip_end(fee)}." if fee else "")
                + " I'll send you a reminder the evening before. Reply CONFIRM and I'll lock it in your calendar.")
        return done(body, "Merchant said yes: saved the event with its exact details; confirm to lock it.", "add to calendar")
    if k == "supply_alert":
        mol = f.T.get("molecule", "the medicine")
        batches = join_human(f.T.get("affected_batches") or [])
        note = (f"Namaste, {f.name} here. There's a voluntary recall on {mol}" + (f" batches {batches}" if batches else "")
                + ". Please check the batch number on your strip — if it matches, bring it in and we'll replace it.")
        return done(f"Customer note draft:\n\"{note}\"\n\nPickup plan: flag the batches at the counter, swap from fresh "
                    "stock, and log each replacement.\n\nReply CONFIRM and I'll send the note to affected customers.",
                    "Merchant said yes: delivered the customer note + pickup workflow.", "send the note")
    if k == "active_planning_intent":
        topic = f.R.get("intent_topic_readable") or "plan"
        base = f.D.get("draft_base_offer") or f.active_offer() or "our menu"
        return done(f"Here's the outreach draft for the {topic}:\n\"Hi! {f.name}{_loc(f)} here. {base} — bulk orders "
                    "for your team are now easy to set up. Reply here and we'll share options.\"\n\nReply CONFIRM and I'll finalise it.",
                    "Intent committed: delivered the next artifact without re-qualifying.", "finalise the draft")
    if k in ("gbp_unverified",) or (k == "perf_dip" and "verification" in (next_step or "")):
        path = f.R.get("verification_path_readable") or "phone call or postcard"
        return done(f"Here's how we'll do it:\n1) Open your Google Business Profile and tap 'Get verified'\n"
                    f"2) Pick whichever option Google offers you ({path})\n"
                    "3) Send me the code when it arrives and I'll finish the rest\n\nReply CONFIRM when you're ready to start.",
                    "Merchant said yes: gave the exact verification steps and took over the remaining work.", "complete verification")
    if k in ("perf_dip", "winback_eligible"):
        svc = f.catalog_service()
        lines = [f"Here's the restart plan for {f.name}:"]
        if svc and not f.active_offer():
            lines.append(f"• Put '{svc}' live as your headline offer")
        lines += ["• Refresh photos and the business description", "• One Google post a week, drafted by me for your approval"]
        post = f"{f.active_offer() or svc} at {f.name}{_loc(f)}. Call or walk in to book." if (f.active_offer() or svc) else None
        if post:
            lines.append(f"\nFirst post draft:\n\"{post}\"")
        lines.append("\n" + publish)
        return done("\n".join(lines), "Merchant said yes: concrete restart plan plus a ready first post.", "publish the first post")
    if k == "perf_spike":
        driver = re.sub(r"\s*post$", "", f.R.get("likely_driver_readable") or "")
        offers = f.M.get("active_offers") or ([offer] if offer else [])
        o1 = offers[0] if offers else None
        o2 = offers[1] if len(offers) > 1 else o1
        drafts = [f"Post 1: \"{(driver.capitalize() + ' at ') if driver else ''}{f.name}{_loc(f)}"
                  f"{' — ' + o1 + ' is on now' if o1 else ''}. Call to book your first session.\"",
                  f"Post 2: \"New here? {o2 + ' at ' if o2 else 'Visit '}{f.name}. Message us to book.\""]
        return done("Here are two posts in the same style:\n" + "\n".join(drafts) + "\n\n"
                    + _confirm(f, "Reply CONFIRM and I'll publish both.", "CONFIRM reply karein, dono publish kar dungi."),
                    "Merchant said yes: two ready posts riding the current spike.", "publish both posts")
    if k == "seasonal_perf_dip":
        return done(f"Summer attendance challenge for {f.name}:\n• Keep a weekly attendance streak through the summer\n"
                    "• Streak-keepers get a shout-out on our Google page\n• Weekly WhatsApp nudge to members who miss a week\n\n"
                    "Member announcement draft:\n\"Summer's here — let's keep the streak alive! Show up every week and get featured "
                    f"on our wall. See you at {f.name}!\"\n\nReply CONFIRM and I'll send it to your members.",
                    "Merchant said yes: retention program + ready announcement for the existing member base.", "send to members")
    if k == "milestone_reached":
        praise = f" If you enjoyed our {pos['theme']}," if pos else ""
        return done(f"Review request draft:\n\"Hi! Thanks for being a regular at {f.name}.{praise} a quick Google review "
                    "would mean a lot to us 🙏\"\n\nReply CONFIRM and I'll send it to your regulars.",
                    "Merchant said yes: delivered the review-request message.", "send to regulars")
    if k == "review_theme_emerged":
        theme = f.R.get("theme_readable") or "this issue"
        return done(f"Public reply draft:\n\"Thank you for telling us — we're sorry about the {theme}. We're tightening this up "
                    "and would love another chance; please message us directly so we can make it right.\"\n\n"
                    f"Fix note for your team: track every order where {theme} happens this week and review it together on Sunday.\n\n"
                    "Reply CONFIRM and I'll post the reply.",
                    "Merchant said yes: public reply + operational fix note.", "post the reply")
    if k == "renewal_due":
        plan = f.T.get("plan") or "current"
        amt = f.T.get("renewal_amount")
        return done(f"Renewing your {plan} plan" + (f" at ₹{amt:,}" if isinstance(amt, int) else "")
                    + " — your listing, posts and offers keep running without a gap. Reply CONFIRM and I'll send the payment "
                      "request to this number.", "Merchant said yes: moved straight to renewal.", "send the payment request")
    if k == "dormant_with_vera":
        items = f.C.get("other_digest_items") or []
        act = next((d.get("actionable") for d in items if "GBP" in str(d.get("actionable", ""))), None) or \
            (items[0].get("actionable") if items else None)
        return done(f"Here's the change I'll make: {_strip_end(act) if act else 'refresh your listing'}.\n\n"
                    "Reply CONFIRM and I'll apply it today.", "Dormant merchant re-engaged: applying the suggested change.", "apply the change")
    if k == "festival_upcoming":
        fest = f.T.get("festival", "Festive")
        return done(f"{fest} post draft:\n\"{fest} special at {f.name}{_loc(f)}: {offer or 'festive packages'} — book your slot "
                    "early before the rush.\"\n\n" + publish, "Merchant said yes: festival post ready to schedule.", "schedule the post")
    if k == "ipl_match_today":
        match = f.T.get("match", "tonight's match")
        weekend = f.D.get("match_is_weekend") or f.T.get("is_weeknight") is False
        post = (f"Watching {match} at home tonight? {f.name} delivers hot and fast — order now." if weekend
                else f"{match} tonight! {f.active_offer() or 'Match-night specials'} at {f.name}{_loc(f)} — come watch with us.")
        return done(f"Match-night post draft:\n\"{post}\"\n\n" + publish, "Merchant said yes: match-night post ready.", "publish the post")
    if k == "category_seasonal":
        trends = f.R.get("trends_readable") or []
        up = [t.rsplit(" ", 1)[0].replace(" demand", "") for t in trends if "+" in t]
        items_txt = join_human(up) if up else "seasonal essentials"
        return done(f"Counter note: \"Summer essentials in stock: {items_txt}.\"\n\nRepeat-customer WhatsApp:\n\"Summer's here — "
                    f"{items_txt} are in stock at {f.name}{_loc(f)}. Reply to order.\"\n\nReply CONFIRM and I'll send it.",
                    "Merchant said yes: counter note + customer WhatsApp.", "send the WhatsApp")
    if k == "competitor_opened":
        edge = (pos.get("quote") or pos["theme"]) if pos else "care you can trust"
        return done(f"Google post draft:\n\"At {f.name}{_loc(f)}: “{_strip_end(edge)}.” {offer + ' — ' if offer else ''}book your visit.\"\n\n"
                    + publish, "Merchant said yes: post that leads with proven strength, not price.", "publish the post")
    if k == "curious_ask_due":
        from .classifier import COMMIT  # local import avoids a cycle
        trend = (f.C.get("top_search_trends") or [""])[0]
        guess = re.search(r"'([^']+)'", trend).group(1).replace(" near me", "").title() if "'" in trend else (offer or f.name)
        said = message.strip().rstrip(".!")
        svc = truncate(said, 60) if said and not COMMIT.search(said) else guess
        return done(f"Love it. Google post draft:\n\"{svc} at {f.name}{_loc(f)} — most-asked this week. Message us to book.\"\n\n"
                    "And a ready reply for price questions: \"Thanks for asking! Here's our current price list — reply with a "
                    "time and we'll hold a slot for you.\"\n\n" + publish,
                    "Merchant answered the curious ask: turned their own words into a post + reply template.", "publish the post")
    post = f"{offer} at {f.name}{_loc(f)}. Call or walk in to book." if offer \
        else f"{f.name}{_loc(f)} — call or walk in, we'd love to help."
    return done(_pick(f, f"On it. Here's the draft:\n\"{post}\"\n\n{publish}",
                      f"Bilkul. Yeh raha draft:\n\"{post}\"\n\n{publish}"),
                "Merchant said yes: moved straight to a ready draft; confirm to publish.", "publish the draft")


def autoreply_nudge(fs: dict, next_step: str | None) -> str:
    f = F(fs)
    step = next_step or "take it from there"
    return _pick(f, f"Looks like an auto-reply 🙂 Whenever the owner sees this, just reply YES and I'll {step}.",
                 f"Lagta hai yeh auto-reply hai 🙂 Owner jab dekhein, bas YES reply kar dein — main {step} kar dungi.")


def offtopic_reply(fs: dict, message: str, next_step: str | None) -> str:
    f = F(fs)
    low = message.lower()
    who = ("your CA" if re.search(r"gst|tax|itr|audit|accounts?|tds", low) else
           "your bank" if re.search(r"loan|emi|credit card|bank", low) else "a specialist")
    step = next_step or "continue where we left off"
    return _pick(f, f"That one's outside what I can help with — {who} is the right person for it. Coming back to our thread: shall I {step}?",
                 f"Yeh mere scope se bahar hai — iske liye {who} best rahenge. Wapas apne topic pe: {_hi_ask(step)}")


def _hi_ask(step: str, start: bool = False) -> str:
    """Steps are English verb phrases; set them off instead of splicing them into Hindi grammar."""
    return f"{'K' if start else 'k'}ya main ye kar doon: {step}? Bas YES bhej dijiye."


def question_reply(fs: dict, message: str, next_step: str | None) -> str:
    f = F(fs)
    step = next_step or "take the next step"
    low = message.lower()
    if re.search(r"how long|how much time|how many days|kitna time|kitni der|kitne din|time lagega|kab tak|takes", low):
        return _pick(f, f"Just a couple of minutes from you — I do the drafting and you only approve. Shall I {step}?",
                     f"Aapka bas 2 minute lagega — drafting main karungi, aap sirf approve karein. {_hi_ask(step, start=True)}")
    if re.search(r"who are you|what is this|kaun|who is this", low):
        return _pick(f, f"I'm Vera, magicpin's assistant helping {f.name} get more customers. Shall I {step}?",
                     f"Main Vera hoon, magicpin ki assistant — {f.name} ke growth mein madad karti hoon. {_hi_ask(step, start=True)}")
    return _pick(f, f"Good question — I'll confirm the exact details and come back to you on that. Meanwhile, shall I {step}?",
                 f"Accha sawaal — exact details confirm karke batati hoon. Tab tak, {_hi_ask(step)}")


def hostile_exit(fs: dict) -> str:
    f = F(fs)
    return _pick(f, "Sorry for the bother — I won't message again. If you ever need a hand, just send 'Hi Vera'. 🙏",
                 "Maaf kijiye — ab message nahi karungi. Kabhi zaroorat ho toh bas 'Hi Vera' bhej dijiye. 🙏")


def closing_ack(fs: dict) -> str:
    """Final confirmation once they approve a delivered draft — worded for what was actually done."""
    f = F(fs)
    k = f.kind
    en = {
        "cde_opportunity": "Locked in — you'll get a reminder the evening before.",
        "renewal_due": "Done — the payment request is on its way; your listing keeps running without a gap.",
        "gbp_unverified": "Great — send me the code as soon as it arrives and I'll finish the verification.",
        "regulation_change": "Saved to your SOP notes. I'll flag it again two weeks before the deadline.",
        "supply_alert": "Sending it now to the affected customers — I'll update you as replacements come in.",
        "seasonal_perf_dip": "Sent to your members. I'll share the streak numbers next week.",
        "milestone_reached": "Sent to your regulars — I'll tell you the moment you cross the milestone.",
        "review_theme_emerged": "Reply posted. I'll keep an eye on new reviews for the same theme.",
        "active_planning_intent": "Finalised — I'll share the send-ready version shortly.",
    }.get(k, "Done — it's live. I'll share how it performs.")
    hi = {
        "cde_opportunity": "Lock ho gaya — ek din pehle shaam ko reminder aa jayega.",
        "renewal_due": "Ho gaya — payment request bhej rahi hoon; listing bina ruke chalti rahegi.",
        "gbp_unverified": "Badhiya — code aate hi bhej dijiye, baaki main kar dungi.",
    }.get(k, "Ho gaya — live hai. Results aate hi share karungi.")
    return _pick(f, en, hi)


def slot_confirmation(fs: dict, slot: str) -> str:
    f = F(fs)
    name = ((f.CU or {}).get("addressee") or (f.CU or {}).get("name") or "").strip()
    if f.lang in ("hinglish", "hindi_roman"):
        return f"Ho gaya{', ' + name if name else ''} — {slot} aapke liye book hai. Milte hain! Time badalna ho toh yahin reply karein."
    return f"Done{', ' + name if name else ''} — {slot} is booked for you. See you then! Reply here if you need to change it."


def truncate_body(text: str, n: int = 1000) -> str:
    return truncate(text, n)
