import { escapeHtml } from './format.js';

// The one table renderer. Two bespoke ones accumulated across Phases 3-4
// (spec 9.3, 10.4); this replaces both.

export function sortRows(rows, key, dir) {
  const factor = dir === 'desc' ? -1 : 1;
  return [...rows].sort((a, b) => {
    const x = a[key];
    const y = b[key];
    if (x === y) return 0;
    if (x === null || x === undefined) return 1;   // blanks last, either direction
    if (y === null || y === undefined) return -1;
    const xNum = typeof x === 'number' ? x : (typeof x === 'string' && x.trim() !== '' ? Number(x) : NaN);
    const yNum = typeof y === 'number' ? y : (typeof y === 'string' && y.trim() !== '' ? Number(y) : NaN);
    if (!Number.isNaN(xNum) && !Number.isNaN(yNum)) return (xNum - yNum) * factor;
    return String(x).localeCompare(String(y)) * factor;
  });
}

// Keyed by hostId rather than carried on the config object: callers rebuild
// a fresh config literal on every render (see views/explore.js), so a key
// stashed on config would never survive to the next render.
const pendingFocus = new Map();

// Exported solely so tests/js/table.test.mjs can reach it. Testing it through
// renderTable would need a DOM, which would mean a jsdom dependency for one
// pure string builder - the off-by-one arithmetic here (first/last page,
// the 1-based "from-to of total" label) is exactly what wants direct testing.
export function pager(page) {
  if (!page || page.total <= page.size) return '';
  const last = Math.max(0, Math.ceil(page.total / page.size) - 1);
  const from = page.index * page.size + 1;
  const to = Math.min(page.total, (page.index + 1) * page.size);
  return (
    '<div class="pagination">' +
    '<button type="button" data-page="' + (page.index - 1) + '"' +
      (page.index <= 0 ? ' disabled' : '') + ' aria-label="Previous page">Prev</button>' +
    '<span class="num">' + from + '&ndash;' + to + ' of ' + page.total + '</span>' +
    '<button type="button" data-page="' + (page.index + 1) + '"' +
      (page.index >= last ? ' disabled' : '') + ' aria-label="Next page">Next</button>' +
    '</div>'
  );
}

export function renderTable(hostId, config) {
  const host = document.getElementById(hostId);
  if (!host) return;
  const { columns, rows, emptyText, sort, onSort, page, onPage } = config;

  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">' + escapeHtml(emptyText || 'Nothing to show.') + '</p>';
    return;
  }

  // Kept as local closures (rather than module-level helpers) so the sort
  // and escape behaviour they emit lives textually inside this function -
  // the same window a source-inspection test slices to check it.
  const headerCell = (col) => {
    const classes = col.numeric ? ' class="num"' : '';
    if (!col.sortable) {
      return '<th' + classes + '>' + escapeHtml(col.label) + '</th>';
    }
    const active = sort && sort.key === col.key;
    const state = active ? (sort.dir === 'desc' ? 'descending' : 'ascending') : 'none';
    return (
      '<th' + classes + ' aria-sort="' + state + '" tabindex="0" role="columnheader"' +
      ' data-sort-key="' + escapeHtml(col.key) + '">' + escapeHtml(col.label) + '</th>'
    );
  };

  const bodyRow = (row) =>
    '<tr>' + columns.map((col) => {
      const raw = row[col.key];
      const shown = col.format ? col.format(raw, row)
        : (raw === null || raw === undefined ? '' : String(raw));
      return '<td' + (col.numeric ? ' class="num"' : '') + '>' + escapeHtml(shown) + '</td>';
    }).join('') + '</tr>';

  host.innerHTML =
    '<div class="table-scroll">' +
    '<table class="data-table"><thead><tr>' +
    columns.map(headerCell).join('') +
    '</tr></thead><tbody>' + rows.map(bodyRow).join('') + '</tbody></table>' +
    '</div>' + pager(page);

  // innerHTML replacement drops the focused th out of the document, so a
  // keyboard user loses their place and never hears the aria-sort change.
  // Restore it here, for both server-sorted (re-fetch then re-render) and
  // client-sorted (re-render only) tables alike.
  const focusKey = pendingFocus.get(hostId);
  if (focusKey) {
    pendingFocus.delete(hostId);
    const restored = host.querySelector('th[data-sort-key="' + CSS.escape(focusKey) + '"]');
    if (restored) restored.focus();
  }

  if (onSort) {
    const activate = (th) => {
      const key = th.dataset.sortKey;
      const dir = sort && sort.key === key && sort.dir === 'asc' ? 'desc' : 'asc';
      pendingFocus.set(hostId, key);   // restored once onSort's re-render lands
      onSort(key, dir);
    };
    host.querySelectorAll('th[data-sort-key]').forEach((th) => {
      th.addEventListener('click', () => activate(th));
      th.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();     // Space would scroll the page
          activate(th);
        }
      });
    });
  }

  if (onPage) {
    host.querySelectorAll('.pagination button[data-page]').forEach((button) => {
      button.addEventListener('click', () => onPage(Number(button.dataset.page)));
    });
  }
}
