"""Enforcement tests for the FactDari design token system."""
import re

import pytest

from scripts import build_tokens as bt

TOKENS = bt.load_tokens()

TEXT_TOKENS = ("text", "text_secondary", "text_muted", "accent", "accent_2",
               "success", "warning", "danger")
# surface_raised is the top stop of --surface-gradient, so it is a real ground
# that text sits on - a card's heading is painted against it, not against
# surface. Omitting it is how a gradient card ships with sub-AA text at the top
# and passing tests at the bottom.
GROUND_TOKENS = ("bg", "surface", "surface_sunken", "surface_raised")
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
    """Soft Depth separates by elevation AND a hairline; the hairline still
    has to be visible where it is drawn - along the edge of a card, against
    that card's own surface."""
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


def test_radius_is_a_real_rounded_value():
    """Soft Depth is built on rounded cards; radius 0 would flatten it back
    to the previous direction without any other file changing."""
    for name, floor in (("radius", 8), ("radius_sm", 4)):
        value = TOKENS["spacing"][name]
        assert value.endswith("px"), f"{name} = {value!r} must be a px length"
        assert int(value[:-2]) >= floor, f"{name} = {value} is below {floor}px"
    assert TOKENS["spacing"]["radius_pill"] == "999px"


def test_shadow_tokens_are_not_flat():
    """A shadow token set to 'none' silently reverts the whole direction."""
    for theme in THEMES:
        for name in ("shadow_1", "shadow_2"):
            value = TOKENS["elevation"][theme][name]
            assert value.strip() not in ("", "none"), f"{theme}.{name} is flat"
            assert "px" in value, f"{theme}.{name} = {value!r} has no offsets"


def test_both_themes_define_identical_elevation_names():
    light = set(TOKENS["elevation"]["light"])
    dark = set(TOKENS["elevation"]["dark"])
    assert light == dark, f"asymmetric elevation tokens: {light ^ dark}"


def test_ground_gradient_stops_all_clear_aa_for_body_text():
    """Every hex inside a ground gradient is a real background once that
    gradient paints. Each stop must clear AA against the theme's body text,
    or the top of a card is readable and the bottom is not."""
    for theme in THEMES:
        text = TOKENS["palette"][theme]["text"]
        for name in ("bg_gradient", "surface_gradient"):
            for stop in re.findall(r"#[0-9A-Fa-f]{6}", TOKENS["elevation"][theme][name]):
                ratio = bt.contrast_ratio(text, stop)
                assert ratio >= 4.5, (
                    f"{theme}.{name} stop {stop} gives text only {ratio:.2f}:1"
                )


def test_accent_gradient_stops_are_readable_as_a_text_fill():
    """accent_gradient is painted INTO glyphs (background-clip: text) on the
    KPI numerals, so it is a foreground, not a ground: every stop has to read
    against the card surfaces the numerals sit on. A stop that only works at
    one end of the sweep makes half of a number vanish."""
    for theme in THEMES:
        palette = TOKENS["palette"][theme]
        stops = re.findall(r"#[0-9A-Fa-f]{6}",
                           TOKENS["elevation"][theme]["accent_gradient"])
        assert len(stops) >= 2, f"{theme}.accent_gradient needs at least two stops"
        for stop in stops:
            for ground in ("surface", "surface_raised"):
                ratio = bt.contrast_ratio(stop, palette[ground])
                assert ratio >= 4.5, (
                    f"{theme}: accent_gradient stop {stop} on {ground} "
                    f"is {ratio:.2f}:1"
                )


def test_motion_tokens_exist_and_are_neutralised_under_reduced_motion():
    """Entry motion is part of this direction, so it needs real tokens - and
    a reader who asked for less motion must get none of it."""
    for name in ("transition", "transition_slow", "ease_out", "stagger_step"):
        assert TOKENS["spacing"][name], f"{name} is missing"
    css = bt.render_css()
    block = css.split("@media (prefers-reduced-motion: reduce) {", 1)[1]
    for decl in ("--transition: none;", "--transition-slow: none;",
                 "--stagger-step: 0ms;"):
        assert decl in block, f"reduced-motion block does not neutralise {decl}"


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
