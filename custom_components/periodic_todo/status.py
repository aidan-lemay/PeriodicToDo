"""Derived task status helpers for Periodic ToDo."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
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
    """Return the task status used by sensor attributes, events, and the panel."""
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
