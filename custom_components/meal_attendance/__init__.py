"""Meal Attendance: who eats at home, and when."""

from homeassistant.core import HomeAssistant

from .manager import MealAttendanceConfigEntry, MealAttendanceManager


async def async_setup_entry(
    hass: HomeAssistant, entry: MealAttendanceConfigEntry
) -> bool:
    """Set up from a config entry."""
    manager = MealAttendanceManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: MealAttendanceConfigEntry
) -> bool:
    """Unload a config entry."""
    await entry.runtime_data.async_unload()
    return True
