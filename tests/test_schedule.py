"""Tests for schedule validation and due-date math."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import probatio as vol
import pytest

from custom_components.periodic_todo.schedule import next_due, normalize_schedule

UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def test_normalize_interval_canonicalizes_string_integer() -> None:
    assert normalize_schedule(
        {"type": "interval", "every": "6", "unit": "months"}
    ) == {"type": "interval", "every": 6, "unit": "months"}


def test_normalize_weekly_schedule_sorts_and_dedupes_weekdays() -> None:
    assert normalize_schedule(
        {
            "type": "calendar",
            "rule": "weekly",
            "weekdays": ["wed", "mon", "mon"],
            "time": "09:05",
        }
    ) == {
        "type": "calendar",
        "rule": "weekly",
        "weekdays": ["mon", "wed"],
        "time": "09:05",
    }


@pytest.mark.parametrize(
    "schedule",
    [
        "interval",
        {},
        {"type": "cron", "expression": "* * * * *"},
        {"type": "interval", "every": 0, "unit": "days"},
        {"type": "interval", "every": -1, "unit": "days"},
        {"type": "interval", "every": True, "unit": "days"},
        {"type": "interval", "every": 1.5, "unit": "days"},
        {"type": "interval", "every": 1, "unit": "fortnights"},
        {"type": "interval", "every": 1, "unit": "days", "extra": 1},
        {"type": "calendar", "rule": "daily"},
        {"type": "calendar", "rule": "daily", "time": "9:00"},
        {"type": "calendar", "rule": "daily", "time": "24:00"},
        {"type": "calendar", "rule": "daily", "time": "09:00", "weekdays": ["mon"]},
        {"type": "calendar", "rule": "weekly", "time": "09:00"},
        {"type": "calendar", "rule": "weekly", "time": "09:00", "weekdays": []},
        {"type": "calendar", "rule": "weekly", "time": "09:00", "weekdays": ["funday"]},
        {"type": "calendar", "rule": "monthly", "time": "09:00"},
        {"type": "calendar", "rule": "monthly", "time": "09:00", "day": 0},
        {"type": "calendar", "rule": "monthly", "time": "09:00", "day": 32},
        {"type": "calendar", "rule": "monthly", "time": "09:00", "day": 1, "x": 0},
    ],
)
def test_normalize_schedule_rejects_invalid_input(schedule) -> None:
    with pytest.raises(vol.Invalid):
        normalize_schedule(schedule)


def test_interval_days_is_absolute_duration_across_dst() -> None:
    anchor = datetime(2026, 3, 7, 12, 0, tzinfo=NY)
    result = next_due(
        anchor, {"type": "interval", "every": 1, "unit": "days"}, NY
    )
    assert result == datetime(2026, 3, 8, 17, 0, tzinfo=UTC)


def test_interval_months_clamps_month_end_in_local_time() -> None:
    anchor = datetime(2026, 8, 31, 10, 0, tzinfo=NY)
    result = next_due(
        anchor, {"type": "interval", "every": 6, "unit": "months"}, NY
    )
    assert result == datetime(2027, 2, 28, 15, 0, tzinfo=UTC)


def test_interval_months_clamps_january_31_to_february_28() -> None:
    anchor = datetime(2026, 1, 31, 10, 0, tzinfo=NY)
    result = next_due(
        anchor, {"type": "interval", "every": 1, "unit": "months"}, NY
    )
    assert result == datetime(2026, 2, 28, 15, 0, tzinfo=UTC)


def test_interval_years_clamps_leap_day() -> None:
    anchor = datetime(2024, 2, 29, 9, 0, tzinfo=NY)
    result = next_due(
        anchor, {"type": "interval", "every": 1, "unit": "years"}, NY
    )
    assert result == datetime(2025, 2, 28, 14, 0, tzinfo=UTC)


def test_interval_six_months_from_late_completion() -> None:
    # 12:00 UTC is 07:00 in New York; six months later is 07:00 EDT (11:00 UTC).
    completed = datetime(2027, 1, 18, 12, 0, tzinfo=UTC)
    result = next_due(
        completed, {"type": "interval", "every": 6, "unit": "months"}, NY
    )
    assert result == datetime(2027, 7, 18, 11, 0, tzinfo=UTC)


def test_calendar_weekly_picks_next_matching_day_after_time_passed() -> None:
    anchor = datetime(2026, 12, 30, 12, 0, tzinfo=NY)
    schedule = {
        "type": "calendar",
        "rule": "weekly",
        "weekdays": ["mon", "wed"],
        "time": "09:00",
    }
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2027, 1, 4, 14, 0, tzinfo=UTC)


def test_calendar_weekly_allows_same_day_after_anchor_time() -> None:
    anchor = datetime(2026, 12, 28, 8, 0, tzinfo=NY)
    schedule = {
        "type": "calendar",
        "rule": "weekly",
        "weekdays": ["mon"],
        "time": "09:00",
    }
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2026, 12, 28, 14, 0, tzinfo=UTC)


def test_calendar_weekly_is_strictly_after_matching_time() -> None:
    anchor = datetime(2026, 12, 28, 9, 0, tzinfo=NY)
    schedule = {
        "type": "calendar",
        "rule": "weekly",
        "weekdays": ["mon"],
        "time": "09:00",
    }
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2027, 1, 4, 14, 0, tzinfo=UTC)


def test_calendar_daily_uses_local_time_across_dst() -> None:
    anchor = datetime(2026, 3, 7, 23, 0, tzinfo=NY)
    schedule = {"type": "calendar", "rule": "daily", "time": "12:00"}
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2026, 3, 8, 16, 0, tzinfo=UTC)


def test_calendar_monthly_clamps_day_31_to_last_day() -> None:
    anchor = datetime(2026, 2, 1, 10, 0, tzinfo=NY)
    schedule = {
        "type": "calendar",
        "rule": "monthly",
        "time": "09:00",
        "day": 31,
    }
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2026, 2, 28, 14, 0, tzinfo=UTC)


def test_calendar_monthly_skips_clamped_occurrence_after_time_passed() -> None:
    anchor = datetime(2026, 2, 28, 10, 0, tzinfo=NY)
    schedule = {
        "type": "calendar",
        "rule": "monthly",
        "time": "09:00",
        "day": 31,
    }
    result = next_due(anchor, schedule, NY)
    assert result == datetime(2026, 3, 31, 13, 0, tzinfo=UTC)


def test_next_due_rejects_naive_anchor() -> None:
    with pytest.raises(ValueError):
        next_due(
            datetime(2026, 12, 28, 12, 0),
            {"type": "interval", "every": 1, "unit": "days"},
            NY,
        )
