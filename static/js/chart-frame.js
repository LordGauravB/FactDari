import { escapeHtml } from './format.js';

// A bounded host for a chart, with the accessible-name pattern baked in so no
// chart can ship without one. Chart.js with responsive + maintainAspectRatio
// false needs a parent of known height, or it grows on every resize tick.
export function chartFrame({ id, label, height = 220 }) {
  return (
    '<div class="chart-frame" style="height:' + Number(height) + 'px">' +
    '<canvas id="' + escapeHtml(id) + '" role="img" aria-label="' + escapeHtml(label) + '"></canvas>' +
    '</div>' +
    '<div class="visually-hidden" id="' + escapeHtml(id) + '-table"></div>'
  );
}

// Screen readers get the numbers, not an opaque image.
export function setChartFallback(id, headers, rows, caption) {
  const host = document.getElementById(id + '-table');
  if (!host) return;
  const head = headers.map((h) => '<th>' + escapeHtml(h) + '</th>').join('');
  const body = rows.map((r) =>
    '<tr>' + r.map((cell) => '<td>' + escapeHtml(String(cell)) + '</td>').join('') + '</tr>'
  ).join('');
  host.innerHTML =
    '<table><caption>' + escapeHtml(caption) + '</caption>' +
    '<thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}
