"""All settings come from environment variables. Nothing secret lives in the code."""

import os
from dataclasses import dataclass
from functools import lru_cache


def _bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "").strip().lower()
    return default if not raw else raw in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip() or "sqlite:///./local.db"
    # Neon and others hand out postgres:// URLs; SQLAlchemy needs the driver named.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@dataclass(frozen=True)
class Settings:
    tms_base_url: str
    tms_api_key: str
    tms_rate_per_min: int
    tms_timeout_s: float
    database_url: str
    eval_hooks_enabled: bool
    console_password: str
    session_secret: str
    cron_secret: str
    webhook_secret: str
    cf_account_id: str
    cf_api_token: str
    ai_model: str
    ai_cost_inr_per_1k_tokens: float
    scheduler_enabled: bool
    stop_send_confirmation: bool
    reminder_after_min: int
    desk_after_reminder_min: int
    retention_days: int
    desk_contact: str
    secure_cookies: bool
    demo_access: bool


@lru_cache
def get_settings() -> Settings:
    return Settings(
        tms_base_url=os.getenv("TMS_BASE_URL", "").strip().rstrip("/"),
        tms_api_key=os.getenv("TMS_API_KEY", "").strip(),
        # The TMS allows 30. Never go above 29, whatever the env says.
        tms_rate_per_min=max(1, min(_int("TMS_RATE_PER_MIN", 25), 29)),
        tms_timeout_s=float(os.getenv("TMS_TIMEOUT_S", "") or 10),
        database_url=_database_url(),
        eval_hooks_enabled=_bool("EVAL_HOOKS_ENABLED"),
        console_password=os.getenv("CONSOLE_PASSWORD", ""),
        session_secret=os.getenv("SESSION_SECRET", ""),
        cron_secret=os.getenv("CRON_SECRET", ""),
        webhook_secret=os.getenv("WEBHOOK_SECRET", ""),
        cf_account_id=os.getenv("CF_ACCOUNT_ID", "").strip(),
        cf_api_token=os.getenv("CF_API_TOKEN", "").strip(),
        ai_model=os.getenv("AI_MODEL", "").strip() or "@cf/google/gemma-4-26b-a4b-it",
        ai_cost_inr_per_1k_tokens=float(os.getenv("AI_COST_INR_PER_1K_TOKENS", "") or 0),
        scheduler_enabled=_bool("SCHEDULER_ENABLED"),
        stop_send_confirmation=_bool("STOP_SEND_CONFIRMATION", True),
        reminder_after_min=_int("REMINDER_AFTER_MIN", 45),
        desk_after_reminder_min=_int("DESK_AFTER_REMINDER_MIN", 45),
        retention_days=_int("RETENTION_DAYS", 60),
        desk_contact=os.getenv("DESK_CONTACT", "").strip(),
        secure_cookies=_bool("SECURE_COOKIES", True),
        # Lets anyone into the console without a password. On by default only on a test site.
        demo_access=_bool("DEMO_ACCESS", _bool("EVAL_HOOKS_ENABLED")),
    )
