"""Tests for the calendar and to-do list entities."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import ServiceValidationError

from .conftest import DOMAIN

MONTHLY = {"type": "interval", "every": 1, "unit": "months"}

CALENDAR = "calendar.periodic_todo"
TODO = "todo.periodic_todo"


async def _call(hass, domain: str, service: str, data: dict, *, response: bool = False):
    result = await hass.services.async_call(
        domain, service, data, blocking=True, return_response=response
    )
    await hass.async_block_till_done()
    return result


@pytest.fixture
def now(freezer):
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


async def test_calendar_lists_enabled_task_due_events(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-29T09:00:00+00:00",
        },
    )
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Replace filter",
            "schedule": MONTHLY,
            "first_due": "2026-12-27T08:00:00+00:00",
        },
    )
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Disabled task",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T10:00:00+00:00",
            "enabled": False,
        },
    )

    state = hass.states.get(CALENDAR)
    assert state is not None
    assert state.state == "on"
    assert state.attributes["friendly_name"] == "Periodic ToDo"
    assert state.attributes["message"] == "Replace filter"
    assert state.attributes["start_time"] == "2026-12-27 08:00:00"
    assert state.attributes["end_time"] == "2026-12-28 13:00:00"

    result = await _call(
        hass,
        "calendar",
        "get_events",
        {
            "entity_id": CALENDAR,
            "start_date_time": "2026-12-26T00:00:00+00:00",
            "end_date_time": "2026-12-31T00:00:00+00:00",
        },
        response=True,
    )
    events = result[CALENDAR]["events"]
    assert [event["summary"] for event in events] == [
        "Replace filter",
        "Clean gutters",
    ]
    overdue, upcoming = events
    assert overdue["start"] == "2026-12-27T08:00:00+00:00"
    assert overdue["end"] == "2026-12-28T13:00:00+00:00"
    assert "Status: due" in overdue["description"]
    assert upcoming["start"] == "2026-12-29T09:00:00+00:00"
    assert upcoming["end"] == "2026-12-29T10:00:00+00:00"
    assert "Status: ok" in upcoming["description"]

    # Querying a past-only window clips events to the requested range.
    past = await _call(
        hass,
        "calendar",
        "get_events",
        {
            "entity_id": CALENDAR,
            "start_date_time": "2026-12-27T08:30:00+00:00",
            "end_date_time": "2026-12-27T09:00:00+00:00",
        },
        response=True,
    )
    past_events = past[CALENDAR]["events"]
    assert len(past_events) == 1
    assert past_events[0]["summary"] == "Replace filter"
    assert past_events[0]["end"] == "2026-12-27T09:00:00+00:00"

    # Completing the overdue task removes its old event and advances the due date.
    await _call(hass, DOMAIN, "complete", {"task_id": "replace_filter"})
    state = hass.states.get(CALENDAR)
    assert state.state == "off"
    assert state.attributes["message"] == "Clean gutters"

    await _call(hass, DOMAIN, "delete", {"task_id": "clean_gutters"})
    state = hass.states.get(CALENDAR)
    assert state.state == "off"
    assert state.attributes["message"] == "Replace filter"
    assert state.attributes["start_time"] == "2027-01-28 12:00:00"


async def test_todo_list_lists_enabled_tasks_and_completes(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-29T09:00:00+00:00",
        },
    )
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Replace filter",
            "schedule": MONTHLY,
            "first_due": "2026-12-27T08:00:00+00:00",
        },
    )
    await _call(
        hass,
        DOMAIN,
        "create",
        {
            "name": "Disabled task",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T10:00:00+00:00",
            "enabled": False,
        },
    )

    state = hass.states.get(TODO)
    assert state is not None
    assert state.state == "2"
    assert state.attributes["friendly_name"] == "Periodic ToDo"

    result = await _call(
        hass, "todo", "get_items", {"entity_id": TODO}, response=True
    )
    items = result[TODO]["items"]
    assert [item["uid"] for item in items] == [
        "replace_filter",
        "clean_gutters",
    ]
    overdue, upcoming = items
    assert overdue["summary"] == "Replace filter"
    assert overdue["status"] == "needs_action"
    assert overdue["due"] == "2026-12-27T08:00:00+00:00"
    assert "Status: due" in overdue["description"]
    assert upcoming["due"] == "2026-12-29T09:00:00+00:00"
    assert "Status: ok" in upcoming["description"]

    # Checking an item completes the task and restarts its timer.
    await _call(
        hass,
        "todo",
        "update_item",
        {"entity_id": TODO, "item": "replace_filter", "status": "completed"},
    )
    task = hass.states.get("sensor.periodic_todo_replace_filter")
    assert task.attributes["completion_count"] == 1
    assert task.attributes["last_completed_at"] == "2026-12-28T12:00:00+00:00"
    assert task.state == "2027-01-28T12:00:00+00:00"

    result = await _call(
        hass, "todo", "get_items", {"entity_id": TODO}, response=True
    )
    items = result[TODO]["items"]
    by_uid = {item["uid"]: item for item in items}
    assert by_uid["replace_filter"]["status"] == "needs_action"
    assert by_uid["replace_filter"]["due"] == "2027-01-28T12:00:00+00:00"
    assert "Completed 1 times" in by_uid["replace_filter"]["description"]
    assert [item["uid"] for item in items] == [
        "clean_gutters",
        "replace_filter",
    ]

    # Renaming an item renames the task.
    await _call(
        hass,
        "todo",
        "update_item",
        {"entity_id": TODO, "item": "clean_gutters", "rename": "Gutters"},
    )
    state = hass.states.get("sensor.periodic_todo_clean_gutters")
    assert state is not None
    result = await _call(
        hass, "todo", "get_items", {"entity_id": TODO}, response=True
    )
    by_uid = {item["uid"]: item for item in result[TODO]["items"]}
    assert by_uid["clean_gutters"]["summary"] == "Gutters"

    # Unsupported item creation is rejected by the todo component.
    with pytest.raises(ServiceValidationError):
        await _call(
            hass,
            "todo",
            "add_item",
            {"entity_id": TODO, "item": "New task"},
        )

    # Deleting a task removes its item.
    await _call(hass, DOMAIN, "delete", {"task_id": "clean_gutters"})
    result = await _call(
        hass, "todo", "get_items", {"entity_id": TODO}, response=True
    )
    assert [item["uid"] for item in result[TODO]["items"]] == ["replace_filter"]
    assert hass.states.get(TODO).state == "1"
