"""Enforcement tests for the desktop widget's design tokens."""
from pathlib import Path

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


# --- The analytics web page (tokens.json "web", light only) ---------------

WEB = TOKENS["web"]["palette"]
WEB_RAMPS = TOKENS["web"]["ramps"]
WEB_TEXT = ("text", "text_muted", "danger")
WEB_GROUNDS = ("bg", "surface", "surface_sunken")


@pytest.mark.parametrize("text", WEB_TEXT)
@pytest.mark.parametrize("ground", WEB_GROUNDS)
def test_web_text_contrast_meets_aa(text, ground):
    ratio = bt.contrast_ratio(WEB[text], WEB[ground])
    assert ratio >= 4.5, (
        f"web {text} ({WEB[text]}) on {ground} ({WEB[ground]}) is {ratio:.2f}:1"
    )


@pytest.mark.parametrize("text, ground", [
    ("bar_text", "bar"),
    ("bar_text_muted", "bar"),
    ("text", "next"),
    ("text", "next_soft"),
    ("text", "ai_soft"),
    ("text", "ai_mid"),
    ("text", "activity_soft"),
    ("text", "activity_mid"),
    ("danger", "danger_soft"),
    ("text_on_fill", "mark"),
    ("text_on_fill", "ai"),
])
def test_web_text_on_fills_meets_aa(text, ground):
    ratio = bt.contrast_ratio(WEB[text], WEB[ground])
    assert ratio >= 4.5, f"web {text} on {ground} is {ratio:.2f}:1"


@pytest.mark.parametrize("ramp", ["known", "heat"])
def test_web_ramps_darken_step_by_step(ramp):
    """Sequential ramps read light to dark; a step out of order misstates
    the value it encodes."""
    lum = [bt.relative_luminance(c) for c in WEB_RAMPS[ramp]]
    assert lum == sorted(lum, reverse=True), f"{ramp} is not monotone: {lum}"


@pytest.mark.parametrize("mark", ["mark", "known", "ai", "gap", "activity"])
def test_web_graphical_marks_clear_3_to_1(mark):
    """WCAG 1.4.11: marks that carry meaning need 3:1 against the chart
    surface."""
    ratio = bt.contrast_ratio(WEB[mark], WEB["surface"])
    assert ratio >= 3.0, f"web {mark} ({WEB[mark]}) on surface is {ratio:.2f}:1"


def test_heat_ramp_top_step_stands_out_on_the_sheet():
    """The busiest hour is the cell a reader looks for first; it must read
    as a mark against the white sheet, not as a tint."""
    top = WEB_RAMPS["heat"][-1]
    assert bt.contrast_ratio(top, WEB["surface"]) >= 3.0


@pytest.mark.parametrize("ring, ground", [("focus", "bg"), ("focus", "surface"), ("focus_on_bar", "bar")])
def test_web_focus_ring_is_visible(ring, ground):
    ratio = bt.contrast_ratio(WEB[ring], WEB[ground])
    assert ratio >= 3.0, f"web {ring} on {ground} is {ratio:.2f}:1"


def test_every_web_colour_is_six_digit_hex():
    values = list(WEB.items()) + [
        (f"{name}[{i}]", v) for name, steps in WEB_RAMPS.items() for i, v in enumerate(steps)
    ]
    for name, value in values:
        assert len(value) == 7 and value.startswith("#"), f"web.{name} = {value!r}"
        int(value[1:], 16)


# --- Category poster colours (tokens.json "web.categories") ----------------

WEB_CATEGORIES = TOKENS["web"]["categories"]


@pytest.mark.parametrize("n", range(1, len(WEB_CATEGORIES) + 1))
@pytest.mark.parametrize("shade", ["soft", "mid"])
def test_category_tiles_keep_navy_text_readable(n, shade):
    """A tile prints its symbol, name and figures in navy across both its
    ground (soft) and its 'filled to the share you know' level (mid)."""
    fill = WEB_CATEGORIES[n - 1][shade]
    ratio = bt.contrast_ratio(WEB["text"], fill)
    assert ratio >= 4.5, f"category {n} {shade} ({fill}): navy text is {ratio:.2f}:1"


@pytest.mark.parametrize("n", range(1, len(WEB_CATEGORIES) + 1))
def test_category_strong_shades_clear_3_to_1(n):
    """Known wall cells and seen-cell outlines sit on the white sheet (1.4.11)."""
    strong = WEB_CATEGORIES[n - 1]["strong"]
    ratio = bt.contrast_ratio(strong, WEB["surface"])
    assert ratio >= 3.0, f"category {n} strong ({strong}) on surface is {ratio:.2f}:1"


def test_category_colours_are_six_digit_hex_and_distinct():
    seen = set()
    for n, colours in enumerate(WEB_CATEGORIES, start=1):
        assert set(colours) == {"soft", "mid", "strong"}, f"category {n}: {sorted(colours)}"
        for shade, value in colours.items():
            assert len(value) == 7 and value.startswith("#"), f"category {n} {shade} = {value!r}"
            int(value[1:], 16)
        assert colours["strong"] not in seen, f"category {n} repeats {colours['strong']}"
        seen.add(colours["strong"])


def test_page_script_wraps_category_ids_to_the_palette_length():
    """static/js/lib/collection.js maps a category id to data-hue; it must
    wrap at the number of colours tokens.json actually defines."""
    import re
    src = (Path(__file__).resolve().parent.parent / "static" / "js" / "lib" / "collection.js").read_text(encoding="utf-8")
    match = re.search(r"export const CATEGORY_HUES = (\d+);", src)
    assert match, "collection.js must export CATEGORY_HUES"
    assert int(match.group(1)) == len(WEB_CATEGORIES)


def test_sticker_gold_is_readable_and_its_edge_visible():
    """An earned sticker prints its target in navy on gold, and its rim
    separates it from the white sheet."""
    assert bt.contrast_ratio(WEB["text"], WEB["sticker"]) >= 4.5
    assert bt.contrast_ratio(WEB["sticker_edge"], WEB["surface"]) >= 3.0
