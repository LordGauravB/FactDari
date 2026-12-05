// Review history: the API lists only the days with activity; the page needs
// every day, runs of consecutive days, and months. All pure.
import { addDays, dayNumber, daysBetween, monthKey, monthRange } from './dates.js';

const EMPTY = { views: 0, sessions: 0, seconds: 0 };

/**
 * One entry per calendar day from `first` to `today` inclusive, zero-filled.
 * `days` is the API's sparse list of {date, views, sessions, seconds}.
 */
export function fillDays(days, first, today) {
  if (!first || !today || daysBetween(first, today) < 0) return [];
  const byDate = new Map(days.map((d) => [d.date, d]));
  const out = [];
  for (let day = first; dayNumber(day) <= dayNumber(today); day = addDays(day, 1)) {
    const hit = byDate.get(day);
    out.push({ date: day, ...EMPTY, ...(hit || {}) });
  }
  return out;
}

/**
 * Runs of consecutive active days, oldest first:
 * [{start, end, days, views}]. Input may be unsorted; days with no views
 * do not count as active.
 */
export function findRuns(days) {
  const active = days
    .filter((d) => (d.views || 0) > 0)
    .slice()
    .sort((a, b) => dayNumber(a.date) - dayNumber(b.date));
  const runs = [];
  for (const d of active) {
    const last = runs[runs.length - 1];
    if (last && daysBetween(last.end, d.date) === 1) {
      last.end = d.date;
      last.days += 1;
      last.views += d.views;
    } else {
      runs.push({ start: d.date, end: d.date, days: 1, views: d.views });
    }
  }
  return runs;
}

/**
 * The quiet stretches between runs, and after the last run up to today:
 * [{start, end, days}] where start and end are both quiet days.
 */
export function findGaps(runs, today) {
  const gaps = [];
  for (let i = 1; i < runs.length; i += 1) {
    const start = addDays(runs[i - 1].end, 1);
    const end = addDays(runs[i].start, -1);
    gaps.push({ start, end, days: daysBetween(start, end) + 1 });
  }
  const last = runs[runs.length - 1];
  if (last && today && daysBetween(last.end, today) > 0) {
    const start = addDays(last.end, 1);
    gaps.push({ start, end: today, days: daysBetween(start, today) + 1, ongoing: true });
  }
  return gaps;
}

/** Views per month from the first day's month to today's, empty months included. */
export function byMonth(days, first, today) {
  if (!first || !today) return [];
  const totals = new Map();
  for (const d of days) {
    const key = monthKey(d.date);
    totals.set(key, (totals.get(key) || 0) + (d.views || 0));
  }
  return monthRange(monthKey(first), monthKey(today)).map((month) => ({
    month,
    views: totals.get(month) || 0,
  }));
}
