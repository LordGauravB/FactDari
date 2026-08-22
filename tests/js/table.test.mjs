// Behavioural tests for the pure functions in static/js/table.js.
//
// Run: node --test tests/js/
// Also run by pytest via tests/test_js_suite.py, so one `pytest` covers both
// languages.
//
// Everything here was previously covered only by source-inspection tests in
// tests/test_dashboard_js.py, which can tell you a comparator EXISTS but not
// that it sorts correctly. sortRows' blanks-last rule and pager's off-by-one
// arithmetic are exactly the kind of logic that reads fine and is wrong.
import test from 'node:test';
import assert from 'node:assert/strict';

import { sortRows, pager } from '../../static/js/table.js';

test('sortRows orders numbers numerically, not lexically', () => {
  const rows = [{ n: 9 }, { n: 100 }, { n: 20 }];
  assert.deepEqual(sortRows(rows, 'n', 'asc').map((r) => r.n), [9, 20, 100]);
  assert.deepEqual(sortRows(rows, 'n', 'desc').map((r) => r.n), [100, 20, 9]);
});

test('sortRows sorts numeric strings numerically', () => {
  // The Reviews column arrives as a number, but a format: callback or a JSON
  // change can turn it into a string. "100" < "9" lexically.
  const rows = [{ n: '9' }, { n: '100' }, { n: '20' }];
  assert.deepEqual(sortRows(rows, 'n', 'asc').map((r) => r.n), ['9', '20', '100']);
});

test('sortRows puts blanks last in BOTH directions', () => {
  // "never reviewed" must not float to the top of a descending sort and
  // claim to be the most-reviewed row.
  const rows = [{ n: 5 }, { n: null }, { n: 1 }, { n: undefined }];
  const asc = sortRows(rows, 'n', 'asc').map((r) => r.n);
  const desc = sortRows(rows, 'n', 'desc').map((r) => r.n);
  assert.deepEqual(asc.slice(0, 2), [1, 5]);
  assert.equal(asc.slice(2).every((v) => v === null || v === undefined), true);
  assert.deepEqual(desc.slice(0, 2), [5, 1]);
  assert.equal(desc.slice(2).every((v) => v === null || v === undefined), true);
});

test('sortRows compares strings case-insensitively via localeCompare', () => {
  // A plain < comparison puts every capitalised name before every lowercase
  // one, so "apple" would sort after "Zebra".
  const rows = [{ s: 'Zebra' }, { s: 'apple' }, { s: 'Mango' }];
  assert.deepEqual(sortRows(rows, 's', 'asc').map((r) => r.s),
    ['apple', 'Mango', 'Zebra']);
});

test('sortRows does not mutate the array it was given', () => {
  // views/explore.js keeps the unsorted rows and re-sorts on every header
  // click; an in-place sort would make each click compound the last.
  const rows = [{ n: 3 }, { n: 1 }, { n: 2 }];
  const snapshot = rows.map((r) => r.n);
  sortRows(rows, 'n', 'asc');
  assert.deepEqual(rows.map((r) => r.n), snapshot);
});

test('sortRows leaves equal values in their original order', () => {
  const rows = [{ n: 1, id: 'a' }, { n: 1, id: 'b' }, { n: 1, id: 'c' }];
  assert.deepEqual(sortRows(rows, 'n', 'asc').map((r) => r.id), ['a', 'b', 'c']);
});

test('pager renders nothing when everything fits on one page', () => {
  assert.equal(pager({ index: 0, size: 50, total: 50 }), '');
  assert.equal(pager({ index: 0, size: 50, total: 7 }), '');
  assert.equal(pager(null), '');
});

test('pager counts from 1, not 0', () => {
  // The offset is 0-based; the label a human reads is not.
  const html = pager({ index: 0, size: 50, total: 795 });
  assert.match(html, /1&ndash;50 of 795/);
});

test('pager reports the right window on a middle page', () => {
  const html = pager({ index: 3, size: 50, total: 795 });
  assert.match(html, /151&ndash;200 of 795/);
});

test('pager never claims more rows than exist on the last page', () => {
  // 795 rows at 50/page: the last page holds 45, so the label must stop at
  // 795 rather than running on to 800.
  const html = pager({ index: 15, size: 50, total: 795 });
  assert.match(html, /751&ndash;795 of 795/);
});

test('pager disables Prev on the first page and Next on the last', () => {
  const first = pager({ index: 0, size: 50, total: 795 });
  assert.match(first, /data-page="-1" disabled/);
  assert.equal(/data-page="1" disabled/.test(first), false);

  const last = pager({ index: 15, size: 50, total: 795 });
  assert.match(last, /data-page="16" disabled/);
  assert.equal(/data-page="14" disabled/.test(last), false);
});

test('pager disables both buttons on an exact final page', () => {
  // 100 rows at 50/page = pages 0 and 1; page 1 is last with no remainder,
  // which is where a ceil/floor slip shows up.
  const last = pager({ index: 1, size: 50, total: 100 });
  assert.match(last, /data-page="2" disabled/);
  assert.match(last, /51&ndash;100 of 100/);
});

test('pager keeps Next enabled on the page before the last', () => {
  // The case that separates ceil from floor. 795 rows at 50/page is 16 pages
  // (0..15). floor(795/50) - 1 = 14, so a floor slip disables Next on page
  // 14 and the final 45 rows become unreachable - while every assertion
  // about page 0 and page 15 still passes, because 15 >= 14 as well.
  const secondToLast = pager({ index: 14, size: 50, total: 795 });
  assert.equal(/data-page="15" disabled/.test(secondToLast), false,
    'Next must stay enabled on the second-to-last page');
  assert.match(secondToLast, /701&ndash;750 of 795/);

  // ...and it really is the last page that disables it.
  assert.match(pager({ index: 15, size: 50, total: 795 }), /data-page="16" disabled/);
});

test('pager handles a total that is an exact multiple of the page size', () => {
  // 800 rows at 50/page is exactly 16 pages, where ceil and floor differ by
  // one in the other direction.
  const last = pager({ index: 15, size: 50, total: 800 });
  assert.match(last, /751&ndash;800 of 800/);
  assert.match(last, /data-page="16" disabled/);
  const before = pager({ index: 14, size: 50, total: 800 });
  assert.equal(/data-page="15" disabled/.test(before), false);
});

test('pager gives both buttons an accessible name', () => {
  const html = pager({ index: 1, size: 50, total: 795 });
  assert.match(html, /aria-label="Previous page"/);
  assert.match(html, /aria-label="Next page"/);
});
