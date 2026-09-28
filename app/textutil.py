"""Text helpers: number extraction for grounding checks, language detection,
sentence splitting and small formatting utilities."""

from __future__ import annotations

import re

# A number not glued to a preceding letter/digit/dot. "AT2024-1102" yields 1102 only,
# "p.14" yields nothing — the same regex runs on facts and on the body, so it's consistent.
NUM_RE = re.compile(r"(?<![A-Za-z0-9.])[-+]?\d[\d,]*(?:\.\d+)?")
TIME_UNIT_RE = re.compile(
    r"(?<![A-Za-z0-9.])(\d{1,3})\s*[-\s]?(?:min|mins|minute|minutes|sec|secs|seconds|hr|hrs|hour|hours|h)\b",
    re.IGNORECASE,
)
URL_RE = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(?:com|in|org|net|io|co|app|ly)\b", re.IGNORECASE)
DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")
# Split after . ! ? — but not after abbreviations like "Dr.", "Mr.", "vs." or initials ("R.").
SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bSt\.)(?<!\bvs\.)(?<!\bNo\.)(?<!\bMrs\.)(?<![A-Z]\.)"
    r"(?<=[.!?])\s+(?=[A-Z\"'(₹0-9])")

HINGLISH_MARKERS = {
    "hai", "hain", "nahi", "nahin", "kya", "karo", "karein", "kariye", "aap", "aapka", "aapke",
    "aapki", "mujhe", "chahiye", "ji", "haan", "han", "haanji", "kar", "ke", "ki", "ko", "se",
    "mein", "bhi", "toh", "accha", "acha", "theek", "thik", "bhejo", "bhej", "kal", "abhi",
    "baad", "hoga", "hogi", "raha", "rahi", "wala", "wali", "matlab", "yeh", "ye", "woh",
    "kaise", "kitna", "kitne", "kyun", "kab", "batao", "bataiye", "dijiye", "kijiye", "chalo",
    "bilkul", "zaroor", "sahi", "mat", "band", "bas", "humein", "hum", "main", "mera", "meri",
}


def parse_number(token: str) -> float | None:
    t = token.replace(",", "").lstrip("+")
    try:
        return float(t)
    except ValueError:
        return None


def extract_numbers(text: str) -> list[float]:
    out: list[float] = []
    for tok in NUM_RE.findall(text or ""):
        n = parse_number(tok)
        if n is not None:
            out.append(n)
    return out


def time_unit_numbers(text: str) -> set[float]:
    """Numbers used as small durations ('10 min', '24h') — allowed without grounding."""
    out = set()
    for m in TIME_UNIT_RE.finditer(text or ""):
        n = float(m.group(1))
        if n <= 72:
            out.add(n)
    return out


def detect_language(text: str) -> str:
    """'hi' (Devanagari), 'hinglish' (Roman Hindi markers) or 'en'."""
    if not text:
        return "en"
    if DEVANAGARI_RE.search(text):
        return "hi"
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if not tokens:
        return "en"
    hits = sum(1 for t in tokens if t in HINGLISH_MARKERS)
    if hits >= 2 or (hits == 1 and len(tokens) <= 3):
        return "hinglish"
    return "en"


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in SENTENCE_SPLIT_RE.split((text or "").strip()) if p.strip()]
    return parts or ([text.strip()] if text and text.strip() else [])


def first_sentence(text: str) -> str:
    s = split_sentences(text)
    return s[0] if s else ""


def normalize_for_compare(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", (text or "").lower())).strip()


def humanize_token(value: str) -> str:
    """'delivery_late' -> 'delivery late'; 'kids_yoga_summer_camp' -> 'kids yoga summer camp'."""
    return re.sub(r"\s+", " ", str(value).replace("_", " ").replace("-", " ")).strip()


def fmt_int(n) -> str:
    try:
        return f"{int(round(float(n))):,}"
    except (TypeError, ValueError):
        return str(n)


def fmt_pct(fraction, signed: bool = False) -> str:
    """0.21 -> '21%'; 0.021 -> '2.1%'; signed=True adds '+'."""
    try:
        v = float(fraction) * 100
    except (TypeError, ValueError):
        return str(fraction)
    txt = f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) < 10 and v != int(v) else f"{round(v):d}"
    if signed and v > 0:
        txt = "+" + txt
    return txt + "%"


def rupees(amount) -> str:
    try:
        return f"₹{int(round(float(amount))):,}"
    except (TypeError, ValueError):
        return f"₹{amount}"


def price_in(text: str) -> float | None:
    """First ₹ amount in a string ('Dental Cleaning @ ₹299' -> 299)."""
    m = re.search(r"₹\s*([\d,]+(?:\.\d+)?)", text or "")
    return parse_number(m.group(1)) if m else None


def join_human(items: list[str], conj: str = "and") -> str:
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + f" {conj} " + items[-1]


def truncate(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"
