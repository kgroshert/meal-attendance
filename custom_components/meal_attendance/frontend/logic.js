/** Everything the card decides, without any display. */

export const UNKNOWN = 'unknown';
const NO = 'n';
export const MAX_DAYS = 14; // As many as the integration sends
export const DEFAULT_DAYS = 7;
export const MEALS = ['breakfast', 'lunch', 'dinner'];
export const MEAL_MODES = [
  'show',
  'weekends',
  'calendar',
  'weekends_calendar',
  'auto',
  'hide',
];
export const DEFAULT_MEALS = { breakfast: 'auto', lunch: 'hide', dinner: 'show' };

/** Check the meal settings and fill in the defaults. */
export function resolveMeals(meals) {
  for (const [meal, mode] of Object.entries(meals ?? {})) {
    if (!MEALS.includes(meal)) {
      throw new Error(`Unknown meal "${meal}". Use ${MEALS.join(', ')}.`);
    }
    if (!MEAL_MODES.includes(mode)) {
      throw new Error(`"${meal}" must be ${MEAL_MODES.join(', ')}.`);
    }
  }
  const resolved = { ...DEFAULT_MEALS, ...meals };
  if (MEALS.every((meal) => resolved[meal] === 'hide')) {
    throw new Error('At least one meal must not be hidden.');
  }
  return resolved;
}

function isWeekend(date) {
  return [0, 6].includes(new Date(`${date}T00:00:00Z`).getUTCDay());
}

/**
 * Return if the card's meals share one row, with two votes per person.
 *
 * Not if both are set to always have their own row. There are never more than two
 * meals in a row, as three votes are too small to tap on a phone.
 */
export function fitsInOneRow(settings) {
  const modes = MEALS.map((meal) => settings[meal]).filter((mode) => mode !== 'hide');
  return modes.length === 2 && modes.some((mode) => mode !== 'show');
}

const NO_CALENDAR = { days: new Set(), readable: true };

/** Return if a meal is shown on a day because of its setting alone. */
function isMealDay(mode, date, calendar, oneRow) {
  // Better a meal too many than one that nobody sees
  const onCalendar = calendar.days.has(date) || !calendar.readable;
  switch (mode) {
    case 'show':
      return true;
    case 'auto': // In one row it needs no extra space
      return oneRow || isWeekend(date);
    case 'weekends':
      return isWeekend(date);
    case 'calendar':
      return onCalendar;
    case 'weekends_calendar':
      return isWeekend(date) || onCalendar;
    default:
      return false;
  }
}

/**
 * Decide which meals of a day are shown.
 *
 * `extra` marks rows that are only visible because the day is open.
 * `canExpand` says if the day needs a button to open or close it. Only "auto" has it.
 * `tapped` are meals tapped on this device. They keep their row when their only
 * vote is cleared, or the next tap would hit the meal that moves into its place.
 * `calendar` is the result of `CalendarDays`.
 */
export function rowsForDay(
  date,
  settings,
  dayVotes,
  expanded,
  tapped = new Set(),
  calendar = NO_CALENDAR,
) {
  const oneRow = fitsInOneRow(settings);
  const rows = [];
  let canExpand = false;
  for (const meal of MEALS) {
    const mode = settings[meal];
    if (mode === 'hide') continue;
    // "No" is also filled in automatically, so it doesn't make a meal appear
    const wanted = Object.values(dayVotes[meal] ?? {}).some(
      (vote) => vote !== UNKNOWN && vote !== NO,
    );
    const keep = tapped.has(meal) && !(expanded && mode === 'auto');
    if (isMealDay(mode, date, calendar, oneRow) || wanted || keep) {
      rows.push({ meal, extra: false });
      continue;
    }
    if (mode !== 'auto') continue;
    canExpand = true;
    if (expanded) rows.push({ meal, extra: true });
  }
  return { rows, canExpand };
}

/** Return how many days to show. */
export function resolveDays(days) {
  if (days === undefined || days === null) return DEFAULT_DAYS;
  if (!Number.isInteger(days) || days < 1 || days > MAX_DAYS) {
    throw new Error(`"days" must be a whole number from 1 to ${MAX_DAYS}.`);
  }
  return days;
}

/** Refuse a calendars setting that can't work. */
export function checkCalendars(calendars) {
  if (calendars === undefined || calendars === null) return;
  if (!Array.isArray(calendars)) throw new Error('"calendars" must be a list.');
  for (const id of calendars) {
    if (!/^calendar\./.test(id)) throw new Error(`"${id}" is not a calendar.`);
  }
}

/** Return the dates on which a calendar has an entry. */
export function eventDays(events, dates, timeZone) {
  const format = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  const days = new Set();
  for (const { start, end } of events) {
    let has;
    if (start.includes('T')) {
      // The end is not part of the entry, unless it has no length
      const last = Math.max(Date.parse(start), Date.parse(end) - 1);
      const from = format.format(new Date(start));
      const to = format.format(new Date(last));
      has = (date) => date >= from && date <= to;
    } else {
      has = (date) => date >= start && date < end;
    }
    for (const date of dates) if (has(date)) days.add(date);
  }
  return days;
}

/** Refuse a cycle setting that can't work. */
export function checkCycle(cycle) {
  if (cycle === undefined || cycle === null) return;
  if (typeof cycle !== 'string') throw new Error('"cycle" must be text like "ynm".');
  if (new Set(cycle).size !== cycle.length) {
    throw new Error('"cycle" may contain each vote only once.');
  }
}

/** Return the order of votes: the setting without unknown votes, or the default. */
export function resolveCycle(cycle, defaultCycle, codes) {
  return [...(cycle ?? '')].filter((code) => codes.includes(code)).join('') || defaultCycle;
}

/** Return the vote that follows when tapping. After the last one it is cleared. */
export function nextVote(current, cycle) {
  if (current === UNKNOWN) return cycle[0];
  const index = cycle.indexOf(current);
  return index === -1 ? UNKNOWN : (cycle[index + 1] ?? UNKNOWN);
}

/** Return first names, or full names where first names are the same. */
export function columnNames(people) {
  const first = people.map((person) => person.name.trim().split(/\s+/)[0]);
  return first.map((name, index) =>
    first.filter((other) => other === name).length > 1 ? people[index].name : name,
  );
}

/**
 * Show votes at once and send them one after the other.
 *
 * While a cell is being sent, only its latest vote is kept to be sent next.
 */
export class VoteQueue {
  constructor(send, onChange, onError) {
    this._send = send;
    this._onChange = onChange;
    this._onError = onError;
    this._waiting = new Map();
  }

  /** Return the vote to show for a cell. */
  shown(key, serverVote) {
    return this._waiting.get(key) ?? serverVote;
  }

  /** Change a vote. */
  set(key, vote) {
    const sending = this._waiting.has(key);
    this._waiting.set(key, vote);
    this._onChange();
    if (!sending) this._run(key);
  }

  async _run(key) {
    let sent;
    try {
      while (sent !== this._waiting.get(key)) {
        sent = this._waiting.get(key);
        await this._send(key, sent);
      }
    } catch (error) {
      this._onError(error);
    }
    this._waiting.delete(key);
    this._onChange();
  }
}

/**
 * Keep the card connected to the integration.
 *
 * Home Assistant's own resubscribing gives up if the integration isn't loaded
 * yet when the connection is back, so this class does it.
 */
export class Feed {
  constructor(connection, onData, retryMs = 5000) {
    this._connection = connection;
    this._onData = onData;
    this._retryMs = retryMs;
    this._attempt = 0; // Answers to earlier attempts are ignored
  }

  start() {
    this._connection.addEventListener('ready', this._subscribe);
    this._connection.addEventListener('disconnected', this._handleDisconnect);
    this._subscribe();
  }

  stop() {
    this._connection.removeEventListener('ready', this._subscribe);
    this._connection.removeEventListener('disconnected', this._handleDisconnect);
    const unsubscribe = this._unsubscribe;
    this._reset();
    unsubscribe?.().catch(() => {});
  }

  /** Forget the current attempt and return the number of the next one. */
  _reset() {
    clearTimeout(this._timer);
    this._unsubscribe = undefined;
    this._attempt += 1;
    return this._attempt;
  }

  // After a reconnect the old subscription no longer exists, and its number may
  // already belong to another one. So it must not be unsubscribed.
  _subscribe = async () => {
    const attempt = this._reset();
    let unsubscribe;
    try {
      unsubscribe = await this._connection.subscribeMessage(
        (data) => {
          if (attempt !== this._attempt) return;
          if (data.unavailable) this._retry();
          else this._onData(data);
        },
        { type: 'meal_attendance/subscribe' },
        { resubscribe: false },
      );
    } catch {
      if (attempt === this._attempt) this._retry();
      return;
    }
    if (attempt === this._attempt) this._unsubscribe = unsubscribe;
    else unsubscribe().catch(() => {});
  };

  _retry() {
    const unsubscribe = this._unsubscribe;
    this._reset();
    unsubscribe?.().catch(() => {});
    this._onData(null);
    this._timer = setTimeout(this._subscribe, this._retryMs);
  }

  _handleDisconnect = () => {
    this._reset();
    this._onData(null);
  };
}

/**
 * Know on which of the shown days any of the chosen calendars has an entry.
 *
 * Days that are already known stay until there is a new answer.
 */
export class CalendarDays {
  constructor(onChange, retryMs = 60000) {
    this._onChange = onChange;
    this._retryMs = retryMs;
    this._events = new Map(); // Calendar -> entries, or null if it can't be read
    this._ids = [];
    this._dates = [];
    this._attempt = 0; // Answers to earlier attempts are ignored
    this._timers = new Map();
    this._unsubscribes = new Map();
  }

  /** Return the days, and if all calendars can be read. */
  get result() {
    const known = [...this._events.values()];
    return {
      days: eventDays(known.flatMap((events) => events ?? []), this._dates, this._timeZone),
      readable: !known.includes(null),
    };
  }

  /** Read these calendars for these dates. Does nothing if it already does. */
  follow(connection, ids, dates, timeZone) {
    const key = JSON.stringify([ids, dates, timeZone]);
    if (connection === this._connection && key === this._key) return;
    this.stop();
    this._key = key;
    this._connection = connection;
    this._ids = ids;
    this._dates = dates;
    this._timeZone = timeZone;
    for (const id of this._events.keys()) if (!ids.includes(id)) this._events.delete(id);
    if (!ids.length) return;
    connection.addEventListener('ready', this._handleReady);
    this._subscribeAll();
  }

  stop() {
    this._connection?.removeEventListener('ready', this._handleReady);
    this._connection = undefined;
    for (const unsubscribe of this._unsubscribes.values()) unsubscribe().catch(() => {});
    this._reset();
  }

  _reset() {
    for (const timer of this._timers.values()) clearTimeout(timer);
    this._timers.clear();
    this._unsubscribes.clear();
    this._attempt += 1;
  }

  // As in Feed, the subscriptions of the old connection must not be unsubscribed
  _handleReady = () => {
    this._reset();
    this._subscribeAll();
  };

  _subscribeAll() {
    for (const id of this._ids) this._subscribe(id);
  }

  async _subscribe(id) {
    const attempt = this._attempt;
    const after = new Date(`${this._dates.at(-1)}T00:00:00Z`);
    after.setUTCDate(after.getUTCDate() + 1);
    let unsubscribe;
    try {
      unsubscribe = await this._connection.subscribeMessage(
        ({ events }) => {
          if (attempt === this._attempt) this._set(id, events);
        },
        {
          type: 'calendar/event/subscribe',
          entity_id: id,
          start: `${this._dates[0]}T00:00:00`,
          end: `${after.toISOString().slice(0, 10)}T00:00:00`,
        },
        { resubscribe: false },
      );
    } catch {
      if (attempt !== this._attempt) return;
      this._timers.set(id, setTimeout(() => this._subscribe(id), this._retryMs));
      this._set(id, null);
      return;
    }
    if (attempt === this._attempt) this._unsubscribes.set(id, unsubscribe);
    else unsubscribe().catch(() => {});
  }

  _set(id, events) {
    this._events.set(id, events);
    this._onChange();
  }
}
