"""Who may change whose votes."""

from collections.abc import Mapping
from typing import Any

from .const import CONF_EXEMPT_USERS, CONF_RESTRICT
from .manager import Person


def may_edit(options: Mapping[str, Any], person: Person, user_id: str | None) -> bool:
    """Return if the user may change this person's votes.

    Automations have no user and may change everything.
    """
    return (
        not options.get(CONF_RESTRICT, False)
        or user_id is None
        or user_id == person.user_id
        or user_id in options.get(CONF_EXEMPT_USERS, [])
    )
