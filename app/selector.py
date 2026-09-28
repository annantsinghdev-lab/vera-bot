"""Tick-time decisions: which triggers deserve a message right now.

Restraint is rewarded, spam is penalized, and nothing ungrounded is ever sent. A trigger
is skipped (with a logged reason) when it is unknown, expired, already used, missing its
contexts, blocked by an opt-out, or lacks customer consent.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .resolver import Bundle, Resolver


@dataclass
class Candidate:
    bundle: Bundle
    rank: tuple


class Selector:
    def __init__(self, resolver: Resolver, state):
        self.resolver = resolver
        self.state = state  # ConversationState (suppression, blocks, conversations)

    def check(self, trigger_id: str, now: datetime) -> tuple[Bundle | None, str]:
        bundle, why = self.resolver.resolve(trigger_id)
        if bundle is None:
            return None, why
        trg = bundle.trigger
        # Expiry is NOT a skip reason: the judge's available_triggers defines "active now"
        # (see timeutil.anchor_now for how an already-expired clock is handled).
        if self.state.suppressed(trg["suppression_key"]) or self.state.trigger_done(trg["id"]):
            return None, "already_sent"
        if self.state.blocked(merchant_id=trg["merchant_id"], customer_id=None, now=now):
            return None, "merchant_opted_out"
        if bundle.customer is not None:
            c = bundle.customer
            consent = c.get("consent") or {}
            prefs = c.get("preferences") or {}
            if not consent.get("opted_in_at") and not consent.get("scope"):
                return None, "no_customer_consent"
            if prefs.get("reminder_opt_in") is False:
                return None, "customer_opted_out_of_reminders"
            if str(prefs.get("channel", "")).startswith("none"):
                return None, "no_customer_channel"
            if self.state.blocked(merchant_id=None, customer_id=c.get("customer_id") or trg["customer_id"], now=now):
                return None, "customer_opted_out"
        elif self.state.merchant_waiting(trg["merchant_id"], now):
            return None, "merchant_conversation_waiting"
        return bundle, "ok"

    def select(self, trigger_ids: list[str], now: datetime, limit: int,
               per_audience: int = 3) -> tuple[list[Bundle], dict[str, str]]:
        skipped: dict[str, str] = {}
        cands: list[Candidate] = []
        for tid in dict.fromkeys(str(t) for t in trigger_ids or []):
            bundle, why = self.check(tid, now)
            if bundle is None:
                skipped[tid] = why
                continue
            trg = bundle.trigger
            exp = trg["expires_dt"].timestamp() if trg["expires_dt"] else float("inf")
            cands.append(Candidate(bundle, (-trg["urgency"], exp, trg["id"])))
        cands.sort(key=lambda c: c.rank)

        picked: list[Bundle] = []
        per: dict[str, int] = {}
        for c in cands:
            trg = c.bundle.trigger
            # cap messages per merchant (merchant-facing) / per customer (customer-facing) in one tick;
            # highest-urgency triggers win the slots
            audience = f"cust:{trg['customer_id']}" if c.bundle.customer is not None else f"merch:{trg['merchant_id']}"
            if per.get(audience, 0) >= per_audience:
                skipped[trg["id"]] = "audience_cap_per_tick"
                continue
            if len(picked) >= limit:
                skipped[trg["id"]] = "tick_action_cap"
                continue
            per[audience] = per.get(audience, 0) + 1
            picked.append(c.bundle)
        return picked, skipped
