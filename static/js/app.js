import { initTheme } from './theme.js';
import { applyChartDefaults, restyleAllCharts } from './charts.js';
import { installTimeAdapter } from './time-adapter.js';
import { renderToday, showLoadError } from './views/today.js';
import { renderProgress, initRange, showProgressLoadError } from './views/progress.js';
import { renderExplore, initExploreControls, showExploreLoadError } from './views/explore.js';
import { renderAi, initAiRange, showAiLoadError } from './views/ai.js';

export const VIEWS = ['today', 'progress', 'explore', 'ai'];

// initRange() / initExploreControls() / initAiRange() only need to wire
// their listeners once; renderProgress() / renderExplore() / renderAi()
// re-fetch every time their view becomes visible.
let progressRangeReady = false;
let aiRangeReady = false;

export function showView(name) {
  if (!VIEWS.includes(name)) return null;   // unknown hash (e.g. #main from the skip link) - leave the view alone
  VIEWS.forEach((view) => {
    const section = document.getElementById('view-' + view);
    if (section) section.hidden = view !== name;
    const link = document.querySelector('.nav-item[data-view="' + view + '"]');
    if (link) {
      if (view === name) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  });
  if (name === 'progress') {
    if (!progressRangeReady) {
      initRange();
      progressRangeReady = true;
    }
    renderProgress().catch((err) => {
      console.error('FactDari: could not load Progress', err);
      showProgressLoadError();
    });
  }
  if (name === 'explore') {
    initExploreControls();
    renderExplore().catch((err) => {
      console.error('FactDari: could not load Explore', err);
      showExploreLoadError();
    });
  }
  if (name === 'ai') {
    if (!aiRangeReady) {
      initAiRange();
      aiRangeReady = true;
    }
    renderAi().catch((err) => {
      console.error('FactDari: could not load AI usage', err);
      showAiLoadError();
    });
  }
  return name;
}

function currentViewFromHash() {
  return window.location.hash.replace('#', '') || VIEWS[0];
}

export function boot() {
  initTheme();
  // Before applyChartDefaults and before any chart exists: a time scale is
  // inert without an adapter, and Chart.js ships none.
  installTimeAdapter();
  applyChartDefaults();
  document.addEventListener('factdari:themechange', restyleAllCharts);

  showView(currentViewFromHash()) || showView(VIEWS[0]);
  window.addEventListener('hashchange', () => showView(currentViewFromHash()));

  renderToday().catch((err) => {
    console.error('FactDari: could not load Today', err);
    showLoadError();
  });

  const refresh = document.getElementById('refresh');
  if (refresh) {
    refresh.addEventListener('click', () => window.location.reload());
  }
}

document.addEventListener('DOMContentLoaded', boot);
