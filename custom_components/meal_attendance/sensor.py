"""How many people eat today and tomorrow."""

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, MEALS, VOTES
from .manager import MealAttendanceConfigEntry, MealAttendanceManager

DAYS = {"today": 0, "tomorrow": 1}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MealAttendanceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a sensor for each meal today and tomorrow."""
    async_add_entities(
        MealSensor(entry.runtime_data, meal, day) for meal in MEALS for day in DAYS
    )


class MealSensor(SensorEntity):
    """The number of people who eat, and their names by vote."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: MealAttendanceManager, meal: str, day: str) -> None:
        """Remember which meal this is about."""
        self._manager = manager
        self._meal = meal
        self._offset = DAYS[day]
        key = f"{meal}_{day}"
        # The same in every language, so that examples and automations work
        self.entity_id = f"sensor.{DOMAIN}_{key}"
        self._attr_translation_key = key
        self._attr_unique_id = f"{manager.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry.entry_id)},
            name="Meal Attendance",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Update whenever something changes."""
        self.async_on_remove(
            self._manager.async_add_listener(self.async_write_ha_state)
        )

    @property
    def _votes(self) -> dict[str, str]:
        return self._manager.votes_for(self._manager.dates[self._offset], self._meal)

    @property
    def native_value(self) -> int | None:
        """Return how many people eat, or nothing before the first vote."""
        if not (votes := self._votes):
            return None
        return sum(VOTES[vote].counts for vote in votes.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the names of the people by vote."""
        votes = self._votes
        names: dict[str, list[str]] = {vote.key: [] for vote in VOTES.values()}
        names["no_answer"] = []
        for person in self._manager.people:
            vote = votes.get(person.id)
            names[VOTES[vote].key if vote else "no_answer"].append(person.name)
        return names
