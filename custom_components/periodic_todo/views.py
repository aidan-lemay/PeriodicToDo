"""JSON views shared by the panel WebSocket API and service responses."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .models import Task, datetime_to_iso
from .notifications import effective_quiet_hours, next_notification_at
from .status import is_overdue, task_status

if TYPE_CHECKING:
    from .manager import PeriodicTodoManager


def task_view(
    task: Task, options: dict[str, Any], tz: Any, now: datetime | None = None
) -> dict[str, Any]:
    """Return a task dictionary enriched with derived status fields."""
    now = now or dt_util.utcnow()
    next_at = next_notification_at(task, options, tz, now)
    data = task.as_dict()
    data.update(
        {
            "status": task_status(task, now),
            "overdue": is_overdue(task, now),
            "next_notification_at": (
                datetime_to_iso(next_at) if next_at is not None else None
            ),
            "quiet_hours_effective": effective_quiet_hours(task, options),
        }
    )
    return data


def build_snapshot(hass: HomeAssistant, manager: PeriodicTodoManager) -> dict[str, Any]:
    """Return tasks and options for the panel and the list service."""
    now = dt_util.utcnow()
    return {
        "tasks": [
            task_view(task, manager.options, manager.tz, now)
            for task in manager.tasks()
        ],
        "options": manager.options,
        "time_zone": str(manager.tz),
    }
