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
