"""Chart styling must resolve from the design tokens, not from literals.

The dashboard has 35 canvases. Before this, each carried its own
`isDarkMode ? '#xxx' : '#yyy'` pairs, so a palette change meant editing
around 200 sites and a theme toggle could not restyle anything live.
"""
import io
import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANALYTICS_JS = os.path.join(REPO_ROOT, "static", "js", "analytics.js")
TEMPLATE = os.path.join(REPO_ROOT, "templates", "analytics_factdari.html")


def _js():
    return io.open(ANALYTICS_JS, encoding="utf-8").read()


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


def test_no_hex_colour_literals():
    literals = re.findall(r"#[0-9a-fA-F]{6}\b", _strip_comments(_js()))
    assert literals == [], f"hex literals found: {sorted(set(literals))}"


def test_no_rgb_colour_literals():
    literals = re.findall(r"rgba?\(\s*\d", _strip_comments(_js()))
    assert literals == [], f"{len(literals)} rgb()/rgba() literals found"


def test_isdarkmode_is_gone():
    """Theme is read from the DOM stamp now, not a captured boolean."""
    assert "isDarkMode" not in _js()


def test_token_helper_exists():
    js = _js()
    assert "function token(name)" in js
    assert "getPropertyValue('--' + name)" in js


def test_chart_defaults_are_applied_from_tokens():
    js = _js()
    assert "function applyChartDefaults()" in js
    assert "applyChartDefaults();" in js
    for prop in ("Chart.defaults.color", "Chart.defaults.borderColor",
                 "Chart.defaults.plugins.tooltip.backgroundColor"):
        assert prop in js, f"{prop} not set from tokens"


def test_categorical_palette_is_capped_at_six():
    js = _js()
    assert "const CATEGORICAL_CAP = 6;" in js
    assert "function categoricalPalette(count)" in js
    assert "console.warn" in js, "exceeding the cap must be reported, not silent"


def test_theme_toggle_has_three_states():
    js = _js()
    assert "const THEME_ORDER = ['system', 'light', 'dark'];" in js
    assert "removeAttribute('data-theme')" in js, "'system' must clear the stamp"
    assert "setAttribute('data-theme', theme)" in js


def test_theme_storage_is_guarded():
    """localStorage throws in private mode; the page must still render."""
    js = _js()
    assert js.count("try {") >= 2
    assert "return 'system';" in js


def test_charts_restyle_on_theme_change():
    js = _js()
    assert "factdari:themechange" in js
    assert "function restyleAllCharts()" in js
    assert "document.addEventListener('factdari:themechange', restyleAllCharts);" in js


def test_toggle_button_is_in_the_template():
    html = io.open(TEMPLATE, encoding="utf-8").read()
    assert 'id="theme-toggle"' in html
    assert "data-theme-label" in html
    assert 'aria-label="Switch colour theme"' in html


def test_no_nonzero_chart_bar_radius():
    """Swiss is flat, including chart geometry."""
    offenders = re.findall(r"borderRadius:\s*([1-9]\d*)", _js())
    assert offenders == [], f"non-zero borderRadius: {offenders}"
