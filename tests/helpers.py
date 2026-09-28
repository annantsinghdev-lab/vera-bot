"""Shared test helpers: an in-process service loaded with the seed dataset."""

from __future__ import annotations

import asyncio
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.service import VeraService  # noqa: E402
from scripts.load_dataset import iter_contexts  # noqa: E402

DATA = ROOT / "magicpin-ai-challenge" / "dataset"
NOW = "2026-04-26T10:35:00Z"


def settings(**overrides) -> Settings:
    s = Settings(db_path="", llm_disabled=True, team_name="Test Team")
    for k, v in overrides.items():
        setattr(s, k, v)
    return s


def seeds(scope: str) -> list[dict]:
    return [p for sc, _cid, p in iter_contexts(DATA, include_triggers=True) if sc == scope]


def seed_trigger(trigger_id: str) -> dict:
    return copy.deepcopy(next(t for t in seeds("trigger") if t["id"] == trigger_id))


async def loaded_service(with_triggers: bool = True, **overrides) -> VeraService:
    svc = VeraService(settings(**overrides))
    for scope, cid, payload in iter_contexts(DATA, include_triggers=with_triggers):
        status, _ = await svc.handle_context({"scope": scope, "context_id": cid, "version": 1,
                                              "payload": copy.deepcopy(payload), "delivered_at": NOW})
        assert status == 200, (scope, cid)
    return svc


async def tick(svc: VeraService, *trigger_ids: str, now: str = NOW) -> dict:
    return await svc.handle_tick({"now": now, "available_triggers": list(trigger_ids)})


async def reply(svc: VeraService, action: dict, message: str, turn: int = 2, role: str | None = None) -> dict:
    return await svc.handle_reply({
        "conversation_id": action["conversation_id"], "merchant_id": action["merchant_id"],
        "customer_id": action.get("customer_id"),
        "from_role": role or ("customer" if action.get("send_as") == "merchant_on_behalf" else "merchant"),
        "message": message, "received_at": NOW, "turn_number": turn,
    })


def run(coro):
    return asyncio.run(coro)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
