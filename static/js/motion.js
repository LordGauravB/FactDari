// Entry motion for the dashboard. One module so every view choreographs the
// same way and there is exactly one place that honours prefers-reduced-motion.
//
// The contract with the CSS (base.css "Entry motion", components.css .split):
//   * a container gets .reveal-group, which arms the rest state
//   * each animated child carries [data-reveal] and gets --i stamped on it
//   * .is-revealed on the container releases them, staggered by --i
//
// The rest state deliberately lives behind .reveal-group rather than on
// [data-reveal] alone: markup that this module never reaches (JS disabled, an
// exception thrown mid-render) stays fully visible instead of invisible.

import { formatNumber } from './format.js';

const REDUCED = '(prefers-reduced-motion: reduce)';

// Long enough that the rAF pair normally wins the race and the transition
// plays; short enough that a reader never sees a blank view if it does not.
const RELEASE_FALLBACK_MS = 120;

export function prefersReducedMotion() {
  return typeof window.matchMedia === 'function'
    && window.matchMedia(REDUCED).matches;
}

// Cheap ease-out. Matches the CSS cubic-bezier(0.2, 0.8, 0.2, 1) closely
// enough that a counting number and a growing bar feel like one gesture.
function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3);
}

function formatTick(el, value) {
  const decimals = Number(el.dataset.countupDecimals || 0);
  const prefix = el.dataset.countupPrefix || '';
  const suffix = el.dataset.countupSuffix || '';
  return prefix + formatNumber(value, decimals) + suffix;
}

// Counts every [data-countup] under root from zero to its target.
//
// The element must ALREADY contain its final text: this reads it, animates
// over the top, and writes the original string back on the last frame. That
// way the displayed value is whatever the view formatted - the tween never
// gets to invent a format, and a cancelled or errored animation still leaves
// the correct number on screen.
export function countUp(root, { duration = 900 } = {}) {
  const targets = Array.from(root.querySelectorAll('[data-countup]'));
  if (!targets.length) return;

  if (prefersReducedMotion()) return;  // final text is already in the DOM

  targets.forEach((el) => {
    const end = Number(el.dataset.countup);
    if (!Number.isFinite(end)) return;
    const finalText = el.textContent;
    // Reserve the final width before the first tick, so a strip of KPI cards
    // does not visibly reflow as "9" grows into "1,510".
    el.style.minWidth = el.getBoundingClientRect().width + 'px';

    const start = performance.now();
    const step = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      if (progress >= 1) {
        el.textContent = finalText;
        el.style.minWidth = '';
        return;
      }
      el.textContent = formatTick(el, end * easeOutCubic(progress));
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

// Releases the staggered reveal for one container.
export function reveal(root) {
  // Progress, Explore and AI re-render every time their view is shown. Without
  // clearing the released state first, .is-revealed is still on the container
  // from last time and the freshly stamped children skip their entrance.
  root.classList.remove('is-revealed');
  root.classList.add('reveal-group');
  Array.from(root.querySelectorAll('[data-reveal]')).forEach((el, i) => {
    el.style.setProperty('--i', String(i));
  });
  // Two frames: the first lets the browser apply the rest state that
  // .reveal-group just armed, the second changes it. Releasing in the same
  // frame the class was added gives the engine nothing to transition between,
  // and the elements simply appear.
  //
  // The setTimeout is not a duplicate - it is the safety net. requestAnimationFrame
  // is throttled to a crawl (or stopped outright) in a background tab, so a
  // dashboard opened in one and read later would sit at opacity 0 with no
  // frame ever arriving to release it. A timer still fires there. Adding the
  // class twice is harmless; never adding it hides the whole view.
  const release = () => root.classList.add('is-revealed');
  requestAnimationFrame(() => requestAnimationFrame(release));
  setTimeout(release, RELEASE_FALLBACK_MS);
}

// Grows the segments of a .split bar from zero to their data-width share.
export function growSplit(root) {
  Array.from(root.querySelectorAll('.split-seg')).forEach((seg, i) => {
    seg.style.setProperty('--i', String(i));
    seg.style.width = '0';
    // Assigned in a later frame than the 0-width rest state so there is a
    // value to transition from - with the same background-tab fallback as
    // reveal(), or the bar stays at zero width instead of merely unanimated.
    const grow = () => { seg.style.width = seg.dataset.width; };
    requestAnimationFrame(() => requestAnimationFrame(grow));
    setTimeout(grow, RELEASE_FALLBACK_MS);
  });
}

// The single call a view makes after writing its markup.
export function animateIn(root) {
  if (!root) return;
  reveal(root);
  countUp(root);
  growSplit(root);
}

// Chart.js animation settings, resolved against the same reduced-motion
// preference so charts and DOM never disagree about whether motion is on.
export function chartAnimation() {
  if (prefersReducedMotion()) return false;
  return { duration: 700, easing: 'easeOutQuart' };
}
