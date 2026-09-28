"""Time helpers. All business-time reasoning happens in IST, and 'now' always comes
from the request (the judge runs simulated time), never from the wall clock."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
_DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_iso(value) -> datetime | None:
    """Parse ISO-8601 (with Z, offsets, or date-only). Date-only means midnight IST.
    Returns a timezone-aware datetime or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    s = str(value).strip()
    if not s:
        return None
    try:
        if _DATE_ONLY.match(s):
            y, m, d = (int(p) for p in s.split("-"))
            return datetime(y, m, d, tzinfo=IST)
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def utc_now_iso() -> str:
    """Wall-clock timestamp, used only for ack 'stored_at' fields."""
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def ist_date(dt: datetime) -> date:
    return dt.astimezone(IST).date()


def days_between(now: datetime, target: datetime) -> int:
    """Whole calendar days from now to target, in IST (negative if target is past)."""
    return (ist_date(target) - ist_date(now)).days


def _hour_label(dt: datetime) -> str:
    h = dt.hour % 12 or 12
    suffix = "am" if dt.hour < 12 else "pm"
    return f"{h}:{dt.minute:02d}{suffix}" if dt.minute else f"{h}{suffix}"


def label_datetime(dt: datetime, with_time: bool | None = None) -> str:
    """'Sun 26 Apr, 7:30pm' (IST). Time omitted when it is midnight or with_time=False."""
    local = dt.astimezone(IST)
    base = f"{local.strftime('%a')} {local.day} {local.strftime('%b')}"
    show_time = with_time if with_time is not None else not (local.hour == 0 and local.minute == 0)
    return f"{base}, {_hour_label(local)}" if show_time else base


def label_date(dt: datetime) -> str:
    """'15 Dec 2026' (IST)."""
    local = dt.astimezone(IST)
    return f"{local.day} {local.strftime('%b')} {local.year}"


def short_day(label: str) -> str:
    """'Wed 5 Nov, 6pm' -> 'Wed'."""
    return label.split(" ", 1)[0] if label else label


def anchor_now(now: datetime, expires: datetime | None) -> datetime:
    """Reference time for composing a trigger's message.

    The judge lists a trigger in available_triggers when it considers it active. If the
    request clock is already past the trigger's expiry (e.g. judge_simulator.py sends the
    wall clock while the dataset lives in April 2026), we compose as of just before expiry,
    so countdowns and "tonight"/"tomorrow" wording stay coherent instead of negative.
    """
    if expires is not None and now >= expires:
        return expires - timedelta(minutes=1)
    return now


def date_key(dt: datetime) -> str:
    """Day-granularity key used for cache hashing (precompose and tick share it)."""
    return ist_date(dt).isoformat()
