// Category tiles: symbols, poster colours, sticker tilts and the nearest
// goals. All pure.

const JOINERS = new Set(['&', 'and', '+']);

function wordsOf(name) {
  return String(name)
    .split(/\s+/)
    .map((w) => w.replace(/[^\p{L}\p{N}]/gu, ''))
    .filter((w) => w && !JOINERS.has(w.toLowerCase()));
}

function shape(first, second) {
  return first.toUpperCase() + (second || '').toLowerCase();
}

/**
 * Two-letter symbols for category names, by a fixed rule so a new category
 * gets one with no hand-picking:
 *   two or more words -> first letter of the first two words (General Knowledge -> Gk)
 *   one word          -> its first two letters (Animals -> An)
 * A clash takes the first letter plus the next unused letter of the name, so
 * assign in a stable order (category id), not by size, or symbols would swap
 * whenever fact counts do. Returns a Map of name -> symbol.
 */
export function assignSymbols(names) {
  const taken = new Set();
  const out = new Map();
  for (const name of names) {
    const words = wordsOf(name);
    const letters = words.join('');
    if (!letters) {
      out.set(name, '?');
      continue;
    }
    const candidates = [];
    if (words.length >= 2) candidates.push(shape(words[0][0], words[1][0]));
    candidates.push(shape(letters[0], letters[1]));
    for (const ch of letters.slice(1)) candidates.push(shape(letters[0], ch));
    let symbol = candidates.find((c) => !taken.has(c));
    for (let i = 2; !symbol; i += 1) {
      if (!taken.has(`${letters[0].toUpperCase()}${i}`)) symbol = `${letters[0].toUpperCase()}${i}`;
    }
    taken.add(symbol);
    out.set(name, symbol);
  }
  return out;
}

/** How many poster colours tokens.json defines (web.categories). */
export const CATEGORY_HUES = 16;

/**
 * A category's poster colour, 1..CATEGORY_HUES, for data-hue. It follows the
 * category's id, never its size or rank, so a colour stays with its category
 * as fact counts change. Ids past the palette wrap round.
 */
export function hueOf(id) {
  const n = Number(id);
  if (!Number.isInteger(n) || n < 1) return 1;
  return ((n - 1) % CATEGORY_HUES) + 1;
}

/**
 * Every category a page may need to name, by id: {id, category, symbol, hue}.
 * Symbols are assigned over `categories` (the tiles' list) exactly as the
 * tiles assign them, so a chip anywhere matches its tile. An id found only
 * in `extra` (a category since switched off) gets a symbol that takes none
 * of theirs.
 *   categories  [{id, category}], as /api/progress lists them
 *   extra       [{id, name}], as /api/history lists them
 */
export function categoryLookup(categories = [], extra = []) {
  const known = categories.slice().sort((a, b) => a.id - b.id);
  const symbols = assignSymbols(known.map((c) => c.category));
  const out = new Map(known.map((c) => [c.id, {
    id: c.id, category: c.category, symbol: symbols.get(c.category), hue: hueOf(c.id),
  }]));
  const missing = extra.filter((e) => !out.has(e.id)).sort((a, b) => a.id - b.id);
  if (missing.length) {
    const all = assignSymbols([...known.map((c) => c.category), ...missing.map((e) => e.name)]);
    for (const e of missing) {
      out.set(e.id, { id: e.id, category: e.name, symbol: all.get(e.name), hue: hueOf(e.id) });
    }
  }
  return out;
}

/** The share of a category known, 0..1; an empty category is 0. */
export function knownShare(known, facts) {
  if (!facts || !(known > 0)) return 0;
  return Math.min(1, known / facts);
}

/**
 * How far a sticker sits off straight, in whole degrees between -9 and 9,
 * fixed by its name: hand-stuck, but the same every visit.
 */
export function stickerTilt(key) {
  let hash = 0;
  for (const ch of String(key)) hash = (hash * 31 + ch.codePointAt(0)) >>> 0;
  return (hash % 19) - 9;
}

/**
 * Tracks with a next target, nearest to done first. A track with every tier
 * unlocked has no `next` and drops out. Ties keep the input order.
 * tracks: [{track, label, current, next}]
 */
export function nearestGoals(tracks, limit = Infinity) {
  return tracks
    .filter((t) => t.next)
    .map((t, i) => ({ ...t, share: Math.min(1, Math.max(0, (t.current || 0) / t.next)), order: i }))
    .sort((a, b) => b.share - a.share || a.order - b.order)
    .slice(0, limit)
    .map(({ order, ...t }) => t);
}

/** Plain names for the achievement tracks the database keys by category. */
export const TRACK_LABELS = {
  reviews: 'Reviews',
  known: 'Facts known',
  streak: 'Review streak',
  favorites: 'Favourites',
  edits: 'Edits',
  deletes: 'Deletions',
  adds: 'Facts added',
};

export function trackLabel(track) {
  if (TRACK_LABELS[track]) return TRACK_LABELS[track];
  const text = String(track || '');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/**
 * How often facts have come round: counts of facts by review count, in
 * fixed bins. facts: [{reviews}]. Returns [{label, from, to, count}].
 */
export const REVIEW_BINS = [
  { label: 'Never', from: 0, to: 0 },
  { label: 'Once', from: 1, to: 1 },
  { label: '2–3', from: 2, to: 3 },
  { label: '4–9', from: 4, to: 9 },
  { label: '10–19', from: 10, to: 19 },
  { label: '20+', from: 20, to: Infinity },
];

export function reviewBins(facts) {
  const counts = REVIEW_BINS.map((b) => ({ ...b, count: 0 }));
  for (const f of facts) {
    const r = Math.max(0, f.reviews || 0);
    const bin = counts.find((b) => r >= b.from && r <= b.to);
    if (bin) bin.count += 1;
  }
  return counts;
}

/**
 * Bin values (seconds) into fixed edges: edges [0, 60, 300] gives
 * [0,60), [60,300), [300, inf). Returns [{from, to, count}], to null for the
 * open last bin.
 */
export function binValues(values, edges) {
  const bins = edges.map((from, i) => ({ from, to: i + 1 < edges.length ? edges[i + 1] : null, count: 0 }));
  for (const v of values) {
    // A missing value is not zero seconds: null >= 0 is true in JavaScript.
    if (typeof v !== 'number' || !Number.isFinite(v) || v < edges[0]) continue;
    let i = bins.length - 1;
    while (i > 0 && v < bins[i].from) i -= 1;
    bins[i].count += 1;
  }
  return bins;
}

/** The busiest cell of a weekday-by-hour matrix: {day, hour, value}, or null if empty. */
export function busiest(matrix) {
  let best = null;
  matrix.forEach((row, day) => row.forEach((value, hour) => {
    if (value > 0 && (!best || value > best.value)) best = { day, hour, value };
  }));
  return best;
}

/** Totals per weekday (rows) and per hour (columns) of the same matrix. */
export function matrixTotals(matrix) {
  const byDay = matrix.map((row) => row.reduce((a, b) => a + b, 0));
  const byHour = Array.from({ length: matrix[0]?.length || 0 }, (_, h) => matrix.reduce((a, row) => a + (row[h] || 0), 0));
  return { byDay, byHour };
}
