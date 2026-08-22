import { fetchJson } from '../api.js';
import { formatDate, formatDateTime, escapeHtml, formatNumber } from '../format.js';
import { registerChart, destroyChart, token } from '../charts.js';
import { chartFrame, setChartFallback } from '../chart-frame.js';
import { renderTable, sortRows } from '../table.js';
import { renderKpiStrip } from '../kpi.js';
import { animateIn } from '../motion.js';

let currentRange = '30d';

// Same pair of guards as views/ai.js. renderProgress() is called both by the
// range buttons and by app.js on every view switch, so two loads really can
// overlap: without requestSeq a slow ALL response paints beneath a pressed 7D.
let requestSeq = 0;

// The range buttons early-return when the clicked range is already current,
// which after a failed load leaves the pressed button - the obvious retry -
// doing nothing.
let lastLoadFailed = false;
let categoriesSort = { key: 'facts', dir: 'desc' };
let currentCategories = [];

const CATEGORY_COLUMNS = [
  { key: 'category', label: 'Category', sortable: true },
  { key: 'facts', label: 'Facts', numeric: true, sortable: true },
  { key: 'known', label: 'Known', numeric: true, sortable: true },
  { key: 'pct', label: '%', numeric: true, sortable: true },
  { key: 'reviews', label: 'Reviews', numeric: true, sortable: true },
  { key: 'favourites', label: 'Favourites', numeric: true, sortable: true },
  { key: 'questionCoverage', label: 'Questions %', numeric: true, sortable: true },
];

function renderProgressKpis(data) {
  const v = data.velocity.medianDays;
  const known = data.categories.reduce((s, c) => s + c.known, 0);
  renderKpiStrip('progress-kpis', [
    { label: 'Known', value: formatNumber(known), count: known,
      delta: data.categories.length + ' categories' },
    { label: 'Best streak', value: data.streak.longest, count: data.streak.longest,
      delta: 'current ' + data.streak.current },
    { label: 'Median days to know', value: v === null ? '—' : v,
      count: v === null ? null : v, delta: data.velocity.count + ' facts' },
    { label: 'Achievements', value: data.achievements.unlocked,
      count: data.achievements.unlocked,
      delta: 'of ' + data.achievements.total + ' unlocked' },
  ]);
}

function renderAchievements(ach) {
  const host = document.getElementById('progress-achievements');
  if (!host) return;
  const recent = ach.recent.length
    ? '<div class="feed">' + ach.recent.map((a) =>
        '<div class="feed-item" data-reveal data-type="achievement">' +
        '<span class="feed-dot" aria-hidden="true"></span>' +
        '<span class="feed-time">' + escapeHtml(formatDateTime(a.at)) + '</span>' +
        '<span class="feed-type">unlocked</span>' +
        '<span class="feed-title">' + escapeHtml(a.name || '') + '</span>' +
        '<span class="feed-detail">' + escapeHtml(a.category || '') + '</span>' +
        '</div>').join('') + '</div>'
    : '<p class="empty-state">No achievements unlocked yet.</p>';
  host.innerHTML = recent +
    '<p class="panel-note">Streak achievements are awarded on daily check-in, ' +
    'which can differ from the review streak shown above.</p>';
}

function renderKnowledge(rows) {
  const host = document.getElementById('progress-knowledge');
  if (!host) return;
  destroyChart('progress-knowledge');
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">Nothing learned in this range yet.</p>';
    return;
  }
  if (rows.length < 2) {
    const only = rows.length === 1
      ? ' Only ' + escapeHtml(formatDate(rows[0].date)) + ' has data in this range.'
      : '';
    host.innerHTML = '<p class="empty-state">Not enough data to plot a trend.' + only +
      ' Try a wider range.</p>';
    return;
  }
  const total = rows.reduce((sum, r) => sum + r.known, 0);
  host.innerHTML = chartFrame({
    id: 'progress-knowledge-chart',
    label: 'Facts marked known per day, ' + total + ' total in this range',
    height: 220,
  });
  const canvas = document.getElementById('progress-knowledge-chart');
  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      labels: rows.map((r) => formatDate(r.date)),
      datasets: [
        { label: 'Known', data: rows.map((r) => r.known),
          borderColor: token('accent'), factdariToken: 'accent',
          backgroundColor: token('accent'), fill: false },
        { label: 'Added', data: rows.map((r) => r.added),
          borderColor: token('text-muted'), factdariToken: 'text-muted',
          backgroundColor: token('text-muted'), fill: false },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  });
  registerChart('progress-knowledge', chart);
  setChartFallback('progress-knowledge-chart', ['Date', 'Known', 'Added'],
    rows.map((r) => [formatDate(r.date), r.known, r.added]),
    'Facts known and added per day');
}

function renderCategoryBar(categories) {
  const host = document.getElementById('progress-categories-bar');
  if (!host) return;
  destroyChart('progress-categories');
  if (!categories.length) {
    host.innerHTML = '<p class="empty-state">No categories yet.</p>';
    return;
  }
  const top = categories.slice(0, 6);
  host.innerHTML = chartFrame({
    id: 'progress-categories-chart',
    label: 'Top ' + top.length + ' categories by fact count',
    height: 200,
  });
  const canvas = document.getElementById('progress-categories-chart');
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: top.map((c) => c.category),
      datasets: [{ label: 'Facts', data: top.map((c) => c.facts),
                   backgroundColor: token('accent'), factdariToken: 'accent' }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true, ticks: { precision: 0 } },
                y: { grid: { display: false } } },
    },
  });
  registerChart('progress-categories', chart);
  setChartFallback('progress-categories-chart', ['Category', 'Facts'],
    top.map((c) => [c.category, c.facts]), 'Top categories by fact count');
}

function renderCategoriesTable(categories) {
  currentCategories = categories;
  const sorted = sortRows(categories, categoriesSort.key, categoriesSort.dir);
  renderTable('progress-categories', {
    columns: CATEGORY_COLUMNS,
    rows: sorted,
    emptyText: 'No categories yet.',
    sort: categoriesSort,
    onSort: (key, dir) => {
      categoriesSort = { key, dir };
      renderCategoriesTable(currentCategories);
    },
    page: null,
  });
}

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function renderHeatmap(grid) {
  const host = document.getElementById('progress-heatmap');
  if (!host) return;
  const peak = Math.max(1, ...grid.flat());
  if (peak <= 1 && grid.flat().every((v) => v === 0)) {
    host.innerHTML = '<p class="empty-state">No reviews recorded yet.</p>';
    return;
  }
  const hours = Array.from({ length: 24 }, (_, h) => h);
  const head = '<tr><td></td>' +
    hours.map((h) => '<th scope="col">' + (h % 6 === 0 ? h : '') + '</th>').join('') + '</tr>';
  const body = grid.map((row, d) =>
    '<tr><th scope="row">' + DAYS[d] + '</th>' +
    row.map((count, h) => {
      const intensity = count === 0 ? 0 : 0.15 + 0.85 * Math.sqrt(count / peak);
      const style = count === 0
        ? ''
        : ' style="background-color: var(--accent); opacity: ' + intensity.toFixed(2) + '"';
      return '<td class="heat-cell"' + style +
        ' title="' + escapeHtml(DAYS[d] + ' ' + h + ':00 — ' + count + ' reviews') + '">' +
        '<span class="visually-hidden">' + escapeHtml(DAYS[d] + ' ' + h + ':00, ' + count + ' reviews') + '</span>' +
        '</td>';
    }).join('') + '</tr>').join('');
  host.innerHTML =
    '<table class="heatmap"><caption class="visually-hidden">' +
    'Reviews by day of week and hour, lifetime</caption>' +
    '<thead>' + head + '</thead><tbody>' + body + '</tbody></table>';
}

export async function renderProgress(range) {
  const seq = ++requestSeq;
  currentRange = range || currentRange;
  let data;
  try {
    data = await fetchJson('/api/progress?range=' + encodeURIComponent(currentRange));
  } catch (err) {
    if (seq !== requestSeq) return null;   // stale rejection - a newer request owns the panels now
    lastLoadFailed = true;
    throw err;
  }
  if (seq !== requestSeq) return null;     // a newer request already landed - discard this one
  lastLoadFailed = false;
  renderProgressKpis(data);
  renderKnowledge(data.knowledge);
  renderCategoryBar(data.categories);
  renderCategoriesTable(data.categories);
  renderHeatmap(data.heatmap);
  renderAchievements(data.achievements);
  animateIn(document.getElementById('view-progress'));
  return data;
}

// A failed fetch must not leave some panels showing data from a range that
// never loaded while others go blank. Every panel this view owns gets the
// same visible message - the same contract views/ai.js already had.
export function showProgressLoadError() {
  const message = '<p class="empty-state">Could not load progress data.</p>';
  ['progress-kpis', 'progress-knowledge', 'progress-categories-bar',
    'progress-categories', 'progress-heatmap', 'progress-achievements'].forEach((id) => {
    const host = document.getElementById(id);
    if (host) host.innerHTML = message;
  });
}

export function initRange() {
  const group = document.getElementById('progress-range');
  if (!group) return;
  group.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-range]');
    if (!button) return;
    // Already showing this range - no refetch. Unless the last load failed,
    // in which case this button is exactly the one a user retries with.
    if (button.dataset.range === currentRange && !lastLoadFailed) return;
    const previous = currentRange;
    group.querySelectorAll('button[data-range]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b === button));
    });
    renderProgress(button.dataset.range).catch((err) => {
      console.error('FactDari: could not load Progress', err);
      // Roll back the optimistic aria-pressed move: a stale chart under a
      // pressed button that claims a range which never loaded is a silent
      // mismatch, not a harmless no-op.
      currentRange = previous;
      group.querySelectorAll('button[data-range]').forEach((b) => {
        b.setAttribute('aria-pressed', String(b.dataset.range === previous));
      });
      showProgressLoadError();
    });
  });
}
