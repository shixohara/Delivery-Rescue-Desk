"""One place for time. Customer-facing dates are always India time."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now() -> datetime:
    return datetime.now(UTC)


def now_ist() -> datetime:
    return now().astimezone(IST)


def today_ist() -> date:
    return now_ist().date()
