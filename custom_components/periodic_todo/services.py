"""Service registration for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime

import probatio as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback

from .const import DOMAIN
from .manager import PeriodicTodoManager, validate_task_id, validation_error
from .schedule import normalize_schedule

DATETIME_ARG = vol.Any(datetime, str)

CREATE_SCHEMA = vol.Schema(
    {
        vol.Required("name"): str,
        vol.Required("schedule"): normalize_schedule,
        vol.Optional("task_id"): validate_task_id,
        vol.Optional("first_due"): DATETIME_ARG,
        vol.Optional("enabled", default=True): bool,
    }
)

UPDATE_SCHEMA = vol.Schema(
    {
        vol.Required("task_id"): validate_task_id,
        vol.Optional("name"): str,
        vol.Optional("schedule"): normalize_schedule,
        vol.Optional("enabled"): bool,
        vol.Optional("due_at"): DATETIME_ARG,
    }
)

TASK_ID_SCHEMA = vol.Schema({vol.Required("task_id"): validate_task_id})

COMPLETE_SCHEMA = vol.Schema(
    {
        vol.Required("task_id"): validate_task_id,
        vol.Optional("completed_at"): DATETIME_ARG,
    }
)


def _get_manager(hass: HomeAssistant) -> PeriodicTodoManager:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            manager = getattr(entry, "runtime_data", None)
            if isinstance(manager, PeriodicTodoManager):
                return manager
    raise validation_error("not_loaded")


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register Periodic ToDo services."""
    if hass.services.has_service(DOMAIN, "create"):
        return

    async def _async_create(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        await manager.async_create_task(
            name=call.data["name"],
            schedule=call.data["schedule"],
            task_id=call.data.get("task_id"),
            first_due=call.data.get("first_due"),
            enabled=call.data["enabled"],
        )

    async def _async_update(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        kwargs = {}
        for key in ("name", "schedule", "enabled", "due_at"):
            if key in call.data:
                kwargs[key] = call.data[key]
        await manager.async_update_task(call.data["task_id"], **kwargs)

    async def _async_delete(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        await manager.async_delete_task(call.data["task_id"])

    async def _async_complete(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        await manager.async_complete_task(
            call.data["task_id"], completed_at=call.data.get("completed_at")
        )

    hass.services.async_register(
        DOMAIN, "create", _async_create, schema=CREATE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, "update", _async_update, schema=UPDATE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, "delete", _async_delete, schema=TASK_ID_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, "complete", _async_complete, schema=COMPLETE_SCHEMA
    )
