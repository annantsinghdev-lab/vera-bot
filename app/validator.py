"""Output validator: every message is checked before it leaves the bot.

Hard failures (must fix or fall back): empty body, URLs, taboo vocabulary, numbers that do
not exist in the fact sheet, verbatim repetition within a conversation.
Soft issues (one repair attempt, then accepted): preamble, too many questions, missing
salutation, overlong body.
"""

from __future__ import annotations

import json
import re

from .textutil import URL_RE, extract_numbers, normalize_for_compare, time_unit_numbers

PREAMBLE_RE = re.compile(
    r"^\s*(?:hope (?:you|this)|i hope|i am reaching out|i'm reaching out|greetings|dear sir|dear madam|"
    r"good (?:morning|afternoon|evening)[,!]? i)", re.IGNORECASE)
ALWAYS_OK = {0.0, 1.0, 2.0, 3.0, 4.0, 5.0}


def allowed_numbers(sheet: dict, extra_texts: tuple[str, ...] = ()) -> set[float]:
    blob = json.dumps(sheet, ensure_ascii=False) + " " + " ".join(extra_texts)
    base = set(extract_numbers(blob))
    out: set[float] = set()
    for n in base:
        a = abs(n)
        out.update({a, round(a), round(a, 1), round(a, 2)})
        if 0 < a < 1:  # fractions also appear as percentages
            out.update({round(a * 100), round(a * 100, 1)})
        if a >= 1000:  # '₹4,999' may be written '₹5k'-style rarely; keep thousands too
            out.add(round(a / 1000, 1))
    return out


def ungrounded_numbers(body: str, sheet: dict, extra_texts: tuple[str, ...] = ()) -> list[str]:
    allowed = allowed_numbers(sheet, extra_texts)
    durations = time_unit_numbers(body)
    bad = []
    for n in extract_numbers(body):
        a = abs(n)
        if a in ALWAYS_OK or a in durations:
            continue
        if a in allowed or round(a, 1) in allowed or round(a) in allowed and a == round(a):
            continue
        bad.append(f"{n:g}")
    return bad


def taboo_hits(body: str, sheet: dict) -> list[str]:
    taboos = ((sheet.get("category") or {}).get("taboos")) or []
    low = body.lower()
    hits = []
    for t in taboos:
        phrase = re.sub(r"\s*\(.*?\)\s*", "", str(t)).strip().lower()
        if phrase and re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", low):
            hits.append(phrase)
    return hits


def sanitize(body: str) -> str:
    body = (body or "").strip()
    body = body.replace("**", "").replace("__", "")
    if len(body) >= 2 and body[0] == body[-1] and body[0] in "\"'":
        body = body[1:-1].strip()
    return re.sub(r"[ \t]+\n", "\n", body)


def validate(body: str, sheet: dict, *, extra_texts: tuple[str, ...] = (), prior_bodies: tuple[str, ...] = (),
             expect_salutation: bool = False) -> tuple[list[str], list[str]]:
    hard: list[str] = []
    soft: list[str] = []
    if not body or not body.strip():
        return ["empty body"], []
    if URL_RE.search(body):
        hard.append("contains a URL/link (not allowed)")
    taboo = taboo_hits(body, sheet)
    if taboo:
        hard.append(f"uses taboo phrase(s): {', '.join(taboo)}")
    bad = ungrounded_numbers(body, sheet, extra_texts)
    if bad:
        hard.append(f"numbers not present in the fact sheet: {', '.join(bad)} — remove them or use only listed facts")
    norm = normalize_for_compare(body)
    if any(norm == normalize_for_compare(p) for p in prior_bodies if p):
        hard.append("verbatim repeat of an earlier message in this conversation")
    if PREAMBLE_RE.search(body):
        soft.append("starts with a preamble; lead with the reason for messaging")
    if body.count("?") > 2:
        soft.append("more than two questions; keep a single ask")
    if len(body) > 1100:
        soft.append("too long; tighten to the essentials")
    if expect_salutation:
        sal = ((sheet.get("directives") or {}).get("salutation") or "").strip()
        first_word = sal.replace("Dr. ", "").split(" ")[0] if sal else ""
        if first_word and first_word.lower() not in body[:120].lower():
            soft.append(f"address the merchant as '{sal}' at the start")
    return hard, soft
