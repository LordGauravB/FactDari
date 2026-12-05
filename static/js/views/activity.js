// Activity: am I keeping up? Runs and gaps, months, the weekly rhythm,
// sessions and reading time.
import { h } from '../dom.js';
import { section, needs, withTable, limited, statusText, fig, pageTitle } from '../ui/sections.js';
import { dataTable } from '../ui/table.js';
import { columnChart } from '../charts/columns.js';
import { barList } from '../charts/bars.js';
import { heatmap, heatmapTable } from '../charts/heatmap.js';
import { historyStrip } from '../charts/history.js';
import { byMonth, findGaps, findRuns } from '../lib/history.js';
import { binValues, busiest, matrixTotals } from '../lib/collection.js';
import { daysBetween, monthLabel, MONTH_SHORT } from '../lib/dates.js';
import {
  daysAgo, formatDate, formatDateTime, formatDuration, formatHour, formatNumber, formatPercent, plural,
} from '../lib/format.js';

const HISTORY = '/api/history';
const PROGRESS = '/api/progress';
const SESSIONS = '/api/explore/sessions';
const TIMING = '/api/explore/timing';

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const SESSION_EDGES = [0, 120, 300, 480, 600, 720, 900, 1200];

export default {
  title: 'Activity',
  endpoints: () => [HISTORY, PROGRESS, SESSIONS, TIMING],
  render(results, ctx) {
    return h('div', { class: 'view-activity' },
      pageTitle('Activity', { symbol: 'Ra', number: 88, tone: 'mark' }),
      needs(results, [HISTORY], ctx.retry, (history) => {
        if (!history.firstDay) {
          return h('p', { class: 'state-message', text: 'No reviews yet. Your runs, months and habits appear here after your first session in the widget.' });
        }
        return [headline(history), monthSection(history), runsSection(history)];
      }),
      needs(results, [PROGRESS], ctx.retry, rhythmSection),
      needs(results, [SESSIONS], ctx.retry, sessionsSection),
      needs(results, [TIMING], ctx.retry, readingSection));
  },
};

// ---- Headline figures -------------------------------------------------------

function headline(history) {
  const s = history.streak || {};
  const active = (history.days || []).filter((d) => d.views > 0).length;
  const span = daysBetween(history.firstDay, history.today) + 1;
  const run = s.current
    ? [' You are on day ', fig(formatNumber(s.current)), ' of a run.']
    : [' Your current run starts again with your next review.'];
  const best = s.longestStart
    ? [' Your best run is ', fig(plural(s.longest, 'day')), `, ${formatDate(s.longestStart)} to ${formatDate(s.longestEnd)}.`]
    : [];
  return statusText(
    'Last review ', fig(formatDate(history.lastDay)), `, ${daysAgo(history.lastDay, history.today)}.`,
    ...run, ...best,
    ' You have reviewed on ', fig(formatNumber(active)), ` of the ${formatNumber(span)} days since ${formatDate(history.firstDay)}.`);
}

// ---- Month by month ---------------------------------------------------------

function monthSection(history) {
  const months = byMonth(history.days || [], history.firstDay, history.today);
  const items = months.map((m) => ({
    value: m.views,
    label: monthLabel(m.month),
    readout: m.views ? [`${plural(m.views, 'fact')} viewed`, monthLabel(m.month)] : ['No reviews', monthLabel(m.month)],
  }));
  const ticks = months.map((m, i) => {
    const month = Number(m.month.slice(5, 7));
    const label = i === 0 || month === 1 ? monthLabel(m.month) : MONTH_SHORT[month - 1];
    return { index: i, label, align: 'center' };
  });
  const chart = columnChart(items, {
    label: 'Facts viewed each month', height: 150, labels: true, ticks,
  });
  const peak = months.reduce((a, b) => (b.views > a.views ? b : a), months[0]);
  const quiet = months.filter((m) => !m.views).length;
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Facts viewed each month',
    columns: [
      { key: 'month', label: 'Month', render: (m) => monthLabel(m.month) },
      { key: 'views', label: 'Facts viewed', type: 'number', render: (m) => formatNumber(m.views) },
    ],
    rows: months,
  }));
  return section({
    title: 'Month by month',
    summary: peak?.views
      ? `Busiest month: ${monthLabel(peak.month)}, with ${plural(peak.views, 'fact')} viewed.${quiet ? ` ${plural(quiet, 'month')} with no reviews.` : ''}`
      : null,
    actions: button,
  }, chart, table);
}

// ---- Runs and gaps ----------------------------------------------------------

function runsSection(history) {
  const runs = findRuns(history.days || []);
  const gaps = findGaps(runs, history.today);
  const rows = [
    ...runs.map((r) => ({ kind: 'Run', ...r })),
    ...gaps.map((g) => ({ kind: g.ongoing ? 'Quiet, ongoing' : 'Quiet', views: 0, ...g })),
  ].sort((a, b) => (a.start < b.start ? 1 : -1));
  const longestGap = gaps.reduce((a, b) => (!a || b.days > a.days ? b : a), null);
  const chart = historyStrip(history, { height: 140 });
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Runs and quiet gaps, newest first',
    columns: [
      { key: 'kind', label: 'Stretch' },
      { key: 'start', label: 'From', render: (r) => formatDate(r.start) },
      { key: 'end', label: 'To', render: (r) => formatDate(r.end) },
      { key: 'days', label: 'Days', type: 'number', render: (r) => formatNumber(r.days) },
      { key: 'views', label: 'Facts viewed', type: 'number', render: (r) => (r.kind === 'Run' ? formatNumber(r.views) : '—') },
    ],
    rows,
  }));
  let summary = `${plural(runs.length, 'run')} of consecutive review days.`;
  if (longestGap) {
    summary += ` The longest quiet gap is ${plural(longestGap.days, 'day')}${longestGap.ongoing ? ', and it is still going: one review ends it' : ''}.`;
  }
  return section({ title: 'Runs and gaps', summary, actions: button }, chart, table);
}

// ---- When you review ----------------------------------------------------------

function rhythmSection(progress) {
  const matrix = progress.heatmap || [];
  const peak = busiest(matrix);
  if (!peak) {
    return section({ title: 'When you review' }, h('p', { class: 'state-message', text: 'Your weekly rhythm appears after a few sessions.' }));
  }
  const { byDay, byHour } = matrixTotals(matrix);
  const total = byDay.reduce((a, b) => a + b, 0);
  const topHour = byHour.indexOf(Math.max(...byHour));
  const topDay = byDay.indexOf(Math.max(...byDay));
  const weekend = byDay[5] + byDay[6];
  const chart = heatmap(matrix, { label: 'Facts viewed by weekday and hour, all time' });
  const { button, table } = withTable(chart, () => heatmapTable(matrix, 'Facts viewed by weekday and hour'));
  return section({
    title: 'When you review',
    summary: `Your busiest hour is ${formatHour(topHour)} and your busiest day is ${DAY_NAMES[topDay]}. ${formatPercent(weekend / total)} of views fall at the weekend.`,
    actions: button,
  }, chart, table);
}

// ---- Sessions -----------------------------------------------------------------

function durationBinLabel(b) {
  const m = (sec) => formatNumber(sec / 60);
  if (b.from === 0) return `Under ${m(b.to)} min`;
  if (b.to === null) return `${m(b.from)} min +`;
  return `${m(b.from)}–${m(b.to)} min`;
}

function sessionsSection(data) {
  const sum = data.summary || {};
  const rows = data.rows || [];
  if (!sum.count) {
    return section({ title: 'Sessions' }, h('p', { class: 'state-message', text: 'No sessions yet. Each time you start reviewing in the widget, a session is recorded here.' }));
  }
  const bins = binValues(rows.map((r) => r.durationSeconds), SESSION_EDGES);
  const items = bins.map((b) => ({
    value: b.count,
    label: durationBinLabel(b),
    readout: [plural(b.count, 'session'), durationBinLabel(b)],
  }));
  const chart = columnChart(items, {
    label: 'Sessions by length', height: 120, labels: true,
    ticks: bins.map((b, i) => ({ index: i, label: durationBinLabel(b), align: 'center' })),
  });
  const timedOut = rows.filter((r) => r.timedOut).length;
  const columns = [
    { key: 'startTime', label: 'Started', render: (r) => formatDateTime(r.startTime), value: (r) => r.startTime },
    { key: 'durationSeconds', label: 'Length', type: 'number', render: (r) => formatDuration(r.durationSeconds) },
    { key: 'uniqueFacts', label: 'Facts', type: 'number', render: (r) => formatNumber(r.uniqueFacts) },
    { key: 'totalReviews', label: 'Views', type: 'number', render: (r) => formatNumber(r.totalReviews) },
    { key: 'factsPerMinute', label: 'Facts a minute', type: 'number', render: (r) => formatNumber(r.factsPerMinute, 1) },
  ];
  // How a session ended only says something when some timed out.
  if (timedOut) {
    columns.push({ key: 'timedOut', label: 'Ended', render: (r) => (r.timedOut ? 'Timed out' : 'Closed'), value: (r) => (r.timedOut ? 1 : 0) });
  }
  const table = limited(rows, 10, (shown) => dataTable({
    caption: 'Sessions, newest first', columns, rows: shown, className: 'session-table',
  }), 'sessions');
  const shown = rows.length < sum.count ? ` The log keeps the latest ${formatNumber(rows.length)}.` : '';
  return section({
    title: 'Sessions',
    summary: `${plural(sum.count, 'session')}, ${formatDuration(sum.totalSeconds)} in all.${timedOut ? ` ${plural(timedOut, 'session')} ended by timing out.` : ''}${shown}`,
  },
  statusText(
    'A typical session lasts ', fig(formatDuration(sum.medianSeconds)),
    ' and covers ', fig(plural(sum.medianFacts, 'fact')),
    '. The longest ran ', fig(formatDuration(sum.longestSeconds)), '.'),
  h('h3', { class: 'sub-title', text: 'How long sessions last' }),
  chart,
  h('h3', { class: 'sub-title', text: 'Every session' }),
  table);
}

// ---- Reading time -------------------------------------------------------------

function secondsBinLabel(b) {
  if (b.to === null || b.to === undefined) return `${formatNumber(b.from)} s +`;
  return `${formatNumber(b.from)}–${formatNumber(b.to)} s`;
}

function readingSection(timing) {
  const spread = timing.readingSpread;
  const cats = (timing.reviewTimeByCategory || []).filter((c) => c.samples > 0);
  if (!spread || !spread.samples) {
    return section({ title: 'Reading time' }, h('p', { class: 'state-message', text: 'Reading times appear once you have viewed a few facts.' }));
  }
  const bins = spread.bins || [];
  const items = bins.map((b) => ({
    value: b.count,
    label: secondsBinLabel(b),
    readout: [plural(b.count, 'view'), `${secondsBinLabel(b)} on the fact`],
  }));
  const chart = columnChart(items, {
    label: 'Views by seconds spent on the fact', height: 130, labels: true,
    ticks: bins.map((b, i) => ({ index: i, label: secondsBinLabel(b), align: 'center' })),
  });
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Views by seconds spent reading',
    columns: [
      { key: 'label', label: 'Seconds', sortable: false, render: (b) => secondsBinLabel(b) },
      { key: 'count', label: 'Views', type: 'number', sortable: false, render: (b) => formatNumber(b.count) },
      { key: 'share', label: 'Share', type: 'number', sortable: false, render: (b) => formatPercent(b.count / spread.samples) },
    ],
    rows: bins,
  }));
  const byMedian = cats
    .map((c) => ({ ...c, typical: c.medianSeconds ?? c.avgSeconds }))
    .sort((a, b) => b.typical - a.typical || a.category.localeCompare(b.category, 'en-GB'));
  return section({
    title: 'Reading time',
    summary: `Your reading half-life: half of your ${plural(spread.samples, 'view')} took ${formatDuration(spread.median)} or less.`,
    actions: button,
  },
  chart, table,
  byMedian.length ? h('h3', { class: 'sub-title', text: 'Median seconds per fact, by category' }) : null,
  byMedian.length ? barList(byMedian.map((c) => ({
    label: c.category,
    value: c.typical,
    display: formatDuration(c.typical),
    note: `over ${plural(c.samples, 'view')}`,
  })), { label: 'Median reading time per fact, by category' }) : null);
}

