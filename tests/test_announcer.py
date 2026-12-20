"""Changes are bundled into events."""

from datetime import date, timedelta

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Context
from pytest_homeassistant.common import async_capture_events, async_fire_time_changed

TODAY = date(2026, 12, 20)
EVENT = "meal_vote_changed"


async def vote(entry, person_id, *votes, context=None) -> None:
    for code in votes:
        await entry.runtime_data.async_set_vote(
            TODAY, "dinner", person_id, code, context
        )


async def wait(hass, freezer, seconds) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_event_content(hass, setup_entry, freezer):
    entry = await setup_entry()
    await vote(entry, "person.ben", "m")
    await wait(hass, freezer, 6)
    events = async_capture_events(hass, EVENT)
    context = Context(user_id="ben")
    await vote(entry, "person.ben", "y", context=context)
    await wait(hass, freezer, 6)
    assert len(events) == 1
    assert events[0].context is context
    assert events[0].data == {
        "person": "Ben",
        "person_id": "person.ben",
        "date": "2026-12-20",
        "day": "sunday",
        "meal": "dinner",
        "from_vote": "m",
        "vote": "y",
    }


async def test_several_taps_make_one_event(hass, setup_entry, freezer):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    for code in "ypl":
        await vote(entry, "person.anna", code)
        await wait(hass, freezer, 3)
    assert events == []
    await wait(hass, freezer, 3)
    assert [(e.data["from_vote"], e.data["vote"]) for e in events] == [("unknown", "l")]


async def test_back_to_start_makes_no_event(hass, setup_entry, freezer):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    await vote(entry, "person.anna", "y", "n", "unknown")
    await wait(hass, freezer, 6)
    assert events == []


async def test_two_people_make_two_events(hass, setup_entry, freezer):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    await vote(entry, "person.anna", "y")
    await vote(entry, "person.ben", "n")
    await wait(hass, freezer, 6)
    assert {e.data["person"] for e in events} == {"Anna", "Ben"}
    assert len(events) == 2


async def test_no_event_before_five_seconds(hass, setup_entry, freezer):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    await vote(entry, "person.anna", "y")
    await wait(hass, freezer, 4)
    assert events == []


async def test_saving_settings_still_announces(hass, setup_entry, freezer):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    await vote(entry, "person.anna", "y")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await wait(hass, freezer, 6)
    assert len(events) == 1


async def test_stop_drops_waiting_events(hass, setup_entry, freezer, hass_storage):
    entry = await setup_entry()
    events = async_capture_events(hass, EVENT)
    await vote(entry, "person.anna", "y")
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    await wait(hass, freezer, 6)
    assert events == []
    assert hass_storage["meal_attendance"]["data"]["votes"]
