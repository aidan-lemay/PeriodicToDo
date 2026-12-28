"""Config and options flow for Periodic ToDo."""

from __future__ import annotations

import re
from typing import Any

import probatio as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)

from .const import DOMAIN, NAME
from .notifications import (
    normalize_default_scopes,
    normalize_max_reminders,
    normalize_options,
    normalize_quiet_hours,
    normalize_reminder_interval_minutes,
    normalize_scope,
    normalize_scope_id,
)

CONF_DEFAULT_INTERVAL = "default_reminder_interval_minutes"
CONF_DEFAULT_MAX = "default_max_reminders"
CONF_DEFAULT_SCOPES = "default_scopes"
CONF_QUIET_START = "quiet_hours_start"
CONF_QUIET_END = "quiet_hours_end"
CONF_SCOPE_ID = "scope_id"
CONF_NOTIFY_ENTITIES = "notify_entities"
CONF_NOTIFY_SERVICES = "notify_services"
CONF_PERSISTENT = "persistent"


def _quiet_hours_from_form(start: Any, end: Any) -> dict[str, str] | None:
    start_text = start.strip() if isinstance(start, str) else ""
    end_text = end.strip() if isinstance(end, str) else ""
    if not start_text and not end_text:
        return None
    if not start_text or not end_text:
        raise vol.Invalid("both quiet hours fields are required")
    return normalize_quiet_hours({"start": start_text, "end": end_text})


class PeriodicTodoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Periodic ToDo."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PeriodicTodoOptionsFlow:
        """Return the options flow."""
        return PeriodicTodoOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the single Periodic ToDo config entry."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(title=NAME, data={})

        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))


class PeriodicTodoOptionsFlow(OptionsFlowWithReload):
    """Manage notification defaults and scopes."""

    def _current_options(self) -> dict[str, Any]:
        return normalize_options(self.config_entry.options)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options menu."""
        options = self._current_options()
        menu = ["defaults", "scope"]
        if options["scopes"]:
            menu.append("remove_scope")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_defaults(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit reminder defaults."""
        options = self._current_options()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                quiet = _quiet_hours_from_form(
                    user_input.get(CONF_QUIET_START),
                    user_input.get(CONF_QUIET_END),
                )
                new_options = {
                    **options,
                    CONF_DEFAULT_INTERVAL: normalize_reminder_interval_minutes(
                        user_input[CONF_DEFAULT_INTERVAL]
                    ),
                    CONF_DEFAULT_MAX: normalize_max_reminders(
                        user_input[CONF_DEFAULT_MAX]
                    ),
                    CONF_DEFAULT_SCOPES: normalize_default_scopes(
                        user_input.get(CONF_DEFAULT_SCOPES, []), options["scopes"]
                    ),
                    "default_quiet_hours": quiet,
                }
            except (vol.Invalid, KeyError, TypeError):
                errors["base"] = "invalid_options"
            else:
                return self.async_create_entry(title="", data=new_options)

        quiet_hours = options["default_quiet_hours"] or {}
        fields: dict[Any, Any] = {
            vol.Required(
                CONF_DEFAULT_INTERVAL,
                default=options["default_reminder_interval_minutes"],
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1, max=525600, step=1, mode=NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_DEFAULT_MAX, default=options["default_max_reminders"]
            ): NumberSelector(
                NumberSelectorConfig(min=0, step=1, mode=NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_QUIET_START,
                description={"suggested_value": quiet_hours.get("start")},
            ): TextSelector(),
            vol.Optional(
                CONF_QUIET_END,
                description={"suggested_value": quiet_hours.get("end")},
            ): TextSelector(),
        }
        if options["scopes"]:
            fields[
                vol.Optional(
                    CONF_DEFAULT_SCOPES, default=options["default_scopes"]
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=scope_id, label=scope_id)
                        for scope_id in sorted(options["scopes"])
                    ],
                    multiple=True,
                )
            )
        return self.async_show_form(
            step_id="defaults", data_schema=vol.Schema(fields), errors=errors
        )

    async def async_step_scope(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add or replace a notification scope."""
        options = self._current_options()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                scope_id = normalize_scope_id(user_input[CONF_SCOPE_ID])
                services_text = user_input.get(CONF_NOTIFY_SERVICES) or ""
                service_names = [
                    part.strip()
                    for part in re.split(r"[,\n]+", services_text)
                    if part.strip()
                ]
                scope = normalize_scope(
                    {
                        CONF_NOTIFY_ENTITIES: user_input.get(CONF_NOTIFY_ENTITIES)
                        or [],
                        CONF_NOTIFY_SERVICES: service_names,
                        CONF_PERSISTENT: bool(
                            user_input.get(CONF_PERSISTENT, False)
                        ),
                    }
                )
                scopes = {**options["scopes"], scope_id: scope}
                new_options = {
                    **options,
                    "scopes": scopes,
                    "default_scopes": normalize_default_scopes(
                        options["default_scopes"], scopes
                    ),
                }
            except (vol.Invalid, KeyError, TypeError):
                errors["base"] = "invalid_scope"
            else:
                return self.async_create_entry(title="", data=new_options)

        schema = vol.Schema(
            {
                vol.Required(CONF_SCOPE_ID): TextSelector(),
                vol.Optional(CONF_NOTIFY_ENTITIES): EntitySelector(
                    EntitySelectorConfig(
                        filter={"domain": "notify"}, multiple=True
                    )
                ),
                vol.Optional(CONF_NOTIFY_SERVICES): TextSelector(),
                vol.Optional(CONF_PERSISTENT, default=False): BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="scope", data_schema=schema, errors=errors
        )

    async def async_step_remove_scope(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove a notification scope."""
        options = self._current_options()
        scope_ids = sorted(options["scopes"])
        if not scope_ids:
            return self.async_abort(reason="no_scopes")
        errors: dict[str, str] = {}
        if user_input is not None:
            scope_id = user_input.get(CONF_SCOPE_ID)
            if scope_id not in options["scopes"]:
                errors["base"] = "invalid_scope"
            else:
                scopes = {
                    key: value
                    for key, value in options["scopes"].items()
                    if key != scope_id
                }
                new_options = {
                    **options,
                    "scopes": scopes,
                    "default_scopes": [
                        item
                        for item in options["default_scopes"]
                        if item != scope_id
                    ],
                }
                return self.async_create_entry(title="", data=new_options)

        schema = vol.Schema(
            {
                vol.Required(CONF_SCOPE_ID): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=scope_id, label=scope_id)
                            for scope_id in scope_ids
                        ]
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="remove_scope", data_schema=schema, errors=errors
        )
