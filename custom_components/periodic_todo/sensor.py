"""Sensor platform for Periodic ToDo."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_TASKS_CHANGED
from .entity import (
    PeriodicTodoGlobalEntity,
    PeriodicTodoTaskEntity,
    is_overdue,
    overdue_boundary,
    task_status,
)
from .manager import PeriodicTodoManager
from .models import Task, datetime_to_iso
from .notifications import effective_quiet_hours, next_notification_at


class PeriodicTodoDueSensor(PeriodicTodoTaskEntity, SensorEntity):
    """Due timestamp for a single task."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self, manager: PeriodicTodoManager, entry: ConfigEntry, task_id: str
    ) -> None:
        super().__init__(manager, entry, task_id, "due")

    @property
    def name(self) -> str | None:
        task = self.task
        return task.name if task is not None else None

    @property
    def native_value(self) -> datetime | None:
        task = self.task
        return task.due_at if task is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = self.task
        if task is None:
            return {}
        options = self._manager.options
        next_notification = next_notification_at(task, options, self._manager.tz)
        return {
            "task_id": task.id,
            "schedule": task.schedule,
            "enabled": task.enabled,
            "status": task_status(task),
            "overdue": is_overdue(task),
            "last_completed_at": (
                datetime_to_iso(task.last_completed_at)
                if task.last_completed_at is not None
                else None
            ),
            "completion_count": task.completion_count,
            "created_at": datetime_to_iso(task.created_at),
            "scopes": list(task.scopes),
            "reminder_interval_minutes": task.reminder_interval_minutes,
            "max_reminders": task.max_reminders,
            "quiet_hours": effective_quiet_hours(task, options),
            "snoozed_until": (
                datetime_to_iso(task.snoozed_until)
                if task.snoozed_until is not None
                else None
            ),
            "last_notified_at": (
                datetime_to_iso(task.last_notified_at)
                if task.last_notified_at is not None
                else None
            ),
            "notification_count": task.notification_count,
            "next_notification_at": (
                datetime_to_iso(next_notification)
                if next_notification is not None
                else None
            ),
        }

    @callback
    def _next_boundary(self) -> datetime | None:
        task = self.task
        if task is None or not task.enabled:
            return None
        now = dt_util.utcnow()
        boundaries = [
            point
            for point in (task.due_at, task.snoozed_until)
            if point is not None and point > now
        ]
        return min(boundaries) if boundaries else None


class OverdueCountSensor(PeriodicTodoGlobalEntity, SensorEntity):
    """Number of enabled tasks that are due or overdue."""

    _attr_name = "Overdue count"
    _attr_icon = "mdi:alert-circle-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager: PeriodicTodoManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "overdue_count")

    @property
    def native_value(self) -> int:
        now = dt_util.utcnow()
        return sum(1 for task in self._manager.tasks() if is_overdue(task, now))

    @callback
    def _next_boundary(self) -> datetime | None:
        now = dt_util.utcnow()
        boundaries = [
            boundary
            for task in self._manager.tasks()
            if (boundary := overdue_boundary(task, now)) is not None
        ]
        return min(boundaries) if boundaries else None


class NextDueSensor(PeriodicTodoGlobalEntity, SensorEntity):
    """Earliest due timestamp among enabled tasks."""

    _attr_name = "Next due"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-arrow-right"

    def __init__(self, manager: PeriodicTodoManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "next_due")

    def _next_task(self) -> Task | None:
        return next((task for task in self._manager.tasks() if task.enabled), None)

    @property
    def native_value(self) -> datetime | None:
        task = self._next_task()
        return task.due_at if task is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = self._next_task()
        if task is None:
            return {}
        return {
            "task_id": task.id,
            "task_name": task.name,
            "overdue": is_overdue(task),
        }


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Periodic ToDo sensors."""
    manager: PeriodicTodoManager = entry.runtime_data
    task_entities: dict[str, PeriodicTodoDueSensor] = {
        task.id: PeriodicTodoDueSensor(manager, entry, task.id)
        for task in manager.tasks()
    }
    async_add_entities(
        [
            *task_entities.values(),
            OverdueCountSensor(manager, entry),
            NextDueSensor(manager, entry),
        ]
    )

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
                PeriodicTodoDueSensor(manager, entry, task.id)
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
