"""Constants, including the single list of possible votes."""

from dataclasses import dataclass
from typing import Final

DOMAIN: Final = "meal_attendance"

MEALS: Final = ("breakfast", "lunch", "dinner")
UNKNOWN: Final = "unknown"
WINDOW_DAYS: Final = 7
ANNOUNCE_DELAY: Final = 5
EVENT_VOTE_CHANGED: Final = "meal_vote_changed"

CONF_KEEP_DAYS: Final = "keep_days"
CONF_RESTRICT: Final = "restrict_editing"
CONF_EXEMPT_USERS: Final = "exempt_users"

DEFAULT_OPTIONS: Final = {
    CONF_KEEP_DAYS: 30,
    CONF_RESTRICT: False,
    CONF_EXEMPT_USERS: [],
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
            "p",
            "plus_one",
            "mdi:account-multiple",
            "var(--accent-color, #9c27b0)",
            2,
            {"en": "Yes, plus one", "de": "Ja, +1"},
        ),
        VoteType(
            "d",
            "delayed",
            "mdi:clock-outline",
            "var(--info-color, #2196f3)",
            1,
            {"en": "Early/late", "de": "Früher/später"},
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
            "var(--warning-color, orange)",
            0,
            {"en": "Maybe", "de": "Vielleicht"},
        ),
    )
}

# The order in which taps go through the votes
DEFAULT_CYCLES: Final = {"breakfast": "ypnm", "lunch": "ypdnm", "dinner": "ypdnm"}
