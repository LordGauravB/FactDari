// A row of beakers: one tile per bin or month, filled from the bottom to its
// share of the fullest and with its figure printed inside, the way an
// element tile fills to the share you know. An empty beaker is an empty
// glass in a hairline outline; a gap (facts never seen) is dashed.
// Where the row is too narrow for its figures (a phone), the beakers lie
// down: one bar each, filled from the left, read with Up and Down.
// Every beaker is an option of one listbox: hover it, or move along the row
// with the arrow keys, to read it. The table twin carries every number.
import { h, nextId } from '../dom.js';
import { wireListbox, rowMove } from '../ui/listbox.js';
import { formatNumber } from '../lib/format.js';

const STANDING_MIN = 72; // px a standing beaker needs for its figure

/**
 * items: [{value, label, display, readout, flag, gap}]
 *   value    what the fill shows
 *   label    printed under the beaker ('4–6 s', 'Dec')
 *   display  the figure printed inside (defaults to the value)
 *   readout  [strong, ...lines]: the card, and the option's name
 *   flag     a short note pinned above this beaker ('Median')
 *   gap      draw as a gap even when not empty (facts never seen)
 * options: label (the chart's accessible name), tone ('activity' | 'ai' | 'known')
 */
export function beakerRow(items, { label, tone = 'activity' } = {}) {
  const max = Math.max(0, ...items.map((d) => d.value || 0));
  const listId = nextId('beakers');
  const row = h('div', {
    id: listId, class: `beakers tone-${tone}`, role: 'listbox', tabindex: '0',
    'aria-label': label, 'aria-roledescription': 'chart', 'aria-orientation': 'horizontal',
    style: { '--n': items.length },
  });
  let peak = 0;
  const entries = items.map((d, i) => {
    const value = Math.max(0, d.value || 0);
    if (value > (items[peak].value || 0)) peak = i;
    const [strong, ...lines] = d.readout || [formatNumber(value), d.label];
    const classes = ['beaker'];
    if (!value) classes.push('is-empty');
    if (d.gap) classes.push('is-gap');
    if (d.flag) classes.push('is-flagged');
    const cell = h('div', {
      id: `${listId}-${i}`, class: classes.join(' '), role: 'option', 'aria-selected': 'false',
      'aria-label': [strong, ...lines].join(', '), 'data-i': i,
    },
    d.flag ? h('span', { class: 'beaker-flag', 'aria-hidden': 'true', text: d.flag }) : null,
    h('span', { class: 'beaker-glass', 'aria-hidden': 'true', style: { '--v': max > 0 ? (value / max).toFixed(3) : 0 } },
      h('span', { class: 'beaker-value', text: d.display ?? formatNumber(value) })),
    h('span', { class: 'beaker-label', 'aria-hidden': 'true', text: d.label }));
    row.append(cell);
    return {
      cell,
      card: () => h('div', { class: 'card-body' },
        h('p', { class: 'card-title', text: strong }),
        lines.map((line) => h('p', { class: 'card-line', text: line }))),
    };
  });
  const lying = () => row.classList.contains('is-lying');
  wireListbox(row, entries, { move: rowMove(entries.length, { vertical: lying }), start: () => peak });
  // Measured, so it holds for any count at any width. Lying down changes the
  // row's height, never its width, so this settles at once.
  new ResizeObserver(([entry]) => {
    const width = entry.contentBoxSize?.[0]?.inlineSize ?? entry.contentRect.width;
    if (!width) return;
    const lie = width / Math.max(1, items.length) < STANDING_MIN;
    row.classList.toggle('is-lying', lie);
    row.setAttribute('aria-orientation', lie ? 'vertical' : 'horizontal');
  }).observe(row);
  return row;
}
