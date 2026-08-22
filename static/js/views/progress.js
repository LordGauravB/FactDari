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
  // The grid spec 2.2 asked for and 12.4/10.5 recorded as never built. Locked
  // tiles are the point: a grid of only what you already have shows no
  // progress toward anything, which is why the endpoint LEFT JOINs.
  //
  // Spec 4.6: achievement surfaces are the one place the shell warms up -
  // amber rather than the blue accent, and an unlocked tile carries the only
  // fill in the system. Locked and unlocked differ by fill, border, a word
  // and an icon, never by colour alone (spec 4.5).
  const all = ach.all || [];
  const grid = all.length
    ? '<ul class="ach-grid">' + all.map((a) => {
        const state = a.unlocked ? 'unlocked' : 'locked';
        // .ach-state already says LOCKED / UNLOCKED, so this line carries
        // only what that word does not: when it happened, or what it takes.
        const when = a.unlocked && a.at
          ? formatDate(a.at)
          : (a.threshold ? 'Needs ' + formatNumber(a.threshold) : '');
        return (
          '<li class="ach" data-state="' + state + '" data-reveal>' +
          '<span class="ach-state">' + (a.unlocked ? 'Unlocked' : 'Locked') + '</span>' +
          '<span class="ach-name">' + escapeHtml(a.name || '') + '</span>' +
          '<span class="ach-meta">' + escapeHtml(a.category || '') +
            (a.rewardXp ? ' \u00b7 ' + a.rewardXp + ' XP' : '') + '</span>' +
          '<span class="ach-when">' + escapeHtml(when) + '</span>' +
          '</li>'
        );
      }).join('') + '</ul>'
    : '';

  host.innerHTML = recent + grid +
    '<p class="panel-note">Streak achievements are awarded on daily check-in, ' +
    'which can differ from the review streak shown above.</p>';
}

// Spec 2.2 titles this "Knowledge over time" and names it the replacement
// for "Facts Known Over Time". It plotted per-day deltas, so a day on which
// two facts were learned drew a 2 - not "how much do I know". The cumulative
// series the endpoint now returns is what the title has always claimed.
function renderKnowledge(rows, truncated) {
  const host = document.getElementById('progress-knowledge');
  if (!host) return;
  destroyChart('progress-knowledge');
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">Nothing learned in this range yet.</p>';
    return;
  }

  // The "not enough data to plot a trend" branch is gone: the series is
  // zero-filled across the whole window now, so a single active day is a
  // flat line with one step in it - which is a true picture, and a more
  // useful one than a refusal to draw.
  const gained = rows[rows.length - 1].cumulative - rows[0].cumulative + rows[0].known;
  const note = truncated
    ? '<p class="panel-note">Window shortened to the most recent ' + rows.length +
      ' days.</p>'
    : '';

  host.innerHTML = chartFrame({
    id: 'progress-knowledge-chart',
    label: 'Facts known over time, rising from ' + rows[0].cumulative + ' to ' +
      rows[rows.length - 1].cumulative + ' across ' + rows.length + ' days',
    height: 220,
  }) + note;
  const canvas = document.getElementById('progress-knowledge-chart');
  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      // Raw ISO dates, NOT formatDate output: a time scale parses these, and
      // "22-08-2026" is not a date to any parser. The adapter renders them
      // back through formatDate for display, so nothing user-facing changes.
      labels: rows.map((r) => r.date),
      // One series only. "Added per day" used to share this axis, and because
      // it is a small daily count it dragged the scale down to zero - which
      // flattened a running total of ~104 into a straight line at the top of
      // the chart. It has its own panel below now, so this axis can fit the
      // stock it is actually plotting.
      datasets: [
        { label: 'Known (running total)', data: rows.map((r) => r.cumulative),
          borderColor: token('accent'), factdariToken: 'accent',
          backgroundColor: token('accent'), fill: false },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        // A real time scale, not a list of labels. The series is zero-filled
        // so spacing was already uniform; what this changes is TICK CHOICE -
        // Chart.js lands ticks on month and week boundaries instead of every
        // Nth row, so the ALL range reads "Jan 2026, Feb 2026, ..." rather
        // than whichever 12 dates happened to fall at even indices. It also
        // keeps the axis honest if the series ever stops being contiguous
        // (MAX_SERIES_POINTS truncation, or a future change to the query).
        //
        // The adapter is ours - static/js/time-adapter.js - so every tick and
        // tooltip formats through formatDate and stays UK-format.
        x: {
          type: 'time',
          // minUnit day: the data is one point per calendar day, so an hour
          // scale has nothing to say. Without it a 7-day range fits inside
          // 12 hourly ticks and Chart.js picks them - producing "00:00,
          // 13:00, 02:00, 15:00", which is not out of order, it is six
          // different days all rendered as a time of day.
          time: { unit: undefined, minUnit: 'day', tooltipFormat: 'dd-MM-yyyy' },
          grid: { display: false },
          border: { display: false },
          ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 },
        },
        // NOT beginAtZero: a running total that starts at 103 would spend
        // 97% of the axis on empty space and flatten every real movement.
        y: { border: { display: false }, grid: { color: token('border') },
             ticks: { precision: 0 } },
      },
    },
  });
  registerChart('progress-knowledge', chart);
  setChartFallback('progress-knowledge-chart',
    ['Date', 'Known (running total)', 'Newly known'],
    rows.map((r) => [formatDate(r.date), r.cumulative, r.known]),
    'Facts known over time, ' + gained + ' newly known in this range');
}

// Spec 2.2's "Facts added" row, replacing the old Facts Added Timeline. The
// endpoint already carried `added` on every knowledge row; nothing rendered
// it, which is why spec 12.4 recorded the panel as never built.
function renderFactsAdded(rows) {
  const host = document.getElementById('progress-added');
  if (!host) return;
  destroyChart('progress-added');
  const total = rows.reduce((sum, r) => sum + r.added, 0);
  if (!total) {
    host.innerHTML = '<p class="empty-state">No facts added in this range.</p>';
    return;
  }
  const busiest = rows.reduce((best, r) => (r.added > best.added ? r : best), rows[0]);
  host.innerHTML = chartFrame({
    id: 'progress-added-chart',
    label: 'Facts added per day, ' + total + ' in this range',
    height: 180,
  }) + '<p class="panel-note">' + total + ' added across this range; busiest day was ' +
    escapeHtml(formatDate(busiest.date)) + ' with ' + busiest.added + '.</p>';
  const canvas = document.getElementById('progress-added-chart');
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      // Raw ISO, parsed by the time scale below - see renderKnowledge.
      labels: rows.map((r) => r.date),
      datasets: [{
        label: 'Facts added',
        data: rows.map((r) => r.added),
        backgroundColor: token('accent-2'),
        factdariToken: 'accent-2',
        maxBarThickness: 18,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        // Same time scale as the chart directly above it. These two panels
        // share a date domain and sit stacked, so a categorical axis here
        // against a time axis there would label the same span two different
        // ways one panel apart.
        x: {
          type: 'time',
          time: { minUnit: 'day', tooltipFormat: 'dd-MM-yyyy' },
          grid: { display: false },
          border: { display: false },
          ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 },
        },
        y: { beginAtZero: true, border: { display: false },
             grid: { color: token('border') }, ticks: { precision: 0 } },
      },
    },
  });
  registerChart('progress-added', chart);
  setChartFallback('progress-added-chart', ['Date', 'Facts added'],
    rows.filter((r) => r.added > 0).map((r) => [formatDate(r.date), r.added]),
    'Facts added per day, ' + total + ' in this range');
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
  renderKnowledge(data.knowledge, data.knowledgeTruncated);
  renderFactsAdded(data.knowledge);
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
  ['progress-kpis', 'progress-knowledge', 'progress-added',
    'progress-categories-bar',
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
