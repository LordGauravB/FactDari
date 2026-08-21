# UI Rebuild — Phase 2: Shell — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 2,439-line `analytics.css` and 4,120-line `analytics.js` with a token-driven shell — sidebar navigation, page header, and a component library — so the dashboard renders again in the Precision Console direction.

**Architecture:** Salvage the four reusable cores from `analytics.js` (theme, tokens, formatting, chart defaults) into focused modules, then build `base.css` + `components.css` on Phase 1's tokens. The template becomes a shell with four empty view containers; Phases 3–6 fill them. Everything built for the old 56-section IA is deleted rather than migrated.

**Tech Stack:** Flask/Jinja2, vanilla ES modules, Chart.js, CSS custom properties. No build tooling, no new runtime dependencies.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md)

**Predecessor:** [Phase 1 — Token System](2026-08-21-ui-rebuild-phase-1-tokens.md) (complete; `tokens.json` is the source of truth)

## Global Constraints

- **Never write a literal colour** in any CSS, JS, or template file. Every colour is `var(--token)`. Phase 2 extends this rule to the template, which currently escapes it.
- **Radius `0`, no shadows, no gradients.** Separation is by 1px rules only.
- **Categorical ramp capped at 6.** Exceeding it is a **test failure**, not a console warning.
- **Tabular numerals** — every numeric display uses `var(--font-mono)` with `font-variant-numeric: tabular-nums`.
- **UK date formats only** — `DD-MM-YYYY` and `DD-MM-YYYY HH:MM:SS`. Never `toLocaleDateString()`, `toLocaleString()`, or `isoformat()` for display.
- **Accessibility:** exactly one `<h1>`; exactly one `<main>`; `h3` only inside an `h2` section; no `<header>` inside a panel; visible 2px focus ring with offset on every interactive element; touch targets ≥44×44px.
- **No external network hosts.** Fonts are already self-hosted; Chart.js is not, and Task 5 fixes that.
- **`prefers-reduced-motion: reduce`** drops all durations to 0.
- **Do not touch** `analytics_factdari.py`'s query logic, `factdari.py`, `gamification.py`, `config.py`, `tokens.json`, or `tokens_generated.py`.

---

## File Structure

| File | Responsibility |
|---|---|
| `static/js/theme.js` *(create)* | Three-state theme: system / light / dark. Salvaged from `analytics.js:8-56`. |
| `static/js/charts.js` *(create)* | `token()`, `categoricalRamp()`, `applyChartDefaults()`. Salvaged from `analytics.js:59-100`. |
| `static/js/format.js` *(create)* | `formatDate`, `formatDateTime`, `convertCurrency`, `formatCurrency`. Salvaged from `analytics.js:165-180, 2771-2790`. |
| `static/js/app.js` *(create)* | Shell boot: view routing, sidebar state, wiring the above. |
| `static/css/base.css` *(create)* | Reset, document type, layout primitives, focus, reduced motion. |
| `static/css/components.css` *(create)* | The twelve components. |
| `static/img/icons.svg` *(create)* | Lucide sprite. |
| `static/vendor/chart.umd.js` *(create)* | Self-hosted Chart.js. |
| `templates/analytics_factdari.html` *(rewrite)* | Shell only — four empty view containers. |
| `static/css/analytics.css` *(delete)* | Superseded. |
| `static/js/analytics.js` *(delete)* | Superseded; its four reusable cores are salvaged first. |
| `tests/test_dashboard_css.py` *(rewrite)* | Same rules, pointed at the new stylesheets. |
| `tests/test_dashboard_js.py` *(rewrite)* | Same rules, pointed at the new modules. |
| `tests/test_dashboard_shell.py` *(create)* | Accessibility structure of the template. |
| `tests/test_dashboard_assets.py` *(modify)* | Add the no-external-host and self-hosted-Chart.js assertions. |

---

## Scoping decision, stated explicitly

**Phase 2 ships an empty dashboard, deliberately.** The four views render their shell, heading and an `EmptyState` naming the phase that fills them. Migrating the 56 old sections into the new shell only to rewrite them again in Phases 3–6 would be pure waste, and the old markup references tokens that no longer exist.

So after Phase 2 the dashboard **looks** correct and **contains no data**. That is progress from Phase 1, where it does not render at all.

---

## Two defects discovered while reading the current code

Both are fixed in this phase.

1. **Chart.js loads from `https://cdn.jsdelivr.net`** — the only external network dependency left in the template. The fonts were self-hosted specifically for offline safety; this was missed. With no network the dashboard currently renders zero charts. Task 5.
2. **The template contains two hardcoded colours** — `#3b82f6` and `rgba(59, 130, 246, 0.2)` in the loading screen's inline `<style>` — and **no test catches them**, because `test_dashboard_css.py` scans only `analytics.css` and `test_dashboard_js.py` scans only `analytics.js`. Neither reads the template's own styles. Task 6 closes both the defect and the test gap.

---

### Task 1: Salvage the reusable core into modules

**Files:**
- Create: `static/js/theme.js`, `static/js/charts.js`, `static/js/format.js`
- Test: `tests/test_dashboard_js.py` (rewrite)

**Interfaces:**
- Consumes: `static/css/tokens.css` custom properties from Phase 1.
- Produces — later tasks import these as ES modules:
  - `theme.js`: `export function initTheme()`, `export function setTheme(theme)`, `export function readStoredTheme()`
  - `charts.js`: `export function token(name)`, `export function categoricalRamp(count)`, `export function applyChartDefaults()`
  - `format.js`: `export function formatDate(value)`, `export function formatDateTime(value)`, `export function convertCurrency(amountUSD, toCurrency)`, `export function formatCurrency(amount, currency)`

- [ ] **Step 1: Read the code being salvaged**

Open `static/js/analytics.js` and read these exact ranges — you are moving this logic, not reinventing it:
- lines 8–56 — theme constants, `readStoredTheme`, `applyTheme`, `setTheme`, the toggle click handler, the `matchMedia` listener
- lines 59–100 — `token`, `CATEGORICAL_CAP`, `categoricalRamp`, `applyChartDefaults`
- lines 142–180 — currency config, `formatDateTime`, `formatDate`
- lines 2771–2790 — `convertCurrency`, `formatCurrency`

- [ ] **Step 2: Write the failing test**

Replace the entire contents of `tests/test_dashboard_js.py`:

```python
"""Enforcement tests for the dashboard's JavaScript modules."""
import io
import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS_DIR = os.path.join(REPO_ROOT, "static", "js")
MODULES = ("theme.js", "charts.js", "format.js", "app.js")


def _src(name):
    return io.open(os.path.join(JS_DIR, name), encoding="utf-8").read()


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)//.*$", "", text)


@pytest.mark.parametrize("name", MODULES)
def test_module_exists(name):
    assert os.path.exists(os.path.join(JS_DIR, name)), f"{name} is missing"


@pytest.mark.parametrize("name", MODULES)
def test_no_hex_colour_literals(name):
    found = re.findall(r"#[0-9a-fA-F]{3,8}\b", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal hex colours: {found}"


@pytest.mark.parametrize("name", MODULES)
def test_no_rgb_colour_literals(name):
    found = re.findall(r"rgba?\s*\(", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal rgb()/rgba() colours"


def test_token_helper_reads_custom_properties():
    src = _src("charts.js")
    assert "getComputedStyle" in src
    assert "getPropertyValue" in src


def test_categorical_ramp_is_capped_at_six():
    assert re.search(r"CATEGORICAL_CAP\s*=\s*6", _src("charts.js"))


def test_exceeding_the_ramp_cap_throws_rather_than_warns():
    """Spec 4.3: the cap is enforced, not merely logged.

    The old build logged a console warning and carried on, which is why ten
    charts shipped over the cap. Exceeding it must now be a hard error.
    """
    src = _strip_comments(_src("charts.js"))
    assert "console.warn" not in src, (
        "charts.js still warns about the ramp cap instead of enforcing it"
    )
    assert re.search(r"throw\s+new\s+Error", src), (
        "categoricalRamp must throw when count exceeds CATEGORICAL_CAP"
    )


def test_theme_has_three_states():
    src = _src("theme.js")
    for state in ("system", "light", "dark"):
        assert f"'{state}'" in src or f'"{state}"' in src


def test_theme_storage_is_guarded():
    """localStorage throws in private mode and in the artifact sandbox."""
    src = _src("theme.js")
    assert src.count("try") >= 2, "localStorage reads and writes must both be guarded"


def test_theme_follows_the_os_when_unset():
    assert "matchMedia" in _src("theme.js")


def test_charts_restyle_on_theme_change():
    assert "applyChartDefaults" in _src("charts.js")


@pytest.mark.parametrize("banned", ["toLocaleDateString", "toLocaleString", "toLocaleTimeString"])
def test_no_locale_formatters(banned):
    """CLAUDE.md: these leak en-US month-first format into a UK-format UI."""
    for name in MODULES:
        assert banned not in _src(name), f"{name} uses {banned}"


def test_uk_date_format_is_day_first():
    """DD-MM-YYYY, not MM-DD-YYYY or ISO."""
    src = _src("format.js")
    assert "getDate" in src and "getMonth" in src and "getFullYear" in src


def test_modules_are_es_modules():
    for name in MODULES:
        assert re.search(r"^\s*export\s", _src(name), flags=re.M), (
            f"{name} must export at least one binding"
        )
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/test_dashboard_js.py -q -o addopts=""`
Expected: **FAIL** — none of the four modules exist yet.

Note: `pytest-html` is not installed in this venv, so always pass `-o addopts=""`.

- [ ] **Step 4: Write `static/js/theme.js`**

```javascript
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
```

- [ ] **Step 5: Write `static/js/charts.js`**

```javascript
// Chart styling is read from the CSS custom properties at paint time, so a
// theme change restyles every chart without duplicating the palette here.
export const CATEGORICAL_CAP = 6;

export function token(name) {
  return getComputedStyle(document.documentElement)
    .getPropertyValue('--' + name)
    .trim();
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

export function applyChartDefaults() {
  if (typeof Chart === 'undefined') return;
  Chart.defaults.color = token('text-secondary');
  Chart.defaults.borderColor = token('border');
  Chart.defaults.font.family = token('font-ui');
  Chart.defaults.font.size = 12;
  Chart.defaults.animation = false;
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.legend.labels.boxWidth = 8;
  Chart.defaults.elements.bar.borderRadius = 0;
  Chart.defaults.elements.point.radius = 2;
  Chart.defaults.elements.line.tension = 0;
}
```

**Why `animation = false`:** spec §4.6 — entrance animation delays data for decoration. It also removes the need for a `prefers-reduced-motion` branch here.

- [ ] **Step 6: Write `static/js/format.js`**

```javascript
// UK format everywhere user-facing: DD-MM-YYYY and DD-MM-YYYY HH:MM:SS.
// Never use toLocaleDateString/toLocaleString - they leak en-US month-first
// format, and Flask already serialises naive ISO datetimes for us.
function pad(n) {
  return String(n).padStart(2, '0');
}

export function formatDate(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return pad(d.getDate()) + '-' + pad(d.getMonth() + 1) + '-' + d.getFullYear();
}

export function formatDateTime(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return formatDate(value) + ' ' +
    pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

export function convertCurrency(amountUSD, toCurrency, rate) {
  return toCurrency === 'GBP' ? amountUSD * rate : amountUSD;
}

export function formatCurrency(amount, currency) {
  const symbol = currency === 'GBP' ? '£' : '$';
  return symbol + Number(amount).toFixed(2);
}
```

**Note the signature change:** `convertCurrency` now takes the rate as a parameter instead of closing over a module-level `USD_TO_GBP_RATE`. The rate comes from server config, and a pure function is testable. `app.js` supplies it.

- [ ] **Step 7: Write a minimal `static/js/app.js`**

Task 6 expands this. For now it only needs to exist, boot the theme, and export the view registry so the test passes:

```javascript
import { initTheme } from './theme.js';
import { applyChartDefaults } from './charts.js';

export const VIEWS = ['today', 'progress', 'explore', 'ai'];

export function boot() {
  initTheme();
  applyChartDefaults();
  document.addEventListener('factdari:themechange', applyChartDefaults);
}

document.addEventListener('DOMContentLoaded', boot);
```

- [ ] **Step 8: Run the test to verify it passes**

Run: `pytest tests/test_dashboard_js.py -q -o addopts=""`
Expected: **PASS**.

`analytics.js` still exists and is still referenced by the template at this point — that is fine, it is deleted in Task 6.

- [ ] **Step 9: Commit**

```bash
git add static/js/theme.js static/js/charts.js static/js/format.js static/js/app.js tests/test_dashboard_js.py
git commit -m "feat: salvage the reusable JS core into focused modules

Theme, token reading, UK formatting and chart defaults move out of the
4,120-line analytics.js ahead of its deletion. The categorical ramp cap
now throws instead of warning - the old warning is why ten charts
shipped over the cap."
```

---

### Task 2: `base.css`

**Files:**
- Create: `static/css/base.css`
- Test: `tests/test_dashboard_css.py` (rewrite)

**Interfaces:**
- Consumes: every custom property emitted by `static/css/tokens.css`.
- Produces: document-level type, colour, focus and layout primitives that `components.css` builds on.

- [ ] **Step 1: Write the failing test**

Replace the entire contents of `tests/test_dashboard_css.py`:

```python
"""Enforcement tests for the dashboard's stylesheets."""
import io
import os
import re

import pytest

from scripts import build_tokens as bt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS_DIR = os.path.join(REPO_ROOT, "static", "css")
SHEETS = ("base.css", "components.css")


def _src(name):
    return io.open(os.path.join(CSS_DIR, name), encoding="utf-8").read()


def _strip_comments(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


@pytest.mark.parametrize("name", SHEETS)
def test_stylesheet_exists(name):
    assert os.path.exists(os.path.join(CSS_DIR, name)), f"{name} is missing"


@pytest.mark.parametrize("name", SHEETS)
def test_no_literal_hex_colours(name):
    found = re.findall(r"#[0-9a-fA-F]{3,8}\b", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal hex colours: {found}"


@pytest.mark.parametrize("name", SHEETS)
def test_no_literal_rgb_colours(name):
    found = re.findall(r"rgba?\s*\(", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal rgb()/rgba(): {found}"


@pytest.mark.parametrize("name", SHEETS)
def test_no_shadows(name):
    src = _strip_comments(_src(name))
    bad = [m for m in re.findall(r"box-shadow\s*:\s*([^;]+);", src)
           if "none" not in m and "var(--shadow)" not in m]
    assert bad == [], f"{name} declares shadows: {bad}"


@pytest.mark.parametrize("name", SHEETS)
def test_no_nonzero_radius(name):
    src = _strip_comments(_src(name))
    bad = [m for m in re.findall(r"border-radius\s*:\s*([^;]+);", src)
           if m.strip() not in ("0", "var(--radius)")]
    assert bad == [], f"{name} declares a non-zero radius: {bad}"


@pytest.mark.parametrize("name", SHEETS)
def test_no_gradients(name):
    assert "gradient(" not in _strip_comments(_src(name)), f"{name} uses a gradient"


@pytest.mark.parametrize("name", SHEETS)
def test_every_referenced_token_is_defined(name):
    """A var(--foo) that tokens.css never defines resolves to nothing."""
    defined = set(re.findall(r"(--[a-z0-9-]+):", bt.render_css()))
    local = set(re.findall(r"(--[a-z0-9-]+)\s*:", _strip_comments(_src(name))))
    referenced = set(re.findall(r"var\((--[a-z0-9-]+)", _strip_comments(_src(name))))
    missing = sorted(referenced - defined - local)
    assert missing == [], f"{name} references undefined tokens: {missing}"


@pytest.mark.parametrize("name", SHEETS)
def test_braces_balance(name):
    src = _strip_comments(_src(name))
    assert src.count("{") == src.count("}"), f"{name} has unbalanced braces"


@pytest.mark.parametrize("name", SHEETS)
def test_no_empty_rules(name):
    empties = re.findall(r"\{\s*\}", _strip_comments(_src(name)))
    assert empties == [], f"{name} has {len(empties)} empty rule(s)"


def test_base_defines_a_visible_focus_ring():
    src = _src("base.css")
    assert ":focus-visible" in src
    assert "outline" in src
    assert "outline-offset" in src


def test_base_honours_reduced_motion():
    assert "prefers-reduced-motion" in _src("base.css")


def test_base_sets_colour_scheme():
    """Without this the browser paints native controls in the wrong theme."""
    assert "color-scheme" in _src("base.css")


def test_numerals_are_tabular():
    """Spec 3.5: digits must not jitter on refresh and columns must align."""
    joined = _src("base.css") + _src("components.css")
    assert "tabular-nums" in joined


def test_old_stylesheet_is_gone():
    assert not os.path.exists(os.path.join(CSS_DIR, "analytics.css")), (
        "analytics.css is superseded by base.css + components.css"
    )
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: **FAIL** — `base.css` and `components.css` do not exist, and `analytics.css` still does.

- [ ] **Step 3: Write `static/css/base.css`**

```css
/* Document-level foundations. Component rules live in components.css. */

*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  color-scheme: light dark;
}

body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-ui);
  font-size: var(--fs-body);
  line-height: var(--lh-body);
  -webkit-font-smoothing: antialiased;
}

h1, h2, h3, h4, p, figure, blockquote, dl, dd {
  margin: 0;
}

h1 {
  font-size: var(--fs-h1);
  line-height: var(--lh-h1);
  font-weight: var(--fw-h1);
  letter-spacing: var(--tr-h1);
}

h2 {
  font-size: var(--fs-h2);
  line-height: var(--lh-h2);
  font-weight: var(--fw-h2);
  letter-spacing: var(--tr-h2);
}

h3 {
  font-size: var(--fs-body);
  line-height: var(--lh-body);
  font-weight: 600;
}

a {
  color: var(--accent);
  text-decoration: none;
}

a:hover {
  text-decoration: underline;
}

button {
  font: inherit;
  color: inherit;
  background: none;
  border: 0;
  cursor: pointer;
}

img, svg {
  max-width: 100%;
  display: block;
}

table {
  border-collapse: collapse;
  width: 100%;
}

/* Every number in this UI is tabular so columns align and digits do not
   jitter when a value updates on refresh. */
.num,
td.num,
.kpi-value {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

/* One focus treatment, applied everywhere. Never remove the ring. */
:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

/* Screen-reader-only: used for chart data-table fallbacks and skip links. */
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
  border: 0;
}

.skip-link {
  position: absolute;
  left: var(--space-2);
  top: -100%;
  z-index: 100;
  padding: var(--space-2) var(--space-3);
  background: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--text);
}

.skip-link:focus {
  top: var(--space-2);
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

- [ ] **Step 4: Create a placeholder `components.css` so the shared tests can run**

Task 3 writes the real one. For now:

```css
/* Component rules. Populated in Task 3. */
.app-shell {
  display: flex;
  min-height: 100vh;
}
```

- [ ] **Step 5: Delete the superseded stylesheet**

```bash
git rm static/css/analytics.css
```

The template still links it at this point, so the dashboard is broken between here and Task 6. That is expected and matches Phase 2's staging.

- [ ] **Step 6: Run the test to verify it passes**

Run: `pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: **PASS**.

- [ ] **Step 7: Commit**

```bash
git add static/css/base.css static/css/components.css tests/test_dashboard_css.py
git commit -m "feat: add base.css and retire analytics.css

Document foundations built on the Phase 1 tokens: type scale, focus ring,
tabular numerals, reduced-motion. The 2,439-line analytics.css is deleted
rather than migrated - it was written for the old 56-section IA and
references the pre-rename token vocabulary."
```

---

### Task 3: `components.css`

**Files:**
- Modify: `static/css/components.css` (replace the placeholder)
- Test: `tests/test_dashboard_css.py` (add component-presence assertions)

**Interfaces:**
- Consumes: `base.css` foundations and `tokens.css` properties.
- Produces: the class contract Task 6's template markup relies on — `.app-shell`, `.sidebar`, `.sidebar-nav`, `.nav-item`, `.view`, `.page-header`, `.range-selector`, `.kpi-strip`, `.kpi`, `.panel`, `.panel-head`, `.panel-body`, `.data-table`, `.badge`, `.empty-state`, `.icon`.

- [ ] **Step 1: Add the failing assertions**

Append to `tests/test_dashboard_css.py`:

```python
REQUIRED_CLASSES = (
    "app-shell", "sidebar", "sidebar-nav", "nav-item", "view",
    "page-header", "range-selector", "kpi-strip", "kpi",
    "panel", "panel-head", "panel-body",
    "data-table", "badge", "empty-state", "icon",
)


@pytest.mark.parametrize("cls", REQUIRED_CLASSES)
def test_component_class_is_defined(cls):
    assert re.search(r"\." + re.escape(cls) + r"[\s,{:.>]", _src("components.css")), (
        f".{cls} is not defined in components.css"
    )


def test_sidebar_becomes_a_bottom_bar_on_narrow_screens():
    """Spec 4.8: below 900px the rail collapses to a 4-item bottom bar."""
    src = _src("components.css")
    assert "@media" in src and "900px" in src


def test_tables_scroll_inside_their_own_container():
    """Spec 4.4: the page must never scroll horizontally."""
    src = _src("components.css")
    assert re.search(r"overflow-x\s*:\s*auto", src)


def test_table_rows_are_not_clipped_by_a_fixed_height():
    """Spec 4.4: four tables used to cut rows mid-sentence."""
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.data-table[^{]*\{([^}]*)\}", src)
    assert block, ".data-table rule not found"
    assert "height:" not in block.group(1), (
        ".data-table must not set a fixed height - that is what clipped rows"
    )


def test_touch_targets_meet_the_minimum():
    """Spec 4.5: interactive targets >= 44px."""
    assert "44px" in _src("components.css")
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: **FAIL** — only `.app-shell` exists in the placeholder.

- [ ] **Step 3: Write `static/css/components.css`**

```css
/* The twelve components. Precision Console: radius 0, no shadows,
   separation by 1px rules, one accent. */

/* --- AppShell ------------------------------------------------------- */

.app-shell {
  display: flex;
  min-height: 100vh;
}

.app-main {
  flex: 1;
  min-width: 0;
  padding: var(--space-4);
}

/* --- View ----------------------------------------------------------- */
/* One section per top-level view. Only one is visible at a time. */

.view {
  min-width: 0;
}

/* The hidden attribute must win over any display rule a view sets later -
   otherwise every view renders at once and the router appears to do nothing. */
.view[hidden] {
  display: none;
}

/* --- SidebarNav ----------------------------------------------------- */

.sidebar {
  width: var(--sidebar-width);
  flex: 0 0 var(--sidebar-width);
  border-right: 1px solid var(--border);
  padding: var(--space-3);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.sidebar-brand {
  font-size: var(--fs-h2);
  font-weight: 700;
  letter-spacing: var(--tr-h2);
  color: var(--text);
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 44px;
  padding: 0 var(--space-3);
  color: var(--text-secondary);
  border-left: 2px solid transparent;
  transition: var(--transition);
}

.nav-item:hover {
  color: var(--text);
  background: var(--surface);
  text-decoration: none;
}

.nav-item[aria-current="page"] {
  color: var(--accent);
  background: var(--accent-quiet);
  border-left-color: var(--accent);
  font-weight: 600;
}

.sidebar-foot {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--border);
}

/* --- PageHeader ----------------------------------------------------- */

.page-header {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  padding-bottom: var(--space-3);
  border-bottom: 1px solid var(--border);
  margin-bottom: var(--space-4);
}

.page-header .spacer {
  flex: 1;
}

/* --- RangeSelector -------------------------------------------------- */

.range-selector {
  display: flex;
}

.range-selector button {
  min-height: 44px;
  padding: 0 var(--space-3);
  font-family: var(--font-mono);
  font-size: var(--fs-label);
  letter-spacing: var(--tr-label);
  color: var(--text-muted);
  border: 1px solid var(--border);
  transition: var(--transition);
}

.range-selector button + button {
  border-left: 0;
}

.range-selector button[aria-pressed="true"] {
  color: var(--accent);
  border-color: var(--accent);
}

/* --- KpiStrip ------------------------------------------------------- */

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  border: 1px solid var(--border);
  margin-bottom: var(--space-4);
}

.kpi {
  padding: var(--space-3);
  min-width: 0;
}

.kpi + .kpi {
  border-left: 1px solid var(--border);
}

.kpi-label {
  font-size: var(--fs-label);
  line-height: var(--lh-label);
  font-weight: var(--fw-label);
  letter-spacing: var(--tr-label);
  text-transform: var(--tt-label);
  color: var(--text-muted);
}

.kpi-value {
  font-size: var(--fs-display);
  line-height: var(--lh-display);
  font-weight: var(--fw-display);
  letter-spacing: var(--tr-display);
  color: var(--text);
}

.kpi-delta {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  font-size: var(--fs-label);
  color: var(--text-secondary);
}

/* --- Panel ---------------------------------------------------------- */

.panel {
  border: 1px solid var(--border);
  margin-bottom: var(--space-4);
  min-width: 0;
}

.panel-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--border);
}

.panel-head .spacer {
  flex: 1;
}

.panel-body {
  padding: var(--space-3);
  overflow-x: auto;
}

.panel-note {
  padding: 0 var(--space-3) var(--space-3);
  font-size: var(--fs-dense);
  color: var(--text-muted);
}

.panel-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

/* --- DataTable ------------------------------------------------------ */
/* No fixed height anywhere: a height on this container is exactly what
   clipped four tables mid-sentence in the previous build. */

.data-table {
  width: 100%;
  font-size: var(--fs-dense);
}

.data-table th,
.data-table td {
  padding: var(--space-2);
  text-align: left;
  vertical-align: top;
  border-bottom: 1px solid var(--border);
}

.data-table th {
  position: sticky;
  top: 0;
  background: var(--surface);
  font-size: var(--fs-label);
  font-weight: var(--fw-label);
  letter-spacing: var(--tr-label);
  text-transform: var(--tt-label);
  color: var(--text-muted);
  white-space: nowrap;
}

.data-table tbody tr:nth-child(even) {
  background: var(--surface-sunken);
}

.data-table td.num {
  text-align: right;
}

.data-table th[aria-sort] {
  cursor: pointer;
}

.data-table th[aria-sort="ascending"],
.data-table th[aria-sort="descending"] {
  color: var(--accent);
}

/* --- Badge ---------------------------------------------------------- */

.badge {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding: 0 var(--space-2);
  font-size: var(--fs-label);
  letter-spacing: var(--tr-label);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}

.badge[data-tone="success"] { color: var(--success); border-color: var(--success); }
.badge[data-tone="warning"] { color: var(--warning); border-color: var(--warning); }
.badge[data-tone="danger"]  { color: var(--danger);  border-color: var(--danger); }

/* --- EmptyState ----------------------------------------------------- */
/* Spec 4.3: show this instead of drawing an empty grid. */

.empty-state {
  padding: var(--space-6) var(--space-4);
  text-align: center;
  color: var(--text-muted);
  font-size: var(--fs-dense);
}

/* --- Icon ----------------------------------------------------------- */
/* Lucide sprite. Never emoji. */

.icon {
  width: 16px;
  height: 16px;
  stroke: currentColor;
  fill: none;
  stroke-width: 2;
  flex: 0 0 auto;
}

/* --- Responsive ----------------------------------------------------- */
/* Below 900px the rail becomes a 4-item bottom bar, inside the <=5 limit. */

@media (max-width: 900px) {
  .app-shell {
    flex-direction: column;
  }

  .sidebar {
    width: auto;
    flex: none;
    order: 2;
    position: sticky;
    bottom: 0;
    background: var(--bg);
    border-right: 0;
    border-top: 1px solid var(--border);
    flex-direction: row;
    align-items: center;
    gap: 0;
    padding: 0;
  }

  .sidebar-brand,
  .sidebar-foot {
    display: none;
  }

  .sidebar-nav {
    flex-direction: row;
    flex: 1;
  }

  .nav-item {
    flex: 1;
    justify-content: center;
    border-left: 0;
    border-top: 2px solid transparent;
  }

  .nav-item[aria-current="page"] {
    border-left-color: transparent;
    border-top-color: var(--accent);
  }

  .app-main {
    order: 1;
    padding: var(--space-3);
  }

  .kpi-strip {
    grid-template-columns: repeat(2, 1fr);
  }

  .kpi:nth-child(3) {
    border-left: 0;
  }

  .kpi:nth-child(n + 3) {
    border-top: 1px solid var(--border);
  }

  .panel-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: **PASS**.

If `test_every_referenced_token_is_defined` fails on `--tt-label`, confirm Phase 1's Task-2 fix landed — `_static_block()` emits `--tt-<role>` only for roles declaring a `transform`, and `label` is the only one that does.

- [ ] **Step 5: Commit**

```bash
git add static/css/components.css tests/test_dashboard_css.py
git commit -m "feat: add the component library

Twelve components on the Phase 1 tokens. DataTable deliberately sets no
fixed height - that is what clipped four tables mid-sentence before. The
sidebar collapses to a four-item bottom bar below 900px, inside the
bottom-nav limit of five."
```

---

### Task 4: Lucide icon sprite

**Files:**
- Create: `static/img/icons.svg`
- Test: `tests/test_dashboard_shell.py` (create)

**Interfaces:**
- Produces: symbol ids referenced by Task 6's markup — `icon-today`, `icon-progress`, `icon-explore`, `icon-ai`, `icon-sun`, `icon-moon`, `icon-monitor`, `icon-refresh`, `icon-expand`, `icon-flame`, `icon-star`, `icon-check`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_dashboard_shell.py`:

```python
"""Structure and accessibility tests for the dashboard shell."""
import io
import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(REPO_ROOT, "templates", "analytics_factdari.html")
SPRITE = os.path.join(REPO_ROOT, "static", "img", "icons.svg")

REQUIRED_ICONS = (
    "icon-today", "icon-progress", "icon-explore", "icon-ai",
    "icon-sun", "icon-moon", "icon-monitor",
    "icon-refresh", "icon-expand",
    "icon-flame", "icon-star", "icon-check",
)


def _sprite():
    return io.open(SPRITE, encoding="utf-8").read()


def test_sprite_exists():
    assert os.path.exists(SPRITE), "static/img/icons.svg is missing"


@pytest.mark.parametrize("icon_id", REQUIRED_ICONS)
def test_sprite_defines_icon(icon_id):
    assert re.search(r'<symbol[^>]*id="' + icon_id + '"', _sprite()), (
        f"{icon_id} is not defined in the sprite"
    )


def test_sprite_carries_no_literal_colours():
    """Icons inherit currentColor so they follow the theme."""
    src = _sprite()
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b", src), "sprite hardcodes colours"
    assert "currentColor" in src


def test_sprite_symbols_have_viewbox():
    symbols = re.findall(r"<symbol[^>]*>", _sprite())
    assert symbols, "no symbols found"
    for s in symbols:
        assert "viewBox" in s, f"symbol without viewBox: {s}"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_shell.py -q -o addopts=""`
Expected: **FAIL** — the sprite does not exist.

- [ ] **Step 3: Write `static/img/icons.svg`**

These are Lucide paths on a 24×24 grid. Every symbol inherits `currentColor` from `.icon`.

```xml
<svg xmlns="http://www.w3.org/2000/svg" style="display:none">
  <symbol id="icon-today" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="0"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
  </symbol>
  <symbol id="icon-progress" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>
  </symbol>
  <symbol id="icon-explore" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
  </symbol>
  <symbol id="icon-ai" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <rect x="4" y="4" width="16" height="16" rx="0"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>
  </symbol>
  <symbol id="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>
  </symbol>
  <symbol id="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>
  </symbol>
  <symbol id="icon-monitor" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <rect x="2" y="3" width="20" height="14" rx="0"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>
  </symbol>
  <symbol id="icon-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M21 2v6h-6"/><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M3 22v-6h6"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/>
  </symbol>
  <symbol id="icon-expand" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/>
  </symbol>
  <symbol id="icon-flame" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5Z"/>
  </symbol>
  <symbol id="icon-star" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
  </symbol>
  <symbol id="icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <polyline points="20 6 9 17 4 12"/>
  </symbol>
</svg>
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_dashboard_shell.py -q -o addopts=""`
Expected: **PASS**.

- [ ] **Step 5: Commit**

```bash
git add static/img/icons.svg tests/test_dashboard_shell.py
git commit -m "feat: add the Lucide icon sprite

Replaces the emoji that served as icons in stat cards and table cells.
Every symbol inherits currentColor, so icons follow the theme."
```

---

### Task 5: Self-host Chart.js

**Files:**
- Create: `static/vendor/chart.umd.js`
- Modify: `tests/test_dashboard_assets.py`

**Interfaces:**
- Produces: a local Chart.js the template loads instead of the CDN.

**Why this task exists:** `templates/analytics_factdari.html:17` loads Chart.js from `https://cdn.jsdelivr.net`. It is the only external host left — the fonts were self-hosted specifically for offline safety and this was missed. With no network, every chart currently fails to render.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_assets.py` — this task's test asserts only what this task delivers. The two template-dependent assertions (no external hosts, template references the local file) belong to Task 6, because the template is not rewritten until then. Adding them here would leave a knowingly-red test across a task boundary, which a fresh implementer cannot distinguish from a real failure.

```python
def test_chartjs_is_vendored():
    """Offline safety: fonts are self-hosted; Chart.js must be too."""
    vendored = os.path.join(REPO_ROOT, "static", "vendor", "chart.umd.js")
    assert os.path.exists(vendored), "static/vendor/chart.umd.js is missing"
    assert os.path.getsize(vendored) > 50_000, "vendored Chart.js looks truncated"
    head = io.open(vendored, encoding="utf-8", errors="replace").read(2000)
    assert "Chart.js" in head, "vendored file does not look like Chart.js"
```

Ensure `io` and `os` are imported at the top of that file; add them if missing.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_assets.py -q -o addopts=""`
Expected: **FAIL** — the vendored file does not exist yet.

- [ ] **Step 3: Vendor Chart.js**

Download the UMD build matching the version the CDN was serving:

```bash
mkdir -p static/vendor
curl -fsSL https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.js -o static/vendor/chart.umd.js
ls -l static/vendor/chart.umd.js
```

Confirm the file is roughly 200KB and begins with a UMD banner naming Chart.js and its version. If the download fails, stop and report — do not hand-write a stub.

- [ ] **Step 4: Note the licence**

Chart.js is MIT. Create `static/vendor/README.md`:

```markdown
# Vendored third-party assets

## chart.umd.js

Chart.js, UMD build, MIT licence. Vendored rather than loaded from a CDN so
the dashboard renders with no network access — the same reason the fonts in
`static/fonts/` are self-hosted.

Upstream: https://github.com/chartjs/Chart.js
Refresh with:
    curl -fsSL https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.js -o static/vendor/chart.umd.js
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **PASS** for `test_chartjs_is_vendored`, and the suite otherwise unchanged from Task 4. The template still loads Chart.js from the CDN at this point — Task 6 switches it over.

- [ ] **Step 6: Commit**

```bash
git add static/vendor/chart.umd.js static/vendor/README.md
git commit -m "chore: vendor Chart.js for offline rendering

The only external host left in the template. Fonts were self-hosted for
offline safety and this was missed - with no network, every chart failed
to render."
```

---

### Task 6: The template shell

**Files:**
- Rewrite: `templates/analytics_factdari.html`
- Delete: `static/js/analytics.js`
- Modify: `static/js/app.js` (view routing)
- Modify: `tests/test_dashboard_shell.py`, `tests/test_dashboard_assets.py`
- Modify: `tests/test_dashboard_css.py` (remove the Phase 1 xfail; unblock `--text-secondary`)

**Interfaces:**
- Consumes: every component class from Task 3, every icon id from Task 4, the modules from Task 1, the vendored Chart.js from Task 5.
- Produces: the four view containers `#view-today`, `#view-progress`, `#view-explore`, `#view-ai` that Phases 3–6 populate.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_dashboard_shell.py`:

```python
def _template():
    return io.open(TEMPLATE, encoding="utf-8").read()


def test_exactly_one_main_landmark():
    assert len(re.findall(r"<main\b", _template())) == 1


def test_exactly_one_h1():
    assert len(re.findall(r"<h1\b", _template())) == 1


def test_nav_is_labelled():
    assert re.search(r'<nav[^>]*aria-label="[^"]+"', _template())


def test_no_header_elements_inside_panels():
    """56 <header> elements used to flood screen-reader landmark navigation."""
    assert "<header" not in _template()


def test_no_h3_without_an_h2_before_it():
    """58 h3 under zero h2 was the old hierarchy."""
    order = re.findall(r"<h([1-3])\b", _template())
    seen_h2 = False
    for level in order:
        if level == "2":
            seen_h2 = True
        if level == "3":
            assert seen_h2, "an h3 appears before any h2"


def test_no_emoji_anywhere():
    """Spec 4.2: icons are Lucide SVG, never emoji.

    Typographic punctuation above U+2000 is allowed; pictographs are not.
    """
    ALLOWED_PUNCTUATION = {
        0x2013, 0x2014,          # en dash, em dash
        0x2018, 0x2019,          # single quotes
        0x201C, 0x201D,          # double quotes
        0x2026,                  # ellipsis
    }
    src = _template()
    offenders = sorted({
        c for c in src
        if ord(c) > 0x2000 and ord(c) not in ALLOWED_PUNCTUATION
    })
    assert offenders == [], (
        "template contains emoji/pictographs: "
        + ", ".join(f"{c!r} (U+{ord(c):04X})" for c in offenders)
    )


def test_no_literal_colours_in_the_template():
    """The old template hid #3b82f6 in an inline <style> that no test scanned."""
    src = _template()
    assert not re.findall(r"#[0-9a-fA-F]{3,6}\b", src), "template hardcodes hex colours"
    assert not re.findall(r"rgba?\s*\(", src), "template hardcodes rgb()/rgba()"


def test_no_inline_style_blocks():
    assert "<style" not in _template(), "styles belong in base.css / components.css"


@pytest.mark.parametrize("view", ["today", "progress", "explore", "ai"])
def test_view_container_exists(view):
    assert f'id="view-{view}"' in _template()


def test_skip_link_is_present():
    assert 'class="skip-link"' in _template()


def test_old_bundle_is_gone():
    assert not os.path.exists(os.path.join(REPO_ROOT, "static", "js", "analytics.js")), (
        "analytics.js is superseded by the module set"
    )
```

Also add these two to `tests/test_dashboard_assets.py` — they were deferred from Task 5 because they depend on the rewritten template:

```python
def test_template_has_no_external_hosts():
    """Offline safety: nothing may load from a CDN."""
    src = io.open(TEMPLATE, encoding="utf-8").read()
    hosts = re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', src)
    assert hosts == [], f"template loads from external hosts: {hosts}"


def test_template_references_the_local_chartjs():
    src = io.open(TEMPLATE, encoding="utf-8").read()
    assert "/static/vendor/chart.umd.js" in src
```

Ensure `re` is imported at the top of that file.

- [ ] **Step 2: Discharge the two Phase 1 obligations**

Per spec §7.2 and §7.3, both in `tests/test_dashboard_css.py`:

1. The `@pytest.mark.xfail(...)` marker on `test_every_referenced_token_is_defined` was added because `analytics.css` referenced the pre-rename vocabulary. That file is now deleted. **Delete the marker** — the rewritten test in Task 2 already has no marker, so simply confirm none remains: `grep -n "xfail" tests/test_dashboard_css.py` must return nothing.
2. `--text-secondary` was on the stale-name blocklist but is a legitimate token now. If a `test_no_stale_token_names` still exists in any form, **remove `--text-secondary` from its list**.

- [ ] **Step 3: Run to verify it fails**

Run: `pytest tests/test_dashboard_shell.py -q -o addopts=""`
Expected: **FAIL** — the old template still has `<header>` elements, emoji, an inline `<style>`, hardcoded colours, and no view containers.

- [ ] **Step 4: Rewrite `templates/analytics_factdari.html`**

Replace the entire file:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="FactDari Analytics - track your learning progress">
  <title>FactDari Analytics</title>

  <link rel="stylesheet" href="/static/css/fonts.css?v={{ asset_version('css/fonts.css') }}">
  <link rel="stylesheet" href="/static/css/tokens.css?v={{ asset_version('css/tokens.css') }}">
  <link rel="stylesheet" href="/static/css/base.css?v={{ asset_version('css/base.css') }}">
  <link rel="stylesheet" href="/static/css/components.css?v={{ asset_version('css/components.css') }}">

  <script src="/static/vendor/chart.umd.js?v={{ asset_version('vendor/chart.umd.js') }}"></script>
  <script type="module" src="/static/js/app.js?v={{ asset_version('js/app.js') }}"></script>
</head>
<body>
  <a class="skip-link" href="#main">Skip to content</a>

  <div class="app-shell">
    <div class="sidebar">
      <h1 class="sidebar-brand">FactDari</h1>

      <nav class="sidebar-nav" aria-label="Sections">
        <a class="nav-item" href="#today" data-view="today" aria-current="page">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-today"></use></svg>
          <span>Today</span>
        </a>
        <a class="nav-item" href="#progress" data-view="progress">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-progress"></use></svg>
          <span>Progress</span>
        </a>
        <a class="nav-item" href="#explore" data-view="explore">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-explore"></use></svg>
          <span>Explore</span>
        </a>
        <a class="nav-item" href="#ai" data-view="ai">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-ai"></use></svg>
          <span>AI</span>
        </a>
      </nav>

      <div class="sidebar-foot">
        <button type="button" id="theme-toggle" class="nav-item" aria-label="Switch colour theme">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-monitor"></use></svg>
          <span data-theme-label>System</span>
        </button>
        <button type="button" id="refresh" class="nav-item" aria-label="Refresh data">
          <svg class="icon" aria-hidden="true"><use href="/static/img/icons.svg#icon-refresh"></use></svg>
          <span>Refresh</span>
        </button>
      </div>
    </div>

    <main class="app-main" id="main">
      <section class="view" id="view-today" data-view="today">
        <div class="page-header">
          <h2>Today</h2>
          <span class="spacer"></span>
        </div>
        <p class="empty-state">This view is built in Phase 3.</p>
      </section>

      <section class="view" id="view-progress" data-view="progress" hidden>
        <div class="page-header">
          <h2>Progress</h2>
          <span class="spacer"></span>
        </div>
        <p class="empty-state">This view is built in Phase 4.</p>
      </section>

      <section class="view" id="view-explore" data-view="explore" hidden>
        <div class="page-header">
          <h2>Explore</h2>
          <span class="spacer"></span>
        </div>
        <p class="empty-state">This view is built in Phase 5.</p>
      </section>

      <section class="view" id="view-ai" data-view="ai" hidden>
        <div class="page-header">
          <h2>AI</h2>
          <span class="spacer"></span>
        </div>
        <p class="empty-state">This view is built in Phase 6.</p>
      </section>
    </main>
  </div>
</body>
</html>
```

**Note:** the `Refresh` button is now a plain `.nav-item`, inheriting `--text-secondary`. It no longer borrows the success green — one of the three defects carried over from the previous session.

- [ ] **Step 5: Add view routing to `static/js/app.js`**

Replace the file:

```javascript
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
```

Deep linking works because the view comes from the URL hash — spec §4.5's navigation requirement.

- [ ] **Step 6: Delete the old bundle**

```bash
git rm static/js/analytics.js
```

- [ ] **Step 7: Confirm `asset_version` accepts the new paths**

`asset_version` in `analytics_factdari.py` resolves a path under `static/`. The template now asks it for `vendor/chart.umd.js`, `js/app.js`, `css/base.css` and `css/components.css`. Run the app and confirm no error:

```bash
python analytics_factdari.py
```

Then in another shell:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5000/
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5000/static/vendor/chart.umd.js
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5000/static/js/app.js
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5000/static/img/icons.svg
```

All four must return `200`. Stop the server afterwards.

`_asset_version` (`analytics_factdari.py:35`) already catches `OSError` and returns `'0'` for a missing file, so a wrong path degrades to an unstamped URL rather than a 500. That also means a typo here fails **silently** — check the four status codes rather than trusting the page to error.

- [ ] **Step 8: Run the full suite**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **0 failed, 0 xfailed**. The Phase 1 xfail is gone because its cause is gone.

Tests referencing `analytics.css` or `analytics.js` in other files (`test_dashboard_assets.py` links order, for instance) must be updated to the new stylesheet set. Find them with:

```bash
grep -rn "analytics\.css\|analytics\.js" tests/ templates/ static/
```

- [ ] **Step 9: Commit**

```bash
git add -A templates/analytics_factdari.html static/js tests/
git commit -m "feat: rebuild the dashboard shell

Sidebar navigation, page header and four view containers on the new
component library. Deletes the 4,120-line analytics.js and the old
56-section markup.

Fixes three defects the old template carried: Chart.js now loads
locally instead of from a CDN, the loading screen's hardcoded #3b82f6
is gone along with the inline <style> that hid it from every
no-literal-colour test, and Refresh no longer borrows the success green.

Discharges the two Phase 1 obligations: the xfail marker and the
--text-secondary blocklist entry are both removed now that
analytics.css no longer exists."
```

---

## Phase 2 exit criteria

- [ ] `pytest -m "not integration" -q -o addopts=""` — 0 failed, **0 xfailed**
- [ ] `grep -rn "analytics\.css\|analytics\.js" tests/ templates/ static/` returns nothing
- [ ] `grep -rn "cdn\.\|https://" templates/` returns nothing
- [ ] `python analytics_factdari.py` serves `/` at 200 and the shell renders: sidebar with four labelled items, page header, empty state
- [ ] Theme toggle cycles System → Light → Dark and the shell repaints in both
- [ ] At 375px the sidebar is a four-item bottom bar and the page does not scroll horizontally

**Verify the last three with chrome-devtools** at 375 / 768 / 1024 / 1440, capturing `document.scrollWidth > window.innerWidth` at each width. Those checks cannot run in pytest without a browser dependency — spec §5.3.

---

## What Phase 2 deliberately does not do

The dashboard renders but shows no data. Populating the views is Phases 3–6, each of which adds its endpoint to `analytics_factdari.py` and its module under `static/js/views/`. The `api.js` and `table.js` modules named in spec §5.2 are created in Phase 3, where the first real data and the first real table arrive.

**Two of the spec's twelve components are deferred, deliberately.** `ActivityFeed` (spec §4.1) and `ChartFrame` are built in Phase 3, alongside the first content that needs them. Building them here would mean designing a feed with no events to render and a chart wrapper with no chart — guesswork that Phase 3 would rewrite. The other ten ship in Task 3 and are exercised by the shell itself.

**`DataTable` is a partial.** Task 3 ships its styling — sticky header, zebra banding, no fixed height, `overflow-x` container, `aria-sort` affordance — because those are what stop the row-clipping defect. Its *behaviour* (sort, search, filter, pagination) arrives with `table.js` in Phase 3, against real rows.
