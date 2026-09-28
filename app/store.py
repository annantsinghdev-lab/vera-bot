"""Versioned context store with optional SQLite write-through.

Contract (challenge-testing-brief §2.1 + api-call-examples 1.5):
  * same or lower version for a (scope, context_id)  -> 409 stale_version
  * higher version                                   -> atomic replace, 200
  * unknown scope                                    -> 400 invalid_scope

In-memory dicts are the source of truth (fast, single process). SQLite mirrors every
write so a crash/restart loses nothing; state is restored on startup.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from pathlib import Path
from typing import Any, Callable, Iterator

from .timeutil import utc_now_iso

log = logging.getLogger("vera.store")

SCOPES = ("category", "merchant", "customer", "trigger")


class Persist:
    """Tiny key-value mirror on SQLite: (namespace, key) -> JSON."""

    def __init__(self, path: str):
        self.enabled = bool(path)
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        if not self.enabled:
            return
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS kv (ns TEXT NOT NULL, k TEXT NOT NULL, v TEXT NOT NULL, PRIMARY KEY (ns, k))"
        )

    def put(self, ns: str, key: str, obj: Any) -> None:
        if not self._conn:
            return
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT OR REPLACE INTO kv (ns, k, v) VALUES (?, ?, ?)",
                    (ns, key, json.dumps(obj, ensure_ascii=False, default=str)),
                )
        except sqlite3.Error:  # persistence must never break a request
            log.exception("persist.put failed ns=%s key=%s", ns, key)

    def delete(self, ns: str, key: str) -> None:
        if not self._conn:
            return
        try:
            with self._lock:
                self._conn.execute("DELETE FROM kv WHERE ns=? AND k=?", (ns, key))
        except sqlite3.Error:
            log.exception("persist.delete failed")

    def load(self, ns: str) -> dict[str, Any]:
        if not self._conn:
            return {}
        with self._lock:
            rows = self._conn.execute("SELECT k, v FROM kv WHERE ns=?", (ns,)).fetchall()
        out = {}
        for k, v in rows:
            try:
                out[k] = json.loads(v)
            except json.JSONDecodeError:
                continue
        return out

    def wipe(self) -> None:
        if not self._conn:
            return
        with self._lock:
            self._conn.execute("DELETE FROM kv")


class ContextStore:
    def __init__(self, persist: Persist):
        self._persist = persist
        self._data: dict[tuple[str, str], dict[str, Any]] = {}
        self._listeners: list[Callable[[str, str], None]] = []
        self._restore()

    # ---- lifecycle -------------------------------------------------------
    def _restore(self) -> None:
        for scope in SCOPES:
            for cid, rec in self._persist.load(f"ctx:{scope}").items():
                self._data[(scope, cid)] = rec
        if self._data:
            log.info("restored %d contexts from disk", len(self._data))

    def on_change(self, fn: Callable[[str, str], None]) -> None:
        self._listeners.append(fn)

    def wipe(self) -> None:
        self._data.clear()

    # ---- writes ----------------------------------------------------------
    def put(self, scope: str, context_id: str, version: int, payload: dict, delivered_at: str | None = None):
        """Returns (http_status, response_body)."""
        key = (scope, context_id)
        current = self._data.get(key)
        if current is not None and version <= current["version"]:
            return 409, {"accepted": False, "reason": "stale_version", "current_version": current["version"]}
        stored_at = utc_now_iso()
        rec = {"version": version, "payload": payload, "stored_at": stored_at, "delivered_at": delivered_at}
        self._data[key] = rec  # single assignment = atomic replace
        self._persist.put(f"ctx:{scope}", context_id, rec)
        for fn in self._listeners:
            try:
                fn(scope, context_id)
            except Exception:  # listeners are best-effort (e.g. precompose)
                log.exception("context listener failed")
        return 200, {"accepted": True, "ack_id": f"ack_{context_id}_v{version}", "stored_at": stored_at}

    # ---- reads -----------------------------------------------------------
    def get(self, scope: str, context_id: str | None) -> dict | None:
        if not context_id:
            return None
        rec = self._data.get((scope, str(context_id)))
        return rec["payload"] if rec else None

    def version(self, scope: str, context_id: str) -> int | None:
        rec = self._data.get((scope, context_id))
        return rec["version"] if rec else None

    def items(self, scope: str) -> Iterator[tuple[str, dict]]:
        for (s, cid), rec in list(self._data.items()):
            if s == scope:
                yield cid, rec["payload"]

    def counts(self) -> dict[str, int]:
        counts = {s: 0 for s in SCOPES}
        for (s, _cid) in self._data:
            counts[s] = counts.get(s, 0) + 1
        return counts
