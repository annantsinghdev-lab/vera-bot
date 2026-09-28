"""Zero-dependency HTTP server over the same VeraService (stdlib only).

Useful when FastAPI/uvicorn aren't installable, and used by the HTTP end-to-end test.
    python -m app.server_stdlib --port 8080
Production should prefer app.main (FastAPI + uvicorn).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import load_settings
from .service import VeraService


class _Loop:
    """One asyncio loop in a background thread; all service coroutines run there."""

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()

    def run(self, coro, timeout: float = 29.0):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)


def make_server(host: str, port: int, service: VeraService | None = None) -> tuple[ThreadingHTTPServer, VeraService]:
    loop = _Loop()
    svc = service or loop.run(_build())

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet by default
            logging.getLogger("vera.http").debug(fmt, *args)

        def _send(self, status: int, obj) -> None:
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                return json.loads(raw.decode("utf-8")) if raw else None
            except (json.JSONDecodeError, UnicodeDecodeError):
                return None

        def do_GET(self):
            if self.path.startswith("/v1/healthz"):
                return self._send(200, svc.healthz())
            if self.path.startswith("/v1/metadata"):
                return self._send(200, svc.metadata())
            if self.path.startswith("/v1/debug") and svc.s.debug_endpoints:
                return self._send(200, svc.debug())
            if self.path == "/":
                return self._send(200, {"service": "vera", "status": "ok"})
            return self._send(404, {"error": "not_found"})

        def do_POST(self):
            body = self._body()
            try:
                if self.path.startswith("/v1/context"):
                    status, resp = loop.run(svc.handle_context(body))
                    return self._send(status, resp)
                if self.path.startswith("/v1/tick"):
                    return self._send(200, loop.run(svc.handle_tick(body)))
                if self.path.startswith("/v1/reply"):
                    return self._send(200, loop.run(svc.handle_reply(body)))
                if self.path.startswith("/v1/teardown"):
                    return self._send(200, svc.teardown())
            except Exception:
                logging.getLogger("vera.http").exception("request failed")
                if self.path.startswith("/v1/tick"):
                    return self._send(200, {"actions": []})
                return self._send(500, {"error": "internal"})
            return self._send(404, {"error": "not_found"})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server, svc


async def _build() -> VeraService:
    return VeraService(load_settings())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    settings = load_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    server, _svc = make_server(args.host, args.port)
    logging.getLogger("vera").info("stdlib server listening on %s:%d", args.host, args.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
