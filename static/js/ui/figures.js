// Figure tiles: a page's headline numbers drawn as elements on the chart, in
// the category tiles' own vocabulary: a poster-colour ground, a strong
// border, square corners. Where the figure is a share of something, a meter
// on its own line at the tile's foot fills to it, exactly, and never runs
// through the words. The figure stands where a tile's symbol would; what it
// counts is written beside it in words.
import { h, keepDates } from '../dom.js';

const quiet = (text) => h('span', { class: 'visually-hidden', text });

/**
 * tiles: [{label, figure, unit, note, tone, share, glyph, count}]
 *   label   what it counts, top left ('Best run')
 *   figure  the figure as text ('14')
 *   unit    the line under the figure ('days in a row')
 *   note    small print ('22-12-2025 to 04-01-2026')
 *   tone    'activity' | 'next' | 'ai' | 'known'
 *   share   0..1 fills the meter at the tile's foot; leave it out for none
 *   glyph   a drawn mark for the top right (a gold star, a dashed box)
 *   count   true to count the figure up when the page opens
 * options: label (the list's accessible name), size ('l' | 's')
 *
 * The list sits in a frame it measures, so it can choose its columns by its
 * tile count and never leave one tile alone on a row (components.css).
 */
export function figureTiles(tiles, { label, size = 'l' } = {}) {
  return h('div', { class: `figures-frame size-${size}` },
    h('ul', { class: `figures size-${size} count-${tiles.length}`, 'aria-label': label },
      tiles.map((t, i) => {
        const hasShare = typeof t.share === 'number' && Number.isFinite(t.share);
        return h('li', {
          class: `figure tone-${t.tone || 'activity'}`,
          style: { '--i': i, '--share': hasShare ? Math.max(0, Math.min(1, t.share)).toFixed(3) : 0 },
        },
        h('span', { class: 'figure-label' }, t.label, quiet(':')),
        t.glyph ? h('span', { class: 'figure-glyph', 'aria-hidden': 'true' }, t.glyph) : null,
        h('span', { class: 'figure-value', 'data-count': t.count ? true : null, text: t.figure }),
        // The tile's own foot, always there (it holds the tile's bottom
        // padding in the shared rows): the unit, the small print, the meter.
        h('span', { class: 'figure-foot' },
          t.unit ? h('span', { class: 'figure-unit' }, keepDates(t.unit)) : null,
          t.note ? h('span', { class: 'figure-note' }, quiet('. '), keepDates(t.note)) : null,
          // The meter draws what the words already say, so it stays silent.
          hasShare ? h('span', { class: 'figure-meter', 'aria-hidden': 'true' }, h('span', { class: 'figure-meter-fill' })) : null));
      })));
}
