"""Static guards for the analytics web page (templates/index.html, static/).

These read the page's source and fail on patterns the page must never use:

- innerHTML / outerHTML / insertAdjacentHTML / document.write: fact text,
  category names and achievement names come from the database, so they only
  ever reach the page as text nodes (static/js/dom.js).
- a bare toLocaleString / toLocaleDateString / toLocaleTimeString: they take
  the browser's locale and leak en-US or ISO formats. Every user-facing
  number and date goes through static/js/lib/format.js, which pins en-GB.
- new Date(...) / Date.parse: date-only strings parse as UTC midnight and
  render a day early west of Greenwich. Dates are integer day numbers in
  static/js/lib/dates.js.
- external http(s) URLs: the page loads nothing from the internet (no CDN,
  no web fonts, no tracking), and its Content-Security-Policy would block
  it anyway.
- inline style attributes and inline scripts: the CSP is style-src 'self'
  and script-src 'self', so both would be refused by the browser.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'templates' / 'index.html'
STATIC = ROOT / 'static'

JS_FILES = sorted((STATIC / 'js').rglob('*.js'))
CSS_FILES = sorted((STATIC / 'css').rglob('*.css'))
TEXT_FILES = [TEMPLATE, *JS_FILES, *CSS_FILES, *sorted((STATIC / 'img').rglob('*.svg'))]

# Namespace URIs are identifiers, not network requests.
ALLOWED_URLS = {'http://www.w3.org/2000/svg'}


def _strip_js_comments(src):
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    return re.sub(r'(^|[^:\'"])//[^\n]*', r'\1', src)


def _rel(path):
    return path.relative_to(ROOT).as_posix()


def test_the_page_and_its_scripts_exist():
    assert TEMPLATE.is_file()
    assert (STATIC / 'js' / 'app.js').is_file()
    assert JS_FILES and CSS_FILES


@pytest.mark.parametrize('path', JS_FILES, ids=_rel)
def test_no_html_injection_sinks(path):
    src = _strip_js_comments(path.read_text(encoding='utf-8'))
    for sink in ('innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval(', 'new Function'):
        assert sink not in src, f'{_rel(path)} uses {sink}'


@pytest.mark.parametrize('path', JS_FILES, ids=_rel)
def test_no_locale_dependent_formatting(path):
    src = _strip_js_comments(path.read_text(encoding='utf-8'))
    assert not re.search(r'\.toLocale(Date|Time)?String\s*\(', src), \
        f'{_rel(path)} formats with the browser locale; use lib/format.js'
    for match in re.finditer(r'new Intl\.(NumberFormat|DateTimeFormat|Collator)\(([^,)]*)', src):
        assert "'en-GB'" in match.group(2), f'{_rel(path)}: Intl.{match.group(1)} must pin en-GB'


@pytest.mark.parametrize('path', JS_FILES, ids=_rel)
def test_no_date_object_parsing(path):
    src = _strip_js_comments(path.read_text(encoding='utf-8'))
    assert not re.search(r'new Date\s*\(', src), f'{_rel(path)} builds a Date; use lib/dates.js'
    assert 'Date.parse' not in src, f'{_rel(path)} parses a Date; use lib/dates.js'


@pytest.mark.parametrize('path', TEXT_FILES, ids=_rel)
def test_nothing_loads_from_the_internet(path):
    src = path.read_text(encoding='utf-8')
    urls = set(re.findall(r'(?:https?:)?//[A-Za-z0-9.-]+\.[A-Za-z]{2,}[^\s\'")]*', src))
    urls = {u for u in urls if not u.startswith('//') or path.suffix != '.js'}
    external = {u for u in urls if u not in ALLOWED_URLS}
    assert not external, f'{_rel(path)} references {sorted(external)}'


def test_template_has_no_inline_styles_or_scripts():
    html = TEMPLATE.read_text(encoding='utf-8')
    assert not re.search(r'\sstyle\s*=', html), 'inline style attributes are blocked by the CSP'
    assert '<style' not in html
    for tag in re.findall(r'<script\b[^>]*>', html):
        assert 'src=' in tag, f'inline script blocked by the CSP: {tag}'
    assert not re.search(r'\son[a-z]+\s*=', html), 'inline event handlers are blocked by the CSP'


def test_template_is_uk_english_and_links_only_local_files():
    html = TEMPLATE.read_text(encoding='utf-8')
    assert 'lang="en-GB"' in html
    routes = {'overview', 'activity', 'collection', 'achievements', 'ai'}
    for ref in re.findall(r'(?:href|src)="([^"]+)"', html):
        if ref.startswith('/#/'):
            # A page of this app: same document, switched by the hash router.
            assert ref[3:] in routes, f'{ref} is not one of the pages'
            continue
        if ref.startswith('#'):
            continue  # in-page anchor, such as the skip link
        assert ref.startswith('/static/'), f'{ref} is not served by this app'
        assert (ROOT / ref.lstrip('/')).is_file(), f'{ref} does not exist'


def test_every_page_link_names_a_view_the_router_knows():
    """Links are written /#/name so they state their target; app.js must
    know every name a link uses, or the link silently lands on Overview."""
    app_js = (STATIC / 'js' / 'app.js').read_text(encoding='utf-8')
    known = set(re.search(r'const VIEWS = \{([^}]*)\}', app_js).group(1).replace(' ', '').split(','))
    sources = [TEMPLATE, *JS_FILES]
    for path in sources:
        for name in re.findall(r'/#/([a-z]+)', path.read_text(encoding='utf-8')):
            assert name in known, f'{_rel(path)} links to /#/{name}, which app.js does not route'


def test_js_modules_only_import_local_files_that_exist():
    for path in JS_FILES:
        src = path.read_text(encoding='utf-8')
        for spec in re.findall(r'^\s*(?:import|export)\s[^;]*?from\s+[\'"]([^\'"]+)[\'"]', src, flags=re.M):
            assert spec.startswith('.'), f'{_rel(path)} imports a bare module {spec!r}'
            assert (path.parent / spec).resolve().is_file(), f'{_rel(path)} imports missing {spec}'


def test_css_has_no_external_imports_and_fonts_are_vendored():
    for path in CSS_FILES:
        src = path.read_text(encoding='utf-8')
        assert '@import' not in src, f'{_rel(path)} uses @import'
        for ref in re.findall(r'url\(\s*[\'"]?([^\'")]+)', src):
            if ref.startswith('data:'):
                continue
            assert (path.parent / ref).resolve().is_file(), f'{_rel(path)} points at missing {ref}'
    assert (STATIC / 'fonts' / 'OFL.txt').is_file(), 'the vendored font needs its licence'


def test_widget_colours_never_leak_into_page_scripts():
    """Colours come from tokens.css (generated from tokens.json), never from JS."""
    for path in JS_FILES:
        src = _strip_js_comments(path.read_text(encoding='utf-8'))
        assert not re.search(r'#[0-9A-Fa-f]{6}\b', src), f'{_rel(path)} has a literal colour'
