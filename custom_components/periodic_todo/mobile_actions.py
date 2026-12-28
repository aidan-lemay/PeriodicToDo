"""Actionable notification helpers for the Home Assistant Companion app."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MOBILE_APP_NOTIFICATION_ACTION = "mobile_app_notification_action"
DATA_MOBILE_ACTION_LISTENER = f"{DOMAIN}_mobile_action_listener"

MOBILE_APP_SERVICE_PREFIX = "mobile_app_"
CLEAR_NOTIFICATION_MESSAGE = "clear_notification"

_ACTION_PREFIX = f"{DOMAIN.upper()}_"
_DONE_PREFIX = f"{_ACTION_PREFIX}DONE_"
_SNOOZE_PREFIX = f"{_ACTION_PREFIX}SNOOZE_"

ACTION_COMPLETE = "complete"
ACTION_SNOOZE = "snooze"


def is_mobile_app_service(service: str) -> bool:
    """Return whether a legacy notify service belongs to the Companion app."""
    return service.startswith(MOBILE_APP_SERVICE_PREFIX)


def mobile_notification_tag(task_id: str) -> str:
    """Return the Companion app notification tag for a task."""
    return f"{DOMAIN}_{task_id}"


def mobile_action_data(task_id: str) -> dict[str, Any]:
    """Return the Companion app data block with Done and Snooze buttons."""
    return {
        "tag": mobile_notification_tag(task_id),
        "actions": [
            {
                "action": f"{_DONE_PREFIX}{task_id}",
                "title": "Done",
            },
            {
                "action": f"{_SNOOZE_PREFIX}{task_id}",
                "title": "Snooze",
            },
        ],
    }


def parse_mobile_action(action: Any) -> tuple[str, str] | None:
    """Parse a notification action into (kind, task_id) or None."""
    if not isinstance(action, str):
        return None
    if action.startswith(_DONE_PREFIX):
        return ACTION_COMPLETE, action[len(_DONE_PREFIX) :]
    if action.startswith(_SNOOZE_PREFIX):
        return ACTION_SNOOZE, action[len(_SNOOZE_PREFIX) :]
    return None


def mobile_services_for_scopes(
    options: Mapping[str, Any], scope_ids: Iterable[str]
) -> list[str]:
    """Return the unique mobile_app notify services referenced by scopes."""
    scopes = options.get("scopes", {})
    services: set[str] = set()
    for scope_id in scope_ids:
        scope = scopes.get(scope_id)
        if not scope:
            continue
        for service in scope.get("notify_services", []):
            if is_mobile_app_service(service):
                services.add(service)
    return sorted(services)


async def async_clear_mobile_notifications(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    task_id: str,
    scope_ids: Iterable[str],
) -> None:
    """Ask Companion app services to clear a task's notification."""
    for service in mobile_services_for_scopes(options, scope_ids):
        if not hass.services.has_service("notify", service):
            continue
        try:
            await hass.services.async_call(
                "notify",
                service,
                {
                    "message": CLEAR_NOTIFICATION_MESSAGE,
                    "data": {"tag": mobile_notification_tag(task_id)},
                },
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - clearing must never block state changes
            _LOGGER.warning(
                "Clearing notification for task %s via notify.%s failed: %s",
                task_id,
                service,
                err,
            )
