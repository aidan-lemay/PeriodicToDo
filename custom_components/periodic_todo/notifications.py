"""Notification scopes, quiet hours, and the reminder engine."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Mapping
from datetime import datetime, time as dt_time, timedelta, timezone
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import probatio as vol
from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from .const import (
    DEFAULT_MAX_REMINDERS,
    DEFAULT_REMINDER_INTERVAL_MINUTES,
    DOMAIN,
    EVENT_DUE,
    EVENT_OVERDUE,
    EVENT_REMINDER_SENT,
    SIGNAL_TASKS_CHANGED,
)
from .mobile_actions import is_mobile_app_service, mobile_action_data
from .schedule import parse_time_of_day
from .status import task_status

if TYPE_CHECKING:
    from .manager import PeriodicTodoManager
    from .models import Task

_LOGGER = logging.getLogger(__name__)

_SCOPE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_]*$")
_SERVICE_NAME_PATTERN = re.compile(r"^[a-z0-9_]+$")
_ENTITY_ID_PATTERN = re.compile(r"^notify\.[a-z0-9_]+$")
MAX_SCOPE_ID_LENGTH = 64

SCOPE_KEYS = frozenset({"notify_entities", "notify_services", "persistent"})


def normalize_scope_id(value: Any) -> str:
    """Validate a scope identifier."""
    if not isinstance(value, str):
        raise vol.Invalid("scope_id must be a string")
    if len(value) > MAX_SCOPE_ID_LENGTH or not _SCOPE_ID_PATTERN.match(value):
        raise vol.Invalid(
            "scope_id must start with a lowercase letter or digit and contain "
            "only lowercase letters, digits, and underscores"
        )
    return value


def normalize_scopes_list(value: Any) -> list[str]:
    """Validate a list of scope identifiers, removing duplicates in order."""
    if not isinstance(value, (list, tuple)):
        raise vol.Invalid("scopes must be a list of scope IDs")
    result: list[str] = []
    for item in value:
        scope_id = normalize_scope_id(item)
        if scope_id not in result:
            result.append(scope_id)
    return result


def normalize_notify_entities(value: Any) -> list[str]:
    """Validate notify entity IDs."""
    if not isinstance(value, (list, tuple)):
        raise vol.Invalid("notify_entities must be a list of notify entity IDs")
    result: set[str] = set()
    for item in value:
        if not isinstance(item, str) or not _ENTITY_ID_PATTERN.match(item):
            raise vol.Invalid(
                "notify_entities entries must use the notify.<name> format"
            )
        result.add(item)
    return sorted(result)


def normalize_notify_services(value: Any) -> list[str]:
    """Validate legacy notify service names and strip the notify. prefix."""
    if not isinstance(value, (list, tuple)):
        raise vol.Invalid("notify_services must be a list of service names")
    result: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            raise vol.Invalid("notify_services entries must be strings")
        name = item.strip()
        if name.startswith("notify."):
            name = name[len("notify.") :]
        if not _SERVICE_NAME_PATTERN.match(name):
            raise vol.Invalid(
                "notify_services entries must contain lowercase letters, digits, and underscores"
            )
        result.add(name)
    return sorted(result)


def normalize_scope(value: Any) -> dict[str, Any]:
    """Validate one notification scope and return its canonical form."""
    if not isinstance(value, Mapping):
        raise vol.Invalid("scope must be a mapping")
    extra = set(value) - SCOPE_KEYS
    if extra:
        raise vol.Invalid(f"unexpected scope keys: {', '.join(sorted(extra))}")
    scope = {
        "notify_entities": normalize_notify_entities(
            value.get("notify_entities", [])
        ),
        "notify_services": normalize_notify_services(
            value.get("notify_services", [])
        ),
        "persistent": bool(value.get("persistent", False)),
    }
    if not (
        scope["notify_entities"] or scope["notify_services"] or scope["persistent"]
    ):
        raise vol.Invalid("scope requires at least one target")
    return scope


def normalize_scopes_map(value: Any) -> dict[str, dict[str, Any]]:
    """Validate a mapping of scope ID to scope."""
    if not isinstance(value, Mapping):
        raise vol.Invalid("scopes must be a mapping of scope ID to scope")
    return {
        normalize_scope_id(scope_id): normalize_scope(scope)
        for scope_id, scope in value.items()
    }


def normalize_default_scopes(value: Any, scopes: Mapping[str, Any]) -> list[str]:
    """Validate the default scope list against the defined scopes."""
    scope_ids = normalize_scopes_list(value)
    for scope_id in scope_ids:
        if scope_id not in scopes:
            raise vol.Invalid(f"default scope {scope_id!r} is not defined")
    return scope_ids


def _normalize_int(
    value: Any, field: str, minimum: int, maximum: int | None = None
) -> int:
    if isinstance(value, bool):
        raise vol.Invalid(f"{field} must be an integer")
    if isinstance(value, float):
        if not value.is_integer():
            raise vol.Invalid(f"{field} must be an integer")
        value = int(value)
    elif isinstance(value, str):
        try:
            value = int(value)
        except ValueError as err:
            raise vol.Invalid(f"{field} must be an integer") from err
    if not isinstance(value, int):
        raise vol.Invalid(f"{field} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        raise vol.Invalid(f"{field} is out of range")
    return value


def normalize_reminder_interval_minutes(value: Any) -> int:
    """Validate a reminder interval in minutes."""
    return _normalize_int(value, "reminder_interval_minutes", 1)


def normalize_max_reminders(value: Any) -> int:
    """Validate a maximum reminder count; 0 means unlimited."""
    return _normalize_int(value, "max_reminders", 0)


def normalize_minutes(value: Any) -> int:
    """Validate a positive duration in minutes."""
    return _normalize_int(value, "minutes", 1)


def normalize_quiet_hours(value: Any) -> dict[str, str] | None:
    """Validate quiet hours; None disables the window for this override."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise vol.Invalid("quiet_hours must be a mapping with start and end or null")
    extra = set(value) - {"start", "end"}
    if extra:
        raise vol.Invalid(f"unexpected quiet_hours keys: {', '.join(sorted(extra))}")
    if "start" not in value or "end" not in value:
        raise vol.Invalid("quiet_hours requires start and end")
    return {
        "start": parse_time_of_day(value["start"]),
        "end": parse_time_of_day(value["end"]),
    }


def default_options() -> dict[str, Any]:
    """Return the default options for the config entry."""
    return {
        "scopes": {},
        "default_scopes": [],
        "default_reminder_interval_minutes": DEFAULT_REMINDER_INTERVAL_MINUTES,
        "default_max_reminders": DEFAULT_MAX_REMINDERS,
        "default_quiet_hours": None,
    }


def normalize_options(value: Mapping[str, Any] | None) -> dict[str, Any]:
    """Validate config entry options and fill in missing defaults."""
    options = default_options()
    if value:
        if not isinstance(value, Mapping):
            raise vol.Invalid("options must be a mapping")
        extra = set(value) - set(options)
        if extra:
            raise vol.Invalid(
                f"unexpected option keys: {', '.join(sorted(extra))}"
            )
        options.update(value)
    options["scopes"] = normalize_scopes_map(options["scopes"])
    options["default_scopes"] = normalize_default_scopes(
        options["default_scopes"], options["scopes"]
    )
    options["default_reminder_interval_minutes"] = (
        normalize_reminder_interval_minutes(
            options["default_reminder_interval_minutes"]
        )
    )
    options["default_max_reminders"] = normalize_max_reminders(
        options["default_max_reminders"]
    )
    options["default_quiet_hours"] = normalize_quiet_hours(
        options["default_quiet_hours"]
    )
    return options


def apply_quiet_hours(
    value: datetime, quiet_hours: Mapping[str, str] | None, tz: ZoneInfo
) -> datetime:
    """Defer a time inside quiet hours to the end of the quiet window."""
    if quiet_hours is None:
        return value
    start_hour, start_minute = (int(part) for part in quiet_hours["start"].split(":"))
    end_hour, end_minute = (int(part) for part in quiet_hours["end"].split(":"))
    start = start_hour * 60 + start_minute
    end = end_hour * 60 + end_minute
    if start == end:
        return value

    local = value.astimezone(tz)
    current = local.hour * 60 + local.minute
    if start < end:
        in_window = start <= current < end
        day_offset = 0
    else:
        # Overnight window, for example 22:00 to 07:00.
        in_window = current >= start or current < end
        day_offset = 1 if current >= start else 0
    if not in_window:
        return value

    target_date = local.date() + timedelta(days=day_offset)
    target = datetime.combine(
        target_date, dt_time(end_hour, end_minute), tzinfo=tz
    )
    return target.astimezone(timezone.utc)


def effective_quiet_hours(task: Task, options: Mapping[str, Any]) -> dict[str, str] | None:
    """Return the quiet hours that apply to a task."""
    if task.quiet_hours is not None:
        return task.quiet_hours
    return options["default_quiet_hours"]


def task_has_valid_scope(task: Task, options: Mapping[str, Any]) -> bool:
    """Return whether any scope referenced by the task is defined."""
    scopes = options["scopes"]
    return any(scope_id in scopes for scope_id in task.scopes)


def next_notification_at(
    task: Task,
    options: Mapping[str, Any],
    tz: ZoneInfo,
    now: datetime | None = None,
) -> datetime | None:
    """Return when the task should next notify, or None when nothing is pending."""
    if not task.enabled:
        return None
    if task.max_reminders and task.notification_count >= task.max_reminders:
        return None
    if not task_has_valid_scope(task, options):
        return None

    if task.notification_count == 0 or task.last_notified_at is None:
        base = task.due_at
    else:
        base = task.last_notified_at + timedelta(
            minutes=task.reminder_interval_minutes
        )
    if task.snoozed_until is not None and task.snoozed_until > base:
        base = task.snoozed_until
    if now is None:
        now = dt_util.utcnow()
    if base <= now:
        # A missed reminder sends at the first allowed moment, not during quiet hours.
        base = now
    return apply_quiet_hours(base, effective_quiet_hours(task, options), tz)


def notification_id(task_id: str) -> str:
    """Return the persistent notification ID for a task."""
    return f"{DOMAIN}_{task_id}"


def notification_message(task: Task, tz: ZoneInfo) -> str:
    """Build the reminder message for a task."""
    due_local = task.due_at.astimezone(tz)
    return f"{task.name} was due {due_local:%Y-%m-%d %H:%M}."


class ReminderEngine:
    """Sends due reminders, fires events, and arms timers."""

    def __init__(self, hass: HomeAssistant, manager: PeriodicTodoManager) -> None:
        self.hass = hass
        self.manager = manager
        self._unsub_timer = None
        self._unsub_signal = None
        self._lock = asyncio.Lock()
        self._last_status: dict[str, str] = {}

    async def async_start(self) -> None:
        """Record the starting statuses, subscribe to changes, and sync."""
        now = dt_util.utcnow()
        self._last_status = {
            task.id: task_status(task, now) for task in self.manager.tasks()
        }
        self._unsub_signal = async_dispatcher_connect(
            self.hass, SIGNAL_TASKS_CHANGED, self._handle_tasks_changed
        )
        await self._async_sync()

    @callback
    def async_stop(self) -> None:
        """Stop the timer and unsubscribe from task changes."""
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        if self._unsub_signal is not None:
            self._unsub_signal()
            self._unsub_signal = None

    @callback
    def _handle_tasks_changed(self) -> None:
        self.hass.async_create_task(self._async_sync())

    @callback
    def _handle_timer(self, now: datetime) -> None:
        self._unsub_timer = None
        self.hass.async_create_task(self._async_sync())

    async def _async_sync(self) -> None:
        async with self._lock:
            now = dt_util.utcnow()
            options = self.manager.options
            tz = self.manager.tz
            due_tasks = self._track_statuses(now)
            for task in due_tasks:
                self.hass.bus.async_fire(EVENT_DUE, task.as_event_data())
            notified: list[str] = []
            for task in self.manager.tasks():
                next_at = next_notification_at(task, options, tz, now)
                if next_at is None or next_at > now:
                    continue
                await self._async_send(task)
                notified.append(task.id)
            if notified:
                await self.manager.async_record_notifications(notified, now)
                for task_id in notified:
                    task = self.manager.get_task_or_none(task_id)
                    if task is None:
                        continue
                    payload = {
                        **task.as_event_data(),
                        "notified_at": now.astimezone(timezone.utc).isoformat(),
                    }
                    self.hass.bus.async_fire(EVENT_REMINDER_SENT, payload)
                    if task.notification_count >= 2:
                        self.hass.bus.async_fire(EVENT_OVERDUE, payload)
            self._reconcile_persistent(now)
            self._schedule_next(now)

    def _track_statuses(self, now: datetime) -> list[Task]:
        """Return tasks that just became due and update tracked statuses."""
        due_tasks: list[Task] = []
        current_ids: set[str] = set()
        for task in self.manager.tasks():
            current_ids.add(task.id)
            status = task_status(task, now)
            if status == "due" and self._last_status.get(task.id) != "due":
                due_tasks.append(task)
            self._last_status[task.id] = status
        for task_id in list(self._last_status):
            if task_id not in current_ids:
                del self._last_status[task_id]
        return due_tasks

    async def _async_send(self, task: Task) -> None:
        title = task.name
        message = notification_message(task, self.manager.tz)
        scopes = self.manager.options["scopes"]
        needs_persistent = False
        for scope_id in task.scopes:
            scope = scopes.get(scope_id)
            if scope is None:
                _LOGGER.debug(
                    "Skipping undefined scope %s for task %s", scope_id, task.id
                )
                continue
            await self._async_send_scope(task, scope, title, message)
            if scope["persistent"]:
                needs_persistent = True
        if needs_persistent:
            persistent_notification.async_create(
                self.hass,
                message,
                title=title,
                notification_id=notification_id(task.id),
            )

    async def _async_send_scope(
        self,
        task: Task,
        scope: Mapping[str, Any],
        title: str,
        message: str,
    ) -> None:
        entity_ids = scope["notify_entities"]
        if entity_ids:
            present = [e for e in entity_ids if self.hass.states.get(e) is not None]
            missing = [e for e in entity_ids if e not in present]
            if missing:
                _LOGGER.warning(
                    "Notify entities not found for task %s: %s",
                    task.id,
                    ", ".join(missing),
                )
            if present:
                await self._async_call_notify(
                    task.id,
                    "send_message",
                    {"title": title, "message": message},
                    target={"entity_id": present},
                )
        for service in scope["notify_services"]:
            if not self.hass.services.has_service("notify", service):
                _LOGGER.warning(
                    "Notify service notify.%s not found for task %s",
                    service,
                    task.id,
                )
                continue
            data: dict[str, Any] = {"title": title, "message": message}
            if is_mobile_app_service(service):
                data["data"] = mobile_action_data(task.id)
            await self._async_call_notify(task.id, service, data)

    async def _async_call_notify(
        self,
        task_id: str,
        service: str,
        data: dict[str, Any],
        *,
        target: dict[str, Any] | None = None,
    ) -> None:
        kwargs: dict[str, Any] = {"blocking": True}
        if target is not None:
            kwargs["target"] = target
        try:
            await self.hass.services.async_call(
                "notify", service, data, **kwargs
            )
        except Exception as err:  # noqa: BLE001 - a failing target must not stop other reminders
            _LOGGER.warning(
                "Notification for task %s via notify.%s failed: %s",
                task_id,
                service,
                err,
            )

    def _persistent_warranted(
        self, task: Task, now: datetime, scopes: Mapping[str, Any]
    ) -> bool:
        if not task.enabled or task.due_at > now:
            return False
        if task.snoozed_until is not None and task.snoozed_until > now:
            return False
        if task.notification_count <= 0:
            return False
        return any(
            scopes.get(scope_id, {}).get("persistent", False)
            for scope_id in task.scopes
        )

    def _reconcile_persistent(self, now: datetime) -> None:
        scopes = self.manager.options["scopes"]
        for task in self.manager.tasks():
            if self._persistent_warranted(task, now, scopes):
                continue
            persistent_notification.async_dismiss(
                self.hass, notification_id(task.id)
            )

    def _next_wake_time(
        self, task: Task, options: Mapping[str, Any], tz: ZoneInfo, now: datetime
    ) -> datetime | None:
        """Return the next time a task needs engine attention."""
        candidates: list[datetime] = []
        next_at = next_notification_at(task, options, tz, now)
        if next_at is not None:
            candidates.append(next_at)
        if task.enabled:
            for boundary in (task.due_at, task.snoozed_until):
                if boundary is not None and boundary > now:
                    candidates.append(boundary)
        return min(candidates) if candidates else None

    def _schedule_next(self, now: datetime) -> None:
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        options = self.manager.options
        tz = self.manager.tz
        upcoming = [
            next_at
            for task in self.manager.tasks()
            if (next_at := self._next_wake_time(task, options, tz, now))
            is not None
        ]
        if not upcoming:
            return
        next_at = min(upcoming)
        if next_at <= now:
            _LOGGER.debug(
                "Next reminder time %s is not in the future; retrying shortly",
                next_at,
            )
            next_at = now + timedelta(seconds=1)
        self._unsub_timer = async_track_point_in_time(
            self.hass, self._handle_timer, next_at
        )
