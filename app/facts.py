"""FactSheet builder — the grounding layer.

The composer (LLM or template) only ever sees this compact, pre-computed sheet, never the
raw contexts. Every derived number (days left, % vs peer, price gaps, tiers) is computed
HERE in code, so the validator can check that each number in a message exists in the sheet.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

from .playbooks import playbook_for
from .resolver import Bundle
from .textutil import (
    first_sentence, fmt_int, fmt_pct, humanize_token, parse_number, price_in, rupees, truncate,
)
from .timeutil import IST, date_key, days_between, label_date, label_datetime, parse_iso

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
EMOJI = {"dentists": "🦷", "salons": "✨", "gyms": "💪", "restaurants": "🍽️", "pharmacies": ""}

LANGUAGE_DIRECTIVES = {
    "english": "Write in clear, natural English.",
    "english_light_hindi": ("Write mainly in natural English; a light Hindi touch (one short Roman-script "
                            "phrase) is welcome but optional. Never Devanagari."),
    "hinglish": ("Write in natural Hinglish (Roman script), the way urban Indians text: mix Hindi and "
                 "English roughly half-half. Keep numbers, prices, dates and slot labels exactly as given."),
    "hindi_roman": ("Write in simple, respectful Roman-script Hindi (use 'aap', 'ji'); English words for "
                    "medicine names, prices and dates are fine."),
    "english_simple": ("Write in simple, warm English (the customer's language pref is a regional-English "
                       "mix; don't attempt the regional language beyond at most one greeting word)."),
}


# --------------------------------------------------------------------------- helpers
def _clean(obj):
    """Drop None / empty values recursively so the sheet stays compact."""
    if isinstance(obj, dict):
        out = {k: _clean(v) for k, v in obj.items()}
        return {k: v for k, v in out.items() if v not in (None, "", [], {})}
    if isinstance(obj, list):
        return [x for x in (_clean(v) for v in obj) if x not in (None, "", [], {})]
    return obj


def owner_first_name(merchant: dict) -> str | None:
    ident = merchant.get("identity") or {}
    first = ident.get("owner_first_name")
    if first:  # generated data sometimes stores "Dr. Asha" — keep just the name
        return re.sub(r"^(?:dr|doctor)\.?\s+", "", str(first).strip(), flags=re.IGNORECASE) or None
    m = re.search(r"\bDr\.?\s+([A-Z][a-z]+)", ident.get("name", ""))
    return m.group(1) if m else None


def salutation(merchant: dict, category_slug: str) -> str:
    first = owner_first_name(merchant)
    name = (merchant.get("identity") or {}).get("name") or "there"
    if category_slug == "dentists":
        return f"Dr. {first}" if first else "Doctor"
    return first or f"{name} team"


def merchant_language(merchant: dict) -> str:
    langs = [str(l).lower() for l in (merchant.get("identity") or {}).get("languages") or []]
    return "english_light_hindi" if "hi" in langs else "english"


def customer_language(customer: dict) -> str:
    pref = str((customer.get("identity") or {}).get("language_pref") or "").lower()
    if "hi-en" in pref or "hinglish" in pref or ("hi" in pref and "mix" in pref):
        return "hinglish"
    if pref in ("hi", "hindi"):
        return "hindi_roman"
    if "mix" in pref:
        return "english_simple"
    return "english"


def parse_person(customer: dict) -> dict:
    """'Aanya (parent: Sneha)' -> child Aanya, addressee Sneha. Via-son channels -> family."""
    ident = customer.get("identity") or {}
    raw = str(ident.get("name") or "").strip()
    prefs = customer.get("preferences") or {}
    out = {"name": raw, "addressee": raw, "relation": None}
    m = re.match(r"^(.*?)\s*\((\w+):\s*([^)]+)\)\s*$", raw)
    if m:
        out.update(name=m.group(1).strip(), addressee=m.group(3).strip(), relation=m.group(2).lower())
    channel = str(prefs.get("channel") or "")
    via = re.search(r"via_(\w+)", channel)
    if via and not m:
        out.update(addressee=None, relation=via.group(1))  # e.g. son reads the chat
    if raw.startswith("(") or not raw:
        out.update(name=None, addressee=None)
    surname = re.match(r"^(?:Mr|Mrs|Ms|Shri|Smt)\.?\s+(\w+)", raw)
    if surname:
        out["honorific_hindi"] = f"{surname.group(1)} ji"
    return out


def month_in_range(month: int, rng: str) -> bool:
    parts = re.findall(r"[A-Za-z]{3}", rng or "")
    idx = [MONTHS.get(p.lower()) for p in parts if MONTHS.get(p.lower())]
    if not idx:
        return False
    if len(idx) == 1:
        return month == idx[0]
    start, end = idx[0], idx[-1]
    return start <= month <= end if start <= end else (month >= start or month <= end)


def _pct_fields(d: dict) -> dict:
    out = {}
    for k, v in (d or {}).items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and ("pct" in k or k == "ctr") and abs(v) <= 5:
            out[k.replace("_pct", "")] = fmt_pct(v, signed=("delta" in k or k.endswith("_pct") and v < 0))
        else:
            out[k] = v
    return out


def _signed_pct(v) -> str:
    return fmt_pct(v, signed=True)


def _date_from_text(text: str) -> datetime | None:
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text or "")
    return parse_iso(m.group(1)) if m else None


def _slot_labels(value, now: datetime | None = None) -> list[str]:
    """Human labels for offered slots; slots already in the past are dropped."""
    out = []
    for s in value or []:
        if isinstance(s, dict) and now is not None and s.get("iso"):
            dt = parse_iso(s["iso"])
            if dt and dt < now:
                continue
        if isinstance(s, dict):
            label = s.get("label")
            if not label and s.get("iso"):
                dt = parse_iso(s["iso"])
                label = label_datetime(dt) if dt else None
            if label:
                out.append(str(label))
        elif isinstance(s, str):
            dt = parse_iso(s)
            out.append(label_datetime(dt) if dt else s)
    return out


def _trend_item(s: str) -> str:
    """'ORS_demand_+40' -> 'ORS demand +40%'."""
    m = re.match(r"^(.*?)_?([+-]\d+(?:\.\d+)?)$", s)
    if m:
        return f"{humanize_token(m.group(1))} {m.group(2)}%"
    return humanize_token(s)


# --------------------------------------------------------------------------- sections
def merchant_section(m: dict, cat_slug: str) -> dict:
    ident = m.get("identity") or {}
    perf = m.get("performance") or {}
    delta = {k.replace("_pct", ""): _signed_pct(v) for k, v in (perf.get("delta_7d") or {}).items()
             if isinstance(v, (int, float))}
    offers = m.get("offers") or []
    active = [o.get("title") for o in offers if str(o.get("status", "active")).lower() in ("active", "live", "running")]
    other = [f"{o.get('title')} ({o.get('status')})" for o in offers
             if str(o.get("status", "active")).lower() not in ("active", "live", "running")]
    history = [
        _clean({"from": t.get("from"), "body": truncate(t.get("body", ""), 260), "engagement": t.get("engagement"),
                "ts": t.get("ts")})
        for t in (m.get("conversation_history") or [])[-4:]
    ]
    themes = [
        _clean({"theme": humanize_token(t.get("theme", "")), "sentiment": t.get("sentiment"),
                "count_30d": t.get("occurrences_30d"), "quote": t.get("common_quote")})
        for t in (m.get("review_themes") or [])
    ]
    return _clean({
        "name": ident.get("name"),
        "owner_first_name": owner_first_name(m),
        "salutation": salutation(m, cat_slug),
        "locality": ident.get("locality"),
        "city": ident.get("city"),
        "verified_on_google": ident.get("verified"),
        "languages": ident.get("languages"),
        "established_year": ident.get("established_year"),
        "subscription": m.get("subscription"),
        "performance_30d": _clean({
            "views": perf.get("views"), "calls": perf.get("calls"), "directions": perf.get("directions"),
            "leads": perf.get("leads"), "ctr": fmt_pct(perf["ctr"]) if isinstance(perf.get("ctr"), (int, float)) else None,
            "window_days": perf.get("window_days"),
        }),
        "change_7d": delta,
        "active_offers": active,
        "past_offers": other,
        "customer_aggregate": _pct_fields(m.get("customer_aggregate") or {}),
        "signals": m.get("signals"),
        "review_themes": themes,
        "recent_conversation": history,
    })


def category_section(cat: dict, now: datetime, digest_item: dict | None) -> dict:
    voice = cat.get("voice") or {}
    taboos = list(voice.get("vocab_taboo") or []) + list(voice.get("taboos") or []) + list(cat.get("taboos") or [])
    peer = cat.get("peer_stats") or {}
    peer_fmt = {}
    for k, v in peer.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and (k.endswith("_pct") or k.endswith("ctr")):
            peer_fmt[k] = fmt_pct(v)
        else:
            peer_fmt[k] = v
    month = now.astimezone(IST).month
    beats = [f"{b.get('month_range')}: {b.get('note')}" for b in cat.get("seasonal_beats") or []
             if month_in_range(month, b.get("month_range", ""))]
    upcoming = []  # the next seasonal beats after this month (for event triggers without dates)
    for step in range(1, 12):
        m = (month - 1 + step) % 12 + 1
        for b in cat.get("seasonal_beats") or []:
            label = f"{b.get('month_range')}: {b.get('note')}"
            if month_in_range(m, b.get("month_range", "")) and label not in beats and label not in upcoming:
                upcoming.append(label)
        if len(upcoming) >= 2:
            break
    trends = sorted(cat.get("trend_signals") or [], key=lambda t: -(t.get("delta_yoy") or 0))[:3]
    trend_lines = [
        f"'{t.get('query')}' searches {_signed_pct(t.get('delta_yoy'))} YoY"
        + (f" ({t.get('segment_age')}, {t.get('skew')})" if t.get("segment_age") else "")
        for t in trends if t.get("query")
    ]
    other_digest = [
        _clean({"title": d.get("title"), "source": d.get("source"), "kind": d.get("kind"),
                "actionable": d.get("actionable")})
        for d in (cat.get("digest") or []) if not digest_item or d.get("id") != digest_item.get("id")
    ][:5]
    return _clean({
        "slug": cat.get("slug"),
        "display_name": cat.get("display_name"),
        "tone": voice.get("tone"),
        "register": voice.get("register"),
        "vocab": (voice.get("vocab_allowed") or [])[:16],
        "taboos": taboos,
        "tone_examples": voice.get("tone_examples"),
        "peer_benchmarks": peer_fmt,
        "offer_catalog": [o.get("title") for o in cat.get("offer_catalog") or []],
        "seasonal_now": beats,
        "seasonal_next": upcoming[:2],
        "top_search_trends": trend_lines,
        "digest_item": digest_item,
        "other_digest_items": other_digest,
        "shareable_content_titles": [p.get("title") for p in cat.get("patient_content_library") or []][:3],
    })


def trigger_section(trg: dict, now: datetime) -> tuple[dict, dict]:
    """Returns (cleaned payload, derived-from-payload)."""
    payload = dict(trg.get("payload") or {})
    for k in ("merchant_id", "customer_id", "category", "placeholder", "metric_or_topic"):
        payload.pop(k, None)  # ids + generator placeholders carry no message-worthy facts
    derived: dict = {}
    for k, v in list(payload.items()):
        if isinstance(v, str) and ("iso" in k or "date" in k or k in ("deadline", "when", "start", "trial_completed")):
            dt = parse_iso(v)
            if dt:
                name = k.replace("_iso", "")
                derived[f"{name}_label"] = label_datetime(dt) if "T" in v else label_date(dt)
                diff = days_between(now, dt)
                derived[f"{name}_days_from_today"] = diff
        elif isinstance(v, list) and v and isinstance(v[0], dict) and ("iso" in v[0] or "label" in v[0]):
            derived[f"{k}_labels"] = _slot_labels(v, now)
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and (
                k.endswith("_pct") or (("delta" in k or "yoy" in k) and abs(v) <= 5)):
            derived[k.replace("_pct", "")] = _signed_pct(v)
        elif isinstance(v, list) and v and all(isinstance(x, str) for x in v) and any(re.search(r"[+-]\d+$", x) for x in v):
            derived[f"{k}_readable"] = [_trend_item(x) for x in v]
        elif isinstance(v, str) and "_" in v and " " not in v and k not in ("theme",):
            derived[f"{k}_readable"] = humanize_token(v)
    if isinstance(payload.get("theme"), str):
        derived["theme_readable"] = humanize_token(payload["theme"])
    if trg.get("expires_dt"):
        derived["expires_label"] = label_datetime(trg["expires_dt"])
    return payload, derived


def customer_section(c: dict, now: datetime) -> dict:
    rel = c.get("relationship") or {}
    services = [s for s in rel.get("services_received") or [] if s and s != "..."]
    counts: dict[str, int] = {}
    for s in services:
        counts[humanize_token(s)] = counts.get(humanize_token(s), 0) + 1
    person = parse_person(c)
    prefs = dict(c.get("preferences") or {})
    rel_out = {
        "first_visit": rel.get("first_visit"),
        "last_visit": rel.get("last_visit"),
        "visits_total": rel.get("visits_total"),
        "services_received": [f"{k} x{v}" if v > 1 else k for k, v in counts.items()],
        "favourite": rel.get("favourite_dish"),
    }
    last = parse_iso(rel.get("last_visit"))
    if last and days_between(last, now) >= 0:
        d = days_between(last, now)
        rel_out["days_since_last_visit"] = d
        if d >= 14:
            rel_out["weeks_since_last_visit"] = round(d / 7)
        if d >= 45:
            rel_out["months_since_last_visit"] = round(d / 30.4)
    return _clean({
        "name": person["name"],
        "addressee": person["addressee"],
        "relation_of_reader": person["relation"],
        "honorific_hindi": person.get("honorific_hindi"),
        "age_band": (c.get("identity") or {}).get("age_band"),
        "senior_citizen": (c.get("identity") or {}).get("senior_citizen"),
        "language_pref": (c.get("identity") or {}).get("language_pref"),
        "state": c.get("state"),
        "relationship": rel_out,
        "preferences": {k: (humanize_token(v) if isinstance(v, str) else v) for k, v in prefs.items()},
        "consent_scope": (c.get("consent") or {}).get("scope"),
        # chronic_conditions deliberately excluded: never put diagnoses in a message
    })


def derived_section(b: Bundle, now: datetime, payload: dict, pder: dict) -> dict:
    m, cat, trg = b.merchant, b.category, b.trigger
    perf = m.get("performance") or {}
    peer = cat.get("peer_stats") or {}
    agg = m.get("customer_aggregate") or {}
    kind = trg["kind"]
    d: dict = {}

    deltas = {k.replace("_pct", ""): v for k, v in (perf.get("delta_7d") or {}).items()
              if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "ctr_pct"}
    if deltas:  # lets perf triggers with empty payloads still name a real metric and delta
        worst = min(deltas, key=deltas.get)
        best = max(deltas, key=deltas.get)
        if deltas[worst] < 0:
            d["weakest_7d"] = {"metric": worst, "delta": _signed_pct(deltas[worst])}
        if deltas[best] > 0:
            d["strongest_7d"] = {"metric": best, "delta": _signed_pct(deltas[best])}

    ctr, pctr = perf.get("ctr"), peer.get("avg_ctr")
    if isinstance(ctr, (int, float)) and isinstance(pctr, (int, float)) and pctr:
        rel = "below" if ctr < pctr else "above" if ctr > pctr else "at"
        d["ctr_vs_peer"] = f"your CTR {fmt_pct(ctr)} vs peer avg {fmt_pct(pctr)} ({rel})"
    for metric in ("calls", "views", "directions"):
        mine, avg = perf.get(metric), peer.get(f"avg_{metric}_30d")
        if isinstance(mine, (int, float)) and isinstance(avg, (int, float)) and avg:
            d[f"{metric}_vs_peer_30d"] = f"{fmt_int(mine)} vs peer avg {fmt_int(avg)}"

    # digest-derived dates (compliance deadlines, CDE dates)
    item = b.digest_item or {}
    item_date = parse_iso(item.get("date")) if item.get("date") else None
    deadline = parse_iso(payload.get("deadline_iso") or payload.get("deadline")) or _date_from_text(
        item.get("title", "") + " " + item.get("summary", "")) if kind == "regulation_change" else None
    if deadline:
        d["deadline_label"] = label_date(deadline)
        d["days_to_deadline"] = days_between(now, deadline)
    if item_date:
        d["event_label"] = label_datetime(item_date)
        d["days_to_event"] = days_between(now, item_date)

    # segment match: digest segment ("high_risk_adults") -> merchant aggregate count
    seg = str(item.get("patient_segment") or "")
    if seg:
        seg_tokens = set(re.findall(r"[a-z]+", seg.lower().replace("adults", "adult")))
        for k, v in agg.items():
            if isinstance(v, (int, float)) and seg_tokens and seg_tokens <= set(re.findall(r"[a-z]+", k.lower())):
                noun = "patients" if cat.get("slug") == "dentists" else "customers"
                d["segment_match"] = f"{fmt_int(v)} {humanize_token(seg).replace('adults', 'adult').replace('high risk', 'high-risk')} {noun}"
    if item.get("trial_n"):
        d["trial_n"] = fmt_int(item["trial_n"])

    # festival / wedding / refill timing computed from dates (payload counters can be stale)
    for key, name in (("date", "days_until_event"), ("wedding_date", "days_to_wedding"),
                      ("stock_runs_out_iso", "days_until_runout"), ("match_time_iso", "days_until_match")):
        dt = parse_iso(payload.get(key)) if payload.get(key) else None
        if dt:
            d[name] = days_between(now, dt)
            if key == "match_time_iso":
                local = dt.astimezone(IST)
                d["match_weekday"] = local.strftime("%A")
                d["match_is_weekend"] = local.weekday() >= 5
            if key == "date":  # what the category calendar says about the event's month
                ev_month = dt.astimezone(IST).month
                beats = [f"{bt.get('month_range')}: {bt.get('note')}" for bt in cat.get("seasonal_beats") or []
                         if month_in_range(ev_month, bt.get("month_range", ""))]
                if beats:
                    d["event_month_seasonal_beats"] = beats
    if "days_until" in payload and "days_until_event" in d and abs(int(payload["days_until"]) - d["days_until_event"]) > 1:
        payload.pop("days_until")  # stale counter; the computed value wins
        d["days_until_disputed"] = True  # ...but templates avoid printing a count the reader may contradict

    # offer validity windows ("(Tue-Thu)") matter for event judgment
    for title in (merchant_section(m, cat.get("slug", "")).get("active_offers") or []):
        mm = re.search(r"\(([A-Z][a-z]{2})-([A-Z][a-z]{2})\)", title or "")
        if mm:
            d.setdefault("offer_validity", []).append(f"'{title}' runs {mm.group(1)}-{mm.group(2)} only")

    # competitor price gap
    if payload.get("their_offer"):
        theirs = price_in(payload["their_offer"])
        mine = None
        for o in m.get("offers") or []:
            if str(o.get("status", "")).lower() == "active" and price_in(o.get("title", "")):
                mine = (o.get("title"), price_in(o.get("title")))
                break
        if theirs and mine:
            d["price_comparison"] = f"their {rupees(theirs)} vs your '{mine[0]}'"
            if mine[1] > theirs:
                d["price_gap"] = f"{rupees(mine[1] - theirs)} cheaper than yours"
        if payload.get("distance_km") is not None:
            d["distance"] = f"{payload['distance_km']} km"

    # milestone gap
    if isinstance(payload.get("milestone_value"), (int, float)) and isinstance(payload.get("value_now"), (int, float)):
        gap = payload["milestone_value"] - payload["value_now"]
        if gap > 0:
            d["milestone_gap"] = int(gap)

    # renewal value recap uses their own 30d numbers
    if kind in ("renewal_due", "winback_eligible") and perf:
        d["value_last_30d"] = _clean({"views": perf.get("views"), "calls": perf.get("calls"),
                                      "leads": perf.get("leads"), "directions": perf.get("directions")})

    # planning: bulk/corporate tiers derived from their own base price
    topic = str(payload.get("intent_topic") or "")
    if kind == "active_planning_intent" and re.search(r"bulk|corporate|b2b|office|catering", topic):
        base_offer = next((o.get("title") for o in m.get("offers") or []
                           if str(o.get("status", "")).lower() == "active" and price_in(o.get("title", ""))), None)
        base = price_in(base_offer or "")
        if base:
            tiers = []
            for qty, disc in ((10, 0.10), (25, 0.15), (50, 0.20)):
                price = int(5 * round(base * (1 - disc) / 5))
                tiers.append(f"{qty}+ per order: {rupees(price)} each")
            d["draft_bulk_tiers"] = tiers
            d["draft_base_offer"] = base_offer

    # customer timing
    if b.customer is not None:
        if isinstance(payload.get("days_since_last_visit"), (int, float)):
            dsl = int(payload["days_since_last_visit"])
            d["weeks_since_last_visit"] = round(dsl / 7)
            if dsl >= 60:
                d["months_since_last_visit"] = round(dsl / 30.4)
        slots = pder.get("available_slots_labels") or pder.get("next_session_options_labels")
        if slots:
            d["slot_labels"] = slots
    return d


# --------------------------------------------------------------------------- main
def build_fact_sheet(b: Bundle, now: datetime, first_message: bool = True) -> dict:
    trg = b.trigger
    cat_slug = b.category.get("slug") or ""
    pb = playbook_for(trg["kind"], trg["scope"])
    payload, pder = trigger_section(trg, now)
    derived = derived_section(b, now, payload, pder)
    merchant = merchant_section(b.merchant, cat_slug)

    if b.customer is not None:
        lang = customer_language(b.customer)
        owner = owner_first_name(b.merchant)
        biz = merchant.get("name")
        sign_as = f"{owner} from {biz}" if owner and cat_slug != "dentists" else f"{biz}"
        directives = {
            "send_as": "merchant_on_behalf",
            "speak_as": sign_as,
            "language": lang,
            "language_rule": LANGUAGE_DIRECTIVES[lang],
            "emoji_hint": EMOJI.get(cat_slug, ""),
        }
    else:
        lang = merchant_language(b.merchant)
        directives = {
            "send_as": "vera",
            "salutation": merchant.get("salutation"),
            "language": lang,
            "language_rule": LANGUAGE_DIRECTIVES[lang],
        }
    directives.update({"cta_default": pb.cta, "first_message": first_message, "lever": pb.lever})

    sheet = {
        "meta": {
            "today": f"{now.astimezone(IST).strftime('%a')} {label_date(now)}",
            "trigger_id": trg["id"],
            "kind": trg["kind"],
            "kind_raw": trg["kind_raw"],
            "family": pb.family,
            "source": trg["source"],
            "urgency": trg["urgency"],
        },
        "directives": directives,
        "merchant": merchant,
        "category": category_section(b.category, now, b.digest_item),
        "trigger": {"payload": payload, "readable": pder},
        "derived": derived,
    }
    if b.customer is not None:
        sheet["customer"] = customer_section(b.customer, now)
    return _clean(sheet)


def fact_hash(sheet: dict, prompt_version: str, extra: str = "") -> str:
    """Cache key. 'today' is date-granular so precompose (at push time) and tick share it."""
    blob = json.dumps(sheet, sort_keys=True, ensure_ascii=False) + prompt_version + extra
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]


__all__ = ["build_fact_sheet", "fact_hash", "date_key", "parse_person", "customer_language",
           "merchant_language", "salutation", "owner_first_name", "first_sentence", "parse_number"]
