"""Constants, including the single list of possible votes."""

from dataclasses import dataclass
from typing import Final

DOMAIN: Final = "meal_attendance"

MEALS: Final = ("breakfast", "lunch", "dinner")
UNKNOWN: Final = "unknown"
WINDOW_DAYS: Final = 14
ANNOUNCE_DELAY: Final = 5
EVENT_VOTE_CHANGED: Final = "meal_vote_changed"

CONF_KEEP_DAYS: Final = "keep_days"
CONF_RESTRICT: Final = "restrict_editing"
CONF_EXEMPT_USERS: Final = "exempt_users"
CONF_FILL_MEALS: Final = "fill_meals"
CONF_FILL_DAYS: Final = "fill_days"
CONF_FILL_VOTE: Final = "fill_vote"

DEFAULT_OPTIONS: Final = {
    CONF_KEEP_DAYS: 30,
    CONF_RESTRICT: False,
    CONF_EXEMPT_USERS: [],
    CONF_FILL_MEALS: [],  # None, so nothing is filled in
    CONF_FILL_DAYS: 5,
    CONF_FILL_VOTE: "n",
}


@dataclass(frozen=True)
class VoteType:
    """One possible vote."""

    code: str
    key: str
    icon: str
    color: str
    counts: int  # How many people this vote adds to the meal
    labels: dict[str, str]


VOTES: Final = {
    vote.code: vote
    for vote in (
        VoteType(
            "y",
            "yes",
            "mdi:check-circle",
            "var(--success-color, green)",
            1,
            {"en": "Yes", "de": "Ja"},
        ),
        VoteType(
            "n",
            "no",
            "mdi:close-circle",
            "var(--error-color, red)",
            0,
            {"en": "No", "de": "Nein"},
        ),
        VoteType(
            "m",
            "maybe",
            "mdi:help-circle",
            "#9c27b0",
            0,
            {"en": "Maybe", "de": "Vielleicht"},
        ),
        VoteType(
            "p",
            "plus_one",
            "mdi:account-multiple",
            "var(--warning-color, orange)",
            2,
            {"en": "Plus one", "de": "Plus eins"},
        ),
        VoteType(
            "l",
            "eat_later",
            "mdi:arrow-right-circle",
            "var(--info-color, #2196f3)",
            1,
            {"en": "Eat later", "de": "Esse später"},
        ),
        VoteType(
            "e",
            "eat_early",
            "mdi:arrow-left-circle",
            "#00acc1",
            1,
            {"en": "Eat early", "de": "Esse früher"},
        ),
        VoteType(
            "h",
            "in_a_hurry",
            "mdi:run-fast",
            "#ec407a",
            1,
            {"en": "In a hurry", "de": "In Eile"},
        ),
    )
}

# The order in which taps go through the votes
DEFAULT_CYCLES: Final = dict.fromkeys(MEALS, "ynmpleh")
