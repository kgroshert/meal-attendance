"""Meal Attendance: who eats at home, and when."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .announcer import Announcer
from .const import DOMAIN
from .manager import MealAttendanceConfigEntry, MealAttendanceManager
from .services import async_setup_services
from .websocket import async_setup_websocket

PLATFORMS = [Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up what doesn't depend on the config entry."""
    async_setup_services(hass)
    async_setup_websocket(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: MealAttendanceConfigEntry
) -> bool:
    """Set up from a config entry."""
    manager = MealAttendanceManager(hass, entry)
    await manager.async_load()
    entry.async_on_unload(Announcer(hass, manager).flush)
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: MealAttendanceConfigEntry
) -> bool:
    """Unload a config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_unload()
    return True
