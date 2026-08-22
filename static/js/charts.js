// Chart styling is read from the CSS custom properties at paint time, so a
// theme change restyles every chart without duplicating the palette here.
import { chartAnimation } from './motion.js';

export const CATEGORICAL_CAP = 6;

export function token(name) {
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue('--' + name)
    .trim();
  if (!value) {
    // An unknown token resolves to '' and Chart.js accepts it silently,
    // painting the element invisible. Fail loudly instead.
    console.warn('FactDari: unknown design token --' + name);
  }
  return value;
}

export function categoricalRamp(count) {
  if (count > CATEGORICAL_CAP) {
    throw new Error(
      'FactDari: ' + count + ' series exceeds the ' + CATEGORICAL_CAP +
      '-colour cap. Use a sorted bar chart with direct labels instead.'
    );
  }
  const ramp = [];
  for (let i = 1; i <= CATEGORICAL_CAP; i += 1) ramp.push(token('cat-' + i));
  return ramp.slice(0, count);
}

// Live chart instances, so a theme change can restyle what is already drawn.
// Chart.defaults only affects charts constructed AFTER it changes.
const registry = new Map();

export function registerChart(key, chart) {
  registry.set(key, chart);
  return chart;
}

export function unregisterChart(key) {
  registry.delete(key);
}

// Destroys the chart registered under `key`, if any, and forgets it.
//
// Every view-level chart lives inside a host whose innerHTML the renderer
// replaces wholesale, which puts a BRAND NEW canvas in the document. The
// obvious `Chart.getChart(canvas)` therefore always returns undefined, and
// the previous Chart instance - still bound to the detached canvas - is
// never destroyed. It leaks, and it stays in this registry, so a later
// theme change tries to restyle a chart that is no longer on the page.
//
// Call this BEFORE writing the new markup, and on the empty-data path too:
// a renderer that bails out to an empty state must also drop the chart that
// was there a moment ago.
export function destroyChart(key) {
  const chart = registry.get(key);
  if (chart && typeof chart.destroy === 'function') chart.destroy();
  registry.delete(key);
}

export function restyleAllCharts() {
  applyChartDefaults();
  registry.forEach((chart, key) => {
    if (!chart || !chart.config) return;
    // Guarded per chart: categoricalRamp throws above the six-colour cap, and
    // one offending dataset must not stop every other chart from restyling.
    try {
      (chart.data.datasets || []).forEach((set) => {
        if (Array.isArray(set.backgroundColor)) {
          set.backgroundColor = categoricalRamp(set.backgroundColor.length);
        } else if (set.factdariToken) {
          const resolved = token(set.factdariToken);
          // Re-resolve BOTH: a line chart's visible stroke is borderColor,
          // while backgroundColor only paints the legend swatch and points.
          // Only rewrite properties that were already strings, so this never
          // invents a border on a dataset that had none.
          if (typeof set.backgroundColor === 'string') set.backgroundColor = resolved;
          if (typeof set.borderColor === 'string') set.borderColor = resolved;
        }
      });
      chart.update('none');
    } catch (err) {
      console.error('FactDari: could not restyle chart', key, err);
    }
  });
}

export function applyChartDefaults() {
  if (typeof Chart === 'undefined') return;
  Chart.defaults.color = token('text-secondary');
  Chart.defaults.borderColor = token('border');
  Chart.defaults.font.family = token('font-ui');
  Chart.defaults.font.size = 12;
  // Charts draw themselves in alongside the DOM reveal. chartAnimation()
  // returns false under prefers-reduced-motion, so this is the same switch
  // the rest of the page obeys rather than a second, divergent one.
  Chart.defaults.animation = chartAnimation();
  Chart.defaults.plugins.legend.labels.color = token('text-secondary');
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.legend.labels.boxWidth = 8;
  Chart.defaults.plugins.tooltip.backgroundColor = token('surface');
  Chart.defaults.plugins.tooltip.titleColor = token('text');
  Chart.defaults.plugins.tooltip.bodyColor = token('text-secondary');
  Chart.defaults.plugins.tooltip.borderColor = token('border-strong');
  Chart.defaults.plugins.tooltip.borderWidth = 1;
  Chart.defaults.plugins.tooltip.cornerRadius = parseInt(token('radius-sm'), 10) || 0;
  Chart.defaults.plugins.tooltip.padding = 10;
  // Rounded caps on bars, a slight curve on lines: the chart has to belong to
  // the same family as the cards around it.
  Chart.defaults.elements.bar.borderRadius = 6;
  Chart.defaults.elements.bar.borderSkipped = 'bottom';
  Chart.defaults.elements.point.radius = 0;
  Chart.defaults.elements.point.hoverRadius = 5;
  Chart.defaults.elements.line.tension = 0.35;
  Chart.defaults.elements.line.borderWidth = 2;
}
