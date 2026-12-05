"""Generate tokens_generated.py and static/css/tokens.css from tokens.json.

Run after any change to tokens.json:

    python scripts/build_tokens.py

tests/test_build_tokens.py fails if either committed artifact is stale, so
they can never silently drift apart. config.py reads tokens_generated.py to
colour and size the desktop widget; the analytics web page links
static/css/tokens.css, built from the `web` section.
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


PY_HEADER = '''"""GENERATED FILE - DO NOT EDIT BY HAND.

Source: tokens.json
Regenerate: python scripts/build_tokens.py
Guarded by: tests/test_build_tokens.py
"""
'''


def render_python(tokens=None):
    """Return the full tokens_generated.py text."""
    tokens = tokens or load_tokens()
    parts = [PY_HEADER]
    for name, value in (
        ("DARK", tokens["palette"]["dark"]),
        ("WIDGET_TYPE", tokens["widget_type"]),
        ("FONTS", tokens["fonts"]),
    ):
        parts.append(f"{name} = {json.dumps(value, indent=4)}\n")
    return "\n".join(parts)


CSS_HEADER = """/* GENERATED FILE - DO NOT EDIT BY HAND.
   Source: tokens.json (the "web" section)
   Regenerate: python scripts/build_tokens.py
   Guarded by: tests/test_build_tokens.py */
"""

CSS_PATH = os.path.join(REPO_ROOT, "static", "css", "tokens.css")


def _css_name(token):
    return token.replace("_", "-")


def _font_stack(fonts):
    def quote(name):
        return name if name in ("system-ui", "sans-serif", "serif") else f'"{name}"'
    return ", ".join(quote(n) for n in [fonts["ui"], *fonts["fallback"]])


def render_css(tokens=None):
    """Return the full static/css/tokens.css text for the web page."""
    web = (tokens or load_tokens())["web"]
    lines = [CSS_HEADER, ":root {", "  color-scheme: light;"]
    for key, value in web["palette"].items():
        lines.append(f"  --{_css_name(key)}: {value};")
    for ramp, steps in web["ramps"].items():
        for index, value in enumerate(steps, start=1):
            lines.append(f"  --{_css_name(ramp)}-{index}: {value};")
    categories = web.get("categories", [])
    for n, colours in enumerate(categories, start=1):
        lines.append(f"  --cat-{n}-soft: {colours['soft']};")
        lines.append(f"  --cat-{n}-mid: {colours['mid']};")
        lines.append(f"  --cat-{n}: {colours['strong']};")
    lines.append(f"  --font-ui: {_font_stack(web['fonts'])};")
    lines.append("}")
    # A category's marks carry data-hue="n" (its id, wrapped to the palette's
    # length) and read --hue-soft, --hue-mid and --hue from here.
    for n in range(1, len(categories) + 1):
        lines.append("")
        lines.append(f'[data-hue="{n}"] {{')
        lines.append(f"  --hue-soft: var(--cat-{n}-soft);")
        lines.append(f"  --hue-mid: var(--cat-{n}-mid);")
        lines.append(f"  --hue: var(--cat-{n});")
        lines.append("}")
    return "\n".join(lines) + "\n"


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
    for path, text in (
        (os.path.join(REPO_ROOT, "tokens_generated.py"), render_python()),
        (CSS_PATH, render_css()),
    ):
        changed = write_if_changed(path, text)
        print(f"{'wrote' if changed else 'unchanged'}: {path}")


if __name__ == "__main__":
    main()
