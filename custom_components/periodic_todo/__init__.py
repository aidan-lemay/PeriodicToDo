"""The Periodic ToDo integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PLATFORMS
from .manager import PeriodicTodoManager
from .notifications import ReminderEngine
from .services import async_setup_services

type PeriodicTodoConfigEntry = ConfigEntry[PeriodicTodoManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register services once for the integration domain."""
    async_setup_services(hass)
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
