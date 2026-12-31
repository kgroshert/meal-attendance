"""Empty votes are filled in when a day gets close."""

from datetime import date, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.helpers.storage import Store
from pytest_homeassistant.common import async_capture_events, async_fire_time_changed

from .conftest import set_person

TODAY = date(2026, 12, 20)
ON = {"fill_meals": ["breakfast", "dinner"], "fill_days": 5, "fill_vote": "n"}


def votes(manager, meal: str, person_id: str = "person.anna") -> str:
    """Return the votes of the next seven days, with a dot for no answer."""
    codes = [manager.get_vote(day, meal, person_id) for day in manager.dates[:7]]
    return "".join("." if code == "unknown" else code for code in codes)


async def move_to(hass, freezer, moment: str) -> None:
    freezer.move_to(moment)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_off_by_default(hass, setup_entry, freezer):
    manager = (await setup_entry()).runtime_data
    await move_to(hass, freezer, "2026-12-21 00:00:01+01:00")
    assert votes(manager, "dinner") == "......."


@pytest.mark.parametrize(
    ("days", "vote", "expected"),
    [(0, "n", "n......"), (5, "n", "nnnnnn."), (6, "m", "mmmmmmm")],
)
async def test_fills_near_days(hass, setup_entry, days, vote, expected):
    options = {**ON, "fill_days": days, "fill_vote": vote}
    manager = (await setup_entry(**options)).runtime_data
    for person_id in ("person.anna", "person.ben"):
        assert votes(manager, "breakfast", person_id) == expected
        assert votes(manager, "dinner", person_id) == expected
    assert votes(manager, "lunch") == "......."


async def test_fills_all_days(hass, setup_entry):
    manager = (await setup_entry(**{**ON, "fill_days": 13})).runtime_data
    filled = [manager.votes_for(day, "dinner") for day in manager.dates]
    assert filled == [{"person.anna": "n", "person.ben": "n"}] * 14


async def test_new_day_is_filled(hass, setup_entry, freezer):
    manager = (await setup_entry(**ON)).runtime_data
    changed = Mock()
    manager.async_add_listener(changed)
    await move_to(hass, freezer, "2026-12-21 00:00:01+01:00")
    assert votes(manager, "dinner") == "nnnnnn."
    changed.assert_called_once_with()


async def test_votes_are_kept(hass, setup_entry, freezer):
    manager = (await setup_entry(**ON)).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    far = TODAY + timedelta(days=6)
    await manager.async_set_vote(far, "dinner", "person.anna", "p", None)
    await move_to(hass, freezer, "2026-12-20 13:00:01+01:00")
    assert votes(manager, "dinner") == "ynnnnnp"
    await move_to(hass, freezer, "2026-12-21 00:00:01+01:00")
    assert votes(manager, "dinner") == "nnnnnp."


async def test_cleared_vote_is_filled_at_the_next_hour(hass, setup_entry, freezer):
    manager = (await setup_entry(**ON)).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "unknown", None)
    assert votes(manager, "dinner") == ".nnnnn."
    await move_to(hass, freezer, "2026-12-20 13:00:01+01:00")
    assert votes(manager, "dinner") == "nnnnnn."


async def test_quiet_hour_does_nothing(hass, setup_entry, freezer):
    manager = (await setup_entry(**ON)).runtime_data
    changed = Mock()
    manager.async_add_listener(changed)
    with patch.object(Store, "async_save", AsyncMock()) as save:
        await move_to(hass, freezer, "2026-12-20 13:00:01+01:00")
    save.assert_not_called()
    changed.assert_not_called()


async def test_new_person_is_filled(hass, setup_entry, freezer):
    manager = (await setup_entry(**ON)).runtime_data
    set_person(hass, "cleo", "Cleo")
    await move_to(hass, freezer, "2026-12-20 13:00:01+01:00")
    assert votes(manager, "dinner", "person.cleo") == "nnnnnn."


async def test_filling_is_not_announced(hass, setup_entry, freezer):
    events = async_capture_events(hass, "meal_vote_changed")
    manager = (await setup_entry(**ON)).runtime_data
    await move_to(hass, freezer, "2026-12-21 00:00:01+01:00")
    await move_to(hass, freezer, "2026-12-21 00:00:10+01:00")
    assert events == []
    tomorrow = TODAY + timedelta(days=1)
    await manager.async_set_vote(tomorrow, "dinner", "person.anna", "y", None)
    await move_to(hass, freezer, "2026-12-21 00:00:20+01:00")
    assert [(e.data["from_vote"], e.data["vote"]) for e in events] == [("n", "y")]


async def test_changed_settings_apply_right_away(hass, setup_entry):
    entry = await setup_entry()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], ON)
    await hass.async_block_till_done()
    assert votes(entry.runtime_data, "dinner") == "nnnnnn."


async def test_failed_fill_is_tried_again(hass, setup_entry, freezer, caplog):
    manager = (await setup_entry(**ON)).runtime_data
    with patch.object(Store, "async_save", AsyncMock()):
        await move_to(hass, freezer, "2026-12-21 00:00:01+01:00")
    assert votes(manager, "dinner") == "nnnnn.."
    assert "Trying again" in caplog.text
    await move_to(hass, freezer, "2026-12-21 01:00:01+01:00")
    assert votes(manager, "dinner") == "nnnnnn."
