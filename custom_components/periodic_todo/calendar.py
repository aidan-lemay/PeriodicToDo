"""Calendar entity for Periodic ToDo due dates."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .entity import PeriodicTodoGlobalEntity
from .manager import PeriodicTodoManager
from .models import Task
from .status import task_status


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[PeriodicTodoManager],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Periodic ToDo calendar entity."""
    async_add_entities([PeriodicTodoCalendar(entry.runtime_data, entry)])


class PeriodicTodoCalendar(PeriodicTodoGlobalEntity, CalendarEntity):
    """Calendar showing the current due date of each enabled task."""

    _attr_name = None
    _attr_icon = "mdi:calendar-check"

    def __init__(self, manager: PeriodicTodoManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "calendar")

    def _event_for(
        self, task: Task, now: datetime, end: datetime | None = None
    ) -> CalendarEvent:
        # A one-hour event marks the due time. Overdue tasks extend to an hour
        # from now so they stay visible on current calendar views.
        if end is None:
            end = max(task.due_at + timedelta(hours=1), now + timedelta(hours=1))
        description = "\n".join(
            (
                f"Status: {task_status(task, now)}",
                f"Task ID: {task.id}",
                f"Completed: {task.completion_count} times",
            )
        )
        return CalendarEvent(
            start=task.due_at,
            end=end,
            summary=task.name,
            description=description,
            uid=f"{DOMAIN}_{task.id}",
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current overdue event or the next upcoming event."""
        now = dt_util.utcnow()
        events = [
            self._event_for(task, now)
            for task in self._manager.tasks()
            if task.enabled
        ]
        ongoing = [event for event in events if event.start <= now < event.end]
        if ongoing:
            return min(ongoing, key=lambda event: event.start)
        upcoming = [event for event in events if event.start > now]
        if upcoming:
            return min(upcoming, key=lambda event: event.start)
        return None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return task due events overlapping the requested range."""
        now = dt_util.utcnow()
        events = []
        for task in self._manager.tasks():
            if not task.enabled:
                continue
            start = task.due_at
            end = max(start + timedelta(hours=1), now + timedelta(hours=1))
            if start >= end_date or end <= start_date:
                continue
            events.append(self._event_for(task, now, min(end, end_date)))
        return sorted(events, key=lambda event: event.start)

    @callback
    def _next_boundary(self) -> datetime | None:
        now = dt_util.utcnow()
        upcoming = [
            task.due_at
            for task in self._manager.tasks()
            if task.enabled and task.due_at > now
        ]
        return min(upcoming) if upcoming else None
