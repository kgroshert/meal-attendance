"""Setup and settings."""

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType, InvalidData

from .conftest import DOMAIN


async def test_setup_needs_no_input(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Meal Attendance"
    assert result["options"] == {
        "keep_days": 30,
        "restrict_editing": False,
        "exempt_users": [],
        "fill_meals": [],
        "fill_days": 5,
        "fill_vote": "n",
    }


async def test_options_list_real_users_only(hass, setup_entry, hass_read_only_user):
    system_user = await hass.auth.async_create_system_user("System")
    entry = await setup_entry()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    selector = next(
        value
        for key, value in result["data_schema"].schema.items()
        if key == "exempt_users"
    )
    offered = [option["value"] for option in selector.config["options"]]
    assert hass_read_only_user.id in offered
    assert system_user.id not in offered


async def test_options_are_saved(hass, setup_entry, hass_read_only_user):
    entry = await setup_entry()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    chosen = {
        "keep_days": 7,
        "restrict_editing": True,
        "exempt_users": [hass_read_only_user.id],
        "fill_meals": ["dinner"],
        "fill_days": 3,
        "fill_vote": "m",
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], chosen
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == chosen
    assert type(entry.options["keep_days"]) is int
    assert type(entry.options["fill_days"]) is int


async def test_deleted_user_does_not_block_the_form(hass, setup_entry):
    entry = await setup_entry(exempt_users=["deleted"])
    result = await hass.config_entries.options.async_init(entry.entry_id)
    key = next(k for k in result["data_schema"].schema if k == "exempt_users")
    assert key.default() == []


@pytest.mark.parametrize(
    "wrong",
    [
        {"keep_days": -1},
        {"keep_days": 366},
        {"fill_days": -1},
        {"fill_days": 14},
        {"fill_vote": "unknown"},
        {"fill_meals": ["supper"]},
    ],
)
async def test_limits(hass, setup_entry, wrong):
    entry = await setup_entry()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], wrong
        )


async def test_second_setup_is_refused(hass, setup_entry):
    await setup_entry()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
