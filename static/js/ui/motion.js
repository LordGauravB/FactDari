// The page's JavaScript-driven moments: Collection's known count counts up
// the first time the page opens, and a newly earned sticker sticks on once.
// Both are decoration on top of a page that is already complete: the real
// text is in the DOM from the start, and with reduced motion nothing moves.
import { formatNumber } from '../lib/format.js';

/** Whether the visitor allows decorative motion. */
export function motionOK() {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: no-preference)').matches;
}

// A leading whole number, with en-GB thousands commas: "1,510 views".
const COUNTABLE = /^(\D*?)(\d{1,3}(?:,\d{3})+|\d+)(\D*)$/;

/**
 * Split a figure's text into what counts and what stays: "1,510 views" is
 * {before: '', value: 1510, after: ' views'}. Returns null for text that
 * must not count: dates, times, decimals, money, and numbers under 10
 * (counting to 4 is a flicker, not a count).
 */
export function countParts(text) {
  const str = String(text ?? '');
  if (/\d{2}-\d{2}-\d{4}/.test(str) || /\d[.:]\d/.test(str) || /[£$€]/.test(str)) return null;
  const match = COUNTABLE.exec(str);
  if (!match) return null;
  const value = Number(match[2].replace(/,/g, ''));
  if (!Number.isFinite(value) || value < 10) return null;
  return { before: match[1], value, after: match[3] };
}

const COUNT_MS = 650;
const easeOut = (t) => 1 - (1 - t) ** 4;

/**
 * Count each [data-count] figure under root up from zero. A screen reader
 * reads the final figure throughout (a visually hidden copy); the moving
 * copy is aria-hidden and holds the final width, so the sentence around it
 * never shifts.
 */
export function countUp(root) {
  if (!motionOK()) return;
  for (const el of root.querySelectorAll('[data-count]')) {
    const final = el.textContent;
    const parts = countParts(final);
    if (!parts) continue;
    const width = el.getBoundingClientRect().width;
    const moving = document.createElement('span');
    moving.className = 'count-moving';
    moving.setAttribute('aria-hidden', 'true');
    moving.style.setProperty('min-inline-size', `${width}px`);
    const quiet = document.createElement('span');
    quiet.className = 'visually-hidden';
    quiet.textContent = final;
    el.replaceChildren(moving, quiet);
    const start = performance.now();
    const frame = (now) => {
      if (!el.isConnected) return;
      const t = Math.min(1, (now - start) / COUNT_MS);
      moving.textContent = `${parts.before}${formatNumber(Math.round(parts.value * easeOut(t)))}${parts.after}`;
      if (t < 1) requestAnimationFrame(frame);
      else el.textContent = final;
    };
    frame(start);
  }
}

const STICKER_KEY = 'factdari.lastSticker';

function remember(key) {
  try {
    localStorage.setItem(STICKER_KEY, key);
  } catch {
    // Storage blocked: the sticker simply is not celebrated again.
  }
}

/**
 * Stick `star` on the first time this browser has it on screen as the newest
 * sticker (`key` names the unlock), then never again for it. Until then it
 * waits, hidden, so it never shows and then vanishes to make its entrance.
 * Storage failing (private mode, blocked) means no celebration, never an
 * error; reduced motion records the sticker as seen and moves nothing.
 */
export function stickWhenSeen(star, key) {
  let seen;
  try {
    seen = localStorage.getItem(STICKER_KEY) === key;
  } catch {
    return;
  }
  if (seen) return;
  if (!motionOK() || typeof IntersectionObserver !== 'function') {
    remember(key);
    return;
  }
  star.classList.add('is-waiting');
  const watcher = new IntersectionObserver((entries) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    watcher.disconnect();
    remember(key);
    star.classList.replace('is-waiting', 'is-sticking');
  }, { threshold: 0.6 });
  watcher.observe(star);
}
