import { initTheme } from './theme.js';
import { applyChartDefaults } from './charts.js';

export const VIEWS = ['today', 'progress', 'explore', 'ai'];

export function showView(name) {
  const target = VIEWS.includes(name) ? name : VIEWS[0];
  VIEWS.forEach((view) => {
    const section = document.getElementById('view-' + view);
    if (section) section.hidden = view !== target;
    const link = document.querySelector('.nav-item[data-view="' + view + '"]');
    if (link) {
      if (view === target) {
        link.setAttribute('aria-current', 'page');
      } else {
        link.removeAttribute('aria-current');
      }
    }
  });
  return target;
}

function currentViewFromHash() {
  return window.location.hash.replace('#', '') || VIEWS[0];
}

export function boot() {
  initTheme();
  applyChartDefaults();
  document.addEventListener('factdari:themechange', applyChartDefaults);

  showView(currentViewFromHash());
  window.addEventListener('hashchange', () => showView(currentViewFromHash()));
}

document.addEventListener('DOMContentLoaded', boot);
