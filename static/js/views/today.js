import { fetchJson } from '../api.js';
import { registerChart, token } from '../charts.js';
import { escapeHtml, formatDate } from '../format.js';

let cache = null;

function kpi(label, value, delta) {
  return (
    '<div class="kpi">' +
    '<div class="kpi-label">' + escapeHtml(label) + '</div>' +
    '<div class="kpi-value">' + escapeHtml(String(value)) + '</div>' +
    (delta ? '<div class="kpi-delta">' + escapeHtml(delta) + '</div>' : '') +
    '</div>'
  );
}

function renderKpis(kpis) {
  const host = document.getElementById('today-kpis');
  if (!host) return;
  host.innerHTML = [
    kpi('Streak', kpis.streak, 'best ' + kpis.longestStreak),
    kpi('Reviewed today', kpis.viewedToday),
    kpi('Known', kpis.known),
    kpi('Level', kpis.level, kpis.xpIntoLevel + ' / ' + kpis.xpForLevel + ' XP'),
  ].join('');
}

function renderActivity(activity) {
  const canvas = document.getElementById('today-activity');
  if (!canvas || typeof Chart === 'undefined') return;
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: activity.map((d) => formatDate(d.date)),
      datasets: [{
        label: 'Reviews',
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
  return data;
}

export function invalidate() {
  cache = null;
}
