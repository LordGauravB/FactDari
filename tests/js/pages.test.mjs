// Pure helpers behind the Activity, Collection, Achievements and AI pages.
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  reviewBins, binValues, busiest, matrixTotals, trackLabel,
} from '../../static/js/lib/collection.js';
import { formatShortCount, formatMs, formatUSD } from '../../static/js/lib/format.js';
import { heatStep, HEAT_STEPS } from '../../static/js/charts/heatmap.js';
import { dayTicks } from '../../static/js/charts/history.js';
import { addDays } from '../../static/js/lib/dates.js';

test('reviewBins counts facts by how often they came round', () => {
  const facts = [0, 0, 1, 2, 3, 4, 9, 10, 19, 20, 250].map((reviews) => ({ reviews }));
  assert.deepEqual(reviewBins(facts).map((b) => [b.label, b.count]), [
    ['Never', 2], ['Once', 1], ['2–3', 2], ['4–9', 2], ['10–19', 2], ['20+', 2],
  ]);
  assert.equal(reviewBins([]).every((b) => b.count === 0), true);
});

test('binValues uses half-open bins and an open last bin', () => {
  const bins = binValues([0, 59, 60, 119, 120, 5000, -1, null], [0, 60, 120]);
  assert.deepEqual(bins, [
    { from: 0, to: 60, count: 2 },
    { from: 60, to: 120, count: 2 },
    { from: 120, to: null, count: 2 },
  ]);
});

test('busiest finds the peak cell and ignores an empty matrix', () => {
  const m = [[0, 2, 0], [5, 0, 1], [0, 5, 0]];
  assert.deepEqual(busiest(m), { day: 1, hour: 0, value: 5 }); // first of a tie wins
  assert.equal(busiest([[0, 0], [0, 0]]), null);
  assert.deepEqual(matrixTotals(m), { byDay: [2, 6, 5], byHour: [5, 7, 1] });
});

test('heatStep: zero is the lightest step, the maximum the darkest', () => {
  assert.equal(heatStep(0, 100), 1);
  assert.equal(heatStep(1, 100), 2);
  assert.equal(heatStep(100, 100), HEAT_STEPS);
  assert.equal(heatStep(50, 100), 4);
  assert.equal(heatStep(5, 0), 1);
  for (let v = 1; v <= 107; v += 1) {
    const step = heatStep(v, 107);
    assert.ok(step >= 2 && step <= HEAT_STEPS, `value ${v} gave step ${step}`);
  }
});

test('track labels are plain UK English, unknown tracks capitalised', () => {
  assert.equal(trackLabel('favorites'), 'Favourites');
  assert.equal(trackLabel('deletes'), 'Deletions');
  assert.equal(trackLabel('quizzes'), 'Quizzes');
});

test('formatShortCount shortens round thousands only', () => {
  assert.equal(formatShortCount(5), '5');
  assert.equal(formatShortCount(1000), '1k');
  assert.equal(formatShortCount(100000), '100k');
  assert.equal(formatShortCount(1485), '1,485');
  assert.equal(formatShortCount(null), '—');
});

test('formatMs reads at human scale', () => {
  assert.equal(formatMs(716), '716 ms');
  assert.equal(formatMs(1853.2), '1.9 s');
  assert.equal(formatMs(13000), '13 s');
  assert.equal(formatMs(null), '—');
});

test('formatUSD with fixed places lines neighbouring values up', () => {
  assert.equal(formatUSD(0.0812, 4), 'US$0.0812');
  assert.equal(formatUSD(0.0087, 4), 'US$0.0087');
  assert.equal(formatUSD(0.01, 4), 'US$0.0100');
  assert.equal(formatUSD(0.1, 2), 'US$0.10');
  assert.equal(formatUSD(0.00014), 'US$0.00014');
});

test('dayTicks pins both ends and keeps month labels clear of them', () => {
  const dates = [];
  for (let d = '2025-12-22'; d <= '2026-12-05'; d = addDays(d, 1)) dates.push(d);
  const ticks = dayTicks(dates);
  assert.deepEqual(ticks[0], { index: 0, label: '22-12-2025', align: 'start' });
  assert.deepEqual(ticks.at(-1), { index: dates.length - 1, label: '05-12-2026', align: 'end' });
  const jan = ticks.find((t) => t.label === 'Jan 2026');
  assert.equal(jan, undefined, '01-01-2026 is within 18 days of the start, so it is skipped');
  assert.ok(ticks.some((t) => t.label === 'Feb'));
  assert.ok(!ticks.some((t) => t.label === 'Dec'), '01-12-2026 is too close to the end label');
  assert.deepEqual(dayTicks([]), []);
});

test('failed AI calls are counted, never rounded away', async () => {
  const { failedCalls } = await import('../../static/js/views/ai.js');
  const ai = {
    kpis: { calls: 758, successRate: 99.9 },
    byOperation: [{ calls: 683, successes: 683 }, { calls: 75, successes: 74 }],
  };
  assert.equal(failedCalls(ai), 1);
  // Without per-task successes it falls back to the rate.
  assert.equal(failedCalls({ kpis: { calls: 1000, successRate: 99.5 } }), 5);
  assert.equal(failedCalls({ kpis: { calls: 10, successRate: 100 }, byOperation: [] }), 0);
});
