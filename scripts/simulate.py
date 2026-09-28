"""Local mini-judge: loads the dataset into an in-process bot, fires every trigger through
/v1/tick, then plays scripted merchant/customer replies (engaged, auto-reply loop, opt-out,
off-topic, intent commit) and prints the full transcript.

    python scripts/simulate.py                 # all seed triggers + reply scenarios
    python scripts/simulate.py --only trg_010  # one trigger
    python scripts/simulate.py --json out/sim.json

Uses LLM if ANTHROPIC_API_KEY is set (and LLM_DISABLED is not), otherwise templates.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402
from app.service import VeraService  # noqa: E402
from scripts.load_dataset import iter_contexts  # noqa: E402

NOW = "2026-04-26T10:35:00Z"
SCENARIOS = {
    "engaged": ["Yes please, go ahead.", "CONFIRM"],
    "auto_reply": ["Thank you for contacting us! Our team will respond shortly."] * 4,
    "intent_transition": ["Hmm, tell me more", "Ok, let's do it. What's next?"],
    "hostile_then_offtopic": ["Why are you bothering me. This is useless.", "Btw can you help me file my GST this month?"],
    "opt_out": ["Not interested. Stop messaging me."],
    "question": ["How much time will this take?"],
    "hinglish": ["haan theek hai, kar do"],
}
CUSTOMER_SCENARIO = ["1"]


async def run(args) -> list[dict]:
    os.environ.setdefault("DB_PATH", "")
    settings = load_settings()
    settings.db_path = ""
    svc = VeraService(settings)
    for scope, cid, payload in iter_contexts(Path(args.data), include_triggers=True):
        await svc.handle_context({"scope": scope, "context_id": cid, "version": 1, "payload": payload,
                                  "delivered_at": NOW})
    print("healthz:", svc.healthz()["contexts_loaded"])
    triggers = [cid for cid, _ in svc.store.items("trigger") if not args.only or args.only in cid]
    transcript = []
    scen_names = list(SCENARIOS)
    for i, tid in enumerate(sorted(triggers)):
        tick = await svc.handle_tick({"now": NOW, "available_triggers": [tid]})
        if not tick["actions"]:
            print(f"\n=== {tid}: NO SEND ({list(svc.events)[-1].get('skipped', {}).get(tid) if svc.events else ''})")
            continue
        act = tick["actions"][0]
        is_customer = act["send_as"] == "merchant_on_behalf"
        scen = "customer_slot" if is_customer else scen_names[i % len(scen_names)]
        msgs = CUSTOMER_SCENARIO if is_customer else SCENARIOS[scen]
        print(f"\n=== {tid}  [{act['send_as']}] cta={act['cta']}  scenario={scen}")
        print(f"VERA: {act['body']}\n  (rationale: {act['rationale']})")
        turns = [{"role": "vera", "text": act["body"]}]
        for n, msg in enumerate(msgs, start=2):
            res = await svc.handle_reply({"conversation_id": act["conversation_id"], "merchant_id": act["merchant_id"],
                                          "customer_id": act["customer_id"],
                                          "from_role": "customer" if is_customer else "merchant",
                                          "message": msg, "received_at": NOW, "turn_number": n})
            print(f"  THEM: {msg}")
            print(f"  VERA -> {res['action']}" + (f": {res['body']}" if res.get("body") else f" ({res.get('rationale')})"))
            turns += [{"role": "them", "text": msg}, {"role": "vera", **res}]
            if res["action"] == "end":
                break
        transcript.append({"trigger": tid, "action": act, "scenario": scen, "turns": turns})
    print("\ncomposer stats:", svc.composer.stats)
    return transcript


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "magicpin-ai-challenge" / "dataset"),
                    help="dataset dir (seeds) or expanded/ dir")
    ap.add_argument("--only", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    transcript = asyncio.run(run(args))
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(transcript, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
