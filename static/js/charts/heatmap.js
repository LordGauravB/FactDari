// Weekday by hour, Monday first, shaded in six steps of one hue. Hover a
// cell, or move through them with the arrow keys once the chart has focus,
// to read its count. The table twin carries every number.
import { h, nextId } from '../dom.js';
import { dataTable } from '../ui/table.js';
import { WEEKDAY_SHORT } from '../lib/dates.js';
import { formatHour, formatNumber, plural } from '../lib/format.js';

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const HOUR_TICKS = [0, 3, 6, 9, 12, 15, 18, 21];
export const HEAT_STEPS = 6;

/** Step 1 is zero; steps 2..6 split (0, max] evenly. */
export function heatStep(value, max) {
  if (!value || max <= 0) return 1;
  return Math.min(HEAT_STEPS, 2 + Math.floor(((value / max) * (HEAT_STEPS - 1)) - 1e-9));
}

function hourRange(hour) {
  return `${formatHour(hour)} to ${formatHour((hour + 1) % 24)}`;
}

export function heatmap(matrix, { label, unit = 'fact viewed', unitPlural = 'facts viewed' } = {}) {
  const rows = matrix.length;
  const cols = matrix[0]?.length || 0;
  const max = Math.max(0, ...matrix.flat());
  const cells = [];

  const grid = h('div', { class: 'hm-grid', 'aria-hidden': 'true' });
  grid.append(h('span', { class: 'hm-corner' }));
  for (let c = 0; c < cols; c += 1) {
    grid.append(h('span', { class: 'hm-hour', text: HOUR_TICKS.includes(c) ? formatHour(c) : '' }));
  }
  matrix.forEach((row, r) => {
    grid.append(h('span', { class: 'hm-day', text: WEEKDAY_SHORT[r] }));
    cells[r] = row.map((value, c) => {
      const cell = h('span', { class: `hm-cell heat-${heatStep(value, max)}`, 'data-r': r, 'data-c': c });
      grid.append(cell);
      return cell;
    });
  });

  const step = max / (HEAT_STEPS - 1);
  const legend = h('div', { class: 'hm-legend', 'aria-hidden': 'true' },
    h('span', { text: 'None' }),
    Array.from({ length: HEAT_STEPS }, (_, i) => h('span', { class: `hm-swatch heat-${i + 1}` })),
    h('span', { text: `Up to ${formatNumber(max)}` }),
    max > 0 ? h('span', { class: 'hm-legend-note', text: `Each step is about ${formatNumber(Math.max(1, Math.round(step)))} more` }) : null);

  const tooltip = h('div', { class: 'cc-tooltip hm-tooltip', 'aria-hidden': 'true', hidden: true });
  const live = h('p', { class: 'visually-hidden', 'aria-live': 'polite' });
  const frame = h('div', { class: 'hm-frame' }, grid, tooltip);
  const descId = nextId('hm');
  const chart = h('div', {
    class: 'hm', tabindex: '0', role: 'group', 'aria-roledescription': 'chart',
    'aria-label': label, 'aria-describedby': descId,
  }, frame, legend, live,
  h('p', { id: descId, class: 'visually-hidden', text: 'Use the arrow keys to move between weekdays and hours.' }));

  let active = null;
  function show(r, c, announce) {
    if (r < 0 || r >= rows || c < 0 || c >= cols) return;
    if (active) cells[active.r][active.c].classList.remove('is-active');
    active = { r, c };
    const cell = cells[r][c];
    cell.classList.add('is-active');
    const value = matrix[r][c];
    const first = value ? plural(value, unit, unitPlural) : `No ${unitPlural}`;
    const second = `${DAY_NAMES[r]}, ${hourRange(c)}`;
    tooltip.replaceChildren(h('strong', { text: first }), h('span', { text: second }));
    tooltip.hidden = false;
    const fr = frame.getBoundingClientRect();
    const cr = cell.getBoundingClientRect();
    const tw = tooltip.offsetWidth;
    const x = Math.max(0, Math.min(cr.left - fr.left + cr.width / 2 - tw / 2, fr.width - tw));
    tooltip.style.setProperty('left', `${Math.round(x)}px`);
    tooltip.style.setProperty('top', `${Math.round(cr.top - fr.top)}px`);
    if (announce) live.textContent = `${first}, ${second}`;
  }
  function hide() {
    if (active) cells[active.r][active.c].classList.remove('is-active');
    active = null;
    tooltip.hidden = true;
  }

  grid.addEventListener('pointermove', (e) => {
    const cell = e.target.closest('.hm-cell');
    if (cell) show(Number(cell.dataset.r), Number(cell.dataset.c), false);
  });
  grid.addEventListener('pointerleave', () => { if (document.activeElement !== chart) hide(); });
  chart.addEventListener('blur', hide);
  chart.addEventListener('focus', () => {
    if (active) return;
    let best = { r: 0, c: 0, v: -1 };
    matrix.forEach((row, r) => row.forEach((v, c) => { if (v > best.v) best = { r, c, v }; }));
    show(best.r, best.c, true);
  });
  chart.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const at = active || { r: 0, c: 0 };
    let next = null;
    if (e.key === 'ArrowRight') next = { r: at.r, c: Math.min(cols - 1, at.c + 1) };
    else if (e.key === 'ArrowLeft') next = { r: at.r, c: Math.max(0, at.c - 1) };
    else if (e.key === 'ArrowDown') next = { r: Math.min(rows - 1, at.r + 1), c: at.c };
    else if (e.key === 'ArrowUp') next = { r: Math.max(0, at.r - 1), c: at.c };
    else if (e.key === 'Home') next = { r: at.r, c: 0 };
    else if (e.key === 'End') next = { r: at.r, c: cols - 1 };
    else if (e.key === 'Escape') { hide(); return; }
    if (next) {
      e.preventDefault();
      show(next.r, next.c, true);
    }
  });

  return chart;
}

/** Weekday rows, hour columns: the heatmap's numbers. */
export function heatmapTable(matrix, caption) {
  const columns = [{ key: 'day', label: 'Day', sortable: false }];
  for (let c = 0; c < (matrix[0]?.length || 0); c += 1) {
    columns.push({ key: `h${c}`, label: formatHour(c), type: 'number', sortable: false, render: (r) => formatNumber(r[`h${c}`]) });
  }
  columns.push({ key: 'total', label: 'Total', type: 'number', sortable: false, render: (r) => formatNumber(r.total) });
  const rows = matrix.map((row, r) => {
    const out = { day: DAY_NAMES[r], total: row.reduce((a, b) => a + b, 0) };
    row.forEach((v, c) => { out[`h${c}`] = v; });
    return out;
  });
  return dataTable({ caption, columns, rows, className: 'is-compact' });
}
