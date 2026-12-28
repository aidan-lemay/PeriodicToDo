"""Service registration for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime

import probatio as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback

from .const import DOMAIN
from .manager import PeriodicTodoManager, validate_task_id, validation_error
from .notifications import (
    normalize_max_reminders,
    normalize_minutes,
    normalize_quiet_hours,
    normalize_reminder_interval_minutes,
    normalize_scopes_list,
)
from .schedule import normalize_schedule

DATETIME_ARG = vol.Any(datetime, str)

_CREATE_OPTIONAL = {
    vol.Optional("task_id"): validate_task_id,
    vol.Optional("first_due"): DATETIME_ARG,
    vol.Optional("enabled", default=True): bool,
    vol.Optional("scopes"): normalize_scopes_list,
    vol.Optional("reminder_interval_minutes"): normalize_reminder_interval_minutes,
    vol.Optional("max_reminders"): normalize_max_reminders,
    vol.Optional("quiet_hours"): normalize_quiet_hours,
}

_UPDATE_OPTIONAL = {
    vol.Optional("name"): str,
    vol.Optional("schedule"): normalize_schedule,
    vol.Optional("enabled"): bool,
    vol.Optional("due_at"): DATETIME_ARG,
    vol.Optional("scopes"): normalize_scopes_list,
    vol.Optional("reminder_interval_minutes"): normalize_reminder_interval_minutes,
    vol.Optional("max_reminders"): normalize_max_reminders,
    vol.Optional("quiet_hours"): normalize_quiet_hours,
}

CREATE_SCHEMA = vol.Schema(
    {
        vol.Required("name"): str,
        vol.Required("schedule"): normalize_schedule,
        **_CREATE_OPTIONAL,
    }
)

UPDATE_SCHEMA = vol.Schema(
    {
        vol.Required("task_id"): validate_task_id,
        **_UPDATE_OPTIONAL,
    }
)

TASK_ID_SCHEMA = vol.Schema({vol.Required("task_id"): validate_task_id})

COMPLETE_SCHEMA = vol.Schema(
    {
        vol.Required("task_id"): validate_task_id,
        vol.Optional("completed_at"): DATETIME_ARG,
    }
)

SNOOZE_SCHEMA = vol.Schema(
    {
        vol.Required("task_id"): validate_task_id,
        vol.Optional("until"): DATETIME_ARG,
        vol.Optional("minutes"): normalize_minutes,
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
            scopes=call.data.get("scopes"),
            reminder_interval_minutes=call.data.get("reminder_interval_minutes"),
            max_reminders=call.data.get("max_reminders"),
            quiet_hours=call.data.get("quiet_hours"),
        )

    async def _async_update(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        kwargs = {}
        for key in (
            "name",
            "schedule",
            "enabled",
            "due_at",
            "scopes",
            "reminder_interval_minutes",
            "max_reminders",
            "quiet_hours",
        ):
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

    async def _async_snooze(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        await manager.async_snooze_task(
            call.data["task_id"],
            until=call.data.get("until"),
            minutes=call.data.get("minutes"),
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
    hass.services.async_register(
        DOMAIN, "snooze", _async_snooze, schema=SNOOZE_SCHEMA
    )
