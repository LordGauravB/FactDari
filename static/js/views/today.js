import { fetchJson } from '../api.js';
import { escapeHtml } from '../format.js';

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

export async function renderToday() {
  const data = cache || (cache = await fetchJson('/api/today'));
  renderKpis(data.kpis);
  return data;
}

export function invalidate() {
  cache = null;
}
