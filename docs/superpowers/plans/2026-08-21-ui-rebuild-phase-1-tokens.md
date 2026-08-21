# UI Rebuild — Phase 1: Token System — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace `design_tokens.py` with a neutral `tokens.json` that generates both the dashboard's CSS custom properties and the widget's Python dict, so both surfaces draw from one verified palette.

**Architecture:** `tokens.json` holds the data. `scripts/build_tokens.py` loads it, provides the WCAG contrast maths, and renders two committed artifacts — `static/css/tokens.css` and `tokens_generated.py`. `config.py` reads the generated Python module; its `UI_CONFIG` keys are deliberately unchanged so `factdari.py` needs no edit in this phase. Drift tests fail if either artifact goes stale.

**Tech Stack:** Python 3 standard library only (no new dependencies), pytest, CSS custom properties.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md)

## Global Constraints

- **Standard library only** in `tokens.json` tooling. No new dependencies.
- **Generated files carry a DO-NOT-EDIT header** and are committed to git.
- **Text contrast ≥ 4.5:1**; **chart fills ≥ 3:1**; verified by test, not by assertion.
- **Categorical ramp capped at exactly 6** per theme.
- **Radius `0`, shadow `none`** — Precision Console has no rounded corners and no shadows.
- **`config.UI_CONFIG` key names must not change in this phase** — `factdari.py` reads `UI_CONFIG['ground']`, `UI_CONFIG['ink']`, `UI_CONFIG['rule']`, `UI_CONFIG['surface']`, `UI_CONFIG['surface_sunken']`, `UI_CONFIG['ink_muted']`, `UI_CONFIG['accent']`, `UI_CONFIG['success']`, `UI_CONFIG['warning']`, `UI_CONFIG['danger']` and must keep working untouched.
- **Env overrides preserved** — every `FACTDARI_COLOR_*` variable keeps working.
- **Three-state theme resolution preserved** — bare `:root` is light; `@media (prefers-color-scheme: dark) :root:not([data-theme="light"])`; `[data-theme="dark"]`; `[data-theme="light"]`. Each dark block redefines the **whole** palette, never a subset.

---

## File Structure

| File | Responsibility |
|---|---|
| `tokens.json` *(create)* | Source of truth. Data only, no logic. |
| `scripts/build_tokens.py` *(rewrite)* | Loads `tokens.json`, contrast maths, renders both artifacts. |
| `tokens_generated.py` *(create, generated)* | Flat dicts for Python consumers. |
| `static/css/tokens.css` *(regenerate)* | CSS custom properties, three-state theming. |
| `config.py:120-140` *(modify)* | Import `tokens_generated` instead of `design_tokens`. |
| `design_tokens.py` *(delete, Task 3)* | Superseded. |
| `tests/test_design_tokens.py` *(rewrite)* | Same rules, re-pointed at `tokens.json`. |
| `tests/test_build_tokens.py` *(rewrite)* | Drift guards for both artifacts. |
| `tests/test_config.py:70,454-490` *(modify)* | Expected values and mapping. |

---

## Token name mapping

The spec renames tokens. `config.UI_CONFIG` keys stay put; only the right-hand side moves.

| Old (`design_tokens.py`) | New (`tokens.json`) | `UI_CONFIG` key |
|---|---|---|
| `ground` | `bg` | `ground` |
| `surface` | `surface` | `surface` |
| `surface_sunken` | `surface_sunken` | `surface_sunken` |
| `ink` | `text` | `ink` |
| `ink_2` | `text_secondary` | — |
| `ink_muted` | `text_muted` | `ink_muted` |
| `rule` | `border` | `rule` |
| `rule_strong` | `border_strong` | — |
| `accent` | `accent` | `accent` |
| `accent_ink` | `accent_ink` | — |
| `accent_quiet` | `accent_quiet` | — |
| `success` / `warning` / `danger` | unchanged | unchanged |
| `medal_gold` / `medal_silver` / `medal_bronze` | **removed** | — |

Medal tokens are removed because spec §4.6 replaces medal emoji with a numeral rank column.

---

### Task 1: `tokens.json` and the loader

**Files:**
- Create: `tokens.json`
- Rewrite: `scripts/build_tokens.py`
- Rewrite: `tests/test_design_tokens.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces: `scripts.build_tokens.load_tokens() -> dict`, `relative_luminance(hex_colour: str) -> float`, `contrast_ratio(hex_a: str, hex_b: str) -> float`. Later tasks call `render_css() -> str` and `render_python() -> str`, added in Task 2.

- [ ] **Step 1: Write `tokens.json`**

```json
{
  "_comment": "Source of truth for the FactDari design system. Edit here, then run: python scripts/build_tokens.py",
  "palette": {
    "light": {
      "bg": "#FFFFFF",
      "surface": "#FFFFFF",
      "surface_sunken": "#F7F8FA",
      "border": "#D5DAE2",
      "border_strong": "#AEB6C2",
      "text": "#14171C",
      "text_secondary": "#545C69",
      "text_muted": "#666E7B",
      "accent": "#1B5FD9",
      "accent_ink": "#FFFFFF",
      "accent_quiet": "#DFE8FC",
      "success": "#177D33",
      "warning": "#8A5A00",
      "danger": "#CF222E"
    },
    "dark": {
      "bg": "#0A0C10",
      "surface": "#10141A",
      "surface_sunken": "#070910",
      "border": "#2B323E",
      "border_strong": "#39424F",
      "text": "#E4E8EE",
      "text_secondary": "#9BA5B4",
      "text_muted": "#7D8695",
      "accent": "#4C8DFF",
      "accent_ink": "#06121F",
      "accent_quiet": "#152A44",
      "success": "#3FB950",
      "warning": "#D29922",
      "danger": "#F85149"
    }
  },
  "categorical": {
    "light": ["#1B5FD9", "#4A9E5C", "#7A4E00", "#C4547F", "#6B34B8", "#12839E"],
    "dark":  ["#4C8DFF", "#7EE787", "#C08A2E", "#F5A9C8", "#A371F7", "#56D4DD"]
  },
  "type_scale": {
    "display": {"size": 25, "line_height": 1.05, "weight": 600, "tracking": "-0.02em"},
    "h1":      {"size": 19, "line_height": 1.15, "weight": 600, "tracking": "-0.015em"},
    "h2":      {"size": 15, "line_height": 1.25, "weight": 600, "tracking": "-0.01em"},
    "body":    {"size": 13, "line_height": 1.5,  "weight": 400, "tracking": "0"},
    "dense":   {"size": 12, "line_height": 1.4,  "weight": 400, "tracking": "0"},
    "label":   {"size": 11, "line_height": 1.2,  "weight": 600, "tracking": "0.08em", "transform": "uppercase"}
  },
  "widget_type": {
    "title": 14,
    "normal": 10,
    "small": 8,
    "large": 16,
    "stats": 9
  },
  "fonts": {
    "dashboard": {
      "ui": "\"Archivo\", \"Segoe UI\", Arial, sans-serif",
      "mono": "\"IBM Plex Mono\", Consolas, \"Courier New\", monospace"
    },
    "widget": {
      "ui": "Segoe UI",
      "ui_fallback": "Arial",
      "mono": "Consolas"
    }
  },
  "spacing": {
    "space_1": "4px",
    "space_2": "8px",
    "space_3": "12px",
    "space_4": "16px",
    "space_5": "24px",
    "space_6": "32px",
    "grid_gap": "8px",
    "card_padding": "12px",
    "row_height": "32px",
    "header_height": "48px",
    "sidebar_width": "200px",
    "radius": "0",
    "shadow": "none",
    "transition": "180ms ease"
  }
}
```

- [ ] **Step 2: Write the failing test**

Replace the entire contents of `tests/test_design_tokens.py`:

```python
"""Enforcement tests for the FactDari design token system."""
import pytest

from scripts import build_tokens as bt

TOKENS = bt.load_tokens()

TEXT_TOKENS = ("text", "text_secondary", "text_muted", "accent",
               "success", "warning", "danger")
GROUND_TOKENS = ("bg", "surface", "surface_sunken")
THEMES = ("light", "dark")


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("text", TEXT_TOKENS)
@pytest.mark.parametrize("ground", GROUND_TOKENS)
def test_text_contrast_meets_aa(theme, text, ground):
    palette = TOKENS["palette"][theme]
    ratio = bt.contrast_ratio(palette[text], palette[ground])
    assert ratio >= 4.5, (
        f"{theme}: {text} ({palette[text]}) on {ground} ({palette[ground]}) "
        f"is {ratio:.2f}:1, below the 4.5:1 AA floor"
    )


@pytest.mark.parametrize("theme", THEMES)
def test_accent_ink_readable_on_accent(theme):
    palette = TOKENS["palette"][theme]
    ratio = bt.contrast_ratio(palette["accent_ink"], palette["accent"])
    assert ratio >= 4.5, f"{theme}: accent_ink on accent is {ratio:.2f}:1"


@pytest.mark.parametrize("theme", THEMES)
def test_accent_reads_on_accent_quiet(theme):
    """The active nav item paints the accent as text on accent_quiet."""
    palette = TOKENS["palette"][theme]
    ratio = bt.contrast_ratio(palette["accent"], palette["accent_quiet"])
    assert ratio >= 4.5, f"{theme}: accent on accent_quiet is {ratio:.2f}:1"


@pytest.mark.parametrize("theme", THEMES)
def test_hairlines_are_visible_against_their_surface(theme):
    """Precision Console has no shadows and no fills: the 1px rule IS the separation."""
    palette = TOKENS["palette"][theme]
    for token in ("border", "border_strong"):
        ratio = bt.contrast_ratio(palette[token], palette["surface"])
        assert ratio >= 1.4, (
            f"{theme}: {token} ({palette[token]}) on surface is {ratio:.2f}:1 "
            f"- too faint to separate anything"
        )


@pytest.mark.parametrize("theme", THEMES)
def test_categorical_ramp_meets_non_text_contrast(theme):
    """Chart fills are graphical objects: WCAG 1.4.11 requires 3:1, not 4.5:1."""
    palette = TOKENS["palette"][theme]
    for colour in TOKENS["categorical"][theme]:
        for ground in ("bg", "surface"):
            ratio = bt.contrast_ratio(colour, palette[ground])
            assert ratio >= 3.0, (
                f"{theme}: {colour} on {ground} is {ratio:.2f}:1"
            )


@pytest.mark.parametrize("theme", THEMES)
def test_categorical_ramp_is_capped_at_six(theme):
    """Beyond six series a chart must switch to sorted bars with direct labels."""
    assert len(TOKENS["categorical"][theme]) == 6


@pytest.mark.parametrize("theme", THEMES)
def test_adjacent_ramp_entries_survive_greyscale(theme):
    """Neighbouring series must differ in luminance, not only in hue."""
    ramp = TOKENS["categorical"][theme]
    for i in range(len(ramp) - 1):
        ratio = bt.contrast_ratio(ramp[i], ramp[i + 1])
        assert ratio >= 1.4, (
            f"{theme}: ramp[{i}] {ramp[i]} and ramp[{i+1}] {ramp[i+1]} "
            f"differ by only {ratio:.2f}:1 - indistinguishable in greyscale"
        )


def test_both_themes_define_identical_token_names():
    light = set(TOKENS["palette"]["light"])
    dark = set(TOKENS["palette"]["dark"])
    assert light == dark, f"asymmetric tokens: {light ^ dark}"


@pytest.mark.parametrize("theme", THEMES)
def test_every_palette_value_is_six_digit_hex(theme):
    for name, value in TOKENS["palette"][theme].items():
        assert len(value) == 7 and value.startswith("#"), f"{theme}.{name} = {value!r}"
        int(value[1:], 16)


def test_medal_tokens_are_gone():
    """Spec 4.6 replaces medal emoji with a numeral rank column."""
    for theme in THEMES:
        for name in TOKENS["palette"][theme]:
            assert not name.startswith("medal_"), f"{theme}.{name} should have been removed"


def test_radius_and_shadow_are_flat():
    assert TOKENS["spacing"]["radius"] == "0"
    assert TOKENS["spacing"]["shadow"] == "none"


def test_widget_type_sizes_are_explicit_and_sane():
    for role, size in TOKENS["widget_type"].items():
        assert isinstance(size, int), f"{role} must be an int point size"
        assert 6 <= size <= 24, f"{role} = {size} is outside the tkinter range"


def test_relative_luminance_rejects_malformed_input():
    for bad in ("#FFF", "FFFFFF!", "", "#GGGGGG"):
        with pytest.raises(ValueError):
            bt.relative_luminance(bad)


def test_contrast_ratio_is_symmetric_and_bounded():
    a, b = "#000000", "#FFFFFF"
    assert bt.contrast_ratio(a, b) == pytest.approx(21.0, abs=0.01)
    assert bt.contrast_ratio(a, b) == pytest.approx(bt.contrast_ratio(b, a))
    assert bt.contrast_ratio(a, a) == pytest.approx(1.0)
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/test_design_tokens.py -q`
Expected: **collection error** — `scripts.build_tokens` has no attribute `load_tokens`.

- [ ] **Step 4: Rewrite `scripts/build_tokens.py` — loader and contrast maths only**

Replace the module docstring and add the three functions below.

**Leave the rest of the file alone in this task.** In particular, keep the existing `import design_tokens as dt` line and the existing `_css_name` / `_palette_block` / `_static_block` / `render_css` / `write_css` / `__main__` block exactly as they are — the old `render_css` still reads `dt.FONTS` and `dt.SPACING`, and `tests/test_build_tokens.py` (still the old version at this point) asserts the committed `tokens.css` matches it. Task 2 replaces all of that. Removing the import here breaks the suite mid-task.

So after this step the file contains, in order: the new docstring, the existing `import design_tokens as dt` and other imports, the new `REPO_ROOT` / `TOKENS_JSON` / `load_tokens` / `relative_luminance` / `contrast_ratio`, then the untouched legacy renderers.

```python
"""Generate static/css/tokens.css and tokens_generated.py from tokens.json.

Run after any change to tokens.json:

    python scripts/build_tokens.py

tests/test_build_tokens.py fails if either committed artifact is stale, so
the three can never silently drift apart.

Theme resolution follows the three real states a viewer can be in:
  * no data-theme stamp + light OS  -> the bare :root block
  * no data-theme stamp + dark OS   -> the prefers-color-scheme media block
  * an explicit choice              -> the [data-theme] blocks, which win

Each dark block redefines the WHOLE palette rather than a subset. A partial
override is the classic unreadable-page bug: one theme's text ends up on the
other theme's ground.
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_JSON = os.path.join(REPO_ROOT, "tokens.json")


def load_tokens(path=None):
    """Load tokens.json. Data only - this file holds no logic."""
    with io.open(path or TOKENS_JSON, encoding="utf-8") as handle:
        return json.load(handle)


def relative_luminance(hex_colour):
    """WCAG relative luminance for a #RRGGBB string."""
    if not isinstance(hex_colour, str):
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
    value = hex_colour.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
    try:
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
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

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_design_tokens.py -q`
Expected: **PASS**, 60 tests (parametrised).

If `test_text_contrast_meets_aa` or `test_adjacent_ramp_entries_survive_greyscale` fails, the value in `tokens.json` is wrong — fix the JSON, never the threshold.

- [ ] **Step 6: Commit**

```bash
git add tokens.json scripts/build_tokens.py tests/test_design_tokens.py
git commit -m "feat: make tokens.json the design system source of truth"
```

---

### Task 2: Generate both artifacts

**Files:**
- Modify: `scripts/build_tokens.py` (add `render_css`, `render_python`, `write_if_changed`, `main`)
- Regenerate: `static/css/tokens.css`
- Create: `tokens_generated.py`
- Rewrite: `tests/test_build_tokens.py`

**Interfaces:**
- Consumes: `load_tokens()` from Task 1.
- Produces: `render_css() -> str`, `render_python() -> str`, `write_if_changed(path: str, text: str) -> bool`. `tokens_generated` exposes module-level `LIGHT`, `DARK`, `CATEGORICAL_LIGHT`, `CATEGORICAL_DARK`, `TYPE_SCALE`, `WIDGET_TYPE`, `FONTS`, `SPACING` — Task 3 imports these.

- [ ] **Step 1: Write the failing test**

Replace the entire contents of `tests/test_build_tokens.py`:

```python
"""The generated artifacts must never drift from tokens.json."""
import io
import os

import pytest

from scripts import build_tokens as bt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_CSS = os.path.join(REPO_ROOT, "static", "css", "tokens.css")
TOKENS_PY = os.path.join(REPO_ROOT, "tokens_generated.py")

TOKENS = bt.load_tokens()


def _read(path):
    return io.open(path, encoding="utf-8").read()


def test_committed_tokens_css_matches_generator():
    assert _read(TOKENS_CSS) == bt.render_css(), (
        "static/css/tokens.css is stale. Run: python scripts/build_tokens.py"
    )


def test_committed_tokens_py_matches_generator():
    assert _read(TOKENS_PY) == bt.render_python(), (
        "tokens_generated.py is stale. Run: python scripts/build_tokens.py"
    )


@pytest.mark.parametrize("path", [TOKENS_CSS, TOKENS_PY])
def test_generated_files_are_marked_do_not_edit(path):
    assert "DO NOT EDIT" in _read(path)


def test_light_palette_is_defined_on_bare_root():
    css = bt.render_css()
    bare = css.split(":root {", 1)[1].split("}", 1)[0]
    for name, value in TOKENS["palette"]["light"].items():
        assert f"--{name.replace('_', '-')}: {value};" in bare


def test_dark_overrides_exist_for_both_system_and_explicit():
    css = bt.render_css()
    assert '@media (prefers-color-scheme: dark)' in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css
    assert ':root[data-theme="light"]' in css


@pytest.mark.parametrize("token", sorted(TOKENS["palette"]["dark"]))
def test_every_dark_token_is_overridden_by_the_explicit_stamp(token):
    css = bt.render_css()
    block = css.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
    value = TOKENS["palette"]["dark"][token]
    assert f"--{token.replace('_', '-')}: {value};" in block


def test_system_dark_block_carries_the_full_dark_palette():
    css = bt.render_css()
    block = css.split(':root:not([data-theme="light"]) {', 1)[1].split("}", 1)[0]
    for name, value in TOKENS["palette"]["dark"].items():
        assert f"--{name.replace('_', '-')}: {value};" in block, (
            f"partial override: {name} missing from the system-dark block"
        )


def test_categorical_ramps_are_emitted():
    css = bt.render_css()
    for i, colour in enumerate(TOKENS["categorical"]["light"], start=1):
        assert f"--cat-{i}: {colour};" in css
    for i, colour in enumerate(TOKENS["categorical"]["dark"], start=1):
        assert f"--cat-{i}: {colour};" in css


def test_radius_and_shadow_are_flat():
    css = bt.render_css()
    assert "--radius: 0;" in css
    assert "--shadow: none;" in css


def test_type_scale_is_emitted():
    css = bt.render_css()
    for role, spec in TOKENS["type_scale"].items():
        assert f"--fs-{role}: {spec['size']}px;" in css
        assert f"--lh-{role}: {spec['line_height']};" in css
        assert f"--fw-{role}: {spec['weight']};" in css


def test_font_families_are_emitted():
    css = bt.render_css()
    assert f"--font-ui: {TOKENS['fonts']['dashboard']['ui']};" in css
    assert f"--font-mono: {TOKENS['fonts']['dashboard']['mono']};" in css


def test_reduced_motion_flattens_the_transition():
    css = bt.render_css()
    assert "@media (prefers-reduced-motion: reduce)" in css
    tail = css.split("@media (prefers-reduced-motion: reduce)", 1)[1]
    assert "--transition: none;" in tail


def test_generated_python_exposes_the_expected_names():
    import tokens_generated as tg
    assert tg.DARK == TOKENS["palette"]["dark"]
    assert tg.LIGHT == TOKENS["palette"]["light"]
    assert tg.CATEGORICAL_DARK == TOKENS["categorical"]["dark"]
    assert tg.CATEGORICAL_LIGHT == TOKENS["categorical"]["light"]
    assert tg.WIDGET_TYPE == TOKENS["widget_type"]
    assert tg.FONTS == TOKENS["fonts"]
    assert tg.SPACING == TOKENS["spacing"]
    assert tg.TYPE_SCALE == TOKENS["type_scale"]


def test_write_if_changed_reports_no_change_when_current(tmp_path):
    target = tmp_path / "out.txt"
    assert bt.write_if_changed(str(target), "hello") is True
    assert bt.write_if_changed(str(target), "hello") is False
    assert bt.write_if_changed(str(target), "goodbye") is True
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_build_tokens.py -q`
Expected: **FAIL** — `render_python` does not exist and `tokens_generated.py` is missing.

- [ ] **Step 3: Add the renderers to `scripts/build_tokens.py`**

Append below the contrast helpers, replacing the old `_palette_block` / `_static_block` / `render_css` / `write_css` / `__main__` block entirely:

```python
CSS_HEADER = """/* GENERATED FILE - DO NOT EDIT BY HAND.
 * Source: tokens.json
 * Regenerate: python scripts/build_tokens.py
 * Guarded by: tests/test_build_tokens.py
 */
"""

PY_HEADER = '''"""GENERATED FILE - DO NOT EDIT BY HAND.

Source: tokens.json
Regenerate: python scripts/build_tokens.py
Guarded by: tests/test_build_tokens.py
"""
'''


def _css_name(token):
    return token.replace("_", "-")


def _palette_block(palette, categorical, indent="  "):
    lines = [f"{indent}--{_css_name(k)}: {v};" for k, v in palette.items()]
    lines += [f"{indent}--cat-{i}: {c};" for i, c in enumerate(categorical, start=1)]
    return "\
".join(lines)


def _static_block(tokens, indent="  "):
    """Values that do not change between themes: fonts, density, type scale."""
    lines = [
        f"{indent}--font-ui: {tokens['fonts']['dashboard']['ui']};",
        f"{indent}--font-mono: {tokens['fonts']['dashboard']['mono']};",
    ]
    for key, value in tokens["spacing"].items():
        lines.append(f"{indent}--{_css_name(key)}: {value};")
    for role, spec in tokens["type_scale"].items():
        lines.append(f"{indent}--fs-{role}: {spec['size']}px;")
        lines.append(f"{indent}--lh-{role}: {spec['line_height']};")
        lines.append(f"{indent}--fw-{role}: {spec['weight']};")
        lines.append(f"{indent}--tr-{role}: {spec['tracking']};")
    return "\
".join(lines)


def render_css(tokens=None):
    """Return the full tokens.css text."""
    tokens = tokens or load_tokens()
    light = _palette_block(tokens["palette"]["light"], tokens["categorical"]["light"])
    dark = _palette_block(tokens["palette"]["dark"], tokens["categorical"]["dark"])
    dark_indented = _palette_block(
        tokens["palette"]["dark"], tokens["categorical"]["dark"], indent="    "
    )
    static = _static_block(tokens)
    return (
        f"{CSS_HEADER}\
"
        "/* Light is the base state: it applies when the root carries no\
"
        " * data-theme stamp and the OS is not in dark mode. */\
"
        ":root {\
"
        f"{light}\
"
        f"{static}\
"
        "}\
"
        "\
"
        "/* System dark, unless the viewer explicitly chose light. */\
"
        "@media (prefers-color-scheme: dark) {\
"
        '  :root:not([data-theme="light"]) {\
'
        f"{dark_indented}\
"
        "  }\
"
        "}\
"
        "\
"
        "/* An explicit dark choice wins over a light OS. */\
"
        ':root[data-theme="dark"] {\
'
        f"{dark}\
"
        "}\
"
        "\
"
        "/* An explicit light choice wins over a dark OS. */\
"
        ':root[data-theme="light"] {\
'
        f"{light}\
"
        "}\
"
        "\
"
        "/* Honour a viewer who asked for less motion. */\
"
        "@media (prefers-reduced-motion: reduce) {\
"
        "  :root {\
"
        "    --transition: none;\
"
        "  }\
"
        "}\
"
    )


def render_python(tokens=None):
    """Return the full tokens_generated.py text."""
    tokens = tokens or load_tokens()
    parts = [PY_HEADER]
    for name, value in (
        ("LIGHT", tokens["palette"]["light"]),
        ("DARK", tokens["palette"]["dark"]),
        ("CATEGORICAL_LIGHT", tokens["categorical"]["light"]),
        ("CATEGORICAL_DARK", tokens["categorical"]["dark"]),
        ("TYPE_SCALE", tokens["type_scale"]),
        ("WIDGET_TYPE", tokens["widget_type"]),
        ("FONTS", tokens["fonts"]),
        ("SPACING", tokens["spacing"]),
    ):
        parts.append(f"{name} = {json.dumps(value, indent=4)}\
")
    return "\
".join(parts)


def write_if_changed(path, text):
    """Write text to path. Returns True if the file changed."""
    old = None
    if os.path.exists(path):
        old = io.open(path, encoding="utf-8").read()
    if old == text:
        return False
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="").write(text)
    return True


def main():
    tokens = load_tokens()
    targets = [
        (os.path.join(REPO_ROOT, "static", "css", "tokens.css"), render_css(tokens)),
        (os.path.join(REPO_ROOT, "tokens_generated.py"), render_python(tokens)),
    ]
    for path, text in targets:
        changed = write_if_changed(path, text)
        print(f"{'wrote' if changed else 'unchanged'}: {path}")


if __name__ == "__main__":
    main()
```

` inside the Python string literals — write real newline escapes, not double backslashes.

- [ ] **Step 4: Generate the artifacts**

Run: `python scripts/build_tokens.py`
Expected output — two `wrote:` lines:
```
wrote: .../static/css/tokens.css
wrote: .../tokens_generated.py
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/test_build_tokens.py -q`
Expected: **PASS**.

- [ ] **Step 6: Commit**

```bash
git add scripts/build_tokens.py static/css/tokens.css tokens_generated.py tests/test_build_tokens.py
git commit -m "feat: generate tokens.css and tokens_generated.py from tokens.json"
```

---

### Task 3: Point `config.py` at the generated module

**Files:**
- Modify: `config.py:4` and `config.py:120-140`
- Delete: `design_tokens.py`
- Modify: `tests/test_config.py:70` and `tests/test_config.py:454-490`

**Interfaces:**
- Consumes: `tokens_generated.DARK`, `.FONTS`, `.WIDGET_TYPE` from Task 2.
- Produces: `config.UI_CONFIG` with **unchanged** key names — `factdari.py` is not edited in this phase.

- [ ] **Step 1: Write the failing test**

First, add the pytest import — `tests/test_config.py` currently imports only `os` and `sys`, and the new class below uses `pytest.raises`. Change the import block at the top of the file to:

```python
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```

Then replace the class at line ~454 (`"""The widget must draw every colour and font from design_tokens."""`) with:

```python
class TestWidgetDrawsFromTokens:
    """The widget must draw every colour and font from the generated tokens."""

    # UI_CONFIG key -> tokens_generated.DARK key. The left side must not change:
    # factdari.py reads UI_CONFIG['ground'], ['ink'], ['rule'] and friends.
    COLOUR_MAP = {
        'ground': 'bg',
        'surface': 'surface',
        'surface_sunken': 'surface_sunken',
        'ink': 'text',
        'ink_muted': 'text_muted',
        'rule': 'border',
        'accent': 'accent',
        'success': 'success',
        'warning': 'warning',
        'danger': 'danger',
    }

    def test_every_widget_colour_comes_from_the_dark_palette(self):
        import config
        import tokens_generated as tg
        for ui_key, token_key in self.COLOUR_MAP.items():
            assert config.UI_CONFIG[ui_key] == tg.DARK[token_key], (
                f"UI_CONFIG['{ui_key}'] should be DARK['{token_key}']"
            )

    def test_widget_config_keys_are_unchanged(self):
        """factdari.py reads these names directly - renaming breaks the widget."""
        import config
        for ui_key in self.COLOUR_MAP:
            assert ui_key in config.UI_CONFIG

    def test_widget_fonts_come_from_tokens(self):
        import config
        import tokens_generated as tg
        assert config.UI_CONFIG['font_family'] == tg.FONTS['widget']['ui']
        assert config.UI_CONFIG['font_family_mono'] == tg.FONTS['widget']['mono']

    def test_widget_type_sizes_come_from_tokens(self):
        import config
        import tokens_generated as tg
        assert config.UI_CONFIG['title_font_size'] == tg.WIDGET_TYPE['title']
        assert config.UI_CONFIG['normal_font_size'] == tg.WIDGET_TYPE['normal']
        assert config.UI_CONFIG['small_font_size'] == tg.WIDGET_TYPE['small']
        assert config.UI_CONFIG['large_font_size'] == tg.WIDGET_TYPE['large']
        assert config.UI_CONFIG['stats_font_size'] == tg.WIDGET_TYPE['stats']

    def test_colour_env_overrides_still_work(self, monkeypatch):
        monkeypatch.setenv('FACTDARI_COLOR_ACCENT', '#ABCDEF')
        import importlib
        import config as config_module
        importlib.reload(config_module)
        assert config_module.UI_CONFIG['accent'] == '#ABCDEF'
        monkeypatch.delenv('FACTDARI_COLOR_ACCENT')
        importlib.reload(config_module)

    def test_design_tokens_module_is_gone(self):
        with pytest.raises(ImportError):
            import design_tokens  # noqa: F401
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/test_config.py::TestWidgetDrawsFromTokens -q`
Expected: **FAIL** — `UI_CONFIG['ground']` still equals the old `#0D1117`, and `design_tokens` still imports.

- [ ] **Step 3: Update `config.py`**

Change line 4:

```python
import tokens_generated
```

Replace the colour and font block (lines ~120–140):

```python
    # Colors - semantic roles from tokens_generated.DARK (the widget is dark-only).
    # The UI_CONFIG key names are deliberately stable: factdari.py reads
    # UI_CONFIG['ground'], ['ink'], ['rule'] and friends directly.
    # Env overrides are kept so a colour can be tuned without a code change.
    'ground': os.environ.get('FACTDARI_COLOR_GROUND', tokens_generated.DARK['bg']),
    'surface': os.environ.get('FACTDARI_COLOR_SURFACE', tokens_generated.DARK['surface']),
    'surface_sunken': os.environ.get('FACTDARI_COLOR_SURFACE_SUNKEN', tokens_generated.DARK['surface_sunken']),
    'ink': os.environ.get('FACTDARI_COLOR_INK', tokens_generated.DARK['text']),
    'ink_muted': os.environ.get('FACTDARI_COLOR_INK_MUTED', tokens_generated.DARK['text_muted']),
    'rule': os.environ.get('FACTDARI_COLOR_RULE', tokens_generated.DARK['border']),
    'accent': os.environ.get('FACTDARI_COLOR_ACCENT', tokens_generated.DARK['accent']),
    'success': os.environ.get('FACTDARI_COLOR_SUCCESS', tokens_generated.DARK['success']),
    'warning': os.environ.get('FACTDARI_COLOR_WARNING', tokens_generated.DARK['warning']),
    'danger': os.environ.get('FACTDARI_COLOR_DANGER', tokens_generated.DARK['danger']),

    # Fonts - tkinter can only use locally installed faces.
    'font_family': tokens_generated.FONTS['widget']['ui'],
    'font_family_mono': tokens_generated.FONTS['widget']['mono'],
    'title_font_size': tokens_generated.WIDGET_TYPE['title'],
    'normal_font_size': tokens_generated.WIDGET_TYPE['normal'],
    'small_font_size': tokens_generated.WIDGET_TYPE['small'],
    'large_font_size': tokens_generated.WIDGET_TYPE['large'],
    'stats_font_size': tokens_generated.WIDGET_TYPE['stats'],
```

- [ ] **Step 4: Delete the superseded module**

```bash
git rm design_tokens.py
```

- [ ] **Step 5: Run the full suite**

Run: `pytest -m "not integration" -q`
Expected: **PASS**.

Two failures are expected here and must be fixed before committing:
- `tests/test_config.py:70` — the `color_keys` list is fine as-is (it checks `UI_CONFIG` keys, which did not change). Confirm it still passes; do not edit unless it fails.
- Any test still importing `design_tokens` — re-point it at `scripts.build_tokens` (for the contrast helpers) or `tokens_generated` (for the values). Search with:

```bash
grep -rn "design_tokens" --include=*.py .
```

- [ ] **Step 6: Verify the widget actually launches**

Run: `python factdari.py`
Expected: the widget opens with the new dark palette — near-black `#0A0C10` ground, `#4C8DFF` blue accent. Close it. This catches any `UI_CONFIG` key that tests did not cover.

- [ ] **Step 7: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "refactor: read widget tokens from the generated module

design_tokens.py is superseded by tokens.json. UI_CONFIG key names are
unchanged so factdari.py needs no edit; only the source of the values moves."
```

---

## Phase 1 exit criteria

- [ ] `pytest -m "not integration" -q` passes
- [ ] `python scripts/build_tokens.py` prints two `unchanged:` lines on a clean tree
- [ ] `grep -rn "design_tokens" --include=*.py .` returns nothing
- [ ] `python factdari.py` launches with the new palette
- [ ] `python analytics_factdari.py` still serves — the dashboard will look **broken** at this point because `analytics.css` still references old token names. That is expected and is Phase 2's job.

**Deliberate breakage note:** Phase 1 changes token names, so `static/css/analytics.css` — which references `--ground`, `--ink`, `--rule` — stops resolving. Do not patch `analytics.css` here. Phase 2 replaces it entirely.

---

## Next phases

Each gets its own plan document, written when its predecessor lands:

2. **Shell** — `base.css`, `components.css`, AppShell, SidebarNav, PageHeader, theme toggle
3. **Today** — KPI strip, activity feed, `/api/today`
4. **Progress** — knowledge-over-time, category mastery, rhythm heatmap, achievements
5. **Explore** — facts table, sessions table, timing panel
6. **AI + widget** — cost view, usage log, widget restyle
