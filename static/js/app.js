// FactDari analytics: hash routing between the five pages, data loading,
// the "Data as of" stamp and refresh. Each page lives in views/ and exports
// {title, endpoints(params), render(results, ctx)}.
import { loadAll } from './api.js';
import { formatDateTime } from './lib/format.js';
import { hideCard } from './ui/hovercard.js';
import { countUp } from './ui/motion.js';
import overview from './views/overview.js';
import activity from './views/activity.js';
import collection from './views/collection.js';
import achievements from './views/achievements.js';
import ai from './views/ai.js';

const VIEWS = { overview, activity, collection, achievements, ai };
const DEFAULT = 'overview';
const REFETCH_AFTER_MS = 5000;

const main = document.getElementById('view');
const asOf = document.getElementById('as-of');
const refreshButton = document.getElementById('refresh');

let current = null;      // {name, params}
let lastLoadedAt = 0;
let renderToken = 0;
const opened = new Set(); // pages whose opening has played in this tab

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [name, query = ''] = raw.split('?');
  const view = VIEWS[name] ? name : DEFAULT;
  return { name: view, params: new URLSearchParams(query) };
}

function markNav(name) {
  for (const link of document.querySelectorAll('.topnav a[data-route]')) {
    if (link.dataset.route === name) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
}

function stampAsOf(results) {
  const stamps = Object.values(results).map((r) => r.data?.asOf).filter(Boolean).sort();
  if (stamps.length) asOf.textContent = `Data as of ${formatDateTime(stamps[stamps.length - 1])}`;
}

export function navigate(hash) {
  if (location.hash === hash) render({ moveFocus: true });
  else location.hash = hash;
}

async function render({ moveFocus = false, isRefresh = false } = {}) {
  const route = parseHash();
  const view = VIEWS[route.name];
  const token = ++renderToken;
  const samePage = current && current.name === route.name;
  current = route;

  markNav(route.name);
  document.title = `${view.title}: FactDari analytics`;
  hideCard();

  // Hold the previous render, dimmed, while the new data loads.
  main.setAttribute('aria-busy', 'true');
  if (isRefresh) refreshButton.setAttribute('aria-busy', 'true');
  if (!samePage && !main.firstElementChild) main.replaceChildren();

  const results = await loadAll(view.endpoints(route.params));
  if (token !== renderToken) return; // a newer navigation won

  const scrollY = window.scrollY;
  const content = view.render(results, {
    params: route.params,
    navigate,
    retry: () => render({ isRefresh: true }),
  });
  // A page's opening moment plays the first time it opens in this tab: never
  // on a refresh, and never again on a return, when it would only be in the
  // way. See ui/motion.js and .is-opening in the CSS.
  const opening = !isRefresh && !opened.has(route.name);
  opened.add(route.name);
  if (opening) content.classList.add('is-opening');
  main.replaceChildren(content);
  if (opening) countUp(content);
  main.removeAttribute('aria-busy');
  refreshButton.removeAttribute('aria-busy');
  lastLoadedAt = Date.now();
  stampAsOf(results);

  if (isRefresh && samePage) window.scrollTo(0, scrollY);
  else if (moveFocus) {
    window.scrollTo(0, 0);
    (main.querySelector('h1') || main).focus({ preventScroll: true });
  }
}

window.addEventListener('hashchange', () => render({ moveFocus: true }));
refreshButton.addEventListener('click', () => render({ isRefresh: true }));

// Coming back to the tab after a session in the widget shows the new data.
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && Date.now() - lastLoadedAt > REFETCH_AFTER_MS) {
    render({ isRefresh: true });
  }
});

render();
