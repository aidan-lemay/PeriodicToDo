"""Task storage and mutation logic for Periodic ToDo."""

from __future__ import annotations

import asyncio
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import probatio as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, HISTORY_LIMIT, SIGNAL_TASKS_CHANGED, STORAGE_KEY, STORAGE_VERSION
from .models import Task
from .schedule import normalize_schedule, next_due

TASK_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_]*$")
MAX_TASK_ID_LENGTH = 64
_UNSET = object()


def slugify_task_id(name: str) -> str:
    """Build a task ID slug from a task name."""
    normalized = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "_", normalized.lower()).strip("_")
    return slug[:MAX_TASK_ID_LENGTH].strip("_") or "task"


def validate_task_id(value: Any) -> str:
    """Validate a user-supplied task ID."""
    if not isinstance(value, str):
        raise vol.Invalid("task_id must be a string")
    if len(value) > MAX_TASK_ID_LENGTH or not TASK_ID_PATTERN.match(value):
        raise vol.Invalid(
            "task_id must start with a lowercase letter or digit and contain "
            "only lowercase letters, digits, and underscores"
        )
    return value


def validation_error(key: str, **placeholders: str) -> ServiceValidationError:
    """Build a translated service validation error."""
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders=placeholders,
    )


class PeriodicTodoManager:
    """Owns tasks and persists their state."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, STORAGE_KEY
        )
        self._tasks: dict[str, Task] = {}
        self._lock = asyncio.Lock()

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.hass.config.time_zone)

    def tasks(self) -> list[Task]:
        """Return all tasks ordered by due time, then ID."""
        return sorted(self._tasks.values(), key=lambda task: (task.due_at, task.id))

    def get_task_or_none(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def get_task(self, task_id: str) -> Task:
        task = self._tasks.get(task_id)
        if task is None:
            raise validation_error("task_not_found", task_id=task_id)
        return task

    def parse_datetime(self, value: datetime | str) -> datetime:
        """Parse an aware datetime or ISO string; naive values use HA local time."""
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.strip())
            except ValueError as err:
                raise validation_error("invalid_datetime", value=value) from err
        else:
            raise validation_error("invalid_datetime", value=str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=self.tz)
        return parsed.astimezone(timezone.utc)

    async def async_load(self) -> None:
        """Load tasks from storage."""
        data = await self._store.async_load()
        tasks: dict[str, Task] = {}
        if data:
            for task_id, raw in data.get("tasks", {}).items():
                task = Task.from_dict(raw)
                if task.id != task_id:
                    raise ValueError(f"task key {task_id} does not match id {task.id}")
                tasks[task_id] = task
        self._tasks = tasks

    async def _async_save(self) -> None:
        await self._store.async_save(
            {"tasks": {task_id: task.as_dict() for task_id, task in self._tasks.items()}}
        )

    def _notify_changed(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_TASKS_CHANGED)

    def _normalize_schedule_arg(self, schedule: Any) -> dict[str, Any]:
        try:
            return normalize_schedule(schedule)
        except vol.Invalid as err:
            raise validation_error("invalid_schedule", reason=str(err)) from err

    def _generate_task_id(self, name: str) -> str:
        base = slugify_task_id(name)
        if base not in self._tasks:
            return base
        suffix = 2
        while True:
            candidate = f"{base}_{suffix}"
            if candidate not in self._tasks:
                return candidate
            suffix += 1

    async def async_create_task(
        self,
        *,
        name: str,
        schedule: Any,
        task_id: str | None = None,
        first_due: datetime | str | None = None,
        enabled: bool = True,
    ) -> Task:
        """Create a task and persist it."""
        clean_name = name.strip()
        if not clean_name:
            raise validation_error("invalid_name")
        normalized_schedule = self._normalize_schedule_arg(schedule)

        async with self._lock:
            if task_id is None:
                new_id = self._generate_task_id(clean_name)
            else:
                try:
                    new_id = validate_task_id(task_id)
                except vol.Invalid as err:
                    raise validation_error("invalid_task_id") from err
                if new_id in self._tasks:
                    raise validation_error("task_exists", task_id=new_id)

            now = dt_util.utcnow()
            due_at = (
                self.parse_datetime(first_due)
                if first_due is not None
                else next_due(now, normalized_schedule, self.tz)
            )
            task = Task(
                id=new_id,
                name=clean_name,
                schedule=normalized_schedule,
                enabled=bool(enabled),
                created_at=now,
                due_at=due_at,
            )
            self._tasks[new_id] = task
            await self._async_save()

        self._notify_changed()
        return task

    async def async_update_task(
        self,
        task_id: str,
        *,
        name: str | None = None,
        schedule: Any = None,
        enabled: bool | None = None,
        due_at: datetime | str | object = _UNSET,
    ) -> Task:
        """Update task fields and persist them."""
        if name is None and schedule is None and enabled is None and due_at is _UNSET:
            raise validation_error("no_changes")
        if name is not None:
            clean_name = name.strip()
            if not clean_name:
                raise validation_error("invalid_name")
        normalized_schedule = (
            self._normalize_schedule_arg(schedule) if schedule is not None else None
        )
        override_due = (
            self.parse_datetime(due_at) if due_at is not _UNSET else None
        )

        async with self._lock:
            task = self.get_task(task_id)
            if name is not None:
                task.name = name.strip()
            if enabled is not None:
                task.enabled = bool(enabled)
            if normalized_schedule is not None:
                task.schedule = normalized_schedule
                if override_due is None:
                    anchor = task.last_completed_at or task.created_at
                    task.due_at = next_due(anchor, task.schedule, self.tz)
            if override_due is not None:
                task.due_at = override_due
            await self._async_save()

        self._notify_changed()
        return task

    async def async_delete_task(self, task_id: str) -> None:
        """Delete a task and persist the change."""
        async with self._lock:
            self.get_task(task_id)
            del self._tasks[task_id]
            await self._async_save()
        self._notify_changed()

    async def async_complete_task(
        self, task_id: str, *, completed_at: datetime | str | None = None
    ) -> Task:
        """Mark a task complete and restart its timer from the completion time."""
        completed = (
            self.parse_datetime(completed_at)
            if completed_at is not None
            else dt_util.utcnow()
        )
        if completed > dt_util.utcnow():
            raise validation_error("completion_in_future")

        async with self._lock:
            task = self.get_task(task_id)
            task.last_completed_at = completed
            task.completion_count += 1
            task.completions.append(completed)
            if len(task.completions) > HISTORY_LIMIT:
                task.completions = task.completions[-HISTORY_LIMIT:]
            task.due_at = next_due(completed, task.schedule, self.tz)
            await self._async_save()

        self._notify_changed()
        return task
