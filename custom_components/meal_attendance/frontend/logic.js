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
 * Decide which meals of a day get a row.
 *
 * `extra` marks rows that are only visible because the day is open.
 * `canExpand` says if the day needs a button to open or close it.
 */
export function rowsForDay(date, settings, dayVotes, expanded) {
  const rows = [];
  let canExpand = false;
  for (const meal of MEALS) {
    if (settings[meal] === 'hide') continue;
    const voted = Object.values(dayVotes[meal] ?? {}).some((vote) => vote !== UNKNOWN);
    if (settings[meal] === 'show' || isWeekend(date) || voted) {
      rows.push({ meal, extra: false });
      continue;
    }
    canExpand = true;
    if (expanded) rows.push({ meal, extra: true });
  }
  return { rows, canExpand };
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
