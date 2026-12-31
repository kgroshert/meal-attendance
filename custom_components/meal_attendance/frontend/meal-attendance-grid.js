/** Meal Attendance card: one row per meal, one column per person. */

import { dayLabel, languageOf, t, weekday } from './i18n.js';
import {
  CalendarDays,
  DEFAULT_DAYS,
  DEFAULT_MEALS,
  Feed,
  MAX_DAYS,
  MEALS,
  MEAL_MODES,
  UNKNOWN,
  VoteQueue,
  checkCalendars,
  checkCycle,
  columnNames,
  fitsInOneRow,
  nextVote,
  resolveCycle,
  resolveDays,
  resolveMeals,
  rowsForDay,
} from './logic.js';

const CARD_TYPE = 'meal-attendance-grid';

const MEAL_ICONS = {
  breakfast: 'mdi:coffee',
  lunch: 'mdi:food',
  dinner: 'mdi:silverware-fork-knife',
};

const STYLE = `
  ha-card { padding: 12px 8px; }
  .grid { display: grid; row-gap: 4px; }
  .name { font-weight: bold; text-align: center; font-size: 0.85em; padding: 2px 1px 8px; border-bottom: 1px solid var(--divider-color); overflow: hidden; text-overflow: ellipsis; }
  .cell { position: relative; padding: 2px 1px; display: flex; align-items: center; justify-content: center; }
  .label { font-size: 0.85em; line-height: 1.2; padding: 2px 4px; display: flex; flex-direction: column; justify-content: center; align-items: flex-start; border-bottom: 1px solid rgba(150, 150, 150, 0.1); }
  .name.divided { border-left: 1px solid var(--divider-color); }
  /* Reaches over the gap between the rows, so that the line has no breaks */
  .cell.divided::before { content: ''; position: absolute; left: 0; top: -4px; bottom: 0; width: 1px; background: var(--divider-color); pointer-events: none; }
  .weekend { background-color: rgba(150, 150, 150, 0.05); }
  .day { font-weight: bold; white-space: nowrap; }
  .meal { color: var(--secondary-text-color); }
  .extra .meal { opacity: 0.6; }
  button { font: inherit; color: inherit; border: none; background: none; padding: 0; margin: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  button.day { padding: 6px 6px 6px 4px; margin: -6px 0 -6px -4px; border-radius: 4px; }
  .sign { color: var(--secondary-text-color); font-weight: normal; padding-left: 3px; }
  .vote { --size: 24px; --mdc-icon-size: var(--size); border-radius: 50%; width: 34px; height: 34px; display: flex; align-items: center; justify-content: center; background: var(--secondary-background-color); color: var(--disabled-text-color, grey); transition: background 0.2s; }
  .pair { container-type: inline-size; gap: 1px; padding: 2px 4px; }
  .pair .vote { flex: 0 1 34px; min-width: 0; height: auto; aspect-ratio: 1; --size: min(24px, 36cqw); }
  /* The icon of the meal in a thin ring, as big as the circle of a vote */
  .vote.empty ha-icon { box-sizing: border-box; display: flex; align-items: center; justify-content: center; width: calc(var(--size) * 0.83); height: calc(var(--size) * 0.83); border: calc(var(--size) * 0.067) solid; border-radius: 50%; --mdc-icon-size: calc(var(--size) * 0.48); }
  .pair .gap { flex: 0 1 34px; min-width: 0; aspect-ratio: 1; }
  .vote:active { background: var(--primary-color); }
  .vote:disabled { opacity: 0.5; cursor: not-allowed; background: var(--secondary-background-color); }
  .message { color: var(--secondary-text-color); padding: 8px 4px 0; }
`;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

class MealAttendanceGrid extends HTMLElement {
  constructor() {
    super();
    this._data = undefined; // Last data from the integration
    this._available = undefined; // Unknown until the first answer
    this._open = new Set(); // Days opened on this device
    this._tapped = new Map(); // Day -> meals tapped on this device
    this._votes = new Map(); // Cell key -> button
    this._queue = new VoteQueue(
      (key, vote) => this._send(key, vote),
      () => this._update(),
      // Home Assistant has already shown the message
      () => {},
    );
    this._calendar = new CalendarDays(() => this._update());
    const root = this.attachShadow({ mode: 'open' });
    this._card = document.createElement('ha-card');
    root.append(element('style', '', STYLE), this._card);
  }

  static getStubConfig() {
    return { meals: { ...DEFAULT_MEALS } };
  }

  static getConfigForm() {
    const language = document.querySelector('home-assistant')?.hass?.language;
    const options = MEAL_MODES.map((value) => ({ value, label: t(language, value) }));
    return {
      schema: [
        {
          name: 'meals',
          type: 'expandable',
          expanded: true,
          schema: MEALS.map((meal) => ({
            name: meal,
            required: true,
            selector: { select: { mode: 'dropdown', options } },
          })),
        },
        {
          name: 'calendars',
          selector: { entity: { multiple: true, filter: { domain: 'calendar' } } },
        },
        {
          name: 'days',
          selector: { number: { min: 1, max: MAX_DAYS, step: 1, mode: 'box' } },
        },
        { name: 'cycle', selector: { text: {} } },
      ],
      assertConfig: (config) => {
        resolveMeals(config.meals);
        checkCalendars(config.calendars);
        resolveDays(config.days);
        checkCycle(config.cycle);
      },
      computeLabel: (schema) => t(language, schema.name),
      computeHelper: (schema) =>
        ['calendars', 'days', 'cycle'].includes(schema.name)
          ? t(language, `${schema.name}_help`)
          : undefined,
    };
  }

  setConfig(config) {
    this._meals = resolveMeals(config.meals);
    checkCalendars(config.calendars);
    checkCycle(config.cycle);
    this._calendars = config.calendars ?? [];
    this._days = resolveDays(config.days);
    this._cycle = config.cycle;
    this._update();
  }

  set hass(hass) {
    const before = this._hass;
    this._hass = hass;
    if (before?.connection !== hass.connection) this._connect();
    if (before?.language !== hass.language) this._update();
  }

  connectedCallback() {
    this._connect();
  }

  disconnectedCallback() {
    this._feed?.stop();
    this._feed = undefined;
    this._calendar.stop();
    this._tapped.clear();
  }

  getCardSize() {
    return (this._days ?? DEFAULT_DAYS) + 3;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _connect() {
    if (!this._hass || !this.isConnected) return;
    this._feed?.stop();
    this._feed = new Feed(this._hass.connection, (data) => {
      this._available = data !== null;
      if (data) {
        this._data = data;
        for (const day of this._open) if (!data.dates.includes(day)) this._open.delete(day);
      }
      this._update();
    });
    this._feed.start();
  }

  /** Return a day's votes, including those still being sent. */
  _dayVotes(date) {
    const votes = {};
    for (const meal of MEALS) {
      votes[meal] = {};
      for (const { id } of this._data.people) {
        const saved = this._data.votes[date]?.[meal]?.[id] ?? UNKNOWN;
        votes[meal][id] = this._queue.shown(`${date}|${meal}|${id}`, saved);
      }
    }
    return votes;
  }

  _send(key, vote) {
    const [date, meal, person] = key.split('|');
    return this._hass.callService('meal_attendance', 'set_vote', {
      date,
      meal,
      person,
      vote,
    });
  }

  _tap(date, meal, person) {
    const current = this._dayVotes(date)[meal][person];
    const codes = this._data.vote_types.map((type) => type.code);
    const cycle = resolveCycle(this._cycle, this._data.default_cycles[meal], codes);
    if (!this._tapped.has(date)) this._tapped.set(date, new Set());
    this._tapped.get(date).add(meal);
    this._queue.set(`${date}|${meal}|${person}`, nextVote(current, cycle));
  }

  /** Redraw what changed. Buttons stay in place so that no tap is lost. */
  _update() {
    if (!this._hass || !this._meals || this._available === undefined) return;
    const { language } = this._hass;

    if (this._data) {
      const dates = this._data.dates.slice(0, this._days);
      if (this.isConnected) this._followCalendars(dates);
      const calendar = this._calendar.result;
      const days = dates.map((date) => {
        const votes = this._dayVotes(date);
        const open = this._open.has(date);
        return { date, votes, open, ...rowsForDay(date, this._meals, votes, open, this._tapped.get(date), calendar) };
      });
      const layout = JSON.stringify([
        languageOf(language),
        this._meals,
        this._data.people,
        days.map(({ date, rows, open, canExpand }) => [date, rows, open, canExpand]),
      ]);
      if (layout !== this._layout) {
        this._layout = layout;
        this._build(days);
      }
      this._fill(days);
    }

    let message;
    if (!this._available) message = t(language, 'unavailable');
    else if (!this._data.people.length) message = t(language, 'no_people');
    if (message !== this._message?.textContent) {
      this._message?.remove();
      this._message = undefined;
      if (message) {
        this._message = element('div', 'message', message);
        this._message.setAttribute('role', 'status');
        this._card.append(this._message);
      }
    }
  }

  /** Read the chosen calendars, but only if a meal depends on them. */
  _followCalendars(dates) {
    const needed = MEALS.some((meal) =>
      ['calendar', 'weekends_calendar'].includes(this._meals[meal]),
    );
    this._calendar.follow(
      this._hass.connection,
      needed ? this._calendars : [],
      dates,
      this._hass.config.time_zone,
    );
  }

  /** Create all rows. Names are set as text, never as HTML. */
  _build(days) {
    const { people } = this._data;
    const { language } = this._hass;
    const focused = this.shadowRoot.activeElement?.dataset.key;
    const grid = element('div', 'grid');
    grid.style.gridTemplateColumns = `minmax(70px, auto) repeat(${people.length}, minmax(0, 1fr))`;
    this._votes.clear();

    if (people.length) {
      grid.append(element('div', 'name'));
      columnNames(people).forEach((name, index) => {
        const header = element('div', `name${index ? ' divided' : ''}`, name);
        header.title = people[index].name;
        grid.append(header);
      });
      for (const day of days) this._buildDay(grid, day, people, language);
    }

    this._grid?.remove();
    this._grid = grid;
    this._card.prepend(grid);
    if (focused) {
      [...grid.querySelectorAll('button')]
        .find((button) => button.dataset.key === focused)
        ?.focus();
    }
  }

  _buildDay(grid, { date, rows, open, canExpand }, people, language) {
    const dayNumber = new Date(`${date}T00:00:00Z`).getUTCDay();
    const weekend = dayNumber === 0 || dayNumber === 6 ? ' weekend' : '';
    const visible = rows.map(({ meal }) => meal);
    let shown = rows.map(({ meal, extra }) => ({ meals: [meal], extra }));
    if (fitsInOneRow(this._meals)) {
      // Both keep their place, also on days when one of them isn't shown
      shown = [{ meals: MEALS.filter((meal) => this._meals[meal] !== 'hide') }];
    } else if (!rows.length) {
      shown = [{ meals: [] }]; // The day still needs its date
    }

    shown.forEach(({ meals, extra }, index) => {
      const pair = meals.length > 1;
      const label = element('div', `label${weekend}${extra ? ' extra' : ''}`);
      if (index === 0) label.append(this._buildDate(date, open, canExpand, language));
      if (!pair && meals.length) label.append(element('span', 'meal', t(language, meals[0])));
      grid.append(label);

      people.forEach((person, column) => {
        const divided = column ? ' divided' : '';
        const cell = element('div', `cell${weekend}${pair ? ' pair' : ''}${divided}`);
        for (const meal of meals) {
          if (!visible.includes(meal)) {
            cell.append(element('span', 'gap'));
            continue;
          }
          const button = element('button', 'vote');
          button.type = 'button';
          button.dataset.key = `${date}|${meal}|${person.id}`;
          button.append(document.createElement('ha-icon'));
          button.addEventListener('click', () => this._tap(date, meal, person.id));
          this._votes.set(button.dataset.key, button);
          cell.append(button);
        }
        grid.append(cell);
      });
    });
  }

  _buildDate(date, open, canExpand, language) {
    const label = dayLabel(language, date);
    if (!canExpand) return element('span', 'day', label);
    const button = element('button', 'day', label);
    button.type = 'button';
    button.dataset.key = date;
    button.setAttribute('aria-expanded', String(open));
    button.setAttribute(
      'aria-label',
      t(language, open ? 'less' : 'more', { day: weekday(language, date) }),
    );
    button.append(element('span', 'sign', open ? '−' : '+'));
    button.addEventListener('click', () => {
      if (this._open.delete(date)) this._tapped.delete(date);
      else this._open.add(date);
      this._update();
    });
    return button;
  }

  /** Show the votes on the existing buttons. */
  _fill(days) {
    const { language } = this._hass;
    const types = new Map(this._data.vote_types.map((type) => [type.code, type]));
    for (const { date, rows, votes } of days) {
      for (const { meal } of rows) {
        for (const person of this._data.people) {
          const button = this._votes.get(`${date}|${meal}|${person.id}`);
          const type = types.get(votes[meal][person.id]);
          button.classList.toggle('empty', !type);
          button.disabled = !this._available || !person.editable;
          button.style.color = type?.color ?? '';
          button.firstChild.setAttribute('icon', type?.icon ?? MEAL_ICONS[meal]);
          button.setAttribute(
            'aria-label',
            t(language, 'cell', {
              person: person.name,
              meal: t(language, meal),
              day: weekday(language, date),
              vote: type ? type.labels[languageOf(language)] : t(language, 'unknown'),
            }),
          );
        }
      }
    }
  }
}

if (!customElements.get(CARD_TYPE)) {
  customElements.define(CARD_TYPE, MealAttendanceGrid);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD_TYPE,
    name: 'Meal Attendance',
    description: 'Everyone votes whether they join breakfast, lunch and dinner.',
    preview: true,
    documentationURL: 'https://github.com/kgroshert/meal-attendance',
  });
}
