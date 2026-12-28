"""Tests for actionable Companion app notifications."""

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

MOBILE_SCOPE = {
    "notify_entities": [],
    "notify_services": ["mobile_app_aidan"],
    "persistent": False,
}
OTHER_SCOPE = {
    "notify_entities": [],
    "notify_services": ["other_service"],
    "persistent": False,
}
TAG = "periodic_todo_clean_gutters"


def _options(scopes: dict | None = None, default_scopes: list[str] | None = None) -> dict:
    return {
        "scopes": {"mobile": MOBILE_SCOPE} if scopes is None else scopes,
        "default_scopes": ["mobile"] if default_scopes is None else default_scopes,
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


async def _call(hass, service: str, data: dict) -> None:
    await hass.services.async_call(DOMAIN, service, data, blocking=True)
    await hass.async_block_till_done()


async def _press(hass, action: str) -> None:
    hass.bus.async_fire(
        "mobile_app_notification_action",
        {"action": action, "tag": TAG},
    )
    await hass.async_block_till_done()


def _clear_calls(calls: list, tag: str) -> list:
    return [
        call
        for call in calls
        if call.data.get("message") == "clear_notification"
        and call.data.get("data") == {"tag": tag}
    ]


@pytest.fixture
def now(freezer):
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


async def test_mobile_reminder_includes_action_buttons_and_tag(hass, now) -> None:
    await _setup(
        hass,
        _options(
            scopes={"mobile": MOBILE_SCOPE, "other": OTHER_SCOPE},
            default_scopes=["mobile", "other"],
        ),
    )
    mobile = async_mock_service(hass, "notify", "mobile_app_aidan")
    other = async_mock_service(hass, "notify", "other_service")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )

    assert len(mobile) == 1
    assert mobile[0].data["title"] == "Clean gutters"
    assert mobile[0].data["message"] == "Clean gutters was due 2026-12-28 11:00."
    assert mobile[0].data["data"] == {
        "tag": TAG,
        "actions": [
            {"action": "PERIODIC_TODO_DONE_clean_gutters", "title": "Done"},
            {"action": "PERIODIC_TODO_SNOOZE_clean_gutters", "title": "Snooze"},
        ],
    }

    assert len(other) == 1
    assert "data" not in other[0].data

    # Repeat reminders keep the same tag so the notification is replaced.
    now.move_to("2026-12-28T13:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(mobile) == 2
    assert mobile[1].data["data"]["tag"] == TAG
    assert len(mobile[1].data["data"]["actions"]) == 2


async def test_done_action_completes_task_and_clears_notification(
    hass, now
) -> None:
    await _setup(hass, _options())
    mobile = async_mock_service(hass, "notify", "mobile_app_aidan")
    completed = []
    hass.bus.async_listen(
        "periodic_todo_completed", lambda event: completed.append(event)
    )

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(mobile) == 1

    await _press(hass, "PERIODIC_TODO_DONE_clean_gutters")

    state = hass.states.get(SENSOR)
    assert state.state == "2027-01-28T12:00:00+00:00"
    assert state.attributes["completion_count"] == 1
    assert state.attributes["last_completed_at"] == "2026-12-28T12:00:00+00:00"
    assert state.attributes["notification_count"] == 0
    assert state.attributes["status"] == "ok"
    assert hass.states.get(OVERDUE).state == "off"
    assert len(completed) == 1
    assert completed[0].data["task_id"] == "clean_gutters"
    assert completed[0].data["completed_at"] == "2026-12-28T12:00:00+00:00"

    assert len(mobile) == 2
    assert mobile[1].data == {
        "message": "clear_notification",
        "data": {"tag": TAG},
    }

    # Actions for missing tasks are ignored without errors or calls.
    await _press(hass, "PERIODIC_TODO_DONE_missing_task")
    await _press(hass, "PERIODIC_TODO_SNOOZE_missing_task")
    await _press(hass, "SOME_OTHER_ACTION")
    assert len(mobile) == 2
    assert hass.states.get(SENSOR).attributes["completion_count"] == 1


async def test_snooze_action_uses_reminder_interval(hass, now) -> None:
    await _setup(hass, _options())
    mobile = async_mock_service(hass, "notify", "mobile_app_aidan")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
            "reminder_interval_minutes": 120,
        },
    )
    assert len(mobile) == 1

    await _press(hass, "PERIODIC_TODO_SNOOZE_clean_gutters")

    state = hass.states.get(SENSOR)
    assert state.attributes["status"] == "snoozed"
    assert state.attributes["snoozed_until"] == "2026-12-28T14:00:00+00:00"
    assert state.attributes["notification_count"] == 0
    assert state.attributes["last_notified_at"] is None
    assert state.attributes["completion_count"] == 0
    assert hass.states.get(OVERDUE).state == "off"
    assert len(mobile) == 2
    assert mobile[1].data == {
        "message": "clear_notification",
        "data": {"tag": TAG},
    }

    # Reminders resume at the snooze expiry with buttons still present.
    now.move_to("2026-12-28T14:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    state = hass.states.get(SENSOR)
    assert state.attributes["status"] == "due"
    assert state.attributes["notification_count"] == 1
    assert len(mobile) == 3
    assert mobile[2].data["data"]["tag"] == TAG
    assert mobile[2].data["data"]["actions"][0]["action"] == (
        "PERIODIC_TODO_DONE_clean_gutters"
    )


async def test_clear_notification_on_skip_disable_and_delete(hass, now) -> None:
    await _setup(hass, _options())
    mobile = async_mock_service(hass, "notify", "mobile_app_aidan")

    await _call(
        hass,
        "create",
        {
            "name": "Task skip",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    await _call(
        hass,
        "create",
        {
            "name": "Task disable",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    await _call(
        hass,
        "create",
        {
            "name": "Task delete",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len([c for c in mobile if c.data.get("message") != "clear_notification"]) == 3

    await _call(hass, "skip", {"task_id": "task_skip"})
    assert len(_clear_calls(mobile, "periodic_todo_task_skip")) == 1

    await _call(
        hass,
        "update",
        {"task_id": "task_disable", "enabled": False},
    )
    assert len(_clear_calls(mobile, "periodic_todo_task_disable")) == 1

    # Updating an already disabled task does not send another clear.
    before = len(mobile)
    await _call(
        hass,
        "update",
        {"task_id": "task_disable", "name": "Task disabled again"},
    )
    assert len(mobile) == before

    await _call(hass, "delete", {"task_id": "task_delete"})
    assert len(_clear_calls(mobile, "periodic_todo_task_delete")) == 1

    # Deleting a skipped task clears its notification tag again.
    await _call(hass, "delete", {"task_id": "task_skip"})
    assert len(_clear_calls(mobile, "periodic_todo_task_skip")) == 2
    assert len(mobile) == 7
