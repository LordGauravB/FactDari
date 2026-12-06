// Weekday by hour, Monday first, shaded in six steps of the Activity colour,
// light to dark. The four parts of the day are marked along the top, and the
// margins carry each weekday's total (right) and each hour's (below). Hover
// a cell, or move through them with the arrow keys once the chart has focus,
// to read its count. The table twin carries every number.
import { h, s, nextId } from '../dom.js';
import { dataTable } from '../ui/table.js';
import { WEEKDAY_SHORT } from '../lib/dates.js';
import { formatHour, formatNumber, plural } from '../lib/format.js';
import { matrixTotals } from '../lib/collection.js';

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

// The parts of the day, each with a drawn mark: a crescent moon, the sun
// rising, the sun high, the sun setting.
const PART_PATHS = {
  night: 'M13.9 9A6 6 0 1 1 7 2.1a5.5 5.5 0 0 0 6.9 6.9Z',
  morning: 'M1.5 12.5h13M4.5 12.5a3.5 3.5 0 0 1 7 0M8 2.5v4.2M6.2 4.3 8 2.5l1.8 1.8',
  afternoon: 'M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M3.4 12.6l1.1-1.1M11.5 4.5l1.1-1.1',
  evening: 'M1.5 12.5h13M4.5 12.5a3.5 3.5 0 0 1 7 0M8 2.5v4.2M6.2 4.9 8 6.7l1.8-1.8',
};

export const DAY_PARTS = [
  { key: 'night', label: 'Night', from: 0 },
  { key: 'morning', label: 'Morning', from: 6 },
  { key: 'afternoon', label: 'Afternoon', from: 12 },
  { key: 'evening', label: 'Evening', from: 18 },
];

function partGlyph(key) {
  return s('svg', { class: 'glyph glyph-part', width: 16, height: 16, viewBox: '0 0 16 16', 'aria-hidden': 'true', focusable: 'false' },
    key === 'afternoon' ? s('circle', { cx: 8, cy: 8, r: 3, fill: 'none', 'stroke-width': 1.5 }) : null,
    s('path', { d: PART_PATHS[key], fill: 'none', 'stroke-width': 1.5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}

/** Views in each part of the day: [{key, label, from, to, total}]. */
export function partTotals(byHour) {
  return DAY_PARTS.map((p) => ({
    ...p,
    to: p.from + 6,
    total: byHour.slice(p.from, p.from + 6).reduce((a, b) => a + b, 0),
  }));
}

export function heatmap(matrix, { label, unit = 'fact viewed', unitPlural = 'facts viewed' } = {}) {
  const rows = matrix.length;
  const cols = matrix[0]?.length || 0;
  const max = Math.max(0, ...matrix.flat());
  const { byDay, byHour } = matrixTotals(matrix);
  const dayMax = Math.max(1, ...byDay);
  const hourMax = Math.max(1, ...byHour);
  const cells = [];

  const grid = h('div', { class: 'hm-grid', 'aria-hidden': 'true' });
  // Row 1: the parts of the day, each over its six hours.
  grid.append(h('span', { class: 'hm-corner' }));
  if (cols === 24) {
    for (const p of partTotals(byHour)) {
      grid.append(h('span', { class: `hm-part is-${p.key}`, style: { 'grid-column': `${p.from + 2} / span 6` } },
        partGlyph(p.key), h('span', { class: 'hm-part-name', text: p.label }),
        h('span', { class: 'hm-part-total', text: formatNumber(p.total) })));
    }
  } else {
    grid.append(h('span', { style: { 'grid-column': `2 / span ${cols}` } }));
  }
  grid.append(h('span', { class: 'hm-corner' }));
  // Row 2: hour labels, and the margin's heading.
  grid.append(h('span', { class: 'hm-corner' }));
  for (let c = 0; c < cols; c += 1) {
    grid.append(h('span', { class: `hm-hour${c % 6 === 0 ? ' is-major' : ''}`, text: HOUR_TICKS.includes(c) ? formatHour(c) : '' }));
  }
  grid.append(h('span', { class: 'hm-total-head', text: 'Each day' }));
  // The days, each ending in its total.
  matrix.forEach((row, r) => {
    grid.append(h('span', { class: 'hm-day', text: WEEKDAY_SHORT[r] }));
    cells[r] = row.map((value, c) => {
      const cell = h('span', {
        class: `hm-cell heat-${heatStep(value, max)}${c % 6 === 0 && c ? ' is-part-start' : ''}`,
        'data-r': r, 'data-c': c,
      });
      grid.append(cell);
      return cell;
    });
    grid.append(h('span', { class: 'hm-total' },
      h('span', { class: 'hm-total-bar', style: { '--v': (byDay[r] / dayMax).toFixed(3) } }),
      h('span', { class: 'hm-total-n', text: formatNumber(byDay[r]) })));
  });
  // The hours' totals, as small columns under each hour.
  grid.append(h('span', { class: 'hm-day hm-hours-head', text: 'Each hour' }));
  for (let c = 0; c < cols; c += 1) {
    grid.append(h('span', { class: 'hm-col' },
      h('span', { class: 'hm-col-bar', style: { '--v': (byHour[c] / hourMax).toFixed(3) } })));
  }
  grid.append(h('span', { class: 'hm-corner' }));

  const step = max / (HEAT_STEPS - 1);
  const legend = h('div', { class: 'hm-legend', 'aria-hidden': 'true' },
    h('span', { text: 'None' }),
    Array.from({ length: HEAT_STEPS }, (_, i) => h('span', { class: `hm-swatch heat-${i + 1}` })),
    h('span', { text: `Up to ${formatNumber(max)} in an hour` }),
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
    if (e.key === 'ArrowRight' && at.c < cols - 1) next = { r: at.r, c: at.c + 1 };
    else if (e.key === 'ArrowLeft' && at.c > 0) next = { r: at.r, c: at.c - 1 };
    else if (e.key === 'ArrowDown' && at.r < rows - 1) next = { r: at.r + 1, c: at.c };
    else if (e.key === 'ArrowUp' && at.r > 0) next = { r: at.r - 1, c: at.c };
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

/** Weekday rows, hour columns: the heatmap's numbers, with both margins' totals. */
export function heatmapTable(matrix, caption) {
  const cols = matrix[0]?.length || 0;
  const columns = [{ key: 'day', label: 'Day', sortable: false }];
  for (let c = 0; c < cols; c += 1) {
    columns.push({ key: `h${c}`, label: formatHour(c), type: 'number', sortable: false, render: (r) => formatNumber(r[`h${c}`]) });
  }
  columns.push({ key: 'total', label: 'Total', type: 'number', sortable: false, render: (r) => formatNumber(r.total) });
  const rows = matrix.map((row, r) => {
    const out = { day: DAY_NAMES[r], total: row.reduce((a, b) => a + b, 0) };
    row.forEach((v, c) => { out[`h${c}`] = v; });
    return out;
  });
  const { byHour } = matrixTotals(matrix);
  const all = { day: 'Every day', total: byHour.reduce((a, b) => a + b, 0) };
  byHour.forEach((v, c) => { all[`h${c}`] = v; });
  rows.push(all);
  return dataTable({ caption, columns, rows, className: 'is-compact' });
}
