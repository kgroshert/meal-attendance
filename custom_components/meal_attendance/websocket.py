"""Live data for the card."""

from typing import Any

import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DEFAULT_CYCLES, DOMAIN, MEALS, VOTES
from .manager import MealAttendanceManager
from .permissions import may_edit
from .services import async_get_manager


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the command."""
    websocket_api.async_register_command(hass, handle_subscribe)


def _card_data(manager: MealAttendanceManager, user_id: str) -> dict[str, Any]:
    """Return everything the card shows, as seen by this user."""
    days: dict[str, dict[str, dict[str, str]]] = {}
    for day in manager.dates:
        meals = {
            meal: votes for meal in MEALS if (votes := manager.votes_for(day, meal))
        }
        if meals:
            days[day.isoformat()] = meals
    return {
        "today": manager.today.isoformat(),
        "dates": [day.isoformat() for day in manager.dates],
        "meals": list(MEALS),
        "vote_types": [
            {
                "code": vote.code,
                "icon": vote.icon,
                "color": vote.color,
                "labels": vote.labels,
            }
            for vote in VOTES.values()
        ],
        "default_cycles": DEFAULT_CYCLES,
        "people": [
            {
                "id": person.id,
                "name": person.name,
                "editable": may_edit(manager.entry.options, person, user_id),
            }
            for person in manager.people
        ],
        "votes": days,
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def handle_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the card's data now and after every change."""
    manager = async_get_manager(hass)
    if manager is None:
        connection.send_error(
            msg["id"], "not_loaded", "Meal Attendance is not set up or not running"
        )
        return

    @callback
    def send_data() -> None:
        connection.send_event(msg["id"], _card_data(manager, connection.user.id))

    @callback
    def send_unavailable() -> None:
        connection.send_event(msg["id"], {"unavailable": True})

    removers = [
        manager.async_add_listener(send_data),
        manager.async_add_unload_listener(send_unavailable),
    ]

    @callback
    def unsubscribe() -> None:
        for remove in removers:
            remove()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])
    send_data()
