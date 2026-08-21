"""Single source of truth for the FactDari design system.

Consumed by:
  * config.py               -> widget colours and fonts (DARK set)
  * scripts/build_tokens.py -> generates static/css/tokens.css
  * static/js/analytics.js  -> reads the generated custom properties at runtime

Standard library only. Do not add dependencies here.

Design direction is Swiss minimalism tuned with data-dense density, chosen
because it is the only direction reproducible on BOTH surfaces: tkinter cannot
render backdrop blur, layered shadows or arbitrary corner radii, so the
directions that depend on those would leave the widget looking like a
different application from the dashboard.

Palette rationale:
  * Separation is by 1px rules, so there is no shadow scale and radius is 0.
  * The dark theme preserves the existing brand colours exactly:
    success #34D399 was brand_fact_color, accent #38BDF8 was brand_dari_color.
  * Light mode deepens both, because the originals measure 1.92:1 and 2.14:1
    on white and fail AA.
  * Near-black is #111318 rather than #000000 - a slight blue bias toward the
    accent, so the neutral reads as chosen rather than inherited.
  * Blue is the accent and green stays semantic. Green already means
    "correct / streak-positive" in the dashboard, and a colour cannot be both
    the brand accent and a status signal without the two collapsing.

Every value here is verified by tests/test_design_tokens.py. Change a colour
and the contrast test tells you immediately whether it still passes.
"""

# --- palette -----------------------------------------------------------------

LIGHT = {
    "ground": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_sunken": "#F5F6F8",
    "ink": "#111318",
    "ink_2": "#4A5260",
    "ink_muted": "#626B7A",
    "rule": "#D9DDE4",
    "rule_strong": "#111318",
    "accent": "#1D4ED8",
    "accent_ink": "#FFFFFF",
    "accent_quiet": "#E8EDFB",
    "success": "#0F7B4F",
    "warning": "#9A6400",
    "danger": "#B4271F",
    # Achievement ranks. Recognisable metallics cannot survive on white -
    # #FFD700 measures 1.40:1 - so light mode uses deepened counterparts.
    "medal_gold": "#8A6D00",
    "medal_silver": "#5F656E",
    "medal_bronze": "#A05A22",
}

DARK = {
    "ground": "#0D1117",
    "surface": "#151B24",
    "surface_sunken": "#10161E",
    "ink": "#E9EDF4",
    "ink_2": "#B3BDCD",
    "ink_muted": "#7F8B9D",
    "rule": "#28313F",
    "rule_strong": "#E9EDF4",
    "accent": "#38BDF8",
    "accent_ink": "#06212E",
    "accent_quiet": "#10243A",
    "success": "#34D399",
    "warning": "#E0A83C",
    "danger": "#FF8B81",
    # Dark mode can afford the true metallics.
    "medal_gold": "#FFD700",
    "medal_silver": "#C0C0C0",
    "medal_bronze": "#CD7F32",
}

# Categorical chart ramps. Capped at six: a chart needing more series switches
# to a sorted bar chart with direct labels rather than extending the ramp.
# Adjacent entries sit within ~1.05:1 of each other in luminance, which is
# exactly why colour must never carry meaning alone - labels do that work.
CATEGORICAL_LIGHT = ["#1D4ED8", "#0F7B4F", "#9A6400", "#B4271F", "#5B4B8A", "#1F6F7A"]
CATEGORICAL_DARK = ["#38BDF8", "#34D399", "#E0A83C", "#FF8B81", "#B39DFF", "#5FD4C4"]

# --- type --------------------------------------------------------------------

# Steps: 10 11 12 14 16 20 28 40
TYPE_SCALE = {
    "display": {"size": 40, "line_height": 1.0, "weight": 700, "tracking": "-0.03em"},
    "h1": {"size": 28, "line_height": 1.1, "weight": 700, "tracking": "-0.02em"},
    "h2": {"size": 20, "line_height": 1.2, "weight": 600, "tracking": "-0.01em"},
    "body": {"size": 16, "line_height": 1.55, "weight": 400, "tracking": "0"},
    "dense": {"size": 14, "line_height": 1.45, "weight": 400, "tracking": "0"},
    "small": {"size": 12, "line_height": 1.4, "weight": 400, "tracking": "0"},
    "label": {"size": 11, "line_height": 1.2, "weight": 600, "tracking": "0.14em",
              "transform": "uppercase"},
    "micro": {"size": 10, "line_height": 1.2, "weight": 500, "tracking": "0.16em",
              "transform": "uppercase"},
}

# The widget's five font roles, stated explicitly. These are deliberately NOT
# derived from TYPE_SCALE by arithmetic: tkinter renders at fixed point sizes
# in a 540x380 window, so the sizes are chosen for that context rather than
# computed from a web scale that happens to sit nearby.
WIDGET_TYPE = {
    "title": 14,
    "normal": 10,
    "small": 8,
    "large": 16,
    "stats": 9,
}

FONTS = {
    "dashboard": {
        "ui": '"Archivo", "Segoe UI", Arial, sans-serif',
        "mono": '"IBM Plex Mono", Consolas, "Courier New", monospace',
    },
    # tkinter can only use locally installed faces, so the widget uses the
    # Windows-native counterparts. Segoe UI beats Arial at 8-16px on Windows;
    # Arial is the closer Helvetica analogue and serves as the fallback.
    "widget": {
        "ui": "Segoe UI",
        "ui_fallback": "Arial",
        "mono": "Consolas",
    },
}

# --- spacing and density -----------------------------------------------------

SPACING = {
    "grid_gap": "8px",
    "card_padding": "12px",
    "card_padding_comfortable": "20px",
    "row_height": "36px",
    "header_height": "56px",
    "radius": "0",
    "shadow": "none",
    # Swiss calls for subtle hover in the 200-250ms band. One duration for
    # everything is the anti-pattern, but this UI has one kind of state change.
    "transition": "200ms ease",
}

# --- contrast maths (WCAG 2.1) ----------------------------------------------


def relative_luminance(hex_colour):
    """WCAG relative luminance for a #RRGGBB string."""
    value = hex_colour.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
    try:
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ]
    r, g, b = linear
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(hex_a, hex_b):
    """WCAG contrast ratio between two #RRGGBB strings. Range 1.0 to 21.0."""
    lighter, darker = sorted(
        (relative_luminance(hex_a), relative_luminance(hex_b)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)
