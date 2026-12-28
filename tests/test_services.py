"""Tests for task services, sensors, persistence, and timers."""

from __future__ import annotations

import probatio as vol
import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import DOMAIN

SIX_MONTHS = {"type": "interval", "every": 6, "unit": "months"}
THIRTY_DAYS = {"type": "interval", "every": 30, "unit": "days"}

DUE_SENSOR = "sensor.periodic_todo_clean_gutters"
OVERDUE_SENSOR = "binary_sensor.periodic_todo_clean_gutters_overdue"
OVERDUE_COUNT = "sensor.periodic_todo_overdue_count"
NEXT_DUE = "sensor.periodic_todo_next_due"


async def _call(hass, service: str, data: dict) -> None:
    await hass.services.async_call(DOMAIN, service, data, blocking=True)
    await hass.async_block_till_done()


@pytest.fixture
def now(freezer):
    """Freeze time at a fixed instant."""
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


async def test_create_task_creates_entities_and_global_state(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        "create",
        {"name": "Clean gutters", "schedule": SIX_MONTHS},
    )

    state = hass.states.get(DUE_SENSOR)
    assert state is not None
    assert state.state == "2027-06-28T12:00:00+00:00"
    assert state.attributes["task_id"] == "clean_gutters"
    assert state.attributes["status"] == "ok"
    assert state.attributes["overdue"] is False
    assert state.attributes["schedule"] == SIX_MONTHS
    assert state.attributes["completion_count"] == 0
    assert state.attributes["last_completed_at"] is None
    assert state.attributes["friendly_name"] == "Periodic ToDo Clean gutters"

    overdue_sensor = hass.states.get(OVERDUE_SENSOR)
    assert overdue_sensor is not None
    assert overdue_sensor.state == "off"

    assert hass.states.get(OVERDUE_COUNT).state == "0"
    next_due = hass.states.get(NEXT_DUE)
    assert next_due.state == "2027-06-28T12:00:00+00:00"
    assert next_due.attributes["task_id"] == "clean_gutters"
    assert next_due.attributes["task_name"] == "Clean gutters"


async def test_create_generates_unique_ids_and_honors_overrides(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    await _call(
        hass,
        "create",
        {
            "name": "Gutters",
            "task_id": "gutters",
            "schedule": SIX_MONTHS,
            "first_due": "2026-12-30T09:00:00-05:00",
        },
    )

    assert hass.states.get("sensor.periodic_todo_clean_gutters_2") is not None
    gutters = hass.states.get("sensor.periodic_todo_gutters")
    assert gutters is not None
    assert gutters.state == "2026-12-30T14:00:00+00:00"


async def test_complete_restarts_timer_from_completion_time(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})

    now.move_to("2027-01-18T15:30:00+00:00")
    await _call(hass, "complete", {"task_id": "clean_gutters"})

    state = hass.states.get(DUE_SENSOR)
    assert state.state == "2027-07-18T15:30:00+00:00"
    assert state.attributes["last_completed_at"] == "2027-01-18T15:30:00+00:00"
    assert state.attributes["completion_count"] == 1
    assert state.attributes["status"] == "ok"
    assert hass.states.get(OVERDUE_SENSOR).state == "off"
    assert hass.states.get(OVERDUE_COUNT).state == "0"


async def test_complete_honors_backdated_completion(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    now.move_to("2027-01-18T15:30:00+00:00")

    await _call(
        hass,
        "complete",
        {"task_id": "clean_gutters", "completed_at": "2027-01-01T00:00:00+00:00"},
    )

    state = hass.states.get(DUE_SENSOR)
    assert state.state == "2027-07-01T00:00:00+00:00"
    assert state.attributes["last_completed_at"] == "2027-01-01T00:00:00+00:00"
    assert state.attributes["completion_count"] == 1


async def test_complete_rejects_future_completion(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "complete",
            {
                "task_id": "clean_gutters",
                "completed_at": "2026-12-29T00:00:00+00:00",
            },
        )
    assert exc_info.value.translation_key == "completion_in_future"


async def test_overdue_state_and_completion_clears_it(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": THIRTY_DAYS,
            "first_due": "2026-12-20T00:00:00+00:00",
        },
    )

    state = hass.states.get(DUE_SENSOR)
    assert state.attributes["status"] == "due"
    assert state.attributes["overdue"] is True
    assert hass.states.get(OVERDUE_SENSOR).state == "on"
    assert hass.states.get(OVERDUE_COUNT).state == "1"

    await _call(hass, "complete", {"task_id": "clean_gutters"})

    assert hass.states.get(DUE_SENSOR).state == "2027-01-27T12:00:00+00:00"
    assert hass.states.get(DUE_SENSOR).attributes["status"] == "ok"
    assert hass.states.get(OVERDUE_SENSOR).state == "off"
    assert hass.states.get(OVERDUE_COUNT).state == "0"


async def test_disabled_task_is_not_overdue_or_scheduled(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": THIRTY_DAYS,
            "first_due": "2026-12-20T00:00:00+00:00",
            "enabled": False,
        },
    )

    state = hass.states.get(DUE_SENSOR)
    assert state.attributes["status"] == "disabled"
    assert state.attributes["overdue"] is False
    assert hass.states.get(OVERDUE_SENSOR).state == "off"
    assert hass.states.get(OVERDUE_COUNT).state == "0"
    assert hass.states.get(NEXT_DUE).state == "unknown"


async def test_update_recalculates_schedule_and_allows_due_override(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    now.move_to("2027-01-18T15:30:00+00:00")
    await _call(hass, "complete", {"task_id": "clean_gutters"})

    await _call(
        hass,
        "update",
        {"task_id": "clean_gutters", "schedule": {"type": "interval", "every": 90, "unit": "days"}},
    )
    assert hass.states.get(DUE_SENSOR).state == "2027-04-18T15:30:00+00:00"

    await _call(
        hass,
        "update",
        {
            "task_id": "clean_gutters",
            "due_at": "2027-02-01T09:00:00-05:00",
            "name": "Clean house gutters",
        },
    )
    state = hass.states.get(DUE_SENSOR)
    assert state.state == "2027-02-01T14:00:00+00:00"
    assert state.attributes["friendly_name"] == "Periodic ToDo Clean house gutters"


async def test_update_schedule_for_never_completed_task_uses_creation_time(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    await _call(
        hass,
        "update",
        {
            "task_id": "clean_gutters",
            "schedule": {"type": "interval", "every": 2, "unit": "weeks"},
        },
    )
    assert hass.states.get(DUE_SENSOR).state == "2027-01-11T12:00:00+00:00"


async def test_update_validation_errors(hass, setup_integration, now) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "update", {"task_id": "clean_gutters"})
    assert exc_info.value.translation_key == "no_changes"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "update", {"task_id": "missing", "name": "x"})
    assert exc_info.value.translation_key == "task_not_found"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "create", {"name": "  ", "schedule": SIX_MONTHS})
    assert exc_info.value.translation_key == "invalid_name"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "create",
            {"name": "Other", "task_id": "clean_gutters", "schedule": SIX_MONTHS},
        )
    assert exc_info.value.translation_key == "task_exists"

    with pytest.raises(vol.Invalid):
        await _call(
            hass,
            "create",
            {"name": "Bad", "schedule": {"type": "interval", "every": 0, "unit": "days"}},
        )

    with pytest.raises(vol.Invalid):
        await _call(
            hass,
            "create",
            {"name": "Bad", "task_id": "Bad ID", "schedule": SIX_MONTHS},
        )


async def test_delete_removes_task_entities_and_registry_entries(
    hass, setup_integration, now
) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    await _call(hass, "create", {"name": "Change filter", "schedule": SIX_MONTHS})
    assert hass.states.get(DUE_SENSOR) is not None

    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{setup_integration.entry_id}_clean_gutters_due")
    assert entity_id == DUE_SENSOR
    overdue_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{setup_integration.entry_id}_clean_gutters_overdue"
    )
    assert overdue_id == OVERDUE_SENSOR

    await _call(hass, "delete", {"task_id": "clean_gutters"})

    assert hass.states.get(DUE_SENSOR) is None
    assert hass.states.get(OVERDUE_SENSOR) is None
    assert registry.async_get(DUE_SENSOR) is None
    assert registry.async_get(OVERDUE_SENSOR) is None
    assert hass.states.get("sensor.periodic_todo_change_filter") is not None
    assert hass.states.get(NEXT_DUE).attributes["task_id"] == "change_filter"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "delete", {"task_id": "clean_gutters"})
    assert exc_info.value.translation_key == "task_not_found"


async def test_tasks_persist_across_reload(hass, setup_integration, now) -> None:
    await _call(hass, "create", {"name": "Clean gutters", "schedule": SIX_MONTHS})
    now.move_to("2027-01-18T15:30:00+00:00")
    await _call(hass, "complete", {"task_id": "clean_gutters"})

    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_setup(setup_integration.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(DUE_SENSOR)
    assert state is not None
    assert state.state == "2027-07-18T15:30:00+00:00"
    assert state.attributes["last_completed_at"] == "2027-01-18T15:30:00+00:00"
    assert state.attributes["completion_count"] == 1
    assert hass.states.get(OVERDUE_SENSOR).state == "off"


async def test_entities_flip_when_due_time_passes(
    hass, setup_integration, now
) -> None:
    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": {"type": "interval", "every": 1, "unit": "days"},
            "first_due": "2026-12-28T13:00:00+00:00",
        },
    )
    assert hass.states.get(OVERDUE_SENSOR).state == "off"
    assert hass.states.get(OVERDUE_COUNT).state == "0"

    now.move_to("2026-12-28T14:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(DUE_SENSOR).attributes["status"] == "due"
    assert hass.states.get(DUE_SENSOR).attributes["overdue"] is True
    assert hass.states.get(OVERDUE_SENSOR).state == "on"
    assert hass.states.get(OVERDUE_COUNT).state == "1"
