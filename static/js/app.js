import { initTheme } from './theme.js';
import { applyChartDefaults } from './charts.js';

export const VIEWS = ['today', 'progress', 'explore', 'ai'];

export function boot() {
  initTheme();
  applyChartDefaults();
  document.addEventListener('factdari:themechange', applyChartDefaults);
}

document.addEventListener('DOMContentLoaded', boot);
