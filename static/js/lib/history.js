// Review history: the API lists only the days with activity; the page needs
// every day, runs of consecutive days, months and the calendar. All pure.
import {
  addDays, dayNumber, daysBetween, daysInMonth, monthKey, monthRange, weekdayIndex,
} from './dates.js';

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

/**
 * The headline totals of a whole history: review days, the days since the
 * first review (inclusive), views, sessions, seconds, and views per review
 * day.
 */
export function historyTotals(history) {
  const days = (history?.days || []).filter((d) => (d.views || 0) > 0);
  const span = history?.firstDay && history?.today ? Math.max(0, daysBetween(history.firstDay, history.today) + 1) : 0;
  const sum = (key) => days.reduce((a, d) => a + (d[key] || 0), 0);
  const views = sum('views');
  return {
    reviewDays: days.length,
    span,
    views,
    sessions: sum('sessions'),
    seconds: sum('seconds'),
    perReviewDay: days.length ? views / days.length : 0,
  };
}

const NO_CALENDAR = { months: [], peak: 0, best: null, quietSince: null, lastReview: null, mains: [] };

/**
 * The review calendar: one page per month, from the first review's month to
 * today's, each a Monday-first grid of day slots.
 *
 * Returns {months, peak, best, quietSince, lastReview, mains}:
 *   months      [{key, year, month, lead, days, views, reviewDays, sessions, seconds}];
 *               lead is the number of blank slots before the 1st (0 = a Monday)
 *   peak        the most facts viewed in one month
 *   best        the best run {start, end, days}, when it is two days or more
 *   quietSince  the first day of the quiet stretch still going, or null
 *   lastReview  the last day with a review (the day before quietSince)
 *   mains       [[categoryId, days]]: how many days each category was the
 *               most viewed, most days first
 * Each day: {date, day, weekday, views, sessions, seconds, categories, main,
 *   inRange, reviewed, today, ongoing, best, bestDay, bestEnd}, where main is
 *   the day's most viewed category id (null on a quiet day, or a day whose
 *   facts were all deleted) and bestDay counts from 1 through the best run.
 */
export function calendarModel(history) {
  const first = history?.firstDay;
  const today = history?.today;
  if (!first || !today || !(daysBetween(first, today) >= 0)) return NO_CALENDAR;

  const byDate = new Map((history.days || []).map((d) => [d.date, d]));
  const s = history.streak || {};
  const best = s.longest >= 2 && s.longestStart && s.longestEnd
    ? { start: s.longestStart, end: s.longestEnd, days: s.longest }
    : null;
  const last = history.lastDay;
  const quietSince = last && daysBetween(last, today) > 0 ? addDays(last, 1) : null;

  const firstN = dayNumber(first);
  const todayN = dayNumber(today);
  const bestFrom = best ? dayNumber(best.start) : NaN;
  const bestTo = best ? dayNumber(best.end) : NaN;
  const quietFrom = quietSince ? dayNumber(quietSince) : NaN;
  const mainDays = new Map();

  const months = monthRange(monthKey(first), monthKey(today)).map((key) => {
    const [year, month] = key.split('-').map(Number);
    const days = [];
    const totals = { views: 0, reviewDays: 0, sessions: 0, seconds: 0 };
    for (let d = 1; d <= daysInMonth(year, month); d += 1) {
      const date = `${key}-${String(d).padStart(2, '0')}`;
      const n = dayNumber(date);
      const inRange = n >= firstN && n <= todayN;
      const hit = inRange ? byDate.get(date) : null;
      const views = hit?.views || 0;
      const categories = views > 0 && Array.isArray(hit.categories) ? hit.categories : [];
      const main = categories.length ? categories[0][0] : null;
      const inBest = n >= bestFrom && n <= bestTo;
      days.push({
        date,
        day: d,
        weekday: weekdayIndex(date),
        views,
        sessions: hit?.sessions || 0,
        seconds: hit?.seconds || 0,
        categories,
        main,
        inRange,
        reviewed: views > 0,
        today: n === todayN,
        ongoing: inRange && views === 0 && n >= quietFrom,
        best: inBest,
        bestDay: inBest ? n - bestFrom + 1 : 0,
        bestEnd: inBest && n === bestTo,
      });
      if (views > 0) {
        totals.views += views;
        totals.reviewDays += 1;
        totals.sessions += hit.sessions || 0;
        totals.seconds += hit.seconds || 0;
      }
      if (main !== null) mainDays.set(main, (mainDays.get(main) || 0) + 1);
    }
    return { key, year, month, lead: weekdayIndex(`${key}-01`), days, ...totals };
  });

  const mains = [...mainDays].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  return {
    months,
    peak: Math.max(0, ...months.map((m) => m.views)),
    best,
    quietSince,
    lastReview: last || null,
    mains,
  };
}

/**
 * The day to land on when moving through the calendar by keyboard, or null
 * when there is none that way (so the key can keep its native job).
 *   step  'day' | 'week' | 'month'
 *   dir   1 or -1
 * Stays between `first` and `today`. A month step keeps the day of the
 * month, clamped to the shorter month and to the range.
 */
export function calendarStep(date, step, dir, first, today) {
  const lo = dayNumber(first);
  const hi = dayNumber(today);
  const at = dayNumber(date);
  let target;
  if (step === 'day') target = at + dir;
  else if (step === 'week') target = at + 7 * dir;
  else if (step === 'month') {
    let [y, m] = date.split('-').map(Number);
    const d = Number(date.slice(8, 10));
    m += dir;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    const clamped = Math.min(d, daysInMonth(y, m));
    target = dayNumber(`${y}-${String(m).padStart(2, '0')}-${String(clamped).padStart(2, '0')}`);
    // A month step from the first or last month lands on the range's edge
    // rather than nowhere, unless already there.
    if (target < lo) target = at === lo ? NaN : lo;
    else if (target > hi) target = at === hi ? NaN : hi;
  } else return null;
  if (!Number.isFinite(target) || target < lo || target > hi) return null;
  return addDays(date, target - at);
}
