// Overview: where you stand and what comes next, readable cold.
import { h, gapGlyph, tickGlyph, keepDates, starGlyph } from '../dom.js';
import { section, needs, withTable, errorState } from '../ui/sections.js';
import { attachCard } from '../ui/hovercard.js';
import { figureTiles } from '../ui/figures.js';
import { meter, meterList } from '../charts/meter.js';
import { reviewCalendar, calendarKey, calendarTables } from '../charts/calendar.js';
import {
  assignSymbols, categoryLookup, hueOf, knownShare, nearestGoals, trackLabel,
} from '../lib/collection.js';
import { historyTotals } from '../lib/history.js';
import {
  formatDate, formatDateTime, formatNumber, formatPercent, formatUSD, plural, daysAgo,
} from '../lib/format.js';

const HISTORY = '/api/history';
const PROGRESS = '/api/progress';
const TODAY = '/api/today';
const AI = '/api/ai?range=all';

const FEED_LABELS = {
  view: 'Viewed', add: 'Added', edit: 'Edited', delete: 'Deleted',
  achievement: 'Unlocked', question: 'Question shown',
};

export default {
  title: 'Overview',
  endpoints: () => [HISTORY, PROGRESS, TODAY, AI],
  render(results, ctx) {
    const ok = (p) => results[p] && !results[p].error;
    // One lookup names and colours a category everywhere below the tiles:
    // the calendar's days and the feed's chips.
    const cats = categoryLookup(results[PROGRESS]?.data?.categories || [], results[HISTORY]?.data?.categories || []);
    return h('div', { class: 'view-overview' },
      h('h1', { class: 'visually-hidden', tabindex: '-1', text: 'Overview' }),
      statusBlock(results, ctx),
      h('div', { class: 'overview-grid' },
        h('div', { class: 'overview-table' },
          needs(results, [PROGRESS], ctx.retry, categoryTable)),
        h('aside', { class: 'overview-level', 'aria-label': 'Level and next goals' },
          needs(results, [TODAY, PROGRESS], ctx.retry, levelPanel))),
      ok(HISTORY) ? historySection(results[HISTORY].data, cats)
        : section({ title: 'Every day since your first review' }, errorState(results[HISTORY].error, ctx.retry)),
      h('div', { class: 'overview-lower' },
        needs(results, [TODAY], ctx.retry, (today) => recentActivity(today, cats)),
        ok(AI) ? aiPanel(results[AI].data) : null));
  },
};

// ---- Status line ----------------------------------------------------------

function statusBlock(results, ctx) {
  const history = results[HISTORY]?.data;
  const today = results[TODAY]?.data;
  const progress = results[PROGRESS]?.data;
  if (!history) return errorState(results[HISTORY]?.error || 'Review history did not load.', ctx.retry);

  const s = history.streak || {};
  const best = s.longest > 0 && s.longestStart
    ? `${plural(s.longest, 'day')}, ${formatDate(s.longestStart)} to ${formatDate(s.longestEnd)}`
    : null;
  let first;
  let second;
  if (!history.lastDay) {
    first = 'No reviews yet.';
    second = 'Review a few facts in the widget and this page fills in.';
  } else if (history.lastDay === history.today) {
    const views = today?.kpis?.viewedToday ?? history.days.at(-1)?.views ?? 0;
    first = `${plural(views, 'fact')} reviewed today.`;
    second = s.current > 1
      ? `Day ${formatNumber(s.current)} of your current run. Your best is ${plural(s.longest, 'day')}.`
      : `The first day of a new run. Your best is ${plural(s.longest, 'day')}.`;
  } else {
    first = `Last review ${formatDate(history.lastDay)}, ${daysAgo(history.lastDay, history.today)}.`;
    second = s.current > 0
      ? `Your current run is ${plural(s.current, 'day')}. Your best is ${best}.`
      : best ? `Your best run is ${best}. One review starts a new one.` : 'One review starts a new run.';
  }

  const facts = today?.kpis?.totalFacts;
  const categories = progress?.categories?.length;
  const context = facts !== undefined && categories && history.firstDay
    ? `${plural(facts, 'fact')} across ${plural(categories, 'element')} of your table, reviewed in the FactDari widget since ${formatDate(history.firstDay)}.`
    : null;

  return h('div', { class: 'status' },
    h('p', { class: 'status-line' }, h('strong', {}, keepDates(first)), second ? keepDates(` ${second}`) : ''),
    context ? h('p', { class: 'context-line' }, keepDates(context)) : null);
}

// ---- Category tiles -------------------------------------------------------

export function tileModel(categories) {
  const symbols = assignSymbols(categories.slice().sort((a, b) => a.id - b.id).map((c) => c.category));
  return categories
    .slice()
    .sort((a, b) => b.facts - a.facts || a.category.localeCompare(b.category, 'en-GB'))
    .map((c) => ({
      ...c,
      symbol: symbols.get(c.category),
      neverSeen: c.neverSeen ?? Math.max(0, c.facts - (c.seen ?? c.facts)),
      hue: hueOf(c.id),
      share: knownShare(c.known, c.facts),
    }));
}

function tileCard(c) {
  const row = (term, value) => [h('dt', { text: term }), h('dd', { text: value })];
  return h('div', { class: 'card-body' },
    h('p', { class: 'card-title' }, h('span', { class: 'card-symbol', 'data-hue': c.hue, text: c.symbol }), c.category),
    h('dl', { class: 'card-facts' },
      row('Facts', formatNumber(c.facts)),
      c.seen !== undefined ? row('Seen', formatNumber(c.seen)) : null,
      row('Never seen', formatNumber(c.neverSeen)),
      row('Known', `${formatNumber(c.known)} (${formatPercent(c.facts ? c.known / c.facts : 0)})`),
      row('Favourites', formatNumber(c.favourites)),
      row('Reviews', formatNumber(c.reviews)),
      c.lastReviewed ? row('Last reviewed', formatDateTime(c.lastReviewed)) : null),
    h('p', { class: 'card-hint', text: 'Select to open it in Collection' }));
}

// The tile's accessible name is its own text, in reading order, with a few
// hidden words to make the numbers say what they count. No aria-label: a
// voice-control user says what they see ("Technology"), and the name has to
// contain it (WCAG 2.5.3). Grid areas place the parts, so DOM order is free.
const quiet = (text) => h('span', { class: 'visually-hidden', text });

export function elementTile(c, { href, as = 'a' } = {}) {
  const gaps = c.neverSeen > 0
    ? h('span', { class: 'tile-gaps' }, gapGlyph(10), formatNumber(c.neverSeen), quiet(' never seen,'))
    : h('span', { class: 'tile-gaps is-complete' }, tickGlyph(12), quiet(' all seen,'));
  // The link stays still under the pointer; its face carries the colour,
  // the fill and the hover lift, so the hit target never slides away.
  return h(as, { class: 'tile', 'data-hue': c.hue, href: as === 'a' ? href : null },
    h('span', { class: 'tile-face', style: { '--share': c.share.toFixed(3) } },
      h('span', { class: 'tile-symbol', text: c.symbol }),
      h('span', { class: 'tile-name' }, c.category, quiet(':')),
      h('span', { class: 'tile-facts' }, formatNumber(c.facts), quiet(c.facts === 1 ? ' fact,' : ' facts,')),
      gaps,
      h('span', { class: 'tile-known', text: `${formatNumber(c.known)} known` }),
      as === 'a' ? quiet('. Open in Collection.') : null));
}

function categoryTable(progress) {
  const cats = progress.categories || [];
  if (!cats.length) return h('p', { class: 'state-message', text: 'No categories yet. Add facts in the widget to start your table.' });
  const model = tileModel(cats);
  const list = h('ul', { class: 'tiles', 'aria-label': 'Categories, largest first' },
    model.map((c, i) => {
      const tile = elementTile(c, { href: `/#/collection?category=${c.id}` });
      tile.style.setProperty('--i', i);
      attachCard(tile, () => tileCard(c));
      return h('li', {}, tile);
    }));
  return h('div', { class: 'periodic' }, list, tileKey(model[0]));
}

function tileKey(sample) {
  const callout = (cls, text) => h('span', { class: `key-callout ${cls}`, text });
  const fill = (share, label) => h('li', {},
    h('span', { class: 'key-fill', 'data-hue': sample.hue, 'aria-hidden': 'true', style: { '--share': share } }), label);
  return h('div', { class: 'tile-key' },
    h('p', { class: 'key-title', text: 'How to read an element' }),
    h('div', { class: 'key-sample', 'aria-hidden': 'true' },
      callout('is-facts', 'Facts in the category'),
      callout('is-gaps', 'Never seen'),
      elementTile(sample, { as: 'div' }),
      callout('is-symbol', 'Symbol and name'),
      callout('is-known', 'Marked as known')),
    h('div', { class: 'key-scale' },
      h('p', { class: 'key-scale-title', text: 'Each element fills up as you learn it' }),
      h('ol', { class: 'key-steps' }, fill(0.1, '10% known'), fill(0.5, 'Half known'), fill(0.9, '90% known')),
      h('p', { class: 'key-gap-note' }, gapGlyph(10),
        ' A dashed box counts the facts you have never seen. Mendeleev left gaps in his table too; yours close as you review.')));
}

// ---- Level and goals ------------------------------------------------------

function levelPanel(today, progress) {
  const k = today.kpis || {};
  const tracks = progress.achievements?.tracks || [];
  const goals = nearestGoals(tracks.map((t) => ({
    track: t.track, name: trackLabel(t.track), current: t.current, next: t.next,
  })), 4);
  const rows = goals.map((g) => ({
    ...g,
    chip: g.next - g.current > 0 ? `${formatNumber(g.next - g.current)} to go` : null,
  }));
  const remaining = Math.max(0, (k.xpForLevel || 0) - (k.xpIntoLevel || 0));
  return h('div', { class: 'level-panel' },
    h('p', { class: 'level-figure' }, h('span', { class: 'level-word', text: 'Level' }), ' ', formatNumber(k.level)),
    meter(k.xpIntoLevel || 0, k.xpForLevel || 1, {
      label: `${formatNumber(k.xpIntoLevel)} of ${formatNumber(k.xpForLevel)} XP towards level ${formatNumber((k.level || 0) + 1)}`,
    }),
    h('p', { class: 'level-caption' },
      `${formatNumber(k.xpIntoLevel)} of ${formatNumber(k.xpForLevel)} XP to level ${formatNumber((k.level || 0) + 1)}`,
      h('span', { class: 'muted', text: `, ${formatNumber(remaining)} to go. ${formatNumber(k.xp)} XP in total.` })),
    h('h2', { class: 'goals-title', text: 'Next stickers' }),
    rows.length ? meterList(rows) : h('p', { class: 'state-message', text: 'Every sticker is on the chart.' }),
    progress.achievements
      ? h('a', { class: 'link-more', href: '/#/achievements' },
        `See the sticker chart: ${formatNumber(progress.achievements.unlocked)} of ${formatNumber(progress.achievements.total)} earned`)
      : null);
}

// ---- History ---------------------------------------------------------------

// The year at a glance: the review calendar, small. Activity has it large.
function historySection(history, cats) {
  if (!history.firstDay) {
    return section({ title: 'Every day since your first review' },
      h('p', { class: 'state-message', text: 'Your history starts with your first review in the widget.' }));
  }
  const t = historyTotals(history);
  const { calendar, model } = reviewCalendar(history, cats, { compact: true });
  const sampleHue = model.mains.length ? cats.get(model.mains[0][0])?.hue : undefined;
  const { button, table } = withTable(calendar, () => calendarTables(history, model, cats));
  return section({
    title: 'Every day since your first review',
    summary: `Reviews on ${plural(t.reviewDays, 'day')} out of ${formatNumber(t.span)}.`,
    actions: [button, h('a', { class: 'link-more', href: '/#/activity', text: 'More in Activity' })],
    className: 'overview-history',
  }, calendarKey(model, { sampleHue }), calendar, table);
}

// ---- Recent activity ------------------------------------------------------

// Each event wears its kind's colour: a view is Activity coral, a question
// AI violet, an unlock a gold-star sticker; adds and edits are navy, and a
// deletion is red. The category is its element's symbol in its own colour.
function feedType(item) {
  return h('span', { class: `feed-type is-${item.type}` },
    item.type === 'achievement' ? starGlyph(14) : null,
    FEED_LABELS[item.type] || item.type);
}

function feedCategory(item, cats) {
  if (!item.detail || item.type === 'achievement') return null;
  const cat = item.categoryId !== null && item.categoryId !== undefined ? cats.get(item.categoryId) : null;
  return h('span', { class: 'feed-detail' },
    cat ? h('span', { class: 'card-symbol', 'data-hue': cat.hue, 'aria-hidden': 'true', text: cat.symbol }) : null,
    h('span', { class: 'feed-category', text: item.detail }));
}

function recentActivity(today, cats) {
  const feed = (today.feed || []).slice(0, 10);
  if (!feed.length) {
    return section({ title: 'Recent activity' }, h('p', { class: 'state-message', text: 'Nothing yet. Views, edits and unlocks will appear here.' }));
  }
  const groups = new Map();
  for (const item of feed) {
    const day = formatDate(item.at);
    if (!groups.has(day)) groups.set(day, []);
    groups.get(day).push(item);
  }
  return section({ title: 'Recent activity', summary: `The last ${plural(feed.length, 'event')}, newest first.` },
    h('div', { class: 'feed' }, [...groups].map(([day, items]) => h('div', { class: 'feed-day' },
      h('h3', { class: 'feed-date', text: day }),
      h('ol', { class: 'feed-list is-tagged' }, items.map((item) => h('li', { class: `feed-item is-${item.type}` },
        h('span', { class: 'feed-time', text: formatDateTime(item.at).slice(11) }),
        feedType(item),
        h('span', { class: 'feed-title', text: item.title }),
        feedCategory(item, cats))))))));
}

// ---- Questions and AI -----------------------------------------------------

function aiPanel(ai) {
  const q = ai.questions;
  const k = ai.kpis || {};
  const tiles = [];
  if (q && q.generated) {
    const cameUp = Math.max(0, q.generated - (q.neverShown || 0));
    tiles.push({
      label: 'Questions written',
      figure: formatNumber(q.generated),
      unit: `for ${plural(q.factsCovered, 'fact')}`,
      tone: 'ai',
      count: true,
    });
    tiles.push({
      label: 'Questions shown',
      figure: formatNumber(q.shown),
      unit: q.shown === 1 ? 'time in your reviews' : 'times in your reviews',
      note: q.neverShown ? `${formatNumber(cameUp)} of ${formatNumber(q.generated)} have come up` : 'Every question has come up',
      share: cameUp / q.generated,
      tone: 'ai',
      count: true,
    });
  }
  if (k.calls) {
    tiles.push({
      label: 'Spent on AI',
      figure: formatUSD(k.totalCost),
      unit: `across ${plural(k.calls, 'call')}`,
      tone: 'ai',
    });
  }
  if (!tiles.length) return null;
  return section({
    title: 'Questions and AI',
    actions: h('a', { class: 'link-more', href: '/#/ai', text: 'More in AI & app' }),
    className: 'overview-ai',
  }, figureTiles(tiles, { label: 'Questions and AI at a glance' }));
}
