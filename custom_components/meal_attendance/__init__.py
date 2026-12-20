"""Meal Attendance: who eats at home, and when."""

from hashlib import sha256
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .announcer import Announcer
from .const import DOMAIN
from .manager import MealAttendanceConfigEntry, MealAttendanceManager
from .services import async_setup_services
from .websocket import async_setup_websocket

PLATFORMS = [Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


FRONTEND_PATH = Path(__file__).parent / "frontend"


def frontend_folder(path: Path, version: str) -> str:
    """Return a folder name for the card that changes with its content.

    Browsers keep the files for a month. With the version in the folder, the files
    that the card imports get a new address too.
    """
    digest = sha256()
    for file in sorted(path.glob("*.js")):
        digest.update(file.name.encode())
        digest.update(file.read_bytes())
    return f"{version}-{digest.hexdigest()[:8]}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up what doesn't depend on the config entry."""
    async_setup_services(hass)
    async_setup_websocket(hass)

    integration = await async_get_integration(hass, DOMAIN)
    folder = await hass.async_add_executor_job(
        frontend_folder, FRONTEND_PATH, str(integration.version)
    )
    url = f"/{DOMAIN}/{folder}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(FRONTEND_PATH), cache_headers=True)]
    )
    add_extra_js_url(hass, f"{url}/meal-attendance-grid.js")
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
