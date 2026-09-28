"""Optional multi-turn entry point from challenge-brief §7.4:

    respond(state, merchant_message) -> {action, body?, cta?, wait_seconds?, rationale}

`state` is a dict with at least: conversation_id, merchant_id, and the contexts
(category, merchant, trigger, optional customer) plus prior turns. It spins up an in-memory
service, replays the opening message, then routes the new message through the same reply
engine the HTTP bot uses.
"""

from __future__ import annotations

import asyncio

from app.config import load_settings
from app.service import VeraService


async def _respond(state: dict, message: str) -> dict:
    settings = load_settings()
    settings.db_path = ""
    svc = VeraService(settings)
    for scope in ("category", "merchant", "customer", "trigger"):
        ctx = state.get(scope)
        if ctx:
            cid = {"category": ctx.get("slug"), "merchant": ctx.get("merchant_id"),
                   "customer": ctx.get("customer_id"), "trigger": ctx.get("id")}[scope]
            await svc.handle_context({"scope": scope, "context_id": cid, "version": 1, "payload": ctx})
    now = state.get("now", "2026-04-26T10:35:00Z")
    trg = state.get("trigger") or {}
    cid = state.get("conversation_id")
    if trg:
        out = await svc.handle_tick({"now": now, "available_triggers": [trg.get("id")]})
        if out["actions"]:
            cid = cid or out["actions"][0]["conversation_id"]
            if cid != out["actions"][0]["conversation_id"]:
                svc.state.convs[cid] = {**svc.state.convs.pop(out["actions"][0]["conversation_id"]), "id": cid}
    for n, turn in enumerate(state.get("turns", []), start=2):
        if turn.get("role") in ("merchant", "customer"):
            await svc.handle_reply({"conversation_id": cid, "from_role": turn["role"], "message": turn["text"],
                                    "received_at": now, "turn_number": n})
    return await svc.handle_reply({"conversation_id": cid, "merchant_id": state.get("merchant_id"),
                                   "customer_id": state.get("customer_id"),
                                   "from_role": state.get("from_role", "merchant"), "message": message,
                                   "received_at": now, "turn_number": len(state.get("turns", [])) + 2})


def respond(state: dict, merchant_message: str) -> dict:
    return asyncio.run(_respond(state, merchant_message))
