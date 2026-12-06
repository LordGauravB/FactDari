// Unit columns: one square per thing (a session), stacked in columns by bin
// (how long it lasted), so every one is there to point at. A filled square
// is the usual case; a hollow one marks something different about it (a
// session that ended by timing out). Every square is an option of one
// listbox: hover it, or move through them with the arrow keys, to read it.
import { h, nextId } from '../dom.js';
import { wireListbox, rowMove } from '../ui/listbox.js';
import { formatNumber } from '../lib/format.js';

/**
 * bins: [{label, units: [{name, card, hollow}]}]
 *   name    the square's accessible name
 *   card()  builds its detail card
 *   hollow  draw it outlined rather than filled
 * options: label (the chart's accessible name), tone ('activity'), start
 *   (the index focus lands on first)
 */
export function unitColumns(bins, { label, tone = 'activity', start = 0 } = {}) {
  const listId = nextId('units');
  const chart = h('div', {
    id: listId, class: `units tone-${tone}`, role: 'listbox', tabindex: '0',
    'aria-label': label, 'aria-roledescription': 'chart', 'aria-orientation': 'horizontal',
    style: { '--n': bins.length },
  });
  const entries = [];
  for (const bin of bins) {
    const stack = h('div', { class: 'units-stack' });
    for (const u of bin.units) {
      const cell = h('span', {
        id: `${listId}-${entries.length}`, class: `unit${u.hollow ? ' is-hollow' : ''}`,
        role: 'option', 'aria-selected': 'false', 'aria-label': u.name, 'data-i': entries.length,
      });
      stack.append(cell);
      entries.push({ cell, card: u.card });
    }
    const filled = bin.units.length > 0;
    chart.append(h('div', {
      class: `units-bin${filled ? '' : ' is-empty'}`,
      role: filled ? 'group' : null,
      'aria-label': filled ? `${bin.label}: ${formatNumber(bin.units.length)}` : null,
    },
      h('span', { class: 'units-count', 'aria-hidden': 'true', text: bin.units.length ? formatNumber(bin.units.length) : '' }),
      stack,
      h('span', { class: 'units-label', 'aria-hidden': 'true', text: bin.label })));
  }
  wireListbox(chart, entries, { move: rowMove(entries.length), start: () => Math.min(start, entries.length - 1) });
  return chart;
}
