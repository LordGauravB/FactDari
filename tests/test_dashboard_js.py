"""Enforcement tests for the dashboard's JavaScript modules."""
import io
import os
import re

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS_DIR = os.path.join(REPO_ROOT, "static", "js")
MODULES = (
    "theme.js", "charts.js", "format.js", "app.js", "api.js", "views/today.js",
    "chart-frame.js", "views/progress.js", "table.js", "views/explore.js",
    "views/ai.js", "motion.js", "kpi.js",
)


def _src(name):
    return io.open(os.path.join(JS_DIR, name), encoding="utf-8").read()


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)//.*$", "", text)


@pytest.mark.parametrize("name", MODULES)
def test_module_exists(name):
    assert os.path.exists(os.path.join(JS_DIR, name)), f"{name} is missing"


@pytest.mark.parametrize("name", MODULES)
def test_no_hex_colour_literals(name):
    found = re.findall(r"#[0-9a-fA-F]{3,8}\b", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal hex colours: {found}"


@pytest.mark.parametrize("name", MODULES)
def test_no_rgb_colour_literals(name):
    found = re.findall(r"rgba?\s*\(", _strip_comments(_src(name)))
    assert found == [], f"{name} contains literal rgb()/rgba() colours"


def test_token_helper_reads_custom_properties():
    src = _src("charts.js")
    assert "getComputedStyle" in src
    assert "getPropertyValue" in src


def test_categorical_ramp_is_capped_at_six():
    assert re.search(r"CATEGORICAL_CAP\s*=\s*6", _src("charts.js"))


def test_exceeding_the_ramp_cap_throws_rather_than_warns():
    """Spec 4.3: the cap is enforced, not merely logged.

    The old build logged a console warning and carried on, which is why ten
    charts shipped over the cap. Exceeding it must now be a hard error.
    """
    src = _strip_comments(_src("charts.js"))
    start = src.index("export function categoricalRamp")
    end = src.index("export function", start + 1)
    block = src[start:end]
    assert "console.warn" not in block, (
        "charts.js still warns about the ramp cap instead of enforcing it"
    )
    assert re.search(r"throw\s+new\s+Error", block), (
        "categoricalRamp must throw when count exceeds CATEGORICAL_CAP"
    )


def test_theme_has_three_states_in_order():
    src = _strip_comments(_src("theme.js"))
    match = re.search(r"THEME_ORDER\s*=\s*\[([^\]]*)\]", src)
    assert match, "THEME_ORDER is not defined"
    states = re.findall(r"['\"](\w+)['\"]", match.group(1))
    assert states == ["system", "light", "dark"], f"unexpected order: {states}"


def test_theme_storage_is_guarded():
    """localStorage throws in private mode and in the artifact sandbox."""
    src = _src("theme.js")
    assert src.count("try") >= 2, "localStorage reads and writes must both be guarded"


def test_theme_follows_the_os_when_unset():
    assert "matchMedia" in _src("theme.js")


def test_charts_restyle_on_theme_change():
    """Chart.defaults does not propagate to already-constructed instances."""
    charts_src = _strip_comments(_src("charts.js"))
    assert "registerChart" in charts_src and "restyleAllCharts" in charts_src
    assert "update(" in charts_src, "restyleAllCharts must call chart.update()"
    app_src = _strip_comments(_src("app.js"))
    assert re.search(r"themechange['\"]\s*,\s*restyleAllCharts", app_src), (
        "app.js must restyle live charts on theme change, not just reset defaults"
    )


def test_tooltips_are_token_driven_and_square():
    """Chart.js tooltip defaults are not theme-aware and are rounded by default."""
    src = _src("charts.js")
    for prop in ("backgroundColor", "titleColor", "bodyColor", "borderColor"):
        assert f"tooltip.{prop}" in src, f"tooltip.{prop} is not set from a token"
    assert "tooltip.cornerRadius" in src and "token('radius-sm')" in src, (
        "tooltip corners must come from the radius token, so a square tooltip "
        "cannot survive a rounded design (or the reverse)"
    )


@pytest.mark.parametrize("banned", ["toLocaleDateString", "toLocaleString", "toLocaleTimeString"])
def test_no_locale_formatters(banned):
    """CLAUDE.md: called bare, these take the BROWSER's locale and leak en-US
    month-first format into a UK-format UI.

    format.js is the one module allowed to call them, and only with an
    explicit locale argument - it is where every other module gets its
    formatting from. Everywhere else the ban is absolute.

    Comments are stripped first - naming the banned APIs in a comment is
    documentation, not a violation.
    """
    for name in MODULES:
        src = _strip_comments(_src(name))
        if name == "format.js":
            # Exempt, but only in the pinned form. A bare call here would
            # defeat the ban for every module downstream of it.
            for call in re.findall(re.escape(banned) + r"\(([^)]*)", src):
                assert call.strip().startswith("'en-GB'"), (
                    f"format.js calls {banned} without pinning the locale: {call!r}"
                )
            continue
        assert banned not in src, f"{name} calls {banned}"


def test_charts_animate_through_the_shared_motion_switch():
    """Chart.js has its own animation config, entirely separate from the CSS
    transitions. Setting it to a literal here is how a page ends up honouring
    prefers-reduced-motion in the DOM and ignoring it in every chart - so the
    default must be resolved by the same function motion.js exposes.
    """
    src = _strip_comments(_src("charts.js"))
    assert "Chart.defaults.animation = chartAnimation()" in src, (
        "chart animation must come from motion.js's chartAnimation(), which is "
        "the one place prefers-reduced-motion is read"
    )
    assert "from './motion.js'" in src

    motion = _strip_comments(_src("motion.js"))
    block = _fn_block(motion, "export function chartAnimation")
    assert "prefersReducedMotion()" in block and "return false" in block, (
        "chartAnimation must return false under reduced motion"
    )


def test_entry_motion_is_disabled_for_readers_who_asked_for_less():
    """Every animated surface has to read the same preference. countUp writes
    the final string, reveal is neutralised in CSS, charts go through
    chartAnimation - if any one of them skipped the check, a reader with
    reduced motion set would still get that one moving.
    """
    motion = _strip_comments(_src("motion.js"))
    count_block = _fn_block(motion, "export function countUp")
    assert "prefersReducedMotion()" in count_block and "return" in count_block, (
        "countUp must bail out under reduced motion, leaving the final value"
    )
    base = _strip_comments(io.open(
        os.path.join(REPO_ROOT, "static", "css", "base.css"), encoding="utf-8").read())
    reduced = base[base.index("@media (prefers-reduced-motion: reduce)"):]
    assert "[data-reveal]" in reduced and "opacity: 1" in reduced, (
        "the reduced-motion block must reset the reveal rest state, not only "
        "its duration - a zero-duration transition still starts 8px low and "
        "fully transparent"
    )


def test_reveal_replays_when_a_view_is_shown_again():
    """Progress, Explore and AI re-render every time their view is shown.
    .is-revealed is still on the container from the previous render, so the
    freshly stamped children would already be in their released state and
    skip the entrance entirely. reveal() has to clear it first.
    """
    block = _fn_block(_strip_comments(_src("motion.js")), "export function reveal")
    remove_at = block.find("classList.remove('is-revealed')")
    add_at = block.find("classList.add('is-revealed')")
    assert remove_at != -1, "reveal() must clear is-revealed before re-arming"
    assert add_at != -1, "reveal() must add is-revealed to release the children"
    assert remove_at < add_at, (
        "the reset must come before the release, or it cancels it"
    )


def test_every_view_triggers_the_entry_animation_after_it_renders():
    """A view that renders without calling animateIn stays at the rest state
    the CSS arms - not merely unanimated, but invisible, because a sibling
    view's animateIn puts .reveal-group on a shared ancestor. Each of the four
    must call it for itself."""
    for name, root in (("views/today.js", "view-today"),
                       ("views/progress.js", "view-progress"),
                       ("views/explore.js", "view-explore"),
                       ("views/ai.js", "view-ai")):
        src = _strip_comments(_src(name))
        assert "animateIn(document.getElementById('" + root + "'))" in src, (
            name + " never calls animateIn for #" + root
        )


RANGED_VIEWS = ("views/ai.js", "views/progress.js")


@pytest.mark.parametrize("name", RANGED_VIEWS)
def test_ranged_views_discard_stale_responses(name):
    """Both range-driven views can have two loads in flight at once: the
    buttons fire one and app.js fires another on every view switch. Without a
    sequence check, a slow ALL response paints its panels beneath a pressed
    7D button, and the view then disagrees with its own control.

    The guard has to cover BOTH arms - a stale rejection blanking panels that
    a newer request has already filled correctly is the same bug wearing an
    error message.
    """
    src = _strip_comments(_src(name))
    assert "requestSeq" in src, name + " has no request sequence counter"
    fn = "renderAi" if name.endswith("ai.js") else "renderProgress"
    block = _fn_block(src, "export async function " + fn)
    assert "const seq = ++requestSeq" in block, fn + " does not take a sequence number"
    assert block.count("seq !== requestSeq") >= 2, (
        fn + " must discard BOTH a stale response and a stale rejection; "
        "found " + str(block.count("seq !== requestSeq")) + " check(s)"
    )
    # The rejection arm must sit inside the catch, before the rethrow.
    catch_at = block.find("} catch (")
    assert catch_at != -1, fn + " does not catch the fetch rejection"
    assert "seq !== requestSeq" in block[catch_at:], (
        "the stale-rejection check must be inside the catch block"
    )


@pytest.mark.parametrize("name", RANGED_VIEWS)
def test_a_failed_range_load_can_be_retried_from_the_pressed_button(name):
    """On failure the view rolls aria-pressed back to the range that IS
    loaded. The click handler then early-returns for that same range, so the
    pressed button - the obvious thing to click to retry - does nothing, and
    the only way out is to load a range you did not want.
    """
    src = _strip_comments(_src(name))
    assert "lastLoadFailed" in src, name + " does not track whether the last load failed"
    fn = "initAiRange" if name.endswith("ai.js") else "initRange"
    block = _fn_block(src, "export function " + fn)
    assert "lastLoadFailed" in block, (
        "the early return must consult lastLoadFailed, or a failed load "
        "cannot be retried from the button that is pressed"
    )
    guard = re.search(r"if \(button\.dataset\.range === currentRange[^)]*\)", block)
    assert guard and "lastLoadFailed" in guard.group(0), (
        "the same-range early return must be conditional on the last load "
        "having succeeded: " + (guard.group(0) if guard else "guard not found")
    )


CHART_HOSTS = (
    ("views/ai.js", "renderCostChart", "ai-cost"),
    ("views/ai.js", "renderCategoryChart", "ai-category"),
    ("views/progress.js", "renderKnowledge", "progress-knowledge"),
    ("views/progress.js", "renderCategoryBar", "progress-categories"),
    ("views/explore.js", "renderTimingChart", "explore-timing"),
    ("views/explore.js", "renderQuestionsChart", "explore-questions"),
)


@pytest.mark.parametrize("name,fn,key", CHART_HOSTS)
def test_charts_in_replaced_hosts_are_destroyed_through_the_registry(name, fn, key):
    """These renderers replace their host's innerHTML, which puts a brand new
    canvas in the document. Chart.getChart(thatNewCanvas) is therefore always
    undefined, so the previous instance - still bound to the detached canvas -
    was never destroyed. It leaked, and it stayed in the registry, so a later
    theme change tried to restyle a chart that had left the page.

    destroyChart(key) must also run BEFORE the empty-data early return, or
    bailing out to an empty state leaves the stale chart registered.
    """
    src = _strip_comments(_src(name))
    block = _fn_block(src, "function " + fn)
    assert "Chart.getChart(" not in block, (
        fn + " still calls Chart.getChart on a canvas it is about to replace"
    )
    call = "destroyChart('" + key + "')"
    assert call in block, fn + " must call " + call
    assert block.index(call) < block.index("innerHTML"), (
        call + " must run before the first innerHTML write, so the empty-data "
        "path drops the previous chart too"
    )


def test_today_keeps_its_live_getchart_because_its_canvas_is_static():
    """The counterpart to the rule above: today-activity's canvas lives in the
    template and is never replaced, so Chart.getChart really does find the
    previous instance there. Converting it to the registry pattern would be
    cargo-culting - this pins the distinction so the next sweep does not
    'fix' a call that works."""
    src = _strip_comments(_src("views/today.js"))
    assert "Chart.getChart(canvas)" in src
    template = _template() if "_template" in globals() else None
    assert template is None or 'id="today-activity"' in template


def test_every_view_has_a_whole_view_error_state():
    """A failed fetch must not leave some panels showing data from a load
    that never completed while others go blank. Today and AI had a
    show*LoadError from the start; Progress messaged a single panel and
    Explore messaged one per loader, so four panels each kept stale content.
    """
    app = _strip_comments(_src("app.js"))
    for name, fn in (("today", "showLoadError"),
                     ("progress", "showProgressLoadError"),
                     ("explore", "showExploreLoadError"),
                     ("ai", "showAiLoadError")):
        assert fn + "()" in app, (
            "app.js does not call " + fn + " when the " + name + " view fails"
        )

    for module, fn, ids in (
        ("views/progress.js", "showProgressLoadError",
         ("progress-kpis", "progress-knowledge", "progress-categories",
          "progress-heatmap", "progress-achievements")),
        ("views/explore.js", "showExploreLoadError",
         ("explore-facts", "explore-sessions", "explore-timing",
          "explore-actions", "explore-questions")),
    ):
        block = _fn_block(_strip_comments(_src(module)), "export function " + fn)
        for host in ids:
            assert host in block, (
                fn + " leaves #" + host + " showing whatever was there before"
            )


def test_the_reveal_does_not_depend_on_requestAnimationFrame_alone():
    """rAF is throttled to a crawl, and in some browsers stopped entirely, in
    a background tab. The rest state is opacity 0, so a dashboard opened in a
    background tab and read later would show nothing at all until it was
    focused - not merely unanimated, blank. A timer still fires there.

    Applies to the split bar too: without the fallback its segments stay at
    width 0 rather than simply appearing at full width.
    """
    src = _strip_comments(_src("motion.js"))
    for fn in ("export function reveal", "export function growSplit"):
        block = _fn_block(src, fn)
        assert "requestAnimationFrame" in block, fn + " should still prefer a frame"
        assert "setTimeout" in block, (
            fn + " has no fallback for a tab where rAF never fires"
        )


def test_progress_renders_the_facts_added_panel():
    """Spec 2.2's "Facts added" row. The endpoint already carried `added` on
    every knowledge row - nothing rendered it, which is why spec 12.4
    recorded the panel as never built."""
    src = _strip_comments(_src("views/progress.js"))
    assert "function renderFactsAdded" in src
    assert "renderFactsAdded(data.knowledge)" in src, (
        "renderProgress must call it, or the panel stays empty forever"
    )
    err = _fn_block(src, "export function showProgressLoadError")
    assert "progress-added" in err, (
        "a failed load must clear this panel too, not leave the last range's "
        "chart under a range that never loaded"
    )


def test_knowledge_chart_plots_the_running_total_not_the_daily_delta():
    """It is titled "Knowledge over time" and replaced "Facts Known Over
    Time". Plotting per-day deltas answered a different question."""
    src = _strip_comments(_src("views/progress.js"))
    block = _fn_block(src, "function renderKnowledge")
    # Scoped to the datasets array. A bare `"r.cumulative" in block` passes on
    # the aria-label and the data-table fallback, which also mention it - so
    # swapping the plotted series back to r.known left the test green.
    datasets = block[block.index("datasets: ["):block.index("]", block.index("datasets: ["))]
    assert "data: rows.map((r) => r.cumulative)" in datasets, (
        "the plotted series must be the running total"
    )
    assert "r.known" not in datasets, (
        "the per-day delta must not be what the chart draws"
    )
    assert "beginAtZero" not in block, (
        "a running total starting at 103 spends 97% of a zero-based axis on "
        "empty space and flattens every real movement"
    )
    assert "Not enough data to plot a trend" not in block, (
        "the zero-filled series makes this special case unreachable - one "
        "active day in a filled window is a plottable flat line with a step"
    )


def test_the_knowledge_chart_carries_only_one_series():
    """"Added per day" used to share this axis. Being a small daily count it
    dragged the scale to zero, flattening a ~104 running total into a
    straight line - and it has its own panel now."""
    src = _strip_comments(_src("views/progress.js"))
    block = _fn_block(src, "function renderKnowledge")
    datasets = block[block.index("datasets: ["):block.index("]", block.index("datasets: ["))]
    assert datasets.count("data: rows.map(") == 1, (
        "expected exactly one dataset in the knowledge chart, found "
        + str(datasets.count("data: rows.map("))
    )


def test_sessions_table_paginates():
    """Spec 4.4: pagination beyond 50 rows. The sessions table rendered up to
    TOP_N_SESSIONS rows with page: null."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderSessionsTable")
    assert "page: null" not in block, "the sessions table still opts out of paging"
    assert "SESSIONS_PAGE_SIZE" in block and "onPage" in block
    assert "sorted.slice(" in block, "the rendered rows must be a page-sized slice"
    assert "total: sorted.length" in block, (
        "the pager's total must be the full row count, not the slice length - "
        "otherwise it reports '1-50 of 50' on every page"
    )
    assert "sessionsPage = 0" in block, (
        "re-sorting reorders the whole set, so the old page number would show "
        "a different slice of different rows"
    )


def test_the_time_adapter_is_installed_before_any_chart_exists():
    """A `type: 'time'` scale is inert without a date adapter, and Chart.js
    ships none - the axis silently renders as a linear scale over raw
    timestamps. Installing it after the first chart is constructed is the
    same failure with extra steps."""
    src = _strip_comments(_src("app.js"))
    assert "installTimeAdapter()" in src, "the adapter is never installed"
    assert src.index("installTimeAdapter()") < src.index("applyChartDefaults()"), (
        "the adapter must be installed before chart setup"
    )


def test_no_third_party_date_adapter_is_vendored():
    """The usual answer is chartjs-adapter-date-fns plus date-fns - a large
    dependency whose whole job is locale-aware formatting, which is exactly
    what this project bans. The adapter is ours and formats through
    formatDate, so the UK-format guarantee survives into chart axes."""
    import os
    vendor = os.path.join(REPO_ROOT, "static", "vendor")
    names = [n.lower() for n in os.listdir(vendor)]
    for banned in ("date-fns", "luxon", "moment", "dayjs", "adapter"):
        assert not any(banned in n for n in names), (
            "a third-party date library appeared in static/vendor: " + str(names)
        )
    adapter = _strip_comments(_src("time-adapter.js"))
    # Matched on the IMPORT line, not the bare identifier: a local
    # `const formatDate = ...` doing something else entirely would satisfy a
    # substring check while quietly reintroducing the format this exists to
    # prevent. (The behavioural half lives in tests/js/time-adapter.test.mjs,
    # which asserts the output string itself.)
    imports = [ln for ln in adapter.splitlines() if ln.startswith("import ")]
    assert any("formatDate" in ln and "./format.js" in ln for ln in imports), (
        "the adapter must import formatDate from format.js, so chart axes "
        "inherit the same UK date format as everything else: " + str(imports)
    )


def test_both_progress_time_charts_share_one_axis_type():
    """The knowledge and facts-added panels sit stacked over the same date
    domain. A time axis on one and a category axis on the other labels the
    same span two different ways, one panel apart."""
    src = _strip_comments(_src("views/progress.js"))
    for fn in ("function renderKnowledge", "function renderFactsAdded"):
        block = _fn_block(src, fn)
        assert "type: 'time'" in block, fn + " is not on a time scale"
        assert "minUnit: 'day'" in block, (
            fn + " must pin the minimum unit to a day - the data is one point "
            "per calendar day, and without this a 7-day range fits inside 12 "
            "hourly ticks and renders six different days as times of day"
        )
        assert "labels: rows.map((r) => r.date)" in block, (
            fn + " must pass raw ISO dates: a time scale cannot parse "
            "formatDate output, and '22-08-2026' is not a date to any parser"
        )


def test_uk_date_format_is_day_first():
    """DD-MM-YYYY, not MM-DD-YYYY or ISO."""
    src = _src("format.js")
    assert "getDate" in src and "getMonth" in src and "getFullYear" in src


def test_currency_keeps_sub_cent_precision():
    """Per-call AI costs are fractions of a cent; 2dp would render them all as 0.00."""
    assert "toFixed(4)" in _src("format.js")


def test_modules_are_es_modules():
    for name in MODULES:
        assert re.search(r"^\s*export\s", _src(name), flags=re.M), (
            f"{name} must export at least one binding"
        )


def test_router_ignores_unknown_hashes():
    """The skip link sets #main; that must not reset the visible view."""
    src = _strip_comments(_src("app.js"))
    assert re.search(r"if\s*\(\s*!\s*VIEWS\.includes\([^)]*\)\s*\)\s*return", src), (
        "showView must bail out on an unknown hash rather than falling back"
    )


def test_escape_html_exists_for_table_renderers():
    """Phase 3 interpolates DB content into innerHTML; it must be escaped."""
    src = _src("format.js")
    assert "export function escapeHtml" in src
    for entity in ("&amp;", "&lt;", "&gt;", "&quot;"):
        assert entity in src


def test_refresh_control_is_wired():
    src = _strip_comments(_src("app.js"))
    assert "getElementById('refresh')" in src or 'getElementById("refresh")' in src


def test_sort_direction_is_not_colour_alone():
    """Spec 4.5: never convey meaning by colour alone."""
    css_path = os.path.join(REPO_ROOT, "static", "css", "components.css")
    src = _strip_comments(io.open(css_path, encoding="utf-8").read())
    assert re.search(r'th\[aria-sort="ascending"\]::after', src)
    assert re.search(r'th\[aria-sort="descending"\]::after', src)


def test_api_module_throws_on_http_error():
    """fetch() resolves on a 500; the wrapper must not."""
    src = _strip_comments(_src("api.js"))
    assert "response.ok" in src or "res.ok" in src
    assert re.search(r"new\s+Error", src), "must construct an Error"
    assert re.search(r"\bthrow\b", src), "must throw it"


def test_api_error_carries_the_status_code():
    """Callers need to tell a 404 from a 500 without parsing a message string."""
    src = _strip_comments(_src("api.js"))
    assert re.search(r"\.status\s*=\s*", src), (
        "the thrown Error must carry .status as data, not only in its message"
    )


def test_api_module_has_no_hardcoded_host():
    """Endpoints are same-origin; a hardcoded host breaks offline use."""
    src = _strip_comments(_src("api.js"))
    assert "http://" not in src and "https://" not in src


def test_restyle_guards_each_chart_independently():
    """Spec 8.1: categoricalRamp throws above the cap; one bad dataset must
    not abort restyling for every other registered chart."""
    src = _strip_comments(_src("charts.js"))
    start = src.index("export function restyleAllCharts")
    block = src[start:start + 900]
    assert "try" in block and "catch" in block, (
        "restyleAllCharts must guard each chart so one failure cannot abort the rest"
    )


def test_today_view_registers_its_chart():
    src = _strip_comments(_src("views/today.js"))
    assert "registerChart" in src, (
        "a chart that is not registered will not restyle on a theme change"
    )


def test_feed_escapes_database_content():
    """Fact text reaches innerHTML; it must be escaped."""
    src = _strip_comments(_src("views/today.js"))
    assert "escapeHtml" in src


def test_feed_uses_uk_datetime_formatter():
    src = _strip_comments(_src("views/today.js"))
    assert "formatDateTime" in src


def test_token_warns_on_unknown_custom_property():
    """A typo'd token resolves to '' and Chart.js accepts it silently,
    painting the element invisible on the next theme toggle. token() must
    warn loudly instead."""
    src = _strip_comments(_src("charts.js"))
    start = src.index("export function token")
    block = src[start:start + 400]
    assert "console.warn" in block


def test_chart_frame_bakes_in_the_accessible_name():
    src = _strip_comments(_src("chart-frame.js"))
    assert 'role="img"' in src
    assert "aria-label" in src
    assert "visually-hidden" in src


def test_chart_frame_escapes_its_inputs():
    """The `import { escapeHtml } from './format.js'` line alone satisfies a
    bare substring check without a single call site actually escaping
    anything. Strip imports and require a call form."""
    src = _strip_comments(_src("chart-frame.js"))
    src = re.sub(r"(?m)^\s*import\b.*$", "", src)
    assert re.search(r"escapeHtml\s*\(", src), (
        "chart-frame.js must call escapeHtml(...), not just import it"
    )


def test_chart_frame_emits_an_explicit_inline_height():
    """Spec 9.2: the resize feedback loop is broken by a fixed-px parent.
    The bound lives in the emitted markup, not only in the stylesheet."""
    src = _strip_comments(_src("chart-frame.js"))
    assert re.search(r"height:\s*'\s*\+|height:\s*\"\s*\+|style=\"height:", src), (
        "chartFrame must emit an explicit inline height"
    )


def test_restyle_re_resolves_border_as_well_as_background():
    """A line chart's visible stroke is borderColor. Re-resolving only
    backgroundColor repaints the legend swatch and leaves the line stale.

    The old window (restyleAllCharts + 1200 chars) spilled into
    applyChartDefaults, where `Chart.defaults.borderColor = token(...)`
    satisfied the assertion by itself. Bound the window to the function body
    and assert on the actual per-dataset assignment.
    """
    src = _strip_comments(_src("charts.js"))
    start = src.index("export function restyleAllCharts")
    end = src.index("export function", start + 10) if "export function" in src[start + 10:] else len(src)
    block = src[start:end]
    # Matched on `.borderColor =` rather than `set.borderColor =`: the old
    # form keyed on the forEach parameter's NAME, so renaming `set` to
    # `dataset` - a change with no behavioural effect at all - broke the test
    # while a real regression could still slip past under the same name.
    assert re.search(r"\.borderColor\s*=", block), (
        "restyleAllCharts must assign borderColor from the token, not only "
        "backgroundColor - a line chart's visible stroke is the former"
    )
    assert re.search(r"\.backgroundColor\s*=", block), (
        "restyleAllCharts must also re-resolve backgroundColor"
    )


def test_single_colour_datasets_follow_the_theme():
    """A resolved hex is theme-specific; restyle must re-resolve from the token.

    Without this a light-theme page paints bars in the dark accent - 3.2:1
    on white instead of 5.7:1.
    """
    charts_src = _strip_comments(_src("charts.js"))
    assert "factdariToken" in charts_src, (
        "restyleAllCharts must re-resolve single-colour fills from their token"
    )
    today_src = _strip_comments(_src("views/today.js"))
    assert "factdariToken" in today_src, (
        "datasets must record which token they were painted from"
    )


def test_category_bar_respects_the_six_colour_cap():
    """16 categories exceeded the ramp and produced duplicate colours."""
    src = _strip_comments(_src("views/progress.js"))
    assert re.search(r"slice\(0,\s*6\)", src), (
        "the category bar must cap at 6 series; the rest live in the table"
    )


def _heatmap_block():
    """Slice renderHeatmap's own body. A bare `"<th" in src` check is
    satisfied by renderCategoryTable's headers, a different function, and a
    bare `"visually-hidden" in src` check is satisfied by the heatmap's own
    `<caption class="visually-hidden">`, which carries no per-cell count.
    """
    src = _strip_comments(_src("views/progress.js"))
    start = src.index("function renderHeatmap")
    end = src.index("\nfunction ", start + 10) if "\nfunction " in src[start + 10:] else \
        src.index("\nexport ", start + 10)
    return src[start:end]


def test_heatmap_is_a_real_table_with_headers():
    """7x24 counts are tabular data; a div grid is not navigable."""
    block = _heatmap_block()
    assert 'scope="row"' in block and 'scope="col"' in block


def test_heatmap_cells_carry_a_readable_count_not_only_colour():
    """Spec 4.5. aria-label on a bare <td> is inconsistently announced and
    title only appears on mouse hover, so the count goes in visually-hidden
    text inside the cell."""
    block = _heatmap_block()
    # The literal <span ...> form (not just the "visually-hidden" substring,
    # which the table's own <caption class="visually-hidden"> also carries)
    # confirms the count lives inside the cell, not only in the caption.
    assert '<span class="visually-hidden">' in block, (
        "each heat cell must contain a visually-hidden count span"
    )
    assert "reviews" in block


def test_achievements_note_their_different_streak_basis():
    """Streak achievements track check-ins, not the displayed review streak.
    Surfacing that beats two unexplained numbers."""
    src = _strip_comments(_src("views/progress.js"))
    assert "check-in" in src.lower()


def _fn_block(src, name):
    """Slice one function body. Windows that spill into neighbours are how
    five Phase 4 tests ended up unable to fail (spec 10.1)."""
    start = src.index(name)
    rest = src[start + len(name):]
    nxt = rest.find("\nexport function")
    nxt2 = rest.find("\nfunction ")
    ends = [i for i in (nxt, nxt2) if i != -1]
    return src[start:start + len(name) + (min(ends) if ends else len(rest))]


def test_table_marks_sort_direction_with_aria_sort():
    """Spec 4.4: sort state must be exposed, not implied by colour."""
    block = _fn_block(_strip_comments(_src("table.js")), "export function renderTable")
    assert "aria-sort" in block


def test_table_headers_are_keyboard_sortable():
    """Mouse-only sorting excludes keyboard users entirely."""
    src = _strip_comments(_src("table.js"))
    assert "keydown" in src, "sortable headers need a keydown handler"
    assert "'Enter'" in src or '"Enter"' in src, "Enter must activate a sort"
    assert "' '" in src or '" "' in src, "Space must activate a sort too"
    assert "preventDefault" in src, (
        "Space scrolls the page unless the handler prevents it"
    )
    assert "tabindex" in src, "a sortable th must be focusable to receive keydown"


def test_table_escapes_every_cell():
    """A bare `escapeHtml(` anywhere in renderTable (e.g. only on the header
    label or the empty-state message) would satisfy a loose substring check
    without the per-cell value ever being escaped. Require the call site
    that wraps the computed cell value itself."""
    block = _fn_block(_strip_comments(_src("table.js")), "export function renderTable")
    assert re.search(r"escapeHtml\s*\(\s*shown\s*\)", block), (
        "each cell's computed value (`shown`) must be passed through escapeHtml"
    )


def test_table_restores_focus_to_the_sorted_header():
    """innerHTML replacement drops the focused th out of the document, so a
    keyboard user sorting a column loses their place on the next Tab and
    never hears the still-focused header's aria-sort change. renderTable
    must put focus back on the header that was activated."""
    src = _strip_comments(_src("table.js"))
    block = _fn_block(src, "export function renderTable")
    assert ".focus()" in block, (
        "renderTable must call .focus() to restore focus after re-rendering"
    )
    assert re.search(r"pendingFocus\.set\(", src), (
        "the header activation handler must record which header to refocus"
    )
    assert re.search(r"pendingFocus\.(get|delete)\(", block), (
        "renderTable must read back the recorded header to refocus"
    )
    # The recorded key must be looked up against the actually-rendered
    # header, not just checked for truthiness - otherwise a stale/blank key
    # would silently no-op instead of restoring focus.
    assert re.search(r"data-sort-key=.{0,4}\+\s*CSS\.escape\(", block), (
        "focus must be restored via the header's data-sort-key, escaped like the render path"
    )


def test_table_sets_no_fixed_height():
    """A height on the table is what clipped four tables mid-sentence."""
    src = _strip_comments(_src("table.js"))
    assert not re.search(r"style=[^>]*[^-]height\s*:", src)


def test_bespoke_table_renderers_are_gone():
    """Spec 9.3 and 10.4: table.js REPLACES these, it does not sit beside them."""
    for name in ("views/today.js", "views/progress.js"):
        src = _strip_comments(_src(name))
        assert "function renderSimpleTable" not in src, f"{name} still has renderSimpleTable"
        assert "function renderCategoryTable" not in src, f"{name} still has renderCategoryTable"
        assert "renderTable" in src, f"{name} must use table.js"


def test_sort_rows_compares_numeric_strings_numerically():
    """'10' must not sort before '9'. Task 3's facts table has numeric columns."""
    src = _strip_comments(_src("table.js"))
    block = _fn_block(src, "export function sortRows")
    assert "Number(" in block and "isNaN" in block.replace("Number.isNaN", "isNaN"), (
        "sortRows must coerce numeric strings before comparing"
    )


# --- Task 3: the Explore facts table -------------------------------------

def _explore_column(src, key):
    """Slice the single COLUMNS entry for one column key, e.g. 'isKnown'."""
    marker = "key: '" + key + "'"
    start = src.index(marker)
    end = src.index("},", start)
    return src[start:end]


def test_explore_known_and_favorite_render_as_a_word_not_colour_or_icon():
    """Spec 4.5: never convey isKnown/isFavorite by colour or icon alone."""
    src = _strip_comments(_src("views/explore.js"))
    for key in ("isKnown", "isFavorite"):
        block = _explore_column(src, key)
        assert "'Yes'" in block or '"Yes"' in block, (
            f"{key} must format to the word Yes, found: {block!r}"
        )
        assert "token(" not in block and "icon" not in block.lower(), (
            f"{key} must not render as a colour or icon"
        )


def test_explore_uses_render_table():
    """A bare `import { renderTable }` line alone would satisfy a loose
    substring check without ever calling it. Strip imports and require a
    call site."""
    src = _strip_comments(_src("views/explore.js"))
    src = re.sub(r"(?m)^\s*import\b.*$", "", src)
    assert re.search(r"renderTable\s*\(", src), (
        "views/explore.js must call renderTable(...), not just import it"
    )


def test_explore_search_is_debounced_and_cancels_the_previous_timer():
    """A `setTimeout` with no matching `clearTimeout` fires once per
    keystroke instead of once ~250ms after the user stops typing."""
    src = _strip_comments(_src("views/explore.js"))
    assert re.search(r"setTimeout\(\s*\(\s*\)\s*=>\s*\{[\s\S]*?\}\s*,\s*250\s*\)", src), (
        "search input must be debounced by ~250ms"
    )
    assert "clearTimeout(" in src, (
        "the previous pending search timer must be cancelled, not left to also fire"
    )


def _block_between(src, start_marker, end_marker):
    start = src.index(start_marker)
    end = src.index(end_marker, start + len(start_marker))
    return src[start:end]


def test_explore_filters_and_sort_reset_the_page():
    """Sorting or filtering a table whose current page no longer exists
    under the new order/results must not be allowed to happen silently.

    A bare count of `state.page = 0` occurrences across the whole file can
    be satisfied by unrelated resets (e.g. the past-the-end guard) while one
    specific handler quietly stops resetting the page - so each handler's
    own block is sliced and checked individually.
    """
    src = _strip_comments(_src("views/explore.js"))

    search_block = _block_between(src, "searchTimer = setTimeout(", "250)")
    assert "state.page = 0" in search_block, "the search handler must reset state.page"

    category_block = _block_between(
        src, "category.addEventListener('change', () => {", "});")
    assert "state.page = 0" in category_block, "the category handler must reset state.page"

    status_block = _block_between(
        src, "status.addEventListener('change', () => {", "});")
    assert "state.page = 0" in status_block, "the status handler must reset state.page"

    sort_block = _block_between(src, "onSort: (key, dir) => {", "page:")
    assert "state.page = 0" in sort_block, "the onSort handler must reset state.page"


def test_explore_guards_against_the_past_the_end_page():
    """Task 2's review: a page beyond the last returns rows: [] with total
    unchanged. Explore must detect that and reset to page 0 exactly once,
    not loop."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadFacts")
    assert "rows.length === 0" in block, (
        "loadFacts must check for an empty page of rows"
    )
    assert "state.page > 0" in block, (
        "the empty-page check must be guarded by state.page > 0 so it cannot loop forever"
    )
    assert "state.page = 0" in block


def test_explore_failed_fetch_renders_a_visible_empty_state():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadFacts")
    assert "catch" in block
    catch_body = block[block.index("catch"):]
    assert "empty-state" in catch_body, (
        "a failed fetch must render a visible empty state, not a blank panel"
    )


def test_explore_stale_rejection_does_not_clobber_a_newer_render():
    """The staleness check ran only after the try/catch, so a late rejection
    from an old request painted 'Could not load facts.' over a table a newer,
    successful request had already rendered. The seq check must be the first
    thing the catch block does, before it touches the DOM."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadFacts")
    catch_start = block.index("catch")
    catch_open = block.index("{", catch_start)
    empty_state_pos = block.index("empty-state", catch_open)
    catch_body_before_render = block[catch_open:empty_state_pos]
    assert re.search(r"seq\s*!==\s*requestSeq", catch_body_before_render), (
        "loadFacts' catch block must discard a stale rejection (seq !== requestSeq) "
        "before it renders anything, not only after the try/catch"
    )


def test_sessions_stale_rejection_does_not_clobber_a_newer_render():
    """loadSessions had no staleness guard at all - any rapid re-trigger (a
    429 from the per-second route limit is one keystroke away) could let an
    old rejection blank a table a newer request already rendered."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadSessions")
    assert re.search(r"\+\+\s*\w*[Ss]eq\b|\w*[Ss]eq\w*\s*\+\+", block), (
        "loadSessions must track its own request sequence number"
    )
    catch_start = block.index("catch")
    catch_open = block.index("{", catch_start)
    empty_state_pos = block.index("empty-state", catch_open)
    catch_body_before_render = block[catch_open:empty_state_pos]
    assert re.search(r"seq\s*!==\s*\w*[Ss]eq\w*", catch_body_before_render), (
        "loadSessions' catch block must discard a stale rejection before rendering"
    )


def test_explore_populates_categories_only_once():
    """Re-populating the <select> on every fetch would reset whatever the
    user currently has selected mid-typing."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function populateCategories")
    assert re.search(r"if\s*\(\s*categoriesPopulated\s*\)\s*return", block), (
        "populateCategories must guard against running more than once"
    )
    assert "categoriesPopulated = true" in block


# --- Task 4: the Explore sessions table -----------------------------------

def test_sessions_timed_out_renders_as_a_word_not_colour_or_icon():
    """Spec 4.5: never convey timedOut by colour or icon alone."""
    src = _strip_comments(_src("views/explore.js"))
    block = _explore_column(src, 'timedOut')
    assert "'Yes'" in block or '"Yes"' in block, (
        f"timedOut must format to the word Yes, found: {block!r}"
    )
    assert "token(" not in block and "icon" not in block.lower(), (
        "timedOut must not render as a colour or icon"
    )


def test_sessions_duration_formats_as_minutes_and_seconds():
    src = _strip_comments(_src("views/explore.js"))
    block = _explore_column(src, 'durationSeconds')
    assert "'m '" in block or '"m "' in block, (
        "durationSeconds must format with a minutes unit"
    )
    assert "'s'" in block or '"s"' in block, (
        "durationSeconds must format with a seconds unit"
    )


def test_sessions_table_is_sorted_client_side_with_sort_rows():
    """The sessions endpoint returns a bounded, unsorted-by-request list
    (Task 4's brief: 'Client-side sortable via sortRows, since the row count
    is bounded'). A bare `import { sortRows }` would satisfy a loose
    substring check without ever calling it against the sessions data."""
    src = _strip_comments(_src("views/explore.js"))
    src_no_imports = re.sub(r"(?m)^\s*import\b.*$", "", src)
    assert re.search(r"sortRows\s*\(\s*sessionsData", src_no_imports), (
        "the sessions table must be sorted client-side via sortRows(sessionsData, ...)"
    )


def test_sessions_table_onsort_re_renders_without_refetching():
    """A client-side sort must re-render from the already-fetched data, not
    hit the network again - the whole point of sorting client-side. Checking
    only for a literal `fetchJson` call is too weak: a handler that calls
    `loadSessions()` (which itself fetches) would slip through that check
    while still re-hitting the network on every header click."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderSessionsTable")
    assert "onSort" in block
    sort_handler = block[block.index("onSort"):]
    handler_body = sort_handler.split("},")[0]
    assert "fetchJson" not in handler_body, (
        "the sessions onSort handler must not re-fetch from the network"
    )
    assert "loadSessions(" not in handler_body, (
        "the sessions onSort handler must not call loadSessions() - that "
        "would re-fetch instead of re-rendering the already-fetched data"
    )
    assert "renderSessionsTable(" in handler_body, (
        "the sessions onSort handler must re-render from sessionsData"
    )


def test_render_explore_loads_both_facts_and_sessions():
    """Task 3 wired only loadFacts(); Task 4 adds the sessions panel. If
    renderExplore() stops awaiting loadSessions(), the panel goes stale on
    every view switch since nothing else calls it."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "export function renderExplore")
    assert "loadFacts" in block
    assert "loadSessions" in block


def test_sessions_failed_fetch_renders_a_visible_empty_state():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadSessions")
    assert "catch" in block
    catch_body = block[block.index("catch"):]
    assert "empty-state" in catch_body, (
        "a failed sessions fetch must render a visible empty state, not a blank panel"
    )


# --- Task 5: timing, actions and questions panels --------------------------

def test_timing_chart_uses_chart_frame_not_a_bare_canvas():
    """Spec: every <canvas> goes through chartFrame() - never a bare canvas."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderTimingChart")
    assert "chartFrame(" in block
    assert "<canvas" not in block, "must not hand-write a bare <canvas> tag"


def test_timing_chart_caps_at_six_categories_and_notes_the_cap():
    """Spec 4.3/5: the categorical ramp caps at 6; anything beyond that is
    sorted out, and the panel must say so rather than silently truncating."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderTimingChart")
    assert "CATEGORICAL_CAP" in block, (
        "the cap must be the shared CATEGORICAL_CAP constant, not a re-typed 6"
    )
    assert "panel-note" in block, (
        "exceeding the cap must be noted in the panel, not hidden"
    )


def test_timing_chart_bar_labels_carry_their_sample_size():
    """Fix round 1, finding 3: a category with 9 observations must not
    visually outrank one with hundreds just because its average happens to
    be higher. Filtering low-sample categories out is worse (a reader cannot
    tell 'excluded' from 'doesn't exist'), so the sample size rides on the
    bar label itself, not just the hidden fallback table."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderTimingChart")
    assert re.search(r"c\.category\s*\+\s*['\"]\s*\(n=['\"]\s*\+\s*c\.samples", block), (
        "each bar's label must include its sample count as '(n=X)'"
    )


def test_timing_chart_dataset_carries_factdari_token():
    """A single-colour dataset must carry factdariToken so a theme change
    restyles it (charts.js's restyleAllCharts only rewrites tokened sets)."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderTimingChart")
    assert "factdariToken:" in block


def test_timing_chart_bars_are_not_rotated():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderTimingChart")
    assert "maxRotation: 0" in block


def test_actions_render_as_a_kpi_strip_with_three_numbers():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderActions")
    assert "actions.add" in block
    assert "actions.edit" in block
    assert "actions.delete" in block
    # The tile markup lives in kpi.js now (one copy, not five). What this
    # function still owns is that all three numbers reach a KPI strip.
    assert "renderKpiStrip('explore-actions'" in block, (
        "renderActions must render into the explore-actions strip"
    )
    assert block.count("count:") == 1 and "value: formatNumber(" in block, (
        "each action tile must carry both its formatted value and its count-up target"
    )


def test_questions_chart_uses_chart_frame_not_a_bare_canvas():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderQuestionsChart")
    assert "chartFrame(" in block
    assert "<canvas" not in block


def test_questions_chart_has_two_datasets_each_carrying_factdari_token():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderQuestionsChart")
    assert block.count("factdariToken:") == 2, (
        "both the generated and shown series must carry factdariToken"
    )


def test_questions_chart_axis_has_no_rotation_and_autoskip():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderQuestionsChart")
    assert "maxRotation: 0" in block
    assert "autoSkip: true" in block


def test_render_explore_loads_timing_too():
    """Task 5 adds a third data source; if renderExplore() stops awaiting
    loadTiming(), the timing/actions/questions panels go stale."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "export function renderExplore")
    assert "loadTiming" in block


def test_timing_failed_fetch_renders_a_visible_empty_state():
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "async function loadTiming")
    assert "catch" in block
    catch_body = block[block.index("catch"):]
    assert "empty-state" in catch_body, (
        "a failed timing fetch must render a visible empty state, not a blank panel"
    )


def test_reading_summary_reports_null_average_as_a_dash_not_zero():
    """Spec 5: an average over zero samples must read as 'no data', not 0 -
    reporting 0 would look like 'people read instantly'. All three tiles
    (fact, question and AI-explanation reading time) must guard
    independently - a bare single count of `=== null` would pass even if
    only one tile were fixed."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderReadingSummary")
    assert block.count("=== null") == 3, (
        "the fact, question and AI reading-time tiles must each guard against null"
    )
    assert "samples" in block, "the sample count must be shown alongside the average"


def test_reading_summary_includes_the_ai_explanation_tile():
    """Spec 2.4/2.3: AI explanation reading time is folded into this panel
    (Task 1 of Phase 6), labelled distinctly from the fact/question tiles
    the panel already had."""
    src = _strip_comments(_src("views/explore.js"))
    block = _fn_block(src, "function renderReadingSummary")
    assert "aiAvgSeconds" in block
    assert "aiSamples" in block
    assert "AI explanation" in block


# --- Phase 6 Task 3: the AI view -------------------------------------------

def test_ai_view_formats_currency_at_four_decimals():
    """Per-call OpenRouter costs are fractions of a cent; 2dp renders them
    all as 0.00 (spec 7, Phase 1 finding).

    A whole-file `"formatCurrency" in src` check is satisfied by the import
    line alone (`import { ... formatCurrency } from '../format.js'`) - a
    mutant that replaces every `formatCurrency(` call site with `String(`
    would leave the import untouched and stay green, while every cost in
    the view renders unformatted - the exact Phase 1 defect this test's
    docstring cites. Count call sites (the `(` distinguishes a call from
    the bare identifier in the import) instead of checking the identifier
    is merely mentioned somewhere in the file."""
    src = _strip_comments(_src("views/ai.js"))
    calls = src.count("formatCurrency(")
    assert calls == 7, (
        f"expected 7 formatCurrency call sites in views/ai.js, found {calls}. "
        "An exact count is deliberate: a >= threshold lets a partial regression "
        "drop individual costs to unformatted output while still passing."
    )


def test_ai_view_routes_all_database_content_through_an_escaping_renderer():
    """views/ai.js no longer calls escapeHtml itself - every string it shows
    that came from the database now goes through renderTable() or kpiTile(),
    both of which escape. So the property to hold is that ai.js has no OTHER
    sink: each innerHTML assignment must be a literal, a chartFrame() call, or
    one of those two renderers. A bare `escapeHtml(` check would now pass on
    a single leftover call while a new unescaped interpolation sat beside it.
    """
    src = _strip_comments(_src("views/ai.js"))
    for match in re.finditer(r"innerHTML\s*=\s*", src):
        # Read to the end of the assignment (the next line ending in ';' at
        # statement level is close enough for these short expressions).
        tail = src[match.end():]
        stmt = tail[:tail.index(";")] if ";" in tail else tail
        interpolates_data = re.search(r"\+\s*(?!')[A-Za-z_$][\w$.]*", stmt)
        if not interpolates_data:
            continue
        assert ("chartFrame(" in stmt or "kpiTile(" in stmt
                or "escapeHtml(" in stmt), (
            "unescaped database content reaches innerHTML in views/ai.js: "
            + stmt[:120]
        )


def test_the_shared_kpi_tile_escapes_every_field_it_renders():
    """kpi.js is now the single sink five views feed labels, values and deltas
    into - several of which are category names straight out of the database."""
    src = _strip_comments(_src("kpi.js"))
    block = _fn_block(src, "export function kpiTile")
    for field in ("label", "value", "delta"):
        assert re.search(r"escapeHtml\(\s*(String\(\s*)?" + field, block), (
            f"kpiTile does not escape {field}"
        )


def test_ai_cost_chart_datasets_carry_their_token():
    """Without factdariToken a dataset keeps its construction-time colour
    through a theme toggle.

    A whole-file `src.count("factdariToken") >= 2` check is satisfied by
    the file's three tags total (2 in renderCostChart's Cost/Tokens
    datasets + 1 in renderCategoryChart's Cost dataset) - so a mutant that
    strips the Cost series' own tag inside renderCostChart still leaves the
    file-wide count at 2 (via renderCostChart's remaining Tokens tag plus
    renderCategoryChart's tag) and stays green, while the Cost line itself
    keeps its construction-time colour through a theme toggle. Scope the
    window to renderCostChart and require both of its own tags there."""
    src = _strip_comments(_src("views/ai.js"))
    block = _fn_block(src, "function renderCostChart")
    assert block.count("factdariToken") >= 2, (
        "both the Cost and Tokens series in renderCostChart must be tagged"
    )


def test_ai_view_shows_an_error_state_across_all_panels():
    """A failed fetch must leave no panel silently blank (spec 9 recorded
    Today failing this: one message, four empty panels).

    A whole-file substring check for only two of the seven ids
    showAiLoadError clears is satisfied by the ordinary render functions
    (renderAiKpis, renderRecentTable) that reference those same two ids
    regardless of whether the error path covers them, and it leaves the
    other five ids (ai-cost, ai-operations, ai-category-chart, ai-category,
    ai-latency) unchecked entirely - a mutant dropping any of those five
    from showAiLoadError's own list would pass undetected. Scope to the
    function body and check the full set.

    A bare `container in block` check has its own substring trap: 'ai-category'
    is itself a substring of 'ai-category-chart', so a mutant that drops
    'ai-category' from the id array (while 'ai-category-chart' stays) would
    still pass a bare substring check. Match the quoted literal instead so a
    dropped id cannot hide behind a sibling id that contains it.
    """
    block = _fn_block(_strip_comments(_src("views/ai.js")), "export function showAiLoadError")
    for container in ("ai-kpis", "ai-cost", "ai-operations", "ai-category-chart",
                      "ai-category", "ai-latency", "ai-recent"):
        assert "'" + container + "'" in block, f"showAiLoadError does not clear {container}"
    assert "empty-state" in block
