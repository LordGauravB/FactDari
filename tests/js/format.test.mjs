// Behavioural tests for static/js/format.js.
//
// The UK-format rule was previously enforced only by source inspection: a
// test asserted that formatDate calls getDate/getMonth/getFullYear, which
// says nothing about the order they end up in. These check the output.
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  formatDate, formatDateTime, formatNumber, formatCurrency,
  convertCurrency, escapeHtml,
} from '../../static/js/format.js';

test('formatDate is day-first, zero-padded', () => {
  // The whole point of not using toLocaleDateString: this must not come out
  // as 08-22-2026 on a machine set to en-US.
  assert.equal(formatDate('2026-08-22T19:48:46'), '22-08-2026');
  assert.equal(formatDate('2026-01-05T00:00:00'), '05-01-2026');
});

test('formatDate distinguishes day from month unambiguously', () => {
  // A date where day and month could be swapped without looking wrong is
  // the only one that proves the order.
  assert.equal(formatDate('2026-03-11T12:00:00'), '11-03-2026');
});

test('formatDateTime is 24-hour with a space separator', () => {
  assert.equal(formatDateTime('2026-08-22T19:48:46'), '22-08-2026 19:48:46');
  // Midnight and noon are where a 12-hour slip shows up.
  assert.equal(formatDateTime('2026-08-22T00:05:09'), '22-08-2026 00:05:09');
  assert.equal(formatDateTime('2026-08-22T12:00:00'), '22-08-2026 12:00:00');
});

test('formatDate reads a date-only string as that calendar day', () => {
  // ISO 8601 makes a bare YYYY-MM-DD mean midnight UTC, which is the previous
  // day in every negative-offset zone - so /api/progress' CONVERT(...,23)
  // dates rendered one day early west of Greenwich while the datetime
  // endpoints rendered correctly. tests/test_js_suite.py runs this whole file
  // a second time under TZ=America/Los_Angeles, which is what makes this
  // assertion mean anything.
  assert.equal(formatDate('2026-08-22'), '22-08-2026');
  assert.equal(formatDate('2026-01-01'), '01-01-2026');
  // Year boundaries are where an off-by-one day is most visible.
  assert.equal(formatDate('2026-12-31'), '31-12-2026');
});

test('formatDate and formatDateTime return empty for unusable input', () => {
  for (const bad of [null, undefined, '', 'not-a-date']) {
    assert.equal(formatDate(bad), '');
    assert.equal(formatDateTime(bad), '');
  }
});

test('formatNumber groups thousands in en-GB regardless of host locale', () => {
  assert.equal(formatNumber(1510), '1,510');
  assert.equal(formatNumber(795), '795');
  assert.equal(formatNumber(1234567), '1,234,567');
});

test('formatNumber honours a decimal count exactly', () => {
  // The count-up tween formats intermediate frames through this; a drifting
  // decimal count makes the number visibly change width mid-animation.
  assert.equal(formatNumber(12.34, 1), '12.3');
  assert.equal(formatNumber(12, 1), '12.0');
  assert.equal(formatNumber(0.5, 2), '0.50');
});

test('formatNumber returns an em dash for values that are not numbers', () => {
  // null and '' are the interesting ones: Number(null) and Number('') are
  // both 0, so a Number.isFinite check alone renders missing data as a
  // confident "0". Found by this test on the day it was written.
  for (const bad of [null, undefined, '', NaN, Infinity, -Infinity, 'abc']) {
    assert.equal(formatNumber(bad), '—');
  }
  // Genuine zero still renders as zero.
  assert.equal(formatNumber(0), '0');
});

test('formatCurrency keeps four decimals', () => {
  // AI costs are fractions of a penny; two decimals would render most calls
  // as $0.00 and make the whole panel look broken.
  assert.equal(formatCurrency(0.0044), '$0.0044');
  assert.equal(formatCurrency(0.00004), '$0.0000');
  assert.equal(formatCurrency(0.1163, 'GBP'), '£0.1163');
});

test('convertCurrency only applies the rate for GBP', () => {
  assert.equal(convertCurrency(10, 'GBP', 0.8), 8);
  assert.equal(convertCurrency(10, 'USD', 0.8), 10);
});

test('escapeHtml neutralises every character that can break out of markup', () => {
  assert.equal(escapeHtml('<script>alert(1)</script>'),
    '&lt;script&gt;alert(1)&lt;/script&gt;');
  assert.equal(escapeHtml('a "b" \'c\''), 'a &quot;b&quot; &#39;c&#39;');
});

test('escapeHtml escapes ampersands FIRST', () => {
  // If & were escaped after <, the &lt; it just produced would become
  // &amp;lt; and render as literal "&lt;" text.
  assert.equal(escapeHtml('&<'), '&amp;&lt;');
  assert.equal(escapeHtml('&amp;'), '&amp;amp;');
});

test('escapeHtml returns empty string for null and undefined', () => {
  assert.equal(escapeHtml(null), '');
  assert.equal(escapeHtml(undefined), '');
  // but not for legitimately falsy values
  assert.equal(escapeHtml(0), '0');
  assert.equal(escapeHtml(false), 'false');
});
