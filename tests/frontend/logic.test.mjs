import assert from 'node:assert/strict';
import { test } from 'node:test';

import { TEXTS, t } from '../../custom_components/meal_attendance/frontend/i18n.js';
import {
  VoteQueue,
  checkCalendars,
  checkCycle,
  columnNames,
  eventDays,
  fitsInOneRow,
  nextVote,
  resolveCycle,
  resolveDays,
  resolveMeals,
  rowsForDay,
} from '../../custom_components/meal_attendance/frontend/logic.js';

const THURSDAY = '2026-12-24';
const SATURDAY = '2026-12-26';
const auto = { breakfast: 'auto', lunch: 'auto', dinner: 'show' };
const meals = (result) => result.rows.map((row) => row.meal);

test('weekday hides auto meals', () => {
  assert.deepEqual(rowsForDay(THURSDAY, auto, {}, false), {
    rows: [{ meal: 'dinner', extra: false }],
    canExpand: true,
  });
});

test('opened day shows them as extra', () => {
  assert.deepEqual(rowsForDay(THURSDAY, auto, {}, true), {
    rows: [
      { meal: 'breakfast', extra: true },
      { meal: 'lunch', extra: true },
      { meal: 'dinner', extra: false },
    ],
    canExpand: true,
  });
});

test('a vote shows the meal', () => {
  const votes = { breakfast: { 'person.anna': 'y' } };
  assert.deepEqual(rowsForDay(THURSDAY, auto, votes, false), {
    rows: [
      { meal: 'breakfast', extra: false },
      { meal: 'dinner', extra: false },
    ],
    canExpand: true,
  });
});

test('a cleared vote does not show the meal', () => {
  const votes = { breakfast: { 'person.anna': 'unknown' } };
  assert.deepEqual(meals(rowsForDay(THURSDAY, auto, votes, false)), ['dinner']);
});

test('opened day keeps the row after clearing', () => {
  const voted = rowsForDay(THURSDAY, auto, { breakfast: { a: 'y' } }, true);
  const cleared = rowsForDay(THURSDAY, auto, {}, true);
  assert.deepEqual(meals(voted), ['breakfast', 'lunch', 'dinner']);
  assert.deepEqual(meals(cleared), ['breakfast', 'lunch', 'dinner']);
});

test('weekend shows auto meals and has no plus', () => {
  for (const day of [SATURDAY, '2026-12-27']) {
    const result = rowsForDay(day, auto, {}, false);
    assert.deepEqual(meals(result), ['breakfast', 'lunch', 'dinner']);
    assert.equal(result.canExpand, false);
  }
});

test('hide wins over votes and is never behind plus', () => {
  const settings = { breakfast: 'hide', lunch: 'hide', dinner: 'show' };
  const votes = { lunch: { a: 'y' } };
  for (const expanded of [false, true]) {
    assert.deepEqual(rowsForDay(THURSDAY, settings, votes, expanded), {
      rows: [{ meal: 'dinner', extra: false }],
      canExpand: false,
    });
  }
});

test('default settings', () => {
  const settings = resolveMeals();
  assert.deepEqual(settings, { breakfast: 'auto', lunch: 'hide', dinner: 'show' });
  assert.equal(fitsInOneRow(settings), true);
  assert.deepEqual(meals(rowsForDay(SATURDAY, settings, {}, false)), [
    'breakfast',
    'dinner',
  ]);
});

test('settings are merged with the defaults', () => {
  assert.deepEqual(resolveMeals({ lunch: 'auto' }), {
    breakfast: 'auto',
    lunch: 'auto',
    dinner: 'show',
  });
});

test('wrong settings throw', () => {
  assert.throws(() => resolveMeals({ lunch: 'sometimes' }), /lunch/);
  assert.throws(() => resolveMeals({ brunch: 'show' }), /brunch/);
});

test('all hidden throws', () => {
  assert.throws(() => resolveMeals({ breakfast: 'hide', dinner: 'hide' }));
});

test('cycle wraps to unknown', () => {
  const seen = [];
  let vote = 'unknown';
  for (let i = 0; i < 5; i += 1) {
    vote = nextVote(vote, 'ypnm');
    seen.push(vote);
  }
  assert.deepEqual(seen, ['y', 'p', 'n', 'm', 'unknown']);
  assert.equal(nextVote('d', 'ypnm'), 'unknown');
});

test('columns show first names unless two are the same', () => {
  const people = ['Anna Example', 'Ben One', 'Ben Two', 'Cleo'].map((name) => ({ name }));
  assert.deepEqual(columnNames(people), ['Anna', 'Ben One', 'Ben Two', 'Cleo']);
});

/** A queue whose requests are answered by hand. */
function createQueue() {
  const sent = [];
  const errors = [];
  const queue = new VoteQueue(
    (key, vote) =>
      new Promise((resolve, reject) => sent.push({ key, vote, resolve, reject })),
    () => {},
    (error) => errors.push(error),
  );
  return { queue, sent, errors };
}
const settle = () => new Promise((resolve) => setImmediate(resolve));

test('quick taps send first and latest only', async () => {
  const { queue, sent } = createQueue();
  for (const vote of ['y', 'p', 'd']) queue.set('a', vote);
  assert.deepEqual(sent.map((s) => s.vote), ['y']);
  assert.equal(queue.shown('a', 'unknown'), 'd');
  sent[0].resolve();
  await settle();
  assert.deepEqual(sent.map((s) => s.vote), ['y', 'd']);
  assert.equal(queue.shown('a', 'y'), 'd');
  sent[1].resolve();
  await settle();
  assert.equal(queue.shown('a', 'n'), 'n');
});

test('failed send restores the server vote', async () => {
  const { queue, sent, errors } = createQueue();
  queue.set('a', 'y');
  queue.set('a', 'p');
  sent[0].reject(new Error('no'));
  await settle();
  assert.equal(queue.shown('a', 'm'), 'm');
  assert.equal(errors.length, 1);
  assert.equal(sent.length, 1);
  queue.set('a', 'n');
  assert.equal(sent.length, 2);
});

test('cells do not block each other', () => {
  const { queue, sent } = createQueue();
  queue.set('a', 'y');
  queue.set('b', 'n');
  assert.deepEqual(sent.map((s) => [s.key, s.vote]), [['a', 'y'], ['b', 'n']]);
});

test('en and de have the same keys', () => {
  assert.deepEqual(Object.keys(TEXTS.en).sort(), Object.keys(TEXTS.de).sort());
});

test('language falls back to English', () => {
  assert.equal(t('de-AT', 'dinner'), 'Abendessen');
  assert.equal(t('fr', 'dinner'), 'Dinner');
  assert.equal(t(undefined, 'dinner'), 'Dinner');
  assert.equal(
    t('en', 'cell', { person: 'Anna', meal: 'Dinner', day: 'Friday', vote: 'Yes' }),
    'Anna, Dinner, Friday: Yes',
  );
});

test('cycle setting', () => {
  const codes = ['y', 'p', 'd', 'n', 'm'];
  assert.equal(resolveCycle(undefined, 'ypnm', codes), 'ypnm');
  assert.equal(resolveCycle('', 'ypnm', codes), 'ypnm');
  assert.equal(resolveCycle('yn', 'ypnm', codes), 'yn');
  assert.equal(resolveCycle('yxn', 'ypnm', codes), 'yn');
  assert.equal(resolveCycle('x', 'ypnm', codes), 'ypnm');
  assert.throws(() => checkCycle('yny'), /once/);
  assert.throws(() => checkCycle(5), /cycle/);
  checkCycle(undefined);
  checkCycle('yn');
});

test('a tapped meal keeps its row when its only vote is cleared', () => {
  const settings = auto;
  const tapped = new Set(['breakfast']);
  const before = rowsForDay(THURSDAY, settings, { breakfast: { a: 'm' } }, false, tapped);
  const cleared = rowsForDay(THURSDAY, settings, { breakfast: { a: 'unknown' } }, false, tapped);
  assert.deepEqual(meals(cleared), ['breakfast', 'dinner']);
  assert.deepEqual(cleared, before);
});

test('a tapped meal does not reveal other meals', () => {
  const result = rowsForDay(THURSDAY, auto, {}, false, new Set(['breakfast']));
  assert.deepEqual(meals(result), ['breakfast', 'dinner']);
  assert.equal(result.canExpand, true);
});

test('an opened day can be closed after tapping', () => {
  const result = rowsForDay(THURSDAY, auto, {}, true, new Set(['breakfast']));
  assert.equal(result.canExpand, true);
});

test('two meals share a row every day', () => {
  const two = { breakfast: 'auto', lunch: 'hide', dinner: 'show' };
  assert.equal(fitsInOneRow(two), true);
  assert.equal(fitsInOneRow({ ...two, dinner: 'auto' }), true);
  assert.equal(fitsInOneRow({ ...two, breakfast: 'show' }), false);
  assert.equal(fitsInOneRow({ ...two, breakfast: 'hide' }), false);
  assert.equal(fitsInOneRow(auto), false);
  assert.equal(fitsInOneRow({ ...two, breakfast: 'weekends' }), true);
  assert.equal(fitsInOneRow({ ...two, breakfast: 'weekends_calendar' }), true);
});

test('two meals share a row and need no plus', () => {
  const settings = resolveMeals();
  for (const day of [THURSDAY, SATURDAY]) {
    for (const expanded of [false, true]) {
      const result = rowsForDay(day, settings, {}, expanded);
      assert.deepEqual(meals(result), ['breakfast', 'dinner']);
      assert.equal(result.canExpand, false);
    }
  }
});

const FRIDAY = '2027-01-01';
const holidays = { days: new Set([FRIDAY]), readable: true };
const shows = (mode, day, calendar = holidays, votes = {}, tapped = undefined) => {
  const settings = { breakfast: mode, lunch: 'hide', dinner: 'show' };
  const result = rowsForDay(day, settings, votes, false, tapped, calendar);
  assert.equal(result.canExpand, false);
  assert.equal(meals(result).includes('dinner'), true);
  return meals(result).includes('breakfast');
};

test('meals on weekends, calendar days or both', () => {
  const days = [THURSDAY, FRIDAY, SATURDAY];
  const shown = (mode) => days.map((day) => shows(mode, day));
  assert.deepEqual(shown('weekends'), [false, false, true]);
  assert.deepEqual(shown('calendar'), [false, true, false]);
  assert.deepEqual(shown('weekends_calendar'), [false, true, true]);
});

test('without a calendar, no day is a calendar day', () => {
  const none = { days: new Set(), readable: true };
  assert.equal(shows('calendar', FRIDAY, none), false);
  assert.equal(shows('weekends_calendar', SATURDAY, none), true);
});

test('an unreadable calendar shows the meal', () => {
  const broken = { days: new Set(), readable: false };
  assert.equal(shows('calendar', THURSDAY, broken), true);
  assert.equal(shows('weekends_calendar', THURSDAY, broken), true);
  assert.equal(shows('weekends', THURSDAY, broken), false);
});

test('any vote but no shows a meal', () => {
  const vote = (code) => ({ breakfast: { a: code } });
  assert.equal(shows('weekends', THURSDAY, holidays, vote('n')), false);
  assert.equal(shows('weekends', THURSDAY, holidays, vote('y')), true);
  assert.deepEqual(meals(rowsForDay(THURSDAY, auto, vote('n'), false)), ['dinner']);
  // Stays while someone taps through the votes
  const tapped = new Set(['breakfast']);
  assert.equal(shows('weekends', THURSDAY, holidays, vote('n'), tapped), true);
});

test('three meals without auto have no plus', () => {
  const settings = { breakfast: 'weekends', lunch: 'calendar', dinner: 'show' };
  const rows = (day) => {
    const result = rowsForDay(day, settings, {}, false, undefined, holidays);
    assert.equal(result.canExpand, false);
    return meals(result);
  };
  assert.deepEqual(rows(THURSDAY), ['dinner']);
  assert.deepEqual(rows(FRIDAY), ['lunch', 'dinner']);
  assert.deepEqual(rows(SATURDAY), ['breakfast', 'dinner']);
});

test('opening a day only shows auto meals', () => {
  const settings = { breakfast: 'auto', lunch: 'weekends', dinner: 'show' };
  assert.deepEqual(meals(rowsForDay(THURSDAY, settings, {}, true)), ['breakfast', 'dinner']);
});

test('calendars setting', () => {
  checkCalendars(undefined);
  checkCalendars(['calendar.holidays']);
  assert.throws(() => checkCalendars('calendar.holidays'), /list/);
  assert.throws(() => checkCalendars(['sensor.a']), /calendar/);
});

test('days of calendar entries', () => {
  const week = ['2026-12-31', '2027-01-01', '2027-01-02', '2027-01-03'];
  const days = (start, end) => [...eventDays([{ start, end }], week, 'Europe/Berlin')];
  // The end of an entry is not part of it
  assert.deepEqual(days('2027-01-01', '2027-01-02'), ['2027-01-01']);
  assert.deepEqual(days('2026-12-23', '2027-01-03'), week.slice(0, 3));
  assert.deepEqual(days('2027-01-01T10:00:00+01:00', '2027-01-01T11:00:00+01:00'), [
    '2027-01-01',
  ]);
  assert.deepEqual(days('2027-01-01T20:00:00+01:00', '2027-01-02T00:00:00+01:00'), [
    '2027-01-01',
  ]);
  // Another time zone: already January 2 in Berlin
  assert.deepEqual(days('2027-01-01T23:30:00+00:00', '2027-01-01T23:45:00+00:00'), [
    '2027-01-02',
  ]);
  assert.deepEqual(days('2027-01-01T10:00:00+01:00', '2027-01-01T10:00:00+01:00'), [
    '2027-01-01',
  ]);
});

test('days setting', () => {
  assert.equal(resolveDays(undefined), 7);
  assert.equal(resolveDays(null), 7);
  assert.equal(resolveDays(1), 1);
  assert.equal(resolveDays(14), 14);
  for (const wrong of [0, 15, 2.5, '3']) assert.throws(() => resolveDays(wrong), /days/);
});
