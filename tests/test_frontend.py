"""The card is served and loaded by the integration."""

import json
import shutil
from http import HTTPStatus
from pathlib import Path

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

from custom_components.meal_attendance import frontend_folder

FRONTEND = (
    Path(__file__).parents[1] / "custom_components" / "meal_attendance" / "frontend"
)
FILES = ("meal-attendance-grid.js", "logic.js", "i18n.js")


def card_url(hass) -> str:
    urls = [url for url in hass.data[DATA_EXTRA_MODULE_URL].urls if "meal" in url]
    assert len(urls) == 1
    return urls[0]


async def test_frontend_loads_the_card(hass, setup_entry):
    await setup_entry()
    manifest = json.loads((FRONTEND.parent / "manifest.json").read_text("utf-8"))
    folder = frontend_folder(FRONTEND, manifest["version"])
    assert card_url(hass) == f"/meal_attendance/{folder}/meal-attendance-grid.js"


async def test_card_and_imports_are_served(hass, setup_entry, hass_client_no_auth):
    await setup_entry()
    client = await hass_client_no_auth()
    folder = card_url(hass).rsplit("/", 1)[0]
    for name in FILES:
        response = await client.get(f"{folder}/{name}")
        assert response.status == HTTPStatus.OK
        assert "javascript" in response.headers["Content-Type"]
        assert await response.text() == (FRONTEND / name).read_text(encoding="utf-8")


def test_address_changes_with_content(tmp_path):
    copy = tmp_path / "frontend"
    shutil.copytree(FRONTEND, copy)
    before = frontend_folder(copy, "1.2.3")
    assert before.startswith("1.2.3-")
    assert len(before) == len("1.2.3-") + 8
    assert frontend_folder(copy, "1.2.3") == before
    (copy / "i18n.js").write_text("changed", encoding="utf-8")
    assert frontend_folder(copy, "1.2.3") != before
