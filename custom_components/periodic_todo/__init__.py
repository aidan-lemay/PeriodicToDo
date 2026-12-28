"""The Periodic ToDo integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PLATFORMS, SIGNAL_TASKS_CHANGED
from .manager import PeriodicTodoManager, get_loaded_manager
from .mobile_actions import (
    ACTION_COMPLETE,
    DATA_MOBILE_ACTION_LISTENER,
    MOBILE_APP_NOTIFICATION_ACTION,
    parse_mobile_action,
)
from .notifications import ReminderEngine
from .services import async_setup_services
from .websocket_api import (
    async_register_panel,
    async_register_websocket_api,
    async_remove_panel,
)

type PeriodicTodoConfigEntry = ConfigEntry[PeriodicTodoManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def _async_handle_mobile_action(
    hass: HomeAssistant, data: dict
) -> None:
    """Handle a Companion app notification button press."""
    parsed = parse_mobile_action(data.get("action"))
    if parsed is None:
        return
    kind, task_id = parsed
    if not task_id:
        return
    try:
        manager = get_loaded_manager(hass)
    except ServiceValidationError:
        return
    task = manager.get_task_or_none(task_id)
    if task is None:
        return
    try:
        if kind == ACTION_COMPLETE:
            await manager.async_complete_task(task_id)
        else:
            await manager.async_snooze_task(
                task_id, minutes=task.reminder_interval_minutes
            )
    except ServiceValidationError:
        return


@callback
def _async_register_mobile_action_listener(hass: HomeAssistant) -> None:
    """Listen once for Companion app notification actions."""
    if hass.data.get(DATA_MOBILE_ACTION_LISTENER):
        return
    hass.data[DATA_MOBILE_ACTION_LISTENER] = True

    @callback
    def _handle_event(event: Event) -> None:
        hass.async_create_task(_async_handle_mobile_action(hass, event.data))

    hass.bus.async_listen(MOBILE_APP_NOTIFICATION_ACTION, _handle_event)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register services, WebSocket commands, panel, and action listener."""
    async_setup_services(hass)
    async_register_websocket_api(hass)
    _async_register_mobile_action_listener(hass)
    await async_register_panel(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PeriodicTodoConfigEntry) -> bool:
    """Set up Periodic ToDo from a config entry."""
    manager = PeriodicTodoManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    engine = ReminderEngine(hass, manager)
    manager.reminder_engine = engine
    await engine.async_start()
    await async_register_panel(hass)
    async_dispatcher_send(hass, SIGNAL_TASKS_CHANGED)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: PeriodicTodoConfigEntry
) -> bool:
    """Unload a config entry."""
    manager = entry.runtime_data
    if manager.reminder_engine is not None:
        manager.reminder_engine.async_stop()
        manager.reminder_engine = None
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: PeriodicTodoConfigEntry) -> None:
    """Remove the sidebar panel when the config entry is deleted."""
    async_remove_panel(hass)
