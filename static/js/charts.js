// Chart styling is read from the CSS custom properties at paint time, so a
// theme change restyles every chart without duplicating the palette here.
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
  Chart.defaults.animation = false;
  Chart.defaults.plugins.legend.labels.color = token('text-secondary');
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.legend.labels.boxWidth = 8;
  Chart.defaults.plugins.tooltip.backgroundColor = token('surface');
  Chart.defaults.plugins.tooltip.titleColor = token('text');
  Chart.defaults.plugins.tooltip.bodyColor = token('text-secondary');
  Chart.defaults.plugins.tooltip.borderColor = token('border-strong');
  Chart.defaults.plugins.tooltip.borderWidth = 1;
  Chart.defaults.plugins.tooltip.cornerRadius = 0;
  Chart.defaults.elements.bar.borderRadius = 0;
  Chart.defaults.elements.point.radius = 2;
  Chart.defaults.elements.line.tension = 0;
}
