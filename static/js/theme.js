// Three-state theme: 'system' (no stamp, follows the OS), 'light', 'dark'.
const THEME_KEY = 'factdari-theme';
const THEME_ORDER = ['system', 'light', 'dark'];

export function readStoredTheme() {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    return THEME_ORDER.includes(stored) ? stored : 'system';
  } catch (e) {
    return 'system';
  }
}

function applyTheme(theme) {
  const root = document.documentElement;
  if (theme === 'system') {
    root.removeAttribute('data-theme');
  } else {
    root.setAttribute('data-theme', theme);
  }
  const label = document.querySelector('[data-theme-label]');
  if (label) label.textContent = theme.charAt(0).toUpperCase() + theme.slice(1);
}

export function setTheme(theme) {
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch (e) {
    // Non-fatal: private mode blocks writes. The theme still applies for this page view.
  }
  applyTheme(theme);
  document.dispatchEvent(new CustomEvent('factdari:themechange', { detail: { theme } }));
}

export function initTheme() {
  applyTheme(readStoredTheme());

  const toggle = document.getElementById('theme-toggle');
  if (toggle) {
    toggle.addEventListener('click', () => {
      const current = readStoredTheme();
      const next = THEME_ORDER[(THEME_ORDER.indexOf(current) + 1) % THEME_ORDER.length];
      setTheme(next);
    });
  }

  // When following the OS, a system change must repaint the charts.
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    if (readStoredTheme() === 'system') {
      document.dispatchEvent(new CustomEvent('factdari:themechange', { detail: { theme: 'system' } }));
    }
  });
}
