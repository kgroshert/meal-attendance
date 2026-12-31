"""Live data for the card."""

from datetime import date

import pytest
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_fire_time_changed

from .conftest import DOMAIN, set_person

TODAY = date(2026, 12, 20)


@pytest.fixture
def subscribe(
    hass, hass_ws_client, hass_read_only_user, hass_read_only_access_token
):
    """Subscribe as a user without admin rights."""

    async def _subscribe():
        # The fixture's token expired when setup_entry moved the clock
        refresh_token = next(iter(hass_read_only_user.refresh_tokens.values()))
        token = hass.auth.async_create_access_token(refresh_token)
        client = await hass_ws_client(hass, token)
        await client.send_json_auto_id({"type": "meal_attendance/subscribe"})
        result = await client.receive_json()
        assert result["success"], result
        return client, (await client.receive_json())["event"]

    return _subscribe


async def test_non_admin_gets_data(hass, setup_entry, subscribe):
    entry = await setup_entry()
    await entry.runtime_data.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    _, data = await subscribe()
    assert data["today"] == "2026-12-20"
    assert data["dates"] == [
        *(f"2026-12-{day}" for day in range(20, 32)),
        "2027-01-01",
        "2027-01-02",
    ]
    assert data["meals"] == ["breakfast", "lunch", "dinner"]
    assert "".join(vote["code"] for vote in data["vote_types"]) == "ynmpleh"
    assert data["vote_types"][0] == {
        "code": "y",
        "icon": "mdi:check-circle",
        "color": "var(--success-color, green)",
        "labels": {"en": "Yes", "de": "Ja"},
    }
    assert data["default_cycles"] == {
        "breakfast": "ynmpleh",
        "lunch": "ynmpleh",
        "dinner": "ynmpleh",
    }
    assert data["people"] == [
        {"id": "person.anna", "name": "Anna", "editable": True},
        {"id": "person.ben", "name": "Ben", "editable": True},
    ]
    assert data["votes"] == {"2026-12-20": {"dinner": {"person.anna": "y"}}}


async def test_vote_is_pushed_before_the_action_returns(hass, setup_entry, subscribe):
    await setup_entry()
    client, _ = await subscribe()
    await client.send_json_auto_id(
        {
            "type": "call_service",
            "domain": DOMAIN,
            "service": "set_vote",
            "service_data": {
                "date": "2026-12-20",
                "meal": "lunch",
                "person": "person.ben",
                "vote": "n",
            },
        }
    )
    first = await client.receive_json()
    second = await client.receive_json()
    assert first["type"] == "event"
    assert first["event"]["votes"] == {"2026-12-20": {"lunch": {"person.ben": "n"}}}
    assert second["type"] == "result"
    assert second["success"]


async def test_midnight_pushes_new_dates(hass, setup_entry, subscribe, freezer):
    await setup_entry()
    client, _ = await subscribe()
    freezer.move_to("2026-12-21 00:00:01+01:00")
    async_fire_time_changed(hass)
    data = (await client.receive_json())["event"]
    assert data["today"] == "2026-12-21"
    assert data["dates"][0] == "2026-12-21"


async def test_editable_depends_on_the_viewer(
    hass, setup_entry, subscribe, hass_read_only_user
):
    set_person(hass, "anna", "Anna", hass_read_only_user.id)
    set_person(hass, "ben", "Ben", "other")
    set_person(hass, "cleo", "Cleo")
    await setup_entry(restrict_editing=True)
    _, data = await subscribe()
    assert [(p["name"], p["editable"]) for p in data["people"]] == [
        ("Anna", True),
        ("Ben", False),
        ("Cleo", False),
    ]


async def test_special_characters_stay_unchanged(hass, setup_entry, subscribe):
    set_person(hass, "tom", "<b>Tom & Co")
    await setup_entry()
    _, data = await subscribe()
    assert data["people"][0]["name"] == "<b>Tom & Co"


async def test_past_votes_are_not_sent(hass, setup_entry, subscribe, hass_storage):
    hass_storage[DOMAIN] = {
        "version": 1,
        "minor_version": 1,
        "key": DOMAIN,
        "data": {
            "votes": {"2026-12-19": {"dinner": {"person.anna": {"vote": "y"}}}}
        },
    }
    await setup_entry()
    _, data = await subscribe()
    assert data["votes"] == {}


async def test_unload_and_not_loaded(hass, setup_entry, subscribe):
    entry = await setup_entry()
    client, _ = await subscribe()
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (await client.receive_json())["event"] == {"unavailable": True}
    await client.send_json_auto_id({"type": "meal_attendance/subscribe"})
    assert (await client.receive_json())["error"]["code"] == "not_loaded"
    # The card may still clean up its old subscription
    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": 1})
    assert (await client.receive_json())["success"]


async def test_unsubscribe_stops_updates(hass, setup_entry, subscribe):
    entry = await setup_entry()
    client, _ = await subscribe()
    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": 1})
    assert (await client.receive_json())["success"]
    await entry.runtime_data.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    await client.send_json_auto_id({"type": "ping"})
    assert (await client.receive_json())["type"] == "pong"


async def test_not_set_up(hass, hass_ws_client):
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "meal_attendance/subscribe"})
    assert (await client.receive_json())["error"]["code"] == "not_loaded"
