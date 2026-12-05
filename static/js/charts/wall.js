// The wall chart: every fact as one cell, in category blocks that follow the
// tiles' order, symbols and poster colours. Known cells are coloured in with
// their category's colour, seen cells are outlined in it, and never-seen
// cells are dashed empty slots.
//
// Keyboard: the wall is one listbox (one tab stop). Arrow keys move through
// the cells (up and down by the block's row), Page Up and Page Down jump
// between categories, Home and End go to the first and last fact. The
// active cell's detail card opens as you move, and closes on Escape.
import { h, nextId } from '../dom.js';
import { showCard, hideCard, hideSoon } from '../ui/hovercard.js';
import { formatDateTime, formatNumber, plural } from '../lib/format.js';

const STATE_LABEL = { known: 'Known', seen: 'Seen', unseen: 'Never seen' };
const TEXT_CHARS = 140; // /api/collection sends the first 140 characters

function clip(text) {
  const s = String(text || '');
  return s.length >= TEXT_CHARS ? `${s.trimEnd()}…` : s;
}

function factCard(fact, category) {
  const row = (term, value) => [h('dt', { text: term }), h('dd', { text: value })];
  return h('div', { class: 'card-body' },
    h('p', { class: 'card-title' }, h('span', { class: 'card-symbol', 'data-hue': category.hue, text: category.symbol }), category.category),
    h('p', { class: 'card-text', text: clip(fact.text) }),
    h('dl', { class: 'card-facts' },
      row('State', STATE_LABEL[fact.state] || fact.state),
      row('Reviews', formatNumber(fact.reviews)),
      row('Last seen', fact.lastSeen ? formatDateTime(fact.lastSeen) : 'Never'),
      row('Questions', formatNumber(fact.questions)),
      fact.favourite ? row('Favourite', 'Yes') : null));
}

function cellName(fact) {
  const parts = [STATE_LABEL[fact.state] || fact.state];
  if (fact.favourite) parts.push('favourite');
  parts.push(plural(fact.reviews, 'review'));
  return `${parts.join(', ')}: ${fact.text || ''}`;
}

/**
 * categories: tile models in display order ({id, category, symbol, facts, known, neverSeen}).
 * facts: /api/collection rows, already sorted by category then state.
 * target: a category id to mark and scroll to, or null.
 */
export function wallChart(categories, facts, { target = null } = {}) {
  const byCategory = new Map(categories.map((c) => [c.id, []]));
  for (const f of facts) byCategory.get(f.categoryId)?.push(f);

  const order = [];        // flat list of {cell, fact, category, block}
  const blocks = [];
  const listId = nextId('wall');
  const wall = h('div', {
    id: listId, class: 'wall', role: 'listbox', tabindex: '0',
    'aria-label': `Every fact, in ${plural(categories.length, 'category', 'categories')}`,
    'aria-roledescription': 'wall chart',
  });

  for (const c of categories) {
    const list = byCategory.get(c.id) || [];
    const counts = { known: 0, seen: 0, unseen: 0 };
    list.forEach((f) => { counts[f.state] = (counts[f.state] || 0) + 1; });
    const cells = h('div', { class: 'wall-cells' });
    const block = h('div', {
      class: `wall-block ${c.id === target ? 'is-target' : ''}`.trim(),
      role: 'group',
      'aria-label': `${c.category}: ${plural(list.length, 'fact')}, ${formatNumber(counts.known)} known, ${formatNumber(counts.unseen)} never seen`,
      'data-category': c.id,
      'data-hue': c.hue,
    },
    h('p', { class: 'wall-head', 'aria-hidden': 'true' },
      h('span', { class: 'wall-symbol', text: c.symbol }),
      h('span', { class: 'wall-name', text: c.category }),
      h('span', { class: 'wall-count', text: formatNumber(list.length) })),
    cells);
    const blockIndex = blocks.length;
    blocks.push({ block, cells, start: order.length, end: order.length + list.length - 1 });
    for (const f of list) {
      const cell = h('span', {
        id: `${listId}-f${f.id}`,
        class: `cell is-${f.state} ${f.favourite ? 'is-favourite' : ''}`.trim(),
        role: 'option',
        'aria-selected': 'false',
        'aria-label': cellName(f),
        'data-i': order.length,
      });
      cells.append(cell);
      order.push({ cell, fact: f, category: c, blockIndex });
    }
    wall.append(block);
  }

  let active = -1;
  function activate(i, { card = true, scroll = true } = {}) {
    if (i < 0 || i >= order.length) return;
    if (active >= 0) {
      order[active].cell.classList.remove('is-active');
      order[active].cell.setAttribute('aria-selected', 'false');
    }
    active = i;
    const { cell, fact, category } = order[i];
    cell.classList.add('is-active');
    cell.setAttribute('aria-selected', 'true');
    wall.setAttribute('aria-activedescendant', cell.id);
    if (scroll) cell.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (card) showCard(cell, factCard(fact, category));
  }

  function columnsOf(cells) {
    const cols = getComputedStyle(cells).gridTemplateColumns.split(' ').filter(Boolean).length;
    return Math.max(1, cols);
  }

  function vertical(dir) {
    const at = order[active];
    const b = blocks[at.blockIndex];
    const cols = columnsOf(b.cells);
    const local = active - b.start;
    const next = local + dir * cols;
    if (next >= 0 && next <= b.end - b.start) return b.start + next;
    // Off the block's edge: the same column in the neighbouring block.
    const nb = blocks[at.blockIndex + dir];
    if (!nb || nb.end < nb.start) return active;
    const col = local % cols;
    const nCols = columnsOf(nb.cells);
    const nCount = nb.end - nb.start + 1;
    if (dir > 0) return nb.start + Math.min(col, nCount - 1);
    const lastRowStart = Math.floor((nCount - 1) / nCols) * nCols;
    return nb.start + Math.min(lastRowStart + col, nCount - 1);
  }

  function jumpBlock(dir) {
    let bi = order[active].blockIndex + dir;
    while (blocks[bi] && blocks[bi].end < blocks[bi].start) bi += dir;
    return blocks[bi] ? blocks[bi].start : active;
  }

  wall.addEventListener('focus', () => {
    if (active < 0) {
      const first = target !== null ? blocks.find((b) => Number(b.block.dataset.category) === target) : null;
      activate(first && first.end >= first.start ? first.start : 0);
    } else activate(active, { scroll: false });
  });
  wall.addEventListener('blur', () => hideCard());
  wall.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || active < 0) return;
    let next = -1;
    if (e.key === 'ArrowRight') next = Math.min(order.length - 1, active + 1);
    else if (e.key === 'ArrowLeft') next = Math.max(0, active - 1);
    else if (e.key === 'ArrowDown') next = vertical(1);
    else if (e.key === 'ArrowUp') next = vertical(-1);
    else if (e.key === 'PageDown') next = jumpBlock(1);
    else if (e.key === 'PageUp') next = jumpBlock(-1);
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = order.length - 1;
    else if (e.key === 'Escape') { hideCard(); return; }
    if (next >= 0) {
      e.preventDefault();
      activate(next);
    }
  });

  wall.addEventListener('pointerover', (e) => {
    const cell = e.target.closest('.cell');
    if (!cell || e.pointerType === 'touch') return;
    const { fact, category } = order[Number(cell.dataset.i)];
    showCard(cell, factCard(fact, category));
  });
  wall.addEventListener('pointerleave', hideSoon);
  wall.addEventListener('click', (e) => {
    const cell = e.target.closest('.cell');
    if (cell) activate(Number(cell.dataset.i), { scroll: false });
  });

  return wall;
}
