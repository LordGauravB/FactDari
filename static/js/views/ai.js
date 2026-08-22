import { fetchJson } from '../api.js';
import { formatDate, formatDateTime, formatCurrency, formatNumber } from '../format.js';
import { registerChart, destroyChart, token } from '../charts.js';
import { chartFrame, setChartFallback } from '../chart-frame.js';
import { renderTable, sortRows } from '../table.js';
import { kpiTile, renderKpiStrip } from '../kpi.js';
import { animateIn } from '../motion.js';

let currentRange = '30d';

// Discards a response if a newer request has since been fired. Same pattern
// as views/explore.js: without it, clicking 7D while a slow ALL is still in
// flight paints the ALL data under a pressed 7D button.
let requestSeq = 0;

// Whether the most recent load failed. The range buttons early-return when
// the clicked range is already current, which after a failed load means the
// pressed button - the obvious thing to click to retry - does nothing at all.
let lastLoadFailed = false;

let operationsSort = { key: 'cost', dir: 'desc' };
let currentOperations = [];

let categorySort = { key: 'cost', dir: 'desc' };
let currentCategories = [];

let providerSort = { key: 'cost', dir: 'desc' };
let currentProviders = [];

let recentSort = { key: 'at', dir: 'desc' };
let currentRecent = [];

const OPERATION_COLUMNS = [
  { key: 'operation', label: 'Operation', sortable: true },
  { key: 'calls', label: 'Calls', numeric: true, sortable: true },
  { key: 'cost', label: 'Cost', numeric: true, sortable: true, format: (v) => formatCurrency(v) },
  { key: 'tokens', label: 'Tokens', numeric: true, sortable: true },
];

const CATEGORY_COLUMNS = [
  { key: 'category', label: 'Category', sortable: true },
  { key: 'calls', label: 'Calls', numeric: true, sortable: true },
  { key: 'cost', label: 'Cost', numeric: true, sortable: true, format: (v) => formatCurrency(v) },
];

const PROVIDER_COLUMNS = [
  { key: 'provider', label: 'Provider', sortable: true },
  { key: 'calls', label: 'Calls', numeric: true, sortable: true },
  { key: 'cost', label: 'Cost', numeric: true, sortable: true, format: (v) => formatCurrency(v) },
  { key: 'avgLatencyMs', label: 'Avg latency', numeric: true, sortable: true,
    format: (v) => (v === null || v === undefined ? '—' : Math.round(v) + ' ms') },
];

const RECENT_COLUMNS = [
  { key: 'at', label: 'When', sortable: true, format: (v) => formatDateTime(v) },
  { key: 'fact', label: 'Fact', sortable: true },
  { key: 'operation', label: 'Operation', sortable: true },
  { key: 'tokens', label: 'Tokens', numeric: true, sortable: true },
  { key: 'cost', label: 'Cost', numeric: true, sortable: true, format: (v) => formatCurrency(v) },
  { key: 'latencyMs', label: 'Latency', numeric: true, sortable: true,
    format: (v) => (v === null || v === undefined ? '—' : Math.round(v) + ' ms') },
  { key: 'status', label: 'Status', sortable: true },
  { key: 'model', label: 'Model', sortable: true },
];

function renderAiKpis(kpis) {
  const hasLatency = kpis.avgLatencyMs !== null && kpis.avgLatencyMs !== undefined;
  renderKpiStrip('ai-kpis', [
    // Cost is NOT tweened: formatCurrency renders four decimals, and a
    // count-up over a fraction of a penny is noise pretending to be motion.
    { label: 'Total cost', value: formatCurrency(kpis.totalCost) },
    { label: 'Total tokens', value: formatNumber(kpis.totalTokens),
      count: Number(kpis.totalTokens) },
    { label: 'Calls', value: formatNumber(kpis.calls),
      count: Number(kpis.calls),
      delta: kpis.successRate === null || kpis.successRate === undefined
        ? '' : kpis.successRate + '% success' },
    { label: 'Avg latency', value: hasLatency ? Math.round(kpis.avgLatencyMs) + ' ms' : '—',
      count: hasLatency ? Math.round(kpis.avgLatencyMs) : null, countSuffix: ' ms' },
  ]);
}

function renderCostChart(rows) {
  const host = document.getElementById('ai-cost');
  if (!host) return;
  // Before any innerHTML write, so the empty-data path below drops the
  // previous chart too instead of leaving it registered and detached.
  destroyChart('ai-cost');
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">No AI usage recorded in this range.</p>';
    return;
  }
  host.innerHTML = chartFrame({
    id: 'ai-cost-chart',
    label: 'AI cost and tokens per day',
    height: 240,
  });
  const canvas = document.getElementById('ai-cost-chart');
  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      labels: rows.map((r) => formatDate(r.date)),
      datasets: [
        { label: 'Cost', data: rows.map((r) => r.cost), yAxisID: 'y',
          borderColor: token('accent'), backgroundColor: token('accent'),
          factdariToken: 'accent', fill: false },
        { label: 'Tokens', data: rows.map((r) => r.tokens), yAxisID: 'y1',
          borderColor: token('text-muted'), backgroundColor: token('text-muted'),
          factdariToken: 'text-muted', fill: false },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: { beginAtZero: true, position: 'left',
             title: { display: true, text: 'Cost (USD)' } },
        y1: { beginAtZero: true, position: 'right',
              title: { display: true, text: 'Tokens' },
              grid: { drawOnChartArea: false } },
        x: { ticks: { maxRotation: 0, autoSkip: true }, grid: { display: false } },
      },
    },
  });
  registerChart('ai-cost', chart);
  setChartFallback('ai-cost-chart', ['Date', 'Cost', 'Tokens', 'Calls'],
    rows.map((r) => [formatDate(r.date), formatCurrency(r.cost), r.tokens, r.calls]),
    'AI cost and tokens per day');
}

function renderOperationsTable(operations) {
  currentOperations = operations;
  const sorted = sortRows(operations, operationsSort.key, operationsSort.dir);
  renderTable('ai-operations', {
    columns: OPERATION_COLUMNS,
    rows: sorted,
    emptyText: 'No AI usage recorded in this range.',
    sort: operationsSort,
    onSort: (key, dir) => {
      operationsSort = { key, dir };
      renderOperationsTable(currentOperations);
    },
    page: null,
  });
}

function renderCategoryChart(categories) {
  const host = document.getElementById('ai-category-chart');
  if (!host) return;
  destroyChart('ai-category');
  if (!categories.length) {
    host.innerHTML = '<p class="empty-state">No categorised AI usage yet.</p>';
    return;
  }
  // Capped at the top 6 by cost; the full list (including the "(deleted)"
  // bucket, which may not make the cut) still renders in the table below.
  const top = [...categories].sort((a, b) => b.cost - a.cost).slice(0, 6);
  host.innerHTML = chartFrame({
    id: 'ai-category-chart-canvas',
    label: 'Top ' + top.length + ' categories by AI cost',
    height: 200,
  });
  const canvas = document.getElementById('ai-category-chart-canvas');
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: top.map((c) => c.category),
      datasets: [{ label: 'Cost', data: top.map((c) => c.cost),
                   backgroundColor: token('accent'), factdariToken: 'accent' }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true }, y: { grid: { display: false } } },
    },
  });
  registerChart('ai-category', chart);
  setChartFallback('ai-category-chart-canvas', ['Category', 'Cost'],
    top.map((c) => [c.category, formatCurrency(c.cost)]), 'Top categories by AI cost');
}

function renderCategoryTable(categories) {
  currentCategories = categories;
  const sorted = sortRows(categories, categorySort.key, categorySort.dir);
  renderTable('ai-category', {
    columns: CATEGORY_COLUMNS,
    rows: sorted,
    emptyText: 'No categorised AI usage yet.',
    sort: categorySort,
    onSort: (key, dir) => {
      categorySort = { key, dir };
      renderCategoryTable(currentCategories);
    },
    page: null,
  });
  const note = document.getElementById('ai-category-note');
  if (note && categories.some((c) => c.category === '(deleted)')) {
    note.innerHTML = '<p class="panel-note">"(deleted)" groups AI calls whose fact has ' +
      'since been removed. The spend is still counted in the totals above.</p>';
  } else if (note) {
    note.innerHTML = '';
  }
}

function renderLatencyPanel(latency, providers) {
  const host = document.getElementById('ai-latency');
  if (!host) return;
  const avg = latency.avgMs === null || latency.avgMs === undefined ? '—' : Math.round(latency.avgMs) + ' ms';
  const p95 = latency.p95Ms === null || latency.p95Ms === undefined ? '—' : Math.round(latency.p95Ms) + ' ms';
  // An average or p95 without the sample count it rests on overstates its
  // own authority - both tiles carry it, not just a note beneath.
  const samples = latency.samples + ' sample' + (latency.samples === 1 ? '' : 's');
  host.innerHTML =
    '<div class="kpi-strip">' +
    kpiTile({ label: 'Average latency', value: avg, delta: samples, lead: true }) +
    kpiTile({ label: 'p95 latency', value: p95, delta: samples }) +
    '</div>' +
    '<div id="ai-providers"></div>';
  currentProviders = providers;
  const sorted = sortRows(providers, providerSort.key, providerSort.dir);
  renderTable('ai-providers', {
    columns: PROVIDER_COLUMNS,
    rows: sorted,
    emptyText: 'No provider data in this range.',
    sort: providerSort,
    onSort: (key, dir) => {
      providerSort = { key, dir };
      renderLatencyPanel(latency, currentProviders);
    },
    page: null,
  });
}

function renderRecentTable(recent) {
  currentRecent = recent;
  const sorted = sortRows(recent, recentSort.key, recentSort.dir);
  renderTable('ai-recent', {
    columns: RECENT_COLUMNS,
    rows: sorted,
    emptyText: 'No AI usage recorded in this range.',
    sort: recentSort,
    onSort: (key, dir) => {
      recentSort = { key, dir };
      renderRecentTable(currentRecent);
    },
    page: null,
  });
}

export async function renderAi(range) {
  const seq = ++requestSeq;
  currentRange = range || currentRange;
  let data;
  try {
    data = await fetchJson('/api/ai?range=' + encodeURIComponent(currentRange));
  } catch (err) {
    // A stale rejection must not blank panels that a newer request has since
    // filled correctly - only the newest request may report a failure.
    if (seq !== requestSeq) return null;
    lastLoadFailed = true;
    throw err;
  }
  if (seq !== requestSeq) return null;   // a newer request already landed - discard this one
  lastLoadFailed = false;
  renderAiKpis(data.kpis);
  renderCostChart(data.costOverTime);
  renderOperationsTable(data.byOperation);
  renderCategoryChart(data.byCategory);
  renderCategoryTable(data.byCategory);
  renderLatencyPanel(data.latency, data.byProvider);
  renderRecentTable(data.recent);
  animateIn(document.getElementById('view-ai'));
  return data;
}

// A failed fetch must not leave some panels showing stale data from a
// previous successful range while others go blank - every panel this view
// owns gets the same visible message.
export function showAiLoadError() {
  const message = '<p class="empty-state">Could not load AI usage data.</p>';
  ['ai-kpis', 'ai-cost', 'ai-operations', 'ai-category-chart', 'ai-category',
    'ai-latency', 'ai-recent'].forEach((id) => {
    const host = document.getElementById(id);
    if (host) host.innerHTML = message;
  });
}

export function initAiRange() {
  const group = document.getElementById('ai-range');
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
    renderAi(button.dataset.range).catch((err) => {
      console.error('FactDari: could not load AI usage', err);
      // Roll back the optimistic aria-pressed move: a stale panel under a
      // pressed button that claims a range which never loaded is a silent
      // mismatch, not a harmless no-op.
      currentRange = previous;
      group.querySelectorAll('button[data-range]').forEach((b) => {
        b.setAttribute('aria-pressed', String(b.dataset.range === previous));
      });
      showAiLoadError();
    });
  });
}
