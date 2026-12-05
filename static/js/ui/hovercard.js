// One shared detail card for tiles and cells. It opens on hover or keyboard
// focus, stays open while the pointer moves onto it, and closes on Escape,
// on leaving, or on blur (WCAG 1.4.13). The card repeats what the trigger's
// accessible name already says, so it is hidden from assistive technology.
//
// Interest invokers (interestfor) would do this declaratively, but they are
// not in Firefox or Safari yet and their polyfill would load from a CDN,
// which this page's Content-Security-Policy forbids.

const card = document.getElementById('hovercard');
const hasPopover = typeof HTMLElement !== 'undefined' && Object.hasOwn(HTMLElement.prototype, 'popover');
const GAP = 8;
let owner = null;
let hideTimer = 0;
let showTimer = 0;
// A pointer sweeping across the grid should not flash a card over the row
// below; the card opens once the pointer rests on a trigger this long.
const INTENT_MS = 200;

function isOpen() {
  return hasPopover ? card.matches(':popover-open') : card.classList.contains('is-open');
}

function place(trigger) {
  const t = trigger.getBoundingClientRect();
  const c = card.getBoundingClientRect();
  const vw = document.documentElement.clientWidth;
  const vh = window.innerHeight;
  let top = t.bottom + GAP;
  if (top + c.height > vh - GAP && t.top - GAP - c.height > GAP) top = t.top - GAP - c.height;
  let left = t.left + t.width / 2 - c.width / 2;
  left = Math.max(GAP, Math.min(left, vw - c.width - GAP));
  card.style.setProperty('top', `${Math.round(top)}px`);
  card.style.setProperty('left', `${Math.round(left)}px`);
}

export function showCard(trigger, content) {
  clearTimeout(hideTimer);
  if (!card) return;
  owner = trigger;
  card.replaceChildren(content);
  if (!isOpen()) {
    if (hasPopover) card.showPopover();
    else card.classList.add('is-open');
  }
  place(trigger);
}

export function hideCard() {
  clearTimeout(hideTimer);
  clearTimeout(showTimer);
  owner = null;
  if (!card || !isOpen()) return;
  if (hasPopover) card.hidePopover();
  else card.classList.remove('is-open');
}

/** Close after a short grace period, so the pointer can cross onto the card. */
export function hideSoon() {
  clearTimeout(hideTimer);
  hideTimer = setTimeout(hideCard, 120);
}

/** Wire a trigger: build() returns the card's content when it opens. */
export function attachCard(trigger, build) {
  const open = () => {
    clearTimeout(showTimer);
    showCard(trigger, build());
  };
  trigger.addEventListener('pointerenter', (e) => {
    if (e.pointerType === 'touch') return;
    clearTimeout(showTimer);
    // Already open on a neighbour: follow at once. Otherwise wait for intent.
    if (isOpen()) open();
    else showTimer = setTimeout(open, INTENT_MS);
  });
  trigger.addEventListener('pointerleave', () => {
    clearTimeout(showTimer);
    hideSoon();
  });
  trigger.addEventListener('focus', open);
  trigger.addEventListener('blur', hideCard);
}

if (card) {
  card.addEventListener('pointerenter', () => clearTimeout(hideTimer));
  card.addEventListener('pointerleave', hideSoon);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && owner) hideCard();
  });
  window.addEventListener('scroll', () => { if (owner) place(owner); }, { passive: true });
}
