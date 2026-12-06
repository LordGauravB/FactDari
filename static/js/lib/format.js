// Every user-facing number and date on the page goes through this module.
//
// UK formats: DD-MM-YYYY and DD-MM-YYYY HH:MM:SS (24-hour), London time as
// the API sent it. Numbers use Intl.NumberFormat pinned to en-GB; never a
// bare toLocaleString, which takes the browser's locale and leaks en-US
// formats (tests/test_web_page.py bans it).
import { parseDay, parseTime, daysBetween } from './dates.js';

const DASH = '—';

function pad(n) {
  return String(n).padStart(2, '0');
}

// A missing value must read as "no data", never as a confident 0:
// Number(null) and Number('') are both 0.
function toNumberOrNull(value) {
  if (value === null || value === undefined || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

export function formatDate(value) {
  const d = parseDay(value);
  return d ? `${pad(d.day)}-${pad(d.month)}-${d.year}` : '';
}

export function formatDateTime(value) {
  const d = parseDay(value);
  const t = parseTime(value);
  if (!d || !t) return formatDate(value);
  return `${formatDate(value)} ${pad(t.hour)}:${pad(t.minute)}:${pad(t.second)}`;
}

/** '09:00' for hour 9. */
export function formatHour(hour) {
  return `${pad(hour)}:00`;
}

const numberFormats = new Map();
function numberFormat(options) {
  const key = JSON.stringify(options);
  if (!numberFormats.has(key)) numberFormats.set(key, new Intl.NumberFormat('en-GB', options));
  return numberFormats.get(key);
}

export function formatNumber(value, decimals = 0) {
  const n = toNumberOrNull(value);
  if (n === null) return DASH;
  return numberFormat({ minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(n);
}

/** Round thousands as '1k', '100k'; anything else in full ('1,485'). For targets. */
export function formatShortCount(value) {
  const n = toNumberOrNull(value);
  if (n === null) return DASH;
  if (Math.abs(n) >= 1000 && n % 1000 === 0) return `${formatNumber(n / 1000)}k`;
  return formatNumber(n);
}

/** Share 0..1 as a whole percentage; a small non-zero share reads '<1%', not '0%'. */
export function formatPercent(share) {
  const n = toNumberOrNull(share);
  if (n === null) return DASH;
  if (n > 0 && n < 0.005) return '<1%';
  return `${Math.round(n * 100)}%`;
}

/**
 * US dollars, which is what the AI providers bill in, by one rule everywhere
 * on the page: under a dollar, two significant figures with the trailing
 * zero kept (US$0.12, US$0.077, US$0.0087, US$0.00050). Figures read side by
 * side then keep the same precision, one cost reads the same wherever it
 * appears, and a fraction of a cent never shows as US$0.00. From a dollar
 * up, and for nothing at all, it is dollars and cents (US$12.50, US$0.00).
 */
export function formatUSD(value) {
  const n = toNumberOrNull(value);
  if (n === null) return DASH;
  // From 0.995 two significant figures would round to "1.0", which is not
  // how money is written.
  if (n === 0 || Math.abs(n) >= 0.995) {
    return numberFormat({ style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n);
  }
  return numberFormat({ style: 'currency', currency: 'USD', minimumSignificantDigits: 2, maximumSignificantDigits: 2 }).format(n);
}

/** Human-scale durations: '5.6 s', '45 s', '9 min 2 s', '24 min', '1 h 4 min'. */
export function formatDuration(seconds) {
  const n = toNumberOrNull(seconds);
  if (n === null || n < 0) return DASH;
  if (n < 10) {
    const rounded = Math.round(n * 10) / 10;
    return `${Number.isInteger(rounded) ? rounded : rounded.toFixed(1)} s`;
  }
  const whole = Math.round(n);
  if (whole < 60) return `${whole} s`;
  if (whole < 600) {
    const m = Math.floor(whole / 60);
    const s = whole % 60;
    return s ? `${m} min ${s} s` : `${m} min`;
  }
  if (whole < 3600) return `${Math.round(whole / 60)} min`;
  const totalMinutes = Math.round(whole / 60);
  const h = Math.floor(totalMinutes / 60);
  const m = totalMinutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

/** A latency in milliseconds, at human scale: '820 ms', '6.4 s'. */
export function formatMs(ms) {
  const n = toNumberOrNull(ms);
  if (n === null || n < 0) return DASH;
  if (n < 1000) return `${formatNumber(n)} ms`;
  return formatDuration(n / 1000);
}

/** '1 day', '104 days', with thousands grouping. */
export function plural(count, singular, pluralWord = `${singular}s`) {
  return `${formatNumber(count)} ${count === 1 ? singular : pluralWord}`;
}

/** 'today', 'yesterday' or '104 days ago', counted between London dates. */
export function daysAgo(day, today) {
  const n = daysBetween(day, today);
  if (!Number.isFinite(n)) return '';
  if (n <= 0) return 'today';
  if (n === 1) return 'yesterday';
  return `${plural(n, 'day')} ago`;
}
