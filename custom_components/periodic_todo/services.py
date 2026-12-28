"""Service registration for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime

import probatio as vol
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)

from .const import DOMAIN
from .manager import PeriodicTodoManager, get_loaded_manager, validate_task_id
from .notifications import (
    normalize_max_reminders,
    normalize_minutes,
    normalize_quiet_hours,
    normalize_reminder_interval_minutes,
    normalize_scopes_list,
)
from .schedule import normalize_schedule
from .views import build_snapshot, task_view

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

LIST_SCHEMA = vol.Schema({})


def _task_response(manager: PeriodicTodoManager, task) -> dict:
    """Return a service response for a single task."""
    return {"task": task_view(task, manager.options, manager.tz)}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register Periodic ToDo services."""
    if hass.services.has_service(DOMAIN, "create"):
        return

    async def _async_create(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        task = await manager.async_create_task(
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
        return _task_response(manager, task)

    async def _async_update(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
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
        task = await manager.async_update_task(call.data["task_id"], **kwargs)
        return _task_response(manager, task)

    async def _async_delete(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        task_id = call.data["task_id"]
        await manager.async_delete_task(task_id)
        return {"task_id": task_id, "deleted": True}

    async def _async_complete(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        task = await manager.async_complete_task(
            call.data["task_id"], completed_at=call.data.get("completed_at")
        )
        return _task_response(manager, task)

    async def _async_snooze(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        task = await manager.async_snooze_task(
            call.data["task_id"],
            until=call.data.get("until"),
            minutes=call.data.get("minutes"),
        )
        return _task_response(manager, task)

    async def _async_skip(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        task = await manager.async_skip_task(call.data["task_id"])
        return _task_response(manager, task)

    async def _async_list(call: ServiceCall) -> ServiceResponse:
        manager = get_loaded_manager(hass)
        return build_snapshot(hass, manager)

    for name, handler, schema, response in (
        ("create", _async_create, CREATE_SCHEMA, SupportsResponse.OPTIONAL),
        ("update", _async_update, UPDATE_SCHEMA, SupportsResponse.OPTIONAL),
        ("delete", _async_delete, TASK_ID_SCHEMA, SupportsResponse.OPTIONAL),
        ("complete", _async_complete, COMPLETE_SCHEMA, SupportsResponse.OPTIONAL),
        ("snooze", _async_snooze, SNOOZE_SCHEMA, SupportsResponse.OPTIONAL),
        ("skip", _async_skip, TASK_ID_SCHEMA, SupportsResponse.OPTIONAL),
        ("list", _async_list, LIST_SCHEMA, SupportsResponse.ONLY),
    ):
        hass.services.async_register(
            DOMAIN,
            name,
            handler,
            schema=schema,
            supports_response=response,
        )
