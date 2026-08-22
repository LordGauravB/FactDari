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
import json
import os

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


CSS_HEADER = """/* GENERATED FILE - DO NOT EDIT BY HAND.
 * Source: tokens.json
 * Regenerate: python scripts/build_tokens.py
 * Guarded by: tests/test_build_tokens.py
 */
"""

PY_HEADER = '''"""GENERATED FILE - DO NOT EDIT BY HAND.

Source: tokens.json
Regenerate: python scripts/build_tokens.py
Guarded by: tests/test_build_tokens.py
"""
'''


def _css_name(token):
    return token.replace("_", "-")


def _palette_block(palette, categorical, elevation=None, indent="  "):
    lines = [f"{indent}--{_css_name(k)}: {v};" for k, v in palette.items()]
    lines += [f"{indent}--cat-{i}: {c};" for i, c in enumerate(categorical, start=1)]
    if elevation:
        lines += [f"{indent}--{_css_name(k)}: {v};" for k, v in elevation.items()]
    return "\n".join(lines)


def _static_block(tokens, indent="  "):
    """Values that do not change between themes: fonts, density, type scale."""
    lines = [
        f"{indent}--font-ui: {tokens['fonts']['dashboard']['ui']};",
        f"{indent}--font-mono: {tokens['fonts']['dashboard']['mono']};",
    ]
    for key, value in tokens["spacing"].items():
        lines.append(f"{indent}--{_css_name(key)}: {value};")
    for role, spec in tokens["type_scale"].items():
        lines.append(f"{indent}--fs-{role}: {spec['size']}px;")
        lines.append(f"{indent}--lh-{role}: {spec['line_height']};")
        lines.append(f"{indent}--fw-{role}: {spec['weight']};")
        lines.append(f"{indent}--tr-{role}: {spec['tracking']};")
        if "transform" in spec:
            lines.append(f"{indent}--tt-{role}: {spec['transform']};")
    return "\n".join(lines)


def render_css(tokens=None):
    """Return the full tokens.css text."""
    tokens = tokens or load_tokens()
    light = _palette_block(
        tokens["palette"]["light"], tokens["categorical"]["light"],
        tokens["elevation"]["light"],
    )
    dark = _palette_block(
        tokens["palette"]["dark"], tokens["categorical"]["dark"],
        tokens["elevation"]["dark"],
    )
    dark_indented = _palette_block(
        tokens["palette"]["dark"], tokens["categorical"]["dark"],
        tokens["elevation"]["dark"], indent="    ",
    )
    static = _static_block(tokens)
    # color-scheme is a normal CSS declaration, not a custom property, so it
    # is emitted directly in each theme block rather than routed through
    # _palette_block. It must mirror the same four-state resolution as the
    # palette itself - color-scheme: light dark (both) would let the OS
    # override an explicit data-theme choice, which is exactly the bug this
    # fixes: a user picking Light on a dark-OS machine got dark native
    # scrollbars and <select> popups because color-scheme still said "dark
    # is fine too".
    return (
        f"{CSS_HEADER}\n"
        "/* Light is the base state: it applies when the root carries no\n"
        " * data-theme stamp and the OS is not in dark mode. */\n"
        ":root {\n"
        "  color-scheme: light;\n"
        f"{light}\n"
        f"{static}\n"
        "}\n"
        "\n"
        "/* System dark, unless the viewer explicitly chose light. */\n"
        "@media (prefers-color-scheme: dark) {\n"
        '  :root:not([data-theme="light"]) {\n'
        "    color-scheme: dark;\n"
        f"{dark_indented}\n"
        "  }\n"
        "}\n"
        "\n"
        "/* An explicit dark choice wins over a light OS. */\n"
        ':root[data-theme="dark"] {\n'
        "  color-scheme: dark;\n"
        f"{dark}\n"
        "}\n"
        "\n"
        "/* An explicit light choice wins over a dark OS. */\n"
        ':root[data-theme="light"] {\n'
        "  color-scheme: light;\n"
        f"{light}\n"
        "}\n"
        "\n"
        "/* Honour a viewer who asked for less motion. */\n"
        "@media (prefers-reduced-motion: reduce) {\n"
        "  :root {\n"
        "    --transition: none;\n"
        "    --transition-slow: none;\n"
        "    --stagger-step: 0ms;\n"
        "  }\n"
        "}\n"
    )


def render_python(tokens=None):
    """Return the full tokens_generated.py text."""
    tokens = tokens or load_tokens()
    parts = [PY_HEADER]
    for name, value in (
        ("LIGHT", tokens["palette"]["light"]),
        ("DARK", tokens["palette"]["dark"]),
        ("ELEVATION_LIGHT", tokens["elevation"]["light"]),
        ("ELEVATION_DARK", tokens["elevation"]["dark"]),
        ("CATEGORICAL_LIGHT", tokens["categorical"]["light"]),
        ("CATEGORICAL_DARK", tokens["categorical"]["dark"]),
        ("TYPE_SCALE", tokens["type_scale"]),
        ("WIDGET_TYPE", tokens["widget_type"]),
        ("FONTS", tokens["fonts"]),
        ("SPACING", tokens["spacing"]),
    ):
        parts.append(f"{name} = {json.dumps(value, indent=4)}\n")
    return "\n".join(parts)


def write_if_changed(path, text):
    """Write text to path. Returns True if the file changed."""
    old = None
    if os.path.exists(path):
        old = io.open(path, encoding="utf-8").read()
    if old == text:
        return False
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="").write(text)
    return True


def main():
    tokens = load_tokens()
    targets = [
        (os.path.join(REPO_ROOT, "static", "css", "tokens.css"), render_css(tokens)),
        (os.path.join(REPO_ROOT, "tokens_generated.py"), render_python(tokens)),
    ]
    for path, text in targets:
        changed = write_if_changed(path, text)
        print(f"{'wrote' if changed else 'unchanged'}: {path}")


if __name__ == "__main__":
    main()
