from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from app.core.config import settings

TZ = ZoneInfo(settings.timezone)


def now_utc() -> datetime:
    """Naive UTC timestamp for consistent SQLite/PostgreSQL storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def today_ist() -> date:
    return datetime.now(TZ).date()


def to_ist(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc).astimezone(TZ)


def day_in_ist(dt: datetime) -> date:
    return to_ist(dt).date()


def midnight_utc(day: date) -> datetime:
    return datetime.combine(day, time(), TZ).astimezone(timezone.utc).replace(tzinfo=None)


def week_start_ist(day: date | None = None) -> date:
    d = day or today_ist()
    return d - timedelta(days=d.weekday())


def iso_utc(dt: datetime | None) -> str | None:
    return dt.isoformat() + "Z" if dt else None
