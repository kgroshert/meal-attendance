import assert from 'node:assert/strict';
import { test } from 'node:test';

import { CalendarDays, Feed } from '../../custom_components/meal_attendance/frontend/logic.js';

const settle = () => new Promise((resolve) => setImmediate(resolve));

/** Behaves like Home Assistant's connection, answered by hand. */
class FakeConnection {
  subscriptions = [];
  listeners = {};

  subscribeMessage(callback, message, options) {
    return new Promise((resolve, reject) => {
      const subscription = { callback, message, options, reject, active: true };
      subscription.accept = () =>
        resolve(async () => {
          subscription.active = false;
        });
      this.subscriptions.push(subscription);
    });
  }

  addEventListener(name, listener) {
    (this.listeners[name] ??= new Set()).add(listener);
  }

  removeEventListener(name, listener) {
    this.listeners[name]?.delete(listener);
  }

  fire(name) {
    for (const listener of this.listeners[name] ?? []) listener(this);
  }

  get last() {
    return this.subscriptions.at(-1);
  }
}

function createFeed(context) {
  context.mock.timers.enable({ apis: ['setTimeout'] });
  const connection = new FakeConnection();
  const received = [];
  const feed = new Feed(connection, (data) => received.push(data));
  feed.start();
  return { connection, received, feed };
}

test('passes on data', async (context) => {
  const { connection, received } = createFeed(context);
  assert.deepEqual(connection.last.message, { type: 'meal_attendance/subscribe' });
  assert.deepEqual(connection.last.options, { resubscribe: false });
  connection.last.accept();
  connection.last.callback({ today: 1 });
  await settle();
  assert.deepEqual(received, [{ today: 1 }]);
});

test('retries while the integration is missing', async (context) => {
  const { connection, received } = createFeed(context);
  for (const code of ['unknown_command', 'not_loaded']) {
    connection.last.reject({ code });
    await settle();
    assert.equal(received.at(-1), null);
    const before = connection.subscriptions.length;
    context.mock.timers.tick(4999);
    assert.equal(connection.subscriptions.length, before);
    context.mock.timers.tick(1);
    assert.equal(connection.subscriptions.length, before + 1);
  }
  connection.last.accept();
  connection.last.callback({ today: 2 });
  assert.deepEqual(received.at(-1), { today: 2 });
});

test('reconnects after a restart', async (context) => {
  const { connection, received } = createFeed(context);
  connection.last.accept();
  connection.last.callback({ today: 1 });
  await settle();
  connection.fire('disconnected');
  assert.equal(received.at(-1), null);
  connection.fire('ready');
  assert.equal(connection.subscriptions.length, 2);
  // The old one belongs to the old connection; its number may be in use again
  assert.equal(connection.subscriptions[0].active, true);
  connection.last.accept();
  connection.last.callback({ today: 2 });
  await settle();
  context.mock.timers.tick(60000);
  assert.equal(connection.subscriptions.length, 2);
  assert.deepEqual(received.at(-1), { today: 2 });
});

test('disconnecting while waiting to retry subscribes only once', async (context) => {
  const { connection } = createFeed(context);
  connection.last.reject({ code: 'not_loaded' });
  await settle();
  connection.fire('disconnected');
  context.mock.timers.tick(60000);
  assert.equal(connection.subscriptions.length, 1);
  connection.fire('ready');
  assert.equal(connection.subscriptions.length, 2);
});

test('resubscribes after unavailable', async (context) => {
  const { connection, received } = createFeed(context);
  connection.last.accept();
  await settle();
  connection.last.callback({ unavailable: true });
  await settle();
  assert.equal(received.at(-1), null);
  assert.equal(connection.subscriptions[0].active, false);
  context.mock.timers.tick(5000);
  assert.equal(connection.subscriptions.length, 2);
});

test('stop ends subscription and retries', async (context) => {
  const { connection, feed } = createFeed(context);
  connection.last.accept();
  await settle();
  feed.stop();
  await settle();
  assert.equal(connection.last.active, false);
  connection.fire('ready');
  context.mock.timers.tick(60000);
  assert.equal(connection.subscriptions.length, 1);
});

test('stop before subscribing finished', async (context) => {
  const { connection, feed, received } = createFeed(context);
  feed.stop();
  connection.last.accept();
  connection.last.callback({ today: 1 });
  await settle();
  assert.equal(connection.last.active, false);
  assert.deepEqual(received, []);
});

const WEEK = ['2026-12-31', '2027-01-01', '2027-01-02'];
const NEW_YEAR = { events: [{ start: '2027-01-01', end: '2027-01-02' }] };

function createCalendars(context, ids = ['calendar.a', 'calendar.b']) {
  context.mock.timers.enable({ apis: ['setTimeout'] });
  const connection = new FakeConnection();
  let changes = 0;
  const calendars = new CalendarDays(() => {
    changes += 1;
  });
  calendars.follow(connection, ids, WEEK, 'Europe/Berlin');
  return { connection, calendars, changes: () => changes };
}

test('calendars are combined', async (context) => {
  const { connection, calendars, changes } = createCalendars(context);
  assert.deepEqual(
    connection.subscriptions.map(({ message }) => message),
    ['calendar.a', 'calendar.b'].map((entity_id) => ({
      type: 'calendar/event/subscribe',
      entity_id,
      start: '2026-12-31T00:00:00',
      end: '2027-01-03T00:00:00',
    })),
  );
  const [a, b] = connection.subscriptions;
  a.accept();
  b.accept();
  a.callback(NEW_YEAR);
  b.callback({ events: [{ start: '2026-12-31', end: '2027-01-01' }] });
  await settle();
  assert.deepEqual([...calendars.result.days].sort(), ['2026-12-31', '2027-01-01']);
  assert.equal(calendars.result.readable, true);
  assert.equal(changes(), 2);
});

test('following the same calendars again changes nothing', (context) => {
  const { connection, calendars } = createCalendars(context);
  calendars.follow(connection, ['calendar.a', 'calendar.b'], [...WEEK], 'Europe/Berlin');
  assert.equal(connection.subscriptions.length, 2);
});

test('a new day asks for the new days', async (context) => {
  const { connection, calendars } = createCalendars(context, ['calendar.a']);
  connection.last.accept();
  connection.last.callback(NEW_YEAR);
  await settle();
  const days = ['2027-01-01', '2027-01-02', '2027-01-03'];
  calendars.follow(connection, ['calendar.a'], days, 'Europe/Berlin');
  await settle();
  assert.equal(connection.subscriptions[0].active, false);
  assert.equal(connection.last.message.start, '2027-01-01T00:00:00');
  // Until the answer is there, the known days stay
  assert.deepEqual([...calendars.result.days], ['2027-01-01']);
});

test('an unreadable calendar is tried again', async (context) => {
  const { connection, calendars } = createCalendars(context, ['calendar.a']);
  assert.equal(calendars.result.readable, true);
  connection.last.reject({ code: 'not_found' });
  await settle();
  assert.equal(calendars.result.readable, false);
  context.mock.timers.tick(60000);
  assert.equal(connection.subscriptions.length, 2);
  connection.last.accept();
  connection.last.callback({ events: null });
  await settle();
  assert.equal(calendars.result.readable, false);
  connection.last.callback(NEW_YEAR);
  assert.equal(calendars.result.readable, true);
  assert.deepEqual([...calendars.result.days], ['2027-01-01']);
});

test('calendars are read again after a restart', async (context) => {
  const { connection, calendars } = createCalendars(context, ['calendar.a']);
  connection.last.accept();
  connection.last.callback(NEW_YEAR);
  await settle();
  connection.fire('ready');
  assert.equal(connection.subscriptions.length, 2);
  // The old one belongs to the old connection
  assert.equal(connection.subscriptions[0].active, true);
  assert.deepEqual([...calendars.result.days], ['2027-01-01']);
});

test('stop ends the calendars', async (context) => {
  const { connection, calendars } = createCalendars(context, ['calendar.a']);
  connection.last.accept();
  await settle();
  calendars.stop();
  await settle();
  assert.equal(connection.last.active, false);
  connection.fire('ready');
  context.mock.timers.tick(120000);
  assert.equal(connection.subscriptions.length, 1);
});

test('no calendars need no subscription', (context) => {
  const { connection, calendars } = createCalendars(context, []);
  assert.equal(connection.subscriptions.length, 0);
  assert.deepEqual(calendars.result, { days: new Set(), readable: true });
});
