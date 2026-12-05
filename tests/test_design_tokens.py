"""Enforcement tests for the desktop widget's design tokens."""
import pytest

from scripts import build_tokens as bt

TOKENS = bt.load_tokens()
DARK = TOKENS["palette"]["dark"]

# Colours the widget paints as text, and the grounds it paints them on.
TEXT_TOKENS = ("text", "text_muted", "accent", "success", "warning", "danger")
GROUND_TOKENS = ("bg", "surface", "surface_sunken")


@pytest.mark.parametrize("text", TEXT_TOKENS)
@pytest.mark.parametrize("ground", GROUND_TOKENS)
def test_text_contrast_meets_aa(text, ground):
    ratio = bt.contrast_ratio(DARK[text], DARK[ground])
    assert ratio >= 4.5, (
        f"{text} ({DARK[text]}) on {ground} ({DARK[ground]}) "
        f"is {ratio:.2f}:1, below the 4.5:1 AA floor"
    )


def test_accent_ink_readable_on_accent():
    """accent_ink is the foreground on filled controls (UI_CONFIG['on_fill'])."""
    ratio = bt.contrast_ratio(DARK["accent_ink"], DARK["accent"])
    assert ratio >= 4.5, f"accent_ink on accent is {ratio:.2f}:1"


def test_hairline_is_visible_against_the_surface():
    """The widget draws its 1px rules in `border`; a rule has to be visible
    against the surface it separates."""
    ratio = bt.contrast_ratio(DARK["border"], DARK["surface"])
    assert ratio >= 1.4, (
        f"border ({DARK['border']}) on surface is {ratio:.2f}:1 "
        f"- too faint to separate anything"
    )


def test_every_palette_value_is_six_digit_hex():
    for name, value in DARK.items():
        assert len(value) == 7 and value.startswith("#"), f"dark.{name} = {value!r}"
        int(value[1:], 16)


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
