"""Tests for config flow and integration setup."""

from __future__ import annotations

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType

from .conftest import DOMAIN


async def test_config_flow_creates_single_entry(hass) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Periodic ToDo"
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_setup_without_tasks_creates_global_sensors(hass, setup_integration) -> None:
    assert setup_integration.state is ConfigEntryState.LOADED

    overdue = hass.states.get("sensor.periodic_todo_overdue_count")
    next_due = hass.states.get("sensor.periodic_todo_next_due")
    assert overdue is not None
    assert overdue.state == "0"
    assert next_due is not None
    assert next_due.state == "unknown"
