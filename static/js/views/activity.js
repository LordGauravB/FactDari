// Activity: am I keeping up? Four figure tiles, the review calendar, the
// weekly rhythm, sessions and reading time. The page's own colour is the
// warm Activity coral; a chart split by category wears the categories'
// poster colours.
import { h, gapGlyph, starGlyph } from '../dom.js';
import { section, needs, withTable, pageTitle } from '../ui/sections.js';
import { dataTable } from '../ui/table.js';
import { figureTiles } from '../ui/figures.js';
import { barList } from '../charts/bars.js';
import { beakerRow } from '../charts/beakers.js';
import { unitColumns } from '../charts/units.js';
import { heatmap, heatmapTable, partTotals } from '../charts/heatmap.js';
import {
  reviewCalendar, calendarKey, calendarCategories, calendarTables,
} from '../charts/calendar.js';
import { historyTotals } from '../lib/history.js';
import { binValues, busiest, categoryLookup, matrixTotals } from '../lib/collection.js';
import { daysBetween, monthLabel } from '../lib/dates.js';
import {
  formatDate, formatDateTime, formatDuration, formatHour, formatNumber, formatPercent, plural,
} from '../lib/format.js';

const HISTORY = '/api/history';
const PROGRESS = '/api/progress';
const SESSIONS = '/api/explore/sessions';
const TIMING = '/api/explore/timing';

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const SESSION_EDGES = [0, 120, 300, 480, 600, 720, 900, 1200];
const PART_PHRASE = { night: 'at night', morning: 'in the morning', afternoon: 'in the afternoon', evening: 'in the evening' };

export default {
  title: 'Activity',
  endpoints: () => [HISTORY, PROGRESS, SESSIONS, TIMING],
  render(results, ctx) {
    // Categories name and colour the calendar's days and the reading-time
    // bars; without them the charts still draw, in navy.
    const progressCats = results[PROGRESS]?.data?.categories || [];
    return h('div', { class: 'view-activity' },
      pageTitle('Activity', { symbol: 'Ra', number: 88, tone: 'activity' }),
      needs(results, [HISTORY], ctx.retry, (history) => {
        if (!history.firstDay) {
          return h('p', { class: 'state-message', text: 'No reviews yet. Your calendar, runs and habits appear here after your first session in the widget.' });
        }
        const cats = categoryLookup(progressCats, history.categories || []);
        return [activityFigures(history), calendarSection(history, cats)];
      }),
      needs(results, [PROGRESS], ctx.retry, rhythmSection),
      needs(results, [SESSIONS], ctx.retry, sessionsSection),
      needs(results, [TIMING], ctx.retry, (timing) => readingSection(timing, categoryLookup(progressCats))));
  },
};

// ---- Figure tiles -------------------------------------------------------------

function activityFigures(history) {
  const s = history.streak || {};
  const t = historyTotals(history);
  const tiles = [];
  if (s.current > 0) {
    tiles.push({
      label: 'Current run',
      figure: formatNumber(s.current),
      unit: s.current === 1 ? 'day so far' : 'days in a row so far',
      note: history.lastDay === history.today ? 'You have reviewed today.' : 'Review today to keep it going.',
      tone: history.lastDay === history.today ? 'activity' : 'next',
      count: true,
    });
  } else {
    const since = daysBetween(history.lastDay, history.today);
    tiles.push({
      label: 'Since your last review',
      figure: formatNumber(since),
      unit: since === 1 ? 'day' : 'days',
      note: `Last review ${formatDate(history.lastDay)}. One review starts a new run.`,
      tone: 'next',
      glyph: gapGlyph(14),
      count: true,
    });
  }
  if (s.longest > 0) {
    tiles.push({
      label: 'Best run',
      figure: formatNumber(s.longest),
      unit: s.longest === 1 ? 'day' : 'days in a row',
      note: s.longestStart ? `${formatDate(s.longestStart)} to ${formatDate(s.longestEnd)}` : null,
      glyph: starGlyph(24),
      count: true,
    });
  }
  tiles.push({
    label: 'Review days',
    figure: formatNumber(t.reviewDays),
    unit: `of ${plural(t.span, 'day')} since ${formatDate(history.firstDay)}`,
    note: `A review on ${formatPercent(t.span ? t.reviewDays / t.span : 0)} of days`,
    share: t.span ? t.reviewDays / t.span : 0,
    count: true,
  });
  tiles.push({
    label: 'Facts viewed',
    figure: formatNumber(t.views),
    unit: 'in all',
    note: `About ${formatNumber(t.perReviewDay)} on each review day`,
    count: true,
  });
  return figureTiles(tiles, { label: 'Activity at a glance' });
}

// ---- The calendar -------------------------------------------------------------

function calendarSection(history, cats) {
  const { calendar, model } = reviewCalendar(history, cats);
  const sampleHue = model.mains.length ? cats.get(model.mains[0][0])?.hue : undefined;
  const peak = model.months.reduce((a, m) => (m.views > (a?.views || 0) ? m : a), null);
  const { button, table } = withTable(calendar, () => calendarTables(history, model, cats));
  return section({
    title: 'Your review calendar',
    summary: `${peak ? `Busiest month: ${monthLabel(peak.key)}, with ${plural(peak.views, 'fact')} viewed on ${plural(peak.reviewDays, 'day')}. ` : ''}Hover a day, or move through the days with the arrow keys, to read it.`,
    actions: button,
    className: 'calendar-section',
  }, calendarKey(model, { sampleHue }), calendar, calendarCategories(model, cats), table);
}

// ---- When you review ----------------------------------------------------------

function rhythmSection(progress) {
  const matrix = progress.heatmap || [];
  if (!busiest(matrix)) {
    return section({ title: 'When you review' }, h('p', { class: 'state-message', text: 'Your weekly rhythm appears after a few sessions.' }));
  }
  const { byDay, byHour } = matrixTotals(matrix);
  const total = byDay.reduce((a, b) => a + b, 0);
  const topHour = byHour.indexOf(Math.max(...byHour));
  const topDay = byDay.indexOf(Math.max(...byDay));
  const weekend = byDay[5] + byDay[6];
  const parts = byHour.length === 24 ? partTotals(byHour) : [];
  const topPart = parts.reduce((a, b) => (!a || b.total > a.total ? b : a), null);
  const chart = heatmap(matrix, { label: 'Facts viewed by weekday and hour, all time' });
  const { button, table } = withTable(chart, () => heatmapTable(matrix, 'Facts viewed by weekday and hour'));
  const lead = topPart ? `Mostly ${PART_PHRASE[topPart.key]}: ${formatPercent(topPart.total / total)} of views. ` : '';
  return section({
    title: 'When you review',
    summary: `${lead}Your busiest hour is ${formatHour(topHour)} and your busiest day is ${DAY_NAMES[topDay]}. ${formatPercent(weekend / total)} of views fall at the weekend.`,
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

function sessionCard(r) {
  const row = (term, value) => [h('dt', { text: term }), h('dd', { text: value })];
  return h('div', { class: 'card-body' },
    h('p', { class: 'card-title', text: `${formatDuration(r.durationSeconds)} session` }),
    h('dl', { class: 'card-facts' },
      row('Started', formatDateTime(r.startTime)),
      row('Facts', formatNumber(r.uniqueFacts)),
      row('Views', formatNumber(r.totalReviews)),
      row('Facts a minute', formatNumber(r.factsPerMinute, 1)),
      row('Ended', r.timedOut ? 'Timed out' : 'Closed')));
}

function inBin(seconds, b) {
  return typeof seconds === 'number' && seconds >= b.from && (b.to === null || seconds < b.to);
}

function sessionsSection(data) {
  const sum = data.summary || {};
  const rows = data.rows || [];
  if (!sum.count) {
    return section({ title: 'Sessions' }, h('p', { class: 'state-message', text: 'No sessions yet. Each time you start reviewing in the widget, a session is recorded here.' }));
  }
  const bins = binValues(rows.map((r) => r.durationSeconds), SESSION_EDGES).map((b) => ({
    ...b,
    rows: rows.filter((r) => inBin(r.durationSeconds, b)).sort((a, z) => a.durationSeconds - z.durationSeconds),
  }));
  const timedOut = rows.filter((r) => r.timedOut).length;
  const longest = rows.reduce((a, r) => (!a || r.durationSeconds > a.durationSeconds ? r : a), null);
  const flat = bins.flatMap((b) => b.rows);
  const chart = unitColumns(bins.map((b) => ({
    label: durationBinLabel(b),
    units: b.rows.map((r) => ({
      name: `${formatDuration(r.durationSeconds)}, started ${formatDateTime(r.startTime)}: ${plural(r.uniqueFacts, 'fact')}${r.timedOut ? ', timed out' : ''}`,
      hollow: r.timedOut,
      card: () => sessionCard(r),
    })),
  })), { label: 'Every session, by how long it lasted', start: Math.max(0, flat.indexOf(longest)) });

  const columns = [
    { key: 'startTime', label: 'Started', render: (r) => formatDateTime(r.startTime), value: (r) => r.startTime },
    { key: 'durationSeconds', label: 'Length', type: 'number', render: (r) => formatDuration(r.durationSeconds) },
    { key: 'uniqueFacts', label: 'Facts', type: 'number', render: (r) => formatNumber(r.uniqueFacts) },
    { key: 'totalReviews', label: 'Views', type: 'number', render: (r) => formatNumber(r.totalReviews) },
    { key: 'factsPerMinute', label: 'Facts a minute', type: 'number', render: (r) => formatNumber(r.factsPerMinute, 1) },
    { key: 'timedOut', label: 'Ended', render: (r) => (r.timedOut ? 'Timed out' : 'Closed'), value: (r) => (r.timedOut ? 1 : 0) },
  ];
  const { button, table } = withTable(chart, () => dataTable({ caption: 'Every session, newest first', columns, rows }));
  const kept = rows.length < sum.count ? ` The log keeps the latest ${formatNumber(rows.length)}.` : '';
  const key = h('ul', { class: 'units-key', 'aria-label': 'Key' },
    h('li', {}, h('span', { class: 'unit', 'aria-hidden': 'true' }), 'One session'),
    timedOut ? h('li', {}, h('span', { class: 'unit is-hollow', 'aria-hidden': 'true' }), 'Ended by timing out') : null);

  return section({
    title: 'Sessions',
    summary: `${plural(sum.count, 'session')}, ${formatDuration(sum.totalSeconds)} in all.${timedOut ? ` ${plural(timedOut, 'session')} ended by timing out.` : ''}${kept}`,
    actions: button,
  },
  h('div', { class: 'sessions-layout' },
    h('div', { class: 'sessions-chart' }, key, chart),
    figureTiles([
      { label: 'Typical session', figure: formatDuration(sum.medianSeconds), unit: 'half are shorter' },
      { label: 'Typical haul', figure: formatNumber(sum.medianFacts), unit: sum.medianFacts === 1 ? 'fact a session' : 'facts a session' },
      { label: 'Longest', figure: formatDuration(sum.longestSeconds), unit: longest ? `on ${formatDate(longest.startTime)}` : '' },
      { label: 'Time in all', figure: formatDuration(sum.totalSeconds), unit: `over ${plural(sum.count, 'session')}` },
    ], { label: 'Sessions at a glance', size: 's' })),
  table);
}

// ---- Reading time -------------------------------------------------------------

function secondsBinLabel(b) {
  if (b.to === null || b.to === undefined) return `${formatNumber(b.from)} s +`;
  return `${formatNumber(b.from)}–${formatNumber(b.to)} s`;
}

function readingSection(timing, cats) {
  const spread = timing.readingSpread;
  const catRows = (timing.reviewTimeByCategory || []).filter((c) => c.samples > 0);
  if (!spread || !spread.samples) {
    return section({ title: 'Reading time' }, h('p', { class: 'state-message', text: 'Reading times appear once you have viewed a few facts.' }));
  }
  const bins = spread.bins || [];
  const medianBin = spread.median === null || spread.median === undefined ? -1
    : bins.findIndex((b) => spread.median >= b.from && (b.to === null || b.to === undefined || spread.median < b.to));
  const chart = beakerRow(bins.map((b, i) => ({
    value: b.count,
    label: secondsBinLabel(b),
    readout: [plural(b.count, 'view'), `${secondsBinLabel(b)} on the fact`, `${formatPercent(b.count / spread.samples)} of views`],
    flag: i === medianBin ? `Half: ${formatDuration(spread.median)} or less` : null,
  })), { label: 'Views by seconds spent on the fact', tone: 'activity' });
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Views by seconds spent reading',
    columns: [
      { key: 'label', label: 'Seconds', sortable: false, render: (b) => secondsBinLabel(b) },
      { key: 'count', label: 'Views', type: 'number', sortable: false, render: (b) => formatNumber(b.count) },
      { key: 'share', label: 'Share', type: 'number', sortable: false, render: (b) => formatPercent(b.count / spread.samples) },
    ],
    rows: bins,
  }));

  const byMedian = catRows
    .map((c) => ({ ...c, typical: c.medianSeconds ?? c.avgSeconds, cat: c.id !== undefined ? cats.get(c.id) : null }))
    .sort((a, b) => b.typical - a.typical || a.category.localeCompare(b.category, 'en-GB'));
  // Two columns of one ranked list, sharing one scale, so the bars fill the
  // sheet's width instead of trailing down one side of it.
  const top = Math.max(0, ...byMedian.map((c) => c.typical));
  const half = byMedian.length > 6 ? Math.ceil(byMedian.length / 2) : byMedian.length;
  const bars = (list, from) => barList(list.map((c) => ({
    label: c.category,
    value: c.typical,
    display: formatDuration(c.typical),
    note: `over ${plural(c.samples, 'view')}`,
    hue: c.cat?.hue,
    symbol: c.cat?.symbol,
  })), {
    label: half < byMedian.length
      ? `Median reading time per fact, by category, ${formatNumber(from + 1)} to ${formatNumber(from + list.length)} of ${formatNumber(byMedian.length)}`
      : 'Median reading time per fact, by category',
    max: top,
  });

  return section({
    title: 'Reading time',
    summary: `Your reading half-life: half of your ${plural(spread.samples, 'view')} took ${formatDuration(spread.median)} or less.`,
    actions: button,
  },
  h('h3', { class: 'sub-title', text: 'How long you spend on a fact' }),
  chart, table,
  byMedian.length ? h('h3', { class: 'sub-title', text: 'Median seconds per fact, by category' }) : null,
  byMedian.length ? h('div', { class: 'bar-columns' }, bars(byMedian.slice(0, half), 0), byMedian.length > half ? bars(byMedian.slice(half), half) : null) : null);
}
