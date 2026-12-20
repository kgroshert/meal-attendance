"""The set_vote action and its permissions."""

from datetime import date

import probatio as vol
import pytest
from homeassistant.core import Context
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from .conftest import DOMAIN, set_person

TODAY = date(2026, 12, 20)


async def set_vote(hass, user_id=None, **changes) -> None:
    data = {
        "date": "2026-12-20",
        "meal": "dinner",
        "person": "person.ben",
        "vote": "y",
        **changes,
    }
    await hass.services.async_call(
        DOMAIN, "set_vote", data, blocking=True, context=Context(user_id=user_id)
    )


@pytest.mark.parametrize(
    ("restrict", "caller", "target", "allowed"),
    [
        (False, "anna", "person.ben", True),
        (True, "anna", "person.anna", True),
        (True, "anna", "person.ben", False),
        (True, "tablet", "person.ben", True),
        (True, "admin", "person.ben", False),
        (True, "unlinked", "person.ben", False),
        (True, None, "person.ben", True),
    ],
)
async def test_permissions(
    hass, setup_entry, hass_admin_user, restrict, caller, target, allowed
):
    set_person(hass, "anna", "Anna", "anna")
    set_person(hass, "ben", "Ben")
    entry = await setup_entry(restrict_editing=restrict, exempt_users=["tablet"])
    user_id = hass_admin_user.id if caller == "admin" else caller
    if allowed:
        await set_vote(hass, user_id, person=target)
    else:
        with pytest.raises(ServiceValidationError) as error:
            await set_vote(hass, user_id, person=target)
        assert error.value.translation_key == "not_allowed"
    expected = "y" if allowed else "unknown"
    assert entry.runtime_data.get_vote(TODAY, "dinner", target) == expected


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("date", "2026-12-19"),
        ("date", "2026-12-27"),
        ("meal", "brunch"),
        ("person", "person.nobody"),
        ("vote", "x"),
    ],
)
async def test_bad_input_is_refused(hass, setup_entry, hass_storage, field, value):
    await setup_entry()
    with pytest.raises((ServiceValidationError, vol.Invalid)):
        await set_vote(hass, **{field: value})
    assert DOMAIN not in hass_storage


async def test_last_day_of_window_is_allowed(hass, setup_entry):
    entry = await setup_entry()
    await set_vote(hass, date="2026-12-26", meal="lunch")
    vote = entry.runtime_data.get_vote(date(2026, 12, 26), "lunch", "person.ben")
    assert vote == "y"


async def test_vote_for_yesterday_after_midnight(
    hass, setup_entry, hass_storage, freezer
):
    await setup_entry()
    freezer.move_to("2026-12-21 00:00:01+01:00")
    with pytest.raises(ServiceValidationError) as error:
        await set_vote(hass)
    assert error.value.translation_key == "date_out_of_range"
    assert DOMAIN not in hass_storage


async def test_not_set_up(hass):
    assert await async_setup_component(hass, DOMAIN, {})
    with pytest.raises(ServiceValidationError) as error:
        await set_vote(hass)
    assert error.value.translation_key == "not_loaded"
