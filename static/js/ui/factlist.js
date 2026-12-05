// Every fact, searchable, filterable and paged. Searching, sorting and
// paging happen on the server (/api/explore/facts), so this keeps its own
// state and fetches as you change it. The state outlives a page refresh.
import { h, nextId } from '../dom.js';
import { getJSON } from '../api.js';
import { errorState } from './sections.js';
import { formatNumber, plural } from '../lib/format.js';

const STATUS = [
  ['all', 'All facts'], ['known', 'Known'], ['favorite', 'Favourites'], ['unseen', 'Never seen'],
];
const COVERAGE = [
  ['all', 'Any'], ['covered', 'Has questions'], ['uncovered', 'No questions'],
  ['recent', 'Questions made in the last 30 days'], ['due', 'Questions due for a refresh'],
];
const COLUMNS = [
  { key: 'content', label: 'Fact', dir: 'asc' },
  { key: 'category', label: 'Category', dir: 'asc' },
  { key: 'reviews', label: 'Reviews', num: true },
  { key: 'daysSince', label: 'Last seen', num: true },
  { key: 'questions', label: 'Questions', num: true },
  { key: 'refreshIn', label: 'New questions in', num: true, dir: 'asc' },
];

const state = {
  search: '', category: '', status: 'all', coverage: 'all', sort: 'reviews', dir: 'desc', page: 0,
};

function select(label, options, value, onChange) {
  const id = nextId('filter');
  const el = h('select', { id }, options.map(([v, text]) => h('option', { value: v, selected: v === value, text })));
  el.addEventListener('change', () => onChange(el.value));
  return h('div', { class: 'field' }, h('label', { for: id, text: label }), el);
}

function lastSeen(days) {
  if (days === null || days === undefined) return 'Never';
  if (days <= 0) return 'Today';
  if (days === 1) return 'Yesterday';
  return `${plural(days, 'day')} ago`;
}

function factState(row) {
  const tags = [];
  if (row.isKnown) tags.push(h('span', { class: 'tag is-known', text: 'Known' }));
  if (row.isFavorite) tags.push(h('span', { class: 'tag is-favourite', text: 'Favourite' }));
  return tags.length ? h('span', { class: 'tags' }, tags) : null;
}

/** categories: names, in the order the select should list them. preset: a category name. */
export function factList(categories, { preset = null } = {}) {
  if (preset !== null) {
    Object.assign(state, { category: preset, page: 0 });
  }
  const results = h('div', { class: 'fact-results' });
  const status = h('p', { class: 'fact-count', role: 'status' });
  let request = 0;
  let timer = 0;

  async function load() {
    const token = ++request;
    const q = new URLSearchParams({
      search: state.search, category: state.category, status: state.status,
      coverage: state.coverage, sort: state.sort, dir: state.dir, page: String(state.page),
    });
    results.setAttribute('aria-busy', 'true');
    try {
      const data = await getJSON(`/api/explore/facts?${q}`);
      if (token !== request) return;
      draw(data);
      const from = data.total ? data.page * data.pageSize + 1 : 0;
      const to = Math.min(data.total, (data.page + 1) * data.pageSize);
      status.textContent = data.total
        ? `Showing ${formatNumber(from)}–${formatNumber(to)} of ${plural(data.total, 'fact')}`
        : 'No facts match.';
    } catch (error) {
      if (token !== request) return;
      results.replaceChildren(errorState(error.message, () => load()));
      status.textContent = '';
    } finally {
      if (token === request) results.removeAttribute('aria-busy');
    }
  }

  function setSort(key) {
    const col = COLUMNS.find((c) => c.key === key);
    if (state.sort === key) state.dir = state.dir === 'asc' ? 'desc' : 'asc';
    else { state.sort = key; state.dir = col.dir || 'desc'; }
    state.page = 0;
    load();
  }

  function draw(data) {
    const headRow = h('tr', {}, COLUMNS.map((col) => {
      const sorted = state.sort === col.key;
      return h('th', {
        scope: 'col', class: col.num ? 'num' : null,
        'aria-sort': sorted ? (state.dir === 'asc' ? 'ascending' : 'descending') : null,
      }, h('button', { type: 'button', class: 'sort-button', onclick: () => setSort(col.key) },
        h('span', { text: col.label }), h('span', { class: 'sort-icon', 'aria-hidden': 'true' })));
    }));
    const body = h('tbody', {}, (data.rows || []).map((r) => h('tr', {},
      h('td', { class: 'cell-text' }, h('span', { class: 'fact-text', text: r.content }), factState(r)),
      h('td', { text: r.category }),
      h('td', { class: 'num', text: formatNumber(r.reviews) }),
      h('td', { class: 'num', text: lastSeen(r.daysSince) }),
      h('td', { class: 'num', text: formatNumber(r.questions) }),
      h('td', { class: 'num', text: r.questions ? plural(r.refreshIn, 'review') : '—' }))));
    const captionId = nextId('caption');
    const table = h('table', { class: 'data-table fact-table' },
      h('caption', { id: captionId, class: 'visually-hidden', text: 'Facts' }),
      h('thead', {}, headRow), body);

    const pages = Math.max(1, Math.ceil((data.total || 0) / (data.pageSize || 50)));
    const pager = pages > 1 ? h('nav', { class: 'pager', 'aria-label': 'Fact list pages' },
      h('button', {
        type: 'button', class: 'text-button', disabled: state.page <= 0,
        onclick: () => { state.page -= 1; load(); },
      }, 'Previous'),
      h('span', { class: 'pager-at', text: `Page ${formatNumber(state.page + 1)} of ${formatNumber(pages)}` }),
      h('button', {
        type: 'button', class: 'text-button', disabled: state.page >= pages - 1,
        onclick: () => { state.page += 1; load(); },
      }, 'Next')) : null;

    results.replaceChildren(
      data.rows?.length
        ? h('div', { class: 'table-region', role: 'region', tabindex: '0', 'aria-labelledby': captionId }, table)
        : h('p', { class: 'state-message', text: 'No facts match these filters.' }),
      pager);
  }

  const searchId = nextId('search');
  const search = h('input', {
    id: searchId, type: 'search', value: state.search, autocomplete: 'off', spellcheck: 'false',
    placeholder: 'Words in the fact',
  });
  search.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.search = search.value.trim();
      state.page = 0;
      load();
    }, 250);
  });

  const form = h('form', { class: 'fact-filters', role: 'search', 'aria-label': 'Filter facts' },
    h('div', { class: 'field is-search' }, h('label', { for: searchId, text: 'Search' }), search),
    select('Category', [['', 'All categories'], ...categories.map((c) => [c, c])], state.category, (v) => {
      state.category = v; state.page = 0; load();
    }),
    select('Show', STATUS, state.status, (v) => { state.status = v; state.page = 0; load(); }),
    select('Questions', COVERAGE, state.coverage, (v) => { state.coverage = v; state.page = 0; load(); }));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    clearTimeout(timer);
    state.search = search.value.trim();
    state.page = 0;
    load();
  });

  load();
  return h('div', { class: 'fact-list' }, form, status, results);
}
