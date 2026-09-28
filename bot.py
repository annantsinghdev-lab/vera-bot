"""Submission entry point required by challenge-brief §7.1:

    compose(category, merchant, trigger, customer) -> {body, cta, send_as, suppression_key, rationale}

It runs the exact same pipeline as the HTTP bot (fact sheet -> LLM composer -> validator ->
template fallback). Deterministic for the same inputs (temperature 0 + input-hash cache,
and templates are pure functions).
"""

from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime, timezone

from app.composer import Composer
from app.config import load_settings
from app.facts import build_fact_sheet
from app.llm import LLMClient
from app.resolver import Bundle, find_digest_item, normalize_trigger
from app.timeutil import parse_iso

_settings = load_settings()
_composer = Composer(_settings, LLMClient(_settings))


def _now(trigger: dict, now: str | datetime | None) -> datetime:
    if isinstance(now, datetime):
        return now
    return (parse_iso(now) or parse_iso(os.environ.get("VERA_NOW"))
            or datetime.now(timezone.utc))


def compose(category: dict, merchant: dict, trigger: dict, customer: dict | None = None,
            now: str | datetime | None = None) -> dict:
    trg = normalize_trigger(str(trigger.get("id") or "trigger"), trigger)
    if customer is not None:
        trg["scope"] = "customer"
        trg["customer_id"] = trg["customer_id"] or customer.get("customer_id")
    trg["merchant_id"] = trg["merchant_id"] or merchant.get("merchant_id")
    bundle = Bundle(trg, merchant, category, customer, find_digest_item(category, trg))
    fs = build_fact_sheet(bundle, _now(trigger, now))
    result = asyncio.run(_composer.compose(fs, deadline=time.monotonic() + 25.0))
    return {
        "body": result["body"],
        "cta": result["cta"],
        "send_as": bundle.send_as,
        "suppression_key": trg["suppression_key"],
        "rationale": result["rationale"],
    }
