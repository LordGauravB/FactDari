import { fetchJson } from '../api.js';
import { renderTable, sortRows } from '../table.js';
import { formatDate, formatDateTime, formatNumber } from '../format.js';
import { chartFrame, setChartFallback } from '../chart-frame.js';
import { registerChart, destroyChart, token, CATEGORICAL_CAP } from '../charts.js';
import { renderKpiStrip } from '../kpi.js';
import { animateIn } from '../motion.js';

// Columns for the Explore facts table (spec 4.5: isKnown/isFavorite render
// as a word, never a colour or an icon alone).
const COLUMNS = [
  { key: 'content',    label: 'Fact',       sortable: true },
  { key: 'category',   label: 'Category',   sortable: true },
  { key: 'reviews',    label: 'Reviews',    numeric: true, sortable: true },
  { key: 'isKnown',    label: 'Known',      format: (v) => (v ? 'Yes' : '') },
  { key: 'isFavorite', label: 'Favourite',  format: (v) => (v ? 'Yes' : '') },
  { key: 'questions',  label: 'Questions',  numeric: true, sortable: true },
  // Spec 2.3 lists "Most Explained Facts" among the panels this table
  // replaces; without this column it replaced nothing of the sort.
  { key: 'explanations', label: 'Explained', numeric: true, sortable: true },
  // QuestionsRefreshCountdown: reviews remaining before this fact's questions
  // are regenerated. Shown as the countdown itself rather than a "recently
  // refreshed" yes/no, so the Due-for-refresh panel on Today and this column
  // are visibly the same number.
  { key: 'refreshIn',  label: 'Refresh in', numeric: true, sortable: true },
  { key: 'daysSince',  label: 'Days since', numeric: true, sortable: true,
    format: (v) => (v === null || v === undefined ? 'never' : String(v)) },
];

// Search, category, status, sort and page all live server-side (Task 2's
// /api/explore/facts does the search/sort/pagination in SQL) - every state
// change here re-fetches rather than re-slicing a client-side array.
let state = { search: '', category: '', status: 'all', coverage: 'all',
              sort: 'reviews', dir: 'desc', page: 0 };

// Guards so re-entrant/duplicate wiring cannot happen: the category <select>
// is only ever populated once (re-populating on every fetch would reset
// whatever the user currently has selected mid-typing), and the control
// listeners are only ever attached once (app.js calls initExploreControls()
// every time the view becomes visible).
let categoriesPopulated = false;
let listenersReady = false;

let searchTimer = null;
let requestSeq = 0;   // discards a response if a newer request has since been fired

function buildUrl() {
  const params = new URLSearchParams();
  if (state.search) params.set('search', state.search);
  if (state.category) params.set('category', state.category);
  if (state.status && state.status !== 'all') params.set('status', state.status);
  if (state.coverage && state.coverage !== 'all') params.set('coverage', state.coverage);
  params.set('sort', state.sort);
  params.set('dir', state.dir);
  params.set('page', String(state.page));
  return '/api/explore/facts?' + params.toString();
}

function populateCategories(categories) {
  if (categoriesPopulated) return;
  const select = document.getElementById('explore-category');
  if (!select) return;
  categories.forEach((name) => {
    const option = document.createElement('option');
    option.value = name;
    option.textContent = name;
    select.appendChild(option);
  });
  categoriesPopulated = true;
}

function renderCount(total) {
  const host = document.getElementById('explore-count');
  if (!host) return;
  host.textContent = total === 0 ? 'No matches'
    : total === 1 ? '1 fact'
    : total + ' facts';
}

function renderFactsTable(data) {
  renderTable('explore-facts', {
    columns: COLUMNS,
    rows: data.rows,
    emptyText: 'No matching facts.',
    sort: { key: data.sort, dir: data.dir },
    onSort: (key, dir) => {
      state.sort = key;
      state.dir = dir;
      state.page = 0;   // a new sort order can put the current page past the end
      loadFacts();
    },
    page: { index: data.page, size: data.pageSize, total: data.total },
    onPage: (index) => {
      state.page = index;
      loadFacts();
    },
  });
}

async function loadFacts() {
  const seq = ++requestSeq;
  let data;
  try {
    data = await fetchJson(buildUrl());
  } catch (err) {
    if (seq !== requestSeq) return;   // a newer request already landed - a stale rejection must not clobber it
    console.error('FactDari: could not load Explore facts', err);
    const host = document.getElementById('explore-facts');
    if (host) host.innerHTML = '<p class="empty-state">Could not load facts.</p>';
    const count = document.getElementById('explore-count');
    if (count) count.textContent = '';
    return;
  }
  if (seq !== requestSeq) return;   // a newer request already landed - discard this stale one

  populateCategories(data.categories || []);

  // Task 2's review: total and the page query run as separate executions,
  // so a page beyond the last returns rows: [] with total unchanged and no
  // other signal. Reset to page 0 and re-fetch once rather than showing an
  // empty table under a non-zero page number. state.page is 0 immediately
  // after the reset, so this branch cannot be taken twice in a row.
  if (data.rows.length === 0 && state.page > 0) {
    state.page = 0;
    await loadFacts();
    return;
  }

  renderFactsTable(data);
  renderCount(data.total);
}

// --- Sessions (Task 4) --------------------------------------------------
// Bounded to TOP_N_SESSIONS server-side, so sorting happens client-side via
// sortRows rather than round-tripping to the server on every header click.
const SESSION_COLUMNS = [
  { key: 'startTime', label: 'Started', sortable: true,
    format: (v) => formatDateTime(v) },
  { key: 'durationSeconds', label: 'Duration', numeric: true, sortable: true,
    format: (v) => Math.floor((v || 0) / 60) + 'm ' + ((v || 0) % 60) + 's' },
  { key: 'uniqueFacts', label: 'Unique facts', numeric: true, sortable: true },
  // Labelled "Views" (not "Reviews") because it counts non-timed-out
  // FactLogs rows for the session - the Facts table's "Reviews" column one
  // panel above counts pf.PersonalReviewCount, which includes timed-out
  // views. Same word for two different definitions was the bug.
  { key: 'totalReviews', label: 'Views', numeric: true, sortable: true },
  { key: 'factsPerMinute', label: 'Facts/min', numeric: true, sortable: true,
    format: (v) => Number(v || 0).toFixed(1) },
  // Spec 4.5: never convey timedOut by colour or icon alone.
  { key: 'timedOut', label: 'Timed out', sortable: true,
    format: (v) => (v ? 'Yes' : '') },
];

let sessionsData = [];
let sessionsSort = { key: 'startTime', dir: 'desc' };

// Spec 4.4: "pagination beyond 50 rows". The rows are already in memory
// (bounded server-side by TOP_N_SESSIONS), so this pages a client-side slice
// rather than re-fetching - unlike the facts table, where sort and page both
// happen in SQL because the full set is 795 rows and growing.
const SESSIONS_PAGE_SIZE = 50;
let sessionsPage = 0;

function renderSessionsTable() {
  const sorted = sortRows(sessionsData, sessionsSort.key, sessionsSort.dir);
  // A re-sort can leave the current page past the end of a shorter list.
  const lastPage = Math.max(0, Math.ceil(sorted.length / SESSIONS_PAGE_SIZE) - 1);
  if (sessionsPage > lastPage) sessionsPage = lastPage;
  const from = sessionsPage * SESSIONS_PAGE_SIZE;

  renderTable('explore-sessions', {
    columns: SESSION_COLUMNS,
    rows: sorted.slice(from, from + SESSIONS_PAGE_SIZE),
    emptyText: 'No sessions recorded yet.',
    sort: sessionsSort,
    onSort: (key, dir) => {
      sessionsSort = { key, dir };
      // Sorting reorders the whole set, so the old page number would show a
      // different slice of different rows - start again at the top.
      sessionsPage = 0;
      renderSessionsTable();
    },
    // total is the FULL sorted length, not the slice: the pager's
    // "51-100 of 143" label counts rows that exist, not rows on screen.
    page: { index: sessionsPage, size: SESSIONS_PAGE_SIZE, total: sorted.length },
    onPage: (index) => {
      sessionsPage = index;
      renderSessionsTable();
    },
  });
}

let sessionsRequestSeq = 0;   // same staleness guard as loadFacts' requestSeq

async function loadSessions() {
  const seq = ++sessionsRequestSeq;
  let data;
  try {
    data = await fetchJson('/api/explore/sessions');
  } catch (err) {
    if (seq !== sessionsRequestSeq) return;   // a newer request already landed - discard this stale one
    console.error('FactDari: could not load Explore sessions', err);
    const host = document.getElementById('explore-sessions');
    if (host) host.innerHTML = '<p class="empty-state">Could not load sessions.</p>';
    return;
  }
  if (seq !== sessionsRequestSeq) return;   // a newer request already landed - discard this stale one
  sessionsData = data.rows || [];
  sessionsPage = 0;
  renderSessionsTable();
}

// --- Timing, actions and questions (Task 5) ------------------------------
// Merges six old timing charts plus Action Breakdown, Session Actions, and
// the two question timelines into three panels.

function renderTimingChart(categories) {
  const host = document.getElementById('explore-timing');
  if (!host) return;
  destroyChart('explore-timing');
  if (!categories.length) {
    host.innerHTML = '<p class="empty-state">No category reading-time data yet.</p>';
    return;
  }
  // The categorical ramp caps at 6 (charts.js); this is a single-series bar,
  // but the same cap applies so the chart never grows an unbounded list of
  // rows - the rest are sorted out, not hidden behind a scrollbar.
  const top = categories.slice(0, CATEGORICAL_CAP);
  const hiddenCount = categories.length - top.length;
  // A category with 9 observations must not visually outrank one with
  // hundreds just because its average happens to be higher - the sample
  // size is never filtered on (dropping categories below a threshold would
  // make "excluded" indistinguishable from "doesn't exist"), so instead it
  // rides along on every label the number appears on: the bar itself, the
  // chart's accessible name, and the panel note.
  const capNote = hiddenCount > 0
    ? 'Showing the top ' + top.length + ' of ' + categories.length +
      ' categories by average reading time; the remaining ' + hiddenCount +
      ' are not shown. '
    : '';
  host.innerHTML = chartFrame({
    id: 'explore-timing-chart',
    label: 'Average review time by category, in seconds, each bar labelled ' +
      'with its sample size (n)',
    height: 220,
  }) + '<p class="panel-note">' + capNote +
    'Each bar is labelled with its sample size (n) - an average over a ' +
    'handful of reviews is not as reliable as one over hundreds.</p>';
  const canvas = document.getElementById('explore-timing-chart');
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: top.map((c) => c.category + ' (n=' + c.samples + ')'),
      datasets: [{ label: 'Avg seconds', data: top.map((c) => c.avgSeconds),
                   backgroundColor: token('accent'), factdariToken: 'accent' }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { beginAtZero: true, ticks: { maxRotation: 0 } },
        y: { grid: { display: false } },
      },
    },
  });
  registerChart('explore-timing', chart);
  setChartFallback('explore-timing-chart', ['Category', 'Avg seconds', 'Samples'],
    top.map((c) => [c.category, c.avgSeconds.toFixed(1), c.samples]),
    'Average review time by category');
}

function renderReadingSummary(readingTimes) {
  const tiles = [
    ['Fact reading, avg', readingTimes.factAvgSeconds === null ? '—'
      : readingTimes.factAvgSeconds.toFixed(1) + 's', readingTimes.factSamples + ' samples'],
    ['Question reading, avg', readingTimes.questionAvgSeconds === null ? '—'
      : readingTimes.questionAvgSeconds.toFixed(1) + 's', readingTimes.questionSamples + ' samples'],
    ['AI explanation, avg', readingTimes.aiAvgSeconds === null ? '—'
      : readingTimes.aiAvgSeconds.toFixed(1) + 's', readingTimes.aiSamples + ' samples'],
  ];
  renderKpiStrip('explore-reading-summary', tiles.map(([label, value, delta]) => ({
    label,
    value,
    delta,
    // Seconds are tweened to one decimal so the tile lands on exactly the
    // string already rendered rather than a rounded-off neighbour.
    count: value === '—' ? null : parseFloat(value),
    countSuffix: 's',
    countDecimals: 1,
  })));
}

function renderActions(actions) {
  const tiles = [
    ['Added', actions.add],
    ['Edited', actions.edit],
    ['Deleted', actions.delete],
  ];
  renderKpiStrip('explore-actions', tiles.map(([label, value]) => ({
    label,
    value: formatNumber(value || 0),
    count: Number(value || 0),
  })));
}

function renderQuestionsChart(rows) {
  const host = document.getElementById('explore-questions');
  if (!host) return;
  destroyChart('explore-questions');
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">No question activity in the last 30 days.</p>';
    return;
  }
  host.innerHTML = chartFrame({
    id: 'explore-questions-chart',
    label: 'Questions generated and shown per day, last 30 days',
    height: 220,
  });
  const canvas = document.getElementById('explore-questions-chart');
  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      labels: rows.map((r) => formatDate(r.date)),
      datasets: [
        { label: 'Generated', data: rows.map((r) => r.generated),
          borderColor: token('accent'), factdariToken: 'accent',
          backgroundColor: token('accent'), fill: false },
        { label: 'Shown', data: rows.map((r) => r.shown),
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
  registerChart('explore-questions', chart);
  setChartFallback('explore-questions-chart', ['Date', 'Generated', 'Shown'],
    rows.map((r) => [formatDate(r.date), r.generated, r.shown]),
    'Questions generated and shown per day');
}

async function loadTiming() {
  let data;
  try {
    data = await fetchJson('/api/explore/timing');
  } catch (err) {
    console.error('FactDari: could not load Explore timing', err);
    const timing = document.getElementById('explore-timing');
    if (timing) timing.innerHTML = '<p class="empty-state">Could not load timing data.</p>';
    const questions = document.getElementById('explore-questions');
    if (questions) questions.innerHTML = '<p class="empty-state">Could not load question data.</p>';
    return;
  }
  renderTimingChart(data.reviewTimeByCategory || []);
  renderReadingSummary(data.readingTimes || {
    factAvgSeconds: null, questionAvgSeconds: null, aiAvgSeconds: null,
    factSamples: 0, questionSamples: 0, aiSamples: 0,
  });
  renderActions(data.actions || { add: 0, edit: 0, delete: 0 });
  renderQuestionsChart(data.questions || []);
}

export function renderExplore() {
  // The three loaders are independent fetches; the reveal waits for all of
  // them so the view animates once as a whole rather than three times as
  // each request lands.
  return Promise.all([loadFacts(), loadSessions(), loadTiming()])
    .then((results) => {
      animateIn(document.getElementById('view-explore'));
      return results;
    });
}

// The three loaders each message their own panel on failure, which leaves
// the other panels showing whatever the last successful load put there.
// This is the whole-view fallback app.js uses when the Promise.all rejects.
export function showExploreLoadError() {
  const message = '<p class="empty-state">Could not load Explore data.</p>';
  ['explore-facts', 'explore-sessions', 'explore-timing',
    'explore-reading-summary', 'explore-actions', 'explore-questions'].forEach((id) => {
    const host = document.getElementById(id);
    if (host) host.innerHTML = message;
  });
  const count = document.getElementById('explore-count');
  if (count) count.textContent = '';
}

export function initExploreControls() {
  if (listenersReady) return;
  listenersReady = true;

  const search = document.getElementById('explore-search');
  if (search) {
    search.addEventListener('input', () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.search = search.value.trim();
        state.page = 0;
        loadFacts();
      }, 250);
    });
  }

  const category = document.getElementById('explore-category');
  if (category) {
    category.addEventListener('change', () => {
      state.category = category.value;
      state.page = 0;
      loadFacts();
    });
  }

  const status = document.getElementById('explore-status');
  if (status) {
    status.addEventListener('change', () => {
      state.status = status.value;
      state.page = 0;
      loadFacts();
    });
  }

  const coverage = document.getElementById('explore-coverage');
  if (coverage) {
    coverage.addEventListener('change', () => {
      state.coverage = coverage.value;
      state.page = 0;   // a narrower filter can put the current page past the end
      loadFacts();
    });
  }
}
