import { fetchJson } from '../api.js';
import { registerChart, token } from '../charts.js';
import { escapeHtml, formatDate, formatDateTime } from '../format.js';

let cache = null;

function kpi(label, value, delta) {
  const shown = (value === null || value === undefined) ? '—' : String(value);
  return (
    '<div class="kpi">' +
    '<div class="kpi-label">' + escapeHtml(label) + '</div>' +
    '<div class="kpi-value">' + escapeHtml(shown) + '</div>' +
    (delta ? '<div class="kpi-delta">' + escapeHtml(delta) + '</div>' : '') +
    '</div>'
  );
}

function renderKpis(kpis) {
  const host = document.getElementById('today-kpis');
  if (!host) return;
  const streakDelta = kpis.longestStreak === undefined ? '' : 'best ' + kpis.longestStreak;
  const levelDelta = (kpis.xpIntoLevel === undefined || kpis.xpForLevel === undefined)
    ? ''
    : (kpis.xpForLevel > 0
      ? kpis.xpIntoLevel + ' / ' + kpis.xpForLevel + ' XP'
      : 'max level');
  host.innerHTML = [
    kpi('Review streak', kpis.streak, streakDelta),
    kpi('Facts today', kpis.viewedToday, 'distinct'),
    kpi('Known', kpis.known),
    kpi('Level', kpis.level, levelDelta),
  ].join('');
}

function renderFeed(feed) {
  const host = document.getElementById('today-feed');
  if (!host) return;
  if (!feed.length) {
    host.innerHTML = '<p class="empty-state">No activity yet.</p>';
    return;
  }
  host.innerHTML = feed.map((e) =>
    '<div class="feed-item" data-type="' + escapeHtml(e.type) + '">' +
    '<span class="feed-time">' + escapeHtml(formatDateTime(e.at)) + '</span>' +
    '<span class="feed-type">' + escapeHtml(e.type) + '</span>' +
    '<span class="feed-title" title="' + escapeHtml(e.title || '') + '">' +
      escapeHtml(e.title || '') + '</span>' +
    '<span class="feed-detail">' + escapeHtml(e.detail || '') + '</span>' +
    '</div>'
  ).join('');
}

function renderSimpleTable(hostId, rows, columns, emptyText) {
  const host = document.getElementById(hostId);
  if (!host) return;
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">' + escapeHtml(emptyText) + '</p>';
    return;
  }
  const head = columns.map((c) =>
    '<th' + (c.numeric ? ' class="num"' : '') + '>' + escapeHtml(c.label) + '</th>'
  ).join('');
  const body = rows.map((r) =>
    '<tr>' + columns.map((c) =>
      '<td' + (c.numeric ? ' class="num"' : '') + '>' +
      escapeHtml(String(r[c.key] === null || r[c.key] === undefined ? '' : r[c.key])) +
      '</td>'
    ).join('') + '</tr>'
  ).join('');
  host.innerHTML =
    '<table class="data-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}

function renderActivityFallback(activity) {
  const host = document.getElementById('today-activity-table');
  if (!host) return;
  const rows = activity.map((d) =>
    '<tr><td>' + escapeHtml(formatDate(d.date)) + '</td><td>' + escapeHtml(String(d.reviews)) + '</td></tr>'
  ).join('');
  host.innerHTML =
    '<table><caption>Reviews per day, last 14 days</caption>' +
    '<thead><tr><th>Date</th><th>Reviews</th></tr></thead><tbody>' + rows + '</tbody></table>';
}

function renderActivity(activity) {
  const canvas = document.getElementById('today-activity');
  renderActivityFallback(activity);
  if (!canvas) return;
  const total = activity.reduce((sum, d) => sum + d.reviews, 0);
  canvas.setAttribute('aria-label', 'Reviews per day over the last 14 days, ' + total + ' total');
  if (typeof Chart === 'undefined') return;
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: activity.map((d) => formatDate(d.date)),
      datasets: [{
        label: 'Review events',
        data: activity.map((d) => d.reviews),
        backgroundColor: token('accent'),
        // Records WHICH token this came from so restyleAllCharts can
        // re-resolve it after a theme change - the resolved hex is
        // theme-specific and goes stale the moment the theme flips.
        factdariToken: 'accent',
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  });
  registerChart('today-activity', chart);
}

export async function renderToday() {
  const data = cache || (cache = await fetchJson('/api/today'));
  renderKpis(data.kpis);
  renderActivity(data.activity);
  renderFeed(data.feed);
  renderSimpleTable('today-due', data.dueForRefresh, [
    { key: 'content', label: 'Fact' },
    { key: 'category', label: 'Category' },
    { key: 'countdown', label: 'Countdown', numeric: true },
  ], 'Nothing due.');
  renderSimpleTable('today-categories', data.categoriesToday, [
    { key: 'category', label: 'Category' },
    { key: 'count', label: 'Facts', numeric: true },
  ], 'Nothing reviewed today.');
  return data;
}

export function invalidate() {
  cache = null;
}

export function showLoadError() {
  const message = '<p class="empty-state">Could not load today’s data.</p>';
  ['today-kpis', 'today-due', 'today-categories', 'today-feed', 'today-activity-table'].forEach((id) => {
    const host = document.getElementById(id);
    if (host) host.innerHTML = message;
  });
  const canvas = document.getElementById('today-activity');
  if (canvas) {
    const existing = typeof Chart !== 'undefined' ? Chart.getChart(canvas) : null;
    if (existing) existing.destroy();
    canvas.setAttribute('aria-label', 'Data unavailable');
  }
}
