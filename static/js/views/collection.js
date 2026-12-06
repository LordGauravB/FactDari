// Collection: what have I learned? Every fact on one wall (its table twin
// lists the categories), how often facts come round beside known over time,
// the full list, and the edits and deletions.
import { h } from '../dom.js';
import { section, needs, withTable, limited, pageTitle } from '../ui/sections.js';
import { dataTable } from '../ui/table.js';
import { factList } from '../ui/factlist.js';
import { wallChart } from '../charts/wall.js';
import { beakerRow } from '../charts/beakers.js';
import { stepLine } from '../charts/line.js';
import { dayTicks } from '../charts/axis.js';
import { tileModel } from './overview.js';
import { reviewBins } from '../lib/collection.js';
import {
  formatDate, formatDateTime, formatNumber, formatPercent, plural,
} from '../lib/format.js';

const COLLECTION = '/api/collection';
const PROGRESS = '/api/progress?range=all';

const CHANGE_LABELS = { add: 'Added', edit: 'Edited', delete: 'Deleted' };

export default {
  title: 'Collection',
  endpoints: () => [COLLECTION, PROGRESS],
  render(results, ctx) {
    const target = Number(ctx.params.get('category')) || null;
    return h('div', { class: 'view-collection' },
      pageTitle('Collection', { symbol: 'Co', number: 27, tone: 'known' }),
      needs(results, [COLLECTION, PROGRESS], ctx.retry, (collection, progress) => {
        const model = tileModel(progress.categories || []);
        const facts = collection.facts || [];
        if (!facts.length) {
          return h('p', { class: 'state-message', text: 'No facts yet. Add some in the widget and they will line up here, one square each.' });
        }
        const targetCat = model.find((c) => c.id === target) || null;
        const known = knownSection(progress);
        return [
          lede(facts),
          wallSection(model, facts, targetCat),
          known ? h('div', { class: 'section-pair' }, frequencySection(facts), known) : frequencySection(facts),
          section({
            title: 'Every fact',
            summary: 'Search, filter and sort. Select a column heading to sort by it.',
          }, factList(model.slice().sort((a, b) => a.category.localeCompare(b.category, 'en-GB')).map((c) => c.category), {
            preset: targetCat ? targetCat.category : null,
          })),
          changesSection(collection.changes || [], model),
        ];
      }));
  },
};

function lede(facts) {
  const counts = { known: 0, seen: 0, unseen: 0 };
  facts.forEach((f) => { counts[f.state] += 1; });
  return h('p', { class: 'lede' },
    h('strong', { text: plural(facts.length, 'fact') }), ' on the wall. ',
    // The page's one opening moment: the facts you know count up.
    h('strong', { 'data-count': true, text: `${formatNumber(counts.known)} known` }),
    ` and coloured in, ${formatNumber(counts.seen)} seen but not yet known, and ${formatNumber(counts.unseen)} still gaps you have never seen.`);
}

// ---- Wall chart -------------------------------------------------------------

function wallSection(model, facts, target) {
  const favourites = facts.filter((f) => f.favourite).length;
  const wall = wallChart(model, facts, { target: target ? target.id : null });
  const toggle = h('input', { type: 'checkbox', switch: true, id: 'show-favourites' });
  toggle.addEventListener('change', () => wall.classList.toggle('show-favourites', toggle.checked));
  // The key borrows the largest category's colour: every block shows its
  // own, so a stand-in navy would match nothing on the wall.
  const legend = h('ul', { class: 'wall-legend', 'data-hue': model[0]?.hue, 'aria-label': 'Key' },
    h('li', {}, h('span', { class: 'cell is-known', 'aria-hidden': 'true' }), 'Known: coloured in'),
    h('li', {}, h('span', { class: 'cell is-seen', 'aria-hidden': 'true' }), 'Seen, not yet known: outlined'),
    h('li', {}, h('span', { class: 'cell is-unseen', 'aria-hidden': 'true' }), 'Never seen: a gap'));
  // The wall's table twin is the categories table: the same counts, by row.
  const { button, table } = withTable(wall, () => categoryTable(model), 'Show categories as a table');
  const s = section({
    title: 'Every fact on one wall',
    summary: "One square per fact, in its category's colour, largest category first. Hover a square or move through them with the arrow keys to read the fact.",
    actions: [
      favourites ? h('label', { class: 'switch', for: 'show-favourites' }, toggle, `Outline my ${plural(favourites, 'favourite')}`) : null,
      button,
    ],
    className: 'wall-section',
  }, legend, wall, table);
  if (target) {
    // Opened from a tile: bring that category's block into view.
    requestAnimationFrame(() => wall.querySelector(`[data-category="${target.id}"]`)?.scrollIntoView({ block: 'center' }));
  }
  return s;
}

// ---- Category table ---------------------------------------------------------

function knownCell(c) {
  const share = c.facts ? c.known / c.facts : 0;
  return h('span', { class: 'known-cell', 'data-hue': c.hue },
    h('span', { class: 'known-figure', text: `${formatNumber(c.known)} (${formatPercent(share)})` }),
    h('span', { class: 'inline-bar', 'aria-hidden': 'true' }, h('span', { class: 'inline-bar-fill', style: { '--v': share } })));
}

function categoryTable(model) {
  return dataTable({
    caption: 'Categories',
    columns: [
      {
        key: 'category', label: 'Category',
        render: (c) => h('span', { class: 'cat-name' }, h('span', { class: 'card-symbol', 'data-hue': c.hue, 'aria-hidden': 'true', text: c.symbol }), c.category),
      },
      { key: 'facts', label: 'Facts', type: 'number', render: (c) => formatNumber(c.facts) },
      { key: 'seen', label: 'Seen', type: 'number', render: (c) => formatNumber(c.seen) },
      { key: 'neverSeen', label: 'Never seen', type: 'number', render: (c) => formatNumber(c.neverSeen) },
      { key: 'known', label: 'Known', type: 'number', render: knownCell, value: (c) => (c.facts ? c.known / c.facts : 0) },
      { key: 'favourites', label: 'Favourites', type: 'number', render: (c) => formatNumber(c.favourites) },
      { key: 'reviews', label: 'Reviews', type: 'number', render: (c) => formatNumber(c.reviews) },
      { key: 'questionCoverage', label: 'With questions', type: 'number', render: (c) => `${formatNumber(c.questionCoverage)}%` },
      {
        key: 'lastReviewed', label: 'Last reviewed', type: 'text',
        render: (c) => (c.lastReviewed ? formatDate(c.lastReviewed) : 'Never'),
        value: (c) => c.lastReviewed || '',
      },
    ],
    rows: model,
  });
}

// ---- How often facts come round ---------------------------------------------

// A beaker per bin, in Collection green, filled to its share of the fullest.
// Facts never seen are the dashed gap, as everywhere on the page.
function frequencySection(facts) {
  const bins = reviewBins(facts);
  const top = bins.reduce((a, b) => (b.count > a.count ? b : a), bins[0]);
  const describe = (b) => (b.from === 0 ? 'never seen' : b.from === b.to ? 'seen once' : `seen ${b.label.replace('+', ' or more')} times`);
  const chart = beakerRow(bins.map((b) => ({
    value: b.count,
    label: b.label,
    readout: [plural(b.count, 'fact'), describe(b), `${formatPercent(facts.length ? b.count / facts.length : 0)} of the collection`],
    gap: b.from === 0,
  })), { label: 'Facts by how many times they have been reviewed', tone: 'known' });
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Facts by number of reviews',
    columns: [
      { key: 'label', label: 'Reviews', sortable: false },
      { key: 'count', label: 'Facts', type: 'number', sortable: false, render: (b) => formatNumber(b.count) },
      { key: 'share', label: 'Share', type: 'number', sortable: false, render: (b) => formatPercent(b.count / facts.length) },
    ],
    rows: bins,
  }));
  return section({
    title: 'How often facts come round',
    summary: `Most facts have been ${describe(top)}: ${plural(top.count, 'fact')} of ${formatNumber(facts.length)}.`,
    actions: button,
  }, chart, table);
}

// ---- Known over time ----------------------------------------------------------

function knownSection(progress) {
  const series = progress.knowledge || [];
  if (!series.length) return null;
  const last = series[series.length - 1];
  const gains = series.filter((d) => d.known > 0);
  if (!gains.length && !last.cumulative) {
    return section({ title: 'Facts known over time' },
      h('p', { class: 'state-message', text: 'Mark a fact as known in the widget and this line starts climbing.' }));
  }
  const latest = gains[gains.length - 1];
  const points = series.map((d) => ({
    value: d.cumulative,
    label: formatDate(d.date),
    readout: [`${plural(d.cumulative, 'fact')} known`, formatDate(d.date),
      d.known ? `${formatNumber(d.known)} marked that day` : 'None marked that day'],
  }));
  const chart = stepLine(points, {
    label: `Facts marked known, running total, ${formatDate(series[0].date)} to ${formatDate(last.date)}`,
    ticks: dayTicks(series.map((d) => d.date)),
  });
  const { button, table } = withTable(chart, () => dataTable({
    caption: 'Days a fact was marked known',
    columns: [
      { key: 'date', label: 'Date', render: (d) => formatDate(d.date) },
      { key: 'known', label: 'Marked known', type: 'number', render: (d) => formatNumber(d.known) },
      { key: 'cumulative', label: 'Running total', type: 'number', render: (d) => formatNumber(d.cumulative) },
    ],
    rows: gains.slice().reverse(),
  }));
  return section({
    title: 'Facts known over time',
    summary: latest
      ? `${plural(last.cumulative, 'fact')} known. The latest was marked on ${formatDate(latest.date)}.`
      : `${plural(last.cumulative, 'fact')} known.`,
    actions: button,
  }, chart, table);
}

// ---- Changes ------------------------------------------------------------------

function changeCategory(c, byName) {
  const cat = byName.get(c.category);
  return h('span', { class: 'feed-detail' },
    cat ? h('span', { class: 'card-symbol', 'data-hue': cat.hue, 'aria-hidden': 'true', text: cat.symbol }) : null,
    h('span', { class: 'feed-category', text: c.category }));
}

function changesSection(changes, model) {
  if (!changes.length) {
    return section({ title: 'Changes' }, h('p', { class: 'state-message', text: 'No facts added, edited or deleted yet.' }));
  }
  const byName = new Map(model.map((c) => [c.category, c]));
  const counts = {};
  changes.forEach((c) => { counts[c.type] = (counts[c.type] || 0) + 1; });
  const parts = ['add', 'edit', 'delete'].filter((t) => counts[t]).map((t) => `${formatNumber(counts[t])} ${CHANGE_LABELS[t].toLowerCase()}`);
  return section({
    title: 'Changes',
    summary: `The latest ${plural(changes.length, 'change')}: ${parts.join(', ')}. Deleted facts show their text as it was.`,
  }, limited(changes, 5, (shown) => h('ol', { class: 'feed-list change-list is-tagged' }, shown.map((c) => h('li', { class: `feed-item is-${c.type}` },
    h('span', { class: 'feed-time', text: formatDateTime(c.at) }),
    h('span', { class: `feed-type is-${c.type}`, text: CHANGE_LABELS[c.type] || c.type }),
    h('span', { class: 'feed-title' }, c.text, c.gone && c.type !== 'delete' ? h('span', { class: 'muted', text: ' (since deleted)' }) : null),
    c.category ? changeCategory(c, byName) : h('span', { class: 'feed-detail' })))), 'changes'));
}
