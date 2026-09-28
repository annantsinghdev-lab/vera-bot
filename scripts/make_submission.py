"""Build submission.jsonl (challenge-brief §7.2) from the canonical test pairs.

    python3 magicpin-ai-challenge/dataset/generate_dataset.py --seed-dir magicpin-ai-challenge/dataset --out expanded
    python scripts/make_submission.py --data expanded --pairs expanded/<test pairs file>.json

The exact test-pairs file name/shape comes from generate_dataset.py (not included in the
brief), so this loader is deliberately tolerant: a list (or {"test_pairs": [...]}) of
objects with test_id + merchant_id + trigger_id (+ optional customer_id), or with the
contexts embedded. Check the first lines of the output after running it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.load_dataset import iter_contexts  # noqa: E402


def load_pairs(path: Path) -> list[dict]:
    obj = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(obj, dict):
        for key in ("test_pairs", "pairs", "tests", "items"):
            if isinstance(obj.get(key), list):
                return obj[key]
    return obj if isinstance(obj, list) else []


def find_pairs_file(data: Path) -> Path | None:
    for pattern in ("*test_pair*.json", "*canonical*.json", "*test*.json"):
        hits = sorted(data.rglob(pattern))
        if hits:
            return hits[0]
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="expanded")
    ap.add_argument("--pairs", default=None)
    ap.add_argument("--now", default="2026-04-26T10:35:00Z")
    ap.add_argument("--out", default="submission.jsonl")
    args = ap.parse_args()

    from bot import compose  # imported late so .env is loaded first

    data = Path(args.data)
    pairs_path = Path(args.pairs) if args.pairs else find_pairs_file(data)
    if not pairs_path:
        sys.exit("No test pairs file found — pass --pairs explicitly.")
    ctx: dict[str, dict] = {}
    for scope, cid, payload in iter_contexts(data, include_triggers=True):
        ctx[f"{scope}:{cid}"] = payload

    rows = []
    for i, pair in enumerate(load_pairs(pairs_path), start=1):
        test_id = pair.get("test_id") or pair.get("id") or f"T{i:02d}"
        trigger = pair.get("trigger") or ctx.get(f"trigger:{pair.get('trigger_id')}")
        merchant_id = pair.get("merchant_id") or (trigger or {}).get("merchant_id")
        merchant = pair.get("merchant") or ctx.get(f"merchant:{merchant_id}")
        customer_id = pair.get("customer_id") or (trigger or {}).get("customer_id")
        customer = pair.get("customer") or (ctx.get(f"customer:{customer_id}") if customer_id else None)
        slug = (merchant or {}).get("category_slug")
        category = pair.get("category") or ctx.get(f"category:{slug}")
        if not (trigger and merchant and category):
            print(f"{test_id}: missing context (trigger={bool(trigger)} merchant={bool(merchant)} category={bool(category)})",
                  file=sys.stderr)
            continue
        out = compose(category, merchant, trigger, customer, now=args.now)
        rows.append({"test_id": test_id, **out})
    Path(args.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} rows to {args.out} (pairs from {pairs_path})")


if __name__ == "__main__":
    main()
