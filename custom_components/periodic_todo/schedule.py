"""Schedule validation and due-date calculation."""

from __future__ import annotations

import calendar
from collections.abc import Mapping
from datetime import datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import probatio as vol

INTERVAL_UNITS = ("hours", "days", "weeks", "months", "years")
CALENDAR_RULES = ("daily", "weekly", "monthly")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

_WEEKDAY_INDEX = {name: index for index, name in enumerate(WEEKDAYS)}
_MAX_SEARCH_DAYS = 400


def parse_time_of_day(value: Any) -> str:
    """Validate a HH:MM 24-hour time and return it normalized."""
    if not isinstance(value, str):
        raise vol.Invalid("time must be a HH:MM string")
    parts = value.split(":")
    if len(parts) != 2 or len(parts[0]) != 2 or len(parts[1]) != 2:
        raise vol.Invalid("time must use HH:MM format")
    if not (parts[0].isdigit() and parts[1].isdigit()):
        raise vol.Invalid("time must use HH:MM format")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise vol.Invalid("time is out of range")
    return f"{hour:02d}:{minute:02d}"


def _parse_positive_int(value: Any, field: str, maximum: int | None = None) -> int:
    """Validate an integer value that may arrive as a numeric string."""
    if isinstance(value, bool):
        raise vol.Invalid(f"{field} must be an integer")
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    if not isinstance(value, int):
        raise vol.Invalid(f"{field} must be an integer")
    if value < 1 or (maximum is not None and value > maximum):
        raise vol.Invalid(f"{field} is out of range")
    return value


def _reject_extra_keys(value: Mapping[str, Any], allowed: set[str]) -> None:
    extra = set(value) - allowed
    if extra:
        raise vol.Invalid(f"unexpected schedule keys: {', '.join(sorted(extra))}")


def _normalize_interval(value: Mapping[str, Any]) -> dict[str, Any]:
    _reject_extra_keys(value, {"type", "every", "unit"})
    if "every" not in value or "unit" not in value:
        raise vol.Invalid("interval schedule requires every and unit")
    every = _parse_positive_int(value["every"], "every")
    unit = value["unit"]
    if unit not in INTERVAL_UNITS:
        raise vol.Invalid(f"unit must be one of {', '.join(INTERVAL_UNITS)}")
    return {"type": "interval", "every": every, "unit": unit}


def _normalize_calendar(value: Mapping[str, Any]) -> dict[str, Any]:
    rule = value.get("rule")
    if rule not in CALENDAR_RULES:
        raise vol.Invalid(f"rule must be one of {', '.join(CALENDAR_RULES)}")
    if "time" not in value:
        raise vol.Invalid("calendar schedule requires time")
    at_time = parse_time_of_day(value["time"])

    if rule == "daily":
        _reject_extra_keys(value, {"type", "rule", "time"})
        return {"type": "calendar", "rule": "daily", "time": at_time}

    if rule == "weekly":
        _reject_extra_keys(value, {"type", "rule", "time", "weekdays"})
        weekdays = value.get("weekdays")
        if not isinstance(weekdays, (list, tuple)) or not weekdays:
            raise vol.Invalid("weekly schedule requires a non-empty weekdays list")
        normalized: set[str] = set()
        for day in weekdays:
            if not isinstance(day, str) or day.lower() not in _WEEKDAY_INDEX:
                raise vol.Invalid(f"weekdays must be one of {', '.join(WEEKDAYS)}")
            normalized.add(day.lower())
        ordered = sorted(normalized, key=_WEEKDAY_INDEX.__getitem__)
        return {
            "type": "calendar",
            "rule": "weekly",
            "time": at_time,
            "weekdays": ordered,
        }

    _reject_extra_keys(value, {"type", "rule", "time", "day"})
    if "day" not in value:
        raise vol.Invalid("monthly schedule requires day")
    day = _parse_positive_int(value["day"], "day", maximum=31)
    return {"type": "calendar", "rule": "monthly", "time": at_time, "day": day}


def normalize_schedule(value: Any) -> dict[str, Any]:
    """Validate a schedule mapping and return its canonical form."""
    if not isinstance(value, Mapping):
        raise vol.Invalid("schedule must be a mapping")
    if value.get("type") == "interval":
        return _normalize_interval(value)
    if value.get("type") == "calendar":
        return _normalize_calendar(value)
    raise vol.Invalid("schedule type must be 'interval' or 'calendar'")


def _add_months(local_dt: datetime, months: int) -> datetime:
    """Add calendar months in local time, clamping to the end of the month."""
    month_index = local_dt.year * 12 + (local_dt.month - 1) + months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    day = min(local_dt.day, calendar.monthrange(year, month)[1])
    return local_dt.replace(year=year, month=month, day=day)


def _next_calendar(
    anchor: datetime, schedule: Mapping[str, Any], tz: ZoneInfo
) -> datetime:
    """Return the next calendar occurrence strictly after anchor."""
    local = anchor.astimezone(tz)
    hour, minute = (int(part) for part in schedule["time"].split(":"))
    at_time = time(hour, minute)
    rule = schedule["rule"]
    weekdays = set(schedule.get("weekdays", ()))
    month_day = schedule.get("day")

    for offset in range(_MAX_SEARCH_DAYS):
        candidate_date = local.date() + timedelta(days=offset)
        if rule == "weekly":
            if WEEKDAYS[candidate_date.weekday()] not in weekdays:
                continue
        elif rule == "monthly":
            last_day = calendar.monthrange(candidate_date.year, candidate_date.month)[1]
            if candidate_date.day != min(month_day, last_day):
                continue
        candidate = datetime.combine(candidate_date, at_time, tzinfo=tz)
        if candidate > local:
            return candidate.astimezone(timezone.utc)
    raise ValueError("schedule has no occurrence in the search window")


def next_due(anchor: datetime, schedule: Mapping[str, Any], tz: ZoneInfo) -> datetime:
    """Return the next due time strictly after anchor as a UTC datetime."""
    if anchor.tzinfo is None:
        raise ValueError("anchor must be timezone-aware")

    if schedule["type"] == "interval":
        every = schedule["every"]
        unit = schedule["unit"]
        # Fixed units are absolute durations, not wall-clock days.
        anchor_utc = anchor.astimezone(timezone.utc)
        if unit == "hours":
            return anchor_utc + timedelta(hours=every)
        if unit == "days":
            return anchor_utc + timedelta(days=every)
        if unit == "weeks":
            return anchor_utc + timedelta(weeks=every)
        if unit == "months":
            local = anchor.astimezone(tz)
            return _add_months(local, every).astimezone(timezone.utc)
        if unit == "years":
            local = anchor.astimezone(tz)
            return _add_months(local, every * 12).astimezone(timezone.utc)
        raise ValueError(f"unknown interval unit: {unit}")

    return _next_calendar(anchor, schedule, tz)
