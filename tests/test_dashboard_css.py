"""Structural enforcement for the dashboard stylesheet.

The design direction is Swiss minimalism: flat surfaces, separation by 1px
rules, one accent. These tests encode that as something the suite checks
rather than something a reviewer has to remember.
"""
import io
import os
import re

import pytest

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
    assert literals == [], f"{len(literals)} literal rgb()/rgba() found; use a token"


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
        and not re.search(r"border-radius:\s*(0|var\(--radius\))\s*(!important)?\s*;", line)
    ]
    assert offenders == [], f"non-zero border-radius found: {offenders[:5]}"


def test_no_gradients():
    assert "gradient(" not in _strip_comments(_css()), "gradients are not Swiss"


def test_inter_is_gone():
    css = _strip_comments(_css())
    assert "Inter" not in css, "Inter was the old face; use var(--font-ui)"


def test_no_local_root_palette():
    """tokens.css owns the palette. A second :root block would shadow it."""
    css = _strip_comments(_css())
    assert not re.search(r":root\s*\{", css), (
        "analytics.css must not define its own :root palette"
    )


def test_no_stale_token_names():
    """The old token vocabulary must be fully migrated."""
    css = _strip_comments(_css())
    stale = [
        "--bg-secondary", "--bg-tertiary", "--card", "--text-secondary",
        "--muted", "--primary-light", "--primary-lighter", "--primary-gradient",
        "--border-light", "--radius-sm", "--radius-lg", "--radius-xl",
        "--shadow-xs", "--shadow-sm", "--shadow-md", "--shadow-lg",
        "--shadow-xl", "--shadow-glow", "--shadow-glow-success",
        "--success-gradient", "--danger-gradient", "--transition-spring",
    ]
    # match whole token names: --card must not hit --card-padding
    found = sorted(
        name for name in stale
        if re.search(re.escape(name) + r"(?![a-z0-9-])", css)
    )
    assert found == [], f"stale token names still referenced: {found}"


@pytest.mark.xfail(reason="analytics.css is rebuilt in Phase 2 of the UI rebuild; it still references the pre-rename token vocabulary", strict=False)
def test_every_referenced_token_is_defined():
    """Catch typos: a var(--foo) that tokens.css never defines resolves to nothing."""
    from scripts import build_tokens
    defined = set(re.findall(r"(--[a-z0-9-]+):", build_tokens.render_css()))
    # tokens analytics.css is allowed to define locally for its own components
    local = set(re.findall(r"(--[a-z0-9-]+)\s*:", _strip_comments(_css())))
    referenced = set(re.findall(r"var\((--[a-z0-9-]+)", _strip_comments(_css())))
    missing = sorted(referenced - defined - local)
    assert missing == [], f"var() references undefined tokens: {missing}"


def test_no_empty_rules():
    """Removing declarations can leave selectors with nothing in them."""
    css = _strip_comments(_css())
    empties = re.findall(r"([^{}]*)\{\s*\}", css)
    selectors = [e.strip().splitlines()[-1].strip() for e in empties if e.strip()]
    assert selectors == [], f"empty rules left behind: {selectors}"


def test_css_braces_balance():
    css = _strip_comments(_css())
    assert css.count("{") == css.count("}"), "unbalanced braces in analytics.css"
