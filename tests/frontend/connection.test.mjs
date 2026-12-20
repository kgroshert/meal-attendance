import assert from 'node:assert/strict';
import { test } from 'node:test';

import { Feed } from '../../custom_components/meal_attendance/frontend/logic.js';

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
