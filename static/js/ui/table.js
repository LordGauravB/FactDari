// Data tables: semantic markup, sortable headers with aria-sort, a single
// status message per sort, and a labelled scroll region for narrow screens.
// Rows are reordered in place, never rebuilt, so focus survives a sort.
import { h, nextId, keepDates } from '../dom.js';

const collator = new Intl.Collator('en-GB', { numeric: true, sensitivity: 'base' });
const hasCommands = typeof HTMLButtonElement !== 'undefined' && 'commandForElement' in HTMLButtonElement.prototype;

function announce(message) {
  const status = document.getElementById('status');
  if (status) status.textContent = message;
}

function moveToEnd(container, row) {
  if (typeof container.moveBefore === 'function') container.moveBefore(row, null);
  else container.append(row);
}

/**
 * columns: [{key, label, type: 'text'|'number', render(row) -> Node|string,
 *            value(row) -> sortable value, sortable, align}]
 * rows: plain objects. caption: the table's accessible name (may be hidden).
 */
export function dataTable({ caption, captionHidden = true, columns, rows, sort, rowHeader = 0, className = '' }) {
  const tableId = nextId('table');
  const captionId = nextId('caption');
  const table = h('table', { id: tableId, class: `data-table ${className}`.trim() });
  table.append(h('caption', { id: captionId, class: captionHidden ? 'visually-hidden' : null, text: caption }));

  const headRow = h('tr');
  columns.forEach((col) => {
    const th = h('th', { scope: 'col', class: col.type === 'number' ? 'num' : null, 'data-type': col.type || 'text' });
    if (col.sortable === false) th.textContent = col.label;
    else {
      const button = h('button', {
        type: 'button', class: 'sort-button', 'aria-description': 'Sortable',
        commandfor: tableId, command: '--sort',
      }, h('span', { text: col.label }), h('span', { class: 'sort-icon', 'aria-hidden': 'true' }));
      th.append(button);
      if (!hasCommands) button.addEventListener('click', () => sortBy(th));
    }
    headRow.append(th);
  });
  table.append(h('thead', {}, headRow));

  const tbody = h('tbody');
  for (const row of rows) {
    const tr = h('tr');
    columns.forEach((col, i) => {
      const content = col.render ? col.render(row) : row[col.key];
      const value = col.value ? col.value(row) : row[col.key];
      const cell = h(i === rowHeader ? 'th' : 'td', {
        scope: i === rowHeader ? 'row' : null,
        class: col.type === 'number' ? 'num' : null,
        'data-value': value === null || value === undefined ? '' : value,
      }, content === null || content === undefined ? '' : keepDates(content)); // dates never break at a hyphen
      tr.append(cell);
    });
    tbody.append(tr);
  }
  table.append(tbody);

  function sortBy(th, direction) {
    const dir = direction || (th.getAttribute('aria-sort') === 'ascending' ? 'descending' : 'ascending');
    for (const header of headRow.cells) header.removeAttribute('aria-sort');
    th.setAttribute('aria-sort', dir);
    const index = th.cellIndex;
    const numeric = th.dataset.type === 'number';
    const factor = dir === 'ascending' ? 1 : -1;
    const keyed = [...tbody.rows].map((tr) => {
      const raw = tr.cells[index].dataset.value;
      return { tr, v: numeric ? (raw === '' ? -Infinity : Number(raw)) : raw };
    });
    keyed.sort((a, b) => factor * (numeric ? a.v - b.v : collator.compare(a.v, b.v)));
    keyed.forEach(({ tr }) => moveToEnd(tbody, tr));
    if (!direction) announce(`Sorted by ${th.textContent.trim()}, ${dir}, ${keyed.length} rows`);
  }

  table.addEventListener('command', (event) => {
    if (event.command === '--sort') sortBy(event.source.closest('th'));
  });

  if (sort) {
    const index = columns.findIndex((c) => c.key === sort.key);
    if (index >= 0) sortBy(headRow.cells[index], sort.direction || 'descending');
  }

  return h('div', { class: 'table-region', role: 'region', tabindex: '0', 'aria-labelledby': captionId }, table);
}
