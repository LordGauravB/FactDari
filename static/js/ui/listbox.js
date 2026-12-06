// One tab stop over a chart drawn as tiles (the calendar's days, a row of
// beakers, a column of sessions): the chart is a listbox, each tile an
// option, and the active option is named by aria-activedescendant, so a
// screen reader reads each tile as you move. The shared detail card opens
// on hover and as the active option moves, and closes on Escape.
//
// A key with no option that way is left alone, so it keeps its native job:
// the page scrolls rather than the key doing nothing.
import { showCard, hideCard, hideSoon } from './hovercard.js';

/**
 * list     the role="listbox" element
 * entries  [{cell, card}] in reading order; each cell has an id and
 *          data-i (its index here), and card() builds its detail card
 * move(i, event) -> the index to move to, or null to leave the key alone
 * start()  -> the index focus lands on first
 */
export function wireListbox(list, entries, { move, start = () => 0 }) {
  let active = -1;

  function activate(i, { card = true, scroll = true } = {}) {
    if (i < 0 || i >= entries.length) return;
    if (active >= 0) {
      entries[active].cell.classList.remove('is-active');
      entries[active].cell.setAttribute('aria-selected', 'false');
    }
    active = i;
    const { cell } = entries[i];
    cell.classList.add('is-active');
    cell.setAttribute('aria-selected', 'true');
    list.setAttribute('aria-activedescendant', cell.id);
    if (scroll) cell.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (card) showCard(cell, entries[i].card());
  }

  const entryOf = (target) => {
    const cell = target.closest('[role="option"][data-i]');
    return cell && list.contains(cell) ? Number(cell.dataset.i) : -1;
  };

  list.addEventListener('focus', () => {
    if (!entries.length) return;
    if (active < 0) activate(start());
    else activate(active, { scroll: false });
  });
  list.addEventListener('blur', () => hideCard());
  list.addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || active < 0) return;
    if (e.key === 'Escape') {
      hideCard();
      return;
    }
    const next = move(active, e);
    if (next === null || next === undefined || next === active || next < 0 || next >= entries.length) return;
    e.preventDefault();
    activate(next);
  });
  list.addEventListener('pointerover', (e) => {
    if (e.pointerType === 'touch') return;
    const i = entryOf(e.target);
    if (i >= 0) showCard(entries[i].cell, entries[i].card());
  });
  list.addEventListener('pointerleave', hideSoon);
  list.addEventListener('click', (e) => {
    const i = entryOf(e.target);
    if (i >= 0) activate(i, { scroll: false });
  });

  return { activate };
}

/**
 * Through options in a line: Left and Right along a row, or Up and Down
 * when vertical() says the line runs down the page; Home and End to its
 * ends. The other pair of arrows keeps scrolling the page.
 */
export function rowMove(count, { vertical = () => false } = {}) {
  return (i, e) => {
    if (e.shiftKey) return null;
    const down = vertical();
    if (e.key === (down ? 'ArrowDown' : 'ArrowRight')) return i + 1 < count ? i + 1 : null;
    if (e.key === (down ? 'ArrowUp' : 'ArrowLeft')) return i > 0 ? i - 1 : null;
    if (e.key === 'Home') return i > 0 ? 0 : null;
    if (e.key === 'End') return i < count - 1 ? count - 1 : null;
    return null;
  };
}
