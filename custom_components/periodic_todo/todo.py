"""To-do list entity for periodic tasks."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .entity import PeriodicTodoGlobalEntity
from .manager import PeriodicTodoManager, validation_error
from .models import Task
from .status import task_status


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[PeriodicTodoManager],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Periodic ToDo to-do list entity."""
    async_add_entities([PeriodicTodoTodoList(entry.runtime_data, entry)])


class PeriodicTodoTodoList(PeriodicTodoGlobalEntity, TodoListEntity):
    """To-do list of enabled tasks; checking an item completes the task."""

    _attr_name = None
    _attr_icon = "mdi:format-list-checks"
    _attr_supported_features = TodoListEntityFeature.UPDATE_TODO_ITEM

    def __init__(self, manager: PeriodicTodoManager, entry: ConfigEntry) -> None:
        super().__init__(manager, entry, "todo_list")

    def _description(self, task: Task, now: datetime) -> str:
        return (
            f"Status: {task_status(task, now)}. "
            f"Completed {task.completion_count} times. "
            f"Reminders sent: {task.notification_count}."
        )

    @property
    def todo_items(self) -> list[TodoItem]:
        """Return enabled tasks as incomplete to-do items with due times."""
        now = dt_util.utcnow()
        return [
            TodoItem(
                uid=task.id,
                summary=task.name,
                status=TodoItemStatus.NEEDS_ACTION,
                due=task.due_at,
                description=self._description(task, now),
            )
            for task in self._manager.tasks()
            if task.enabled
        ]

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Complete a task when its item is checked or renamed."""
        task = self._manager.get_task_or_none(item.uid or "")
        if task is None:
            raise validation_error("task_not_found", task_id=item.uid or "")
        name = (item.summary or "").strip()
        if name and name != task.name:
            await self._manager.async_update_task(task.id, name=name)
        if item.status == TodoItemStatus.COMPLETED:
            await self._manager.async_complete_task(task.id)

    @callback
    def _next_boundary(self) -> datetime | None:
        now = dt_util.utcnow()
        upcoming = [
            task.due_at
            for task in self._manager.tasks()
            if task.enabled and task.due_at > now
        ]
        return min(upcoming) if upcoming else None
