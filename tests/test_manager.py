"""Votes, storage, voting window and cleanup."""

import asyncio
from datetime import date, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import CoreState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util.file import WriteError
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from .conftest import DOMAIN, set_person

TODAY = date(2026, 12, 20)


def stored(*days: str, vote: str = "y") -> dict:
    """Return a storage file with a dinner vote by Anna on each day."""
    return {
        "version": 1,
        "minor_version": 1,
        "key": DOMAIN,
        "data": {
            "votes": {day: {"dinner": {"person.anna": {"vote": vote}}} for day in days}
        },
    }


def votes_on_disk(hass_storage) -> dict:
    return hass_storage[DOMAIN]["data"]["votes"]


async def test_vote_is_stored_by_date(hass, setup_entry, hass_storage):
    manager = (await setup_entry()).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    assert votes_on_disk(hass_storage) == {
        "2026-12-20": {"dinner": {"person.anna": {"vote": "y"}}}
    }
    assert manager.get_vote(TODAY, "dinner", "person.anna") == "y"


async def test_votes_survive_a_restart(hass, setup_entry, hass_storage):
    hass_storage[DOMAIN] = stored("2026-12-21")
    manager = (await setup_entry()).runtime_data
    assert manager.votes_for(date(2026, 12, 21), "dinner") == {"person.anna": "y"}


async def test_clearing_removes_empty_branches(hass, setup_entry, hass_storage):
    manager = (await setup_entry()).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "unknown", None)
    assert votes_on_disk(hass_storage) == {}


async def test_parallel_votes_both_survive(hass, setup_entry, hass_storage):
    manager = (await setup_entry()).runtime_data
    await asyncio.gather(
        manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None),
        manager.async_set_vote(TODAY, "dinner", "person.ben", "n", None),
    )
    assert votes_on_disk(hass_storage)["2026-12-20"]["dinner"] == {
        "person.anna": {"vote": "y"},
        "person.ben": {"vote": "n"},
    }


async def test_same_vote_again_does_nothing(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    changed, voted = Mock(), Mock()
    manager.async_add_listener(changed)
    manager.async_add_vote_listener(voted)
    with patch.object(Store, "async_save") as save:
        await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    save.assert_not_called()
    changed.assert_not_called()
    voted.assert_not_called()


async def test_listeners_are_told(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    changed, voted = Mock(), Mock()
    manager.async_add_listener(changed)
    remove = manager.async_add_vote_listener(voted)
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    changed.assert_called_once_with()
    voted.assert_called_once_with(TODAY, "dinner", "person.anna", "unknown", "y", None)
    remove()
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "n", None)
    voted.assert_called_once()


async def test_failed_save_changes_nothing(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    changed, voted = Mock(), Mock()
    manager.async_add_listener(changed)
    manager.async_add_vote_listener(voted)
    # Home Assistant only logs a failed write, so nothing is raised here
    with (
        patch.object(Store, "async_save", AsyncMock()),
        pytest.raises(HomeAssistantError),
    ):
        await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    assert manager.get_vote(TODAY, "dinner", "person.anna") == "unknown"
    changed.assert_not_called()
    voted.assert_not_called()


@pytest.mark.parametrize(
    ("keep_days", "kept"), [(30, ["2026-11-20", "2026-12-19"]), (0, [])]
)
async def test_cleanup_on_start(hass, setup_entry, hass_storage, keep_days, kept):
    hass_storage[DOMAIN] = stored("2026-11-19", "2026-11-20", "2026-12-19")
    await setup_entry(keep_days=keep_days)
    assert list(votes_on_disk(hass_storage)) == kept


async def test_midnight_moves_window_and_cleans_up(
    hass, setup_entry, hass_storage, freezer
):
    hass_storage[DOMAIN] = stored("2026-12-20", "2026-12-21")
    manager = (await setup_entry(keep_days=0)).runtime_data
    changed = Mock()
    manager.async_add_listener(changed)
    freezer.move_to("2026-12-21 00:00:01+01:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert manager.today == date(2026, 12, 21)
    assert manager.dates[0] == date(2026, 12, 21)
    assert list(votes_on_disk(hass_storage)) == ["2026-12-21"]
    changed.assert_called_once_with()


async def test_window_across_clock_change(hass, setup_entry, freezer):
    manager = (await setup_entry()).runtime_data
    freezer.move_to("2026-10-24 23:30:00+02:00")
    first = date(2026, 10, 24)
    assert manager.dates == [first + timedelta(days=n) for n in range(14)]


async def test_unknown_code_counts_as_no_answer(hass, setup_entry, hass_storage):
    hass_storage[DOMAIN] = stored("2026-12-20", vote="x")
    manager = (await setup_entry()).runtime_data
    assert manager.get_vote(TODAY, "dinner", "person.anna") == "unknown"
    assert manager.votes_for(TODAY, "dinner") == {}


async def test_removed_person_is_ignored(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    hass.states.async_remove("person.anna")
    await hass.async_block_till_done()
    assert [person.id for person in manager.people] == ["person.ben"]
    assert manager.votes_for(TODAY, "dinner") == {}


async def test_new_or_renamed_person_notifies_listeners(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    changed = Mock()
    manager.async_add_listener(changed)
    set_person(hass, "cleo", "cleo")
    await hass.async_block_till_done()
    assert [person.name for person in manager.people] == ["Anna", "Ben", "cleo"]
    set_person(hass, "anna", "Zoe")
    await hass.async_block_till_done()
    assert [person.name for person in manager.people] == ["Ben", "cleo", "Zoe"]
    assert changed.call_count == 2


async def test_person_without_name(hass, setup_entry):
    set_person(hass, "dora")
    manager = (await setup_entry()).runtime_data
    assert [(p.id, p.user_id) for p in manager.people] == [("person.dora", None)]
    assert manager.people[0].name


async def test_person_leaving_home_does_not_notify(hass, setup_entry):
    manager = (await setup_entry()).runtime_data
    changed = Mock()
    manager.async_add_listener(changed)
    set_person(hass, "anna", "Anna", state="not_home")
    await hass.async_block_till_done()
    changed.assert_not_called()


async def test_failed_cleanup_does_not_stop_the_setup(hass, setup_entry, hass_storage):
    hass_storage[DOMAIN] = stored("2026-11-01", "2026-12-21")
    with patch.object(Store, "_async_write_data", side_effect=WriteError("disk full")):
        entry = await setup_entry()
    assert entry.state is ConfigEntryState.LOADED
    manager = entry.runtime_data
    assert manager.votes_for(date(2026, 12, 21), "dinner") == {"person.anna": "y"}


async def test_vote_works_again_after_a_failed_write(hass, setup_entry, hass_storage):
    manager = (await setup_entry()).runtime_data
    with (
        patch.object(Store, "_async_write_data", side_effect=WriteError("disk full")),
        pytest.raises(HomeAssistantError),
    ):
        await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    assert manager.get_vote(TODAY, "dinner", "person.anna") == "unknown"
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "n", None)
    assert votes_on_disk(hass_storage)["2026-12-20"]["dinner"] == {
        "person.anna": {"vote": "n"}
    }


async def test_votes_while_stopping_are_written_once(hass, setup_entry, hass_storage):
    manager = (await setup_entry()).runtime_data
    hass.set_state(CoreState.stopping)
    await manager.async_set_vote(TODAY, "dinner", "person.anna", "y", None)
    await manager.async_set_vote(TODAY, "dinner", "person.ben", "n", None)
    write = Store._async_write_data
    with patch.object(Store, "_async_write_data", autospec=True) as spy:
        spy.side_effect = write
        hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
        await hass.async_block_till_done()
    written = [call.args[0].key for call in spy.call_args_list]
    assert written.count(DOMAIN) == 1
    assert set(votes_on_disk(hass_storage)["2026-12-20"]["dinner"]) == {
        "person.anna",
        "person.ben",
    }
    hass.set_state(CoreState.running)


async def test_new_day_where_midnight_does_not_exist(hass, setup_entry, freezer):
    """In Chile, clocks go from 23:59:59 straight to 01:00 on 2026-09-06."""
    await hass.config.async_set_time_zone("America/Santiago")
    freezer.move_to("2026-09-05 22:30:00-04:00")
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    changed = Mock()
    entry.runtime_data.async_add_listener(changed)
    freezer.move_to("2026-09-05 23:00:01-04:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    changed.assert_not_called()
    freezer.move_to("2026-09-06 01:00:01-03:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    changed.assert_called_once_with()
    assert entry.runtime_data.today == date(2026, 9, 6)
