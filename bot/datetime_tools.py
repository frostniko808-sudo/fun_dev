from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


_DATETIME_FORMATS = ("%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M")
_DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y")
_WEEKDAYS_RU = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
_FIXED_TIMEZONE_FALLBACKS = {
    "Europe/Moscow": timezone(timedelta(hours=3)),
    "UTC": timezone.utc,
}


def get_timezone(timezone_name: str):
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        return _FIXED_TIMEZONE_FALLBACKS.get(timezone_name, timezone.utc)


def now_local(timezone_name: str) -> datetime:
    return datetime.now(get_timezone(timezone_name))


def parse_local_datetime(value: str, timezone_name: str) -> datetime | None:
    raw = value.strip()
    for fmt in _DATETIME_FORMATS:
        try:
            parsed = datetime.strptime(raw, fmt)
            return parsed.replace(tzinfo=get_timezone(timezone_name))
        except ValueError:
            continue
    return None


def parse_local_date(value: str, timezone_name: str) -> datetime | None:
    raw = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            parsed = datetime.strptime(raw, fmt)
            return parsed.replace(tzinfo=get_timezone(timezone_name))
        except ValueError:
            continue
    return None


def from_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def to_iso(value: datetime) -> str:
    return value.isoformat()


def format_datetime(value: str | datetime, timezone_name: str) -> str:
    dt = from_iso(value) if isinstance(value, str) else value
    return dt.astimezone(get_timezone(timezone_name)).strftime("%d.%m.%Y %H:%M")


def format_time(value: str | datetime, timezone_name: str) -> str:
    dt = from_iso(value) if isinstance(value, str) else value
    return dt.astimezone(get_timezone(timezone_name)).strftime("%H:%M")


def format_day_label(value: str | datetime, timezone_name: str) -> str:
    dt = from_iso(value) if isinstance(value, str) else value
    local_dt = dt.astimezone(get_timezone(timezone_name))
    return f"{_WEEKDAYS_RU[local_dt.weekday()]} {local_dt.strftime('%d.%m')}"


def date_key(value: str | datetime, timezone_name: str) -> str:
    dt = from_iso(value) if isinstance(value, str) else value
    return dt.astimezone(get_timezone(timezone_name)).strftime("%Y%m%d")


def slot_duration_minutes(start_at: str, end_at: str) -> int:
    start = from_iso(start_at)
    end = from_iso(end_at)
    return int((end - start).total_seconds() // 60)
