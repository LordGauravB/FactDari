"""The dashboard must render without reaching an external font host.

analytics_factdari.py runs locally, so a CDN font link means the typography
silently falls back whenever the machine is offline.
"""
import io
import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(REPO_ROOT, "templates", "analytics_factdari.html")
FONTS_CSS = os.path.join(REPO_ROOT, "static", "css", "fonts.css")
FONTS_DIR = os.path.join(REPO_ROOT, "static", "fonts")


def _read(path):
    return io.open(path, encoding="utf-8").read()


def test_template_has_no_external_font_host():
    html = _read(TEMPLATE)
    for host in ("fonts.googleapis.com", "fonts.gstatic.com"):
        assert host not in html, f"{host} still referenced in the template"


def test_template_links_self_hosted_fonts_and_tokens():
    html = _read(TEMPLATE)
    assert "/static/css/fonts.css" in html
    assert "/static/css/tokens.css" in html


def test_tokens_css_is_linked_before_base_and_components_css():
    """base.css and components.css consume the custom properties, so tokens.css must come first."""
    html = _read(TEMPLATE)
    tokens_index = html.index("/static/css/tokens.css")
    assert tokens_index < html.index("/static/css/base.css")
    assert tokens_index < html.index("/static/css/components.css")


def test_every_font_face_src_resolves_to_a_real_file():
    css = _read(FONTS_CSS)
    referenced = re.findall(r"url\('/static/fonts/([^']+)'\)", css)
    assert referenced, "fonts.css declares no @font-face src"
    for filename in referenced:
        path = os.path.join(FONTS_DIR, filename)
        assert os.path.exists(path), f"fonts.css references missing file {filename}"
        assert os.path.getsize(path) > 1000, f"{filename} looks truncated"


def test_no_orphan_font_files():
    """Every shipped font file is actually referenced."""
    css = _read(FONTS_CSS)
    referenced = set(re.findall(r"url\('/static/fonts/([^']+)'\)", css))
    on_disk = {f for f in os.listdir(FONTS_DIR) if f.endswith(".woff2")}
    orphans = sorted(on_disk - referenced)
    assert orphans == [], f"unreferenced font files: {orphans}"


def test_font_families_match_the_tokens():
    import tokens_generated as tg
    css = _read(FONTS_CSS)
    assert "'Archivo'" in css
    assert "'IBM Plex Mono'" in css
    assert "Archivo" in tg.FONTS["dashboard"]["ui"]
    assert "IBM Plex Mono" in tg.FONTS["dashboard"]["mono"]


def test_asset_links_are_cache_busted():
    """base.css and components.css hard-depend on tokens.css.

    A stale page shell that predates the tokens link would load the new
    stylesheets with no custom properties behind them, and every var() would
    resolve to nothing - an entirely unstyled dashboard. Stamped URLs and a
    no-store page shell make that impossible.
    """
    import analytics_factdari as a
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    response = client.get("/")
    html = response.data.decode("utf-8", "replace")

    assert response.headers.get("Cache-Control") == "no-store, must-revalidate"
    for asset in ("css/fonts.css", "css/tokens.css", "css/base.css",
                  "css/components.css", "js/app.js", "vendor/chart.umd.js",
                  # The sprite was the one asset with no stamp, and this list
                  # was the reason nobody noticed: a cached sprite renders an
                  # empty box for every symbol added after it was cached.
                  "img/icons.svg"):
        assert f"/static/{asset}?v=" in html, f"{asset} is not cache-busted"


def test_no_static_asset_is_referenced_without_a_stamp():
    """The list above only covers assets someone remembered to add to it.
    This covers whatever the page actually references, so the next asset
    cannot be forgotten the way the icon sprite was."""
    import re
    import analytics_factdari as a
    a.app.config["TESTING"] = True
    html = a.app.test_client().get("/").data.decode("utf-8", "replace")
    unstamped = [
        url for url in re.findall(r'(?:href|src)="(/static/[^"#]+)(?:#[^"]*)?"', html)
        if "?v=" not in url
    ]
    assert unstamped == [], f"referenced without a cache-busting stamp: {unstamped}"


def test_every_stamped_asset_resolves():
    import re
    import analytics_factdari as a
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    html = client.get("/").data.decode("utf-8", "replace")
    for url in re.findall(r'(?:href|src)="(/static/[^"]+)"', html):
        assert client.get(url).status_code == 200, f"{url} did not resolve"


def test_font_face_uses_a_valid_format_keyword():
    """'woff2-variations' is invalid modern syntax and kills the src descriptor."""
    css = re.sub(r"/\*.*?\*/", "", _read(FONTS_CSS), flags=re.S)
    assert "woff2-variations" not in css
    assert css.count("format('woff2')") == css.count("@font-face")


def test_chartjs_is_vendored():
    """Offline safety: fonts are self-hosted; Chart.js must be too."""
    vendored = os.path.join(REPO_ROOT, "static", "vendor", "chart.umd.js")
    assert os.path.exists(vendored), "static/vendor/chart.umd.js is missing"
    assert os.path.getsize(vendored) > 50_000, "vendored Chart.js looks truncated"
    head = io.open(vendored, encoding="utf-8", errors="replace").read(2000)
    assert "Chart.js" in head, "vendored file does not look like Chart.js"


def test_template_has_no_external_hosts():
    """Offline safety: nothing may load from a CDN."""
    src = io.open(TEMPLATE, encoding="utf-8").read()
    hosts = re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', src)
    assert hosts == [], f"template loads from external hosts: {hosts}"


def test_template_references_the_local_chartjs():
    src = io.open(TEMPLATE, encoding="utf-8").read()
    assert "/static/vendor/chart.umd.js" in src
