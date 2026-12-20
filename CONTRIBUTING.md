# Contributing

## Tests

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 or newer.

```bash
uv venv -p 3.14 .venv
uv pip install -p .venv --group dev
.venv/bin/pytest
npm test
```

The Python tests cover the integration, the Node tests cover the card's logic. The card has no build step and no dependencies.

## Try it out

**Only the card, with made-up data:**

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8765/dev/preview.html>. The switches at the top show special cases such as a refused vote.

**In a local Home Assistant:**

```bash
dev/start.sh
```

After the first start, create test users and people in a second terminal:

```bash
dev/.venv/bin/python dev/seed.py
```

Open <http://127.0.0.1:8124> and log in as `admin`, `member` (linked to Anna) or `tablet` (not linked to anyone). The password is in [dev/seed.py](dev/seed.py). Add the integration under **Settings > Devices & services**.

Restart Home Assistant after changing Python files or the card. To be logged in as two users at once, open <http://localhost:8124> as well; the browser treats it as a different site. Delete `dev/config` to start over.

## Where things are

| File | What it does |
| --- | --- |
| `const.py` | The list of possible votes, with icon, colour and number of people. The only place to change them, apart from `services.yaml` and the translations. |
| `manager.py` | Stores the votes. Everything else goes through it. |
| `announcer.py` | Waits 5 seconds, then fires `meal_vote_changed`. |
| `permissions.py` | Decides who may change whose votes. |
| `services.py`, `websocket.py`, `sensor.py` | The action, the card's live data and the sensors. |
| `frontend/logic.js` | What the card decides: rows, order of votes, sending, reconnecting. |
| `frontend/meal-attendance-grid.js` | What the card shows. |

## Changes and releases

1. Create a branch from an up-to-date `main`, and open a pull request. The checks must pass.
2. For a release, set the new version in `custom_components/meal_attendance/manifest.json` and describe it in `CHANGELOG.md`.
3. After merging, create a GitHub release with the tag `v` plus that version, for example `v0.1.0`. A version such as `0.1.0-beta.1` must be marked as a pre-release.

To try a change in your own Home Assistant before releasing it, publish a pre-release from the branch and choose it when downloading the integration again.
