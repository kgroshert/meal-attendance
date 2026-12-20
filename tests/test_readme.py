"""The notification example in the README works as written."""

import re
from datetime import date, timedelta
from pathlib import Path

import yaml
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import async_fire_time_changed, async_mock_service

README = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")


async def test_notification_example(hass, setup_entry, freezer):
    blocks = re.findall(r"```yaml\n(.*?)```", README, re.DOTALL)
    automation = yaml.safe_load(next(b for b in blocks if "triggers:" in b))
    manager = (await setup_entry()).runtime_data
    calls = async_mock_service(hass, "notify", "notify")
    assert await async_setup_component(hass, "automation", {"automation": automation})
    await hass.async_block_till_done()

    for day, meal, person, vote in (
        (20, "lunch", "person.ben", "y"),
        (21, "dinner", "person.anna", "p"),
        (22, "dinner", "person.anna", "y"),
    ):
        await manager.async_set_vote(date(2026, 12, day), meal, person, vote, None)
    freezer.tick(timedelta(seconds=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert sorted(call.data["message"].strip() for call in calls) == [
        "Anna, dinner on monday: yes, plus one",
        "Ben, lunch on sunday: yes",
    ]
