"""Votes: the only place that reads and writes them."""

import asyncio
import logging
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.person import DOMAIN as PERSON_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, CoreState, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    TrackStates,
    async_track_state_change_filtered,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FILL_DAYS,
    CONF_FILL_MEALS,
    CONF_FILL_VOTE,
    CONF_KEEP_DAYS,
    DEFAULT_OPTIONS,
    DOMAIN,
    UNKNOWN,
    VOTES,
    WINDOW_DAYS,
)

STORAGE_VERSION = 1

_LOGGER = logging.getLogger(__name__)

# {"2026-12-20": {"dinner": {"person.anna": {"vote": "y"}}}}
type Votes = dict[str, dict[str, dict[str, dict[str, Any]]]]
type VoteListener = Callable[[date, str, str, str, str, Context | None], None]
type MealAttendanceConfigEntry = ConfigEntry[MealAttendanceManager]


@dataclass(frozen=True)
class Person:
    """A member of the household."""

    id: str
    name: str
    user_id: str | None


def _add[T](listeners: list[T], listener: T) -> Callable[[], None]:
    """Add a listener and return a function that removes it."""
    listeners.append(listener)

    def remove() -> None:
        if listener in listeners:
            listeners.remove(listener)

    return remove


class MealAttendanceManager:
    """Hold the votes and tell others about changes."""

    def __init__(self, hass: HomeAssistant, entry: MealAttendanceConfigEntry) -> None:
        """Prepare; call async_load before use."""
        self.hass = hass
        self.entry = entry
        self.people: list[Person] = []
        self._votes: Votes = {}
        self._day = self.today
        # Only one, so that votes set while stopping end up in a single write
        self._store: Store[dict[str, Votes]] = Store(hass, STORAGE_VERSION, DOMAIN)
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self._vote_listeners: list[VoteListener] = []
        self._unload_listeners: list[Callable[[], None]] = []
        self._unsubscribe: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        """Load the votes and follow people and midnight."""
        self._votes = await self._async_read()
        self.people = self._read_people()
        await self._async_maintain()
        self.people = self._read_people()  # They can change while saving
        people = async_track_state_change_filtered(
            self.hass,
            TrackStates(False, set(), {PERSON_DOMAIN}),
            self._handle_person_change,
        )
        self._unsubscribe = [
            people.async_remove,
            # Hourly, because some countries change their clocks at midnight and
            # then have a day without 00:00
            async_track_time_change(
                self.hass, self._async_handle_hour, minute=0, second=0
            ),
        ]

    async def async_unload(self) -> None:
        """Stop following changes and finish a running save."""
        while self._unsubscribe:
            self._unsubscribe.pop()()
        async with self._lock:
            pass
        for listener in list(self._unload_listeners):
            listener()
        self._listeners.clear()
        self._unload_listeners.clear()

    @property
    def today(self) -> date:
        """Return today in Home Assistant's time zone."""
        return dt_util.now().date()

    @property
    def dates(self) -> list[date]:
        """Return the days that are open for voting."""
        today = self.today
        return [today + timedelta(days=offset) for offset in range(WINDOW_DAYS)]

    def get_vote(self, day: date, meal: str, person_id: str) -> str:
        """Return a vote code, or unknown."""
        cell = self._votes.get(day.isoformat(), {}).get(meal, {}).get(person_id, {})
        vote = cell.get("vote", UNKNOWN)
        return vote if vote in VOTES else UNKNOWN

    def votes_for(self, day: date, meal: str) -> dict[str, str]:
        """Return the votes of all current people who answered."""
        return {
            person.id: vote
            for person in self.people
            if (vote := self.get_vote(day, meal, person.id)) != UNKNOWN
        }

    async def async_set_vote(
        self, day: date, meal: str, person_id: str, vote: str, context: Context | None
    ) -> None:
        """Change one vote. Raise if it can't be saved."""
        async with self._lock:
            before = self.get_vote(day, meal, person_id)
            if before == vote:
                return
            votes = deepcopy(self._votes)
            meals = votes.setdefault(day.isoformat(), {})
            people = meals.setdefault(meal, {})
            if vote == UNKNOWN:
                people.pop(person_id, None)
                if not people:
                    del meals[meal]
                if not meals:
                    del votes[day.isoformat()]
            else:
                people[person_id] = {"vote": vote}
            await self._async_save(votes)
            self._notify()
            for listener in list(self._vote_listeners):
                listener(day, meal, person_id, before, vote, context)

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call the listener when votes, people or the day change."""
        return _add(self._listeners, listener)

    @callback
    def async_add_unload_listener(
        self, listener: Callable[[], None]
    ) -> Callable[[], None]:
        """Call the listener when the integration is unloaded."""
        return _add(self._unload_listeners, listener)

    @callback
    def async_add_vote_listener(self, listener: VoteListener) -> Callable[[], None]:
        """Call the listener with the details of each changed vote."""
        return _add(self._vote_listeners, listener)

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    async def _async_read(self) -> Votes:
        data = await self._store.async_load()
        return data["votes"] if data else {}

    async def _async_save(self, votes: Votes) -> None:
        """Save, and only then use the new votes."""
        await self._store.async_save({"votes": votes})
        # Home Assistant only logs a failed write, so read the file back. While
        # stopping it writes later, so there is nothing to compare yet.
        if (
            self.hass.state is not CoreState.stopping
            and await self._async_read() != votes
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="save_failed"
            )
        self._votes = votes

    async def _async_maintain(self) -> bool:
        """Delete old votes and fill in empty ones. Return if something changed."""
        votes = deepcopy(self._votes)
        self._delete_old(votes)
        self._fill_empty(votes)
        if votes == self._votes:
            return False
        try:
            await self._async_save(votes)
        except HomeAssistantError:
            _LOGGER.warning(
                "Old votes could not be deleted or empty ones not filled in. "
                "Trying again within an hour"
            )
            return False
        return True

    def _delete_old(self, votes: Votes) -> None:
        """Delete votes that are older than the settings allow."""
        keep_days = self._option(CONF_KEEP_DAYS)
        oldest = (self.today - timedelta(days=keep_days)).isoformat()
        for day in [day for day in votes if day < oldest]:
            del votes[day]

    def _fill_empty(self, votes: Votes) -> None:
        """Give everyone without an answer the chosen vote on the next days."""
        vote = self._option(CONF_FILL_VOTE)
        for day in self.dates[: self._option(CONF_FILL_DAYS) + 1]:
            for meal in self._option(CONF_FILL_MEALS):
                for person in self.people:
                    if self.get_vote(day, meal, person.id) == UNKNOWN:
                        meals = votes.setdefault(day.isoformat(), {})
                        meals.setdefault(meal, {})[person.id] = {"vote": vote}

    def _option(self, key: str) -> Any:
        return self.entry.options.get(key, DEFAULT_OPTIONS[key])

    async def _async_handle_hour(self, _now: datetime) -> None:
        """Look for a new day, and for votes that were cleared since the last hour.

        Cleared votes are not filled in right away. Otherwise, tapping through the
        votes would jump from the last one to the filled in one.
        """
        new_day = self._day != self.today
        self._day = self.today
        async with self._lock:
            changed = await self._async_maintain()
        if new_day or changed:
            self._notify()

    def _read_people(self) -> list[Person]:
        people = [
            Person(state.entity_id, state.name, state.attributes.get("user_id"))
            for state in self.hass.states.async_all(PERSON_DOMAIN)
        ]
        return sorted(people, key=lambda person: (person.name.casefold(), person.id))

    @callback
    def _handle_person_change(self, _event: Event) -> None:
        people = self._read_people()
        if people != self.people:
            self.people = people
            self._notify()
