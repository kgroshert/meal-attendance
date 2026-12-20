"""Sensors for today and tomorrow."""

from datetime import date

from homeassistant.const import STATE_UNAVAILABLE
from pytest_homeassistant.common import async_fire_time_changed

from .conftest import set_person

TODAY = date(2026, 12, 20)
TOMORROW = date(2026, 12, 21)
DINNER = "sensor.meal_attendance_dinner_today"


async def test_counts(hass, setup_entry):
    names = ("Anna", "Ben", "Cleo", "Dora", "Emil", "Finn", "Gina", "Hugo")
    for name in names:
        set_person(hass, name.lower(), name)
    manager = (await setup_entry()).runtime_data
    for name, vote in zip(names[:7], "ynmpleh", strict=True):
        await manager.async_set_vote(
            TODAY, "dinner", f"person.{name.lower()}", vote, None
        )
    state = hass.states.get(DINNER)
    assert state.state == "6"
    expected = {
        "yes": ["Anna"],
        "no": ["Ben"],
        "maybe": ["Cleo"],
        "plus_one": ["Dora"],
        "eat_later": ["Emil"],
        "eat_early": ["Finn"],
        "in_a_hurry": ["Gina"],
        "no_answer": ["Hugo"],
    }
    assert {key: state.attributes[key] for key in expected} == expected


async def test_unknown_until_first_vote(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    assert hass.states.get(DINNER).state == "unknown"
    assert hass.states.get(DINNER).attributes["no_answer"] == ["Anna", "Ben"]
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "n", None)
    assert hass.states.get(DINNER).state == "0"


async def test_tomorrow_becomes_today(hass, setup_entry, freezer):
    manager = (await setup_entry()).runtime_data
    await manager.async_set_vote(TOMORROW, "lunch", "person.anna", "y", None)
    assert hass.states.get("sensor.meal_attendance_lunch_tomorrow").state == "1"
    assert hass.states.get("sensor.meal_attendance_lunch_today").state == "unknown"
    freezer.move_to("2026-12-21 00:00:01+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.meal_attendance_lunch_tomorrow").state == "unknown"
    assert hass.states.get("sensor.meal_attendance_lunch_today").state == "1"


async def test_all_six_exist_in_every_language(hass, setup_entry):
    hass.config.language = "de"
    entry = await setup_entry()
    assert sorted(hass.states.async_entity_ids("sensor")) == [
        f"sensor.meal_attendance_{meal}_{day}"
        for meal in ("breakfast", "dinner", "lunch")
        for day in ("today", "tomorrow")
    ]
    assert hass.states.get(DINNER).name == "Meal Attendance Abendessen heute"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert hass.states.get(DINNER).state == STATE_UNAVAILABLE
