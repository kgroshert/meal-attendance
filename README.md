# Meal Attendance

A Home Assistant integration where everyone in your household votes whether they eat at home. It comes with its own dashboard card.

<img src="docs/images/card.png" width="380" alt="The card: the next seven days as rows, one column per person, with breakfast and dinner next to each other and icons for the seven possible votes">

- Vote for up to 14 days by tapping. All devices show the change at once.
- Works for every user, not only administrators.
- Tells your automations about changes, for example to notify whoever cooks.
- Sensors count how many people eat today and tomorrow.
- German and English.

## Installation

Needs Home Assistant 2026.11 or newer.

1. In Home Assistant's Marketplace, add `https://github.com/kgroshert/meal-attendance` as a custom repository of the type **Integration**.
2. Download **Meal Attendance** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Meal Attendance**.
4. Edit a dashboard and add the card **Meal Attendance**. You don't need to add a resource.

The columns are the people under **Settings > People**.

## Votes

| Code | Meaning | People counted |
| --- | --- | --- |
| `y` | Yes | 1 |
| `n` | No | 0 |
| `m` | Maybe | 0 |
| `p` | Plus one: yes, and one guest | 2 |
| `l` | Eat later | 1 |
| `e` | Eat early | 1 |
| `h` | In a hurry | 1 |

Each tap moves on to the next vote. After the last one, the vote is cleared.

## Card

The card works without any settings. These are the defaults:

```yaml
type: custom:meal-attendance-grid
meals:
  breakfast: auto
  lunch: hide
  dinner: show
```

| Value | The meal is shown |
| --- | --- |
| `show` | Always |
| `weekends` | On Saturdays and Sundays |
| `calendar` | On days with an entry in one of the `calendars` |
| `weekends_calendar` | On weekends and on days with an entry |
| `auto` | Only as much as needed, see below |
| `hide` | Never, even if there are votes |

If the card uses two meals, both votes are next to each other in one row, unless both meals are set to `show`. On days when one of them isn't shown, its place stays empty. A vote that is still empty shows the icon of its meal.

If someone votes anything but "no" on a meal, it is shown that day, whatever the day (except with `hide`). "No" doesn't count, because it can be [filled in automatically](#filling-in-empty-votes).

`auto` shows the meal every day if the card uses two meals. With all three, the meal gets a row on weekends and when someone has voted on it. On other days, tap the date with the `+` to vote on it.

### Breakfast on weekends and holidays

```yaml
type: custom:meal-attendance-grid
meals:
  breakfast: weekends_calendar
  lunch: hide
  dinner: show
calendars:
  - calendar.germany_bw
```

You can choose several calendars. Every entry counts, whatever its name or time, so use a calendar that has nothing but the days you want. For public holidays, add Home Assistant's **Holiday** integration, which creates such a calendar for your country and region.

If a calendar can't be read, the card shows the meal every day until it can.

### Number of days

`days` sets how many days the card shows, starting today, for example `days: 5`. It can be 1 to 14, and the default is 7. This only affects this card. Votes for later days stay stored, and [filling in empty votes](#filling-in-empty-votes) has its own number of days.

### Order of votes

`cycle` changes the votes and their order when tapping, for example `cycle: yn` for only yes and no. The default is `ynmpleh`, which is all votes in the order of the table above.

## Settings

You find these under **Settings > Devices & services > Meal Attendance**, behind the gear.

| Setting | Default | |
| --- | --- | --- |
| Keep past votes for (days) | 30 | 0 to 365. Older votes are deleted. Lowering the number deletes them right away. |
| Users may only change their own votes | Off | A user's own votes are those of the person linked to the user. This also applies to administrators. |
| Users who may vote for everyone | None | For example the user of a shared wall tablet. Only matters if the setting above is on. |
| Fill in empty votes for | None | The meals for which everyone without an answer gets a vote. No meal turns this off. |
| Fill in when the day is this close (days) | 5 | 0 is only today, 13 is all 14 days. With 5, today and the next five days are filled in. |
| Vote to fill in | No | Any of the votes above. |

A shared tablet needs its own Home Assistant user for this, without administrator rights and not linked to a person. Automations may always change every vote.

If a dashboard says that the card doesn't exist right after a restart, Home Assistant was still starting. Reload the page.

Removing the integration keeps the stored votes, so they are still there if you install it again.

### Filling in empty votes

With this, days that are close have no empty votes. Votes that someone has set are never replaced, and filled in votes can be changed like any other.

- Votes are filled in at midnight, at the start of Home Assistant and when you change the settings. A vote that someone clears is filled in again at the next full hour.
- Filled in votes don't fire `meal_vote_changed`, so they send no notifications. Changing one does.
- The sensors count them like votes that someone has set.
- If you fill in "no", put it first in the card, for example with `cycle: nympleh`. Then one tap changes it to "yes" instead of seven.

## Notifications

Five seconds after the last tap on a vote, Home Assistant fires the event `meal_vote_changed`:

```yaml
person: Anna
person_id: person.anna
date: "2026-12-24"
day: thursday
meal: dinner        # breakfast, lunch or dinner
from_vote: unknown  # the vote before, unknown means no answer
vote: p
```

Use `date` to tell which day it is. `day` is only the name of the weekday, which can also be one in the next week.

This automation sends a message when a vote for today or tomorrow changes:

```yaml
alias: Meal vote changed
mode: queued
triggers:
  - trigger: event
    event_type: meal_vote_changed
conditions:
  - condition: template
    value_template: >
      {{ trigger.event.data.date in [
        now().date() | string,
        (now().date() + timedelta(days=1)) | string
      ] }}
actions:
  - variables:
      votes:
        y: "yes"
        n: "no"
        m: maybe
        p: plus one
        l: eat later
        e: eat early
        h: in a hurry
        unknown: no answer
  - action: notify.notify
    data:
      message: >
        {{ trigger.event.data.person }},
        {{ trigger.event.data.meal }} on {{ trigger.event.data.day }}:
        {{ votes[trigger.event.data.vote] }}
```

Keep `mode: queued`. Otherwise you miss messages when several people vote at the same time.

## Sensors

There is one sensor per meal for today and tomorrow, for example `sensor.meal_attendance_dinner_today`. It shows how many people eat, and is `unknown` until someone has voted. The attributes `yes`, `no`, `maybe`, `plus_one`, `eat_later`, `eat_early`, `in_a_hurry` and `no_answer` list the names.

## Action

`meal_attendance.set_vote` sets a vote from an automation or script:

```yaml
action: meal_attendance.set_vote
data:
  date: "2026-12-24"
  meal: dinner
  person: person.anna
  vote: "y"         # unknown clears the vote
```

Only today and the next 13 days can be changed.

## Moving from the old card

This integration replaces [ha-meal-attendance-card](https://github.com/kgroshert/ha-meal-attendance-card). Both can run side by side, but they store their votes separately.

1. Install the integration and add the new card next to the old one.
2. Enter this week's votes again. They are not copied.
3. Change your notification automation: remove any delay, set `mode: queued`, and add `lunch` if you translate meal names. The event has the same name and all the old fields.
4. Once everything works, delete the old card, its seven text helpers and the automation that clears them.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
