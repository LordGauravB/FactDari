// UK format everywhere user-facing: DD-MM-YYYY and DD-MM-YYYY HH:MM:SS.
// Never use toLocaleDateString / toLocaleString / toLocaleTimeString - they
// leak en-US month-first format, and Flask already serialises naive ISO
// datetimes for us.
function pad(n) {
  return String(n).padStart(2, '0');
}

// ISO 8601 says a DATE-ONLY string is UTC, but a string WITH a time component
// and no zone is local. So new Date('2026-08-22') is midnight UTC - which is
// 21 August in any negative-offset zone - while new Date('2026-08-22T00:00:00')
// is local midnight and stays the 22nd.
//
// The API returns both shapes: CONVERT(varchar, ..., 23) gives date-only, and
// the naive-ISO datetime provider gives the other. Rendering the same day one
// date apart depending on which endpoint it came from is the bug; forcing
// date-only strings through the local branch is the fix. Inert in the UK,
// where the offset is never negative, which is why it went unnoticed.
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

function toLocalDate(value) {
  if (typeof value === 'string' && DATE_ONLY.test(value)) {
    return new Date(value + 'T00:00:00');
  }
  return new Date(value);
}

export function formatDate(value) {
  if (!value) return '';
  const d = toLocalDate(value);
  if (Number.isNaN(d.getTime())) return '';
  return pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
}

export function formatDateTime(value) {
  if (!value) return '';
  const d = toLocalDate(value);
  if (Number.isNaN(d.getTime())) return '';
  return formatDate(value) + ' ' +
    pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

export function convertCurrency(amountUSD, toCurrency, rate) {
  return toCurrency === 'GBP' ? amountUSD * rate : amountUSD;
}

export function formatCurrency(amount, currency) {
  const symbol = currency === 'GBP' ? '£' : '$';
  return symbol + Number(amount).toFixed(4);
}

// Database content goes into innerHTML in the table renderers, so it must be
// escaped first. Facts are self-authored, but that is not a security boundary.
export function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// Thousands grouping, pinned to en-GB like every other formatter here.
//
// This exists so no module has to reach for toLocaleString directly: the bare
// call takes the BROWSER's locale, which is exactly how en-US formatting
// leaked into a UK-format UI before. tests/test_dashboard_js.py bans the bare
// API across every module, and this is the single sanctioned exception.
export function formatNumber(value, decimals = 0) {
  // null, undefined and '' must NOT become 0. Number(null) is 0 and
  // Number('') is 0, so a Number.isFinite check alone renders a missing
  // token count or cost as a confident "0" - which is a different claim
  // from "no data", and the one the reader will believe.
  if (value === null || value === undefined || value === '') return '—';
  const n = Number(value);
  if (!Number.isFinite(n)) return '—';
  return n.toLocaleString('en-GB', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}
