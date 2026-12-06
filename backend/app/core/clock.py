from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings

_fixed_now: datetime | None = None


def set_clock_override(dt: datetime | None) -> None:
    """Override the current UTC time for deterministic testing."""
    global _fixed_now
    if dt is not None and dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    _fixed_now = dt


def now() -> datetime:
    """Return the current UTC timestamp."""
    if _fixed_now is not None:
        return _fixed_now
    return datetime.now(UTC)


def to_school_date(dt: datetime, tz_name: str | None = None) -> date:
    """Convert a timezone-aware datetime into a date in the school timezone."""
    tz = ZoneInfo(tz_name or settings.SCHOOL_TZ)
    aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return aware.astimezone(tz).date()


def today(tz_name: str | None = None) -> date:
    """Return today's date in the school timezone."""
    return to_school_date(now(), tz_name=tz_name)
