// A step line on the same band axis as the column charts: one point per
// band, drawn through band centres, so ticks, hover and keyboard reading
// work exactly as they do on the columns. For running totals, which only
// move in steps.
import { h, s, nextId } from '../dom.js';
import { formatNumber } from '../lib/format.js';
import { niceMax, gridlines, tickRow } from './columns.js';

/**
 * points: [{value, label, readout: [strong, ...lines]}]
 * options: label, height, tone, ticks, yTicks, formatValue
 */
export function stepLine(points, {
  label, height = 160, tone = 'known', ticks = [], yTicks = 2, formatValue = (v) => formatNumber(v),
} = {}) {
  const n = points.length;
  const max = niceMax(Math.max(0, ...points.map((p) => p.value || 0)));
  const columns = `repeat(${n}, minmax(0, 1fr))`;
  const y = (v) => 100 - (Math.max(0, v || 0) / max) * 100;

  let d = '';
  points.forEach((p, i) => {
    if (i === 0) d += `M0 ${y(p.value)} H${i + 1}`;
    else d += ` V${y(p.value)} H${i + 1}`;
  });
  const area = `${d} V100 H0 Z`;

  const svg = s('svg', {
    class: 'sl-svg', viewBox: `0 0 ${Math.max(1, n)} 100`, preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false',
  },
  s('path', { class: 'sl-area', d: area }),
  s('path', { class: 'sl-line', d, 'vector-effect': 'non-scaling-stroke' }));

  const marker = h('div', { class: 'sl-marker', 'aria-hidden': 'true', hidden: true });
  const tooltip = h('div', { class: 'cc-tooltip', 'aria-hidden': 'true', hidden: true });
  const plot = h('div', { class: 'sl-plot' }, svg, marker);
  const frame = h('div', { class: 'cc-frame', style: { '--plot-h': `${height}px` } },
    gridlines(max, yTicks, formatValue), plot, tooltip);
  const live = h('p', { class: 'visually-hidden', 'aria-live': 'polite' });
  const descId = nextId('sl');
  const chart = h('div', {
    class: `cc sl tone-${tone}`, tabindex: '0', role: 'group', 'aria-roledescription': 'chart',
    'aria-label': label, 'aria-describedby': descId,
  }, frame, ticks.length ? tickRow(ticks, columns) : null, live,
  h('p', { id: descId, class: 'visually-hidden', text: 'Use the left and right arrow keys to read each value.' }));

  let active = -1;
  function show(i, announce) {
    if (i < 0 || i >= n) return;
    active = i;
    const fr = frame.getBoundingClientRect();
    const x = ((i + 0.5) / n) * fr.width;
    marker.hidden = false;
    marker.style.setProperty('left', `${x}px`);
    marker.style.setProperty('top', `${(y(points[i].value) / 100) * fr.height}px`);
    const [strong, ...rest] = points[i].readout || [formatValue(points[i].value), points[i].label];
    tooltip.replaceChildren(h('strong', { text: strong }), ...rest.map((line) => h('span', { text: line })));
    tooltip.hidden = false;
    const tw = tooltip.offsetWidth;
    tooltip.style.setProperty('left', `${Math.round(Math.max(0, Math.min(x - tw / 2, fr.width - tw)))}px`);
    if (announce) live.textContent = [strong, ...rest].join(', ');
  }
  function hide() {
    active = -1;
    marker.hidden = true;
    tooltip.hidden = true;
  }

  plot.addEventListener('pointermove', (e) => {
    const r = plot.getBoundingClientRect();
    show(Math.max(0, Math.min(n - 1, Math.floor(((e.clientX - r.left) / r.width) * n))), false);
  });
  plot.addEventListener('pointerleave', () => { if (document.activeElement !== chart) hide(); });
  chart.addEventListener('blur', hide);
  chart.addEventListener('focus', () => { if (active < 0) show(n - 1, true); });
  chart.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const step = e.shiftKey ? 30 : 1;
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
