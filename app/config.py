"""Environment-driven settings. Every knob lives here so behaviour is easy to tune."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (no dependency). Never overrides real environment variables."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if value[:1] in ("'", '"') and value[-1:] == value[:1] and len(value) >= 2:
            value = value[1:-1]
        elif " #" in value:  # inline comment on an unquoted value
            value = value.split(" #", 1)[0].strip()
        if key and key not in os.environ:
            os.environ[key] = value


def _bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    # LLM
    llm_provider: str = "anthropic"            # anthropic | openai | none
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    composer_model: str = "claude-sonnet-5"
    fallback_model: str = "claude-haiku-4-5-20251001"
    llm_disabled: bool = False                 # force template-only mode
    llm_timeout_s: float = 6.0                 # per LLM call
    llm_concurrency: int = 12
    llm_max_tokens: int = 700
    precompose: bool = True                    # compose in background when context arrives

    # Latency budgets (judge allows 30 s; api examples say 10 s — we design for less)
    tick_budget_s: float = 8.0
    reply_budget_s: float = 8.0

    # Behaviour
    max_actions_per_tick: int = 20
    max_per_audience_per_tick: int = 3   # FAQ allows several per merchant (one per conversation)
    max_bot_turns: int = 5
    optout_block_days: int = 30

    # Persistence ('' disables SQLite write-through)
    db_path: str = str(ROOT / "data" / "vera.db")

    # Metadata
    team_name: str = "Team Vera"
    team_members: list[str] = field(default_factory=lambda: ["Your Name"])
    contact_email: str = "you@example.com"
    bot_version: str = "1.0.0"
    submitted_at: str = "2026-09-28T00:00:00Z"
    approach: str = (
        "Deterministic decision layer (selector + fact sheet) with an LLM composer "
        "constrained to grounded facts; number-grounding validator; per-kind playbooks; "
        "deterministic template fallback; rule-based reply engine for auto-reply/opt-out/intent."
    )

    debug_endpoints: bool = False
    log_level: str = "INFO"

    @property
    def llm_enabled(self) -> bool:
        if self.llm_disabled or self.llm_provider == "none":
            return False
        if self.llm_provider == "anthropic":
            return bool(self.anthropic_api_key)
        if self.llm_provider == "openai":
            return bool(self.openai_api_key)
        return False

    @property
    def model_label(self) -> str:
        return self.composer_model if self.llm_enabled else "deterministic-templates"


def load_settings() -> Settings:
    _load_dotenv(ROOT / ".env")
    members = [m.strip() for m in os.environ.get("TEAM_MEMBERS", "Your Name").split(",") if m.strip()]
    return Settings(
        llm_provider=os.environ.get("LLM_PROVIDER", "anthropic").strip().lower(),
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        openai_api_key=os.environ.get("OPENAI_API_KEY", ""),
        composer_model=os.environ.get("COMPOSER_MODEL", "claude-sonnet-5"),
        fallback_model=os.environ.get("FALLBACK_MODEL", "claude-haiku-4-5-20251001"),
        llm_disabled=_bool("LLM_DISABLED", False),
        llm_timeout_s=_float("LLM_TIMEOUT_S", 6.0),
        llm_concurrency=_int("LLM_CONCURRENCY", 12),
        llm_max_tokens=_int("LLM_MAX_TOKENS", 700),
        precompose=_bool("PRECOMPOSE", True),
        tick_budget_s=_float("TICK_BUDGET_S", 8.0),
        reply_budget_s=_float("REPLY_BUDGET_S", 8.0),
        max_actions_per_tick=_int("MAX_ACTIONS_PER_TICK", 20),
        max_per_audience_per_tick=_int("MAX_PER_AUDIENCE_PER_TICK", 3),
        max_bot_turns=_int("MAX_BOT_TURNS", 5),
        optout_block_days=_int("OPTOUT_BLOCK_DAYS", 30),
        db_path=os.environ.get("DB_PATH", str(ROOT / "data" / "vera.db")),
        team_name=os.environ.get("TEAM_NAME", "Team Vera"),
        team_members=members,
        contact_email=os.environ.get("CONTACT_EMAIL", "you@example.com"),
        bot_version=os.environ.get("BOT_VERSION", "1.0.0"),
        submitted_at=os.environ.get("SUBMITTED_AT", "2026-09-28T00:00:00Z"),
        debug_endpoints=_bool("DEBUG_ENDPOINTS", False),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )
