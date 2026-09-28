"""FastAPI adapter (production server).

Run:  uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 1
One worker only: all state lives in this process (SQLite is a mirror for restarts).
"""

from __future__ import annotations

import json
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .config import load_settings
from .service import VeraService

settings = load_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
service = VeraService(settings)
app = FastAPI(title="Vera message engine", version=settings.bot_version, docs_url=None, redoc_url=None)


async def _json(request: Request):
    try:
        return await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return None


@app.get("/v1/healthz")
async def healthz():
    return service.healthz()


@app.get("/v1/metadata")
async def metadata():
    return service.metadata()


@app.post("/v1/context")
async def context(request: Request):
    body = await _json(request)
    status, resp = await service.handle_context(body)
    return JSONResponse(resp, status_code=status)


@app.post("/v1/tick")
async def tick(request: Request):
    try:
        return await service.handle_tick(await _json(request))
    except Exception:
        logging.getLogger("vera").exception("tick failed")
        return {"actions": []}


@app.post("/v1/reply")
async def reply(request: Request):
    return await service.handle_reply(await _json(request))


@app.post("/v1/teardown")
async def teardown():
    return service.teardown()


@app.get("/")
async def root():
    return {"service": "vera", "status": "ok", "endpoints": ["/v1/healthz", "/v1/metadata", "/v1/context",
                                                              "/v1/tick", "/v1/reply", "/v1/teardown"]}


if settings.debug_endpoints:
    @app.get("/v1/debug")
    async def debug():
        return service.debug()
