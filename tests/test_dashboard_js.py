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


def test_theme_has_three_states_in_order():
    src = _strip_comments(_src("theme.js"))
    match = re.search(r"THEME_ORDER\s*=\s*\[([^\]]*)\]", src)
    assert match, "THEME_ORDER is not defined"
    states = re.findall(r"['\"](\w+)['\"]", match.group(1))
    assert states == ["system", "light", "dark"], f"unexpected order: {states}"


def test_theme_storage_is_guarded():
    """localStorage throws in private mode and in the artifact sandbox."""
    src = _src("theme.js")
    assert src.count("try") >= 2, "localStorage reads and writes must both be guarded"


def test_theme_follows_the_os_when_unset():
    assert "matchMedia" in _src("theme.js")


def test_charts_restyle_on_theme_change():
    assert "applyChartDefaults" in _src("charts.js")


def test_tooltips_are_token_driven_and_square():
    """Chart.js tooltip defaults are not theme-aware and are rounded by default."""
    src = _src("charts.js")
    for prop in ("backgroundColor", "titleColor", "bodyColor", "borderColor"):
        assert f"tooltip.{prop}" in src, f"tooltip.{prop} is not set from a token"
    assert "tooltip.cornerRadius = 0" in src


@pytest.mark.parametrize("banned", ["toLocaleDateString", "toLocaleString", "toLocaleTimeString"])
def test_no_locale_formatters(banned):
    """CLAUDE.md: these leak en-US month-first format into a UK-format UI.

    Comments are stripped first - naming the banned APIs in a comment is
    documentation, not a violation.
    """
    for name in MODULES:
        assert banned not in _strip_comments(_src(name)), f"{name} calls {banned}"


def test_uk_date_format_is_day_first():
    """DD-MM-YYYY, not MM-DD-YYYY or ISO."""
    src = _src("format.js")
    assert "getDate" in src and "getMonth" in src and "getFullYear" in src


def test_currency_keeps_sub_cent_precision():
    """Per-call AI costs are fractions of a cent; 2dp would render them all as 0.00."""
    assert "toFixed(4)" in _src("format.js")


def test_modules_are_es_modules():
    for name in MODULES:
        assert re.search(r"^\s*export\s", _src(name), flags=re.M), (
            f"{name} must export at least one binding"
        )
