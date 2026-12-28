"""Tests for the sidebar panel registration and WebSocket API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from .conftest import DOMAIN

MONTHLY = {"type": "interval", "every": 1, "unit": "months"}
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
OPTIONS = {
    "scopes": {"phones": PHONE_SCOPE, "legacy": LEGACY_SCOPE},
    "default_scopes": ["phones"],
    "default_reminder_interval_minutes": 60,
    "default_max_reminders": 0,
    "default_quiet_hours": None,
}


@pytest.fixture
def now(freezer):
    freezer.move_to("2026-12-28T12:00:00+00:00")
    return freezer


async def _setup(hass) -> MockConfigEntry:
    await hass.config.async_set_time_zone("UTC")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Periodic ToDo", data={}, options=OPTIONS
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


class WSClient:
    """Small helper around the test WebSocket client."""

    def __init__(self, ws) -> None:
        self.ws = ws
        self._next_id = 1
        self.events: list[dict] = []

    async def call(self, msg_type: str, **payload) -> dict:
        msg_id = self._next_id
        self._next_id += 1
        await self.ws.send_json({"id": msg_id, "type": msg_type, **payload})
        while True:
            message = await self.ws.receive_json()
            if message.get("type") == "event":
                self.events.append(message)
                continue
            if message.get("id") == msg_id:
                return message

    async def subscribe(self, msg_type: str = "periodic_todo/subscribe") -> int:
        msg_id = self._next_id
        self._next_id += 1
        await self.ws.send_json({"id": msg_id, "type": msg_type})
        while True:
            message = await self.ws.receive_json()
            if message.get("id") == msg_id and message.get("type") == "result":
                return msg_id


async def test_sidebar_panel_is_registered(hass, setup_integration) -> None:
    from homeassistant.components import frontend

    assert frontend.async_panel_exists(hass, "periodic_todo")
    panel = hass.data[frontend.DATA_PANELS]["periodic_todo"]
    assert panel.component_name == "custom"
    assert panel.sidebar_title == "Periodic ToDo"
    assert panel.sidebar_icon == "mdi:calendar-check"
    assert panel.require_admin is True
    custom = panel.config["_panel_custom"]
    assert custom["name"] == "periodic-todo-panel"
    assert custom["module_url"] == "/periodic_todo_static/periodic-todo-panel.js"

    bundle = (
        Path(__file__).parents[1]
        / "custom_components"
        / "periodic_todo"
        / "frontend"
        / "periodic-todo-panel.js"
    )
    assert bundle.is_file()
    assert "periodic-todo-panel" in bundle.read_text()


async def test_panel_script_is_served(hass, setup_integration, hass_client) -> None:
    client = await hass_client()
    response = await client.get("/periodic_todo_static/periodic-todo-panel.js")
    assert response.status == 200
    body = await response.text()
    assert "class PeriodicTodoPanel" in body
    await response.release()


async def test_panel_removed_with_entry(hass, setup_integration) -> None:
    from homeassistant.components import frontend

    assert frontend.async_panel_exists(hass, "periodic_todo")
    assert await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert not frontend.async_panel_exists(hass, "periodic_todo")


async def test_snapshot_and_task_commands(hass, now, hass_ws_client) -> None:
    await _setup(hass)
    hass.states.async_set("notify.phone", "idle")
    send_message = async_mock_service(hass, "notify", "send_message")

    raw_ws = await hass_ws_client(hass)
    try:
        ws = WSClient(raw_ws)
        result = await ws.call("periodic_todo/snapshot")
        assert result["success"] is True
        assert result["result"]["tasks"] == []
        assert result["result"]["options"]["default_scopes"] == ["phones"]
        assert result["result"]["time_zone"] == "UTC"

        result = await ws.call(
            "periodic_todo/create_task",
            name="Clean gutters",
            schedule=MONTHLY,
            first_due="2026-12-29T11:00:00+00:00",
        )
        assert result["success"] is True
        assert result["result"]["task_id"] == "clean_gutters"

        result = await ws.call("periodic_todo/snapshot")
        task = result["result"]["tasks"][0]
        assert task["id"] == "clean_gutters"
        assert task["name"] == "Clean gutters"
        assert task["status"] == "ok"
        assert task["overdue"] is False
        assert task["due_at"] == "2026-12-29T11:00:00+00:00"
        assert task["next_notification_at"] == "2026-12-29T11:00:00+00:00"
        assert task["scopes"] == ["phones"]
        assert task["reminder_interval_minutes"] == 60
        assert task["notification_count"] == 0
        assert task["quiet_hours"] is None
        assert task["quiet_hours_effective"] is None

        result = await ws.call(
            "periodic_todo/update_task",
            task_id="clean_gutters",
            name="Clean house gutters",
            schedule={"type": "calendar", "rule": "weekly", "weekdays": ["mon"], "time": "09:00"},
            scopes=["legacy"],
            reminder_interval_minutes=30,
            max_reminders=3,
            quiet_hours={"start": "22:00", "end": "07:00"},
        )
        assert result["success"] is True
        result = await ws.call("periodic_todo/snapshot")
        task = result["result"]["tasks"][0]
        assert task["name"] == "Clean house gutters"
        assert task["schedule"] == {
            "type": "calendar",
            "rule": "weekly",
            "weekdays": ["mon"],
            "time": "09:00",
        }
        assert task["scopes"] == ["legacy"]
        assert task["reminder_interval_minutes"] == 30
        assert task["max_reminders"] == 3
        assert task["quiet_hours"] == {"start": "22:00", "end": "07:00"}
        assert task["quiet_hours_effective"] == {"start": "22:00", "end": "07:00"}

        # Complete a task that is due now.
        result = await ws.call(
            "periodic_todo/update_task",
            task_id="clean_gutters",
            due_at="2026-12-28T11:00:00+00:00",
            scopes=[],
        )
        assert result["success"] is True
        assert send_message == []
        result = await ws.call(
            "periodic_todo/complete_task", task_id="clean_gutters"
        )
        assert result["success"] is True
        result = await ws.call("periodic_todo/snapshot")
        task = result["result"]["tasks"][0]
        assert task["completion_count"] == 1
        assert task["last_completed_at"] == "2026-12-28T12:00:00+00:00"
        assert task["due_at"] == "2027-01-04T09:00:00+00:00"

        # Snooze and validation errors.
        result = await ws.call(
            "periodic_todo/update_task",
            task_id="clean_gutters",
            scopes=["phones"],
            due_at="2026-12-28T11:00:00+00:00",
        )
        assert result["success"] is True
        assert len(send_message) == 1
        result = await ws.call(
            "periodic_todo/snooze_task", task_id="clean_gutters", minutes=60
        )
        assert result["success"] is True
        result = await ws.call("periodic_todo/snapshot")
        task = result["result"]["tasks"][0]
        assert task["status"] == "snoozed"
        assert task["snoozed_until"] == "2026-12-28T13:00:00+00:00"

        result = await ws.call(
            "periodic_todo/snooze_task", task_id="clean_gutters"
        )
        assert result["success"] is False
        assert result["error"]["code"] == "home_assistant_error"
        assert "Provide exactly one of until or minutes" in result["error"]["message"]

        result = await ws.call(
            "periodic_todo/update_task",
            task_id="clean_gutters",
            scopes=["missing"],
        )
        assert result["success"] is False
        assert "Scope missing does not exist" in result["error"]["message"]

        result = await ws.call(
            "periodic_todo/create_task",
            name="Bad",
            schedule={"type": "interval", "every": 0, "unit": "days"},
        )
        assert result["success"] is False
        assert result["error"]["code"] == "invalid_format"

        result = await ws.call(
            "periodic_todo/delete_task", task_id="clean_gutters"
        )
        assert result["success"] is True
        result = await ws.call("periodic_todo/snapshot")
        assert result["result"]["tasks"] == []
        assert result["result"]["options"]["scopes"]["phones"] == PHONE_SCOPE
    finally:
        await raw_ws.close()


async def test_save_options_and_subscription(hass, now, hass_ws_client) -> None:
    entry = await _setup(hass)

    raw_ws = await hass_ws_client(hass)
    try:
        ws = WSClient(raw_ws)
        sub_id = await ws.subscribe()
        result = await ws.call(
            "periodic_todo/create_task",
            name="Clean gutters",
            schedule=MONTHLY,
            first_due="2026-12-29T11:00:00+00:00",
            scopes=[],
        )
        assert result["success"] is True
        assert any(event["id"] == sub_id for event in ws.events)

        new_options = json.loads(json.dumps(OPTIONS))
        new_options["scopes"]["extra"] = {
            "notify_entities": [],
            "notify_services": ["other_service"],
            "persistent": False,
        }
        new_options["default_scopes"] = ["extra"]
        new_options["default_reminder_interval_minutes"] = 15
        new_options["default_max_reminders"] = 4
        new_options["default_quiet_hours"] = {"start": "22:00", "end": "07:00"}

        events_before = len(ws.events)
        result = await ws.call(
            "periodic_todo/save_options", options=new_options
        )
        assert result["success"] is True
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.LOADED
        assert entry.options["default_scopes"] == ["extra"]
        assert entry.options["default_reminder_interval_minutes"] == 15
        assert entry.options["default_max_reminders"] == 4
        assert entry.options["default_quiet_hours"] == {
            "start": "22:00",
            "end": "07:00",
        }
        assert entry.options["scopes"]["extra"]["notify_services"] == [
            "other_service"
        ]

        # Options save broadcasts a refresh event.
        result = await ws.call("periodic_todo/snapshot")
        assert len(ws.events) > events_before
        assert result["result"]["options"]["default_scopes"] == ["extra"]
        assert len(result["result"]["tasks"]) == 1

        # Invalid options are rejected without touching the entry.
        bad_options = json.loads(json.dumps(new_options))
        bad_options["default_scopes"] = ["missing"]
        result = await ws.call(
            "periodic_todo/save_options", options=bad_options
        )
        assert result["success"] is False
        assert "Invalid options" in result["error"]["message"]
        assert entry.options["default_scopes"] == ["extra"]
    finally:
        await raw_ws.close()


async def test_websocket_requires_admin(
    hass, now, hass_ws_client, hass_read_only_access_token
) -> None:
    await _setup(hass)
    raw_ws = await hass_ws_client(
        hass, access_token=hass_read_only_access_token
    )
    try:
        ws = WSClient(raw_ws)
        calls = (
            ("periodic_todo/snapshot", {}),
            ("periodic_todo/subscribe", {}),
            (
                "periodic_todo/create_task",
                {
                    "name": "Blocked",
                    "schedule": {"type": "interval", "every": 1, "unit": "days"},
                },
            ),
            ("periodic_todo/save_options", {"options": OPTIONS}),
        )
        for msg_type, payload in calls:
            result = await ws.call(msg_type, **payload)
            assert result["success"] is False
            assert result["error"]["code"] == "unauthorized"
    finally:
        await raw_ws.close()
