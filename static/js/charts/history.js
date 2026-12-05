// The whole review history as one strip: a column per day from the first
// review to today, quiet days left as bare baseline, the best run and the
// current quiet stretch bracketed underneath.
import { columnChart } from './columns.js';
import { dataTable } from '../ui/table.js';
import { fillDays } from '../lib/history.js';
import { daysBetween, parseDay, MONTH_SHORT } from '../lib/dates.js';
import { formatDate, formatDuration, formatNumber, plural } from '../lib/format.js';

const EDGE_CLEARANCE = 18; // days kept free of month labels next to the end labels

/**
 * Ticks for a run of consecutive days: the first and last day in full, and
 * each month start in between (with its year in January), kept clear of the
 * end labels.
 */
export function dayTicks(dates) {
  const n = dates.length;
  const ticks = [];
  if (!n) return ticks;
  ticks.push({ index: 0, label: formatDate(dates[0]), align: 'start' });
  dates.forEach((date, i) => {
    const p = parseDay(date);
    if (p && p.day === 1 && i > EDGE_CLEARANCE && i < n - EDGE_CLEARANCE) {
      ticks.push({ index: i, label: p.month === 1 ? `${MONTH_SHORT[0]} ${p.year}` : MONTH_SHORT[p.month - 1] });
    }
  });
  if (n > 1) ticks.push({ index: n - 1, label: formatDate(dates[n - 1]), align: 'end' });
  return ticks;
}

export function historyItems(history) {
  return fillDays(history.days || [], history.firstDay, history.today);
}

export function historyStrip(history, { height = 96 } = {}) {
  const days = historyItems(history);
  const n = days.length;
  const items = days.map((d) => ({
    value: d.views,
    label: formatDate(d.date),
    readout: d.views
      ? [`${plural(d.views, 'fact')} viewed`, formatDate(d.date), `${plural(d.sessions, 'session')}, ${formatDuration(d.seconds)}`]
      : ['No reviews', formatDate(d.date)],
  }));

  const ticks = dayTicks(days.map((d) => d.date));

  const spans = [];
  const s = history.streak || {};
  if (s.longest > 1 && s.longestStart && s.longestEnd && n) {
    spans.push({
      from: daysBetween(history.firstDay, s.longestStart),
      to: daysBetween(history.firstDay, s.longestEnd),
      label: `Best run, ${plural(s.longest, 'day')}`,
      kind: 'best',
    });
  }
  if (history.lastDay && n) {
    const quiet = daysBetween(history.lastDay, history.today);
    if (quiet >= 2) {
      spans.push({
        from: daysBetween(history.firstDay, history.lastDay) + 1,
        to: n - 1,
        label: `${plural(quiet, 'day')}, no reviews`,
        kind: 'quiet',
      });
    }
  }

  return columnChart(items, {
    label: `Facts viewed each day, ${formatDate(history.firstDay)} to ${formatDate(history.today)}`,
    height, dense: true, ticks, spans,
  });
}

export function historyTable(history) {
  const rows = (history.days || []).filter((d) => d.views > 0);
  return dataTable({
    caption: 'Days with reviews',
    columns: [
      { key: 'date', label: 'Date', render: (r) => formatDate(r.date), value: (r) => r.date },
      { key: 'views', label: 'Facts viewed', type: 'number', render: (r) => formatNumber(r.views) },
      { key: 'sessions', label: 'Sessions', type: 'number', render: (r) => formatNumber(r.sessions) },
      { key: 'seconds', label: 'Time spent', type: 'number', render: (r) => formatDuration(r.seconds) },
    ],
    rows: rows.slice().reverse(),
  });
}
