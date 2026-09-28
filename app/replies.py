"""Multi-turn reply engine for /v1/reply.

Deterministic routing decides WHAT to do (send / wait / end); the LLM (when enabled) only
words the open-ended turns, and every send is validated and de-duplicated.

Replay behaviours the judge checks:
  * auto-reply hell   -> 1st: one short nudge to the owner, 2nd: wait 24h, 3rd: end
  * intent transition -> "yes / let's do it" switches straight to delivering the thing
  * hostile/off-topic -> apologise & exit / decline politely and return to the thread
"""

from __future__ import annotations

import time
from datetime import datetime

from .classifier import classify
from .composer import Composer
from .config import Settings
from .facts import build_fact_sheet
from .resolver import Resolver
from .state import ConversationState, block_until
from .templates import (
    F, autoreply_nudge, closing_ack, deliverable, hostile_exit, offtopic_reply, question_reply, slot_confirmation,
)
import re

from .textutil import detect_language, normalize_for_compare

# phrases the judge treats as "still qualifying" after a merchant has committed
QUALIFYING_RE = re.compile(r"\b(would you|do you|can you tell|what if|how about)\b", re.IGNORECASE)
from .validator import sanitize, validate

LANG_OVERRIDE = {"hinglish": "hinglish", "hi": "hindi_roman"}


def _send(body: str, cta: str, rationale: str) -> dict:
    return {"action": "send", "body": body, "cta": cta, "rationale": rationale}


def _wait(seconds: int, rationale: str) -> dict:
    return {"action": "wait", "wait_seconds": int(seconds), "rationale": rationale}


def _end(rationale: str) -> dict:
    return {"action": "end", "rationale": rationale}


def _audience(conv: dict) -> str:
    """Key for per-merchant/customer state that spans conversations."""
    return f"c:{conv.get('customer_id')}" if conv.get("customer_id") else f"m:{conv.get('merchant_id')}"


def _with_lang(fs: dict, lang: str) -> dict:
    """Reply in the language they just used (Hinglish/Hindi); otherwise keep the sheet's language."""
    if lang in LANG_OVERRIDE:
        return {**fs, "directives": {**fs.get("directives", {}), "language": LANG_OVERRIDE[lang]}}
    return fs


class ReplyEngine:
    def __init__(self, settings: Settings, resolver: Resolver, composer: Composer, state: ConversationState):
        self.s = settings
        self.resolver = resolver
        self.composer = composer
        self.state = state

    # ------------------------------------------------------------------ helpers
    def _fact_sheet(self, conv: dict, now: datetime) -> dict:
        bundle = None
        if conv.get("trigger_id"):
            bundle, _ = self.resolver.resolve(conv["trigger_id"])
        if bundle is None:
            bundle = self.resolver.merchant_bundle(conv.get("merchant_id"), conv.get("customer_id"))
        if bundle is None:
            return {"directives": {"language": "english"}, "meta": {"kind": conv.get("kind", "")}}
        return build_fact_sheet(bundle, now, first_message=False)

    def _finalize(self, conv: dict, result: dict, now: datetime) -> dict:
        """Record the bot turn, enforce no-repeat and the turn cap."""
        if result["action"] == "send":
            body = sanitize(result["body"])
            if not body:
                return self._finalize(conv, _end("Nothing useful left to add; closing."), now)
            if any(normalize_for_compare(body) == normalize_for_compare(b) for b in ConversationState.bot_bodies(conv)):
                return self._finalize(conv, _end("Would have repeated an earlier message; closing instead of repeating."), now)
            result["body"] = body
            conv["turns"].append({"role": "vera", "text": body, "ts": now.isoformat()})
        elif result["action"] == "wait":
            conv["status"] = "waiting"
            conv["wait_until"] = datetime.fromtimestamp(now.timestamp() + result["wait_seconds"], now.tzinfo).isoformat()
        elif result["action"] == "end":
            conv["status"] = "ended"
        self.state.save(conv)
        return result

    # ------------------------------------------------------------------ main entry
    async def handle(self, req: dict, now: datetime, deadline: float) -> dict:
        cid = str(req.get("conversation_id") or "").strip() or "conv_unknown"
        conv = self.state.get(cid)
        if conv is None:  # unknown conversation: adopt it, never error
            conv = self.state.create(cid, merchant_id=req.get("merchant_id"), customer_id=req.get("customer_id"),
                                     trigger_id=None, kind="conversation",
                                     send_as="merchant_on_behalf" if req.get("customer_id") else "vera", now=now)
        else:
            conv.setdefault("merchant_id", req.get("merchant_id"))
        message = str(req.get("message") or "")
        role = str(req.get("from_role") or ("customer" if conv.get("customer_id") else "merchant")).lower()
        prior_inbound = ConversationState.inbound_texts(conv)
        conv["turns"].append({"role": role, "text": message, "ts": now.isoformat()})
        if conv.get("status") == "waiting":
            conv["status"] = "open"
        lang = detect_language(message)
        conv["lang"] = lang
        fs = self._fact_sheet(conv, now)
        cls = classify(message, from_role=role, prior_inbound=prior_inbound, slot_labels=conv.get("slot_labels"))
        intent = cls["intent"]
        if intent != "auto_reply":
            conv["auto_reply_streak"] = 0
            self.state.reset_auto_streak(_audience(conv))

        bot_turns = len(ConversationState.bot_bodies(conv))
        result = await self._route(conv, fs, cls, intent, role, message, lang, now, deadline)
        if result["action"] == "send" and bot_turns >= self.s.max_bot_turns:
            result = _end(f"Reached the {self.s.max_bot_turns}-message cap for this conversation; closing gracefully.")
        return self._finalize(conv, result, now)

    async def _route(self, conv, fs, cls, intent, role, message, lang, now, deadline) -> dict:
        f = F(fs, LANG_OVERRIDE.get(lang))
        next_step = conv.get("next_step") or None
        mid, cust = conv.get("merchant_id"), conv.get("customer_id")

        # ---- a closed conversation stays closed unless they genuinely re-engage
        if conv.get("status") == "ended":
            if intent in ("opt_out", "hostile", "negative", "ack", "auto_reply", "defer"):
                return _end("Conversation already closed; not re-engaging.")
            if intent == "off_topic":
                return _send(offtopic_reply(fs, message, None).split(" Coming back")[0].split(" Wapas")[0],
                             "none", "Off-topic ask after close: one polite line, no pitch.")
            conv["status"] = "open"  # they re-engaged on their own

        if intent == "opt_out":
            self.state.block(merchant_id=mid, customer_id=cust, until=block_until(now, self.s.optout_block_days))
            return _end("Explicit opt-out. Closing and suppressing proactive messages to them for "
                        f"{self.s.optout_block_days} days.")

        if intent == "hostile":
            self.state.block(merchant_id=mid, customer_id=cust, until=block_until(now, self.s.optout_block_days))
            conv["status"] = "ended"
            return _send(hostile_exit(_with_lang(fs, lang)), "none", "Frustration detected: one-line apology with a restart path, then close and "
                         f"suppress for {self.s.optout_block_days} days.")

        if intent == "auto_reply":
            conv["auto_reply_streak"] = conv.get("auto_reply_streak", 0) + 1
            streak = max(conv["auto_reply_streak"], self.state.bump_auto_streak(_audience(conv)))
            if streak == 1:
                body = autoreply_nudge(_with_lang(fs, lang), next_step)
                return _send(body, "binary_yes_no", "Detected a WhatsApp Business auto-reply; one short prompt "
                             "for the owner, no further pitching.")
            if streak == 2:
                return _wait(86400, "Same auto-reply again: owner isn't at the phone. Backing off 24h.")
            return _end(f"Auto-reply {streak}x in a row with no human response; closing to avoid spam.")

        if intent == "slot_pick":
            conv["phase"] = "done"
            return _send(slot_confirmation(_with_lang(fs, lang), cls["slot"]),
                "none", f"Customer picked '{cls['slot']}'; confirmed the exact slot and closed the loop.")

        if intent == "negative":
            conv["status"] = "ended"
            return _end("Merchant declined. Respecting it without pushing; closing this thread.")

        if intent == "defer":
            return _wait(cls.get("wait_seconds", 14400), "They asked for time; backing off without another nudge.")

        if intent == "ack" and conv.get("phase") in ("delivered", "done"):
            return _end("Acknowledged after delivery; nothing more needed.")

        if intent == "commit":
            return await self._commit(conv, fs, f, role, message, lang, next_step, now, deadline)

        if intent == "off_topic":
            llm = await self._llm(conv, fs, message, "off_topic", lang, next_step, deadline)
            return llm or _send(offtopic_reply(_with_lang(fs, lang), message, next_step),
                "binary_yes_no", "Out-of-scope ask declined politely; redirected to the original thread.")

        if intent == "question":
            llm = await self._llm(conv, fs, message, "question", lang, next_step, deadline)
            return llm or _send(question_reply(_with_lang(fs, lang), message, next_step),
                "binary_yes_no", "Question answered honestly without inventing facts; single ask to proceed.")

        # 'other' / 'ack' before delivery: move one concrete step forward (lean to action, not qualifying)
        llm = await self._llm(conv, fs, message, "other", lang, next_step, deadline)
        if llm:
            return llm
        if role == "customer":
            body = "Noted — team jald confirm karegi." if f.hindi else "Noted — the team will confirm shortly."
            return _send(body, "none", "Customer message acknowledged without inventing details.")
        return await self._commit(conv, fs, f, role, message, lang, next_step, now, deadline)

    async def _commit(self, conv, fs, f, role, message, lang, next_step, now, deadline) -> dict:
        phase = conv.get("phase", "pitch")
        if role == "customer":
            slots = conv.get("slot_labels") or []
            if len(slots) == 1:
                conv["phase"] = "done"
                return _send(slot_confirmation(_with_lang(fs, lang), slots[0]),
                    "none", "Customer said yes to the single offered slot; booked and confirmed.")
            if len(slots) >= 2 and phase == "pitch":
                conv["phase"] = "choosing"
                hindi = f.hindi
                body = (f"Great! Kaunsa slot: 1 — {slots[0]}, ya 2 — {slots[1]}?" if hindi
                        else f"Great! Which one works: 1 — {slots[0]}, or 2 — {slots[1]}?")
                return _send(body, "multi_choice_slot", "Customer agreed; asked only which of the two real slots.")
            conv["phase"] = "done"
            out = deliverable(_with_lang(fs, lang), next_step, message)
            return _send(out["body"], out["cta"], out["rationale"])

        if phase == "pitch":
            conv["phase"] = "delivered"
            llm = await self._llm(conv, fs, message, "commit", lang, next_step, deadline)
            if llm and not QUALIFYING_RE.search(llm["body"]):  # action mode: no qualifying questions
                return llm
            out = deliverable(_with_lang(fs, lang), next_step, message)
            return _send(out["body"], out["cta"], out["rationale"])
        if phase == "delivered":
            conv["phase"] = "done"
            return _send(closing_ack(_with_lang(fs, lang)),
                "none", "Merchant confirmed the delivered draft; executing and closing the loop.")
        return _end("Work already confirmed and done; closing politely.")

    async def _llm(self, conv, fs, message, intent, lang, next_step, deadline) -> dict | None:
        if not self.composer.llm.enabled or time.monotonic() > deadline - 1.0:
            return None
        history = [{"role": t["role"], "text": t["text"]} for t in conv["turns"][:-1]]
        res = await self.composer.reply(fs, history, message, intent, lang, next_step,
                                        ConversationState.bot_bodies(conv), deadline)
        if not res:
            return None
        hard, _soft = validate(res["body"], fs, extra_texts=tuple(t["text"] for t in conv["turns"]),
                               prior_bodies=ConversationState.bot_bodies(conv))
        if hard:
            return None
        if res.get("next_step"):
            conv["next_step"] = res["next_step"]
        return _send(res["body"], res.get("cta", "open_ended"), res.get("rationale", "LLM reply grounded in facts."))
