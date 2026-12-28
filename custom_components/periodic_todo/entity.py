"""Base entities and status helpers for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME, SIGNAL_TASKS_CHANGED
from .manager import PeriodicTodoManager
from .models import Task


def is_snoozed(task: Task, now: datetime | None = None) -> bool:
    """Return whether a task has a snooze window covering the current time."""
    now = now or dt_util.utcnow()
    return task.snoozed_until is not None and task.snoozed_until > now


def is_overdue(task: Task, now: datetime | None = None) -> bool:
    """Return whether an enabled, non-snoozed task is due or overdue."""
    now = now or dt_util.utcnow()
    return task.enabled and task.due_at <= now and not is_snoozed(task, now)


def task_status(task: Task, now: datetime | None = None) -> str:
    """Return the task status used by sensor attributes."""
    now = now or dt_util.utcnow()
    if not task.enabled:
        return "disabled"
    if task.due_at > now:
        return "ok"
    if is_snoozed(task, now):
        return "snoozed"
    return "due"


def overdue_boundary(task: Task, now: datetime) -> datetime | None:
    """Return when a task next flips between overdue and not overdue."""
    if not task.enabled:
        return None
    snoozed_until = task.snoozed_until
    if task.due_at > now:
        if snoozed_until is not None and snoozed_until > task.due_at:
            return snoozed_until
        return task.due_at
    if snoozed_until is not None and snoozed_until > now:
        return snoozed_until
    return None


class PeriodicTodoBaseEntity(Entity):
    """Shared device info, signal handling, and boundary timer."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, manager: PeriodicTodoManager, entry: ConfigEntry) -> None:
        self._manager = manager
        self._entry = entry
        self._unsub_timer = None

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=NAME,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to task changes and arm the boundary timer."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_TASKS_CHANGED, self._handle_tasks_changed
            )
        )
        self.async_on_remove(self._cancel_timer)
        self._schedule_boundary()

    @callback
    def _next_boundary(self) -> datetime | None:
        """Return the next time this entity's state or attributes change."""
        return None

    @callback
    def _cancel_timer(self) -> None:
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None

    @callback
    def _schedule_boundary(self) -> None:
        self._cancel_timer()
        if self.hass is None:
            return
        boundary = self._next_boundary()
        if boundary is None or boundary <= dt_util.utcnow():
            return
        self._unsub_timer = async_track_point_in_time(
            self.hass, self._handle_boundary, boundary
        )

    @callback
    def _write_state(self) -> None:
        if self.hass is not None and self.entity_id is not None:
            self.async_write_ha_state()

    @callback
    def _handle_tasks_changed(self) -> None:
        self._schedule_boundary()
        self._write_state()

    @callback
    def _handle_boundary(self, now: datetime) -> None:
        self._schedule_boundary()
        self._write_state()


class PeriodicTodoTaskEntity(PeriodicTodoBaseEntity):
    """Entity tied to one task ID."""

    def __init__(
        self,
        manager: PeriodicTodoManager,
        entry: ConfigEntry,
        task_id: str,
        unique_suffix: str,
    ) -> None:
        super().__init__(manager, entry)
        self._task_id = task_id
        self._attr_unique_id = f"{entry.entry_id}_{task_id}_{unique_suffix}"

    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def task(self) -> Task | None:
        return self._manager.get_task_or_none(self._task_id)

    @property
    def available(self) -> bool:
        return self.task is not None


class PeriodicTodoGlobalEntity(PeriodicTodoBaseEntity):
    """Entity aggregating all tasks."""

    def __init__(
        self, manager: PeriodicTodoManager, entry: ConfigEntry, unique_suffix: str
    ) -> None:
        super().__init__(manager, entry)
        self._attr_unique_id = f"{entry.entry_id}_global_{unique_suffix}"


__all__ = [
    "PeriodicTodoBaseEntity",
    "PeriodicTodoGlobalEntity",
    "PeriodicTodoTaskEntity",
    "is_overdue",
    "is_snoozed",
    "overdue_boundary",
    "task_status",
]
