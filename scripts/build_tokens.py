"""Generate static/css/tokens.css and tokens_generated.py from tokens.json.

Run after any change to tokens.json:

    python scripts/build_tokens.py

tests/test_build_tokens.py fails if either committed artifact is stale, so
the three can never silently drift apart.

Theme resolution follows the three real states a viewer can be in:
  * no data-theme stamp + light OS  -> the bare :root block
  * no data-theme stamp + dark OS   -> the prefers-color-scheme media block
  * an explicit choice              -> the [data-theme] blocks, which win

Each dark block redefines the WHOLE palette rather than a subset. A partial
override is the classic unreadable-page bug: one theme's text ends up on the
other theme's ground.
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json  # noqa: E402
import design_tokens as dt  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_JSON = os.path.join(REPO_ROOT, "tokens.json")


def load_tokens(path=None):
    """Load tokens.json. Data only - this file holds no logic."""
    with io.open(path or TOKENS_JSON, encoding="utf-8") as handle:
        return json.load(handle)


def relative_luminance(hex_colour):
    """WCAG relative luminance for a #RRGGBB string."""
    if not isinstance(hex_colour, str):
        raise ValueError(f"expected #RRGGBB, got {hex_colour!r}")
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


HEADER = """/* GENERATED FILE - DO NOT EDIT BY HAND.
 * Source: design_tokens.py
 * Regenerate: python scripts/build_tokens.py
 * Guarded by: tests/test_build_tokens.py
 */
"""


def _css_name(token):
    return token.replace("_", "-")


def _palette_block(palette, categorical, indent="  "):
    lines = [f"{indent}--{_css_name(k)}: {v};" for k, v in palette.items()]
    lines += [f"{indent}--cat-{i}: {c};" for i, c in enumerate(categorical, start=1)]
    return "\n".join(lines)


def _static_block(indent="  "):
    """Values that do not change between themes: fonts, density, type scale."""
    lines = [
        f"{indent}--font-ui: {dt.FONTS['dashboard']['ui']};",
        f"{indent}--font-mono: {dt.FONTS['dashboard']['mono']};",
    ]
    for key, value in dt.SPACING.items():
        lines.append(f"{indent}--{_css_name(key)}: {value};")
    for role, spec in dt.TYPE_SCALE.items():
        lines.append(f"{indent}--fs-{role}: {spec['size']}px;")
        lines.append(f"{indent}--lh-{role}: {spec['line_height']};")
        lines.append(f"{indent}--fw-{role}: {spec['weight']};")
        lines.append(f"{indent}--tr-{role}: {spec['tracking']};")
    return "\n".join(lines)


def render_css():
    """Return the full tokens.css text."""
    light = _palette_block(dt.LIGHT, dt.CATEGORICAL_LIGHT)
    dark = _palette_block(dt.DARK, dt.CATEGORICAL_DARK)
    dark_indented = _palette_block(dt.DARK, dt.CATEGORICAL_DARK, indent="    ")
    static = _static_block()
    return (
        f"{HEADER}\n"
        "/* Light is the base state: it applies when the root carries no\n"
        " * data-theme stamp and the OS is not in dark mode. */\n"
        ":root {\n"
        f"{light}\n"
        f"{static}\n"
        "}\n"
        "\n"
        "/* System dark, unless the viewer explicitly chose light. */\n"
        "@media (prefers-color-scheme: dark) {\n"
        '  :root:not([data-theme="light"]) {\n'
        f"{dark_indented}\n"
        "  }\n"
        "}\n"
        "\n"
        "/* An explicit dark choice wins over a light OS. */\n"
        ':root[data-theme="dark"] {\n'
        f"{dark}\n"
        "}\n"
        "\n"
        "/* An explicit light choice wins over a dark OS. */\n"
        ':root[data-theme="light"] {\n'
        f"{light}\n"
        "}\n"
        "\n"
        "/* Honour a viewer who asked for less motion. */\n"
        "@media (prefers-reduced-motion: reduce) {\n"
        "  :root {\n"
        "    --transition: none;\n"
        "  }\n"
        "}\n"
    )


def write_css(path):
    """Write tokens.css. Returns True if the file changed."""
    new = render_css()
    old = None
    if os.path.exists(path):
        old = io.open(path, encoding="utf-8").read()
    if old == new:
        return False
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="").write(new)
    return True


if __name__ == "__main__":
    target = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "static", "css", "tokens.css",
    )
    changed = write_css(target)
    print(f"{'wrote' if changed else 'unchanged'}: {target}")
