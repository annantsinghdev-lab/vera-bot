"""The browser demo: page is served, sessions are isolated, replies are rate limited."""

from __future__ import annotations

import asyncio
import json
import unittest

try:
    from fastapi import FastAPI
except ImportError:
    FastAPI = None

from tests.helpers import NOW, settings

TRIGGER = "trg_001_research_digest_dentists"


async def _call(app, method: str, path: str, body=None, sid: str = "a"):
    """Minimal ASGI client, so the test needs no extra packages."""
    sent: list[dict] = []
    raw = json.dumps(body).encode() if body is not None else b""

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(msg):
        sent.append(msg)

    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "path": path,
               "raw_path": path.encode(), "query_string": b"", "root_path": "", "scheme": "http",
               "headers": [(b"x-demo-session", sid.encode()), (b"content-type", b"application/json")],
               "client": ("test", 1), "server": ("test", 80)}, receive, send)
    data = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return sent[0]["status"], data


@unittest.skipIf(FastAPI is None, "fastapi not installed")
class Demo(unittest.TestCase):
    def setUp(self):
        from app.demo import build_router
        self.app = FastAPI()
        self.app.include_router(build_router(settings()))

    def call(self, *args, **kw):
        status, data = asyncio.run(_call(self.app, *args, **kw))
        return status, data

    def load(self, sid: str):
        for s in json.loads(self.call("GET", "/api/samples")[1]):
            status, _ = self.call("POST", "/api/v1/context", {**s, "version": 1, "delivered_at": NOW}, sid=sid)
            self.assertEqual(status, 200)

    def test_page_is_served(self):
        status, data = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"btnQuick", data)

    def test_sessions_are_isolated(self):
        tick = {"now": NOW, "available_triggers": [TRIGGER]}
        for sid in ("a", "b"):  # the second visitor must get the same message, not a suppressed one
            self.load(sid)
            _, data = self.call("POST", "/api/v1/tick", tick, sid=sid)
            self.assertEqual(len(json.loads(data)["actions"]), 1)
        self.call("POST", "/api/v1/teardown", {}, sid="a")
        self.assertEqual(json.loads(self.call("GET", "/api/v1/healthz", sid="b")[1])["contexts_loaded"]["merchant"], 10)

    def test_replies_are_rate_limited(self):
        from app.demo import REPLIES_PER_MINUTE
        body = {"conversation_id": "x", "message": "hi", "turn_number": 2, "received_at": NOW}
        codes = [self.call("POST", "/api/v1/reply", body)[0] for _ in range(REPLIES_PER_MINUTE + 1)]
        self.assertEqual((codes[0], codes[-1]), (200, 429))


if __name__ == "__main__":
    unittest.main()
