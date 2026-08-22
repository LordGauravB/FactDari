import { formatDate } from './format.js';

// A minimal Chart.js date adapter, so a chart can use a real time scale.
//
// Chart.js ships no date adapter: a `type: 'time'` scale is inert without one.
// The usual answer is chartjs-adapter-date-fns, which means vendoring date-fns
// as well - a large dependency whose whole job is locale-aware formatting,
// which is precisely what this project forbids (CLAUDE.md: en-US month-first
// leaks are the reason toLocaleDateString is banned). This implements the six
// functions Chart.js actually calls, formats every label through the project's
// own formatDate, and adds nothing to the offline footprint.
//
// Day granularity is what the data has (CONVERT(varchar, ..., 23) produces
// YYYY-MM-DD), so the sub-day units are implemented for completeness rather
// than because anything reaches them.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

function pad(n) {
  return String(n).padStart(2, '0');
}

// The same rule format.js uses: a bare YYYY-MM-DD is midnight UTC by the ISO
// spec, which is the previous day west of Greenwich. Both must agree, or a
// tick and its tooltip disagree about which day a point is on.
export function toDate(value) {
  if (value instanceof Date) return value;
  if (typeof value === 'number') return new Date(value);
  if (typeof value === 'string' && DATE_ONLY.test(value)) {
    return new Date(value + 'T00:00:00');
  }
  return new Date(value);
}

export function startOf(timestamp, unit, weekday) {
  const d = new Date(timestamp);
  switch (unit) {
    case 'second': d.setMilliseconds(0); break;
    case 'minute': d.setSeconds(0, 0); break;
    case 'hour': d.setMinutes(0, 0, 0); break;
    case 'day': d.setHours(0, 0, 0, 0); break;
    case 'week': {
      d.setHours(0, 0, 0, 0);
      // Monday, not Sunday: this is a UK-format dashboard throughout.
      const target = typeof weekday === 'number' ? weekday : 1;
      d.setDate(d.getDate() - ((d.getDay() - target + 7) % 7));
      break;
    }
    case 'month': d.setDate(1); d.setHours(0, 0, 0, 0); break;
    case 'quarter':
      d.setMonth(Math.floor(d.getMonth() / 3) * 3, 1);
      d.setHours(0, 0, 0, 0);
      break;
    case 'year': d.setMonth(0, 1); d.setHours(0, 0, 0, 0); break;
    default: break;   // millisecond, or anything unknown: unchanged
  }
  return +d;
}

export function add(timestamp, amount, unit) {
  const d = new Date(timestamp);
  switch (unit) {
    case 'millisecond': return timestamp + amount;
    case 'second': return timestamp + amount * 1000;
    case 'minute': return timestamp + amount * 60000;
    case 'hour': return timestamp + amount * 3600000;
    // setDate/setMonth, not arithmetic on milliseconds: a day is not always
    // 86,400,000ms. Adding a fixed day across a DST boundary lands an hour
    // out, and every tick after it drifts.
    case 'day': d.setDate(d.getDate() + amount); return +d;
    case 'week': d.setDate(d.getDate() + amount * 7); return +d;
    case 'month': d.setMonth(d.getMonth() + amount); return +d;
    case 'quarter': d.setMonth(d.getMonth() + amount * 3); return +d;
    case 'year': d.setFullYear(d.getFullYear() + amount); return +d;
    default: return timestamp;
  }
}

export function diff(max, min, unit) {
  const a = new Date(min);
  const b = new Date(max);
  switch (unit) {
    case 'millisecond': return max - min;
    case 'second': return (max - min) / 1000;
    case 'minute': return (max - min) / 60000;
    case 'hour': return (max - min) / 3600000;
    // Calendar days, computed from local midnights, so a DST boundary inside
    // the range does not produce 29.96 days.
    case 'day': return Math.round((startOf(max, 'day') - startOf(min, 'day')) / 86400000);
    case 'week': return Math.round((startOf(max, 'day') - startOf(min, 'day')) / 604800000);
    case 'month':
      return (b.getFullYear() - a.getFullYear()) * 12 + (b.getMonth() - a.getMonth());
    case 'quarter':
      return ((b.getFullYear() - a.getFullYear()) * 12
              + (b.getMonth() - a.getMonth())) / 3;
    case 'year': return b.getFullYear() - a.getFullYear();
    default: return max - min;
  }
}

// The format tokens below are ours alone - Chart.js only ever passes back a
// string it got from formats(), so this does not need to be a general-purpose
// date formatter.
export function format(timestamp, fmt) {
  const d = new Date(timestamp);
  switch (fmt) {
    case 'HH:mm': return pad(d.getHours()) + ':' + pad(d.getMinutes());
    case 'HH:mm:ss': return pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    case 'dd MMM': return pad(d.getDate()) + ' ' + MONTHS[d.getMonth()];
    case 'MMM yyyy': return MONTHS[d.getMonth()] + ' ' + d.getFullYear();
    case 'yyyy': return String(d.getFullYear());
    // Default is the project's UK date, so tooltips and the data-table
    // fallback read identically to every other date in the dashboard.
    default: return formatDate(d);
  }
}

export const FORMATS = {
  datetime: 'dd-MM-yyyy HH:mm:ss',
  millisecond: 'HH:mm:ss',
  second: 'HH:mm:ss',
  minute: 'HH:mm',
  hour: 'HH:mm',
  day: 'dd MMM',
  week: 'dd MMM',
  month: 'MMM yyyy',
  quarter: 'MMM yyyy',
  year: 'yyyy',
};

// The pure functions above are exported so tests/js/time-adapter.test.mjs can
// exercise them directly. Hand-written calendar arithmetic - DST boundaries,
// month lengths, week starts - is exactly the kind of code that reads correct
// and is not, and reaching it through a rendered chart would need a DOM.

// Idempotent: app.js calls this once at boot, but a second call must not
// double-register or throw.
let installed = false;

export function installTimeAdapter() {
  if (installed || typeof Chart === 'undefined') return installed;
  Chart._adapters._date.override({
    _id: 'factdari',
    init() {},
    formats: () => FORMATS,
    parse: (value) => {
      const d = toDate(value);
      return Number.isNaN(d.getTime()) ? null : +d;
    },
    format,
    add,
    diff,
    startOf,
    endOf: (timestamp, unit) => add(startOf(timestamp, unit), 1, unit) - 1,
  });
  installed = true;
  return installed;
}
