/** Everything the card decides, without any display. */

export const UNKNOWN = 'unknown';
export const MEALS = ['breakfast', 'lunch', 'dinner'];
export const MEAL_MODES = ['show', 'auto', 'hide'];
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
 * Return if a day's meals can share one row, with two votes per person.
 *
 * Only for days that would otherwise hide a meal behind the plus. There are never
 * more than two meals in a row, as three votes are too small to tap on a phone.
 */
export function fitsInOneRow(date, settings) {
  const modes = MEALS.map((meal) => settings[meal]).filter((mode) => mode !== 'hide');
  return modes.length === 2 && modes.includes('auto') && !isWeekend(date);
}

/**
 * Decide which meals of a day are shown.
 *
 * `extra` marks rows that are only visible because the day is open.
 * `canExpand` says if the day needs a button to open or close it.
 * `tapped` are meals tapped on this device. They keep their row when their only
 * vote is cleared, or the next tap would hit the meal that moves into its place.
 */
export function rowsForDay(date, settings, dayVotes, expanded, tapped = new Set()) {
  if (fitsInOneRow(date, settings)) {
    const meals = MEALS.filter((meal) => settings[meal] !== 'hide');
    return { rows: meals.map((meal) => ({ meal, extra: false })), canExpand: true };
  }
  const rows = [];
  let canExpand = false;
  for (const meal of MEALS) {
    if (settings[meal] === 'hide') continue;
    const voted = Object.values(dayVotes[meal] ?? {}).some((vote) => vote !== UNKNOWN);
    if (settings[meal] === 'show' || isWeekend(date) || voted) {
      rows.push({ meal, extra: false });
      continue;
    }
    if (!expanded && tapped.has(meal)) {
      rows.push({ meal, extra: false });
      continue;
    }
    canExpand = true;
    if (expanded) rows.push({ meal, extra: true });
  }
  return { rows, canExpand };
}

/** Refuse a cycle setting that can't work. */
export function checkCycle(cycle) {
  if (cycle === undefined || cycle === null) return;
  if (typeof cycle !== 'string') throw new Error('"cycle" must be text like "ypnm".');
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
