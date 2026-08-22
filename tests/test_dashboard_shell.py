"""Structure and accessibility tests for the dashboard shell."""
import io
import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(REPO_ROOT, "templates", "analytics_factdari.html")
SPRITE = os.path.join(REPO_ROOT, "static", "img", "icons.svg")

REQUIRED_ICONS = (
    "icon-today", "icon-progress", "icon-explore", "icon-ai",
    "icon-sun", "icon-moon", "icon-monitor",
    "icon-refresh", "icon-expand",
    "icon-flame", "icon-star", "icon-check",
)


def _sprite():
    return io.open(SPRITE, encoding="utf-8").read()


def test_sprite_exists():
    assert os.path.exists(SPRITE), "static/img/icons.svg is missing"


@pytest.mark.parametrize("icon_id", REQUIRED_ICONS)
def test_sprite_defines_icon(icon_id):
    assert re.search(r'<symbol[^>]*id="' + icon_id + '"', _sprite()), (
        f"{icon_id} is not defined in the sprite"
    )


def test_sprite_carries_no_literal_colours():
    """Icons inherit currentColor so they follow the theme."""
    src = _sprite()
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b", src), "sprite hardcodes colours"
    assert "currentColor" in src


def test_sprite_symbols_have_viewbox():
    symbols = re.findall(r"<symbol[^>]*>", _sprite())
    assert symbols, "no symbols found"
    for s in symbols:
        assert "viewBox" in s, f"symbol without viewBox: {s}"


def _template():
    return io.open(TEMPLATE, encoding="utf-8").read()


def test_exactly_one_main_landmark():
    assert len(re.findall(r"<main\b", _template())) == 1


def test_exactly_one_h1():
    assert len(re.findall(r"<h1\b", _template())) == 1


def test_nav_is_labelled():
    assert re.search(r'<nav[^>]*aria-label="[^"]+"', _template())


def test_no_header_elements_inside_panels():
    """56 <header> elements used to flood screen-reader landmark navigation."""
    assert "<header" not in _template()


def test_no_h3_without_an_h2_before_it():
    """58 h3 under zero h2 was the old hierarchy."""
    order = re.findall(r"<h([1-3])\b", _template())
    seen_h2 = False
    for level in order:
        if level == "2":
            seen_h2 = True
        if level == "3":
            assert seen_h2, "an h3 appears before any h2"


def test_no_emoji_anywhere():
    """Spec 4.2: icons are Lucide SVG, never emoji.

    Typographic punctuation above U+2000 is allowed; pictographs are not.
    """
    ALLOWED_PUNCTUATION = {
        0x2013, 0x2014,          # en dash, em dash
        0x2018, 0x2019,          # single quotes
        0x201C, 0x201D,          # double quotes
        0x2026,                  # ellipsis
    }
    src = _template()
    offenders = sorted({
        c for c in src
        if ord(c) > 0x2000 and ord(c) not in ALLOWED_PUNCTUATION
    })
    assert offenders == [], (
        "template contains emoji/pictographs: "
        + ", ".join(f"{c!r} (U+{ord(c):04X})" for c in offenders)
    )


def test_no_literal_colours_in_the_template():
    """The old template hid #3b82f6 in an inline <style> that no test scanned."""
    src = _template()
    assert not re.findall(r"#[0-9a-fA-F]{3,6}\b", src), "template hardcodes hex colours"
    assert not re.findall(r"rgba?\s*\(", src), "template hardcodes rgb()/rgba()"


def test_no_inline_style_blocks():
    assert "<style" not in _template(), "styles belong in base.css / components.css"


@pytest.mark.parametrize("view", ["today", "progress", "explore", "ai"])
def test_view_container_exists(view):
    assert f'id="view-{view}"' in _template()


def test_skip_link_is_present():
    assert 'class="skip-link"' in _template()


def test_old_bundle_is_gone():
    assert not os.path.exists(os.path.join(REPO_ROOT, "static", "js", "analytics.js")), (
        "analytics.js is superseded by the module set"
    )


def test_progress_view_has_a_facts_added_panel():
    """Spec 2.2 lists "Facts added" as a Progress section replacing the old
    Facts Added Timeline. It was never built (spec 12.4)."""
    src = _template()
    assert 'id="progress-added"' in src, "no host element for the Facts added panel"
    assert "Facts added" in src, "the panel has no heading"


def test_today_view_has_its_panel_containers():
    src = _template()
    for container in ("today-kpis", "today-activity", "today-feed",
                      "today-due", "today-collection"):
        assert f'id="{container}"' in src, f"missing container: {container}"


def test_today_view_no_longer_shows_the_phase_placeholder():
    src = _template()
    today = src[src.index('id="view-today"'):src.index('id="view-progress"')]
    assert "built in Phase 3" not in today


def test_every_canvas_has_an_accessible_name():
    """The audit found 35 canvases with no accessible name; never again."""
    src = _template()
    for tag in re.findall(r"<canvas[^>]*>", src):
        assert 'aria-label=' in tag, f"canvas without an accessible name: {tag}"
        assert 'role="img"' in tag, f"canvas without role=img: {tag}"


def _rendered_index():
    """The '/' route needs no DB access, so render it through the real Flask
    app rather than reading the .html file straight off disk - this is what
    a browser actually receives."""
    import analytics_factdari as a
    a.app.config["TESTING"] = True
    return a.app.test_client().get("/").data.decode("utf-8", "replace")


def _explore_section(src):
    return src[src.index('id="view-explore"'):src.index('id="view-ai"')]


def test_explore_view_has_its_panel_containers():
    """Task 3: the five controls the facts table depends on."""
    src = _rendered_index()
    for container in ("explore-search", "explore-category", "explore-status",
                       "explore-facts", "explore-count"):
        assert f'id="{container}"' in src, f"missing container: {container}"


def test_explore_view_no_longer_shows_the_phase_placeholder():
    """The placeholder must be gone from Explore.

    This test used to also assert that AI's Phase 6 placeholder survived
    untouched - true while Explore (Phase 5) was the task at hand, but
    Phase 6 Task 3 is the one that replaces AI's placeholder with real
    content, so that half of the assertion is now obsolete. See
    test_no_view_still_shows_a_phase_placeholder for the current, whole-app
    version of that check.
    """
    src = _rendered_index()
    explore = _explore_section(src)
    assert "built in Phase 5" not in explore


def test_ai_view_has_its_panel_containers():
    """Checked only 5 of the AI view's containers, omitting the entire
    By-category panel (ai-category, ai-category-chart, ai-category-note)
    and the range selector (ai-range) - so deleting that whole panel, the
    one promoted to full width later in this phase, left the suite green.
    Assert every container id the AI view actually renders into."""
    src = _template()
    for container in ("ai-range", "ai-kpis", "ai-cost", "ai-operations",
                       "ai-category-chart", "ai-category", "ai-category-note",
                       "ai-latency", "ai-recent"):
        assert f'id="{container}"' in src, f"missing container: {container}"


def test_no_view_still_shows_a_phase_placeholder():
    """Phase 6 is the last: every view must now render real content."""
    src = _template()
    assert "built in Phase" not in src


def test_ai_range_selector_is_a_labelled_group():
    src = _template()
    ai = src[src.index('id="view-ai"'):]
    ai = ai[:ai.index('</section>')]
    assert 'id="ai-range"' in ai
    idx = ai.index('id="ai-range"')
    # max(0, ...) matters: idx is often well under 200 here (the range
    # selector sits near the top of the section), and a bare `idx - 200`
    # goes negative - which Python then treats as a valid negative index
    # from the end of the string, silently slicing out an empty/wrong
    # window instead of raising, so the assertion below would trivially fail
    # against '' rather than checking the actual markup.
    assert 'aria-label=' in ai[max(0, idx - 200):idx + 200]


def test_explore_facts_container_is_not_pre_wrapped_in_table_scroll():
    """renderTable() emits its own .table-scroll; a template that already
    wraps #explore-facts in one would clip every row inside a second,
    height-bounded scroller nested in the first."""
    src = _rendered_index()
    explore = _explore_section(src)
    assert re.search(r'<div[^>]*class="[^"]*table-scroll[^"]*"[^>]*>\s*'
                      r'<div[^>]*id="explore-facts"', explore) is None, (
        "#explore-facts must be a plain div - table.js supplies the scroller"
    )
    assert '<div id="explore-facts">' in explore or \
        re.search(r'<div id="explore-facts"[^>]*></div>', explore), (
        "#explore-facts must exist as a bare, empty div"
    )


def test_explore_search_input_has_an_associated_label():
    src = _rendered_index()
    explore = _explore_section(src)
    match = re.search(r'<label[^>]*for="explore-search"[^>]*>', explore)
    assert match, "search input has no associated <label for=\"explore-search\">"
    input_match = re.search(r'<input[^>]*id="explore-search"[^>]*>', explore)
    assert input_match, "no #explore-search input in the Explore view"


def test_explore_view_has_a_sessions_container():
    """Task 4: the Sessions panel's mount point."""
    src = _rendered_index()
    explore = _explore_section(src)
    assert 'id="explore-sessions"' in explore, "missing container: explore-sessions"


def test_explore_sessions_container_is_not_pre_wrapped_in_table_scroll():
    """Same trap as #explore-facts: renderTable() supplies its own
    .table-scroll, so a template-level wrapper would clip every row inside a
    second, height-bounded scroller nested in the first."""
    src = _rendered_index()
    explore = _explore_section(src)
    assert re.search(r'<div[^>]*class="[^"]*table-scroll[^"]*"[^>]*>\s*'
                      r'<div[^>]*id="explore-sessions"', explore) is None, (
        "#explore-sessions must be a plain div - table.js supplies the scroller"
    )
    assert '<div id="explore-sessions">' in explore or \
        re.search(r'<div id="explore-sessions"[^>]*></div>', explore), (
        "#explore-sessions must exist as a bare, empty div"
    )


def test_explore_sessions_column_is_not_also_labelled_reviews():
    """The facts table's Reviews (pf.PersonalReviewCount, includes timed-out
    views) and the sessions table's non-timed-out FactLogs count are two
    different definitions - spec 10.2 flagged sharing the label 'Reviews'
    between them as misleading. The sessions column must say 'Views'."""
    js_path = os.path.join(REPO_ROOT, "static", "js", "views", "explore.js")
    src = io.open(js_path, encoding="utf-8").read()
    src = re.sub(r"//.*$", "", src, flags=re.M)
    marker = "key: 'totalReviews'"
    start = src.index(marker)
    end = src.index("},", start)
    block = src[start:end]
    assert "'Views'" in block, "the sessions totalReviews column must be labelled Views, not Reviews"


def test_explore_sessions_panel_has_a_note_distinguishing_views_from_reviews():
    """The Sessions panel sits directly under the Facts panel, whose Reviews
    column counts every recorded view including timed-out ones. Without an
    explicit note, two adjacent 'Reviews'-shaped numbers with different
    definitions look like a data-integrity bug."""
    src = _rendered_index()
    explore = _explore_section(src)
    note_match = re.search(
        r'<div id="explore-sessions"></div>\s*<p class="panel-note">([^<]*)</p>', explore
    )
    assert note_match, "missing a panel-note directly under #explore-sessions"
    note_text = " ".join(note_match.group(1).split())
    assert "timeout" in note_text.lower()
    assert "reviews" in note_text.lower(), (
        "the note must reference the Facts table's Reviews column by name"
    )


def test_explore_view_has_the_task_5_panel_containers():
    """Task 5: timing, reading-time summary, actions and questions."""
    src = _rendered_index()
    explore = _explore_section(src)
    for container in ("explore-timing", "explore-reading-summary",
                       "explore-actions", "explore-questions"):
        assert f'id="{container}"' in explore, f"missing container: {container}"
