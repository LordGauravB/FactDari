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
