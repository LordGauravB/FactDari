import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  parseDay, dayNumber, dayFromNumber, addDays, daysBetween, weekdayIndex,
  monthRange, monthLabel,
} from '../../static/js/lib/dates.js';
import {
  formatDate, formatDateTime, formatHour, formatNumber, formatPercent,
  formatUSD, formatDuration, plural, daysAgo,
} from '../../static/js/lib/format.js';

test('a date-only string keeps its day in every time zone', () => {
  // pytest runs this file under the local zone and America/Los_Angeles,
  // where new Date('2026-08-23') would render as 22-08-2026.
  assert.equal(formatDate('2026-08-23'), '23-08-2026');
  assert.equal(formatDate('2025-12-22'), '22-12-2025');
});

test('a naive London datetime prints exactly as sent, 24-hour', () => {
  assert.equal(formatDateTime('2026-08-23T08:10:25'), '23-08-2026 08:10:25');
  assert.equal(formatDateTime('2026-01-04T23:59:59'), '04-01-2026 23:59:59');
  assert.equal(formatDateTime('2026-03-29T01:30:00'), '29-03-2026 01:30:00'); // UK clocks-forward night
});

test('bad or missing dates print nothing rather than a wrong date', () => {
  assert.equal(formatDate(null), '');
  assert.equal(formatDate(''), '');
  assert.equal(formatDate('2026-02-30'), '');
  assert.equal(formatDate('not a date'), '');
  assert.equal(parseDay('2026-13-01'), null);
});

test('day arithmetic is whole calendar days', () => {
  assert.equal(dayNumber('1970-01-01'), 0);
  assert.equal(dayFromNumber(dayNumber('2026-08-23')), '2026-08-23');
  assert.equal(daysBetween('2026-08-23', '2026-12-05'), 104);
  assert.equal(daysBetween('2025-12-22', '2026-12-05') + 1, 349);
  assert.equal(addDays('2025-12-31', 1), '2026-01-01');
  assert.equal(addDays('2024-02-28', 1), '2024-02-29');
  assert.equal(addDays('2026-03-28', 2), '2026-03-30'); // across the clock change
});

test('weeks start on Monday', () => {
  assert.equal(weekdayIndex('2026-12-07'), 0); // Monday
  assert.equal(weekdayIndex('2025-12-22'), 0); // Monday
  assert.equal(weekdayIndex('2026-08-23'), 6); // Sunday
});

test('month ranges and labels', () => {
  assert.deepEqual(monthRange('2025-11', '2026-02'), ['2025-11', '2025-12', '2026-01', '2026-02']);
  assert.equal(monthLabel('2025-12'), 'Dec 2025');
});

test('numbers group with commas and missing values show a dash, not 0', () => {
  assert.equal(formatNumber(1511), '1,511');
  assert.equal(formatNumber(4199), '4,199');
  assert.equal(formatNumber(5.64, 1), '5.6');
  assert.equal(formatNumber(0), '0');
  assert.equal(formatNumber(null), '—');
  assert.equal(formatNumber(''), '—');
  assert.equal(formatNumber(undefined), '—');
});

test('percentages', () => {
  assert.equal(formatPercent(13 / 147), '9%');
  assert.equal(formatPercent(0), '0%');
  assert.equal(formatPercent(0.001), '<1%');
  assert.equal(formatPercent(null), '—');
});

test('US dollars: cents from a cent up, significant figures below', () => {
  assert.equal(formatUSD(0.117), 'US$0.12');
  assert.equal(formatUSD(0), 'US$0.00');
  assert.equal(formatUSD(12.5), 'US$12.50');
  assert.equal(formatUSD(0.000137), 'US$0.00014');
  assert.equal(formatUSD(null), '—');
});

test('durations read at human scale', () => {
  assert.equal(formatDuration(5.6), '5.6 s');
  assert.equal(formatDuration(5), '5 s');
  assert.equal(formatDuration(45), '45 s');
  assert.equal(formatDuration(542), '9 min 2 s');
  assert.equal(formatDuration(540), '9 min');
  assert.equal(formatDuration(1440), '24 min');
  assert.equal(formatDuration(3840), '1 h 4 min');
  assert.equal(formatDuration(null), '—');
});

test('plurals, hours and days ago', () => {
  assert.equal(plural(1, 'day'), '1 day');
  assert.equal(plural(104, 'day'), '104 days');
  assert.equal(plural(1511, 'view'), '1,511 views');
  assert.equal(formatHour(9), '09:00');
  assert.equal(daysAgo('2026-08-23', '2026-12-05'), '104 days ago');
  assert.equal(daysAgo('2026-12-04', '2026-12-05'), 'yesterday');
  assert.equal(daysAgo('2026-12-05', '2026-12-05'), 'today');
});
