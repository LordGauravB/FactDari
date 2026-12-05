// Column charts on a band axis: the day-by-day history strip, months, and
// histograms. Bars are HTML in a CSS grid, so they stay crisp at any width
// and every band is its own hover target. One series, one colour.
//
// Interaction: hovering a band, or moving through bands with the arrow keys
// while the chart has focus, shows a readout (value first, then label).
// Every value is also in the chart's table twin.
import { h, nextId } from '../dom.js';
import { formatNumber } from '../lib/format.js';

const DENSE_TICKS = 8;

export function niceMax(max) {
  if (max <= 0) return 1;
  const exp = 10 ** Math.floor(Math.log10(max));
  for (const m of [1, 2, 2.5, 5, 10]) {
    if (m * exp >= max) return m * exp;
  }
  return 10 * exp;
}

/**
 * items: [{value, label, readout: [strong, ...lines]}]
 * options:
 *   label        accessible name of the chart
 *   height       plot height in px
 *   tone         'mark' | 'ai' | 'known'
 *   ticks        [{index, label}] along the bottom
 *   spans        [{from, to, label, kind}] brackets under the axis (inclusive indexes)
 *   yTicks       number of gridlines above zero (default 2)
 *   dense        many narrow bands (no gaps between bands)
 *   formatValue  axis label formatter
 *   labels       print each value above its column (few bands only)
 *   formatLabel  value label formatter (defaults to formatValue)
 */
export function columnChart(items, {
  label, height = 120, tone = 'mark', ticks = [], spans = [], yTicks = 2, dense = false,
  labels = false, formatValue = (v) => formatNumber(v), formatLabel = formatValue,
} = {}) {
  const n = items.length;
  const max = niceMax(Math.max(0, ...items.map((d) => d.value || 0)));
  const columns = `repeat(${n}, minmax(0, 1fr))`;

  const grid = gridlines(max, yTicks, formatValue);

  const plot = h('div', { class: `cc-plot ${dense ? 'is-dense' : ''}`, style: { 'grid-template-columns': columns } });
  const bands = items.map((d, i) => {
    const band = h('div', { class: 'cc-band', 'data-index': i, style: { '--v': d.value > 0 ? d.value / max : 0 } },
      labels && d.value > 0 ? h('span', { class: 'cc-value', 'aria-hidden': 'true', text: formatLabel(d.value) }) : null,
      d.value > 0 ? h('div', { class: 'cc-bar' }) : null);
    plot.append(band);
    return band;
  });

  const tooltip = h('div', { class: 'cc-tooltip', 'aria-hidden': 'true', hidden: true });
  const live = h('p', { class: 'visually-hidden', 'aria-live': 'polite' });
  const frame = h('div', { class: 'cc-frame', style: { '--plot-h': `${height}px` } }, grid, plot, tooltip);

  const below = [];
  if (ticks.length) below.push(tickRow(ticks, columns));
  if (spans.length) {
    const row = h('div', { class: 'cc-spans', 'aria-hidden': 'true', style: { 'grid-template-columns': columns } });
    for (const sp of spans) {
      row.append(h('div', { class: `cc-span is-${sp.kind || 'plain'}`, style: { 'grid-column': `${sp.from + 1} / ${sp.to + 2}` } },
        h('span', { text: sp.label })));
    }
    below.push(row);
  }

  const descId = nextId('cc');
  const chart = h('div', {
    class: `cc tone-${tone}`, tabindex: '0', role: 'group', 'aria-roledescription': 'chart',
    'aria-label': label, 'aria-describedby': descId,
  }, frame, ...below, live,
  h('p', { id: descId, class: 'visually-hidden', text: 'Use the left and right arrow keys to read each value.' }));

  let active = -1;
  function show(i, announce) {
    if (i < 0 || i >= n) return;
    if (active >= 0) bands[active].classList.remove('is-active');
    active = i;
    const band = bands[i];
    band.classList.add('is-active');
    const [strong, ...rest] = items[i].readout || [formatValue(items[i].value), items[i].label];
    tooltip.replaceChildren(h('strong', { text: strong }), ...rest.map((line) => h('span', { text: line })));
    tooltip.hidden = false;
    const fr = frame.getBoundingClientRect();
    const br = band.getBoundingClientRect();
    const tw = tooltip.offsetWidth;
    const x = Math.max(0, Math.min(br.left - fr.left + br.width / 2 - tw / 2, fr.width - tw));
    tooltip.style.setProperty('left', `${Math.round(x)}px`);
    if (announce) live.textContent = [strong, ...rest].join(', ');
  }
  function hide() {
    if (active >= 0) bands[active].classList.remove('is-active');
    active = -1;
    tooltip.hidden = true;
  }

  plot.addEventListener('pointermove', (e) => {
    const band = e.target.closest('.cc-band');
    if (band) show(Number(band.dataset.index), false);
  });
  plot.addEventListener('pointerleave', () => { if (document.activeElement !== chart) hide(); });
  chart.addEventListener('blur', hide);
  chart.addEventListener('focus', () => { if (active < 0) show(lastNonZero(items), true); });
  chart.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const step = e.shiftKey ? 7 : 1;
    let next = -1;
    if (e.key === 'ArrowRight') next = Math.min(n - 1, active + step);
    else if (e.key === 'ArrowLeft') next = Math.max(0, active - step);
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = n - 1;
    else if (e.key === 'Escape') { hide(); return; }
    if (next >= 0 && next !== active) {
      e.preventDefault();
      show(next, true);
    }
  });

  return chart;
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
 * Labels under the bands. align: 'start' and 'end' pin the edge labels,
 * 'center' centres a label on its band (categorical axes), and the default
 * centres it on the band's left edge (day and month boundaries).
 */
export function tickRow(ticks, columns) {
  // A label under every band (twelve-plus months) is "dense": on a narrow
  // chart the CSS shows every other one rather than shrinking the type.
  const dense = ticks.filter((t) => t.align === 'center').length > DENSE_TICKS;
  const row = h('div', { class: `cc-ticks${dense ? ' is-dense' : ''}`, 'aria-hidden': 'true', style: { 'grid-template-columns': columns } });
  for (const t of ticks) {
    row.append(h('span', { class: `cc-tick ${t.align ? `is-${t.align}` : ''}`, style: { 'grid-column': `${t.index + 1}` }, text: t.label }));
  }
  return row;
}

function lastNonZero(items) {
  for (let i = items.length - 1; i >= 0; i -= 1) if (items[i].value > 0) return i;
  return items.length - 1;
}
