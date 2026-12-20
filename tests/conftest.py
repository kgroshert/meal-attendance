"""Shared fixtures."""

from collections.abc import Awaitable, Callable

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

DOMAIN = "meal_attendance"

SetupEntry = Callable[..., Awaitable[MockConfigEntry]]


def set_person(
    hass: HomeAssistant,
    object_id: str,
    name: str | None = None,
    user_id: str | None = None,
    state: str = "home",
) -> None:
    """Create or change a person."""
    attributes = {"user_id": user_id} if user_id else {}
    if name is not None:
        attributes["friendly_name"] = name
    hass.states.async_set(f"person.{object_id}", state, attributes)


@pytest.fixture
def setup_entry(hass: HomeAssistant, freezer) -> SetupEntry:
    """Return a function that sets up the integration on 2026-12-20, 12:00."""

    async def _setup(**options) -> MockConfigEntry:
        await hass.config.async_set_time_zone("Europe/Berlin")
        freezer.move_to("2026-12-20 12:00:00+01:00")
        if not hass.states.async_entity_ids("person"):
            set_person(hass, "anna", "Anna")
            set_person(hass, "ben", "Ben")
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Meal Attendance",
            options={
                "keep_days": 30,
                "restrict_editing": False,
                "exempt_users": [],
                **options,
            },
        )
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        return entry

    return _setup
