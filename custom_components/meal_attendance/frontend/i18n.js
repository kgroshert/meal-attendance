/** Texts and dates in English and German. */

export const TEXTS = {
  en: {
    breakfast: 'Breakfast',
    lunch: 'Lunch',
    dinner: 'Dinner',
    cell: '{person}, {meal}, {day}: {vote}',
    unknown: 'No answer',
    more: '{day}: show more meals',
    less: '{day}: show fewer meals',
    split: '{day}: show each meal in its own row',
    join: '{day}: show both meals in one row',
    unavailable: "Meal Attendance isn't available right now. Reconnecting…",
    no_people: 'No people found. Add them in Home Assistant under Settings > People.',
    meals: 'Which meals to show',
    cycle: 'Order of votes when tapping',
    cycle_help:
      'For example "yn" for only yes and no. y = yes, n = no, m = maybe, p = plus one, l = eat later, e = eat early, h = in a hurry. Leave empty for the default.',
    show: 'Always',
    auto: 'Automatic (saves space)',
    hide: 'Never',
  },
  de: {
    breakfast: 'Frühstück',
    lunch: 'Mittagessen',
    dinner: 'Abendessen',
    cell: '{person}, {meal}, {day}: {vote}',
    unknown: 'Keine Antwort',
    more: '{day}: weitere Mahlzeiten zeigen',
    less: '{day}: weniger Mahlzeiten zeigen',
    split: '{day}: jede Mahlzeit in einer eigenen Zeile zeigen',
    join: '{day}: beide Mahlzeiten in einer Zeile zeigen',
    unavailable: 'Essensplaner gerade nicht verfügbar. Verbinde neu…',
    no_people:
      'Keine Personen gefunden. Lege sie in Home Assistant unter Einstellungen > Personen an.',
    meals: 'Welche Mahlzeiten gezeigt werden',
    cycle: 'Reihenfolge der Antworten beim Tippen',
    cycle_help:
      'Zum Beispiel "yn" nur für Ja und Nein. y = Ja, n = Nein, m = Vielleicht, p = Plus eins, l = Esse später, e = Esse früher, h = In Eile. Leer lassen für den Standard.',
    show: 'Immer',
    auto: 'Automatisch (platzsparend)',
    hide: 'Nie',
  },
};

/** Return the supported language closest to the user's. */
export function languageOf(language) {
  return /^de\b/i.test(language ?? '') ? 'de' : 'en';
}

/** Return a text, with {placeholders} filled in. */
export function t(language, key, values = {}) {
  return TEXTS[languageOf(language)][key].replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

/** Return the weekday of a date like "2026-12-24". */
export function weekday(language, date, length = 'long') {
  return new Intl.DateTimeFormat(languageOf(language), {
    weekday: length,
    timeZone: 'UTC',
  }).format(new Date(`${date}T00:00:00Z`));
}

/** Return a short label like "Thu 24.12." */
export function dayLabel(language, date) {
  const [, month, day] = date.split('-').map(Number);
  return `${weekday(language, date, 'short')} ${day}.${month}.`;
}
