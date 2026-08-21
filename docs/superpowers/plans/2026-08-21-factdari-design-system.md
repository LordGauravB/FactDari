# FactDari Design System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace FactDari's two unrelated visual systems with one token system consumed by both the Flask dashboard and the tkinter widget.

**Architecture:** A dependency-free `design_tokens.py` is the single source of truth. `config.py` reads it for the widget; `scripts/build_tokens.py` generates a committed `static/css/tokens.css` for the dashboard; Chart.js reads those custom properties at runtime. Three enforcement tests (contrast, staleness, no-literal-colour) prevent the system from decaying.

**Tech Stack:** Python 3, tkinter, Flask, Jinja2, vanilla JS, Chart.js, pytest. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-08-21-factdari-design-system-design.md`

## Global Constraints

- **No new dependencies.** `design_tokens.py` and `scripts/build_tokens.py` use only the standard library.
- **Presentation only in `factdari.py`.** Do not modify the review loop, `start_reviewing()`, `track_fact_view()`, timer pausing, `IDLE_TIMEOUT_SECONDS` handling, session lifecycle, question-refresh countdown, OpenRouter code, or gamification hooks.
- **All 176 existing tests must stay green.** Run `python -m pytest -q -m "not integration" -o addopts=""` after every task.
- **`pytest.ini` sets `--html=templates/report.html`,** which requires `pytest-html` (not installed). Always pass `-o addopts=""` to override.
- **UK date format** `DD-MM-YYYY` stays. Do not touch `_to_uk_date_label` or `formatDate`/`formatDateTime`.
- **Text contrast ≥ 4.5:1**; graphical/chart objects ≥ 3:1 (WCAG 1.4.11).
- **Colour never encodes meaning alone.** Categorical charts must carry direct labels or a legend.
- **Dashboard default theme is light; widget is dark-only.**
- **Windows PowerShell** is the dev shell; a bash tool is available. `python` is on PATH.

---

### Task 1: Token module and the contrast test

**Files:**
- Create: `design_tokens.py`
- Test: `tests/test_design_tokens.py`

**Interfaces:**
- Consumes: nothing (foundation task)
- Produces: `design_tokens.LIGHT`, `.DARK` (`dict[str, str]` of token-name → hex), `.TYPE_SCALE` (`dict[str, dict]`), `.SPACING` (`dict[str, str]`), `.FONTS` (`dict[str, dict]`), `.CATEGORICAL_LIGHT`, `.CATEGORICAL_DARK` (`list[str]`), and `.relative_luminance(hex) -> float`, `.contrast_ratio(hex_a, hex_b) -> float`

- [ ] **Step 1: Write the failing test**

Create `tests/test_design_tokens.py`:

```python
"""Enforcement tests for the FactDari design token system."""
import pytest

import design_tokens as dt


# --- pairs that must clear WCAG AA for text (4.5:1) ---
TEXT_TOKENS = ("ink", "ink_2", "ink_muted", "accent", "success", "warning", "danger")
GROUND_TOKENS = ("ground", "surface", "surface_sunken")


@pytest.mark.parametrize("theme_name", ["LIGHT", "DARK"])
@pytest.mark.parametrize("text", TEXT_TOKENS)
@pytest.mark.parametrize("ground", GROUND_TOKENS)
def test_text_contrast_meets_aa(theme_name, text, ground):
    theme = getattr(dt, theme_name)
    ratio = dt.contrast_ratio(theme[text], theme[ground])
    assert ratio >= 4.5, (
        f"{theme_name}: {text} ({theme[text]}) on {ground} ({theme[ground]}) "
        f"is {ratio:.2f}:1, below the 4.5:1 AA floor"
    )


@pytest.mark.parametrize("theme_name", ["LIGHT", "DARK"])
def test_accent_ink_readable_on_accent(theme_name):
    theme = getattr(dt, theme_name)
    ratio = dt.contrast_ratio(theme["accent_ink"], theme["accent"])
    assert ratio >= 4.5, f"{theme_name}: accent_ink on accent is {ratio:.2f}:1"


@pytest.mark.parametrize(
    "ramp_name,ground_theme",
    [("CATEGORICAL_LIGHT", "LIGHT"), ("CATEGORICAL_DARK", "DARK")],
)
def test_categorical_ramp_meets_non_text_contrast(ramp_name, ground_theme):
    """Chart fills are graphical objects: WCAG 1.4.11 requires 3:1, not 4.5:1."""
    ramp = getattr(dt, ramp_name)
    ground = getattr(dt, ground_theme)["ground"]
    for colour in ramp:
        ratio = dt.contrast_ratio(colour, ground)
        assert ratio >= 3.0, f"{ramp_name}: {colour} on {ground} is {ratio:.2f}:1"


@pytest.mark.parametrize("ramp_name", ["CATEGORICAL_LIGHT", "CATEGORICAL_DARK"])
def test_categorical_ramp_is_capped_at_six(ramp_name):
    """Beyond six series a chart must switch to sorted bars with direct labels."""
    assert len(getattr(dt, ramp_name)) == 6


def test_both_themes_define_identical_token_names():
    assert set(dt.LIGHT) == set(dt.DARK)


def test_brand_colours_survive_in_dark_theme():
    """The widget wordmark keeps its existing appearance."""
    assert dt.DARK["success"] == "#34D399"
    assert dt.DARK["accent"] == "#38BDF8"


def test_contrast_ratio_is_symmetric_and_bounded():
    assert dt.contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0, abs=0.01)
    assert dt.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)
    assert dt.contrast_ratio("#123456", "#123456") == pytest.approx(1.0, abs=0.001)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_design_tokens.py -q -o addopts=""`
Expected: FAIL — `ModuleNotFoundError: No module named 'design_tokens'`

- [ ] **Step 3: Write the implementation**

Create `design_tokens.py`:

```python
"""Single source of truth for the FactDari design system.

Consumed by:
  * config.py            -> widget colours and fonts (DARK set)
  * scripts/build_tokens.py -> generates static/css/tokens.css
  * static/js/analytics.js  -> reads the generated custom properties at runtime

Standard library only. Do not add dependencies here.

Palette rationale (see the spec for full detail):
  * Direction is Swiss minimalism tuned with data-dense density.
  * Separation is by 1px rules, so there is no shadow scale and radius is 0.
  * The dark theme preserves the existing brand colours exactly:
    success #34D399 was brand_fact_color, accent #38BDF8 was brand_dari_color.
  * Light mode deepens both, because the originals measure 1.92:1 and 2.14:1
    on white and fail AA.
  * Near-black is #111318 rather than #000000 - a slight blue bias toward the
    accent, so the neutral reads as chosen rather than inherited.
"""

# --- palette -----------------------------------------------------------------

LIGHT = {
    "ground": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_sunken": "#F5F6F8",
    "ink": "#111318",
    "ink_2": "#4A5260",
    "ink_muted": "#626B7A",
    "rule": "#D9DDE4",
    "rule_strong": "#111318",
    "accent": "#1D4ED8",
    "accent_ink": "#FFFFFF",
    "accent_quiet": "#E8EDFB",
    "success": "#0F7B4F",
    "warning": "#9A6400",
    "danger": "#B4271F",
}

DARK = {
    "ground": "#0D1117",
    "surface": "#151B24",
    "surface_sunken": "#10161E",
    "ink": "#E9EDF4",
    "ink_2": "#B3BDCD",
    "ink_muted": "#7F8B9D",
    "rule": "#28313F",
    "rule_strong": "#E9EDF4",
    "accent": "#38BDF8",
    "accent_ink": "#06212E",
    "accent_quiet": "#10243A",
    "success": "#34D399",
    "warning": "#E0A83C",
    "danger": "#FF8B81",
}

# Categorical chart ramps. Capped at six: a chart needing more series switches
# to a sorted bar chart with direct labels rather than extending the ramp.
# Adjacent entries are deliberately close in luminance, which is exactly why
# colour must never carry meaning alone - labels do that work.
CATEGORICAL_LIGHT = ["#1D4ED8", "#0F7B4F", "#9A6400", "#B4271F", "#5B4B8A", "#1F6F7A"]
CATEGORICAL_DARK = ["#38BDF8", "#34D399", "#E0A83C", "#FF8B81", "#B39DFF", "#5FD4C4"]

# --- type --------------------------------------------------------------------

# Steps: 10 11 12 14 16 20 28 40
TYPE_SCALE = {
    "display": {"size": 40, "line_height": 1.0, "weight": 700, "tracking": "-0.03em"},
    "h1": {"size": 28, "line_height": 1.1, "weight": 700, "tracking": "-0.02em"},
    "h2": {"size": 20, "line_height": 1.2, "weight": 600, "tracking": "-0.01em"},
    "body": {"size": 16, "line_height": 1.55, "weight": 400, "tracking": "0"},
    "dense": {"size": 14, "line_height": 1.45, "weight": 400, "tracking": "0"},
    "small": {"size": 12, "line_height": 1.4, "weight": 400, "tracking": "0"},
    "label": {"size": 11, "line_height": 1.2, "weight": 600, "tracking": "0.14em",
              "transform": "uppercase"},
    "micro": {"size": 10, "line_height": 1.2, "weight": 500, "tracking": "0.16em",
              "transform": "uppercase"},
}

FONTS = {
    "dashboard": {
        "ui": '"Archivo", "Segoe UI", Arial, sans-serif',
        "mono": '"IBM Plex Mono", Consolas, "Courier New", monospace',
    },
    # tkinter can only use locally installed faces, so the widget uses the
    # Windows-native counterparts. Segoe UI beats Arial at 8-16px on Windows.
    "widget": {
        "ui": "Segoe UI",
        "ui_fallback": "Arial",
        "mono": "Consolas",
    },
}

# --- spacing and density -----------------------------------------------------

SPACING = {
    "grid_gap": "8px",
    "card_padding": "12px",
    "card_padding_comfortable": "20px",
    "row_height": "36px",
    "header_height": "56px",
    "radius": "0",
    "shadow": "none",
}

# --- contrast maths (WCAG 2.1) ----------------------------------------------


def relative_luminance(hex_colour):
    """WCAG relative luminance for a #RRGGBB string."""
    value = hex_colour.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ]
    r, g, b = linear
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(hex_a, hex_b):
    """WCAG contrast ratio between two #RRGGBB strings. Range 1.0 to 21.0."""
    lighter, darker = sorted(
        (relative_luminance(hex_a), relative_luminance(hex_b)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_design_tokens.py -q -o addopts=""`
Expected: PASS (all parametrised cases)

- [ ] **Step 5: Run the full suite**

Run: `python -m pytest -q -m "not integration" -o addopts=""`
Expected: 176 existing + new token tests, all passing

- [ ] **Step 6: Commit**

```bash
git add design_tokens.py tests/test_design_tokens.py
git commit -m "feat: add design token module with contrast enforcement"
```

---

### Task 2: CSS generator and the staleness test

**Files:**
- Create: `scripts/build_tokens.py`
- Create: `static/css/tokens.css` (generated, committed)
- Test: `tests/test_build_tokens.py`

**Interfaces:**
- Consumes: `design_tokens.LIGHT`, `.DARK`, `.TYPE_SCALE`, `.SPACING`, `.FONTS`, `.CATEGORICAL_LIGHT`, `.CATEGORICAL_DARK`
- Produces: `scripts.build_tokens.render_css() -> str` and `scripts.build_tokens.write_css(path) -> bool` (returns True when the file changed); the CSS custom properties `--ground`, `--surface`, `--surface-sunken`, `--ink`, `--ink-2`, `--ink-muted`, `--rule`, `--rule-strong`, `--accent`, `--accent-ink`, `--accent-quiet`, `--success`, `--warning`, `--danger`, `--cat-1`..`--cat-6`, `--font-ui`, `--font-mono`, `--grid-gap`, `--card-padding`, `--card-padding-comfortable`, `--row-height`, `--header-height`, `--radius`, `--shadow`, and `--fs-*` / `--lh-*` / `--fw-*` / `--tr-*` per type role

- [ ] **Step 1: Write the failing test**

Create `tests/test_build_tokens.py`:

```python
"""The generated tokens.css must never drift from design_tokens.py."""
import io
import os

import design_tokens as dt
from scripts import build_tokens

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_CSS = os.path.join(REPO_ROOT, "static", "css", "tokens.css")


def test_committed_tokens_css_matches_generator():
    """Regenerate and compare. Fails if tokens.css is stale."""
    on_disk = io.open(TOKENS_CSS, encoding="utf-8").read()
    assert on_disk == build_tokens.render_css(), (
        "static/css/tokens.css is stale. Run: python scripts/build_tokens.py"
    )


def test_light_palette_is_defined_on_bare_root():
    """Light must be the un-stamped default, not hidden behind a media query."""
    css = build_tokens.render_css()
    bare_root = css.split("@media")[0]
    for token, value in dt.LIGHT.items():
        assert f"--{token.replace('_', '-')}: {value};" in bare_root


def test_dark_overrides_exist_for_both_system_and_explicit():
    css = build_tokens.render_css()
    assert '@media (prefers-color-scheme: dark)' in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css


def test_every_dark_token_is_overridden():
    css = build_tokens.render_css()
    dark_section = css.split(':root[data-theme="dark"]')[1]
    for token, value in dt.DARK.items():
        assert f"--{token.replace('_', '-')}: {value};" in dark_section


def test_categorical_ramp_is_emitted():
    css = build_tokens.render_css()
    for i, colour in enumerate(dt.CATEGORICAL_LIGHT, start=1):
        assert f"--cat-{i}: {colour};" in css
    for i, colour in enumerate(dt.CATEGORICAL_DARK, start=1):
        assert f"--cat-{i}: {colour};" in css


def test_radius_and_shadow_are_flat():
    css = build_tokens.render_css()
    assert "--radius: 0;" in css
    assert "--shadow: none;" in css
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_build_tokens.py -q -o addopts=""`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts'`

- [ ] **Step 3: Write the generator**

Create `scripts/__init__.py` (empty file, so `from scripts import build_tokens` resolves):

```python
```

Create `scripts/build_tokens.py`:

```python
"""Generate static/css/tokens.css from design_tokens.py.

Run after any change to design_tokens.py:

    python scripts/build_tokens.py

tests/test_build_tokens.py fails if the committed CSS is stale, so this can
never silently drift.
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import design_tokens as dt  # noqa: E402

HEADER = """/* GENERATED FILE - DO NOT EDIT BY HAND.
 * Source: design_tokens.py
 * Regenerate: python scripts/build_tokens.py
 * Guarded by: tests/test_build_tokens.py
 */
"""


def _css_name(token):
    return token.replace("_", "-")


def _palette_block(palette, categorical, indent="  "):
    lines = [f"{indent}--{_css_name(k)}: {v};" for k, v in palette.items()]
    lines += [f"{indent}--cat-{i}: {c};" for i, c in enumerate(categorical, start=1)]
    return "\n".join(lines)


def _static_block(indent="  "):
    lines = [
        f"{indent}--font-ui: {dt.FONTS['dashboard']['ui']};",
        f"{indent}--font-mono: {dt.FONTS['dashboard']['mono']};",
    ]
    for key, value in dt.SPACING.items():
        lines.append(f"{indent}--{_css_name(key)}: {value};")
    for role, spec in dt.TYPE_SCALE.items():
        lines.append(f"{indent}--fs-{role}: {spec['size']}px;")
        lines.append(f"{indent}--lh-{role}: {spec['line_height']};")
        lines.append(f"{indent}--fw-{role}: {spec['weight']};")
        lines.append(f"{indent}--tr-{role}: {spec['tracking']};")
    return "\n".join(lines)


def render_css():
    """Return the full tokens.css text."""
    light = _palette_block(dt.LIGHT, dt.CATEGORICAL_LIGHT)
    dark = _palette_block(dt.DARK, dt.CATEGORICAL_DARK)
    static = _static_block()
    return (
        f"{HEADER}\n"
        "/* Light is the base state: it applies when the root carries no\n"
        " * data-theme stamp and the OS is not in dark mode. */\n"
        ":root {\n"
        f"{light}\n"
        f"{static}\n"
        "}\n"
        "\n"
        "/* System dark, unless the viewer explicitly chose light. */\n"
        "@media (prefers-color-scheme: dark) {\n"
        '  :root:not([data-theme="light"]) {\n'
        f"{_palette_block(dt.DARK, dt.CATEGORICAL_DARK, indent='    ')}\n"
        "  }\n"
        "}\n"
        "\n"
        "/* Explicit dark choice wins over a light OS. */\n"
        ':root[data-theme="dark"] {\n'
        f"{dark}\n"
        "}\n"
    )


def write_css(path):
    """Write tokens.css. Returns True if the file changed."""
    new = render_css()
    old = None
    if os.path.exists(path):
        old = io.open(path, encoding="utf-8").read()
    if old == new:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="").write(new)
    return True


if __name__ == "__main__":
    target = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "static", "css", "tokens.css",
    )
    changed = write_css(target)
    print(f"{'wrote' if changed else 'unchanged'}: {target}")
```

- [ ] **Step 4: Generate the CSS**

Run: `python scripts/build_tokens.py`
Expected: `wrote: .../static/css/tokens.css`

- [ ] **Step 5: Run test to verify it passes**

Run: `python -m pytest tests/test_build_tokens.py -q -o addopts=""`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add scripts/__init__.py scripts/build_tokens.py static/css/tokens.css tests/test_build_tokens.py
git commit -m "feat: generate tokens.css from design tokens with staleness guard"
```

---

### Task 3: Point config.py at the tokens

**Files:**
- Modify: `config.py:118-141` (the `# Colors` and `# Fonts` blocks inside `UI_CONFIG`)
- Modify: `config.py:195-209` (`get_font`)
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: `design_tokens.DARK`, `.FONTS`, `.TYPE_SCALE`
- Produces: `UI_CONFIG` keys `ground`, `ink`, `surface`, `surface_sunken`, `ink_muted`, `accent`, `success`, `warning`, `danger`, `font_family`, `font_family_mono`; `config.get_font(role)` gains role `'stats'` returning the mono family

- [ ] **Step 1: Write the failing test**

Append to `tests/test_config.py`, inside `class TestAIPricingConfig`'s file but as a new class at the end:

```python
class TestDesignTokenWiring:
    """The widget must draw every colour and font from design_tokens."""

    def test_ui_config_colours_come_from_dark_tokens(self):
        import config
        import design_tokens as dt
        assert config.UI_CONFIG['ground'] == dt.DARK['ground']
        assert config.UI_CONFIG['ink'] == dt.DARK['ink']
        assert config.UI_CONFIG['surface'] == dt.DARK['surface']
        assert config.UI_CONFIG['surface_sunken'] == dt.DARK['surface_sunken']
        assert config.UI_CONFIG['ink_muted'] == dt.DARK['ink_muted']
        assert config.UI_CONFIG['accent'] == dt.DARK['accent']
        assert config.UI_CONFIG['success'] == dt.DARK['success']
        assert config.UI_CONFIG['warning'] == dt.DARK['warning']
        assert config.UI_CONFIG['danger'] == dt.DARK['danger']

    def test_widget_is_flat(self):
        import config
        assert config.UI_CONFIG['corner_radius'] == 0

    def test_widget_font_family_is_segoe_ui(self):
        import config
        import design_tokens as dt
        assert config.UI_CONFIG['font_family'] == dt.FONTS['widget']['ui']
        assert config.UI_CONFIG['font_family_mono'] == dt.FONTS['widget']['mono']

    def test_stats_role_uses_mono(self):
        """Figures use Consolas; the other four roles use Segoe UI."""
        import config
        import design_tokens as dt
        assert config.get_font('stats')[0] == dt.FONTS['widget']['mono']
        for role in ('title', 'normal', 'small', 'large'):
            assert config.get_font(role)[0] == dt.FONTS['widget']['ui']
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py::TestDesignTokenWiring -q -o addopts=""`
Expected: FAIL — `KeyError: 'ground'`

- [ ] **Step 3: Rewrite the colour and font blocks**

In `config.py`, add near the top with the other imports:

```python
import design_tokens
```

Replace the `# Colors` block (currently `'bg_color'` through `'brand_dari_color'`) with:

```python
    # Colors - semantic roles from design_tokens.DARK (widget is dark-only).
    # Env overrides are kept so a colour can still be tuned without a code change.
    'ground': os.environ.get('FACTDARI_COLOR_GROUND', design_tokens.DARK['ground']),
    'surface': os.environ.get('FACTDARI_COLOR_SURFACE', design_tokens.DARK['surface']),
    'surface_sunken': os.environ.get('FACTDARI_COLOR_SURFACE_SUNKEN', design_tokens.DARK['surface_sunken']),
    'ink': os.environ.get('FACTDARI_COLOR_INK', design_tokens.DARK['ink']),
    'ink_muted': os.environ.get('FACTDARI_COLOR_INK_MUTED', design_tokens.DARK['ink_muted']),
    'rule': os.environ.get('FACTDARI_COLOR_RULE', design_tokens.DARK['rule']),
    'accent': os.environ.get('FACTDARI_COLOR_ACCENT', design_tokens.DARK['accent']),
    'success': os.environ.get('FACTDARI_COLOR_SUCCESS', design_tokens.DARK['success']),
    'warning': os.environ.get('FACTDARI_COLOR_WARNING', design_tokens.DARK['warning']),
    'danger': os.environ.get('FACTDARI_COLOR_DANGER', design_tokens.DARK['danger']),
```

Replace the `# Fonts` block with:

```python
    # Fonts - tkinter can only use locally installed faces.
    'font_family': design_tokens.FONTS['widget']['ui'],
    'font_family_mono': design_tokens.FONTS['widget']['mono'],
    'title_font_size': design_tokens.TYPE_SCALE['h2']['size'] - 6,   # 14
    'normal_font_size': design_tokens.TYPE_SCALE['small']['size'] - 2,  # 10
    'small_font_size': design_tokens.TYPE_SCALE['micro']['size'] - 2,   # 8
    'large_font_size': design_tokens.TYPE_SCALE['body']['size'],        # 16
    'stats_font_size': design_tokens.TYPE_SCALE['micro']['size'] - 1,   # 9
```

Change `'corner_radius': 15,` to `'corner_radius': 0,`.

- [ ] **Step 4: Update `get_font` so `stats` uses the mono family**

Replace the body of `get_font`:

```python
def get_font(font_type):
    """Get font tuple based on predefined settings.

    The 'stats' role carries counts, levels and timings, so it uses the
    monospace family for tabular figures. Everything else uses the UI family.
    """
    ui = UI_CONFIG['font_family']
    mono = UI_CONFIG['font_family_mono']
    if font_type == 'title':
        return (ui, UI_CONFIG['title_font_size'], 'bold')
    elif font_type == 'normal':
        return (ui, UI_CONFIG['normal_font_size'])
    elif font_type == 'small':
        return (ui, UI_CONFIG['small_font_size'])
    elif font_type == 'large':
        return (ui, UI_CONFIG['large_font_size'], 'bold')
    elif font_type == 'stats':
        return (mono, UI_CONFIG['stats_font_size'])
    else:
        return (ui, UI_CONFIG['normal_font_size'])
```

- [ ] **Step 5: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -q -o addopts=""`
Expected: PASS. If an older test asserts `font_family == "Trebuchet MS"` or a removed colour key, update that test to the new value — the rename is intentional.

- [ ] **Step 6: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "refactor: derive widget colours and fonts from design tokens"
```

---

### Task 4: Rename widget colour attributes to semantic roles

**Files:**
- Modify: `factdari.py:95-107` (the twelve colour assignments in `__init__`)
- Modify: `factdari.py` throughout (214 call sites)
- Test: `tests/test_factdari.py`

**Interfaces:**
- Consumes: `config.UI_CONFIG` keys from Task 3
- Produces: `FactDariApp` attributes `GROUND`, `INK`, `SURFACE`, `SURFACE_SUNKEN`, `INK_MUTED`, `RULE`, `ACCENT`, `SUCCESS`, `WARNING`, `DANGER`

- [ ] **Step 1: Write the failing test**

Append to `tests/test_factdari.py`:

```python
def test_widget_colour_attributes_are_semantic():
    """Appearance-based names are gone; roles resolve from tokens."""
    import design_tokens as dt
    app = make_app()
    factdari.FactDariApp._init_theme(app)

    assert app.GROUND == dt.DARK['ground']
    assert app.INK == dt.DARK['ink']
    assert app.SURFACE == dt.DARK['surface']
    assert app.SURFACE_SUNKEN == dt.DARK['surface_sunken']
    assert app.INK_MUTED == dt.DARK['ink_muted']
    assert app.ACCENT == dt.DARK['accent']
    assert app.SUCCESS == dt.DARK['success']
    assert app.WARNING == dt.DARK['warning']
    assert app.DANGER == dt.DARK['danger']


def test_old_appearance_colour_attributes_are_removed():
    app = make_app()
    factdari.FactDariApp._init_theme(app)
    for dead in ('BG_COLOR', 'TEXT_COLOR', 'GREEN_COLOR', 'BLUE_COLOR',
                 'RED_COLOR', 'YELLOW_COLOR', 'GRAY_COLOR', 'STATUS_COLOR',
                 'LISTBOX_BG_COLOR', 'TITLE_BG_COLOR',
                 'BRAND_FACT_COLOR', 'BRAND_DARI_COLOR'):
        assert not hasattr(app, dead), f"{dead} should have been renamed"


def test_no_literal_hex_colours_in_factdari():
    """Every colour must resolve through a token."""
    import io
    import os
    import re
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'factdari.py')
    source = io.open(path, encoding='utf-8').read()
    literals = re.findall(r'#[0-9a-fA-F]{6}\b', source)
    assert literals == [], f"literal hex colours found: {sorted(set(literals))}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_factdari.py -q -o addopts="" -k "colour or hex"`
Expected: FAIL — `AttributeError: type object 'FactDariApp' has no attribute '_init_theme'`

- [ ] **Step 3: Extract theme setup into `_init_theme`**

In `factdari.py`, replace the twelve colour assignments in `__init__` with a call and a new method. Delete the old lines assigning `self.BG_COLOR`, `self.TITLE_BG_COLOR`, `self.LISTBOX_BG_COLOR`, `self.TEXT_COLOR`, `self.GREEN_COLOR`, `self.BLUE_COLOR`, `self.RED_COLOR`, `self.YELLOW_COLOR`, `self.GRAY_COLOR`, `self.STATUS_COLOR`, `self.BRAND_FACT_COLOR`, `self.BRAND_DARI_COLOR`, and put `self._init_theme()` in their place.

Add the method:

```python
    def _init_theme(self):
        """Resolve every widget colour from the shared design tokens.

        The widget is dark-only; config.UI_CONFIG already carries the DARK set.
        Names are semantic roles, not appearances, so a palette change never
        requires touching call sites.
        """
        self.GROUND = config.UI_CONFIG['ground']
        self.SURFACE = config.UI_CONFIG['surface']
        self.SURFACE_SUNKEN = config.UI_CONFIG['surface_sunken']
        self.INK = config.UI_CONFIG['ink']
        self.INK_MUTED = config.UI_CONFIG['ink_muted']
        self.RULE = config.UI_CONFIG['rule']
        self.ACCENT = config.UI_CONFIG['accent']
        self.SUCCESS = config.UI_CONFIG['success']
        self.WARNING = config.UI_CONFIG['warning']
        self.DANGER = config.UI_CONFIG['danger']
```

- [ ] **Step 4: Rename the 214 call sites**

Run this from the repo root. It is a pure rename — verify with `git diff` afterwards that only colour references changed.

```bash
python - <<'PYEOF'
import io
RENAMES = [
    ("self.BG_COLOR", "self.GROUND"),
    ("self.TEXT_COLOR", "self.INK"),
    ("self.LISTBOX_BG_COLOR", "self.SURFACE"),
    ("self.TITLE_BG_COLOR", "self.SURFACE_SUNKEN"),
    ("self.GRAY_COLOR", "self.INK_MUTED"),
    ("self.BLUE_COLOR", "self.ACCENT"),
    ("self.GREEN_COLOR", "self.SUCCESS"),
    ("self.RED_COLOR", "self.DANGER"),
    # STATUS_COLOR and YELLOW_COLOR both collapse into WARNING
    ("self.STATUS_COLOR", "self.WARNING"),
    ("self.YELLOW_COLOR", "self.WARNING"),
    # brand colours collapse into the roles that preserve their appearance
    ("self.BRAND_FACT_COLOR", "self.SUCCESS"),
    ("self.BRAND_DARI_COLOR", "self.ACCENT"),
]
s = io.open("factdari.py", encoding="utf-8").read()
for old, new in RENAMES:
    print(f"{old:<28} -> {new:<22} {s.count(old):>4} sites")
    s = s.replace(old, new)
io.open("factdari.py", "w", encoding="utf-8", newline="").write(s)
PYEOF
```

- [ ] **Step 5: Remove any remaining literal hex**

Run: `grep -nE "#[0-9a-fA-F]{6}" factdari.py`
Expected: 7 hits before this step. Replace each with the matching `self.<ROLE>` attribute or a `config.UI_CONFIG` lookup. Re-run until the grep is empty.

- [ ] **Step 6: Run tests to verify they pass**

Run: `python -m pytest -q -m "not integration" -o addopts=""`
Expected: PASS. Existing tests that referenced the old attribute names must be updated to the new ones.

- [ ] **Step 7: Commit**

```bash
git add factdari.py tests/test_factdari.py
git commit -m "refactor: rename widget colours to semantic token roles"
```

---

### Task 5: Self-host Archivo and IBM Plex Mono

**Files:**
- Create: `static/fonts/` (woff2 files)
- Create: `static/css/fonts.css`
- Modify: `templates/analytics_factdari.html:12` (remove the Google Fonts link)

**Interfaces:**
- Consumes: nothing
- Produces: `@font-face` families `Archivo` and `IBM Plex Mono`, referenced by `--font-ui` / `--font-mono` from Task 2

- [ ] **Step 1: Download the woff2 files**

Google serves woff2 only to modern user agents, so the UA header matters.

```bash
mkdir -p static/fonts
python - <<'PYEOF'
import os, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
SPECS = {
    "archivo": "https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&display=swap",
    "ibmplexmono": "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap",
}
for name, url in SPECS.items():
    css = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read().decode()
    urls = re.findall(r"url\((https://fonts\.gstatic\.com/[^)]+\.woff2)\)", css)
    seen = []
    for u in urls:
        if u in seen:
            continue
        seen.append(u)
    print(f"{name}: {len(seen)} files")
    for i, u in enumerate(seen):
        out = os.path.join("static", "fonts", f"{name}-{i}.woff2")
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA)) as r, \
             open(out, "wb") as f:
            f.write(r.read())
        print("  ->", out)
PYEOF
```

- [ ] **Step 2: Write `static/css/fonts.css`**

Inspect the downloaded set (`ls static/fonts`) and write one `@font-face` per weight actually present. The template below covers the four Archivo weights and three IBM Plex Mono weights requested above; adjust the file indices to match what landed on disk.

```css
/* Self-hosted so the dashboard works offline. */
@font-face {
  font-family: 'Archivo';
  font-style: normal;
  font-weight: 400 700;      /* variable range */
  font-display: swap;
  src: url('/static/fonts/archivo-0.woff2') format('woff2');
}
@font-face {
  font-family: 'IBM Plex Mono';
  font-style: normal;
  font-weight: 400;
  font-display: swap;
  src: url('/static/fonts/ibmplexmono-0.woff2') format('woff2');
}
@font-face {
  font-family: 'IBM Plex Mono';
  font-style: normal;
  font-weight: 600;
  font-display: swap;
  src: url('/static/fonts/ibmplexmono-1.woff2') format('woff2');
}
```

- [ ] **Step 3: Update the template head**

In `templates/analytics_factdari.html`, delete line 12 (the `fonts.googleapis.com` link) and add these before the existing `analytics.css` link on line 18:

```html
    <link rel="stylesheet" href="/static/css/fonts.css">
    <link rel="stylesheet" href="/static/css/tokens.css">
```

- [ ] **Step 4: Verify no external font request remains**

Run: `grep -n "fonts.googleapis.com\|fonts.gstatic.com" templates/analytics_factdari.html static/css/*.css`
Expected: no output

- [ ] **Step 5: Commit**

```bash
git add static/fonts static/css/fonts.css templates/analytics_factdari.html
git commit -m "feat: self-host Archivo and IBM Plex Mono for offline dashboard"
```

---

### Task 6: Convert analytics.css to tokens

**Files:**
- Modify: `static/css/analytics.css` (49 hex literals, 40 `box-shadow`, 61 `border-radius`)
- Test: `tests/test_dashboard_css.py`

**Interfaces:**
- Consumes: the custom properties from Task 2, the families from Task 5
- Produces: an `analytics.css` containing no literal colour, no non-zero radius and no shadow

- [ ] **Step 1: Write the failing test**

Create `tests/test_dashboard_css.py`:

```python
"""Structural enforcement for the dashboard stylesheet."""
import io
import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANALYTICS_CSS = os.path.join(REPO_ROOT, "static", "css", "analytics.css")


def _css():
    return io.open(ANALYTICS_CSS, encoding="utf-8").read()


def _strip_comments(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def test_no_literal_hex_colours():
    literals = re.findall(r"#[0-9a-fA-F]{3,8}\b", _strip_comments(_css()))
    assert literals == [], f"literal hex found: {sorted(set(literals))}"


def test_no_literal_rgb_colours():
    literals = re.findall(r"\brgba?\(\s*\d", _strip_comments(_css()))
    assert literals == [], "literal rgb()/rgba() found; use a token"


def test_no_shadows():
    """Swiss separates with 1px rules, not shadows."""
    css = _strip_comments(_css())
    offenders = [
        line.strip() for line in css.splitlines()
        if "box-shadow" in line and "none" not in line
    ]
    assert offenders == [], f"box-shadow found: {offenders[:5]}"


def test_no_nonzero_radius():
    css = _strip_comments(_css())
    offenders = [
        line.strip() for line in css.splitlines()
        if "border-radius" in line
        and not re.search(r"border-radius:\s*(0|var\(--radius\))\s*;", line)
    ]
    assert offenders == [], f"non-zero border-radius found: {offenders[:5]}"


def test_no_gradients():
    assert "linear-gradient" not in _strip_comments(_css())


def test_font_families_come_from_tokens():
    css = _strip_comments(_css())
    assert "Inter" not in css, "Inter was the old face; use var(--font-ui)"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: FAIL on all six — 49 hex, 40 shadows, 61 radii, gradients and `Inter` all present

- [ ] **Step 3: Delete the old token blocks**

Remove the entire `:root { ... }` block at the top of `analytics.css` (lines 2-36) and the `@media (prefers-color-scheme: dark) { ... }` block that follows (lines 39-67). `tokens.css` now supplies all of it, and it is linked ahead of `analytics.css` by Task 5.

- [ ] **Step 4: Apply the conversion rules**

Work through `analytics.css` top to bottom applying these rules. Each is mechanical; the tests in Step 1 verify the outcome.

| Find | Replace with |
|---|---|
| `var(--bg)`, `var(--bg-secondary)` | `var(--ground)` |
| `var(--bg-tertiary)` | `var(--surface-sunken)` |
| `var(--card)` | `var(--surface)` |
| `var(--text)` | `var(--ink)` |
| `var(--text-secondary)` | `var(--ink-2)` |
| `var(--muted)` | `var(--ink-muted)` |
| `var(--primary)`, `var(--primary-light)`, `var(--primary-lighter)` | `var(--accent)` |
| `var(--success)` | `var(--success)` (unchanged name, new value) |
| `var(--warning)` | `var(--warning)` |
| `var(--border)`, `var(--border-light)` | `var(--rule)` |
| `var(--radius)`, `var(--radius-sm)`, `var(--radius-lg)`, `var(--radius-xl)` | `var(--radius)` |
| any `box-shadow: ...` | delete the declaration; add `border: 1px solid var(--rule);` where the shadow was the only separation |
| any `background: linear-gradient(...)` | `background: var(--accent);` |
| gradient text (`-webkit-background-clip: text`) | delete the clip declarations; `color: var(--ink);` |
| `var(--transition-spring)` | `var(--transition)` |
| any literal `#rrggbb` | the matching token |
| `font-family: 'Inter', ...` | `font-family: var(--font-ui);` |

Then apply the density rules from `SPACING`: card padding to `var(--card-padding)`, table rows to `var(--row-height)`, grid gaps to `var(--grid-gap)`. Add `font-variant-numeric: tabular-nums;` to every numeric table cell and stat value.

- [ ] **Step 5: Run test to verify it passes**

Run: `python -m pytest tests/test_dashboard_css.py -q -o addopts=""`
Expected: PASS

- [ ] **Step 6: Look at it**

Run: `python analytics_factdari.py` and open `http://localhost:5000`. Check all seven tabs render, nothing is invisible, and no element has lost its separation now that shadows are gone.

- [ ] **Step 7: Commit**

```bash
git add static/css/analytics.css tests/test_dashboard_css.py
git commit -m "refactor: convert dashboard stylesheet to design tokens"
```

---

### Task 7: Theme toggle

**Files:**
- Modify: `templates/analytics_factdari.html:49` (inside `div.nav-actions`)
- Modify: `static/js/analytics.js` (add the toggle module near the top-level IIFE)
- Modify: `static/css/analytics.css` (toggle button styles)

**Interfaces:**
- Consumes: the `data-theme` selectors emitted by Task 2
- Produces: `window.__factdariTheme` with `.get() -> 'light'|'dark'|'system'` and `.set(value)`; a `factdari:themechange` CustomEvent on `document` carrying `{ detail: { theme } }`, which Task 8 listens for

- [ ] **Step 1: Add the control to the navbar**

Inside `<div class="nav-actions">` in `templates/analytics_factdari.html`:

```html
                    <button type="button"
                            id="theme-toggle"
                            class="theme-toggle"
                            aria-label="Switch colour theme">
                        <span data-theme-label>System</span>
                    </button>
```

- [ ] **Step 2: Add the toggle module**

Add near the top of the IIFE in `static/js/analytics.js`, replacing the `let isDarkMode = ...` line on line 8:

```js
  // --- theme -----------------------------------------------------------
  // Three states: 'system' (no stamp, follows the OS), 'light', 'dark'.
  const THEME_KEY = 'factdari-theme';
  const THEME_ORDER = ['system', 'light', 'dark'];

  function readStoredTheme() {
    try {
      const stored = localStorage.getItem(THEME_KEY);
      return THEME_ORDER.includes(stored) ? stored : 'system';
    } catch (e) {
      return 'system';   // private mode, blocked storage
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
    document.dispatchEvent(
      new CustomEvent('factdari:themechange', { detail: { theme } })
    );
  }

  function setTheme(theme) {
    try { localStorage.setItem(THEME_KEY, theme); } catch (e) { /* non-fatal */ }
    applyTheme(theme);
  }

  window.__factdariTheme = { get: readStoredTheme, set: setTheme };

  function setupThemeToggle() {
    applyTheme(readStoredTheme());
    const button = document.getElementById('theme-toggle');
    if (!button) return;
    button.addEventListener('click', () => {
      const next = THEME_ORDER[(THEME_ORDER.indexOf(readStoredTheme()) + 1) % THEME_ORDER.length];
      setTheme(next);
    });
    // A system-theme change only matters while we are actually following it.
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
      if (readStoredTheme() === 'system') applyTheme('system');
    });
  }
```

Call `setupThemeToggle();` from the existing DOM-ready initialisation. Delete the old `updateTheme` function and its `matchMedia(...).addEventListener('change', updateTheme)` registration — Task 8 replaces that behaviour.

- [ ] **Step 3: Style the control**

Add to `static/css/analytics.css`:

```css
.theme-toggle {
  font-family: var(--font-mono);
  font-size: var(--fs-label);
  letter-spacing: var(--tr-label);
  text-transform: uppercase;
  color: var(--ink-2);
  background: var(--surface);
  border: 1px solid var(--rule);
  border-radius: var(--radius);
  padding: 6px 12px;
  cursor: pointer;
  transition: var(--transition);
}
.theme-toggle:hover { color: var(--ink); border-color: var(--ink-muted); }
.theme-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
```

- [ ] **Step 4: Verify by hand**

Run `python analytics_factdari.py`, open the dashboard, click the toggle three times. Expected: System → Light → Dark → System, the palette changes each time, and the choice survives a reload.

- [ ] **Step 5: Commit**

```bash
git add templates/analytics_factdari.html static/js/analytics.js static/css/analytics.css
git commit -m "feat: add three-state theme toggle to dashboard"
```

---

### Task 8: Drive Chart.js from the tokens

**Files:**
- Modify: `static/js/analytics.js` (208 colour literals)

**Interfaces:**
- Consumes: `factdari:themechange` from Task 7; the `--cat-1`..`--cat-6` and palette custom properties from Task 2
- Produces: `token(name) -> string`, `categoricalPalette(count) -> string[]`, `applyChartDefaults()`

- [ ] **Step 1: Add the token readers**

Add to `static/js/analytics.js` after the theme module:

```js
  // --- chart theming ---------------------------------------------------
  function token(name) {
    return getComputedStyle(document.documentElement)
      .getPropertyValue('--' + name).trim();
  }

  // Capped at six by design. A chart needing more series must switch to a
  // sorted bar chart with direct labels rather than inventing colours.
  const CATEGORICAL_CAP = 6;

  function categoricalPalette(count) {
    if (count > CATEGORICAL_CAP) {
      console.warn(
        `FactDari: ${count} series exceeds the ${CATEGORICAL_CAP}-colour cap; ` +
        'use a sorted bar chart with direct labels instead.'
      );
    }
    const ramp = [];
    for (let i = 1; i <= CATEGORICAL_CAP; i += 1) ramp.push(token('cat-' + i));
    return Array.from({ length: count }, (_, i) => ramp[i % CATEGORICAL_CAP]);
  }

  function applyChartDefaults() {
    Chart.defaults.font.family = token('font-ui') || 'Archivo, sans-serif';
    Chart.defaults.font.size = 12;
    Chart.defaults.color = token('ink-muted');
    Chart.defaults.borderColor = token('rule');
    Chart.defaults.plugins.legend.labels.color = token('ink-2');
    Chart.defaults.plugins.tooltip.backgroundColor = token('surface');
    Chart.defaults.plugins.tooltip.titleColor = token('ink');
    Chart.defaults.plugins.tooltip.bodyColor = token('ink-2');
    Chart.defaults.plugins.tooltip.borderColor = token('rule');
    Chart.defaults.plugins.tooltip.borderWidth = 1;
    Chart.defaults.plugins.tooltip.cornerRadius = 0;
    Chart.defaults.scale.grid.color = token('rule');
    Chart.defaults.scale.ticks.color = token('ink-muted');
  }

  function restyleAllCharts() {
    applyChartDefaults();
    Object.keys(charts).forEach((key) => {
      const chart = charts[key];
      if (!chart || !chart.config) return;
      const sets = chart.data.datasets || [];
      const isCategorical = sets.length === 1 && Array.isArray(sets[0].backgroundColor);
      sets.forEach((set, i) => {
        if (isCategorical) {
          set.backgroundColor = categoricalPalette(set.data.length);
        } else if (sets.length > 1) {
          set.backgroundColor = categoricalPalette(sets.length)[i];
          set.borderColor = categoricalPalette(sets.length)[i];
        } else {
          set.backgroundColor = token('accent');
          set.borderColor = token('accent');
        }
      });
      chart.update('none');
    });
  }

  document.addEventListener('factdari:themechange', restyleAllCharts);
```

- [ ] **Step 2: Remove the colour literals**

Run `grep -nE "#[0-9a-fA-F]{6}|rgba?\(" static/js/analytics.js` (208 hits). For each chart config, delete the hard-coded `backgroundColor` / `borderColor` / `gridLines` / tick-colour values and let the defaults apply. Where a chart genuinely needs a categorical set, call `categoricalPalette(n)`.

Call `applyChartDefaults();` once before the first chart is constructed.

- [ ] **Step 3: Guarantee charts never rely on colour alone**

For every chart using `categoricalPalette`, confirm a legend or direct data labels are enabled. Adjacent ramp entries sit within ~1.05:1 of each other in luminance, so colour alone is not distinguishable in greyscale or for many colour-blind viewers.

```js
      options: {
        plugins: {
          legend: { display: true, position: 'bottom' }
        }
      }
```

- [ ] **Step 4: Verify**

Run: `grep -cE "#[0-9a-fA-F]{6}|rgba?\(" static/js/analytics.js`
Expected: `0`

Then run `python analytics_factdari.py`, open the dashboard and check all 35 charts across the seven tabs render, and that toggling the theme restyles them without a reload.

- [ ] **Step 5: Commit**

```bash
git add static/js/analytics.js
git commit -m "refactor: drive Chart.js styling from design tokens"
```

---

### Task 9: Final verification

**Files:**
- Modify: `README.md` (skill install note, token workflow)
- Modify: `CLAUDE.md` (design system convention)

**Interfaces:**
- Consumes: everything above
- Produces: no code interfaces

- [ ] **Step 1: Run the whole suite**

Run: `python -m pytest -q -m "not integration" -o addopts=""`
Expected: all pass — the 176 originals plus the token, staleness, config, widget and CSS tests

- [ ] **Step 2: Confirm the enforcement tests actually bite**

Temporarily change `LIGHT["ink_muted"]` in `design_tokens.py` to `#737C8C` and run the suite.
Expected: `test_text_contrast_meets_aa` FAILS (4.21:1) and `test_committed_tokens_css_matches_generator` FAILS. Revert both.

- [ ] **Step 3: Run the widget**

Run: `python factdari.py`
Expected: dark widget, square corners, Segoe UI, figures in Consolas. Click through prev/next/explain/edit/add/categories to confirm no modal lost its colours and that timer pausing still behaves.

- [ ] **Step 4: Document the workflow**

Add to `CLAUDE.md` under the cross-cutting conventions:

```markdown
- **Design tokens are the single source of truth.** `design_tokens.py` defines the palette, type scale, spacing and categorical chart ramps. `config.py` reads the DARK set for the widget; `scripts/build_tokens.py` generates `static/css/tokens.css` for the dashboard; `static/js/analytics.js` reads those custom properties at runtime. After editing `design_tokens.py`, run `python scripts/build_tokens.py` — `tests/test_build_tokens.py` fails if you forget. Never write a literal colour in `factdari.py`, `analytics.css` or `analytics.js`; `tests/test_factdari.py` and `tests/test_dashboard_css.py` enforce this. Text pairs must clear 4.5:1 and chart fills 3:1, enforced by `tests/test_design_tokens.py`.
```

Add to `README.md`:

```markdown
### Design system

The UI is generated from `design_tokens.py`. After changing it:

```bash
python scripts/build_tokens.py
```

The UI/UX guidance skill used to design this system is not tracked in git
(`.claude/` is gitignored). To reinstall it:

```bash
git clone --depth 1 https://github.com/nextlevelbuilder/ui-ux-pro-max-skill /tmp/uiux
cp -r /tmp/uiux/.claude/skills/ui-ux-pro-max .claude/skills/
```
```

- [ ] **Step 5: Commit**

```bash
git add README.md CLAUDE.md
git commit -m "docs: document the design token workflow"
```

---

## Self-Review

**Spec coverage.** Every spec section maps to a task: §4.1 source of truth → Task 1; §4.2 palette → Task 1; §4.3 type scale → Task 1; §4.4 fonts → Tasks 3 and 5; §4.5 spacing → Tasks 1 and 6; §5.1 IA unchanged → no task, deliberately; §5.2 CSS → Task 6; §5.3 charts → Task 8; §5.4 theme → Task 7; §5.5 self-hosted fonts → Task 5; §6.1 rename → Task 4; §6.2 visual changes → Tasks 3 and 4; §6.3 not-touched → Global Constraints; §7 three tests → Tasks 1, 2, 4 and 6; §10 sequence → task order.

**Deviation from the spec, noted deliberately.** The spec describes §5.2 as `analytics.css` being "rewritten" wholesale. Measurement showed the real surface is 49 hex literals, 40 shadows and 61 radii inside 2,654 lines, so Task 6 is a rules-driven conversion pass with a test enforcing the outcome, rather than a line-by-line rewrite. Same result, far less risk.

**Type consistency.** `token()`, `categoricalPalette()`, `applyChartDefaults()` and `restyleAllCharts()` are defined in Task 8 and used only there. `window.__factdariTheme` and the `factdari:themechange` event are produced in Task 7 and consumed in Task 8. `_init_theme()` is defined in Task 4 and used by its own tests. `render_css()` / `write_css()` are defined in Task 2 and consumed by its tests. The semantic attribute names in Task 4 match the `UI_CONFIG` keys produced in Task 3.

**Known ordering constraint.** Task 6 deletes the `:root` blocks from `analytics.css`, so Task 5 (which links `tokens.css`) must land first or the dashboard renders unstyled in between.
