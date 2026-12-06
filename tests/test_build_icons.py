"""The widget's icons: original SVG sources, and PNGs that never drift from them."""
import os
import re
import xml.etree.ElementTree as ET

import pytest
from PIL import Image, ImageChops

from scripts import build_icons as bi

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = "{http://www.w3.org/2000/svg}"
ALL = sorted(bi.ICONS)


def _palette_rgb(png_name):
    hex_colour = bi.load_palette()[bi.ICONS[png_name][1]]
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))


def test_every_icon_the_widget_loads_is_built_from_an_svg():
    with open(os.path.join(REPO_ROOT, "factdari.py"), encoding="utf-8") as handle:
        loaded = set(re.findall(r'get_icon_path\("([^"]+)"\)', handle.read()))
    assert loaded == set(bi.ICONS)


def test_every_svg_source_is_used():
    on_disk = {name for name in os.listdir(bi.SVG_DIR) if name.endswith(".svg")}
    assert on_disk == {svg for svg, _ in bi.ICONS.values()}


@pytest.mark.parametrize("png_name", ALL)
def test_svg_source_is_a_plain_drawing_in_one_colour(png_name):
    """Paths only, coloured by currentColor: the palette is applied when built,
    and nothing in an icon can reach outside the file."""
    with open(bi.svg_path(png_name), encoding="utf-8") as handle:
        text = handle.read()
    assert "Drawn for FactDari" in text
    root = ET.fromstring(text)
    assert root.tag == SVG + "svg"
    size = str(bi.ICON_SIZE)
    assert (root.get("width"), root.get("height"), root.get("viewBox")) == (size, size, f"0 0 {size} {size}")
    for element in root.iter():
        tag = element.tag.replace(SVG, "")
        assert tag in ("svg", "path"), f"{png_name}: draw with <path>, not <{tag}>"
        assert not {"style", "class"} & set(element.attrib), f"{png_name}: no style or class"
        for attr, value in element.attrib.items():
            assert "href" not in attr and "url(" not in value, f"{png_name}: no links"
            if attr in ("fill", "stroke"):
                assert value in ("currentColor", "none"), (
                    f"{png_name}: {attr}={value!r}; icons take their colour from tokens.json")


@pytest.mark.parametrize("png_name", ALL)
def test_png_is_one_palette_colour_at_the_widget_size(png_name):
    with Image.open(bi.png_path(png_name)) as image:
        assert image.size == (bi.ICON_SIZE, bi.ICON_SIZE)
        assert image.mode == "RGBA"
        data = image.tobytes()
    drawn = {data[i:i + 3] for i in range(0, len(data), 4) if data[i + 3]}
    assert drawn == {bytes(_palette_rgb(png_name))}, (
        f"{png_name} is not painted in its palette colour. Run: python scripts/build_icons.py")


@pytest.fixture(scope="module")
def svg_tk():
    tkinter = pytest.importorskip("tkinter")
    try:
        root = bi.tk_root()
    except tkinter.TclError as exc:
        pytest.skip(f"no display for Tk: {exc}")
    if root is None:
        pytest.skip("this Tk cannot read SVG (Tk 8.7+, as in Python 3.14, can)")
    yield root
    root.destroy()


@pytest.mark.ui
@pytest.mark.parametrize("png_name", ALL)
def test_png_matches_its_svg(png_name, svg_tk):
    fresh = bi.render(png_name, svg_tk).getchannel("A")
    with Image.open(bi.png_path(png_name)) as image:
        committed = image.getchannel("A")
    # Exact on one Tk; the margin absorbs another Tk version's anti-aliasing,
    # while any real change to a drawing moves pixels far more than this.
    worst = ImageChops.difference(fresh, committed).getextrema()[1]
    assert worst <= 8, (
        f"{png_name} differs from its SVG by up to {worst}/255. Run: python scripts/build_icons.py")
