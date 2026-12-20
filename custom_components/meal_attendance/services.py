"""The set_vote action."""

from typing import NoReturn

import probatio as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, MEALS, UNKNOWN, VOTES
from .manager import MealAttendanceManager
from .permissions import may_edit

SERVICE_SET_VOTE = "set_vote"

SET_VOTE_SCHEMA = vol.Schema(
    {
        vol.Required("date"): cv.date,
        vol.Required("meal"): vol.In(MEALS),
        vol.Required("person"): cv.entity_id,
        vol.Required("vote"): vol.In([*VOTES, UNKNOWN]),
    }
)


def _refuse(key: str) -> NoReturn:
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


@callback
def async_get_manager(hass: HomeAssistant) -> MealAttendanceManager | None:
    """Return the manager if the integration is set up and running."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    return None


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the action."""

    async def set_vote(call: ServiceCall) -> None:
        manager = async_get_manager(hass)
        if manager is None:
            _refuse("not_loaded")
        if call.data["date"] not in manager.dates:
            _refuse("date_out_of_range")
        person = next((p for p in manager.people if p.id == call.data["person"]), None)
        if person is None:
            _refuse("unknown_person")
        if not may_edit(manager.entry.options, person, call.context.user_id):
            _refuse("not_allowed")
        await manager.async_set_vote(
            call.data["date"],
            call.data["meal"],
            person.id,
            call.data["vote"],
            call.context,
        )

    hass.services.async_register(DOMAIN, SERVICE_SET_VOTE, set_vote, SET_VOTE_SCHEMA)
