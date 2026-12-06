// The review calendar: a wall calendar, one page per month since the first
// review. A day you reviewed is filled in the poster colour of the category
// you viewed most that day; a quiet day is a blank square; the quiet stretch
// still going is dashed; today waits in yellow for its review. Your best run
// is framed in gold, with a gold-star sticker on its last day.
//
// Keyboard: the calendar is one listbox (one tab stop), the same pattern as
// the wall chart. Left and Right move a day, Up and Down a week, Page Up and
// Page Down a month, Home and End go to the first and last day. Where there
// is no day that way, the key keeps its native job and the page scrolls.
// The day's card opens as you move and closes on Escape.
import { h, nextId, starGlyph } from '../dom.js';
import { wireListbox } from '../ui/listbox.js';
import { dataTable } from '../ui/table.js';
import { calendarModel, calendarStep, findGaps, findRuns } from '../lib/history.js';
import { WEEKDAY_SHORT, MONTH_SHORT, monthLabel } from '../lib/dates.js';
import { formatDate, formatDuration, formatNumber, plural } from '../lib/format.js';
import { stickerTilt } from '../lib/collection.js';

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
  'August', 'September', 'October', 'November', 'December'];
const CARD_CATEGORIES = 3;

function chip(cat) {
  return h('span', { class: 'card-symbol', 'data-hue': cat?.hue, 'aria-hidden': 'true', text: cat?.symbol || '?' });
}

function dayTitle(d) {
  return `${DAY_NAMES[d.weekday]} ${formatDate(d.date)}`;
}

/** The day's accessible name: what the square and its card say, in one line. */
function dayName(d, cats, lastReview) {
  let what;
  if (d.reviewed) {
    const main = d.main !== null ? cats.get(d.main) : null;
    what = `${plural(d.views, 'fact')} viewed${main ? `, mostly ${main.category}` : ''}`;
  } else if (d.ongoing) {
    what = `no reviews since ${formatDate(lastReview)}`;
  } else {
    what = 'no reviews';
  }
  const best = d.best ? `. Best run, day ${formatNumber(d.bestDay)}` : '';
  return `${dayTitle(d)}${d.today ? ', today' : ''}: ${what}${best}`;
}

function dayCard(d, cats, model) {
  const row = (term, value) => [h('dt', { text: term }), h('dd', { text: value })];
  const top = d.categories.slice(0, CARD_CATEGORIES);
  return h('div', { class: 'card-body cal-card' },
    h('p', { class: 'card-title' }, dayTitle(d), d.today ? h('span', { class: 'chip-next', text: 'Today' }) : null),
    d.reviewed
      ? [
        h('p', { class: 'cal-card-figure', text: `${plural(d.views, 'fact')} viewed` }),
        h('dl', { class: 'card-facts' },
          row('Sessions', formatNumber(d.sessions)),
          row('Time reading', formatDuration(d.seconds))),
        top.length
          ? h('ol', { class: 'cal-card-cats', 'aria-label': 'Most viewed categories' }, top.map(([id, views]) => {
            const cat = cats.get(id);
            return h('li', {}, chip(cat), h('span', { class: 'cal-card-cat', text: cat?.category || 'Unknown category' }),
              h('span', { class: 'cal-card-n', text: formatNumber(views) }));
          }))
          : h('p', { class: 'card-hint', text: 'Every fact viewed that day has since been deleted.' }),
      ]
      : h('p', { class: 'cal-card-figure is-quiet', text: d.ongoing ? `No reviews since ${formatDate(model.lastReview)}` : 'No reviews' }),
    d.best ? h('p', { class: 'cal-card-best' }, starGlyph(16), `Best run, day ${formatNumber(d.bestDay)} of ${formatNumber(model.best.days)}`) : null,
    d.today && !d.reviewed ? h('p', { class: 'card-hint', text: 'One review today starts a new run.' }) : null);
}

/**
 * history: the /api/history payload.
 * cats: Map of category id -> {category, symbol, hue} (lib/collection.js categoryLookup).
 * compact: Overview's small version (no weekday letters, no month meters).
 */
export function reviewCalendar(history, cats, { compact = false } = {}) {
  const model = calendarModel(history);
  const listId = nextId('cal');
  const order = [];          // every in-range day, oldest first: {cell, day}
  const index = new Map();   // date -> position in order

  const cal = h('div', {
    id: listId, class: `cal${compact ? ' is-compact' : ''}`, role: 'listbox', tabindex: '0',
    'aria-roledescription': 'calendar',
    'aria-label': `Review calendar, ${formatDate(history.firstDay)} to ${formatDate(history.today)}`,
  });

  // A small calendar names the year on its first and last pages, at each
  // January, and on any month whose name comes round twice, so no two
  // pages read the same.
  const last = model.months.length - 1;
  const seen = new Map();
  for (const m of model.months) seen.set(m.month, (seen.get(m.month) || 0) + 1);
  const showYear = (m, i) => !compact || i === 0 || i === last || m.month === 1 || seen.get(m.month) > 1;

  for (const [i, m] of model.months.entries()) {
    const days = h('div', { class: 'cal-days' });
    if (!compact) {
      for (const w of WEEKDAY_SHORT) days.append(h('span', { class: 'cal-dow', 'aria-hidden': 'true', text: w[0] }));
    }
    for (let i = 0; i < m.lead; i += 1) days.append(h('span', { class: 'cal-blank', 'aria-hidden': 'true' }));
    for (const d of m.days) {
      if (!d.inRange) {
        days.append(h('span', { class: 'cal-day is-out', 'aria-hidden': 'true' }));
        continue;
      }
      const cat = d.main !== null ? cats.get(d.main) : null;
      const classes = ['cal-day'];
      if (d.reviewed) classes.push('is-reviewed');
      else classes.push(d.ongoing ? 'is-ongoing' : 'is-quiet');
      if (d.today) classes.push('is-today');
      if (d.best) classes.push('is-best');
      const cell = h('span', {
        id: `${listId}-${d.date}`,
        class: classes.join(' '),
        role: 'option',
        'aria-selected': 'false',
        'aria-label': dayName(d, cats, model.lastReview),
        'data-i': order.length,
        'data-hue': cat ? cat.hue : null,
      });
      if (d.bestEnd) {
        const star = h('span', { class: 'cal-star', 'aria-hidden': 'true', style: { '--tilt': `${stickerTilt(d.date)}deg` } }, starGlyph(compact ? 14 : 22));
        cell.append(star);
      }
      index.set(d.date, order.length);
      order.push({ cell, day: d });
      days.append(cell);
    }
    const share = model.peak > 0 ? m.views / model.peak : 0;
    // A month with no reviews is either past (an empty meter, outlined) or
    // part of the quiet stretch still going (dashed, like its days).
    const ongoing = !m.views && m.days.some((d) => d.inRange && d.ongoing);
    const month = h('div', {
      class: `cal-month${m.views ? '' : ' is-empty'}${ongoing ? ' is-ongoing' : ''}`,
      role: 'group',
      'aria-label': `${MONTH_NAMES[m.month - 1]} ${m.year}: ${m.views ? `${plural(m.views, 'fact')} viewed on ${plural(m.reviewDays, 'day')}` : 'no reviews'}`,
    },
    h('p', { class: 'cal-head', 'aria-hidden': 'true' },
      h('span', { class: 'cal-name' }, MONTH_SHORT[m.month - 1], showYear(m, i) ? h('span', { class: 'cal-year', text: ` ${m.year}` }) : null),
      h('span', { class: 'cal-views', text: m.views ? formatNumber(m.views) : '' })),
    compact ? null : h('span', { class: 'cal-meter', 'aria-hidden': 'true' },
      h('span', { class: 'cal-meter-fill', style: { '--v': share.toFixed(3) } })),
    days);
    cal.append(month);
  }

  const MOVES = {
    ArrowRight: ['day', 1], ArrowLeft: ['day', -1], ArrowDown: ['week', 1], ArrowUp: ['week', -1],
    PageDown: ['month', 1], PageUp: ['month', -1],
  };
  wireListbox(cal, order.map(({ cell, day }) => ({ cell, card: () => dayCard(day, cats, model) })), {
    // Focus lands on the last day you reviewed: the most recent thing to read.
    start: () => index.get(history.lastDay) ?? order.length - 1,
    move: (i, e) => {
      if (e.shiftKey) return null;
      if (MOVES[e.key]) {
        const [step, dir] = MOVES[e.key];
        const to = calendarStep(order[i].day.date, step, dir, history.firstDay, history.today);
        return to ? index.get(to) ?? null : null;
      }
      if (e.key === 'Home') return 0;
      if (e.key === 'End') return order.length - 1;
      return null;
    },
  });

  return { calendar: cal, model };
}

/**
 * The calendar's key: what each kind of square means, drawn with the same
 * squares. `sampleHue` lends one category's colour to the "reviewed" sample.
 */
export function calendarKey(model, { sampleHue } = {}) {
  const sample = (cls, extra = {}) => h('span', { class: `cal-day ${cls}`, 'aria-hidden': 'true', ...extra });
  const items = [
    h('li', {}, sample('is-reviewed', { 'data-hue': sampleHue }), 'A day you reviewed, in the colour of its main category'),
    h('li', {}, sample('is-quiet'), 'No reviews'),
  ];
  if (model.quietSince) items.push(h('li', {}, sample('is-ongoing'), `No reviews since ${formatDate(model.lastReview)}`));
  items.push(h('li', {}, sample('is-quiet is-today'), 'Today'));
  if (model.best) {
    items.push(h('li', { class: 'cal-key-best' }, starGlyph(18),
      `Best run: ${plural(model.best.days, 'day')}, ${formatDate(model.best.start)} to ${formatDate(model.best.end)}`));
  }
  return h('ul', { class: 'cal-key', 'aria-label': 'Key' }, items);
}

/** Which categories coloured the calendar, as chips: the colour key. */
export function calendarCategories(model, cats) {
  if (!model.mains.length) return null;
  return h('div', { class: 'cal-cats' },
    h('p', { class: 'cal-cats-title', text: 'Main category of the day' }),
    h('ul', { class: 'cal-cats-list' }, model.mains.map(([id, days]) => {
      const cat = cats.get(id);
      return h('li', { class: 'cal-cat', 'data-hue': cat?.hue },
        h('span', { class: 'cal-cat-swatch', 'aria-hidden': 'true' }),
        h('span', { class: 'cal-cat-symbol', 'aria-hidden': 'true', text: cat?.symbol || '?' }),
        h('span', { class: 'cal-cat-name', text: cat?.category || 'Unknown category' }),
        h('span', { class: 'cal-cat-days', text: plural(days, 'day') }));
    })));
}

/** The calendar's numbers: months, then runs and quiet stretches, then each review day. */
export function calendarTables(history, model, cats) {
  const months = model.months.map((m) => ({
    month: monthLabel(m.key), key: m.key, reviewDays: m.reviewDays, views: m.views, sessions: m.sessions, seconds: m.seconds,
  }));
  const runs = findRuns(history.days || []);
  const gaps = findGaps(runs, history.today);
  const stretches = [
    ...runs.map((r) => ({ kind: r.start === model.best?.start && r.end === model.best?.end ? 'Run (best)' : 'Run', ...r })),
    ...gaps.map((g) => ({ kind: g.ongoing ? 'Quiet, still going' : 'Quiet', views: null, ...g })),
  ].sort((a, b) => (a.start < b.start ? 1 : -1));
  const reviewDays = (history.days || []).filter((d) => d.views > 0).slice().reverse();
  const mainName = (d) => {
    const id = d.categories?.[0]?.[0];
    return id === undefined ? '—' : cats.get(id)?.category || 'Unknown category';
  };
  return h('div', { class: 'twin-stack' },
    dataTable({
      caption: 'Each month',
      captionHidden: false,
      columns: [
        { key: 'month', label: 'Month', value: (m) => m.key },
        { key: 'reviewDays', label: 'Review days', type: 'number', render: (m) => formatNumber(m.reviewDays) },
        { key: 'views', label: 'Facts viewed', type: 'number', render: (m) => formatNumber(m.views) },
        { key: 'sessions', label: 'Sessions', type: 'number', render: (m) => formatNumber(m.sessions) },
        { key: 'seconds', label: 'Time reading', type: 'number', render: (m) => formatDuration(m.seconds) },
      ],
      rows: months,
    }),
    dataTable({
      caption: 'Runs and quiet stretches, newest first',
      captionHidden: false,
      columns: [
        { key: 'kind', label: 'Stretch' },
        { key: 'start', label: 'From', render: (r) => formatDate(r.start) },
        { key: 'end', label: 'To', render: (r) => formatDate(r.end) },
        { key: 'days', label: 'Days', type: 'number', render: (r) => formatNumber(r.days) },
        { key: 'views', label: 'Facts viewed', type: 'number', render: (r) => (r.views === null ? '—' : formatNumber(r.views)), value: (r) => r.views ?? -1 },
      ],
      rows: stretches,
    }),
    dataTable({
      caption: 'Days with reviews, newest first',
      captionHidden: false,
      columns: [
        { key: 'date', label: 'Date', render: (d) => formatDate(d.date), value: (d) => d.date },
        { key: 'views', label: 'Facts viewed', type: 'number', render: (d) => formatNumber(d.views) },
        { key: 'main', label: 'Main category', render: mainName, value: mainName },
        { key: 'sessions', label: 'Sessions', type: 'number', render: (d) => formatNumber(d.sessions) },
        { key: 'seconds', label: 'Time reading', type: 'number', render: (d) => formatDuration(d.seconds) },
      ],
      rows: reviewDays,
    }));
}
