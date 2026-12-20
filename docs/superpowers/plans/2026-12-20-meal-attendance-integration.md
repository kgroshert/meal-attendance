# Meal Attendance Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Home Assistant integration that stores meal votes by date, enforces who may vote, announces changes, and ships its own dashboard card.

**Architecture:** A manager object owns the votes and is the only writer. The action, live subscription, sensors and announcer all work through it. The card is plain JavaScript without a build step, split into testable logic and display, and is served by the integration.

**Tech Stack:** Python 3.14, Home Assistant 2026.12 APIs, `pytest-homeassistant`, plain ES modules, Node's built-in test runner, uv, Docker for the manual check.

**Spec:** `docs/superpowers/specs/2026-12-20-meal-attendance-integration-design.md` (in the old card repo; Task 1 copies it)

## Global Constraints

- Work in a new repo at `meal-attendance`, GitHub name `kgroshert/meal-attendance`, MIT license. Don't change the old card repo.
- Domain `meal_attendance`. Minimum Home Assistant `2026.11.0` in `hacs.json`. Tests run against `2026.12.3`.
- Import `probatio as vol`; Home Assistant no longer uses `voluptuous`.
- No third-party runtime dependencies in Python or JavaScript.
- Meals: `breakfast`, `lunch`, `dinner`, in this order. Vote codes: `y`, `p`, `d`, `n`, `m`; `unknown` means no answer.
- Voting window: today and the next six days, in Home Assistant's time zone.
- Event `meal_vote_changed`, fired after 5 seconds without a change to that cell.
- Keep past votes: default 30, allowed 0 to 365 days.
- All user-visible text exists in English and German.
- Use made-up names (Anna, Ben) in code, tests and docs, never real family names.
- Creating the GitHub repo, pushing, releasing, and any change to the real Home Assistant each need the user's go-ahead at that moment.

## Review Focus

1. **A tablet stays open over midnight or a Home Assistant restart:** it shows the current seven days and votes again without a reload. (Tasks 4, 7, 9)
2. **Someone taps "today" just as midnight passes:** the vote is refused with a message and doesn't land on another day. (Task 3)
3. **The stored file contains a vote code that no longer exists,** for example after the planned revision of votes: it counts as no answer and nothing crashes. (Task 2)
4. **Settings are saved while a change is waiting to be announced:** the event is still fired. (Task 3)
5. **A person has no linked user, or a name containing `<` or `&`:** the column appears and the name shows as typed. (Tasks 4, 8)

## Files

```
custom_components/meal_attendance/
  __init__.py      setup, unload, serving the card
  const.py         constants and the single list of votes
  manager.py       votes, voting window, cleanup, storage, change listeners
  announcer.py     bundles changes into events
  permissions.py   who may change whose votes
  services.py      set_vote action        (+ services.yaml, icons.json)
  websocket.py     live data for the card
  sensor.py        six sensors
  config_flow.py   setup and settings
  translations/    en.json, de.json
  brand/icon.png
  frontend/        meal-attendance-grid.js (display), logic.js, i18n.js
tests/             one test file per module, conftest.py, frontend/*.test.mjs
```

---

### Task 1: Repository that installs and can be set up

**Files:** Create `pyproject.toml`, `hacs.json`, `LICENSE`, `.gitignore`, `custom_components/__init__.py`, `custom_components/meal_attendance/{__init__,const,config_flow}.py`, `manifest.json`, `translations/{en,de}.json`, `tests/{__init__,conftest,test_config_flow}.py`, and copies of the spec and this plan under `docs/superpowers/`.

**Interfaces — Produces:**
- `const.py`: `DOMAIN`, `MEALS: tuple[str, ...]`, `UNKNOWN = "unknown"`, `WINDOW_DAYS = 7`, `ANNOUNCE_DELAY = 5`, `EVENT_VOTE_CHANGED = "meal_vote_changed"`
- `const.py`: `@dataclass(frozen=True) class VoteType: code: str; key: str; icon: str; color: str; counts: int; labels: dict[str, str]`
- `const.py`: `VOTES: dict[str, VoteType]` and `DEFAULT_CYCLES: dict[str, str]` = `{"breakfast": "ypnm", "lunch": "ypdnm", "dinner": "ypdnm"}`
- Option keys: `CONF_KEEP_DAYS = "keep_days"`, `CONF_RESTRICT = "restrict_editing"`, `CONF_EXEMPT_USERS = "exempt_users"`
- Test fixture `setup_entry(**options) -> MockConfigEntry`, an async factory that sets the time zone to `Europe/Berlin`, freezes time at `2026-12-20 12:00` local, creates `person.anna` ("Anna") and `person.ben` ("Ben") as states, and sets up the entry

Vote list:

| code | key | icon | color | counts | en | de |
| --- | --- | --- | --- | --- | --- | --- |
| `y` | `yes` | `mdi:check-circle` | `var(--success-color, green)` | 1 | Yes | Ja |
| `p` | `plus_one` | `mdi:account-multiple` | `var(--accent-color, #9c27b0)` | 2 | Yes, plus one | Ja, +1 |
| `d` | `delayed` | `mdi:clock-outline` | `var(--info-color, #2196f3)` | 1 | Early/late | Früher/später |
| `n` | `no` | `mdi:close-circle` | `var(--error-color, red)` | 0 | No | Nein |
| `m` | `maybe` | `mdi:help-circle` | `var(--warning-color, orange)` | 0 | Maybe | Vielleicht |

- [ ] **Step 1: Create the repo and test environment**

```bash
git init -b main meal-attendance && cd meal-attendance
uv venv -p 3.14 .venv
uv pip install -p .venv pytest-homeassistant==2026.12.3 home-assistant-frontend==20261125.7
```

`pyproject.toml` lists both packages in a `dev` dependency group and contains:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
addopts = "-p no:respx"
pythonpath = ["."]
testpaths = ["tests"]
```

`manifest.json`: version `0.1.0`, `config_flow: true`, `single_config_entry: true`, `integration_type: "service"`, `iot_class: "local_push"`, `dependencies: ["frontend", "http", "person", "websocket_api"]`, `codeowners: ["@kgroshert"]`, documentation and issue tracker pointing to the new repo.

- [ ] **Step 2: Write the failing tests** in `tests/test_config_flow.py`

```python
async def test_setup_needs_no_input(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {"keep_days": 30, "restrict_editing": False, "exempt_users": []}

async def test_options_list_real_users_only(hass, setup_entry, hass_read_only_user):
    # Options form: exempt_users offers active users by name, without system-generated ones
    ...assert hass_read_only_user.id in offered and system_user.id not in offered

@pytest.mark.parametrize("days", [-1, 366])
async def test_keep_days_limits(hass, setup_entry, days):  # raises InvalidData
async def test_second_setup_is_refused(hass, setup_entry):  # abort reason "single_instance_allowed"
```

- [ ] **Step 3:** Run `.venv/bin/pytest -q tests/test_config_flow.py`. Expected: FAIL, integration not found.
- [ ] **Step 4: Implement** the config flow and an options flow based on `OptionsFlowWithReload`. Use a number selector (0 to 365, box), a boolean selector, and a multi-select built from `hass.auth.async_get_users()`.

Descriptions, with matching German texts:
- `keep_days`: "Older votes are deleted. Lowering this number deletes them right away."
- `exempt_users`: "For example the user of a shared wall tablet. Only matters if users may only change their own votes."

- [ ] **Step 5:** Run the same command. Expected: PASS.
- [ ] **Step 6: Commit** "Add integration skeleton with setup and settings"

### Task 2: Votes, storage and cleanup

**Files:** Create `manager.py`, `tests/test_manager.py`. Modify `__init__.py`.

**Interfaces — Produces:** `MealAttendanceManager(hass, entry)`, stored as `entry.runtime_data`:
- `async_load() -> None`, `async_unload() -> None`
- `today -> date`, `dates -> list[date]` (7 entries)
- `people -> list[Person]`, sorted by name ignoring case; `Person(id: str, name: str, user_id: str | None)`, with the name falling back to the entity ID
- `get_vote(day: date, meal: str, person_id: str) -> str` (a code or `unknown`)
- `votes_for(day: date, meal: str) -> dict[str, str]`: only existing people and known codes
- `async_set_vote(day: date, meal: str, person_id: str, vote: str, context: Context | None) -> None`
- `async_add_listener(callback) -> Callable[[], None]`: called after votes, people or the day change
- `async_add_vote_listener(callback) -> Callable[[], None]`: called with `(day, meal, person_id, from_vote, to_vote, context)`

Stored under key `meal_attendance`, version 1:
`{"votes": {"2026-12-20": {"dinner": {"person.anna": {"vote": "y"}}}}}`

- [ ] **Step 1: Write the failing tests**

```python
async def test_vote_is_stored_by_date(...):
    await manager.async_set_vote(date(2026, 12, 20), "dinner", "person.anna", "y", None)
    assert hass_storage[DOMAIN]["data"]["votes"] == {
        "2026-12-20": {"dinner": {"person.anna": {"vote": "y"}}}}

async def test_clearing_removes_empty_branches(...):      # vote then "unknown" -> votes == {}
async def test_parallel_votes_both_survive(...):          # asyncio.gather for Anna and Ben, both stored
async def test_same_vote_again_does_nothing(...):         # no save, no listener call
async def test_failed_save_changes_nothing(...):
    with patch.object(Store, "async_save", AsyncMock()), pytest.raises(HomeAssistantError):
        await manager.async_set_vote(date(2026, 12, 20), "dinner", "person.anna", "y", None)
    assert manager.get_vote(date(2026, 12, 20), "dinner", "person.anna") == "unknown"
    # and no listener was called

@pytest.mark.parametrize(("keep_days", "kept"), [
    (30, ["2026-11-20", "2026-12-19"]), (0, [])])
async def test_cleanup_on_start(...):   # stored: 2026-11-19, 2026-11-20, 2026-12-19
async def test_midnight_moves_window_and_cleans_up(...):  # fire time change; dates[0] == 2026-12-21; listener called
async def test_window_across_clock_change(...):           # 2026-10-24: seven consecutive dates
async def test_unknown_code_counts_as_no_answer(...):     # stored {"vote": "x"} -> "unknown", not in votes_for
async def test_removed_person_is_ignored(...)
async def test_new_or_renamed_person_notifies_listeners(...)
async def test_person_leaving_home_does_not_notify(...)   # only the state changed
```

- [ ] **Step 2:** Run `.venv/bin/pytest -q tests/test_manager.py`. Expected: FAIL, no module `manager`.
- [ ] **Step 3: Implement `manager.py`** and create it in `async_setup_entry`.

Two points the tests don't make obvious:
- `Store.async_save` only logs write errors and returns normally. So `async_set_vote` holds a lock, saves a changed copy, reads it back through a new `Store` object, and raises `HomeAssistantError` (translation key `save_failed`) if it differs. The copy becomes the current data only after that. Skip reading back while Home Assistant is stopping, because the write is postponed then.
- Track people with `async_track_state_change_filtered` on the `person` domain and compare the resulting list, so location changes cause no updates. Track midnight with `async_track_time_change`.

- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** "Store votes by date with automatic cleanup"

### Task 3: `set_vote` action, permissions and event

**Files:** Create `permissions.py`, `announcer.py`, `services.py`, `services.yaml`, `icons.json`, `tests/test_services.py`, `tests/test_announcer.py`. Modify `__init__.py`, `manager.py`, `translations/`.

**Interfaces**
- Consumes: the manager from Task 2
- Produces: `may_edit(options: Mapping, person: Person, user_id: str | None) -> bool`; `Announcer(hass, manager)` with `flush() -> None`; `async_setup_services(hass) -> None`, called from `async_setup`

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(("restrict", "caller", "target", "allowed"), [
    (False, "anna", "person.ben", True),
    (True, "anna", "person.anna", True),
    (True, "anna", "person.ben", False),
    (True, "tablet", "person.ben", True),      # on the exception list, not a person
    (True, "admin", "person.ben", False),      # admins get no automatic exception
    (True, "unlinked", "person.ben", False),
    (True, None, "person.ben", True),          # automation without a user
])
async def test_permissions(...):  # calls the action with Context(user_id=...); ServiceValidationError if refused

@pytest.mark.parametrize(("field", "value"), [
    ("date", "2026-12-19"), ("date", "2026-12-27"), ("meal", "brunch"),
    ("person", "person.nobody"), ("vote", "x")])
async def test_bad_input_is_refused(...):     # error raised, nothing stored

async def test_last_day_of_window_is_allowed(...):        # 2026-12-26
async def test_vote_for_yesterday_after_midnight(...):    # time moves to 00:00:01, date 2026-12-20 -> refused
async def test_not_set_up(...)                            # action without a loaded entry -> ServiceValidationError
```

```python
async def test_event_content(...):
    # after Ben m -> y and 5 seconds, exactly one event:
    assert event.data == {"person": "Ben", "person_id": "person.ben", "date": "2026-12-20",
                          "day": "sunday", "meal": "dinner", "from_vote": "m", "vote": "y"}

async def test_several_taps_make_one_event(...):     # y, p, d within 5 s -> from "unknown" to "d"
async def test_back_to_start_makes_no_event(...)
async def test_two_people_make_two_events(...)
async def test_no_event_before_five_seconds(...)
async def test_saving_settings_still_announces(...): # reload within 5 s -> one event
async def test_stop_drops_waiting_events(...)        # EVENT_HOMEASSISTANT_STOP -> no event, vote stored
```

- [ ] **Step 2:** Run `.venv/bin/pytest -q tests/test_services.py tests/test_announcer.py`. Expected: FAIL.
- [ ] **Step 3: Implement.** The announcer keeps one `async_call_later` timer per `(date, meal, person_id)` with the vote before the first change. `flush()` runs on unload. `day` is always the English weekday name. `services.yaml` uses date, select and entity selectors; the options are translated.

Error texts: `not_allowed` "You can only change your own votes." / "Du kannst nur deine eigenen Einträge ändern."; `date_out_of_range` "You can only vote for today and the next six days." / "Du kannst nur für heute und die nächsten sechs Tage abstimmen."; `unknown_person`, `save_failed` and `not_loaded` in the same style.

- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** "Add set_vote action with permissions and change event"

### Task 4: Live data for the card

**Files:** Create `websocket.py`, `tests/test_websocket.py`. Modify `__init__.py`.

**Interfaces — Produces:** command `meal_attendance/subscribe`, open to every logged-in user. It sends this message at once and after every change:

```json
{
  "today": "2026-12-20",
  "dates": ["2026-12-20", "…", "2026-12-26"],
  "meals": ["breakfast", "lunch", "dinner"],
  "vote_types": [{"code": "y", "icon": "mdi:check-circle", "color": "…", "labels": {"en": "Yes", "de": "Ja"}}],
  "default_cycles": {"breakfast": "ypnm", "lunch": "ypdnm", "dinner": "ypdnm"},
  "people": [{"id": "person.anna", "name": "Anna", "editable": true}],
  "votes": {"2026-12-20": {"dinner": {"person.anna": "y"}}}
}
```

On unload it sends `{"unavailable": true}` and ends the subscription. Without a loaded entry the command answers with error code `not_loaded`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_non_admin_gets_data(hass_read_only_access_token, ...):   # full message as above
async def test_vote_is_pushed_before_the_action_returns(...)            # event message arrives before the result
async def test_midnight_pushes_new_dates(...)
async def test_editable_depends_on_the_viewer(...)      # restricted: Anna's user sees Anna true, Ben false
async def test_person_without_user_is_listed(...)       # restricted: editable False
async def test_special_characters_stay_unchanged(...)   # name "<b>Tom & Co" arrives as typed
async def test_past_votes_are_not_sent(...)
async def test_unload_and_not_loaded(...)
```

- [ ] **Step 2:** Run `.venv/bin/pytest -q tests/test_websocket.py`. Expected: FAIL.
- [ ] **Step 3: Implement**, with `editable` computed per connection through `may_edit`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** "Send live vote data to the card"

### Task 5: Sensors

**Files:** Create `sensor.py`, `tests/test_sensor.py`. Modify `__init__.py`, `translations/`, `icons.json`.

**Interfaces — Produces:** `sensor.meal_attendance_{breakfast,lunch,dinner}_{today,tomorrow}`. Set these entity IDs explicitly, so they are English in every language. Names are translated.

- [ ] **Step 1: Write the failing tests**

```python
async def test_counts(...):   # y, p, d, n, m and one person without a vote
    assert state.state == "4"
    assert state.attributes["plus_one"] == ["Ben"]       # same for yes, delayed, no, maybe
    assert state.attributes["no_answer"] == ["Finn"]

async def test_unknown_until_first_vote(...)     # "unknown"; a single "n" gives "0"
async def test_tomorrow_becomes_today(...)       # after midnight
async def test_all_six_exist(...)
```

- [ ] **Step 2:** Run `.venv/bin/pytest -q tests/test_sensor.py`. Expected: FAIL.
- [ ] **Step 3: Implement**, updating through `async_add_listener`, without polling. Counts and attribute names come from `VOTES`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** "Add sensors for today and tomorrow"

### Task 6: Card logic

**Files:** Create `frontend/logic.js`, `frontend/i18n.js`, `tests/frontend/logic.test.mjs`.

**Interfaces — Produces:**
- `resolveMeals(meals?: object) -> {breakfast, lunch, dinner}` with values `show`, `auto`, `hide`; defaults `auto`, `hide`, `show`; throws on other values, unknown meals, or if all are `hide`
- `rowsForDay(date: string, settings, dayVotes, expanded: boolean) -> {rows: {meal, extra}[], canExpand: boolean}`; `extra` marks rows visible only because the day is open
- `nextVote(current: string, cycle: string) -> string`
- `class VoteQueue(send: (key, vote) => Promise, onChange: () => void, onError: (err) => void)` with `set(key, vote)` and `shown(key, serverVote) -> string`
- `escapeHtml(text: string) -> string`
- `i18n.js`: `t(language: string, key: string, values?: object) -> string`; German for `de*`, otherwise English

- [ ] **Step 1: Write the failing tests** with `node:test`, where `2026-12-24` is a Thursday and `2026-12-26` a Saturday

```js
const auto = { breakfast: 'auto', lunch: 'auto', dinner: 'show' };
test('weekday hides auto meals', () => assert.deepEqual(
  rowsForDay('2026-12-24', auto, {}, false), { rows: [{ meal: 'dinner', extra: false }], canExpand: true }));
test('opened day shows them as extra', …)            // breakfast and lunch extra, dinner not
test('a vote shows the meal', …)                     // { breakfast: { 'person.anna': 'y' } }
test('opened day keeps the row after clearing', …)
test('weekend shows auto meals and has no plus', …)
test('hide wins over votes and is never behind plus', …)
test('defaults equal the old card', …)               // Thu: dinner; Sat: breakfast, dinner
test('all hidden throws', …)
test('cycle wraps to unknown', …)                    // ypnm: unknown→y→p→n→m→unknown; code not in cycle→unknown
test('quick taps send first and latest only', …)     // y, p, d while the first is pending → sends y, then d
test('failed send restores the server vote', …)      // shown() returns the server vote, onError called once
test('cells do not block each other', …)
test('escapeHtml', …)                                // '<b>Tom & "Co"' → '&lt;b&gt;Tom &amp; &quot;Co&quot;'
test('en and de have the same keys', …)
```

- [ ] **Step 2:** Run `node --test tests/frontend/*.test.mjs`. Expected: FAIL, module not found.
- [ ] **Step 3: Implement.** Build the weekday from the date's parts, never with `new Date("2026-12-24")`, which is read as UTC.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** "Add card logic"

### Task 7: Serve and connect the card

**Files:** Create `frontend/meal-attendance-grid.js`, `tests/test_frontend.py`, `tests/frontend/connection.test.mjs`. Modify `__init__.py`, `frontend/logic.js`.

**Interfaces — Produces:**
- Card address `/meal_attendance/<version>-<hash>/meal-attendance-grid.js`, where the hash is the first 8 characters of a SHA-256 over all files in `frontend/`. Putting it in the folder name makes the imports of `logic.js` and `i18n.js` change too, so no browser mixes old and new files.
- `class Feed(connection, onData: (data | null) => void, retryMs = 5000)` in `logic.js`, with `start()` and `stop()`; `null` means unavailable

- [ ] **Step 1: Write the failing tests**

```python
async def test_card_and_imports_are_served(...):   # all three files answer 200 without login
async def test_address_changes_with_content(...)   # changed file content -> different folder
async def test_frontend_loads_the_card(...)        # address is among the frontend's extra modules
```

```js
test('retries while the integration is missing', …)   // "unknown_command" and "not_loaded": null, then data
test('reconnects after a restart', …)                 // connection "ready" event → exactly one new subscription
test('resubscribes after unavailable', …)
test('stop ends subscription and retries', …)         // also if stop() comes before subscribing finished
```

- [ ] **Step 2:** Run `.venv/bin/pytest -q tests/test_frontend.py` and `node --test tests/frontend/*.test.mjs`. Expected: new tests FAIL.
- [ ] **Step 3: Implement.** Use `async_register_static_paths` and `add_extra_js_url` in `async_setup`; read files in the executor. Subscribe with `{resubscribe: false}`, because Home Assistant's own retry gives up if the integration isn't loaded yet after a restart.
- [ ] **Step 4:** Run both commands. Expected: PASS.
- [ ] **Step 5: Commit** "Serve the card and keep it connected"

### Task 8: Card display and editor

**Files:** Modify `frontend/meal-attendance-grid.js`, `frontend/i18n.js`. Create `dev/preview.html`.

**Interfaces**
- Consumes: Tasks 4, 6 and 7
- Produces: element `meal-attendance-grid`, listed in the card picker as "Meal Attendance"

- [ ] **Step 1: Create `dev/preview.html`,** which shows the card with a fake connection and switches for: restricted user, name `<b>Tom & Co`, refused vote, unavailable, German, dark colours, and a 320 px wide frame.
- [ ] **Step 2: Implement the card.**
  - Carry over layout, sizes, icons and weekend shading from `dist/ha-meal-attendance-card.js` v1.4.0 in the old repo, without its version label.
  - The date (`Fri 25.12.`) is a `<button>` with `+` or `−` and `aria-expanded` if `canExpand`; otherwise plain text. Extra rows have a dimmed label.
  - Cells are `<button>`s with a label such as "Anna, Dinner, Friday: Yes". Cells that can't be changed are dimmed and `disabled`.
  - After redrawing, keyboard focus stays on the same cell.
  - Votes go out through the `meal_attendance.set_vote` action. Errors appear as a `hass-notification` with the server's message.
  - Unavailable: "Meal Attendance isn't available right now. Reconnecting…" / "Essensplaner gerade nicht verfügbar. Verbinde neu…"
  - Use `getConfigForm()` with an expandable group named `meals` holding three selects, plus a text field `cycle`. `getStubConfig()` returns the three default values.
- [ ] **Step 3: Check every switch in the browser** by serving the repo on `127.0.0.1`. Expected: names appear as typed, nothing scrolls sideways at 320 px with four people, every cell can be reached and changed with Tab and Space, and the console has no errors.
- [ ] **Step 4:** Run all Python and Node tests. Expected: PASS.
- [ ] **Step 5: Commit** "Add the card display and editor"

### Task 9: Check in a real Home Assistant

**Files:** Create `CONTRIBUTING.md`. Modify `.gitignore` (add `dev/config/`).

- [ ] **Step 1: Start Home Assistant locally.** Docker Desktop must be running; ask the user to start it if it isn't.

```bash
docker run -d --name meal-ha -p 127.0.0.1:8124:8123 -e TZ=Europe/Berlin \
  -v "$PWD/dev/config:/config" \
  -v "$PWD/custom_components/meal_attendance:/config/custom_components/meal_attendance:ro" \
  ghcr.io/home-assistant/home-assistant:2026.12.3
```

Create an admin, plus two non-admin test users `member` (linked to person Anna) and `tablet` (no person), and a second person Ben.

- [ ] **Step 2: Go through this list.** Each line must hold:
  - The integration can be added in the UI, and the card appears in the picker without adding a resource.
  - Restriction off: `member` can change Ben's vote, and a listening admin sees one `meal_vote_changed`.
  - Restriction on: `member` can change only Anna, `tablet` can change both, and the admin can't change Ben.
  - Two browsers show each other's votes at once. An extra breakfast appears on the other browser after its first vote.
  - After `docker restart meal-ha`, an open card recovers without a reload, and the votes are still there.
  - The editor changes all three meal settings. German and English look right.
  - The Home Assistant log has no errors or warnings from `meal_attendance`, apart from the usual custom integration notice.
- [ ] **Step 3: Write `CONTRIBUTING.md`:** test setup, local Home Assistant, branch and release steps.
- [ ] **Step 4: Commit** "Document local testing"

### Task 10: Ready to publish

**Files:** Create `README.md`, `CHANGELOG.md`, `brand/icon.png` (256 × 256, transparent), `.github/workflows/validate.yml`, issue templates from the old repo.

- [ ] **Step 1: Write the workflow.** On push, pull request, release and weekly: Marketplace validation (`category: integration`), hassfest (`home-assistant/actions/hassfest@master`), the Python tests and the Node tests. On release also fail if the tag isn't `v` plus the manifest version.
- [ ] **Step 2: Write the README:** purpose, screenshot with made-up names, installation, card settings, integration settings including the tablet user, action, event with the notification example, and sensors. Add a section on moving from the old card, taken from "Switching over" in the spec.
- [ ] **Step 3:** Run all tests. Expected: PASS. **Commit** "Add documentation and checks"
- [ ] **Step 4: Ask the user,** then create the public GitHub repo with description and topics, and push. Expected: all four checks green.
- [ ] **Step 5: Ask the user,** then set the version to `0.1.0-beta.1` and publish it as a pre-release.

The move on the real Home Assistant follows "Switching over" in the spec, together with the user. The list of votes is revised before version 1.0.0.
