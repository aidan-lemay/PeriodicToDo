"""Tests for scopes, quiet hours, reminders, snooze, and options flow."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import probatio as vol
import pytest
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.periodic_todo.notifications import (
    apply_quiet_hours,
    normalize_max_reminders,
    normalize_options,
    normalize_quiet_hours,
    normalize_reminder_interval_minutes,
    normalize_scope,
)

from .conftest import DOMAIN

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
MONTHLY = {"type": "interval", "every": 1, "unit": "months"}

SENSOR = "sensor.periodic_todo_clean_gutters"
OVERDUE = "binary_sensor.periodic_todo_clean_gutters_overdue"
OVERDUE_COUNT = "sensor.periodic_todo_overdue_count"

PHONE_SCOPE = {
    "notify_entities": ["notify.phone"],
    "notify_services": [],
    "persistent": True,
}
LEGACY_SCOPE = {
    "notify_entities": [],
    "notify_services": ["mobile_app_aidan"],
    "persistent": False,
}


def _base_options(**overrides) -> dict:
    options = {
        "scopes": {"phones": PHONE_SCOPE, "legacy": LEGACY_SCOPE},
        "default_scopes": ["phones"],
        "default_reminder_interval_minutes": 60,
        "default_max_reminders": 0,
        "default_quiet_hours": None,
    }
    options.update(overrides)
    return options


async def _setup(hass, options: dict | None = None) -> MockConfigEntry:
    await hass.config.async_set_time_zone("UTC")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Periodic ToDo", data={}, options=options or {}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _call(hass, service: str, data: dict) -> None:
    await hass.services.async_call(DOMAIN, service, data, blocking=True)
    await hass.async_block_till_done()


def _notifications(hass) -> dict:
    return persistent_notification._async_get_or_create_notifications(hass)


def _arm_phone(hass) -> None:
    hass.states.async_set("notify.phone", "idle")


@pytest.fixture
def now(freezer):
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


# --- Pure helpers ---


def test_apply_quiet_hours_overnight_window() -> None:
    quiet = {"start": "22:00", "end": "07:00"}
    tz = ZoneInfo("UTC")
    assert apply_quiet_hours(
        datetime(2026, 12, 28, 23, 0, tzinfo=UTC), quiet, tz
    ) == datetime(2026, 12, 29, 7, 0, tzinfo=UTC)
    assert apply_quiet_hours(
        datetime(2026, 12, 29, 0, 0, tzinfo=UTC), quiet, tz
    ) == datetime(2026, 12, 29, 7, 0, tzinfo=UTC)
    assert apply_quiet_hours(
        datetime(2026, 12, 29, 6, 30, tzinfo=UTC), quiet, tz
    ) == datetime(2026, 12, 29, 7, 0, tzinfo=UTC)
    for hour in (7, 12, 21):
        value = datetime(2026, 12, 29, hour, 0, tzinfo=UTC)
        assert apply_quiet_hours(value, quiet, tz) == value


def test_apply_quiet_hours_same_day_window() -> None:
    quiet = {"start": "12:00", "end": "14:00"}
    tz = ZoneInfo("UTC")
    assert apply_quiet_hours(
        datetime(2026, 12, 28, 12, 30, tzinfo=UTC), quiet, tz
    ) == datetime(2026, 12, 28, 14, 0, tzinfo=UTC)
    for hour in (11, 14, 15):
        value = datetime(2026, 12, 28, hour, 0, tzinfo=UTC)
        assert apply_quiet_hours(value, quiet, tz) == value


def test_apply_quiet_hours_uses_local_timezone_and_disabled_window() -> None:
    quiet = {"start": "22:00", "end": "07:00"}
    # 2026-01-15 23:00 EST is 2026-01-16 04:00 UTC; end is 07:00 EST = 12:00 UTC.
    value = datetime(2026, 1, 16, 4, 0, tzinfo=timezone.utc)
    assert apply_quiet_hours(value, quiet, NY) == datetime(
        2026, 1, 16, 12, 0, tzinfo=timezone.utc
    )
    assert apply_quiet_hours(value, None, NY) == value
    assert apply_quiet_hours(value, {"start": "00:00", "end": "00:00"}, NY) == value


def test_normalize_scope_canonicalizes_and_validates() -> None:
    assert normalize_scope(
        {
            "notify_entities": ["notify.b", "notify.a", "notify.a"],
            "notify_services": ["notify.mobile_app_aidan", "other_service"],
            "persistent": 1,
        }
    ) == {
        "notify_entities": ["notify.a", "notify.b"],
        "notify_services": ["mobile_app_aidan", "other_service"],
        "persistent": True,
    }
    for bad in (
        None,
        {},
        {"persistent": False},
        {"notify_entities": ["sensor.phone"]},
        {"notify_entities": "notify.phone"},
        {"notify_services": ["Notify Service"]},
        {"persistent": True, "extra": 1},
    ):
        with pytest.raises(vol.Invalid):
            normalize_scope(bad)


def test_normalize_options_defaults_and_validation() -> None:
    assert normalize_options(None) == {
        "scopes": {},
        "default_scopes": [],
        "default_reminder_interval_minutes": 1440,
        "default_max_reminders": 0,
        "default_quiet_hours": None,
    }
    options = normalize_options(
        {
            "scopes": {"phones": PHONE_SCOPE},
            "default_scopes": ["phones"],
            "default_reminder_interval_minutes": "60",
            "default_max_reminders": 3.0,
            "default_quiet_hours": {"start": "22:00", "end": "07:00"},
        }
    )
    assert options["default_reminder_interval_minutes"] == 60
    assert options["default_max_reminders"] == 3
    assert options["default_quiet_hours"] == {"start": "22:00", "end": "07:00"}

    with pytest.raises(vol.Invalid):
        normalize_options({"default_scopes": ["missing"]})
    with pytest.raises(vol.Invalid):
        normalize_options({"unknown_key": 1})
    with pytest.raises(vol.Invalid):
        normalize_quiet_hours({"start": "22:00"})
    with pytest.raises(vol.Invalid):
        normalize_reminder_interval_minutes(1.5)
    with pytest.raises(vol.Invalid):
        normalize_reminder_interval_minutes(True)
    with pytest.raises(vol.Invalid):
        normalize_max_reminders(-1)
    assert normalize_max_reminders(0) == 0


# --- Reminder delivery ---


async def test_first_reminder_sends_push_persistent_and_records_state(
    hass, now
) -> None:
    entry = await _setup(hass, _base_options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )

    assert len(send_message) == 1
    call = send_message[0]
    assert call.data["title"] == "Clean gutters"
    assert call.data["message"] == "Clean gutters was due 2026-12-28 11:00."
    assert call.data["entity_id"] == ["notify.phone"]

    notifications = _notifications(hass)
    assert set(notifications) == {"periodic_todo_clean_gutters"}
    assert notifications["periodic_todo_clean_gutters"]["title"] == "Clean gutters"
    assert notifications["periodic_todo_clean_gutters"]["message"] == (
        "Clean gutters was due 2026-12-28 11:00."
    )

    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 1
    assert state.attributes["last_notified_at"] == "2026-12-28T12:00:00+00:00"
    assert state.attributes["next_notification_at"] == "2026-12-28T13:00:00+00:00"
    assert state.attributes["scopes"] == ["phones"]
    assert state.attributes["reminder_interval_minutes"] == 60
    assert state.attributes["max_reminders"] == 0
    assert state.attributes["quiet_hours"] is None
    assert state.attributes["snoozed_until"] is None

    # A second sync without time passing does not send again.
    await _call(hass, "update", {"task_id": "clean_gutters", "name": "Clean gutters"})
    assert len(send_message) == 1

    await _call(hass, "complete", {"task_id": "clean_gutters"})
    assert _notifications(hass) == {}
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 0
    assert state.attributes["last_notified_at"] is None
    assert state.attributes["next_notification_at"] == "2027-01-28T12:00:00+00:00"
    assert entry.state is ConfigEntryState.LOADED


async def test_reminder_repeats_and_stops_at_max(hass, now) -> None:
    await _setup(
        hass,
        _base_options(
            default_max_reminders=2,
            default_reminder_interval_minutes=60,
        ),
    )
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(send_message) == 1
    assert hass.states.get(SENSOR).attributes["notification_count"] == 1

    now.move_to("2026-12-28T13:01:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(send_message) == 2
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 2
    assert state.attributes["last_notified_at"] == "2026-12-28T13:01:00+00:00"
    assert state.attributes["next_notification_at"] is None
    assert "periodic_todo_clean_gutters" in _notifications(hass)

    now.move_to("2026-12-28T16:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(send_message) == 2

    # Snoozing after hitting the cap re-arms one reminder.
    await _call(hass, "snooze", {"task_id": "clean_gutters", "minutes": 10})
    now.move_to("2026-12-28T16:10:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(send_message) == 3
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 1
    assert state.attributes["next_notification_at"] == "2026-12-28T17:10:00+00:00"

    # Completion resets the cycle and the reminder counter.
    await _call(hass, "complete", {"task_id": "clean_gutters"})
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 0
    assert state.attributes["last_notified_at"] is None
    assert state.attributes["next_notification_at"] == "2027-01-28T16:10:00+00:00"


async def test_reload_does_not_duplicate_and_preserves_timer(hass, now) -> None:
    entry = await _setup(hass, _base_options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(send_message) == 1

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert len(send_message) == 1
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 1
    assert state.attributes["next_notification_at"] == "2026-12-28T13:00:00+00:00"

    now.move_to("2026-12-28T13:01:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(send_message) == 2


async def test_scope_routing_and_missing_targets(hass, now) -> None:
    await _setup(hass, _base_options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")
    legacy = async_mock_service(hass, "notify", "mobile_app_aidan")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
            "scopes": ["phones", "legacy"],
        },
    )

    assert len(send_message) == 1
    assert send_message[0].data["entity_id"] == ["notify.phone"]
    assert len(legacy) == 1
    assert legacy[0].data["title"] == "Clean gutters"
    assert "periodic_todo_clean_gutters" in _notifications(hass)

    # A scope with only missing targets still records the reminder.
    await _call(
        hass,
        "create",
        {
            "name": "Missing targets",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
            "scopes": [],
        },
    )
    missing_sensor = hass.states.get("sensor.periodic_todo_missing_targets")
    assert missing_sensor.attributes["next_notification_at"] is None
    assert missing_sensor.attributes["notification_count"] == 0
    assert len(send_message) == 1
    assert len(legacy) == 1


async def test_unknown_scope_is_ignored(hass, now) -> None:
    options = _base_options(
        scopes={
            "phones": PHONE_SCOPE,
            "broken": {
                "notify_entities": ["notify.missing"],
                "notify_services": ["missing_service"],
                "persistent": True,
            },
        },
        default_scopes=["broken"],
    )
    await _setup(hass, options)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )

    assert send_message == []
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 1
    assert "periodic_todo_clean_gutters" in _notifications(hass)


async def test_quiet_hours_defer_and_task_override(hass, now) -> None:
    await _setup(
        hass,
        _base_options(default_quiet_hours={"start": "22:00", "end": "07:00"}),
    )
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")
    now.move_to("2026-12-28T23:00:00+00:00")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T22:30:00+00:00",
        },
    )

    assert send_message == []
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 0
    assert state.attributes["next_notification_at"] == "2026-12-29T07:00:00+00:00"
    assert state.attributes["quiet_hours"] == {"start": "22:00", "end": "07:00"}

    # A task override that disables quiet hours sends immediately.
    await _call(
        hass,
        "create",
        {
            "name": "Urgent task",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T22:30:00+00:00",
            "quiet_hours": {"start": "00:00", "end": "00:00"},
            "reminder_interval_minutes": 1440,
        },
    )
    assert len(send_message) == 1
    assert send_message[0].data["title"] == "Urgent task"
    urgent = hass.states.get("sensor.periodic_todo_urgent_task")
    assert urgent.attributes["quiet_hours"] == {"start": "00:00", "end": "00:00"}

    now.move_to("2026-12-29T07:01:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(send_message) == 2
    state = hass.states.get(SENSOR)
    assert state.attributes["notification_count"] == 1
    assert state.attributes["last_notified_at"] == "2026-12-29T07:01:00+00:00"
    assert state.attributes["next_notification_at"] == "2026-12-29T08:01:00+00:00"


async def test_snooze_suppresses_then_rearms(hass, now) -> None:
    await _setup(
        hass,
        _base_options(
            default_reminder_interval_minutes=60, default_max_reminders=5
        ),
    )
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(send_message) == 1
    assert "periodic_todo_clean_gutters" in _notifications(hass)

    await _call(hass, "snooze", {"task_id": "clean_gutters", "minutes": 60})

    state = hass.states.get(SENSOR)
    assert state.attributes["status"] == "snoozed"
    assert state.attributes["overdue"] is False
    assert state.attributes["snoozed_until"] == "2026-12-28T13:00:00+00:00"
    assert state.attributes["notification_count"] == 0
    assert state.attributes["last_notified_at"] is None
    assert state.attributes["next_notification_at"] == "2026-12-28T13:00:00+00:00"
    assert hass.states.get(OVERDUE).state == "off"
    assert hass.states.get(OVERDUE_COUNT).state == "0"
    assert _notifications(hass) == {}
    assert len(send_message) == 1

    now.move_to("2026-12-28T12:30:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(send_message) == 1

    now.move_to("2026-12-28T13:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert len(send_message) == 2
    state = hass.states.get(SENSOR)
    assert state.attributes["status"] == "due"
    assert state.attributes["overdue"] is True
    assert state.attributes["notification_count"] == 1
    assert state.attributes["last_notified_at"] == "2026-12-28T13:00:00+00:00"
    assert hass.states.get(OVERDUE).state == "on"
    assert hass.states.get(OVERDUE_COUNT).state == "1"
    assert "periodic_todo_clean_gutters" in _notifications(hass)


async def test_snooze_validation_and_until(hass, now) -> None:
    await _setup(hass, _base_options())
    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(hass, "snooze", {"task_id": "clean_gutters"})
    assert exc_info.value.translation_key == "snooze_target_required"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "snooze",
            {
                "task_id": "clean_gutters",
                "minutes": 30,
                "until": "2026-12-28T14:00:00+00:00",
            },
        )
    assert exc_info.value.translation_key == "snooze_target_required"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "snooze",
            {"task_id": "clean_gutters", "until": "2026-12-28T11:00:00+00:00"},
        )
    assert exc_info.value.translation_key == "snooze_in_past"

    with pytest.raises(vol.Invalid):
        await _call(
            hass, "snooze", {"task_id": "clean_gutters", "minutes": 0}
        )

    await _call(
        hass,
        "snooze",
        {"task_id": "clean_gutters", "until": "2026-12-28T14:00:00+00:00"},
    )
    assert (
        hass.states.get(SENSOR).attributes["snoozed_until"]
        == "2026-12-28T14:00:00+00:00"
    )

    # Completing clears the snooze.
    await _call(hass, "complete", {"task_id": "clean_gutters"})
    state = hass.states.get(SENSOR)
    assert state.attributes["snoozed_until"] is None
    assert state.attributes["status"] == "ok"


async def test_update_notification_settings(hass, now) -> None:
    await _setup(hass, _base_options())
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-29T11:00:00+00:00",
            "quiet_hours": {"start": "22:00", "end": "06:00"},
        },
    )
    state = hass.states.get(SENSOR)
    assert state.attributes["quiet_hours"] == {"start": "22:00", "end": "06:00"}
    assert state.attributes["notification_count"] == 0

    await _call(
        hass,
        "update",
        {
            "task_id": "clean_gutters",
            "quiet_hours": None,
            "reminder_interval_minutes": 30,
            "max_reminders": 1,
            "scopes": [],
        },
    )
    state = hass.states.get(SENSOR)
    assert state.attributes["quiet_hours"] is None
    assert state.attributes["reminder_interval_minutes"] == 30
    assert state.attributes["max_reminders"] == 1
    assert state.attributes["scopes"] == []
    assert state.attributes["next_notification_at"] is None

    await _call(
        hass,
        "update",
        {"task_id": "clean_gutters", "scopes": ["legacy"]},
    )
    state = hass.states.get(SENSOR)
    assert state.attributes["scopes"] == ["legacy"]
    assert state.attributes["next_notification_at"] == "2026-12-29T11:00:00+00:00"
    assert send_message == []

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "update",
            {"task_id": "clean_gutters", "scopes": ["missing_scope"]},
        )
    assert exc_info.value.translation_key == "scope_not_found"

    with pytest.raises(ServiceValidationError) as exc_info:
        await _call(
            hass,
            "create",
            {
                "name": "Bad scope",
                "schedule": MONTHLY,
                "scopes": ["missing_scope"],
            },
        )
    assert exc_info.value.translation_key == "scope_not_found"

    with pytest.raises(vol.Invalid):
        await _call(
            hass,
            "update",
            {"task_id": "clean_gutters", "reminder_interval_minutes": 0},
        )

    with pytest.raises(vol.Invalid):
        await _call(
            hass,
            "update",
            {"task_id": "clean_gutters", "quiet_hours": {"start": "22:00"}},
        )


# --- Options flow ---


async def test_options_flow_scopes_and_defaults(hass, now) -> None:
    entry = await _setup(hass, {})
    _arm_phone(hass)
    send_message = async_mock_service(hass, "notify", "send_message")

    # Initial menu has no remove_scope because no scopes exist.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["defaults", "scope"]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "scope"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "scope"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"scope_id": "Bad Scope", "notify_entities": ["notify.phone"]},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_scope"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "scope_id": "phones",
            "notify_entities": ["notify.phone"],
            "notify_services": "mobile_app_aidan, notify.other",
            "persistent": True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.options["scopes"] == {
        "phones": {
            "notify_entities": ["notify.phone"],
            "notify_services": ["mobile_app_aidan", "other"],
            "persistent": True,
        }
    }
    assert entry.options["default_scopes"] == []

    # Defaults step validates and saves.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["menu_options"] == ["defaults", "scope", "remove_scope"]
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "defaults"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "default_reminder_interval_minutes": 60,
            "default_max_reminders": 2,
            "default_scopes": ["phones"],
            "quiet_hours_start": "22:00",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_options"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "default_reminder_interval_minutes": 60,
            "default_max_reminders": 2,
            "default_scopes": ["phones"],
            "quiet_hours_start": "22:00",
            "quiet_hours_end": "07:00",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.options["default_scopes"] == ["phones"]
    assert entry.options["default_reminder_interval_minutes"] == 60
    assert entry.options["default_max_reminders"] == 2
    assert entry.options["default_quiet_hours"] == {"start": "22:00", "end": "07:00"}

    # New tasks inherit the saved defaults.
    await _call(
        hass,
        "create",
        {
            "name": "Clean gutters",
            "schedule": MONTHLY,
            "first_due": "2026-12-28T11:00:00+00:00",
        },
    )
    assert len(send_message) == 1
    state = hass.states.get(SENSOR)
    assert state.attributes["scopes"] == ["phones"]
    assert state.attributes["reminder_interval_minutes"] == 60
    assert state.attributes["max_reminders"] == 2
    assert state.attributes["quiet_hours"] == {"start": "22:00", "end": "07:00"}

    # Removing the scope reloads the entry and stops reminders for stale tasks.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_scope"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scope_id": "phones"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["scopes"] == {}
    assert entry.options["default_scopes"] == []
    assert entry.state is ConfigEntryState.LOADED

    state = hass.states.get(SENSOR)
    assert state.attributes["next_notification_at"] is None

    now.move_to("2026-12-28T13:05:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(send_message) == 1
    assert _notifications(hass) == {}
