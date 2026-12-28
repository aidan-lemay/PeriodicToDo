"""Tests for bus events, service responses, and skip."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from .conftest import DOMAIN

MONTHLY = {"type": "interval", "every": 1, "unit": "months"}

SENSOR = "sensor.periodic_todo_clean_gutters"
OVERDUE = "binary_sensor.periodic_todo_clean_gutters_overdue"

EVENT_DUE = "periodic_todo_due"
EVENT_OVERDUE = "periodic_todo_overdue"
EVENT_COMPLETED = "periodic_todo_completed"
EVENT_REMINDER_SENT = "periodic_todo_reminder_sent"

PHONE_SCOPE = {
    "notify_entities": ["notify.phone"],
    "notify_services": [],
    "persistent": False,
}


def _options(scopes: dict | None = None, default_scopes: list[str] | None = None) -> dict:
    return {
        "scopes": {"phones": PHONE_SCOPE} if scopes is None else scopes,
        "default_scopes": ["phones"] if default_scopes is None else default_scopes,
        "default_reminder_interval_minutes": 60,
        "default_max_reminders": 0,
        "default_quiet_hours": None,
    }


async def _setup(hass, options: dict) -> MockConfigEntry:
    await hass.config.async_set_time_zone("UTC")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Periodic ToDo", data={}, options=options
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _call(hass, service: str, data: dict, *, response: bool = False):
    result = await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=response
    )
    await hass.async_block_till_done()
    return result


def _arm_phone(hass) -> None:
    hass.states.async_set("notify.phone", "idle")


def _capture(hass, *names: str) -> dict[str, list]:
    events: dict[str, list] = {name: [] for name in names}
    for name in names:
        hass.bus.async_listen(
            name, lambda event, bucket=events[name]: bucket.append(event)
        )
    return events


@pytest.fixture
def now(freezer):
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


async def test_service_responses_and_skip(hass, now) -> None:
    await _setup(hass, _options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    created = await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-20T12:00:00+00:00",
        },
        response=True,
    )
    task = created["task"]
    assert task["id"] == "clean_gutters"
    assert task["status"] == "due"
    assert task["overdue"] is True
    assert task["notification_count"] == 1
    assert task["next_notification_at"] == "2026-12-28T13:00:00+00:00"
    assert len(send_message) == 1

    updated = await _call(
        hass,
        "update",
        {"task_id": "clean_gutters", "name": "Clean house gutters"},
        response=True,
    )
    assert updated["task"]["name"] == "Clean house gutters"

    skipped = await _call(
        hass, "skip", {"task_id": "clean_gutters"}, response=True
    )
    task = skipped["task"]
    assert task["due_at"] == "2027-01-20T12:00:00+00:00"
    assert task["status"] == "ok"
    assert task["overdue"] is False
    assert task["completion_count"] == 0
    assert task["last_completed_at"] is None
    assert task["notification_count"] == 0
    assert task["last_notified_at"] is None
    assert task["snoozed_until"] is None
    assert task["next_notification_at"] == "2027-01-20T12:00:00+00:00"
    assert len(send_message) == 1
    assert hass.states.get(SENSOR).state == "2027-01-20T12:00:00+00:00"
    assert hass.states.get(OVERDUE).state == "off"

    # Skipping a future task advances one period from the current due time.
    await _call(
        hass,
        "create",
        {
            "name": "Future task",
            "task_id": "future_task",
            "schedule": MONTHLY,
            "first_due": "2026-12-30T12:00:00+00:00",
            "scopes": [],
        },
    )
    skipped = await _call(hass, "skip", {"task_id": "future_task"}, response=True)
    assert skipped["task"]["due_at"] == "2027-01-30T12:00:00+00:00"

    completed = await _call(
        hass,
        "complete",
        {"task_id": "clean_gutters", "completed_at": "2026-12-27T12:00:00+00:00"},
        response=True,
    )
    task = completed["task"]
    assert task["completion_count"] == 1
    assert task["last_completed_at"] == "2026-12-27T12:00:00+00:00"
    assert task["due_at"] == "2027-01-27T12:00:00+00:00"

    overdue_again = await _call(
        hass,
        "update",
        {"task_id": "clean_gutters", "due_at": "2026-12-28T11:00:00+00:00"},
        response=True,
    )
    assert overdue_again["task"]["status"] == "due"
    assert overdue_again["task"]["notification_count"] == 1

    snoozed = await _call(
        hass, "snooze", {"task_id": "clean_gutters", "minutes": 30}, response=True
    )
    assert snoozed["task"]["status"] == "snoozed"
    assert snoozed["task"]["snoozed_until"] == "2026-12-28T12:30:00+00:00"
    assert snoozed["task"]["notification_count"] == 0

    listed = await _call(hass, "list", {}, response=True)
    assert {task["id"] for task in listed["tasks"]} == {
        "clean_gutters",
        "future_task",
    }
    by_id = {task["id"]: task for task in listed["tasks"]}
    assert by_id["clean_gutters"]["status"] == "snoozed"
    assert by_id["future_task"]["status"] == "ok"
    assert listed["options"]["default_scopes"] == ["phones"]
    assert listed["time_zone"] == "UTC"

    deleted = await _call(
        hass, "delete", {"task_id": "future_task"}, response=True
    )
    assert deleted == {"task_id": "future_task", "deleted": True}
    listed = await _call(hass, "list", {}, response=True)
    assert [task["id"] for task in listed["tasks"]] == ["clean_gutters"]


async def test_due_reminder_overdue_and_completed_events(hass, now) -> None:
    await _setup(hass, _options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")
    events = _capture(
        hass, EVENT_DUE, EVENT_REMINDER_SENT, EVENT_OVERDUE, EVENT_COMPLETED
    )

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T12:30:00+00:00",
            "max_reminders": 3,
        },
    )
    assert events[EVENT_DUE] == []
    assert events[EVENT_REMINDER_SENT] == []
    assert events[EVENT_OVERDUE] == []

    now.move_to("2026-12-28T12:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events[EVENT_DUE]) == 1
    due_data = events[EVENT_DUE][0].data
    assert due_data["task_id"] == "clean_gutters"
    assert due_data["name"] == "Clean gutters"
    assert due_data["due_at"] == "2026-12-28T12:30:00+00:00"
    assert due_data["notification_count"] == 0
    assert due_data["scopes"] == ["phones"]

    assert len(events[EVENT_REMINDER_SENT]) == 1
    sent_data = events[EVENT_REMINDER_SENT][0].data
    assert sent_data["task_id"] == "clean_gutters"
    assert sent_data["notified_at"] == "2026-12-28T12:30:00+00:00"
    assert sent_data["notification_count"] == 1
    assert sent_data["max_reminders"] == 3
    assert events[EVENT_OVERDUE] == []
    assert len(send_message) == 1

    now.move_to("2026-12-28T13:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events[EVENT_DUE]) == 1
    assert len(events[EVENT_REMINDER_SENT]) == 2
    assert events[EVENT_REMINDER_SENT][1].data["notification_count"] == 2
    assert len(events[EVENT_OVERDUE]) == 1
    overdue_data = events[EVENT_OVERDUE][0].data
    assert overdue_data["task_id"] == "clean_gutters"
    assert overdue_data["notification_count"] == 2
    assert overdue_data["notified_at"] == "2026-12-28T13:30:00+00:00"

    # Extra syncs while still in the same due cycle do not repeat the due event.
    await _call(hass, "update", {"task_id": "clean_gutters", "name": "Gutters"})
    assert len(events[EVENT_DUE]) == 1

    await _call(hass, "complete", {"task_id": "clean_gutters"})
    assert len(events[EVENT_COMPLETED]) == 1
    completed_data = events[EVENT_COMPLETED][0].data
    assert completed_data["task_id"] == "clean_gutters"
    assert completed_data["completed_at"] == "2026-12-28T13:30:00+00:00"
    assert completed_data["last_completed_at"] == "2026-12-28T13:30:00+00:00"
    assert completed_data["due_at"] == "2027-01-28T13:30:00+00:00"
    assert completed_data["completion_count"] == 1
    assert completed_data["notification_count"] == 0
    assert completed_data["name"] == "Gutters"


async def test_due_event_already_due_and_after_snooze(hass, now) -> None:
    await _setup(hass, _options())
    _arm_phone(hass)
    async_mock_service(hass, "notify", "send_message")
    events = _capture(hass, EVENT_DUE, EVENT_REMINDER_SENT, EVENT_OVERDUE)

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(events[EVENT_DUE]) == 1
    assert len(events[EVENT_REMINDER_SENT]) == 1
    assert hass.states.get(SENSOR).attributes["status"] == "due"

    await _call(hass, "snooze", {"task_id": "clean_gutters", "minutes": 30})
    assert hass.states.get(SENSOR).attributes["status"] == "snoozed"
    assert len(events[EVENT_DUE]) == 1

    now.move_to("2026-12-28T12:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(SENSOR).attributes["status"] == "due"
    assert len(events[EVENT_DUE]) == 2
    assert events[EVENT_DUE][1].data["task_id"] == "clean_gutters"
    assert len(events[EVENT_REMINDER_SENT]) == 2
    assert events[EVENT_REMINDER_SENT][1].data["notification_count"] == 1
    assert events[EVENT_OVERDUE] == []


async def test_due_event_fires_without_notification_targets(hass, now) -> None:
    await _setup(hass, _options(scopes={}, default_scopes=[]))
    events = _capture(hass, EVENT_DUE, EVENT_REMINDER_SENT)

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T12:30:00+00:00",
        },
    )
    assert events[EVENT_DUE] == []
    assert hass.states.get(SENSOR).attributes["next_notification_at"] is None

    now.move_to("2026-12-28T12:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events[EVENT_DUE]) == 1
    assert events[EVENT_DUE][0].data["task_id"] == "clean_gutters"
    assert events[EVENT_REMINDER_SENT] == []
    assert hass.states.get(SENSOR).attributes["status"] == "due"


async def test_restart_does_not_refire_due_or_duplicate_reminders(hass, now) -> None:
    entry = await _setup(hass, _options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")
    events = _capture(hass, EVENT_DUE, EVENT_REMINDER_SENT, EVENT_OVERDUE)

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(events[EVENT_DUE]) == 1
    assert len(events[EVENT_REMINDER_SENT]) == 1
    assert len(send_message) == 1

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert events[EVENT_DUE] == [events[EVENT_DUE][0]]
    assert len(events[EVENT_REMINDER_SENT]) == 1
    assert len(send_message) == 1

    # After the reminder interval passes, a repeat fires overdue without due.
    now.move_to("2026-12-28T13:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(events[EVENT_DUE]) == 1
    assert len(events[EVENT_REMINDER_SENT]) == 2
    assert len(events[EVENT_OVERDUE]) == 1
    assert events[EVENT_OVERDUE][0].data["notification_count"] == 2
    assert len(send_message) == 2
