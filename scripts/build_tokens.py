"""Generate tokens_generated.py from tokens.json.

Run after any change to tokens.json:

    python scripts/build_tokens.py

tests/test_build_tokens.py fails if the committed artifact is stale, so the
two can never silently drift apart. config.py reads tokens_generated.py to
colour and size the desktop widget.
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
    path = os.path.join(REPO_ROOT, "tokens_generated.py")
    changed = write_if_changed(path, render_python())
    print(f"{'wrote' if changed else 'unchanged'}: {path}")


if __name__ == "__main__":
    main()
