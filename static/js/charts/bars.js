// Ranked bars: one row per item, name on the left, the bar, and the figure
// printed at the end of every row, so nothing depends on hovering. A row
// for a category wears that category's poster colour and symbol.
import { h } from '../dom.js';
import { formatNumber } from '../lib/format.js';

/**
 * rows: [{label, value, display, note, hue, symbol}]
 *   hue, symbol  a category's colour (1..16) and its symbol, shown as a chip
 * options: label (accessible name), tone ('mark' | 'ai' | 'known' | 'activity'), max
 */
export function barList(rows, { label, tone = 'mark', max, formatValue = (v) => formatNumber(v) } = {}) {
  const top = max ?? Math.max(0, ...rows.map((r) => r.value || 0));
  return h('ol', { class: `bar-list tone-${tone}`, 'aria-label': label },
    rows.map((r) => h('li', { class: 'bar-row', 'data-hue': r.hue ?? null },
      h('span', { class: 'bar-label' },
        r.symbol ? h('span', { class: 'card-symbol', 'aria-hidden': 'true', text: r.symbol }) : null,
        h('span', { class: 'bar-name', text: r.label })),
      h('span', { class: 'bar-track', 'aria-hidden': 'true' },
        h('span', { class: 'bar-fill', style: { '--v': top > 0 ? Math.max(0, r.value || 0) / top : 0 } })),
      h('span', { class: 'bar-value' }, r.display ?? formatValue(r.value),
        r.note ? h('span', { class: 'bar-note', text: ` ${r.note}` }) : null))));
}
