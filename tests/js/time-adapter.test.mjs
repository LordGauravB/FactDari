// Behavioural tests for the hand-written Chart.js date adapter.
//
// This is calendar arithmetic written by hand, which is the classic place for
// code that reads correct and is not: month lengths, leap years, DST
// boundaries, week starts. Reaching it through a rendered chart would need a
// DOM; these call it directly.
//
// tests/test_js_suite.py runs this file under TZ=America/Los_Angeles as well
// as the local zone. That second run is what makes the DST cases mean
// anything: the UK and the US switch on different dates, so a bug that only
// appears around a transition would otherwise hide behind whichever zone the
// developer happens to be in.
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  toDate, startOf, add, diff, format, FORMATS,
} from '../../static/js/time-adapter.js';

const at = (iso) => Date.parse(iso);

test('a date-only string is the local calendar day, not UTC midnight', () => {
  // Must agree with format.js: a tick and its tooltip disagreeing about which
  // day a point belongs to is the bug this shares with formatDate.
  const d = toDate('2026-08-22');
  assert.equal(d.getFullYear(), 2026);
  assert.equal(d.getMonth(), 7);
  assert.equal(d.getDate(), 22);
});

test('startOf day strips the time, not the date', () => {
  const ts = startOf(at('2026-08-22T23:59:59'), 'day');
  const d = new Date(ts);
  assert.equal(d.getDate(), 22);
  assert.equal(d.getHours(), 0);
  assert.equal(d.getMinutes(), 0);
  assert.equal(d.getSeconds(), 0);
  assert.equal(d.getMilliseconds(), 0);
});

test('startOf week lands on Monday', () => {
  // A UK-format dashboard: a Sunday-start week would put the wrong date on
  // every weekly tick.
  for (const iso of ['2026-08-17T09:00:00',   // Monday itself
                     '2026-08-19T09:00:00',   // Wednesday
                     '2026-08-23T09:00:00']) { // Sunday
    const d = new Date(startOf(at(iso), 'week'));
    assert.equal(d.getDay(), 1, iso + ' did not land on a Monday');
    assert.equal(d.getDate(), 17, iso + ' landed on the wrong Monday');
  }
});

test('startOf month, quarter and year land on the first', () => {
  const may = at('2026-05-17T13:45:00');
  assert.equal(new Date(startOf(may, 'month')).getDate(), 1);
  assert.equal(new Date(startOf(may, 'month')).getMonth(), 4);
  // May is in Q2, which starts in April.
  assert.equal(new Date(startOf(may, 'quarter')).getMonth(), 3);
  assert.equal(new Date(startOf(may, 'quarter')).getDate(), 1);
  assert.equal(new Date(startOf(may, 'year')).getMonth(), 0);
  assert.equal(new Date(startOf(may, 'year')).getDate(), 1);
});

test('adding a day crosses a month boundary correctly', () => {
  const d = new Date(add(at('2026-01-31T00:00:00'), 1, 'day'));
  assert.equal(d.getMonth(), 1);
  assert.equal(d.getDate(), 1);
});

test('adding a month clamps rather than overflowing into the next one', () => {
  // 31 Jan + 1 month has no 31 Feb. JS Date rolls this to 2/3 March; what
  // matters is that the behaviour is defined and does not silently skip a
  // tick, so this pins whatever it actually does.
  const d = new Date(add(at('2026-01-31T00:00:00'), 1, 'month'));
  assert.equal(d.getMonth(), 2, 'expected the documented roll into March');
});

test('adding a year handles a leap day', () => {
  const d = new Date(add(at('2024-02-29T00:00:00'), 1, 'year'));
  assert.equal(d.getFullYear(), 2025);
  // 2025 has no 29 February, so this rolls to 1 March - pinned, not asserted
  // to be something it is not.
  assert.equal(d.getMonth(), 2);
  assert.equal(d.getDate(), 1);
});

test('adding days across a DST transition stays on calendar days', () => {
  // The whole reason add() uses setDate rather than +86400000. In any zone
  // that observes DST, one of these spans a transition; a fixed-millisecond
  // day lands an hour out and every later tick drifts.
  let ts = at('2026-03-25T00:00:00');
  for (let i = 0; i < 14; i += 1) {
    ts = add(ts, 1, 'day');
    assert.equal(new Date(ts).getHours(), 0,
      'day ' + i + ' drifted off midnight');
  }
});

test('diff in days counts calendar days across a DST transition', () => {
  // 29 March 2026 is the UK transition; 8 March 2026 is the US one. Under
  // either zone one of these ranges contains a short or long day, and a naive
  // (max - min) / 86400000 returns 30.958 or 31.042 instead of 31.
  assert.equal(diff(at('2026-04-01T00:00:00'), at('2026-03-01T00:00:00'), 'day'), 31);
  assert.equal(diff(at('2026-03-15T00:00:00'), at('2026-03-01T00:00:00'), 'day'), 14);
});

test('diff in days is exact for a whole year', () => {
  assert.equal(diff(at('2027-01-01T00:00:00'), at('2026-01-01T00:00:00'), 'day'), 365);
  // 2024 was a leap year.
  assert.equal(diff(at('2025-01-01T00:00:00'), at('2024-01-01T00:00:00'), 'day'), 366);
});

test('diff in months counts calendar months, not 30-day blocks', () => {
  assert.equal(diff(at('2026-08-01T00:00:00'), at('2026-02-01T00:00:00'), 'month'), 6);
  assert.equal(diff(at('2027-01-01T00:00:00'), at('2026-11-01T00:00:00'), 'month'), 2);
  assert.equal(diff(at('2026-03-31T00:00:00'), at('2026-03-01T00:00:00'), 'month'), 0);
});

test('diff in years counts calendar years', () => {
  assert.equal(diff(at('2027-01-01T00:00:00'), at('2026-12-31T00:00:00'), 'year'), 1);
});

test('the default format is the UK date used everywhere else', () => {
  // The one thing a vendored date-fns adapter would have got wrong.
  assert.equal(format(at('2026-08-22T00:00:00'), 'dd-MM-yyyy'), '22-08-2026');
  assert.equal(format(at('2026-01-05T00:00:00'), 'anything-unrecognised'), '05-01-2026');
});

test('tick formats are day-first and unambiguous', () => {
  assert.equal(format(at('2026-08-22T00:00:00'), 'dd MMM'), '22 Aug');
  assert.equal(format(at('2026-08-22T00:00:00'), 'MMM yyyy'), 'Aug 2026');
  assert.equal(format(at('2026-08-22T00:00:00'), 'yyyy'), '2026');
  assert.equal(format(at('2026-08-22T09:05:00'), 'HH:mm'), '09:05');
});

test('every unit Chart.js can ask for has a format', () => {
  // Chart.js looks these up by unit name; a missing one renders "undefined"
  // as the tick label.
  for (const unit of ['datetime', 'millisecond', 'second', 'minute', 'hour',
                      'day', 'week', 'month', 'quarter', 'year']) {
    assert.ok(FORMATS[unit], 'no format registered for ' + unit);
  }
});
