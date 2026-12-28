"""Binary sensor platform for Periodic ToDo."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_TASKS_CHANGED
from .entity import PeriodicTodoTaskEntity
from .manager import PeriodicTodoManager
from .models import datetime_to_iso
from .status import is_overdue, overdue_boundary


class PeriodicTodoOverdueSensor(PeriodicTodoTaskEntity, BinarySensorEntity):
    """On when a task is enabled and its due time has passed."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self, manager: PeriodicTodoManager, entry: ConfigEntry, task_id: str
    ) -> None:
        super().__init__(manager, entry, task_id, "overdue")

    @property
    def name(self) -> str | None:
        task = self.task
        return f"{task.name} overdue" if task is not None else None

    @property
    def is_on(self) -> bool | None:
        task = self.task
        return is_overdue(task) if task is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = self.task
        if task is None:
            return {}
        return {
            "task_id": task.id,
            "enabled": task.enabled,
            "due_at": datetime_to_iso(task.due_at),
            "snoozed_until": (
                datetime_to_iso(task.snoozed_until)
                if task.snoozed_until is not None
                else None
            ),
            "last_completed_at": (
                datetime_to_iso(task.last_completed_at)
                if task.last_completed_at is not None
                else None
            ),
        }

    @callback
    def _next_boundary(self) -> datetime | None:
        task = self.task
        if task is None:
            return None
        return overdue_boundary(task, dt_util.utcnow())


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Periodic ToDo overdue binary sensors."""
    manager: PeriodicTodoManager = entry.runtime_data
    task_entities: dict[str, PeriodicTodoOverdueSensor] = {
        task.id: PeriodicTodoOverdueSensor(manager, entry, task.id)
        for task in manager.tasks()
    }
    if task_entities:
        async_add_entities(list(task_entities.values()))

    reconcile_lock = asyncio.Lock()

    async def _reconcile() -> None:
        async with reconcile_lock:
            current_ids = {task.id for task in manager.tasks()}
            registry = er.async_get(hass)
            for task_id in list(task_entities):
                if task_id in current_ids:
                    continue
                entity = task_entities.pop(task_id)
                entity_id = entity.entity_id
                if entity_id is not None:
                    registry.async_remove(entity_id)
                await entity.async_remove()

            new_entities = [
                PeriodicTodoOverdueSensor(manager, entry, task.id)
                for task in manager.tasks()
                if task.id not in task_entities
            ]
            if new_entities:
                for entity in new_entities:
                    task_entities[entity.task_id] = entity
                async_add_entities(new_entities)

    @callback
    def _handle_tasks_changed() -> None:
        hass.async_create_task(_reconcile())

    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_TASKS_CHANGED, _handle_tasks_changed)
    )
