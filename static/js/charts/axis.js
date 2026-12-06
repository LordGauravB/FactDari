// The step line's axis: a round maximum, gridlines with their labels, and a
// row of tick labels under the bands, kept from overlapping at any width.
import { h } from '../dom.js';
import { formatDate } from '../lib/format.js';
import { parseDay, MONTH_SHORT } from '../lib/dates.js';

const EDGE_CLEARANCE = 18; // days kept free of month labels next to the end labels
const TICK_GAP = 8;        // px between two labels before the second one gives way

// Round tops, in tenths of a power of ten: 1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8.
const ROUND_TENTHS = [10, 12, 15, 20, 25, 30, 40, 50, 60, 80];

/**
 * The axis top for counts: the next round number at or above max that
 * splits into `parts` whole numbers, since every gridline is labelled. So
 * 104 tops out at 120 (0, 60, 120), not 200, and 15 at 20, never 7.5.
 */
export function niceMax(max, parts = 2) {
  if (!(max > 0)) return parts;
  const exp = 10 ** Math.floor(Math.log10(max));
  for (const scale of [exp, exp * 10]) {
    for (const tenths of ROUND_TENTHS) {
      const top = (tenths * scale) / 10;
      if (top >= max && Number.isInteger(top / parts)) return top;
    }
  }
  return parts * Math.ceil(max / parts);
}

/** Gridlines with y-axis labels, zero line last. */
export function gridlines(max, yTicks, formatValue) {
  const grid = h('div', { class: 'cc-gridlines', 'aria-hidden': 'true' });
  for (let i = yTicks; i >= 0; i -= 1) {
    grid.append(h('div', { class: 'cc-gridline', style: { '--y': i / yTicks } },
      h('span', { class: 'cc-ylabel', text: formatValue((max * i) / yTicks) })));
  }
  return grid;
}

/**
 * Hide every label that would touch one already placed: the two end labels
 * first, then the rest from left to right. Measured after layout, so it
 * holds at any width; the readout and the table name every day.
 */
function declutter(row) {
  const ticks = [...row.children];
  const isEnd = (t) => t.classList.contains('is-start') || t.classList.contains('is-end');
  for (const t of ticks) t.classList.remove('is-crowded');
  const placed = ticks.filter(isEnd).map((t) => t.getBoundingClientRect());
  for (const t of ticks.filter((x) => !isEnd(x))) {
    const r = t.getBoundingClientRect();
    if (placed.some((p) => r.left < p.right + TICK_GAP && r.right > p.left - TICK_GAP)) t.classList.add('is-crowded');
    else placed.push(r);
  }
}

/**
 * Labels under the bands. align: 'start' and 'end' pin the edge labels;
 * any other label is centred on its band's left edge (a day or month
 * boundary).
 */
export function tickRow(ticks, columns) {
  const row = h('div', { class: 'cc-ticks', 'aria-hidden': 'true', style: { 'grid-template-columns': columns } });
  for (const t of ticks) {
    row.append(h('span', { class: `cc-tick${t.align ? ` is-${t.align}` : ''}`, style: { 'grid-column': `${t.index + 1}` }, text: t.label }));
  }
  // Runs once the row is laid out, and again whenever its width changes.
  new ResizeObserver(() => declutter(row)).observe(row);
  return row;
}

/**
 * Ticks for a run of consecutive days: the first and last day in full, and
 * each month start in between (with its year in January), kept clear of the
 * end labels.
 */
export function dayTicks(dates) {
  const n = dates.length;
  const ticks = [];
  if (!n) return ticks;
  ticks.push({ index: 0, label: formatDate(dates[0]), align: 'start' });
  dates.forEach((date, i) => {
    const p = parseDay(date);
    if (p && p.day === 1 && i > EDGE_CLEARANCE && i < n - EDGE_CLEARANCE) {
      ticks.push({ index: i, label: p.month === 1 ? `${MONTH_SHORT[0]} ${p.year}` : MONTH_SHORT[p.month - 1] });
    }
  });
  if (n > 1) ticks.push({ index: n - 1, label: formatDate(dates[n - 1]), align: 'end' });
  return ticks;
}
