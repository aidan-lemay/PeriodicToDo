"""WebSocket API and sidebar panel registration for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import probatio as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME, SIGNAL_TASKS_CHANGED
from .entity import is_overdue, task_status
from .manager import (
    PeriodicTodoManager,
    get_loaded_manager,
    validate_task_id,
)
from .models import datetime_to_iso
from .notifications import (
    effective_quiet_hours,
    next_notification_at,
    normalize_max_reminders,
    normalize_minutes,
    normalize_options,
    normalize_quiet_hours,
    normalize_reminder_interval_minutes,
    normalize_scopes_list,
)
from .schedule import normalize_schedule

PANEL_URL_PATH = DOMAIN
PANEL_STATIC_URL = f"/{DOMAIN}_static"
PANEL_JS_FILE = "periodic-todo-panel.js"
PANEL_ELEMENT = "periodic-todo-panel"
PANEL_DIR = Path(__file__).parent / "frontend"

DATA_WS_REGISTERED = f"{DOMAIN}_ws_registered"
DATA_STATIC_REGISTERED = f"{DOMAIN}_static_registered"

_DATETIME = vol.Any(datetime, str)

_CREATE_OPTIONAL = {
    vol.Optional("task_id"): validate_task_id,
    vol.Optional("first_due"): _DATETIME,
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
    vol.Optional("due_at"): _DATETIME,
    vol.Optional("scopes"): normalize_scopes_list,
    vol.Optional("reminder_interval_minutes"): normalize_reminder_interval_minutes,
    vol.Optional("max_reminders"): normalize_max_reminders,
    vol.Optional("quiet_hours"): normalize_quiet_hours,
}


def build_snapshot(hass: HomeAssistant, manager: PeriodicTodoManager) -> dict[str, Any]:
    """Return tasks and options for the panel."""
    now = dt_util.utcnow()
    tasks = []
    for task in manager.tasks():
        next_at = next_notification_at(task, manager.options, manager.tz, now)
        data = task.as_dict()
        data.update(
            {
                "status": task_status(task, now),
                "overdue": is_overdue(task, now),
                "next_notification_at": (
                    datetime_to_iso(next_at) if next_at is not None else None
                ),
                "quiet_hours_effective": effective_quiet_hours(
                    task, manager.options
                ),
            }
        )
        tasks.append(data)
    return {
        "tasks": tasks,
        "options": manager.options,
        "time_zone": str(manager.tz),
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/snapshot"}
)
@websocket_api.require_admin
@callback
def websocket_snapshot(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the current tasks and options."""
    manager = get_loaded_manager(hass)
    connection.send_result(msg["id"], build_snapshot(hass, manager))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@websocket_api.require_admin
@callback
def websocket_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Notify the client whenever tasks or options change."""

    @callback
    def forward_update(*_: Any) -> None:
        connection.send_event(msg["id"], {"event": "updated"})

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_TASKS_CHANGED, forward_update
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save_options",
        vol.Required("options"): dict,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_save_options(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Validate and save scopes and defaults, then reload the entry."""
    manager = get_loaded_manager(hass)
    entry = manager.entry
    try:
        options = normalize_options(msg["options"])
    except vol.Invalid as err:
        raise ServiceValidationError(f"Invalid options: {err}") from err

    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_reload(entry.entry_id)
    async_dispatcher_send(hass, SIGNAL_TASKS_CHANGED)
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/create_task",
        vol.Required("name"): str,
        vol.Required("schedule"): normalize_schedule,
        **_CREATE_OPTIONAL,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_create_task(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create a task from the panel."""
    manager = get_loaded_manager(hass)
    task = await manager.async_create_task(
        name=msg["name"],
        schedule=msg["schedule"],
        task_id=msg.get("task_id"),
        first_due=msg.get("first_due"),
        enabled=msg.get("enabled", True),
        scopes=msg.get("scopes"),
        reminder_interval_minutes=msg.get("reminder_interval_minutes"),
        max_reminders=msg.get("max_reminders"),
        quiet_hours=msg.get("quiet_hours"),
    )
    connection.send_result(msg["id"], {"task_id": task.id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/update_task",
        vol.Required("task_id"): validate_task_id,
        **_UPDATE_OPTIONAL,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_update_task(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update a task from the panel."""
    manager = get_loaded_manager(hass)
    kwargs = {
        key: msg[key]
        for key in (
            "name",
            "schedule",
            "enabled",
            "due_at",
            "scopes",
            "reminder_interval_minutes",
            "max_reminders",
            "quiet_hours",
        )
        if key in msg
    }
    await manager.async_update_task(msg["task_id"], **kwargs)
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/delete_task",
        vol.Required("task_id"): validate_task_id,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_delete_task(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a task from the panel."""
    manager = get_loaded_manager(hass)
    await manager.async_delete_task(msg["task_id"])
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/complete_task",
        vol.Required("task_id"): validate_task_id,
        vol.Optional("completed_at"): _DATETIME,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_complete_task(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Complete a task from the panel."""
    manager = get_loaded_manager(hass)
    await manager.async_complete_task(
        msg["task_id"], completed_at=msg.get("completed_at")
    )
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/snooze_task",
        vol.Required("task_id"): validate_task_id,
        vol.Optional("until"): _DATETIME,
        vol.Optional("minutes"): normalize_minutes,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_snooze_task(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Snooze a task from the panel."""
    manager = get_loaded_manager(hass)
    await manager.async_snooze_task(
        msg["task_id"],
        until=msg.get("until"),
        minutes=msg.get("minutes"),
    )
    connection.send_result(msg["id"], {"ok": True})


@callback
def async_register_websocket_api(hass: HomeAssistant) -> None:
    """Register panel WebSocket commands once."""
    if hass.data.get(DATA_WS_REGISTERED):
        return
    for handler in (
        websocket_snapshot,
        websocket_subscribe,
        websocket_save_options,
        websocket_create_task,
        websocket_update_task,
        websocket_delete_task,
        websocket_complete_task,
        websocket_snooze_task,
    ):
        websocket_api.async_register_command(hass, handler)
    hass.data[DATA_WS_REGISTERED] = True


async def async_register_panel(hass: HomeAssistant) -> None:
    """Serve the panel script and add the sidebar entry."""
    if not hass.data.get(DATA_STATIC_REGISTERED) and hass.http is not None:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(PANEL_STATIC_URL, str(PANEL_DIR), False)]
        )
        hass.data[DATA_STATIC_REGISTERED] = True

    if frontend.async_panel_exists(hass, PANEL_URL_PATH):
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        sidebar_title=NAME,
        sidebar_icon="mdi:calendar-check",
        module_url=f"{PANEL_STATIC_URL}/{PANEL_JS_FILE}",
        config={"title": NAME},
        require_admin=True,
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the sidebar panel (used when the config entry is removed)."""
    if frontend.async_panel_exists(hass, PANEL_URL_PATH):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
