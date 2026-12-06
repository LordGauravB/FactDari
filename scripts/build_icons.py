"""Render the desktop widget's icons from their SVG sources.

The SVGs in Resources/application_icons/svg/ are the source. They were drawn
for FactDari: one colour each (`currentColor`), on a 20 by 20 grid, the size
the widget shows them at. This script paints each one in its colour from the
dark palette in tokens.json and writes the PNG that factdari.py loads:

    python scripts/build_icons.py

It needs a Tk that can read SVG: Tk 8.7 or later, which is what Python 3.14's
tkinter has. The PNGs are committed, so the widget itself runs on any Tk.
tests/test_build_icons.py fails if a PNG drifts from its SVG or the palette.
"""
import io
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_JSON = os.path.join(REPO_ROOT, "tokens.json")
PNG_DIR = os.path.join(REPO_ROOT, "Resources", "application_icons")
SVG_DIR = os.path.join(PNG_DIR, "svg")

# factdari.py load_icons() shows every icon at 20 by 20.
ICON_SIZE = 20
# Each drawing is rendered at 4x and every 4x4 block averaged, so a pixel's
# opacity is the share of it the shape covers. An edge on the grid stays
# sharp, and a curve or a slope gets smooth edges.
OVERSAMPLE = 4

# The PNG the widget loads -> (its SVG source, its colour in the dark palette).
# Off states are drawn in outline and on states filled, so the state shows in
# the shape as well as in the gold.
ICONS = {
    "Home.png": ("home.svg", "text"),
    "speaker_icon.png": ("speaker.svg", "text"),
    "graph.png": ("analytics.svg", "text"),
    "AI.png": ("ai.svg", "text"),
    "add.png": ("add.svg", "text"),
    "edit.png": ("edit.svg", "text"),
    "delete.png": ("delete.svg", "text"),
    "info.png": ("info.svg", "text"),
    "White-Star.png": ("star.svg", "text"),
    "Gold-Star.png": ("star-filled.svg", "warning"),
    "easy.png": ("known.svg", "text"),
    "easy-gold.png": ("known-filled.svg", "warning"),
}

_PROBE = ('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1">'
          '<rect width="1" height="1" fill="#FFFFFF"/></svg>')


def load_palette():
    """The widget's dark palette from tokens.json."""
    with io.open(TOKENS_JSON, encoding="utf-8") as handle:
        return json.load(handle)["palette"]["dark"]


def svg_path(png_name):
    return os.path.join(SVG_DIR, ICONS[png_name][0])


def png_path(png_name):
    return os.path.join(PNG_DIR, png_name)


def tk_root():
    """A hidden Tk root that can read SVG, or None if this Tk cannot."""
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        tk.PhotoImage(master=root, data=_PROBE, format="svg")
    except tk.TclError:
        root.destroy()
        return None
    return root


def coverage(svg_text, root):
    """How much of each pixel the drawing covers: an 'L' image, 0 to 255."""
    import tkinter as tk
    from PIL import Image
    # The colour is applied afterwards, so draw in white to read coverage.
    white = svg_text.replace("currentColor", "#FFFFFF")
    photo = tk.PhotoImage(master=root, data=white, format=f"svg -scale {OVERSAMPLE}")
    wanted = (ICON_SIZE * OVERSAMPLE, ICON_SIZE * OVERSAMPLE)
    if (photo.width(), photo.height()) != wanted:
        raise ValueError(f"expected a {ICON_SIZE} by {ICON_SIZE} drawing, "
                         f"got {photo.width() // OVERSAMPLE} by {photo.height() // OVERSAMPLE}")
    # Read the pixels straight from Tk, one '#RRGGBBAA' each, and keep the
    # alpha. Tk 9's PNG writer can crash the process, so nothing is written.
    rows = root.tk.splitlist(
        root.tk.call(photo.name, "data", "-format", "default -colorformat rgba"))
    alpha = bytearray()
    for row in rows:
        alpha.extend(int(pixel[7:9], 16) for pixel in root.tk.splitlist(row))
    return Image.frombytes("L", wanted, bytes(alpha)).reduce(OVERSAMPLE)


def paint(cover, hex_colour):
    """One colour everywhere, opaque as far as the drawing covers each pixel."""
    from PIL import Image
    rgb = tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    icon = Image.new("RGBA", cover.size, rgb + (0,))
    icon.putalpha(cover)
    return icon


def render(png_name, root, palette=None):
    """The PNG for one icon, as an RGBA image."""
    palette = palette or load_palette()
    with io.open(svg_path(png_name), encoding="utf-8") as handle:
        svg_text = handle.read()
    return paint(coverage(svg_text, root), palette[ICONS[png_name][1]])


def png_bytes(image):
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def main():
    root = tk_root()
    if root is None:
        sys.exit("This Tk cannot read SVG. Run with Python 3.14 or later (Tk 8.7+).")
    palette = load_palette()
    try:
        for png_name in ICONS:
            data = png_bytes(render(png_name, root, palette))
            path = png_path(png_name)
            current = open(path, "rb").read() if os.path.exists(path) else None
            if current == data:
                print(f"unchanged {png_name}")
                continue
            with open(path, "wb") as handle:
                handle.write(data)
            print(f"wrote     {png_name}")
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
