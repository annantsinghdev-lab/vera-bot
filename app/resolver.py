"""Joins a trigger to its merchant, category and (optional) customer, tolerating the
schema variations seen across the briefs, seeds and API examples."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .playbooks import canonical_kind
from .store import ContextStore
from .timeutil import parse_iso

CATEGORY_HINTS = {
    "dentist": "dentists", "dental": "dentists",
    "salon": "salons", "spa": "salons",
    "restaurant": "restaurants", "cafe": "restaurants",
    "gym": "gyms", "fitness": "gyms", "yoga": "gyms",
    "pharmacy": "pharmacies", "pharm": "pharmacies", "medico": "pharmacies", "chemist": "pharmacies",
}
DIGEST_REF_KEYS = ("top_item_id", "digest_item_id", "alert_id", "item_id", "digest_id", "research_item_id")
DIGEST_EMBED_KEYS = ("top_item", "digest_item", "item", "alert")
KIND_TO_DIGEST_KINDS = {
    "research_digest": ("research",),
    "regulation_change": ("compliance", "regulation"),
    "cde_opportunity": ("cde",),
    "supply_alert": ("alert", "supply"),
    "category_trend": ("trend",),
}


@dataclass
class Bundle:
    trigger: dict            # normalized trigger
    merchant: dict
    category: dict
    customer: dict | None
    digest_item: dict | None

    @property
    def send_as(self) -> str:
        return "merchant_on_behalf" if self.customer is not None else "vera"


def normalize_trigger(context_id: str, raw: dict) -> dict:
    """Uniform trigger dict regardless of where merchant/customer ids were placed."""
    raw = raw or {}
    payload = raw.get("payload") if isinstance(raw.get("payload"), dict) else {}
    merchant_id = raw.get("merchant_id") or payload.get("merchant_id")
    customer_id = raw.get("customer_id") or payload.get("customer_id")
    scope = (raw.get("scope") or ("customer" if customer_id else "merchant")).lower()
    if scope not in ("merchant", "customer"):
        scope = "customer" if customer_id else "merchant"
    kind_raw = raw.get("kind") or payload.get("kind") or "unknown"
    try:
        urgency = int(raw.get("urgency", 2))
    except (TypeError, ValueError):
        urgency = 2
    trg_id = raw.get("id") or context_id
    return {
        "id": trg_id,
        "context_id": context_id,
        "scope": scope,
        "kind_raw": kind_raw,
        "kind": canonical_kind(kind_raw, scope),
        "source": raw.get("source") or "internal",
        "merchant_id": merchant_id,
        "customer_id": customer_id,
        "payload": payload,
        "urgency": max(1, min(5, urgency)),
        "suppression_key": raw.get("suppression_key") or f"{kind_raw}:{merchant_id}:{customer_id or '-'}:{trg_id}",
        "expires_at": raw.get("expires_at"),
        "expires_dt": parse_iso(raw.get("expires_at")),
    }


def infer_category_slug(merchant: dict, trigger: dict | None = None) -> str | None:
    slug = merchant.get("category_slug") or merchant.get("category")
    if slug:
        return str(slug)
    if trigger and trigger.get("payload", {}).get("category"):
        return str(trigger["payload"]["category"])
    mid = str(merchant.get("merchant_id", "")).lower()
    for hint, cat in CATEGORY_HINTS.items():
        if hint in mid:
            return cat
    return None


def find_digest_item(category: dict, trigger: dict) -> dict | None:
    payload = trigger.get("payload") or {}
    for key in DIGEST_EMBED_KEYS:  # embedded object (challenge-brief §4.3 example)
        if isinstance(payload.get(key), dict):
            return payload[key]
    digest = category.get("digest") or []
    for key in DIGEST_REF_KEYS:
        ref = payload.get(key)
        if ref:
            for item in digest:
                if item.get("id") == ref:
                    return item
    # No explicit reference: pick the latest item of the matching digest kind.
    wanted = KIND_TO_DIGEST_KINDS.get(trigger.get("kind", ""))
    if wanted:
        matches = [d for d in digest if str(d.get("kind", "")).lower() in wanted]
        if matches:
            return matches[-1]
        if trigger.get("kind") == "research_digest" and digest:
            # category has no 'research' item this week: use the most knowledge-like one
            rank = {"tech": 0, "trend": 1, "compliance": 2, "seasonal": 3}
            return sorted(digest, key=lambda d: rank.get(str(d.get("kind", "")).lower(), 9))[0]
    # Kind-specific soft match for merchant-facing triggers (e.g. IPL trigger -> IPL digest item).
    # Customer-facing messages never get a merchant-trade digest item attached.
    if trigger.get("scope") == "customer":
        return None
    return related_digest_item(category, trigger)


def related_digest_item(category: dict, trigger: dict) -> dict | None:
    """Best-effort relevance match between trigger words and digest titles (for judgment calls)."""
    kind = trigger.get("kind", "")
    words = set(re.findall(r"[a-z]{3,}", kind.lower()))
    payload = trigger.get("payload") or {}
    for v in payload.values():
        if isinstance(v, str):
            words |= set(re.findall(r"[a-z]{3,}", v.lower()))
    words -= {"the", "and", "for", "today", "match", "due", "upcoming"}
    if "ipl" in kind:
        words |= {"ipl"}
    best, best_score = None, 0
    for item in category.get("digest") or []:
        text = f"{item.get('title', '')} {item.get('id', '')}".lower()
        score = sum(1 for w in words if w in text)
        if score > best_score:
            best, best_score = item, score
    return best if best_score >= 1 else None


class Resolver:
    def __init__(self, store: ContextStore):
        self.store = store

    def trigger(self, trigger_id: str) -> dict | None:
        raw = self.store.get("trigger", trigger_id)
        return normalize_trigger(trigger_id, raw) if raw is not None else None

    def category_for(self, merchant: dict, trigger: dict | None = None) -> dict | None:
        slug = infer_category_slug(merchant, trigger)
        if not slug:
            return None
        cat = self.store.get("category", slug)
        if cat is None:  # tolerate singular/plural mismatches ("dentist" vs "dentists")
            for alt in (slug + "s", slug.rstrip("s"), CATEGORY_HINTS.get(slug.rstrip("s"), "")):
                if alt and self.store.get("category", alt) is not None:
                    return self.store.get("category", alt)
        return cat

    def resolve(self, trigger_id: str) -> tuple[Bundle | None, str]:
        trg = self.trigger(trigger_id)
        if trg is None:
            return None, "trigger_unknown"
        return self.resolve_trigger(trg)

    def resolve_trigger(self, trg: dict) -> tuple[Bundle | None, str]:
        merchant = self.store.get("merchant", trg["merchant_id"])
        if merchant is None:
            return None, "merchant_context_missing"
        category = self.category_for(merchant, trg)
        if category is None:
            return None, "category_context_missing"
        customer = None
        if trg["scope"] == "customer":
            customer = self.store.get("customer", trg["customer_id"])
            if customer is None:
                return None, "customer_context_missing"
            cust_mid = customer.get("merchant_id")
            if cust_mid and trg["merchant_id"] and cust_mid != trg["merchant_id"]:
                return None, "customer_merchant_mismatch"
        return Bundle(trg, merchant, category, customer, find_digest_item(category, trg)), "ok"

    def merchant_bundle(self, merchant_id: str | None, customer_id: str | None = None) -> Bundle | None:
        """Bundle for a conversation with no (or an expired) trigger — used by the reply engine."""
        merchant = self.store.get("merchant", merchant_id)
        if merchant is None:
            return None
        category = self.category_for(merchant) or {}
        customer = self.store.get("customer", customer_id) if customer_id else None
        trg = normalize_trigger("adhoc", {"kind": "conversation", "merchant_id": merchant_id,
                                          "customer_id": customer_id,
                                          "scope": "customer" if customer else "merchant"})
        return Bundle(trg, merchant, category, customer, None)
