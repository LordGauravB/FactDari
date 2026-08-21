"""Enforcement tests for the FactDari design token system."""
import pytest

import design_tokens as dt


# --- pairs that must clear WCAG AA for text (4.5:1) ---
TEXT_TOKENS = ("ink", "ink_2", "ink_muted", "accent", "success", "warning", "danger",
               "medal_gold", "medal_silver", "medal_bronze")
GROUND_TOKENS = ("ground", "surface", "surface_sunken")


@pytest.mark.parametrize("theme_name", ["LIGHT", "DARK"])
@pytest.mark.parametrize("text", TEXT_TOKENS)
@pytest.mark.parametrize("ground", GROUND_TOKENS)
def test_text_contrast_meets_aa(theme_name, text, ground):
    theme = getattr(dt, theme_name)
    ratio = dt.contrast_ratio(theme[text], theme[ground])
    assert ratio >= 4.5, (
        f"{theme_name}: {text} ({theme[text]}) on {ground} ({theme[ground]}) "
        f"is {ratio:.2f}:1, below the 4.5:1 AA floor"
    )


@pytest.mark.parametrize("theme_name", ["LIGHT", "DARK"])
def test_accent_ink_readable_on_accent(theme_name):
    theme = getattr(dt, theme_name)
    ratio = dt.contrast_ratio(theme["accent_ink"], theme["accent"])
    assert ratio >= 4.5, f"{theme_name}: accent_ink on accent is {ratio:.2f}:1"


@pytest.mark.parametrize(
    "ramp_name,ground_theme",
    [("CATEGORICAL_LIGHT", "LIGHT"), ("CATEGORICAL_DARK", "DARK")],
)
def test_categorical_ramp_meets_non_text_contrast(ramp_name, ground_theme):
    """Chart fills are graphical objects: WCAG 1.4.11 requires 3:1, not 4.5:1."""
    ramp = getattr(dt, ramp_name)
    ground = getattr(dt, ground_theme)["ground"]
    for colour in ramp:
        ratio = dt.contrast_ratio(colour, ground)
        assert ratio >= 3.0, f"{ramp_name}: {colour} on {ground} is {ratio:.2f}:1"


@pytest.mark.parametrize("ramp_name", ["CATEGORICAL_LIGHT", "CATEGORICAL_DARK"])
def test_categorical_ramp_is_capped_at_six(ramp_name):
    """Beyond six series a chart must switch to sorted bars with direct labels."""
    assert len(getattr(dt, ramp_name)) == 6


def test_both_themes_define_identical_token_names():
    assert set(dt.LIGHT) == set(dt.DARK)


def test_brand_colours_survive_in_dark_theme():
    """The widget wordmark keeps its existing appearance."""
    assert dt.DARK["success"] == "#34D399"
    assert dt.DARK["accent"] == "#38BDF8"


def test_contrast_ratio_is_symmetric_and_bounded():
    assert dt.contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0, abs=0.01)
    assert dt.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)
    assert dt.contrast_ratio("#123456", "#123456") == pytest.approx(1.0, abs=0.001)


def test_relative_luminance_rejects_malformed_input():
    with pytest.raises(ValueError):
        dt.relative_luminance("#FFF")
    with pytest.raises(ValueError):
        dt.relative_luminance("not-a-colour")


def test_widget_type_sizes_are_explicit_and_sane():
    """The widget's five font roles carry stated sizes, not derived arithmetic."""
    assert set(dt.WIDGET_TYPE) == {"title", "normal", "small", "large", "stats"}
    for role, size in dt.WIDGET_TYPE.items():
        assert isinstance(size, int), f"{role} size must be an int"
        assert 8 <= size <= 24, f"{role} size {size} is outside the sane range"


def test_every_palette_value_is_six_digit_hex():
    import re
    for theme_name in ("LIGHT", "DARK"):
        for token, value in getattr(dt, theme_name).items():
            assert re.fullmatch(r"#[0-9A-F]{6}", value), (
                f"{theme_name}[{token}] = {value!r} is not uppercase #RRGGBB"
            )
