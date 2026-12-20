"""Setup and settings in the UI."""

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
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_EXEMPT_USERS,
    CONF_KEEP_DAYS,
    CONF_RESTRICT,
    DEFAULT_OPTIONS,
    DOMAIN,
)


class MealAttendanceConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the integration."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "MealAttendanceOptionsFlow":
        """Return the settings flow."""
        return MealAttendanceOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation; there is nothing to fill in."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(
            title="Meal Attendance", data={}, options=DEFAULT_OPTIONS
        )


class MealAttendanceOptionsFlow(OptionsFlowWithReload):
    """Change the settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and save the settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options = {**DEFAULT_OPTIONS, **self.config_entry.options}
        users = {
            user.id: user.name or user.id
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated
        }
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_KEEP_DAYS, default=options[CONF_KEEP_DAYS]
                    ): vol.All(
                        NumberSelector(
                            NumberSelectorConfig(
                                min=0, max=365, step=1, mode=NumberSelectorMode.BOX
                            )
                        ),
                        vol.Coerce(int),
                    ),
                    vol.Required(
                        CONF_RESTRICT, default=options[CONF_RESTRICT]
                    ): BooleanSelector(),
                    vol.Required(
                        CONF_EXEMPT_USERS,
                        default=[
                            user_id
                            for user_id in options[CONF_EXEMPT_USERS]
                            if user_id in users
                        ],
                    ): SelectSelector(
                        SelectSelectorConfig(
                            multiple=True,
                            options=[
                                SelectOptionDict(value=user_id, label=name)
                                for user_id, name in users.items()
                            ],
                        )
                    ),
                }
            ),
        )
