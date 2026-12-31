# Meal Attendance integration: design

Status: approved on 2026-12-20. Points marked as proposals were accepted with it.

Points marked **(proposal)** are suggestions by the author rather than explicit wishes.

## Why

The current card works, but it does a backend's job from the browser:

- Votes live as JSON in seven `input_text` helpers. They carry no date, need a reset automation, hold at most 255 characters, and are rewritten as a whole on every tap, so votes can be lost.
- The card fires `meal_vote_changed` itself. Home Assistant allows that only for admins, so votes by other users are saved but never announced.
- `restrict_editing` is only checked in the browser.

A custom integration takes over storage, rules and events. The card only displays votes and sends them.

## Goals

- Every household member can vote without admin rights, and every vote is announced.
- Votes belong to a real date. No helpers and no reset automation.
- If wanted, users may only change their own votes. The server enforces this, with an exception for chosen users such as a shared wall tablet.
- Breakfast, lunch and dinner are possible on every day, for example on holidays, without cluttering the card on normal days.
- One install delivers the integration and the matching card.
- The existing notification automation keeps working with small edits.

## Non-goals

- Meal planning, recipes or shopping lists.
- Meals other than breakfast, lunch and dinner.
- Detecting holidays automatically. (Since the sixth beta, the card can use a holiday calendar.)
- Showing or editing past days in the card. Their votes are kept for a while (see Data), but only in storage.
- Hiding votes. Every logged-in user can see all votes.

It would be a failure if voting took more taps than today, or if the wall tablet needed an admin account.

## Approaches

| Approach | Trade-off |
| --- | --- |
| Card only; automation watches the helpers | Small, and fixes the missing announcements. Votes can still be lost, permissions aren't real, helpers stay. |
| **Custom integration that ships the card (chosen)** | Solves all of the above. Needs Python, tests and a Home Assistant restart per update. |
| Calendar or to-do list as storage | Native storage, but a poor fit for person × meal × day, and no per-person permissions. |

## Overview

```
card ── subscribe ─────────────▶ ┌───────────────────────┐ ──▶ storage file
card ── set_vote ──────────────▶ │ meal_attendance       │ ──▶ sensors
automation/script ── set_vote ─▶ │ check, save, announce │ ──▶ meal_vote_changed
                                 └───────────────────────┘
```

Domain: `meal_attendance`. Set up once through the UI, with no YAML. Minimum Home Assistant version: 2026.11 **(proposal)**.

## Data

A vote is stored per date, meal and person:

```json
{"2026-12-20": {"dinner": {"person.anna": {"vote": "y"}, "person.ben": {"vote": "l"}}}}
```

- Codes, revised after the second beta: `y` yes, `n` no, `m` maybe, `p` plus one, `l` eat later, `e` eat early, `h` in a hurry. No entry, or a code that no longer exists, means no answer.
- The integration defines each vote in one place: code, names, icon, colour, and how many people it counts as. The card gets this list from the integration instead of having its own.
- Each vote is stored as an object, so details such as a number of guests can be added without converting old data. The storage file has a version number for changes that do need converting.
- Storage uses Home Assistant's own storage helper and is included in backups.
- "Today" follows Home Assistant's time zone, not the browser's.
- Voting is possible for today and the next 13 days (six until the sixth beta).
- **Keep past votes for (days)** is a setting under the integration's **Configure** button. The default is 30. Allowed are 0 to 365 **(proposal)**; 0 deletes a day's votes as soon as the day is over.
- Older votes are deleted at midnight, at startup and when the setting is changed, so a missed midnight is caught up. Lowering the number therefore deletes votes right away, and the settings dialog says so.
- Added after the fourth beta: **Fill in empty votes for** (meals, default none, which is off), **Fill in when the day is this close (days)** (0 to 13, default 5; 0 to 6 until the sixth beta) and **Vote to fill in** (default `n`). Runs at startup, after changing the settings and every hour. Cleared votes are not filled in right away, because tapping past the last vote would then never reach the first one. Filling in fires no event.
- Past votes can't be changed and don't appear in the card. They can't show up as next week's votes, because every vote has its date.
- Every day can hold votes for `breakfast`, `lunch` and `dinner`.
- People are all `person` entities. New people appear without a reload. Votes of a removed person are ignored.

## Which meals are shown

Each card sets this per meal:

```yaml
type: custom:meal-attendance-grid
meals:
  breakfast: auto
  lunch: hide
  dinner: show
```

| Value | Behaviour |
| --- | --- |
| `show` | Always has a row, on every day. |
| `auto` | Has a row on Saturdays and Sundays, and on any other day as soon as someone has voted on it. Otherwise it is behind a small `+` next to the date. |
| `hide` | Never appears on this card, not even behind `+` or when it has votes. |

The values above are the defaults. The table and the example below apply to cards with three meals; for two, see the note on one row. The card's visual editor offers them as three dropdowns.

With breakfast and lunch both on `auto`:

```
             Anna  Ben  Cleo
Thu 24.12. +
  Dinner      ✔     ✔    ?
Fri 25.12. +
  Dinner      ✔     ○    ○

tap + on Friday

Fri 25.12. −
  Breakfast   ○     ○    ○      (dimmed label: not shown to others yet)
  Lunch       ○     ○    ○      (dimmed label: not shown to others yet)
  Dinner      ✔     ○    ○
```

- Tapping `+` opens the day's hidden meals on this device only. `−` closes them again. The whole date is the tap area, so it is easy to hit on a phone.
- The first vote makes the row appear for everyone whose card has that meal on `auto`. Nobody has to mark a day as a holiday.
- When the last vote on such a meal is cleared, the row disappears again. It stays on a device that opened the day, so it doesn't vanish while someone is tapping through the votes.
- The setting belongs to the card, so a phone dashboard and the wall tablet can differ. A card with a meal on `hide` gives no hint that others have voted on it.
- The first vote also sends the usual event, so the notification tells others that an extra meal is planned, as long as the automation covers that day.
- A day has a `+` only if an `auto` meal is hidden on it, or if it is in one row as described next.
- Added after the first beta: if a card uses exactly two meals and at least one is on `auto`, every day shows both votes next to each other in one row (the second beta did this on weekdays only), whether or not someone has voted. `+` gives each meal its own row, `−` joins them again.
- Added after the fifth beta, and replaces what is written above where it differs:
  - New values `weekends`, `calendar` and `weekends_calendar`, plus the card setting `calendars` (a list). A day counts if any of the calendars has an entry on it. The card subscribes to the calendars itself, so the integration is not involved.
  - Any vote but "no" makes such a meal appear for everyone. "No" doesn't, because it can be filled in automatically. This now also applies to `auto`. Filling in ignores whether a meal is shown.
  - If a calendar can't be read, the meal is shown, so that nobody misses it.
  - Two meals share a row unless both are on `show`. There is no `+` or `−` in this layout anymore. A meal that isn't shown leaves its place empty, so the other one stays where it is.
  - `+` only remains for `auto` on cards with three meals, where nothing else would reach the meal.
  - Empty votes show the icon of their meal in grey, since the seventh beta in a thin ring as big as the circle of a vote. This replaces the icons below the date.
  - Considered instead: the setting in the integration, for all cards at once. It stays in the card so that a phone and a wall tablet can differ.
- Added after the sixth beta: the card setting `days` (1 to 14, default 7) sets how many days are shown. 14 is the most, as votes exist only for today and the next 13 days.
- `hide` is about display only. The action, event and sensors always support all three meals.
- If all three meals are on `hide`, the card shows a configuration error.

## Action: `meal_attendance.set_vote`

| Field | Values |
| --- | --- |
| `date` | Today to 13 days ahead |
| `meal` | `breakfast`, `lunch` or `dinner`, on any day |
| `person` | A `person` entity |
| `vote` | `y`, `n`, `m`, `p`, `l`, `e`, `h`, or `unknown` to clear |

It sets a given vote instead of "the next one", so repeating a call is harmless. It changes one cell only, so simultaneous votes can't overwrite other cells. If two people change the same cell, the last one wins.

Order: check input, check permission, save, update the card and sensors. The announcement follows later (see Event). If a step fails, the caller gets an error and nothing is announced.

## Permissions

Two more settings under **Configure**:

- **Users may only change their own votes**: off by default, as today. Everyone can change every vote.
- **Users who may vote for everyone**: a list of Home Assistant users, empty by default. The wall tablet's user goes here. It only matters when the first option is on.

With the first option on:

| Caller | May change |
| --- | --- |
| User linked to a person | That person's votes |
| User on the exception list | All votes |
| Any other user, admins included | Nothing beyond their own votes |
| Automation without a user | All votes |

Admins get no automatic exception **(proposal)**, so a wrong tap on an admin's phone can't change someone else's vote. An admin can add themselves to the list.

**With the first option on, the tablet needs its own Home Assistant user.** If it is logged in as a family member, the exception would also apply on that person's phone. The user should be a non-admin, and shouldn't be linked to a person, or it would get its own column.

Anyone standing at the tablet can vote for anyone. That is the purpose of the exception.

## Event: `meal_vote_changed`

The server fires it, so no admin rights are needed. Name and existing fields stay the same; `date` and `person_id` are new:

```yaml
person: Anna
person_id: person.anna
date: "2026-12-20"
day: sunday
meal: dinner
from_vote: m
vote: y
```

Tapping through several votes shouldn't send several messages. The server waits until a cell has been unchanged for 5 seconds **(proposal)**, then fires one event with the vote before the first tap and the final vote. If both are equal, it fires nothing. Each cell has its own timer, so two people voting at once produce two events. The browser may be closed in the meantime, which avoids the earlier Android problem.

Votes waiting for these 5 seconds when Home Assistant stops are saved but not announced.

## Sensors

Six sensors: breakfast, lunch and dinner, each for today and tomorrow. English names, for example `sensor.meal_attendance_dinner_today`.

- The state is the number of people eating: `y`, `l`, `e` and `h` count 1, `p` counts 2, `m` and `n` count 0.
- Attributes list the names per answer: `yes`, `no`, `maybe`, `plus_one`, `eat_later`, `eat_early`, `in_a_hurry`, `no_answer`.
- The sensor is `unknown` until someone has voted on that meal, so "no answers yet" differs from "nobody is eating".

## Card

- Type `custom:meal-attendance-grid` **(proposal)**. The new name lets old and new card run side by side during the switch.
- Works without configuration. Optional settings are `meals` (see above) and `cycle`. A visual editor covers both.
- Looks and taps like today: one column per person, starting today. The default cycle is `ynmpleh` for every meal.
- Receives votes live from the integration, and redraws at midnight because the server sends the new date range.
- Shows a tap immediately, then sends it. While a cell is being sent, further taps on it are collected and only the latest vote is sent next. If sending fails, the old vote returns and a message appears.
- Dims cells the current user may not change. The server decides and tells the card which ones.
- German and English, following the user's language setting.
- Cells are real buttons with labels, usable by keyboard and screen reader. Names are inserted as text, not HTML.
- If the integration isn't set up or is restarting, the card says so and reconnects by itself.

The integration serves the card file and loads it into the frontend, with the version in the URL. No dashboard resource is needed.

## Repository and releases

- New public repo `kgroshert/meal-attendance` **(proposal)**, because the Marketplace treats integrations and cards as different categories. MIT license as before.
- Layout: `custom_components/meal_attendance/` with the card in `frontend/` and an icon in `brand/`, which Marketplace validation requires.
- One version number in `manifest.json`. The card takes its version from there.
- Same branch model as today: feature branch, pull request, release. GitHub runs the Marketplace check, Home Assistant's own validation (hassfest) and the tests.
- An integration can't run twice side by side like the `-dev` card. Testing uses a local Home Assistant in Docker with three test users (admin, member, tablet), then a pre-release at home if wanted.

## Tests

Server tests cover at least:

- the permission table above, row by row
- date limits, and midnight and daylight-saving changes
- cleanup with the default, with 0 days and after lowering the setting, also at startup after a missed midnight; past days stay out of the card
- two votes at the same time on the same day
- event bundling: several taps, back to the start, two cells at once
- failed saving: error returned and no event
- sensor counts

The card is checked in the local Home Assistant as each of the three users: voting, a refused vote (with the restriction on), `show`, `auto` and `hide` on weekdays and weekends, opening and closing extra meals, first vote and last vote cleared, quick taps, reconnecting, German and English.

## Switching over

1. Install the integration and restart. The old card keeps working.
2. Only if the restriction is wanted: create a tablet user, log the tablet in with it, add it to the exception list, then turn the restriction on.
3. Add the new card to a test view and try it as different users.
4. Copy the current week's votes once by calling `set_vote`. The integration contains no import feature **(proposal)**, because it would only ever run once for seven days of votes.
5. Replace the card on the dashboard.
6. Change the notification automation: remove the 5-second delay and change its mode from `restart` to `queued`. Add "Mittagessen" for `lunch` to its meal names. Its trigger and day condition stay.
7. After a week without problems, delete the reset automation, the seven helpers and the old card. Archive this repo with a link to the new one.

To go back before step 7, put the old card back and undo the automation changes. Both cards store votes separately, so votes made in the new card don't appear in the old one.

## Left to the builder

Internal structure, the card's live-update message format, test tooling, icon design, and exact wording of texts.
