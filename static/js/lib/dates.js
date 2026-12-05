// Calendar dates for the analytics page.
//
// The API sends dates as naive London wall-clock strings: 'YYYY-MM-DD' for a
// calendar date, 'YYYY-MM-DDTHH:MM:SS' for a London time. Neither is an
// instant, so neither ever goes through Date: a Date re-reads the value in
// the viewer's time zone, and 'YYYY-MM-DD' parses as UTC midnight, which
// renders a day early anywhere west of Greenwich. Instead a date stays three
// integers, and day arithmetic runs on whole day numbers.
//
// Temporal.PlainDate is the platform's answer to the same problem, but it is
// not in every browser yet and its fallback is a CDN polyfill, which this
// page's Content-Security-Policy forbids. Integer calendar maths gives the
// same guarantee with no dependency.

const DAY = /^(\d{4})-(\d{2})-(\d{2})/;
const TIME = /T(\d{2}):(\d{2})(?::(\d{2}))?/;

export const MONTH_SHORT = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];
export const WEEKDAY_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function pad(n) {
  return String(n).padStart(2, '0');
}

/** {year, month, day} from 'YYYY-MM-DD...' or null when it is not a real date. */
export function parseDay(value) {
  if (typeof value !== 'string') return null;
  const m = DAY.exec(value);
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  const day = Number(m[3]);
  if (month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) return null;
  return { year, month, day };
}

/** {hour, minute, second} from the time part of 'YYYY-MM-DDTHH:MM[:SS]', or null. */
export function parseTime(value) {
  if (typeof value !== 'string') return null;
  const m = TIME.exec(value);
  if (!m) return null;
  return { hour: Number(m[1]), minute: Number(m[2]), second: Number(m[3] || 0) };
}

function isLeap(year) {
  return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0;
}

export function daysInMonth(year, month) {
  return [31, isLeap(year) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1];
}

// Days since 1970-01-01 in the proleptic Gregorian calendar (Hinnant's
// days_from_civil). Pure integer maths: no time zone can touch it.
function toNumber({ year, month, day }) {
  const y = month <= 2 ? year - 1 : year;
  const era = Math.floor(y / 400);
  const yoe = y - era * 400;
  const doy = Math.floor((153 * (month + (month > 2 ? -3 : 9)) + 2) / 5) + day - 1;
  const doe = yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy;
  return era * 146097 + doe - 719468;
}

function fromNumber(n) {
  const z = n + 719468;
  const era = Math.floor(z / 146097);
  const doe = z - era * 146097;
  const yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
  const doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
  const mp = Math.floor((5 * doy + 2) / 153);
  const day = doy - Math.floor((153 * mp + 2) / 5) + 1;
  const month = mp + (mp < 10 ? 3 : -9);
  return { year: yoe + era * 400 + (month <= 2 ? 1 : 0), month, day };
}

export function dayNumber(value) {
  const parts = parseDay(value);
  return parts ? toNumber(parts) : NaN;
}

export function dayFromNumber(n) {
  const { year, month, day } = fromNumber(n);
  return `${year}-${pad(month)}-${pad(day)}`;
}

export function addDays(value, count) {
  return dayFromNumber(dayNumber(value) + count);
}

/** Whole days from a to b: daysBetween('2026-08-23', '2026-12-05') === 104. */
export function daysBetween(a, b) {
  return dayNumber(b) - dayNumber(a);
}

/** 0 for Monday through 6 for Sunday, the UK week. */
export function weekdayIndex(value) {
  // 1970-01-01 was a Thursday, index 3.
  return (((dayNumber(value) + 3) % 7) + 7) % 7;
}

/** 'YYYY-MM' for the month a date falls in. */
export function monthKey(value) {
  return typeof value === 'string' ? value.slice(0, 7) : '';
}

/** Every month key from a to b inclusive, in order. */
export function monthRange(fromKey, toKey) {
  const out = [];
  let [y, m] = fromKey.split('-').map(Number);
  const [ty, tm] = toKey.split('-').map(Number);
  while (y < ty || (y === ty && m <= tm)) {
    out.push(`${y}-${pad(m)}`);
    m += 1;
    if (m > 12) { m = 1; y += 1; }
  }
  return out;
}

/** 'Dec 2025' for '2025-12'. */
export function monthLabel(key) {
  const [y, m] = key.split('-').map(Number);
  return `${MONTH_SHORT[m - 1]} ${y}`;
}
