# Changelog

## 0.1.0-beta.7 (2026-12-31)

- Votes are possible for 14 days instead of seven.
- New card setting for the number of days to show, from 1 to 14. The default stays 7.
- Empty votes can be filled in up to 13 days ahead.
- The grey meal icons in empty votes are smaller, with a thin ring around them.

## 0.1.0-beta.6 (2026-12-31)

- Meals can be shown only on weekends, on days with a calendar entry, or both. With a holiday calendar, breakfast appears on weekends and holidays, for example.
- Empty votes show the icon of their meal. The icons below the date are gone.
- Cards with two meals no longer have a `+` next to the date.
- "No" doesn't make a hidden meal appear anymore, because it can be filled in automatically.

## 0.1.0-beta.5 (2026-12-30)

- New optional settings to fill in empty votes when a day gets close, for example with "no" five days ahead. Off by default.

## 0.1.0-beta.4 (2026-12-20)

- Thin lines separate the people.
- "Plus one" is now orange and "maybe" purple.

## 0.1.0-beta.3 (2026-12-20)

- New votes: yes, no, maybe, plus one, eat later, eat early and in a hurry. Tapping goes through them in this order, for every meal.
- **Breaking:** the vote `d` (early/late) is gone. Cells with it show no answer, so please vote again. Automations and `cycle` settings that use `d` need `l` (eat later) or `e` (eat early). The sensor attribute `delayed` is replaced by `eat_later` and `eat_early`.
- Two meals are next to each other in one row on weekends too.

## 0.1.0-beta.2 (2026-12-20)

- On weekdays, two meals such as breakfast and dinner are next to each other in one row. The `+` still gives each its own row.

## 0.1.0-beta.1 (2026-12-20)

First version, the successor of [ha-meal-attendance-card](https://github.com/kgroshert/ha-meal-attendance-card).

- Votes are stored by date in the integration. No helpers and no automation to clear them are needed.
- Everyone can vote, also users without administrator rights.
- Breakfast, lunch and dinner on every day. Each card decides which meals it always shows, shows when needed, or hides.
- Optional restriction to one's own votes, with exceptions for users such as a shared tablet.
- `meal_vote_changed` fires once per change, 5 seconds after the last tap.
- Action `meal_attendance.set_vote`, and six sensors for today and tomorrow.
- Visual editor, German and English.

The list of possible votes may still change before version 1.0.0.
