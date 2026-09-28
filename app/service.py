"""Framework-agnostic endpoint logic. FastAPI (main.py) and the stdlib server
(server_stdlib.py) are thin adapters over this class, and tests call it directly."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from datetime import datetime, timezone

from .composer import Composer
from .config import Settings, load_settings
from .facts import build_fact_sheet
from .llm import LLMClient
from .replies import ReplyEngine
from .resolver import Bundle, Resolver, infer_category_slug, normalize_trigger
from .selector import Selector
from .state import ConversationState
from .store import SCOPES, ContextStore, Persist
from .textutil import split_sentences
from .timeutil import anchor_now, parse_iso
from .validator import validate

log = logging.getLogger("vera.service")
PRECOMPOSE_FANOUT_CAP = 40


def _template_params(body: str, fs: dict) -> list[str]:
    d = fs.get("directives", {})
    cust = fs.get("customer") or {}
    addressee = d.get("salutation") or cust.get("addressee") or cust.get("name") or ""
    sents = split_sentences(body.replace("\n", " "))
    if len(sents) > 1:
        return [addressee, " ".join(sents[:-1]), sents[-1]]
    return [addressee, body, ""]


class VeraService:
    def __init__(self, settings: Settings | None = None):
        self.s = settings or load_settings()
        self.started = time.monotonic()
        self.persist = Persist(self.s.db_path)
        self.store = ContextStore(self.persist)
        self.resolver = Resolver(self.store)
        self.state = ConversationState(self.persist)
        self.llm = LLMClient(self.s)
        self.composer = Composer(self.s, self.llm)
        self.selector = Selector(self.resolver, self.state)
        self.replies = ReplyEngine(self.s, self.resolver, self.composer, self.state)
        self.clock: datetime | None = None
        self.events: deque = deque(maxlen=300)  # recent decisions, for /v1/debug
        self.store.on_change(self._on_context_change)

    # ------------------------------------------------------------------ simple endpoints
    def healthz(self) -> dict:
        return {"status": "ok", "uptime_seconds": int(time.monotonic() - self.started),
                "contexts_loaded": self.store.counts()}

    def metadata(self) -> dict:
        return {
            "team_name": self.s.team_name,
            "team_members": self.s.team_members,
            "model": self.s.model_label,
            "approach": self.s.approach,
            "contact_email": self.s.contact_email,
            "version": self.s.bot_version,
            "submitted_at": self.s.submitted_at,
        }

    def teardown(self) -> dict:
        for task in list(self.composer.inflight.values()):
            task.cancel()
        self.composer.inflight.clear()
        self.composer.cache.clear()
        self.store.wipe()
        self.state.wipe()
        self.persist.wipe()
        self.clock = None
        return {"status": "wiped"}

    def debug(self) -> dict:
        return {"composer": self.composer.stats, "llm": self.llm.stats, "llm_enabled": self.llm.enabled,
                "conversations": len(self.state.convs), "clock": self.clock.isoformat() if self.clock else None,
                "recent_events": list(self.events)[-60:]}

    # ------------------------------------------------------------------ /v1/context
    async def handle_context(self, body) -> tuple[int, dict]:
        if not isinstance(body, dict):
            return 400, {"accepted": False, "reason": "invalid_body", "details": "expected a JSON object"}
        scope = str(body.get("scope") or "").strip().lower()
        if scope not in SCOPES:
            return 400, {"accepted": False, "reason": "invalid_scope", "details": f"scope must be one of {list(SCOPES)}"}
        cid = body.get("context_id")
        if not cid or not isinstance(cid, (str, int)):
            return 400, {"accepted": False, "reason": "missing_context_id", "details": "context_id is required"}
        try:
            version = int(body.get("version"))
        except (TypeError, ValueError):
            return 400, {"accepted": False, "reason": "invalid_version", "details": "version must be an integer"}
        payload = body.get("payload")
        if not isinstance(payload, dict):
            return 400, {"accepted": False, "reason": "invalid_payload", "details": "payload must be an object"}
        delivered = parse_iso(body.get("delivered_at"))
        if delivered and (self.clock is None or delivered > self.clock):
            self.clock = delivered
        return self.store.put(scope, str(cid), version, payload, body.get("delivered_at"))

    def _on_context_change(self, scope: str, cid: str) -> None:
        """Precompose: start LLM work for pending triggers affected by this change."""
        if not (self.s.precompose and self.llm.enabled and self.clock):
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        affected: list[str] = []
        for tid, raw in self.store.items("trigger"):
            trg = normalize_trigger(tid, raw)
            hit = (scope == "trigger" and tid == cid) or (scope == "merchant" and trg["merchant_id"] == cid) or \
                  (scope == "customer" and trg["customer_id"] == cid)
            if scope == "category" and not hit:
                m = self.store.get("merchant", trg["merchant_id"])
                hit = bool(m) and infer_category_slug(m, trg) == cid
            if hit:
                affected.append(tid)
            if len(affected) >= PRECOMPOSE_FANOUT_CAP:
                break
        for tid in affected:
            bundle, _why = self.selector.check(tid, self.clock)
            if bundle is not None:
                self.composer.prefetch(build_fact_sheet(bundle, anchor_now(self.clock, bundle.trigger["expires_dt"])))

    # ------------------------------------------------------------------ /v1/tick
    async def handle_tick(self, body) -> dict:
        body = body if isinstance(body, dict) else {}
        now = parse_iso(body.get("now")) or self.clock or datetime.now(timezone.utc)
        self.clock = now
        deadline = time.monotonic() + self.s.tick_budget_s
        ids = body.get("available_triggers")
        ids = [str(i) for i in ids] if isinstance(ids, list) else []
        picked, skipped = self.selector.select(ids, now, self.s.max_actions_per_tick, self.s.max_per_audience_per_tick)
        sheets = [build_fact_sheet(b, anchor_now(now, b.trigger["expires_dt"])) for b in picked]
        comps = await asyncio.gather(*(self.composer.compose(fs, deadline) for fs in sheets), return_exceptions=True)

        actions = []
        for bundle, fs, comp in zip(picked, sheets, comps):
            if isinstance(comp, BaseException):
                log.error("compose failed for %s: %r", bundle.trigger["id"], comp)
                comp = self.composer.template(fs)
            hard, _ = validate(comp["body"], fs)
            if hard and comp.get("source", "").startswith("llm"):
                comp = self.composer.template(fs)
                hard, _ = validate(comp["body"], fs)
            if hard:  # never send something ungrounded — restraint beats fabrication
                skipped[bundle.trigger["id"]] = f"validation_failed: {hard}"
                continue
            actions.append(self._commit_action(bundle, fs, comp, now))
        if skipped:
            self.events.append({"event": "tick_skips", "now": now.isoformat(), "skipped": skipped})
        return {"actions": actions}

    def _commit_action(self, bundle: Bundle, fs: dict, comp: dict, now: datetime) -> dict:
        trg = bundle.trigger
        send_as = bundle.send_as
        cid = self.state.new_conversation_id(bundle)
        prefix = "vera" if send_as == "vera" else "merchant"
        action = {
            "conversation_id": cid,
            "merchant_id": trg["merchant_id"],
            "customer_id": trg["customer_id"] if bundle.customer is not None else None,
            "send_as": send_as,
            "trigger_id": trg["id"],
            "template_name": f"{prefix}_{trg['kind']}_v1",
            "template_params": _template_params(comp["body"], fs),
            "body": comp["body"],
            "cta": comp["cta"],
            "suppression_key": trg["suppression_key"],
            "rationale": comp["rationale"],
        }
        self.state.create(cid, merchant_id=trg["merchant_id"], customer_id=action["customer_id"],
                          trigger_id=trg["id"], kind=trg["kind"], send_as=send_as, now=now, body=comp["body"],
                          next_step=comp.get("next_step"), slot_labels=(fs.get("derived") or {}).get("slot_labels"))
        self.state.mark_sent(bundle)
        self.events.append({"event": "send", "conversation_id": cid, "trigger": trg["id"], "source": comp.get("source"),
                            "model": comp.get("model")})
        return action

    # ------------------------------------------------------------------ /v1/reply
    async def handle_reply(self, body) -> dict:
        body = body if isinstance(body, dict) else {}
        now = parse_iso(body.get("received_at")) or self.clock or datetime.now(timezone.utc)
        if self.clock is None or now > self.clock:
            self.clock = now
        deadline = time.monotonic() + self.s.reply_budget_s
        try:
            result = await self.replies.handle(body, now, deadline)
        except Exception:
            log.exception("reply handling failed")
            result = {"action": "wait", "wait_seconds": 3600,
                      "rationale": "Internal hiccup; backing off briefly instead of sending something wrong."}
        self.events.append({"event": "reply", "conversation_id": body.get("conversation_id"),
                            "action": result.get("action")})
        return result
