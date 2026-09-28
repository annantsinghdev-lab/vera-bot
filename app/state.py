"""Conversation + suppression state, mirrored to SQLite so a restart loses nothing."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

from .resolver import Bundle
from .store import Persist
from .timeutil import parse_iso


def _short(identifier: str | None, parts: int = 3) -> str:
    return "_".join(str(identifier or "x").split("_")[:parts])


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text or "").strip("_")[:24]


class ConversationState:
    def __init__(self, persist: Persist):
        self.persist = persist
        self.convs: dict[str, dict] = persist.load("conv")
        self.suppression: set[str] = set(persist.load("supp").keys())
        self.done_triggers: set[str] = set(persist.load("trgdone").keys())
        self.blocks: dict[str, str] = persist.load("block")  # 'm:<id>' / 'c:<id>' -> until ISO
        # consecutive auto-replies per merchant/customer across conversations (the judge simulator
        # replays auto-replies on a fresh conversation_id each turn)
        self.auto_streaks: dict[str, int] = persist.load("autostreak")

    def bump_auto_streak(self, who: str) -> int:
        self.auto_streaks[who] = self.auto_streaks.get(who, 0) + 1
        self.persist.put("autostreak", who, self.auto_streaks[who])
        return self.auto_streaks[who]

    def reset_auto_streak(self, who: str) -> None:
        if self.auto_streaks.pop(who, None) is not None:
            self.persist.delete("autostreak", who)

    def wipe(self) -> None:
        self.auto_streaks.clear()
        self.convs.clear()
        self.suppression.clear()
        self.done_triggers.clear()
        self.blocks.clear()

    # ---------------------------------------------------------------- suppression & blocks
    def suppressed(self, key: str) -> bool:
        return key in self.suppression

    def trigger_done(self, trigger_id: str) -> bool:
        return trigger_id in self.done_triggers

    def mark_sent(self, bundle: Bundle) -> None:
        trg = bundle.trigger
        self.suppression.add(trg["suppression_key"])
        self.done_triggers.add(trg["id"])
        self.persist.put("supp", trg["suppression_key"], 1)
        self.persist.put("trgdone", trg["id"], 1)

    def block(self, *, merchant_id: str | None, customer_id: str | None, until: datetime) -> None:
        key = f"c:{customer_id}" if customer_id else f"m:{merchant_id}"
        self.blocks[key] = until.isoformat()
        self.persist.put("block", key, self.blocks[key])

    def blocked(self, *, merchant_id: str | None, customer_id: str | None, now: datetime) -> bool:
        key = f"c:{customer_id}" if customer_id else f"m:{merchant_id}"
        until = parse_iso(self.blocks.get(key))
        return bool(until and until > now)

    def merchant_waiting(self, merchant_id: str, now: datetime) -> bool:
        """A merchant-facing conversation that asked us to back off blocks new proactive sends."""
        for c in self.convs.values():
            if c.get("merchant_id") == merchant_id and not c.get("customer_id") and c.get("status") == "waiting":
                until = parse_iso(c.get("wait_until"))
                if until and until > now:
                    return True
        return False

    # ---------------------------------------------------------------- conversations
    def new_conversation_id(self, bundle: Bundle) -> str:
        trg = bundle.trigger
        who = _short(trg["customer_id"]) if bundle.customer is not None else _short(trg["merchant_id"])
        tail = _slug(str(trg["suppression_key"]).split(":")[-1]) or _slug(trg["id"])
        base = f"conv_{who}_{_slug(trg['kind'])}_{tail}".lower()
        cid, n = base, 2
        while cid in self.convs:
            cid, n = f"{base}_{n}", n + 1
        return cid

    def create(self, cid: str, *, merchant_id, customer_id, trigger_id, kind, send_as, now: datetime,
               body: str | None = None, next_step: str | None = None, slot_labels=None) -> dict:
        conv = {
            "id": cid, "merchant_id": merchant_id, "customer_id": customer_id, "trigger_id": trigger_id,
            "kind": kind, "send_as": send_as, "status": "open", "phase": "pitch", "wait_until": None,
            "turns": [], "auto_reply_streak": 0, "next_step": next_step or "", "slot_labels": slot_labels or [],
            "lang": None, "created_at": now.isoformat(),
        }
        if body:
            conv["turns"].append({"role": "vera", "text": body, "ts": now.isoformat()})
        self.convs[cid] = conv
        self.save(conv)
        return conv

    def get(self, cid: str) -> dict | None:
        return self.convs.get(cid)

    def save(self, conv: dict) -> None:
        self.persist.put("conv", conv["id"], conv)

    @staticmethod
    def bot_bodies(conv: dict) -> tuple[str, ...]:
        return tuple(t["text"] for t in conv.get("turns", []) if t.get("role") == "vera")

    @staticmethod
    def inbound_texts(conv: dict) -> list[str]:
        return [t["text"] for t in conv.get("turns", []) if t.get("role") != "vera"]


def block_until(now: datetime, days: int) -> datetime:
    return now + timedelta(days=days)
