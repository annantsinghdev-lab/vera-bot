"""Push a dataset into a running bot the way the judge does (warmup), or iterate it in-process.

    python scripts/load_dataset.py                          # seeds -> http://localhost:8080
    python scripts/load_dataset.py --data expanded          # after running generate_dataset.py
    python scripts/load_dataset.py --with-triggers          # also push triggers (judge pushes them later)
    BOT_URL=https://your-bot.example.com python scripts/load_dataset.py

Tolerant of layouts: category files, *_seed.json lists, or one-object-per-file directories.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent.parent


def _classify(obj: dict) -> list[tuple[str, str, dict]]:
    out = []
    if "slug" in obj and ("voice" in obj or "offer_catalog" in obj):
        out.append(("category", obj["slug"], obj))
    for key, scope, id_key in (("merchants", "merchant", "merchant_id"), ("customers", "customer", "customer_id"),
                               ("triggers", "trigger", "id"), ("categories", "category", "slug")):
        for item in obj.get(key) or []:
            if isinstance(item, dict) and item.get(id_key):
                out.append((scope, item[id_key], item))
    if not out:
        if obj.get("merchant_id") and obj.get("identity") and not obj.get("customer_id"):
            out.append(("merchant", obj["merchant_id"], obj))
        elif obj.get("customer_id") and obj.get("identity"):
            out.append(("customer", obj["customer_id"], obj))
        elif obj.get("kind") and obj.get("id"):
            out.append(("trigger", obj["id"], obj))
    return out


def iter_contexts(data_dir: Path, include_triggers: bool = False) -> Iterator[tuple[str, str, dict]]:
    order = {"category": 0, "merchant": 1, "customer": 2, "trigger": 3}
    found: dict[tuple[str, str], dict] = {}
    for path in sorted(data_dir.rglob("*.json")):
        if "test_pairs" in path.name or "submission" in path.name:
            continue
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        items = obj if isinstance(obj, list) else [obj]
        for it in items:
            if isinstance(it, dict):
                for scope, cid, payload in _classify(it):
                    found[(scope, str(cid))] = payload
    for (scope, cid), payload in sorted(found.items(), key=lambda kv: (order[kv[0][0]], kv[0][1])):
        if scope == "trigger" and not include_triggers:
            continue
        yield scope, cid, payload


def _post(url: str, body: dict) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "magicpin-ai-challenge" / "dataset"))
    ap.add_argument("--url", default=os.environ.get("BOT_URL", "http://localhost:8080"))
    ap.add_argument("--with-triggers", action="store_true")
    ap.add_argument("--version", type=int, default=1)
    args = ap.parse_args()
    counts: dict[str, int] = {}
    for scope, cid, payload in iter_contexts(Path(args.data), args.with_triggers):
        status, resp = _post(f"{args.url.rstrip('/')}/v1/context",
                             {"scope": scope, "context_id": cid, "version": args.version, "payload": payload,
                              "delivered_at": "2026-04-26T09:45:00Z"})
        if status not in (200, 409):
            print(f"FAILED {scope}/{cid}: {status} {resp}", file=sys.stderr)
        counts[scope] = counts.get(scope, 0) + 1
    print("pushed:", counts)
    with urllib.request.urlopen(f"{args.url.rstrip('/')}/v1/healthz", timeout=5) as r:
        print("healthz:", json.loads(r.read()))


if __name__ == "__main__":
    main()
