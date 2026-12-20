"""The votes are the same everywhere they have to be listed."""

import json
from pathlib import Path

import pytest
import yaml

from custom_components.meal_attendance.const import DEFAULT_CYCLES, MEALS, VOTES

FOLDER = Path(__file__).parents[1] / "custom_components" / "meal_attendance"
CODES = [*VOTES, "unknown"]


def test_action_offers_all_votes():
    services = yaml.safe_load((FOLDER / "services.yaml").read_text("utf-8"))
    vote = services["set_vote"]["fields"]["vote"]
    assert vote["selector"]["select"]["options"] == CODES


@pytest.mark.parametrize("language", ["en", "de"])
def test_labels(language):
    path = FOLDER / "translations" / f"{language}.json"
    options = json.loads(path.read_text("utf-8"))["selector"]["vote"]["options"]
    assert list(options) == CODES
    for code, vote in VOTES.items():
        assert options[code] == vote.labels[language]


def test_icons_and_colors_are_distinct():
    assert len({vote.icon for vote in VOTES.values()}) == len(VOTES)
    assert len({vote.color for vote in VOTES.values()}) == len(VOTES)


def test_tapping_reaches_every_vote():
    assert tuple(DEFAULT_CYCLES) == MEALS
    for cycle in DEFAULT_CYCLES.values():
        assert sorted(cycle) == sorted(VOTES)
