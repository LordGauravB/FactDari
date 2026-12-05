// Ranked bars: one row per item, name on the left, the bar, and the figure
// printed at the end of every row, so nothing depends on hovering.
import { h } from '../dom.js';
import { formatNumber } from '../lib/format.js';

/**
 * rows: [{label, value, display, note}]
 * options: label (accessible name), tone ('mark' | 'ai' | 'known'), max
 */
export function barList(rows, { label, tone = 'mark', max, formatValue = (v) => formatNumber(v) } = {}) {
  const top = max ?? Math.max(0, ...rows.map((r) => r.value || 0));
  return h('ol', { class: `bar-list tone-${tone}`, 'aria-label': label },
    rows.map((r) => h('li', { class: 'bar-row' },
      h('span', { class: 'bar-label', text: r.label }),
      h('span', { class: 'bar-track', 'aria-hidden': 'true' },
        h('span', { class: 'bar-fill', style: { '--v': top > 0 ? Math.max(0, r.value || 0) / top : 0 } })),
      h('span', { class: 'bar-value' }, r.display ?? formatValue(r.value),
        r.note ? h('span', { class: 'bar-note', text: ` ${r.note}` }) : null))));
}
