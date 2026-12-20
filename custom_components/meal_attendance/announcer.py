"""Fire one event per changed vote, once it has settled."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Context, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .const import ANNOUNCE_DELAY, EVENT_VOTE_CHANGED
from .manager import MealAttendanceManager

# Independent of Home Assistant's language, because automations compare it
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

type Cell = tuple[date, str, str]


@dataclass
class Change:
    """A change that waits to be announced."""

    person: str
    from_vote: str
    vote: str
    context: Context | None
    cancel: Callable[[], None]


class Announcer:
    """Wait until a vote is no longer changed, then fire the event."""

    def __init__(self, hass: HomeAssistant, manager: MealAttendanceManager) -> None:
        """Start listening for votes."""
        self.hass = hass
        self._manager = manager
        self._waiting: dict[Cell, Change] = {}
        self._stopped = False
        manager.async_add_vote_listener(self._handle_vote)
        manager.entry.async_on_unload(
            hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._handle_stop)
        )

    @callback
    def flush(self) -> None:
        """Announce everything that is waiting."""
        for cell in list(self._waiting):
            self._announce(cell)

    @callback
    def _handle_vote(
        self,
        day: date,
        meal: str,
        person_id: str,
        from_vote: str,
        vote: str,
        context: Context | None,
    ) -> None:
        if self._stopped:
            return
        cell = (day, meal, person_id)
        if earlier := self._waiting.pop(cell, None):
            earlier.cancel()
            from_vote = earlier.from_vote

        @callback
        def announce(_now: datetime) -> None:
            self._announce(cell)

        # The person can disappear while the vote is being saved
        name = next(
            (p.name for p in self._manager.people if p.id == person_id), person_id
        )
        self._waiting[cell] = Change(
            name,
            from_vote,
            vote,
            context,
            async_call_later(self.hass, ANNOUNCE_DELAY, announce),
        )

    @callback
    def _announce(self, cell: Cell) -> None:
        change = self._waiting.pop(cell)
        change.cancel()
        if change.from_vote == change.vote:
            return
        day, meal, person_id = cell
        self.hass.bus.async_fire(
            EVENT_VOTE_CHANGED,
            {
                "person": change.person,
                "person_id": person_id,
                "date": day.isoformat(),
                "day": WEEKDAYS[day.weekday()],
                "meal": meal,
                "from_vote": change.from_vote,
                "vote": change.vote,
            },
            context=change.context,
        )

    @callback
    def _handle_stop(self, _event: Event) -> None:
        self._stopped = True
        for change in self._waiting.values():
            change.cancel()
        self._waiting.clear()
