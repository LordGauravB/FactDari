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
