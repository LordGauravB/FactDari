import { fetchJson } from '../api.js';
import { formatDate } from '../format.js';
import { registerChart, token } from '../charts.js';
import { chartFrame, setChartFallback } from '../chart-frame.js';

let currentRange = '30d';

function renderKnowledge(rows) {
  const host = document.getElementById('progress-knowledge');
  if (!host) return;
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">Nothing learned in this range yet.</p>';
    return;
  }
  const total = rows.reduce((sum, r) => sum + r.known, 0);
  host.innerHTML = chartFrame({
    id: 'progress-knowledge-chart',
    label: 'Facts marked known per day, ' + total + ' total in this range',
    height: 220,
  });
  const canvas = document.getElementById('progress-knowledge-chart');
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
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

export async function renderProgress(range) {
  currentRange = range || currentRange;
  const data = await fetchJson('/api/progress?range=' + encodeURIComponent(currentRange));
  renderKnowledge(data.knowledge);
  return data;
}

export function initRange() {
  const group = document.getElementById('progress-range');
  if (!group) return;
  group.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-range]');
    if (!button) return;
    if (button.dataset.range === currentRange) return;   // already showing this range - no refetch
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
      const host = document.getElementById('progress-knowledge');
      if (host) host.innerHTML = '<p class="empty-state">Could not load that range.</p>';
    });
  });
}
