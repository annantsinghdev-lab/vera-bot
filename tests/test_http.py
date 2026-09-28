"""HTTP end-to-end over the zero-dependency server (same code path the judge hits)."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from tests.helpers import NOW, seeds, settings
from app.server_stdlib import make_server
from app.service import VeraService


def call(base: str, method: str, path: str, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class HTTPEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.svc = make_server("127.0.0.1", 0, VeraService(settings()))
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_full_flow(self):
        b = self.base
        self.assertEqual(call(b, "GET", "/v1/healthz")[0], 200)
        status, meta = call(b, "GET", "/v1/metadata")
        self.assertEqual(status, 200)
        self.assertEqual(meta["team_name"], "Test Team")
        for scope, items, key in (("category", seeds("category"), "slug"), ("merchant", seeds("merchant"), "merchant_id"),
                                  ("customer", seeds("customer"), "customer_id"), ("trigger", seeds("trigger"), "id")):
            for p in items:
                st, _ = call(b, "POST", "/v1/context", {"scope": scope, "context_id": p[key], "version": 1,
                                                          "payload": p, "delivered_at": NOW})
                self.assertEqual(st, 200)
        st, dup = call(b, "POST", "/v1/context", {"scope": "category", "context_id": "dentists", "version": 1,
                                                   "payload": seeds("category")[0]})
        self.assertEqual((st, dup["reason"]), (409, "stale_version"))
        self.assertEqual(call(b, "GET", "/v1/healthz")[1]["contexts_loaded"],
                         {"category": 5, "merchant": 10, "customer": 15, "trigger": 25})
        st, out = call(b, "POST", "/v1/tick", {"now": NOW, "available_triggers": ["trg_001_research_digest_dentists"]})
        self.assertEqual(st, 200)
        a = out["actions"][0]
        st, r = call(b, "POST", "/v1/reply", {"conversation_id": a["conversation_id"], "merchant_id": a["merchant_id"],
                                               "from_role": "merchant", "message": "Yes please",
                                               "received_at": NOW, "turn_number": 2})
        self.assertEqual((st, r["action"]), (200, "send"))
        st, bad = call(b, "POST", "/v1/tick", None)
        self.assertEqual((st, bad), (200, {"actions": []}))
        self.assertEqual(call(b, "POST", "/v1/teardown", {})[0], 200)


if __name__ == "__main__":
    unittest.main()
