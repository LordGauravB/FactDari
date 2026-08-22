import { fetchJson } from '../api.js';
import { renderTable, sortRows } from '../table.js';
import { formatDateTime } from '../format.js';

// Columns for the Explore facts table (spec 4.5: isKnown/isFavorite render
// as a word, never a colour or an icon alone).
const COLUMNS = [
  { key: 'content',    label: 'Fact',       sortable: true },
  { key: 'category',   label: 'Category',   sortable: true },
  { key: 'reviews',    label: 'Reviews',    numeric: true, sortable: true },
  { key: 'isKnown',    label: 'Known',      format: (v) => (v ? 'Yes' : '') },
  { key: 'isFavorite', label: 'Favourite',  format: (v) => (v ? 'Yes' : '') },
  { key: 'questions',  label: 'Questions',  numeric: true },
  { key: 'daysSince',  label: 'Days since', numeric: true, sortable: true,
    format: (v) => (v === null || v === undefined ? 'never' : String(v)) },
];

// Search, category, status, sort and page all live server-side (Task 2's
// /api/explore/facts does the search/sort/pagination in SQL) - every state
// change here re-fetches rather than re-slicing a client-side array.
let state = { search: '', category: '', status: 'all', sort: 'reviews', dir: 'desc', page: 0 };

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
  { key: 'totalReviews', label: 'Reviews', numeric: true, sortable: true },
  { key: 'factsPerMinute', label: 'Facts/min', numeric: true, sortable: true,
    format: (v) => Number(v || 0).toFixed(1) },
  // Spec 4.5: never convey timedOut by colour or icon alone.
  { key: 'timedOut', label: 'Timed out', sortable: true,
    format: (v) => (v ? 'Yes' : '') },
];

let sessionsData = [];
let sessionsSort = { key: 'startTime', dir: 'desc' };

function renderSessionsTable() {
  const sorted = sortRows(sessionsData, sessionsSort.key, sessionsSort.dir);
  renderTable('explore-sessions', {
    columns: SESSION_COLUMNS,
    rows: sorted,
    emptyText: 'No sessions recorded yet.',
    sort: sessionsSort,
    onSort: (key, dir) => {
      sessionsSort = { key, dir };
      renderSessionsTable();
    },
    page: null,
  });
}

async function loadSessions() {
  let data;
  try {
    data = await fetchJson('/api/explore/sessions');
  } catch (err) {
    console.error('FactDari: could not load Explore sessions', err);
    const host = document.getElementById('explore-sessions');
    if (host) host.innerHTML = '<p class="empty-state">Could not load sessions.</p>';
    return;
  }
  sessionsData = data.rows || [];
  renderSessionsTable();
}

export function renderExplore() {
  return Promise.all([loadFacts(), loadSessions()]);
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
}
