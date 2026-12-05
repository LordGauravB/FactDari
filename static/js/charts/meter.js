// Meters: one ratio against its target. The figure is always printed beside
// the bar, so the bar never carries the number alone.
import { h } from '../dom.js';
import { formatNumber } from '../lib/format.js';

export function meter(current, target, { label, tone = 'mark', size = 'm' } = {}) {
  const share = target > 0 ? Math.max(0, Math.min(1, current / target)) : 0;
  return h('div', {
    class: `meter tone-${tone} size-${size}`, role: 'img',
    'aria-label': label || `${formatNumber(current)} of ${formatNumber(target)}`,
  }, h('div', { class: 'meter-fill', style: { '--v': share } }));
}

/**
 * Rows of name, figure and bar, bars aligned.
 * rows: [{name, current, next, chip}]
 */
export function meterList(rows) {
  return h('ol', { class: 'meter-list' }, rows.map((r) => h('li', { class: 'meter-row' },
    h('span', { class: 'meter-name', text: r.name }),
    h('span', { class: 'meter-figure' }, `${formatNumber(r.current)} of ${formatNumber(r.next)}`),
    r.chip ? h('span', { class: 'chip-next', text: r.chip }) : null,
    meter(r.current, r.next, { label: `${r.name}: ${formatNumber(r.current)} of ${formatNumber(r.next)}`, size: 's' }))));
}
