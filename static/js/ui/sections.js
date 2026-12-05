// Page building blocks shared by every view: sections, error and empty
// states, and the "Show as table" switch every chart carries.
import { h, nextId, keepDates } from '../dom.js';
import { formatNumber } from '../lib/format.js';

/** A titled section of the sheet. */
export function section({ title, summary, actions, className = '' }, ...content) {
  const id = nextId('section');
  return h('section', { class: `section ${className}`.trim(), 'aria-labelledby': id },
    h('div', { class: 'section-head' },
      h('h2', { id, text: title }),
      summary ? h('p', { class: 'summary' }, keepDates(summary)) : null,
      actions ? h('div', { class: 'head-actions' }, actions) : null),
    ...content);
}

/** What a section shows when its data failed to load: the problem and a retry. */
export function errorState(message, retry) {
  return h('div', { class: 'state-error', role: 'alert' },
    h('p', { text: message }),
    retry ? h('button', { type: 'button', class: 'text-button', onclick: retry, text: 'Try again' }) : null);
}

export function emptyState(message) {
  return h('p', { class: 'state-message', text: message });
}

/**
 * Run build(...data) when every listed endpoint loaded, otherwise return the
 * first error. Sections fail one by one, never the whole page.
 */
export function needs(results, paths, retry, build) {
  for (const p of paths) {
    if (!results[p] || results[p].error) return errorState(results[p]?.error || 'This data did not load.', retry);
  }
  return build(...paths.map((p) => results[p].data));
}

/**
 * A chart and its table twin. The switch shows the same numbers as a table,
 * so no value depends on hover or colour.
 */
export function withTable(chart, buildTable, label = 'Show as table') {
  const tableId = nextId('table');
  const holder = h('div', { id: tableId, class: 'table-twin', hidden: true });
  const button = h('button', {
    type: 'button', class: 'text-button', 'aria-expanded': 'false', 'aria-controls': tableId, text: label,
  });
  button.addEventListener('click', () => {
    const open = button.getAttribute('aria-expanded') !== 'true';
    if (open && !holder.firstChild) holder.append(buildTable());
    holder.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? 'Hide table' : label;
  });
  return { chart, button, table: holder };
}

/**
 * A long log, newest first, opens on its latest `limit` rows; a button shows
 * them all and back. build(rows) returns the table or list for those rows.
 */
export function limited(rows, limit, build, noun) {
  const holder = h('div', { class: 'limited' });
  if (rows.length <= limit) {
    holder.append(build(rows));
    return holder;
  }
  let open = false;
  const button = h('button', { type: 'button', class: 'text-button limited-toggle', 'aria-expanded': 'false' });
  const draw = () => {
    holder.replaceChildren(build(open ? rows : rows.slice(0, limit)), button);
    button.textContent = open ? `Show the latest ${formatNumber(limit)}` : `Show all ${formatNumber(rows.length)} ${noun}`;
    button.setAttribute('aria-expanded', String(open));
  };
  button.addEventListener('click', () => {
    open = !open;
    draw();
    button.focus();
  });
  draw();
  return holder;
}

/** A figure inside a sentence: bold and never broken across lines. */
export function fig(text) {
  return h('strong', { class: 'nowrap', text });
}

/**
 * A page's heading with its element badge: the page drawn as one more tile
 * on the chart, with a real element's symbol and atomic number (Au, gold,
 * for the sticker chart). The badge is decoration; the heading's name is
 * its text alone.
 */
export function pageTitle(text, { symbol, number, tone }) {
  return h('h1', { class: 'page-title', tabindex: '-1' },
    h('span', { class: `title-badge tone-${tone}`, 'aria-hidden': 'true' },
      h('span', { class: 'title-badge-number', text: String(number) }),
      h('span', { class: 'title-badge-symbol', text: symbol })),
    h('span', { class: 'title-text', text }));
}

/**
 * A page's opening sentence, figures inline. Parts are strings (dates kept
 * whole) or nodes such as fig(). Pages open in Overview's voice, not with a
 * row of number tiles.
 */
export function statusText(...parts) {
  return h('p', { class: 'page-status' }, parts.map((part) => (typeof part === 'string' ? keepDates(part) : part)));
}
