// Achievements: the level, and every tier of every track as a classroom
// sticker chart. An earned tier is a gold-star sticker, stuck on slightly
// askew; the newest one sticks on once, the first time this browser sees it.
// Then the next sticker in each track, and the latest ones earned.
import { h, nextId, starGlyph } from '../dom.js';
import { section, needs, pageTitle } from '../ui/sections.js';
import { attachCard } from '../ui/hovercard.js';
import { meter, meterList } from '../charts/meter.js';
import { nearestGoals, stickerTilt, trackLabel } from '../lib/collection.js';
import { stickWhenSeen } from '../ui/motion.js';
import { formatDate, formatDateTime, formatNumber, formatShortCount, plural } from '../lib/format.js';

const TODAY = '/api/today';
const PROGRESS = '/api/progress';

export default {
  title: 'Achievements',
  endpoints: () => [TODAY, PROGRESS],
  render(results, ctx) {
    return h('div', { class: 'view-achievements' },
      pageTitle('Achievements', { symbol: 'Au', number: 79, tone: 'sticker' }),
      needs(results, [TODAY, PROGRESS], ctx.retry, (today, progress) => [
        levelBlock(today.kpis || {}, progress.achievements || {}),
        gridSection(progress.achievements || {}),
        goalsSection(progress.achievements || {}),
        recentSection(progress.achievements || {}),
      ]));
  },
};

// ---- Level --------------------------------------------------------------------

function levelBlock(k, ach) {
  const next = (k.level || 0) + 1;
  const remaining = Math.max(0, (k.xpForLevel || 0) - (k.xpIntoLevel || 0));
  return h('div', { class: 'level-block' },
    h('p', { class: 'level-figure is-hero' }, h('span', { class: 'level-word', text: 'Level' }), ' ', formatNumber(k.level)),
    h('div', { class: 'level-detail' },
      h('p', { class: 'level-caption' },
        h('strong', { text: `${formatNumber(k.xpIntoLevel)} of ${formatNumber(k.xpForLevel)} XP` }),
        ` towards level ${formatNumber(next)}, ${formatNumber(remaining)} to go. ${formatNumber(k.xp)} XP in total.`),
      meter(k.xpIntoLevel || 0, k.xpForLevel || 1, {
        label: `${formatNumber(k.xpIntoLevel)} of ${formatNumber(k.xpForLevel)} XP towards level ${formatNumber(next)}`,
      }),
      h('p', { class: 'muted level-note', text: `Level 100 also needs every sticker on the chart. ${formatNumber(ach.unlocked)} of ${formatNumber(ach.total)} so far.` })));
}

// ---- The grid -------------------------------------------------------------------

function tierState(a, nextName) {
  if (a.unlocked) return 'unlocked';
  return a.name === nextName ? 'next' : 'locked';
}

function tierCard(a, track, state) {
  const row = (term, value) => [h('dt', { text: term }), h('dd', { text: value })];
  return h('div', { class: 'card-body' },
    h('p', { class: 'card-title', text: a.name }),
    h('dl', { class: 'card-facts' },
      row('Track', trackLabel(track.track)),
      row('Target', formatNumber(a.threshold)),
      row('Reward', `${formatNumber(a.rewardXp)} XP`),
      state === 'unlocked'
        ? row('Earned', a.at ? formatDateTime(a.at) : 'Yes')
        : row('Progress', `${formatNumber(track.current)} of ${formatNumber(a.threshold)}`)));
}

function tierName(a, track, state) {
  if (state === 'unlocked') return `${a.name}: earned${a.at ? ` ${formatDate(a.at)}` : ''}`;
  if (state === 'next') return `${a.name}: next, ${formatNumber(track.current)} of ${formatNumber(a.threshold)}`;
  return `${a.name}: not yet`;
}

function gridSection(ach) {
  const tracks = ach.tracks || [];
  const all = ach.all || [];
  if (!tracks.length) {
    return section({ title: 'Sticker chart' }, h('p', { class: 'state-message', text: 'No achievements are set up in the database.' }));
  }
  const stars = new Map(); // achievement name -> its sticker
  const width = Math.max(...tracks.map((t) => t.total));
  const rows = [];
  const captionId = nextId('caption');
  const table = h('table', { class: 'ach-grid', role: 'grid', 'aria-labelledby': captionId },
    h('caption', { id: captionId, class: 'visually-hidden', text: 'Every achievement, by track. Use the arrow keys to move between tiers.' }));
  const body = h('tbody');
  let entry = null;
  for (const t of tracks) {
    const tiers = all.filter((a) => a.category === t.track).sort((a, b) => a.threshold - b.threshold);
    const tr = h('tr', {},
      h('th', { scope: 'row', class: 'ach-track' },
        h('span', { class: 'ach-track-name', text: trackLabel(t.track) }),
        h('span', { class: 'ach-track-count', text: `${formatNumber(t.unlocked)} of ${formatNumber(t.total)}` })));
    const cells = tiers.map((a) => {
      const state = tierState(a, t.nextName);
      const share = state === 'next' && a.threshold ? Math.min(1, t.current / a.threshold) : 0;
      const star = state === 'unlocked'
        ? h('span', { class: 'ach-star', style: { '--tilt': `${stickerTilt(a.name)}deg` } }, starGlyph(30))
        : null;
      if (star) stars.set(a.name, star);
      const td = h('td', {
        class: `ach-cell is-${state}`, role: 'gridcell', tabindex: '-1',
      },
      star,
      // Named by its own text (WCAG 2.5.3): the target it shows, then the
      // rest in hidden words, so "1k" is in the name a voice user can say.
      h('span', { class: 'ach-target', text: t.track === 'streak' ? `${formatNumber(a.threshold)} d` : formatShortCount(a.threshold) }),
      h('span', { class: 'visually-hidden', text: `: ${tierName(a, t, state)}` }),
      state === 'next' ? h('span', { class: 'ach-progress', 'aria-hidden': 'true' }, h('span', { class: 'ach-progress-fill', style: { '--v': share } })) : null);
      attachCard(td, () => tierCard(a, t, state));
      tr.append(td);
      if (!entry && state === 'next') entry = td;
      return td;
    });
    for (let i = tiers.length; i < width; i += 1) tr.append(h('td', { class: 'ach-cell is-empty', role: 'gridcell', 'aria-hidden': 'true' }));
    rows.push(cells);
    body.append(tr);
  }
  table.append(body);
  (entry || rows[0]?.[0])?.setAttribute('tabindex', '0');

  table.addEventListener('keydown', (e) => {
    const cell = e.target.closest('.ach-cell');
    if (!cell || e.altKey || e.ctrlKey || e.metaKey) return;
    const r = rows.findIndex((row) => row.includes(cell));
    const c = rows[r].indexOf(cell);
    let target = null;
    if (e.key === 'ArrowRight') target = rows[r][Math.min(rows[r].length - 1, c + 1)];
    else if (e.key === 'ArrowLeft') target = rows[r][Math.max(0, c - 1)];
    else if (e.key === 'ArrowDown' && rows[r + 1]) target = rows[r + 1][Math.min(c, rows[r + 1].length - 1)];
    else if (e.key === 'ArrowUp' && rows[r - 1]) target = rows[r - 1][Math.min(c, rows[r - 1].length - 1)];
    else if (e.key === 'Home') target = rows[r][0];
    else if (e.key === 'End') target = rows[r][rows[r].length - 1];
    if (target && target !== cell) {
      e.preventDefault();
      cell.setAttribute('tabindex', '-1');
      target.setAttribute('tabindex', '0');
      target.focus();
    }
  });

  // The newest sticker sticks on, once per browser, the first time it is
  // actually on screen: on opening the page, on the refresh after earning
  // it, or on scrolling down to it.
  const newest = (ach.recent || [])[0];
  const newestStar = newest && stars.get(newest.name);
  if (newestStar) stickWhenSeen(newestStar, `${newest.name}|${newest.at}`);

  const legend = h('ul', { class: 'ach-legend', 'aria-label': 'Key' },
    h('li', {}, h('span', { class: 'ach-swatch is-unlocked', 'aria-hidden': 'true' }, starGlyph(16)), 'Earned'),
    h('li', {}, h('span', { class: 'ach-swatch is-next', 'aria-hidden': 'true' }), 'Next in its track, with progress'),
    h('li', {}, h('span', { class: 'ach-swatch is-locked', 'aria-hidden': 'true' }), 'Not yet'));

  return section({
    title: 'Sticker chart',
    summary: `${formatNumber(ach.unlocked)} of ${formatNumber(ach.total)} stickers earned. Each slot shows its target.`,
  },
  legend,
  h('div', { class: 'table-region ach-region', role: 'region', tabindex: '-1', 'aria-labelledby': captionId }, table),
  h('p', { class: 'muted ach-note', text: 'Streak achievements count the days you started a review session, so they can differ slightly from the review days on the Activity page.' }));
}

// ---- Next goals -------------------------------------------------------------------

function goalsSection(ach) {
  const goals = nearestGoals((ach.tracks || []).map((t) => ({
    track: t.track, name: trackLabel(t.track), current: t.current, next: t.next, reward: t.nextRewardXp,
  })));
  if (!goals.length) {
    return section({ title: 'Next sticker in every track' }, h('p', { class: 'state-message', text: 'Every sticker is on the chart.' }));
  }
  return section({
    title: 'Next sticker in every track',
    summary: 'Nearest first.',
  }, meterList(goals.map((g) => ({
    ...g,
    chip: g.next - g.current > 0 ? `${formatNumber(g.next - g.current)} to go, +${formatNumber(g.reward)} XP` : null,
  }))));
}

// ---- Recent unlocks -----------------------------------------------------------------

function recentSection(ach) {
  const recent = ach.recent || [];
  if (!recent.length) {
    return section({ title: 'Latest stickers' }, h('p', { class: 'state-message', text: 'No stickers yet. Your first one is five reviews away.' }));
  }
  const xpByName = new Map((ach.all || []).map((a) => [a.name, a.rewardXp]));
  return section({ title: 'Latest stickers', summary: `The latest ${plural(recent.length, 'sticker')} earned.` },
    h('ol', { class: 'feed-list unlock-list' }, recent.map((r) => h('li', { class: 'feed-item is-achievement' },
      h('span', { class: 'feed-time', text: formatDate(r.at) }),
      h('span', { class: 'feed-type' }, starGlyph(14), trackLabel(r.category)),
      h('span', { class: 'feed-title', text: r.name }),
      h('span', { class: 'feed-detail', text: xpByName.has(r.name) ? `+${formatNumber(xpByName.get(r.name))} XP` : '' })))));
}
