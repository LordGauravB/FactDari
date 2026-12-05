// DOM building without innerHTML. Fact text, category names and achievement
// names come from the database; they only ever reach the page as text nodes.
// Inline styles go through the CSSOM (style.setProperty), which the page's
// Content-Security-Policy allows, never through a style attribute.

const SVG_NS = 'http://www.w3.org/2000/svg';

function apply(el, attrs) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === 'text') el.textContent = String(value);
    else if (key === 'style') {
      for (const [prop, v] of Object.entries(value)) el.style.setProperty(prop, String(v));
    } else if (key.startsWith('on') && typeof value === 'function') {
      el.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (value === true) el.setAttribute(key, '');
    else el.setAttribute(key, String(value));
  }
}

function append(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

/** h('p', {class: 'x'}, 'text', childNode) */
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  apply(el, attrs);
  append(el, children);
  return el;
}

/** Same as h() for SVG elements. */
export function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  apply(el, attrs);
  append(el, children);
  return el;
}

const UK_DATE = /(\d{2}-\d{2}-\d{4}(?: \d{2}:\d{2}:\d{2})?)/;

/**
 * Text with each DD-MM-YYYY date kept on one line: browsers break a line
 * after a hyphen, which splits '23-08-' from '2026'. Non-strings pass through.
 */
export function keepDates(text) {
  if (typeof text !== 'string') return text;
  return text.split(UK_DATE).map((part, i) => (i % 2 ? h('span', { class: 'nowrap', text: part }) : part)).filter((part) => part !== '');
}

let uid = 0;
/** A page-unique id for aria wiring. */
export function nextId(prefix = 'id') {
  uid += 1;
  return `${prefix}-${uid}`;
}

/** The small dashed box that means "never seen" everywhere on the page. */
export function gapGlyph(size = 10) {
  return s('svg', { class: 'glyph glyph-gap', width: size, height: size, viewBox: '0 0 10 10', 'aria-hidden': 'true', focusable: 'false' },
    s('rect', { x: 0.75, y: 0.75, width: 8.5, height: 8.5, fill: 'none', 'stroke-width': 1.5, 'stroke-dasharray': '2 1.5' }));
}

/** A drawn tick for "none left": used where a category has no gaps. */
export function tickGlyph(size = 12) {
  return s('svg', { class: 'glyph glyph-tick', width: size, height: size, viewBox: '0 0 12 12', 'aria-hidden': 'true', focusable: 'false' },
    s('path', { d: 'M2 6.5 4.8 9.2 10 3', fill: 'none', 'stroke-width': 1.75, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}

/** A gold-star sticker: an earned achievement on the sticker chart. */
export function starGlyph(size = 26) {
  return s('svg', { class: 'glyph glyph-star', width: size, height: size, viewBox: '0 0 24 24', 'aria-hidden': 'true', focusable: 'false' },
    s('path', { d: 'M12 1.9 15.1 8.2 22 9.2 17 14.1 18.2 21 12 17.7 5.8 21 7 14.1 2 9.2 8.9 8.2Z', 'stroke-width': 1.3, 'stroke-linejoin': 'round' }));
}
