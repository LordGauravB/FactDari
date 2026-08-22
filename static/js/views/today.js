import { fetchJson } from '../api.js';
import { registerChart, token, categoricalRamp, CATEGORICAL_CAP } from '../charts.js';
import { escapeHtml, formatDate, formatDateTime, formatNumber } from '../format.js';
import { renderTable } from '../table.js';
import { animateIn } from '../motion.js';
import { renderKpiStrip } from '../kpi.js';

let cache = null;

function renderKpis(kpis) {
  // Lifetime figures lead. The short-window numbers (streak, facts today) are
  // legitimately zero before the first review of the day, and a header of
  // zeroes reads as an empty app rather than an unstarted day - so those move
  // into the delta lines, where a zero is a prompt instead of a verdict.
  const pct = kpis.totalFacts
    ? Math.round((kpis.known / kpis.totalFacts) * 100) + '% of ' +
      formatNumber(kpis.totalFacts) + ' facts'
    : '';
  const streakDelta = kpis.streak
    ? 'current ' + kpis.streak
    : 'current 0 · review today to restart';
  const todayDelta = kpis.viewedToday
    ? kpis.viewedToday + ' facts seen today'
    : 'nothing reviewed yet today';
  const levelDelta = (kpis.xpIntoLevel === undefined || kpis.xpForLevel === undefined)
    ? ''
    : (kpis.xpForLevel > 0
      ? kpis.xpIntoLevel + ' / ' + kpis.xpForLevel + ' XP to ' + (kpis.level + 1)
      : 'max level');

  renderKpiStrip('today-kpis', [
    { label: 'Known', value: formatNumber(kpis.known),
      count: Number(kpis.known), delta: pct },
    { label: 'Reviews', value: formatNumber(kpis.totalReviews),
      count: Number(kpis.totalReviews), delta: todayDelta },
    { label: 'Best streak', value: formatNumber(kpis.longestStreak),
      count: Number(kpis.longestStreak), delta: streakDelta },
    { label: 'Level', value: formatNumber(kpis.level),
      count: Number(kpis.level), delta: levelDelta },
  ]);
}

// The collection as one proportional rule plus labelled chips. The ramp is
// capped at six, so a seventh category would need a seventh colour that the
// palette does not have and that no contrast test covers - everything past
// the top six folds into a single neutral remainder segment instead.
function renderCollection(collection, totalFacts) {
  const host = document.getElementById('today-collection');
  const meta = document.getElementById('today-collection-meta');
  if (!host) return;
  if (meta) {
    meta.textContent = collection.length
      ? collection.length + (collection.length === 1 ? ' category' : ' categories')
      : '';
  }
  if (!collection.length) {
    host.innerHTML = '<p class="empty-state">No categories yet.</p>';
    return;
  }

  const total = collection.reduce((sum, c) => sum + c.facts, 0) || 1;
  const top = collection.slice(0, CATEGORICAL_CAP);
  const ramp = categoricalRamp(top.length);
  const restFacts = total - top.reduce((sum, c) => sum + c.facts, 0);

  const segments = top.map((c, i) =>
    '<span class="split-seg" style="background:' + ramp[i] + '" ' +
    'data-width="' + ((c.facts / total) * 100).toFixed(2) + '%"></span>'
  ).join('') + (restFacts > 0
    ? '<span class="split-seg" style="background:var(--border-strong)" ' +
      'data-width="' + ((restFacts / total) * 100).toFixed(2) + '%"></span>'
    : '');

  const chips = top.map((c, i) =>
    '<span class="chip"><span class="chip-swatch" aria-hidden="true" ' +
    'style="background:' + ramp[i] + '"></span>' +
    escapeHtml(c.category || 'Uncategorised') + ' <b>' + c.facts + '</b></span>'
  ).join('') + (restFacts > 0
    ? '<span class="chip"><span class="chip-swatch" aria-hidden="true" ' +
      'style="background:var(--border-strong)"></span>Other <b>' + restFacts + '</b></span>'
    : '');

  const lead = collection[0];
  const share = totalFacts ? Math.round((lead.facts / totalFacts) * 100) : 0;

  host.innerHTML =
    // The split bar is decoration over the chips below it: the chips carry
    // every name and number, so a screen reader is not asked to interpret a
    // row of coloured boxes.
    '<div class="split" aria-hidden="true">' + segments + '</div>' +
    '<div class="chip-row">' + chips + '</div>' +
    '<p class="panel-note">Largest is <b>' + escapeHtml(lead.category || 'Uncategorised') +
    '</b> at ' + lead.facts + ' facts — ' + share + '% of the collection.</p>';
}

function renderFeed(feed) {
  const host = document.getElementById('today-feed');
  if (!host) return;
  if (!feed.length) {
    host.innerHTML = '<p class="empty-state">No activity yet.</p>';
    return;
  }
  host.innerHTML = feed.map((e) =>
    '<div class="feed-item" data-reveal data-type="' + escapeHtml(e.type) + '">' +
    '<span class="feed-dot" aria-hidden="true"></span>' +
    '<span class="feed-time">' + escapeHtml(formatDateTime(e.at)) + '</span>' +
    '<span class="feed-type">' + escapeHtml(e.type) + '</span>' +
    '<span class="feed-title" title="' + escapeHtml(e.title || '') + '">' +
      escapeHtml(e.title || '') + '</span>' +
    '<span class="feed-detail">' + escapeHtml(e.detail || '') + '</span>' +
    '</div>'
  ).join('');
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
        maxBarThickness: 26,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        // The baseline stays: on a run of zero-review days there is no bar to
        // draw, and without a floor the chart reads as broken rather than empty.
        // Zero days are deliberately left blank - inventing a stub bar for a
        // zero would be a drawn lie.
        x: {
          grid: { display: false },
          border: { color: token('border') },
          ticks: { maxRotation: 0, autoSkip: true },
        },
        y: {
          beginAtZero: true,
          border: { display: false },
          grid: { color: token('border') },
          ticks: { precision: 0 },
        },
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
  renderTable('today-due', {
    columns: [
      { key: 'content', label: 'Fact' },
      { key: 'category', label: 'Category' },
      { key: 'countdown', label: 'Countdown', numeric: true },
    ],
    rows: data.dueForRefresh,
    emptyText: 'Nothing due.',
    sort: null,
    page: null,
  });
  renderCollection(data.collection || [], data.kpis.totalFacts);
  // After every child has its final markup: one pass stamps the stagger
  // indices and releases the reveal for the whole view at once.
  animateIn(document.getElementById('view-today'));
  return data;
}

export function invalidate() {
  cache = null;
}

export function showLoadError() {
  const message = '<p class="empty-state">Could not load today’s data.</p>';
  ['today-kpis', 'today-due', 'today-collection', 'today-feed', 'today-activity-table'].forEach((id) => {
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
