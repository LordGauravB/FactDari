import { escapeHtml } from './format.js';

// One KPI tile, used by all four views. This exists because the same twelve
// lines of tile markup had been written out five times across today.js,
// progress.js, explore.js (twice) and ai.js - so the reveal hook and the
// count-up hook would have had to be added, and kept in step, in five places.
//
// `value` is the FINAL display string, already formatted by the caller (UK
// dates, currency at 4dp, "1,510", "· ms"). `count` is only the number the
// tween climbs toward; motion.js writes `value` back on the last frame, so
// formatting is never the animation's business.
export function kpiTile({
  label,
  value,
  delta = '',
  lead = false,
  count = null,
  countPrefix = '',
  countSuffix = '',
  countDecimals = 0,
}) {
  const attrs = Number.isFinite(count)
    ? ' data-countup="' + count + '"' +
      (countPrefix ? ' data-countup-prefix="' + escapeHtml(countPrefix) + '"' : '') +
      (countSuffix ? ' data-countup-suffix="' + escapeHtml(countSuffix) + '"' : '') +
      (countDecimals ? ' data-countup-decimals="' + countDecimals + '"' : '')
    : '';
  return (
    '<div class="kpi" data-reveal' + (lead ? ' data-lead' : '') + '>' +
    '<div class="kpi-label">' + escapeHtml(label) + '</div>' +
    '<div class="kpi-value"' + attrs + '>' + escapeHtml(String(value)) + '</div>' +
    (delta ? '<div class="kpi-delta">' + escapeHtml(delta) + '</div>' : '') +
    '</div>'
  );
}

// Renders a whole strip in one call. Each entry is a kpiTile() argument
// object; the first is marked as the lead tile (the one carrying the accent
// sweep) unless an entry opts out with lead: false.
export function renderKpiStrip(hostId, tiles) {
  const host = document.getElementById(hostId);
  if (!host) return;
  host.innerHTML = tiles
    .map((tile, i) => kpiTile({ lead: i === 0, ...tile }))
    .join('');
}
