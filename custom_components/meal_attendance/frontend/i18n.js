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
    unavailable: "Meal Attendance isn't available right now. Reconnecting…",
    no_people: 'No people found. Add them in Home Assistant under Settings > People.',
    failed: 'Your vote could not be saved.',
    meals: 'Which meals to show',
    cycle: 'Order of votes when tapping',
    cycle_help:
      'For example "yn" for only yes and no. y = yes, p = plus one, d = early/late, n = no, m = maybe. Leave empty for the default.',
    show: 'Always',
    auto: 'On weekends and when someone has voted',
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
    unavailable: 'Essensplaner gerade nicht verfügbar. Verbinde neu…',
    no_people:
      'Keine Personen gefunden. Lege sie in Home Assistant unter Einstellungen > Personen an.',
    failed: 'Dein Eintrag konnte nicht gespeichert werden.',
    meals: 'Welche Mahlzeiten gezeigt werden',
    cycle: 'Reihenfolge der Antworten beim Tippen',
    cycle_help:
      'Zum Beispiel "yn" nur für Ja und Nein. y = Ja, p = Ja, +1, d = Früher/später, n = Nein, m = Vielleicht. Leer lassen für den Standard.',
    show: 'Immer',
    auto: 'Am Wochenende und wenn jemand abgestimmt hat',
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
