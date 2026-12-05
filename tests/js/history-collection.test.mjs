import { test } from 'node:test';
import assert from 'node:assert/strict';

import { fillDays, findRuns, findGaps, byMonth } from '../../static/js/lib/history.js';
import {
  assignSymbols, hueOf, knownShare, nearestGoals, stickerTilt, CATEGORY_HUES,
} from '../../static/js/lib/collection.js';
import { countParts } from '../../static/js/ui/motion.js';

const DAYS = [
  { date: '2026-01-03', views: 10, sessions: 1, seconds: 60 },
  { date: '2026-01-01', views: 5, sessions: 1, seconds: 30 },
  { date: '2026-01-02', views: 7, sessions: 2, seconds: 40 },
  { date: '2026-01-06', views: 3, sessions: 1, seconds: 20 },
];

test('fillDays zero-fills every day from first to today', () => {
  const filled = fillDays(DAYS, '2026-01-01', '2026-01-07');
  assert.equal(filled.length, 7);
  assert.deepEqual(filled[3], { date: '2026-01-04', views: 0, sessions: 0, seconds: 0 });
  assert.equal(filled[5].views, 3);
  assert.deepEqual(fillDays(DAYS, '2026-01-05', '2026-01-01'), []);
});

test('findRuns joins consecutive days and sums views', () => {
  assert.deepEqual(findRuns(DAYS), [
    { start: '2026-01-01', end: '2026-01-03', days: 3, views: 22 },
    { start: '2026-01-06', end: '2026-01-06', days: 1, views: 3 },
  ]);
  assert.deepEqual(findRuns([]), []);
});

test('a run crosses a month and a year boundary', () => {
  const runs = findRuns([
    { date: '2025-12-31', views: 1 },
    { date: '2026-01-01', views: 1 },
  ]);
  assert.equal(runs.length, 1);
  assert.equal(runs[0].days, 2);
});

test('findGaps lists the quiet stretches, including the one still going', () => {
  const gaps = findGaps(findRuns(DAYS), '2026-01-10');
  assert.deepEqual(gaps, [
    { start: '2026-01-04', end: '2026-01-05', days: 2 },
    { start: '2026-01-07', end: '2026-01-10', days: 4, ongoing: true },
  ]);
  // The real quiet spell: last review 23-08-2026, today 05-12-2026.
  const quiet = findGaps([{ start: '2026-08-23', end: '2026-08-23', days: 1, views: 18 }], '2026-12-05');
  assert.equal(quiet[0].days, 104);
});

test('byMonth includes empty months', () => {
  const months = byMonth(DAYS, '2025-12-22', '2026-03-01');
  assert.deepEqual(months, [
    { month: '2025-12', views: 0 },
    { month: '2026-01', views: 25 },
    { month: '2026-02', views: 0 },
    { month: '2026-03', views: 0 },
  ]);
});

test('symbols for today\'s 16 categories follow the fixed rule', () => {
  const names = [
    'General Knowledge', 'Science', 'History', 'Technology', 'Nature',
    'Space & Astronomy', 'Geography', 'Arts & Culture', 'Mathematics',
    'Health & Medicine', 'Language & Linguistics', 'Animals', 'Plants',
    'Food & Drink', 'Earth Science', 'DIY',
  ];
  const symbols = assignSymbols(names);
  assert.deepEqual([...symbols.values()], [
    'Gk', 'Sc', 'Hi', 'Te', 'Na', 'Sa', 'Ge', 'Ac', 'Ma', 'Hm', 'Ll', 'An', 'Pl', 'Fd', 'Es', 'Di',
  ]);
  assert.equal(new Set(symbols.values()).size, names.length);
});

test('a clashing symbol takes the next unused letter', () => {
  const symbols = assignSymbols(['History', 'Hiking', 'Hi Fi']);
  assert.equal(symbols.get('History'), 'Hi');
  assert.equal(symbols.get('Hiking'), 'Hk');
  assert.equal(symbols.get('Hi Fi'), 'Hf');
});

test('a category keeps its colour by id, wrapping past the palette', () => {
  assert.equal(CATEGORY_HUES, 16);
  assert.equal(hueOf(1), 1);
  assert.equal(hueOf(16), 16);
  assert.equal(hueOf(17), 1);   // a 17th category reuses the first colour
  assert.equal(hueOf('5'), 5);  // ids can arrive as strings
  for (const bad of [0, -3, 2.5, null, undefined, 'x']) assert.equal(hueOf(bad), 1);
});

test('knownShare is the fill level, clamped to 0..1', () => {
  assert.equal(knownShare(13, 147), 13 / 147);
  assert.equal(knownShare(0, 40), 0);
  assert.equal(knownShare(5, 0), 0);    // an empty category is empty, not NaN
  assert.equal(knownShare(50, 40), 1);  // never overfills
  assert.equal(knownShare(-2, 40), 0);
});

test('a sticker tilts by its name, the same every time, within 9 degrees', () => {
  const names = ['Review 5 times', 'Know 100 facts', '3-day review streak', 'Add 5 facts', ''];
  for (const name of names) {
    const tilt = stickerTilt(name);
    assert.ok(Number.isInteger(tilt) && tilt >= -9 && tilt <= 9, `${name}: ${tilt}`);
    assert.equal(stickerTilt(name), tilt);
  }
  assert.ok(new Set(names.map(stickerTilt)).size > 1, 'stickers do not all sit at one angle');
});

test('countParts counts whole numbers and leaves dates, money and decimals alone', () => {
  assert.deepEqual(countParts('1,510 views'), { before: '', value: 1510, after: ' views' });
  assert.deepEqual(countParts('Level 12'), { before: 'Level ', value: 12, after: '' });
  assert.deepEqual(countParts('2,334 facts'), { before: '', value: 2334, after: ' facts' });
  assert.equal(countParts('4 days'), null);        // under 10: a flicker, not a count
  assert.equal(countParts('05-12-2026'), null);
  assert.equal(countParts('$12.40 spent on AI'), null);
  assert.equal(countParts('8.8%'), null);
  assert.equal(countParts('14:05'), null);
  assert.equal(countParts('12 of 40'), null);      // two numbers: which one counts?
  assert.equal(countParts('none'), null);
});

test('nearestGoals orders tracks by how close they are and drops finished ones', () => {
  const goals = nearestGoals([
    { track: 'reviews', current: 1485, next: 5000 },
    { track: 'known', current: 104, next: 300 },
    { track: 'favorites', current: 9, next: 10 },
    { track: 'edits', current: 8, next: 10 },
    { track: 'deletes', current: 23, next: 50 },
    { track: 'adds', current: 0, next: 5 },
    { track: 'done', current: 100000, next: null },
  ], 4);
  assert.deepEqual(goals.map((g) => g.track), ['favorites', 'edits', 'deletes', 'known']);
  assert.equal(goals[0].share, 0.9);
});
