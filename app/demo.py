"""Browser demo: serves ui/index.html and an isolated copy of the bot per visitor.

The page calls /api/v1/*, which mirrors the judge API (/v1/*) but runs on a private in-memory
VeraService chosen by the X-Demo-Session header. Visitors therefore never see each other's
conversations and can't touch the state behind /v1/*.
"""

from __future__ import annotations

import json
import logging
import time
from collections import OrderedDict, deque
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from .config import ROOT, Settings
from .service import VeraService

log = logging.getLogger("vera.demo")

UI_FILE = ROOT / "ui" / "index.html"
DATA = ROOT / "magicpin-ai-challenge" / "dataset"
MAX_SESSIONS = 50          # least recently used session is dropped first
MAX_BODY_BYTES = 200_000
REPLIES_PER_MINUTE = 30    # across all visitors: replies can cost an LLM call


def load_samples(data: Path = DATA) -> list[dict]:
    """The seed dataset as /v1/context body fragments, in the order the bot needs them."""
    out: list[dict] = []
    for f in sorted((data / "categories").glob("*.json")):
        payload = json.loads(f.read_text(encoding="utf-8"))
        out.append({"scope": "category", "context_id": payload["slug"], "payload": payload})
    for scope, key, id_key in (("merchant", "merchants", "merchant_id"), ("customer", "customers", "customer_id"),
                               ("trigger", "triggers", "id")):
        path = data / f"{key}_seed.json"
        if path.exists():
            for item in json.loads(path.read_text(encoding="utf-8"))[key]:
                out.append({"scope": scope, "context_id": item[id_key], "payload": item})
    return out


def build_router(settings: Settings) -> APIRouter:
    router = APIRouter()
    demo_settings = replace(settings, db_path="", precompose=False)
    sessions: OrderedDict[str, VeraService] = OrderedDict()
    recent_replies: deque[float] = deque()
    samples = load_samples()

    def session(request: Request) -> VeraService:
        sid = (request.headers.get("x-demo-session") or "anonymous")[:64]
        if sid not in sessions:
            sessions[sid] = VeraService(demo_settings)
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
        sessions.move_to_end(sid)
        return sessions[sid]

    async def read_json(request: Request):
        raw = await request.body()
        try:
            return json.loads(raw) if len(raw) <= MAX_BODY_BYTES else None
        except ValueError:
            return None

    @router.get("/", include_in_schema=False)
    async def index():
        return FileResponse(UI_FILE, media_type="text/html", headers={"Cache-Control": "no-cache"})

    @router.get("/api/samples")
    async def get_samples():
        return samples

    @router.get("/api/v1/healthz")
    async def healthz(request: Request):
        return session(request).healthz()

    @router.get("/api/v1/metadata")
    async def metadata(request: Request):
        return session(request).metadata()

    @router.post("/api/v1/context")
    async def context(request: Request):
        status, resp = await session(request).handle_context(await read_json(request))
        return JSONResponse(resp, status_code=status)

    @router.post("/api/v1/tick")
    async def tick(request: Request):
        try:
            return await session(request).handle_tick(await read_json(request))
        except Exception:
            log.exception("demo tick failed")
            return JSONResponse({"error": "tick failed"}, status_code=500)

    @router.post("/api/v1/reply")
    async def reply(request: Request):
        now = time.monotonic()
        while recent_replies and now - recent_replies[0] > 60:
            recent_replies.popleft()
        if len(recent_replies) >= REPLIES_PER_MINUTE:
            return JSONResponse({"error": "The demo is busy. Try again in a minute."}, status_code=429)
        recent_replies.append(now)
        return await session(request).handle_reply(await read_json(request))

    @router.post("/api/v1/teardown")
    async def teardown(request: Request):
        return session(request).teardown()

    return router
