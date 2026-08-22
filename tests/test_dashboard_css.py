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
def test_shadows_come_only_from_tokens(name):
    """Soft Depth uses elevation, but a shadow written inline here would be
    the same colour in both themes - and a light-mode drop shadow over a
    near-black card is a grey smudge."""
    src = _strip_comments(_src(name))
    bad = [m.strip() for m in re.findall(r"box-shadow\s*:\s*([^;}]+)", src)
           if m.strip() != "none" and not re.fullmatch(r"var\(--shadow-[a-z0-9-]+\)", m.strip())]
    assert bad == [], f"{name} declares a hand-written shadow: {bad}"


# Derived from tokens.json rather than hardcoded, so adding a radius token
# does not silently widen what this test permits without anyone noticing.
RADIUS_TOKENS = tuple(
    f"var(--{name.replace('_', '-')})"
    for name in bt.load_tokens()["spacing"]
    if name == "radius" or name.startswith("radius_")
)


@pytest.mark.parametrize("name", SHEETS)
def test_radius_comes_only_from_tokens(name):
    """Three radii, defined once. A hand-written 12px here is how a card and
    the panel inside it end up rounded by different amounts."""
    src = _strip_comments(_src(name))
    bad = []
    for decl in re.findall(r"border-radius\s*:\s*([^;}]+)", src):
        parts = decl.strip().split()
        if any(p != "0" and p not in RADIUS_TOKENS for p in parts):
            bad.append(decl.strip())
    assert bad == [], f"{name} declares a hand-written radius: {bad}"


@pytest.mark.parametrize("name", SHEETS)
def test_gradients_come_only_from_tokens(name):
    """A literal gradient here would hardcode two colours outside tokens.json
    and stay the same in both themes."""
    src = _strip_comments(_src(name))
    found = re.findall(r"(?:linear|radial|conic)-gradient\s*\(", src)
    assert found == [], f"{name} writes a literal gradient: {found}"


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


def test_tokens_css_sets_colour_scheme():
    """Without this the browser paints native controls in the wrong theme.

    color-scheme moved from base.css into the generated tokens.css so it
    tracks the same three-state theme resolution as the palette instead of
    duplicating that logic (and drifting from it) in a second file.

    A bare `"color-scheme" in src` substring check is trivially satisfied by
    the unrelated `@media (prefers-color-scheme: dark)` media feature, which
    ships regardless of whether the actual declarations are present - so
    this checks for the declaration form (with its semicolon, which
    `prefers-color-scheme: dark)` never has).
    """
    tokens_css = _src("tokens.css")
    assert "color-scheme: light;" in tokens_css
    assert "color-scheme: dark;" in tokens_css
    assert "color-scheme" not in _src("base.css"), (
        "color-scheme must have exactly one source of truth: tokens.css"
    )


def test_numerals_are_tabular():
    """Spec 3.5: digits must not jitter on refresh and columns must align."""
    joined = _src("base.css") + _src("components.css")
    assert "tabular-nums" in joined


REQUIRED_CLASSES = (
    "app-shell", "sidebar", "sidebar-nav", "nav-item", "view",
    "page-header", "range-selector", "kpi-strip", "kpi",
    "panel", "panel-head", "panel-body",
    "data-table", "badge", "empty-state", "icon", "table-scroll",
    "app-actions", "action-btn", "feed", "feed-item", "chart-frame",
    "heatmap", "heat-cell", "table-controls", "pagination",
)


@pytest.mark.parametrize("cls", REQUIRED_CLASSES)
def test_component_class_is_defined(cls):
    assert re.search(r"\." + re.escape(cls) + r"[\s,{:.>]", _src("components.css")), (
        f".{cls} is not defined in components.css"
    )


def test_heatmap_does_not_inherit_the_global_full_width_table_rule():
    """base.css sets table { width: 100% }. A fixed-cell grid must opt out,
    or its cells are pushed to the right of an over-wide table."""
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.heatmap\s*\{([^}]*)\}", src)
    assert block, ".heatmap is not defined"
    assert re.search(r"width\s*:\s*auto", block.group(1)), (
        ".heatmap must set width:auto to override the global table rule"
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


def test_sortable_headers_meet_the_touch_target_minimum():
    """A sortable th is an interactive control, not decoration (spec 4.5)."""
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.data-table th\[aria-sort\]\s*\{([^}]*)\}", src)
    assert block, ".data-table th[aria-sort] rule not found"
    assert re.search(r"height\s*:\s*44px", block.group(1)), (
        "sortable headers must be at least 44px tall"
    )


def test_table_scroll_region_is_bounded_so_sticky_headers_work():
    """position: sticky needs a scrolling ancestor with a bounded height.

    Without this the sticky rule on <th> is inert - the page scrolls, not
    the container, and the header disappears with it.
    """
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.table-scroll[^{]*\{([^}]*)\}", src)
    assert block, ".table-scroll is not defined"
    body = block.group(1)
    assert "max-height" in body, ".table-scroll must bound its height"
    assert re.search(r"overflow\s*:\s*auto", body), ".table-scroll must scroll"


def test_table_scroll_region_uses_max_height_not_height():
    """A hard height clips rows; max-height lets them scroll."""
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.table-scroll[^{]*\{([^}]*)\}", src)
    assert block, ".table-scroll is not defined"
    assert not re.search(r"(?<!-)\bheight\s*:", block.group(1)), (
        ".table-scroll must use max-height, never a fixed height"
    )


def test_chart_frame_bounds_its_height():
    """Spec 9.2: responsive + maintainAspectRatio:false inside an auto-height
    parent is a resize feedback loop. The frame must bound it.

    `"height" in block` is satisfied by `min-height: 120px` alone, which sets
    a floor but no ceiling - it does not actually stop the growth loop.
    Require a real `height` declaration, distinct from min-height/max-height.
    The load-bearing bound is the per-instance inline height chart-frame.js
    emits (see test_chart_frame_emits_an_explicit_inline_height in
    test_dashboard_js.py); this CSS declaration is the fallback for the
    instant before/if that inline style is not applied.
    """
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.chart-frame[^{]*\{([^}]*)\}", src)
    assert block, ".chart-frame is not defined"
    body = block.group(1)
    assert re.search(r"(?<!min-)(?<!max-)\bheight\s*:", body), (
        ".chart-frame must set a real height, not only min-height/max-height"
    )


def test_old_stylesheet_is_gone():
    assert not os.path.exists(os.path.join(CSS_DIR, "analytics.css")), (
        "analytics.css is superseded by base.css + components.css"
    )


def test_feed_event_types_are_not_colour_alone():
    """Spec 4.5: every feed row carries a text/icon type, not just a hue."""
    src = _strip_comments(_src("components.css"))
    assert ".feed-type" in src, "feed rows need a visible type label"


def test_brand_is_not_display_none_on_narrow_screens():
    """display:none removes the document's only <h1> from the a11y tree."""
    src = _strip_comments(_src("components.css"))
    media = src[src.index("@media (max-width: 900px)"):]
    brand = re.search(r"\.sidebar-brand[^{]*\{([^}]*)\}", media)
    assert brand, ".sidebar-brand has no narrow-screen rule"
    assert "display: none" not in brand.group(1), (
        "use .visually-hidden technique, not display:none, so the h1 survives"
    )
