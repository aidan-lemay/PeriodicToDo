"""Shared fixtures for Periodic ToDo tests."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

import custom_components  # noqa: F401  # Bind the repo package before PHCC adds its testing_config path.

pytest_plugins = "pytest_homeassistant_custom_component"

DOMAIN = "periodic_todo"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading the custom integration during tests."""
    yield


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return an unadded config entry for the integration."""
    return MockConfigEntry(domain=DOMAIN, title="Periodic ToDo", data={})


@pytest.fixture
async def setup_integration(hass, config_entry):
    """Set up the integration and return its config entry."""
    await hass.config.async_set_time_zone("UTC")
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
