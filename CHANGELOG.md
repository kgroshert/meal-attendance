# Changelog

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
