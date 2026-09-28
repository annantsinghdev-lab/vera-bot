"""Compose a message for every trigger (seed or expanded dataset) and write a review file.

    python scripts/review.py                        # seeds -> out/review.md
    python scripts/review.py --data expanded        # the full 100 triggers
    python scripts/review.py --now 2026-04-26T10:35:00Z

Each entry shows the body, CTA, rationale, which path produced it (llm / template) and any
validator findings — read this before every submission.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402
from app.facts import build_fact_sheet  # noqa: E402
from app.service import VeraService  # noqa: E402
from app.timeutil import anchor_now, parse_iso  # noqa: E402
from app.validator import validate  # noqa: E402
from scripts.load_dataset import iter_contexts  # noqa: E402


async def build(data: Path, now_iso: str) -> str:
    settings = load_settings()
    settings.db_path = ""
    svc = VeraService(settings)
    for scope, cid, payload in iter_contexts(data, include_triggers=True):
        await svc.handle_context({"scope": scope, "context_id": cid, "version": 1, "payload": payload,
                                  "delivered_at": now_iso})
    now = parse_iso(now_iso)
    lines = [f"# Composition review — {now_iso}", f"LLM enabled: {svc.llm.enabled} ({settings.model_label})", ""]
    for tid, _ in sorted(svc.store.items("trigger")):
        bundle, why = svc.selector.check(tid, now)
        if bundle is None:
            lines += [f"## {tid}", f"**Skipped:** {why}", ""]
            continue
        fs = build_fact_sheet(bundle, anchor_now(now, bundle.trigger['expires_dt']))
        comp = await svc.composer.compose(fs, time.monotonic() + 20)
        hard, soft = validate(comp["body"], fs, expect_salutation=bundle.customer is None)
        lines += [f"## {tid} · {bundle.trigger['kind']} · {bundle.send_as}",
                  f"**Source:** {comp.get('source')} ({comp.get('model')}) · **CTA:** {comp['cta']}", "",
                  "```", comp["body"], "```",
                  f"*Rationale:* {comp['rationale']}",
                  f"*Validator:* hard={hard or 'none'} soft={soft or 'none'}", ""]
    lines.append(f"Composer stats: {svc.composer.stats}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "magicpin-ai-challenge" / "dataset"))
    ap.add_argument("--now", default="2026-04-26T10:35:00Z")
    ap.add_argument("--out", default=str(ROOT / "out" / "review.md"))
    args = ap.parse_args()
    text = asyncio.run(build(Path(args.data), args.now))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
