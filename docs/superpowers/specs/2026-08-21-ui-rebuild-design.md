# FactDari UI/UX Rebuild — Design Specification

**Date:** 2026-08-21
**Status:** Approved, ready for implementation planning
**Supersedes:** `2026-08-21-factdari-design-system-design.md` (the Swiss-minimal token system on `feat/design-system`)

---

## 1. Purpose

Rebuild the FactDari analytics dashboard and desktop widget from scratch against a single new design system. This is a total replacement of the visual language, information architecture, component set and token pipeline — not a refinement of the existing one.

### Why

The current dashboard was built by accumulation. A live audit of the running app found:

| Defect | Measurement |
|---|---|
| Information overload | 7 tabs, 56 sections, 35 charts, 17 tables |
| Fold consumed by chrome | Level bar + 11 stat cards = ~500px before content, on every tab; tab bar pushed below the fold |
| Own chart rules violated | Console logs `10 series exceeds the 6-colour cap` — 10 times |
| Colour collisions | Category Distribution renders 16 pie slices; Technology and DIY receive the identical blue |
| Low data-ink ratio | 30-day heatmap draws 720 cells to show 2 values |
| Tables clip mid-sentence | 4 tables cut rows inside a fixed-height container |
| Broken heading hierarchy | 58 `h3`, zero `h2`, one `h1` |
| Unnamed charts | 35 `<canvas>` elements, none with `aria-label` or `role` |
| Landmark pollution | 0 `<main>`; 56 `<header>` elements |
| Mobile unusable | Tab strip overflows 674px into 468px with no scroll affordance; heatmap overflows viewport |
| Emoji as icons | 🔥⭐✅📖✏️🗑️➕👁📊 in stat cards; 🥇🥈🥉 inside table cells |
| Semantic colour misuse | Refresh button inherits the success green |

### Decisions taken

| Decision | Choice |
|---|---|
| Scope of visual change | Total blank slate — style, palette, type and token architecture all reconsidered |
| Surfaces | Dashboard **and** tkinter widget, against one shared token source |
| Jobs the dashboard serves | All four: daily check-in, long-term progress, data exploration, AI cost |
| Metric curation | Free rein to cut and merge |
| Shell | Left sidebar |
| Visual direction | Precision Console, borrowing warmth for achievement surfaces |
| Token source of truth | Neutral `tokens.json`, generating both CSS and Python |

---

## 2. Information architecture

Four views, matching the four jobs. **56 sections become 21.**

| View | Sections |
|---|---|
| Today | 5 |
| Progress | 6 |
| Explore | 5 |
| AI | 5 |
| **Total** | **21** |

If a merged panel proves to be carrying two distinct questions during implementation — most likely the Explore timing panel, or AI's combined operation-and-category panel — it may split, landing the final count nearer 23. Splitting for clarity is permitted; re-adding a cut metric is not, without revisiting this spec.

### 2.1 Today — the check-in

| New section | Replaces |
|---|---|
| KPI strip: streak, reviewed today, known, level + XP | Level progress bar; 11 persistent stat cards |
| Review activity, 14 days | Reviews Per Day (last 30 days) |
| Due for refresh | Due for Refresh (Top 10) |
| Categories viewed today | Categories Viewed Today |
| **Unified activity feed** | Last 50 Card Reviews; Recent Session Actions; Recent Achievements; Recent Question Activity |

The KPI strip appears **only here**, not on every view.

### 2.2 Progress — am I learning?

| New section | Replaces |
|---|---|
| **Knowledge over time** with 7d / 30d / 6m / all selector | Knowledge Progress; Facts Known Over Time; Daily Learning Progress; Monthly Progress Overview |
| **Category mastery table** — facts, known, %, reviews, favourites, question coverage — plus sorted top-N bar | Category Distribution; Favorite Categories; Known Categories; Category Completion Rate; Category Reviews; Questions by Category; Question Coverage by Category |
| **Rhythm heatmap**, day × hour, lifetime | Weekly Review Pattern; Peak Review Hours; Peak Productivity Hours; Review Activity Heatmap |
| Learning velocity | Learning Velocity |
| Facts added | Facts Added Timeline |
| Achievements | Recent Achievements; achievement grid |

The category merge eliminates the 16-slice pie. The heatmap merge fixes the 720-cells-2-values problem by aggregating over lifetime rather than 30 days.

### 2.3 Explore — dig into it

| New section | Replaces |
|---|---|
| **Unified facts table** — search, sort, filter by category / status / coverage | Most Reviewed Facts; Least Reviewed Facts; Favorite Facts Random 10; Known Facts Random 10; Most Questioned Facts; Most Explained Facts |
| **Sessions table** — efficiency and timeout as columns | Recent Sessions; Session Efficiency Analysis; Session Timeout Analysis |
| Timing panel | Session Duration Distribution; Review Time Per Fact; Daily Session Duration Trend; Average Review Time by Category; Reading Time Distribution; Question Reading Time; AI Explanation Reading Time |
| Actions breakdown | Action Breakdown; Session Actions |
| Questions over time, series toggle | Questions Generated Over Time; Questions Shown Over Time |
| Recently refreshed | Becomes a filter on the facts table |

"Random 10" is deliberately removed. A random sample is not analysis; a searchable, sortable table does everything those six previews did without clipping rows.

### 2.4 AI — cost and usage

| New section | Replaces |
|---|---|
| KPI strip: cost, tokens, calls, avg latency | *(new)* |
| Cost over time, token toggle | AI Cost Over Time; AI Usage Trend; Token Usage Distribution |
| By operation and category | AI Usage by Operation Type; AI Usage by Category; Question Gen by Category |
| Latency and provider | API Latency Distribution; AI Provider Comparison |
| Recent AI usage log | *(kept as-is)* |
| AI explanation reading time | Folded into the Explore timing panel |

### 2.5 Invariants preserved

- **Deleted-fact policy split.** Aggregate KPIs continue to include rows where `FactID IS NULL`. Ranking and audit tables continue to filter them out. The Recent AI Usage Log keeps `COALESCE(f.Content, ai.FactContentSnapshot, 'Deleted Fact')`.
- **Profile scoping.** Every query filters by the active `ProfileID`.
- **`dbo.LondonNow()`** for all datetimes; no `GETDATE()`, no Python `date.today()` for streak comparisons.
- **Naive ISO datetimes** from Flask via `NaiveDatetimeJSONProvider`.
- **UK formats** — `DD-MM-YYYY` and `DD-MM-YYYY HH:MM:SS`, via `_to_uk_date_label` / `formatDate` / `formatDateTime`.
- **Level 100 gating** and the counter allowlist in `gamification.py` are untouched.
- **Question refresh lifecycle** — countdown 50, regenerate, reset — untouched.
- **OpenRouter cost** continues to come from `usage.cost` via `_actual_cost_from_usage()`.

---

## 3. Token system

### 3.1 Pipeline

```
tokens.json ──┬──> static/css/tokens.css      (CSS custom properties)
              └──> tokens_generated.py         (flat dict, read by config.py)
```

`scripts/build_tokens.py` becomes the generator. A test fails if generated artifacts drift from `tokens.json`. Generated files carry a DO-NOT-EDIT marker.

### 3.2 Palette

**Dark**

| Token | Value |
|---|---|
| `bg` | `#0A0C10` |
| `surface` | `#10141A` |
| `surface_sunken` | `#070910` |
| `border` | `#2B323E` |
| `border_strong` | `#39424F` |
| `text` | `#E4E8EE` |
| `text_secondary` | `#9BA5B4` |
| `text_muted` | `#7D8695` |
| `accent` | `#4C8DFF` |
| `success` | `#3FB950` |
| `warning` | `#D29922` |
| `danger` | `#F85149` |

**Light**

| Token | Value |
|---|---|
| `bg` / `surface` | `#FFFFFF` |
| `surface_sunken` | `#F7F8FA` |
| `border` | `#D5DAE2` |
| `border_strong` | `#AEB6C2` |
| `text` | `#14171C` |
| `text_secondary` | `#545C69` |
| `text_muted` | `#666E7B` |
| `accent` | `#1B5FD9` |
| `success` | `#177D33` |
| `warning` | `#8A5A00` |
| `danger` | `#CF222E` |

**Verified:** worst text pair across all three surfaces is **5.03:1 dark** and **4.84:1 light**. Both clear the 4.5:1 requirement.

### 3.3 Chart ramp

Capped at six, ordered so luminance alternates.

- **Dark:** `#4C8DFF` `#7EE787` `#C08A2E` `#F5A9C8` `#A371F7` `#56D4DD`
- **Light:** `#1B5FD9` `#4A9E5C` `#7A4E00` `#C4547F` `#6B34B8` `#12839E`

**Verified:** worst fill contrast **3.31:1** (requirement 3:1). Worst *adjacent* pair **1.65:1 dark / 1.69:1 light**, up from 1.01 in the first draft — adjacent series stay distinguishable in greyscale and under colour vision deficiency.

**Known limitation:** the worst *non-adjacent* pair (index 3 vs 5, pink vs cyan) is 1.03:1 and could read alike in greyscale. Accepted trade — a luminance-monotonic ramp would cost hue variety. Mitigated by the six-colour cap, series ordering, and the rule that colour never carries meaning alone.

### 3.4 Hairlines

Precision Console has no shadows and no card fills, so the 1px rule is the only separation mechanism. Borders are tuned to **1.43:1 dark and 1.40:1 light** against their surface, up from 1.17:1.

### 3.5 Type and density

- **Archivo** for UI text; **IBM Plex Mono** for all numerals, using tabular figures so digits do not jitter on refresh and columns align.
- Both are already self-hosted in `static/fonts/`. No new network dependency; the offline-safety work carries forward.
- Type scale: `11 / 12 / 13 / 15 / 19 / 25`.
- Spacing scale: `4 / 8 / 12 / 16 / 24 / 32`.
- Radius: `0`. Shadows: none.
- Density: dashboard tier — 8–12px padding.

### 3.6 Widget

`config.py` reads `tokens_generated.py` in place of `design_tokens.py`. The widget stays dark-first — it is a frameless always-on-top overlay where a light theme would glare — but draws from the same verified palette.

---

## 4. Components

### 4.1 Inventory

`AppShell` · `SidebarNav` · `PageHeader` · `KpiStrip` / `KpiCell` · `Panel` · `DataTable` · `ActivityFeed` · `ChartFrame` · `RangeSelector` · `Badge` · `EmptyState` · `Icon`

All 26 sections are instances of `Panel` — title, optional note, expand affordance, body slot.

### 4.2 Icons

A generated Lucide SVG sprite, referenced as `<svg><use href="#icon-flame">`. Decorative icons carry `aria-hidden="true"`; icon-only buttons carry `aria-label`. This removes every emoji from stat cards and table cells. Medal emoji become a rank column with a numeral, which also retires the medal-contrast tuning.

### 4.3 Chart rules

- **Maximum 6 series.** Beyond that: sorted horizontal bar with direct labels, or top-5 plus "Other". Enforced by test, not a console warning.
- **Pie/donut only at ≤5 slices.** Category Distribution becomes a sorted bar.
- **Every canvas** carries `role="img"` and an `aria-label` summarising the data, plus a visually-hidden table fallback.
- **No rotated axis labels.** Thin ticks instead.
- **Empty states** rather than empty grids.
- Chart.js reads CSS custom properties at paint via `token()`, and re-reads on theme change.
- Chart bar radius stays 0.

### 4.4 DataTable

- Rows wrap or truncate with ellipsis and a `title` attribute — never sliced mid-line by a fixed-height container.
- Sticky header; `aria-sort`; headers sortable by keyboard via Enter/Space.
- Search and category filter; pagination beyond 50 rows.
- Own `overflow-x` container so the page never scrolls horizontally.
- Zebra banding via `surface_sunken`, necessary because there are no card fills.

### 4.5 Accessibility contract

- One `h1`; `h2` per view; `h3` per panel. No `h3` without an ancestor `h2`.
- Exactly one `<main>`. `<nav aria-label="Sections">`. Panel headers are `<div>`, not `<header>`.
- Visible focus ring — 2px accent with offset — on every interactive element.
- Touch targets ≥ 44 × 44px with ≥ 8px spacing.
- No information conveyed by colour alone.

### 4.6 Achievement surfaces

The one place the otherwise instrument-like shell warms up. Achievement, XP and level-unlock states use `warning` amber as their accent instead of the blue `accent`, and unlocked achievement tiles use `surface_sunken` as a fill — the only fill in the system. Everything else about them (radius 0, no shadow, 1px rules) is unchanged, so the warmth reads as semantic rather than decorative. Rank in tables is a numeral in a rank column, never a medal.

### 4.7 Motion

Subtle tier. 150–200ms on hover and state change. No entrance animation on charts — it delays data for decoration. View switches are instant, replacing the current fadeIn. `prefers-reduced-motion: reduce` drops all durations to 0ms.

### 4.8 Responsive

Breakpoints 375 / 768 / 1024 / 1440.

- Sidebar becomes a 4-item bottom bar below 900px (within the ≤5 bottom-nav limit).
- KPI strip 4-up → 2-up.
- Panels 2-up → 1-up.
- Tables scroll inside their own container.
- No horizontal page scroll at any breakpoint.

---

## 5. Technical architecture

### 5.1 Backend

`/api/chart-data` is replaced by per-view endpoints:

| Endpoint | Serves |
|---|---|
| `/api/today` | Today view |
| `/api/progress?range=` | Progress view |
| `/api/explore/facts?search=&category=&sort=&page=` | Facts table |
| `/api/explore/sessions` | Sessions table |
| `/api/ai?range=` | AI view |

Search, sort and pagination execute **in SQL**. CSRF and Flask-Limiter behaviour is unchanged; the limiter stays disabled in tests via the autouse fixture.

### 5.2 Frontend

```
static/css/   tokens.css (generated) · base.css · components.css
static/js/    app.js · api.js · charts.js · table.js
              views/{today,progress,explore,ai}.js
```

Replaces the single 4,120-line `analytics.js` and 2,439-line `analytics.css`.

### 5.3 Testing

**Re-pointed at the new source (52 tests, rules retained):**

| File | Count | Disposition |
|---|---|---|
| `test_design_tokens.py` | 10 | Re-point at `tokens.json`; every rule still applies |
| `test_build_tokens.py` | 11 | Re-point at the new generator |
| `test_dashboard_css.py` | 11 | Unchanged in intent — no literal colours, no shadows, no radius |
| `test_dashboard_js.py` | 11 | Re-point at the new modules |
| `test_dashboard_assets.py` | 9 | Near-untouched — font resolution, cache-busting, `format()` keyword |

**Rewritten:** `test_analytics.py` (32) against the new endpoints.
**Token references updated:** `test_config.py` (66), `test_factdari.py` (58).

**New tests, each pinning a measured defect:**

- Chart series cap is a test failure, not a console warning
- No `h3` without an ancestor `h2`
- Every `<canvas>` has an accessible name
- Exactly one `<main>`; no `<header>` inside panels
- No emoji in template or JS source

**Known gap:** responsive checks (no horizontal scroll at 375/768/1024/1440) cannot run in pytest without a browser. They will be verified manually via the chrome-devtools MCP with measurements reported, and will not enter the automated suite unless a Node dependency is committed.

### 5.4 Sequencing

Six phases on a new branch off `feat/design-system`, each independently verifiable:

1. **Tokens** — `tokens.json`, generator, re-pointed token tests
2. **Shell** — AppShell, SidebarNav, PageHeader, theme, base + component CSS
3. **Today** — KPI strip, activity feed, `/api/today`
4. **Progress** — knowledge-over-time, category mastery, rhythm heatmap, achievements
5. **Explore** — facts table, sessions table, timing panel
6. **AI** — cost view, usage log; then the widget restyle via `config.py`

Old routes continue serving until the final phase.

### 5.5 Scale

Approximately 2,000 lines of template, 4,100 of JS and 2,400 of CSS replaced, plus 52 tests re-pointed and the widget's colour references moved. Several sessions of work.

---

## 6. Out of scope

- Command palette (⌘K). The sidebar shell can accept it later.
- Any change to the review algorithm, XP curve, streak rules or question lifecycle.
- Exposing the Flask app beyond local use.
- Light theme for the desktop widget.

---

## 7. Carried forward from Phase 1

Phase 1 (tokens) is complete. These items were discovered during its execution and review, verified, and deliberately deferred. They are Phase 2+ work.

### 7.1 Widget button text fails AA on every filled control — Phase 6

`factdari.py` paints `fg=INK` (`#E4E8EE`) directly on filled backgrounds. Measured against the new dark palette:

| Fill | Ratio | Status |
|---|---|---|
| `accent` `#4C8DFF` | 2.60:1 | below AA |
| `success` `#3FB950` | 2.07:1 | below AA |
| `danger` `#F85149` | 2.73:1 | below AA |
| `warning` `#D29922` | 2.05:1 | below AA |

Pre-existing, and Phase 1 improved it — `accent` measured 1.82:1 under the old palette. But it is not fixed, and the passing `test_accent_ink_readable_on_accent` misleadingly reads as coverage of this: `accent_ink` is verified by test yet never exposed through `config.UI_CONFIG`, so no widget code can use it.

**The fix is already available.** `accent_ink` `#06121F` clears AA on all four fills: accent 5.89:1, success 7.42:1, danger 5.62:1, warning 7.47:1. Phase 6 should expose it as an `on_fill` ink in `UI_CONFIG` and route every `fg=` on a filled control through it, then add a test asserting the pairing for all four roles — not just accent.

### 7.2 Remove the Phase 1 xfail marker — Phase 2

`tests/test_dashboard_css.py::test_every_referenced_token_is_defined` is marked `@pytest.mark.xfail(..., strict=False)` because `static/css/analytics.css` still references the pre-rename vocabulary (`--ground`, `--ink`, `--ink-2`, `--ink-muted`, `--rule`, `--accent-quiet`, `--medal-gold`, `--medal-silver`, `--medal-bronze`, `--card-padding-comfortable`). When Phase 2 rebuilds the stylesheet, **delete the marker** — leaving it would silence a real typo check.

### 7.3 Unblock `--text-secondary` — Phase 2

The same file's `test_no_stale_token_names` lists `--text-secondary` as a *forbidden* legacy name, but it is a *legitimate* token in the new vocabulary. Inert today (`analytics.css` references it zero times). Remove it from that blocklist the first time Phase 2's stylesheet uses it, or the failure message will confusingly report a valid token as stale.

### 7.4 Minor, optional

- `render_python()` in `scripts/build_tokens.py` uses `json.dumps`, so a future boolean or null value in `tokens.json` would emit `true`/`null` into Python. It fails loudly at import (`NameError`), not silently, so a guard is optional.
- Light `border` `#D5DAE2` measures 1.4041 against the 1.4 hairline floor — 0.004 of headroom. Any nudge to that value fails the test.
- `pytest-html` is not installed in `FactDari-venv`, so the bare `pytest` command fails on `--html`. Either install it or use `pytest -o addopts=""`.

---

## 8. Carried forward from Phase 2

Phase 2 (shell) is complete: the dashboard renders again in the Precision Console direction with four hash-driven views, and shows no data by design. These items were found during its execution and review, verified, and deferred.

### 8.1 `restyleAllCharts` needs a per-chart guard — Phase 3, before the first chart is registered

`static/js/charts.js` gained a registry so a theme change can restyle already-constructed charts (`Chart.defaults` does not propagate to existing instances). But `restyleAllCharts` calls `categoricalRamp(set.backgroundColor.length)` unguarded, and `categoricalRamp` **throws** above the six-colour cap. There are no call sites yet, so nothing breaks today. The moment Phase 3 registers a chart whose dataset carries more than six array colours, every subsequent theme toggle throws inside a `document` event listener — and because `registry.forEach` has no per-chart `try`/`catch`, one bad dataset aborts restyling for **all** other charts.

Add a per-chart guard before wiring the first real chart:

```javascript
registry.forEach((chart, key) => {
  if (!chart || !chart.config) return;
  try {
    (chart.data.datasets || []).forEach((set) => {
      if (Array.isArray(set.backgroundColor)) {
        set.backgroundColor = categoricalRamp(set.backgroundColor.length);
      }
    });
    chart.update('none');
  } catch (err) {
    console.error('FactDari: could not restyle chart', key, err);
  }
});
```

The cap itself must stay a hard error at chart-construction time — the guard is only so one offender cannot silently break the rest.

### 8.2 Verification lesson — restart Flask before trusting the browser

`analytics_factdari.py` runs with `TEMPLATES_AUTO_RELOAD` off outside debug mode, so a running server keeps serving the Jinja template it first compiled. During Phase 2 this produced two consecutive false observations — a fix was reported as not applied when it had been. Compounding it, navigating between `#a` and `#b` is a same-document navigation and does not reload the DOM at all.

After any template change: **restart the Flask process, then hard-reload** (`ignoreCache`). This is the same root cause as the earlier "unstyled dashboard" incident.

### 8.3 Minor, optional

- `static/img/icons.svg` is the only asset without a `?v=` cache-busting stamp, and `test_asset_links_are_cache_busted` does not cover it. A stale sprite after Phase 3 adds a symbol renders an empty box.
- The narrow-screen `.sidebar-brand` visually-hidden block in `components.css` duplicates `.visually-hidden` in `base.css`; nothing keeps them in sync.
- `test_tooltips_are_token_driven_and_square` asserts `cornerRadius` but not `borderWidth`.
- Spec §4.8 names 375/768/1024/1440; `components.css` has a single 900px breakpoint. Adequate for an empty shell, revisit when KPI values land.
- Spec §4.5's "≥8px spacing between targets" is not met by `.sidebar-nav` (2px) or the bottom bar (0) — segmented-control convention, but untested.
- `format.js` is currently imported by nothing, so only text-level tests exercise it until Phase 3.

---

## 9. Carried forward from Phase 3

Phase 3 (Today) is complete: `/api/today` serves real data and the Today view renders a KPI strip, a 14-day activity chart, a unified activity feed and two panels. These items were found during its review, verified, and deferred.

### 9.1 Two definitions of "streak" now coexist — decide before Progress ships one

`/api/today` reads `GamificationProfile.CurrentStreak`, which `gamification.daily_checkin()` advances on **check-in**. `/api/chart-data` still ships `calculate_review_streak()`, which derives a streak from **`FactLogs.ReviewDate`**. They disagree whenever the widget is opened without a review, or a review happens without a check-in.

Nothing is wrong today because only one is displayed. Phase 4's Progress view is likely to surface a streak too, and two different numbers labelled "streak" in one app is a defect. **Pick one definition before Phase 4 renders it**, and make the other either agree or disappear.

### 9.2 `ChartFrame` is still missing — Phase 4 needs it

Spec §4.1 lists `ChartFrame`; Phase 3 drew its chart directly into `.panel-body`, which sets no height, while the chart uses `responsive: true` with `maintainAspectRatio: false`. That combination inside an auto-height parent is the classic resize feedback loop. It happens to settle here because the canvas carries a `height` attribute.

Phase 4 adds a heatmap and a range-selector chart. Build `ChartFrame` with an explicit bounded height rather than relying on that accident.

### 9.3 `renderSimpleTable` is a temporary — Phase 5 must delete it, not extend it

`views/today.js` has a minimal table renderer with none of spec §4.4's sticky header, `aria-sort`, zebra banding or keyboard sorting. It exists because Today's two panels are fixed top-10 orderings. When Phase 5 builds the real `table.js`, replace this function rather than growing it.

### 9.4 Minor, optional

- **Asymmetric error handling in `today_data`.** The `one()` helper guards three KPI queries with `try`/`except pyodbc.Error`; the four `fetch_query` calls below it are bare. A transient failure on `GamificationProfile` alone renders "Level 1 · 0 / 100 XP" as though it were real data, with no error state.
- **`formatDate` parses date-only strings as UTC midnight** then reads local components. Inert in the UK (offset ≥ 0) but wrong for negative offsets. Phase 4's range-selector charts inherit it.
- **`invalidate()` in `views/today.js` is unused** — Refresh does a full page reload. Harmless, and a reasonable seam for Phase 5's soft re-render.
- **The JS tests are substring checks, not behavioural.** That is inherent to testing ES modules from pytest with no JS runtime. Controller browser verification is the behavioural gate and should stay that way through Phase 6.

---

## 10. Carried forward from Phase 4

Phase 4 (Progress) is complete. The streak question §9.1 raised is settled — review-derived across the app. These items were found during review, verified, and deferred.

### 10.1 Test-suite integrity — mutation-test every source-inspection test

**Five newly-added tests could not fail.** A reviewer proved it by injecting four real regressions simultaneously — deleting the `borderColor` re-resolution, deleting the heatmap's per-cell hidden count span, turning the heatmap `<table>` into a `<div>`, and stripping every `escapeHtml` call from `chart-frame.js` — and all 115 JS/CSS tests still passed. Every cause was the same shape: an identifier satisfied by a comment, an import line, a `<caption>`, or a neighbouring function that happened to fall inside the window.

All five are repaired and mutation-verified. **The standing rule for Phases 5–6: any test asserting on file contents must be mutation-tested before its task is marked complete** — break the thing it guards, confirm red, restore. Three separate instances of this failure mode have now occurred across Phases 2, 3 and 4. Asserting on source text is inherently weak; only mutation makes a green run mean anything.

### 10.2 Two "Reviews" definitions sit one panel apart — Phase 5

Category mastery's `Reviews` column is `SUM(ProfileFacts.PersonalReviewCount)` — every view including timed-out ones, active categories only. The Review rhythm heatmap immediately below counts `FactLogs` rows with `TimedOut = 0`, lifetime, all categories. They will not reconcile and nothing says so. Either align them or add a panel note. This is the same class as the "Reviewed today" defect §7 records — it keeps recurring because overlapping numbers are computed by separate queries.

### 10.3 Today's canvas is still not in a `ChartFrame` — Phase 5

`ChartFrame` genuinely breaks the resize feedback loop §9.2 described, but it is opt-in and Today was never retrofitted: `templates/analytics_factdari.html` still has a bare `<canvas height="120">` inside an auto-height `.panel-body` — the exact accident §9.2 named. Retrofit it, and prefer making `ChartFrame` the only way a chart gets created.

### 10.4 Phase 5 now has **two** bespoke table renderers to replace

§9.3 said Phase 5 must replace `renderSimpleTable` rather than extend it. Phase 4 added a second one, `renderCategoryTable` in `views/progress.js`. The mastery table is the one that most needs `aria-sort` and real sorting, so budget for both call sites.

### 10.5 Minor, optional

- **The knowledge chart's x-axis is categorical, listing only days that have data.** Range=ALL with 23 points spanning a year renders a January burst and an August trickle as evenly spaced. Zero-filling the window would also retire the "not enough data" special case §9 introduced.
- **It is titled "Knowledge over time" but plots per-day deltas**; the pre-rebuild chart drew a cumulative line. Consider cumulative, or retitle.
- **`chart_data`'s `knownFactsCount` still carries the unscoped query** that was fixed in `today_data` and again in the Progress series. Currently unconsumed, but a landmine for Phase 5 reuse.
- **Chart instances leak on tab re-visits.** Re-rendering replaces the canvas via `innerHTML`, so `Chart.getChart(canvas)` is always undefined and the old instance is never destroyed; `showView` calls `renderProgress()` on every visit. Harmless today (animation is off) — add `unregisterChart` plus a destroy on re-render.
- **The ~18-line London-date coercion block is duplicated verbatim** in `today_data` and `progress_data`. Phase 5's Explore ranges will want it a third time; extract it.
- **A `/api/progress` failure only messages `#progress-knowledge`**; the other four panels stay blank or stale.
- **The Progress KPI strip duplicates two Today tiles** (Review streak, Known). §2.1 says the strip appears only on Today and §2.2's IA lists none. Accept as a deviation or drop those two tiles.
- **The achievement grid from §2.2 is missing** — only the recent-unlocks feed shipped. That also leaves §4.6's "unlocked tiles use `surface_sunken`, the only fill in the system" unexercised.
- One repaired test keys on the `forEach` parameter name `set` in `charts.js`; a harmless rename would break it.

---

## 11. Carried forward from Phase 5

Phase 5 (Explore) is complete. `table.js` replaced both bespoke renderers, discharging §9.3 and §10.4, and eleven clipped top-10 previews are retired.

### 11.1 The mutation gate must cover behavioural tests, not just source-inspection ones

§10.1 required mutation-testing every test that asserts on **file contents**. That rule was followed, and it caught four weak tests mid-phase. But the final review found **three tests guarding the SQL-injection surface that could not fail** — and they were exempt, because they assert on an *echoed response field* rather than on source text.

Each asserted `payload['sort']` / `['page']` / `['pageSize']`, which are computed from the sanitised variable. The SQL could use a different one. Mutating `order_by` to interpolate the raw `sort` parameter left the whole suite green at 548 passed. The shipped code was always correct — a live penetration run with eleven payloads confirmed that — but nothing in CI held it there.

**The rule is now: any test whose docstring claims a property of code it does not directly read must be mutation-tested.** The working pattern, already in `tests/test_analytics.py`, is to spy `fetch_query` and assert on the query text and bound parameters. Six weak tests have now been found across Phases 2–5; three were written by me.

**A refinement from Ruling 10:** a test with two assertions needs **two separate mutations**. One half can otherwise hide behind the other — that is exactly how `test_category_query_filters_timed_out_and_active_categories` was recorded as passing its mutation while its `TimedOut` half was never exercised.

### 11.2 AI explanation reading time has no home — Phase 6 must resolve it first

§2.4 states it is "Folded into the Explore timing panel" and §2.3 lists it among that panel's replacements. `/api/explore/timing` returns fact and question reading times only; `AIUsageLogs.ReadingDurationSec` is never queried. Phase 6 therefore builds the AI view against a §2.4 table that has already delegated the metric away. Either add a third tile to `/api/explore/timing` — the reading-time summary takes it for free — or amend §2.4.

### 11.3 Two §2.3 facts-table filters are silently missing

§2.3 requires filtering by "category / status / **coverage**", and lists "Recently refreshed — becomes a filter on the facts table". `FACT_STATUSES` is `all/known/favorite/unseen`; there is no coverage filter, no recently-refreshed filter, and `Facts.QuestionsRefreshCountdown` is never read by the endpoint. "Most Explained Facts" is likewise named as replaced by this table but has no column. None of these were deferred by a ruling — they were simply missed.

### 11.4 Minor, optional

- **`pager()` in `table.js` has no tests at all** — the only §4.4 clause with zero coverage. Its arithmetic is correct today (795/50 → last page 15), but a regression in Prev/Next disabling is invisible to CI.
- **The sessions table renders up to 100 rows with no pagination**, against §4.4's "pagination beyond 50 rows". It degrades to scrolling rather than clipping, so it is not a defect — just unmet.
- **The `Chart.getChart(canvas)` destroy is dead code on three charts now.** `host.innerHTML` already replaced the canvas, so it always returns `undefined` and the old instance leaks on every re-visit. §10.5 predicted this; Phase 5 added two more.
- **A third verbatim copy of the ~18-line London-date coercion block.** §10.5 flagged it at two and predicted the third. Extract it.
- **`f.Content LIKE '%'+search+'%'` has no `ESCAPE` clause** — searching `50%` or `snake_case` treats `%` and `_` as wildcards. A correctness nit, not an injection vector.
- **`uniqueFacts` excludes ghost rows while `totalReviews` counts them** in the same sessions row. Per the deleted-fact policy this is an audit table, so both should arguably exclude them.
- **`test_null_sort_values_order_last_in_both_directions` still spans three endpoint functions.** It kills its mutant today only because the string happens to be unique in that span — the same unbounded-window shape as §10.1's refinement warns about.
- **Ruling 5's limitation stands:** `sortRows` was verified behaviourally in a browser because pytest has no JS runtime. A regression in its comparator arithmetic would not be caught by CI. Adopting a JS test runner is a Phase 6+ decision.
- **Documentation debt:** Tasks 3–5 of the Phase 5 plan were written too tersely to implement from; the detail lived in dispatch prompts instead. The plan self-review's placeholder scan missed it because it matched on wording, not on task length.

---

## 12. Carried forward from Phase 6 — and the state of the rebuild

Phase 6 is complete. All four views render real data, no placeholder remains, and **§7.1 is closed**.

### 12.1 §7.1 was declared closed once before it actually was

Worth recording precisely, because the near-miss is instructive. Four filled controls were fixed and verified at 5.62–7.47:1. A follow-up check then found three more at 2.99:1 (`INK_MUTED` Cancel buttons), which §7.1 had never enumerated. Both rounds were verified with scans matching `bg=` and `fg=`.

The final review found **two more at 2.07:1** — the worst ratio in the whole table — on the Manage-Categories listbox (`selectforeground`) and the category dropdown opened every session (`option_add('*...selectBackground')` with no matching `selectForeground`). Neither line contains the substring `bg=` or `fg=`. The scanning machinery was sound; the **token vocabulary** was too narrow, twice.

The test now covers `fg`/`bg`, `selectforeground`/`selectbackground` and the `option_add` pair. **The lesson: when auditing for a pattern, enumerate the ways the platform can express it, not the way the code you happened to read expresses it.**

### 12.2 The weak-test tally

**Twelve tests across this rebuild proved unable to fail.** Five were written by the planner. Three were found *inside fixes written to close earlier weak-test gaps*. The causes, in order of discovery:

1. An identifier appearing in a **comment** (`toLocaleDateString` in a docstring).
2. A window **spilling into a neighbouring function**.
3. A **substring collision** (`color-scheme` inside `prefers-color-scheme`; `ReadingDurationSec` inside `QuestionReadingDurationSec`; `ai-category` inside `ai-category-chart`; `fg=self.INK` inside `fg=self.INK_MUTED`).
4. An assertion on an **echoed response field** while the docstring claimed a property of the SQL — the shape that left the entire injection surface unguarded.
5. **Prose satisfying the test** — a comment containing the literal the test searched for.
6. A name claiming **exhaustiveness** while the body checked a sample (2 of 7 containers; 5 of 8 ids).
7. A **threshold with slack** (`>= 5` where the real count was 7).
8. A window running to **end of file** because the function under test was the last route.

Every one was caught by mutation, never by reading. **The rule that survives: break the thing the test guards, watch it go red, restore. A green suite is not evidence until you have seen it turn red on purpose.**

### 12.3 `/api/chart-data` removed — DONE

Nothing in `templates/` or `static/` fetched it. A reachability analysis with `chart_data` excluded from the call graph showed **27 module-level functions unreachable, totalling 2,048 lines**: the route itself, twenty `format_*` helpers, and six date/latency utilities including `_to_uk_date_label`.

All 27 are gone, along with 20 tests that covered only them and four now-unused constants. `analytics_factdari.py` went from **3,296 to 1,210 lines** — a 63% reduction — and `tests/test_analytics.py` from 1,422 to 1,056. Verified afterwards: all seven surviving routes return 200 with unchanged values (known 104, 795 facts, $0.1163 over 757 AI calls, 16 categories, 7×24 heatmap, 43 sessions), `/api/chart-data` returns 404, the module imports cleanly, all four views render, and the suite stands at 576 passed.

One test needed repair rather than deletion: `test_longest_streak_is_derived_from_the_same_log_data` bounded its window on a following `
def `, which no longer exists now that `calculate_review_streak` is the last function in the file — the same end-of-file window bug §12.2 lists as cause 8, surfacing one last time as a consequence of the deletion.

**Note for future work:** `_to_uk_date_label` is gone, so the UK date convention now lives entirely in JavaScript (`formatDate` / `formatDateTime` in `static/js/format.js`). CLAUDE.md has been updated accordingly.

### 12.4 §2.2's "Facts added" panel was never built

`/api/progress` returns no key for it, the template has no panel, `views/progress.js` has no renderer. Unlike the §2.2 achievement grid — recorded in §10.5 — this one appeared in no deferral list until now. "Learning velocity" from the same section *did* ship, as a Progress KPI tile.

### 12.5 Minor, optional

- **`views/ai.js` has no request-sequence guard**, unlike `views/explore.js`. Rapid range clicks can render a slow `ALL` response beneath a pressed `7D`.
- **After a failed AI load, retry is blocked**: `currentRange` rolls back, so re-clicking the still-pressed button hits the `=== currentRange` early return.
- **Two more dead `Chart.getChart(canvas)` calls** in `views/ai.js` — the canvas was just replaced by `innerHTML`, so it always returns `undefined` and the old instance leaks. §10.5 and §11.4 recorded the same on five other charts; the count is now seven.
- The §11.4 items all remain: `pager()` untested, sessions-table pagination, the third London-date copy, `LIKE` without `ESCAPE`, the `uniqueFacts`/`totalReviews` ghost-row asymmetry, and adopting a JS test runner so `sortRows`-style comparator logic is covered by CI rather than by a browser check.
- §11.3's missing facts-table filters (coverage, recently-refreshed) are still open.

---

## 13. Amendment — "Soft Depth" replaces Precision Console

Sections 3.2, 3.3, 3.4, 3.5 and 4.7 above describe the **superseded** direction.
They are left in place because §7–§12 argue from them; the values below are the
ones in force.

### 13.1 Why

The rebuild shipped complete and correct, and the user rejected how it looked:
*"The UI is just too simple… you just downgraded."* Three fully-styled versions
of the Today view were built on live data and shown side by side; **B — Soft
Depth** was chosen.

Three decisions in the original spec caused the flatness, and all three were
mine rather than the user's:

1. **§4.7 banned entrance animation outright.** "No entrance animation on
   charts — it delays data for decoration" treated all motion as decoration.
   Nothing then moved on load, at all.
2. **Radius `0` and shadows `none` (§3.5) were taken to their literal limit.**
   Swiss minimalism was the brief; zero radius on every surface including
   14px heatmap cells was an over-reading of it.
3. **Visual interest was removed cumulatively without ever assessing the
   whole.** Each individual reduction was defensible; the sum was not, and no
   phase gate ever looked at the result as a single artefact.

### 13.2 What changed

| | Precision Console | Soft Depth |
|---|---|---|
| Radius | `0` everywhere | `14px` cards, `8px` controls, `999px` pills, `3px` heat cells |
| Separation | 1px rule only | elevation first, hairline second |
| Shadows | none | `shadow_1` / `shadow_2`, **one value per theme** |
| Grounds | flat fills | `bg_gradient` on the page, `surface_gradient` on cards, a `surface_raised` layer |
| Accent | one colour | `accent` + `accent_2`, swept as `accent_gradient` into the lead KPI numeral |
| Display type | 25px / 600 | 40px / 700, tighter tracking |
| Motion | banned | staggered entry, count-up numerals, growing bars and charts |

### 13.3 Palette in force

**Dark** — `bg #0E1014` · `surface #171B22` · `surface_sunken #0A0D12` ·
`surface_raised #1F242E` · `border #38404D` · `border_strong #454F5E` ·
`text #EDF0F5` · `text_secondary #9AA4B4` · `text_muted #8A93A3` ·
`accent #5B8DEF` · `accent_2 #38D3C8` · `accent_ink #08111F` ·
`accent_quiet #17243C` · `success #3DD68C` · `warning #F5B544` · `danger #F87171`

**Light** — `bg #F1F4F9` · `surface` / `surface_raised #FFFFFF` ·
`surface_sunken #F7F9FC` · `border #D5DAE2` · `border_strong #AEB6C2` ·
`text #12151A` · `text_secondary #525A67` · `text_muted #646C79` ·
`accent #2563EB` · `accent_2 #0E7490` · `accent_ink #FFFFFF` ·
`accent_quiet #ECF3FF` · `success #0E7A38` · `warning #8A5A00` · `danger #CF222E`

**Verified.** Worst text pair **4.69:1 light / 4.80:1 dark** across all four
grounds — `surface_raised` was added to `GROUND_TOKENS` because it is the top
stop of `surface_gradient`, and text really is painted on it. Widget filled
controls run 5.86–10.43:1 against `on_fill`.

### 13.4 Chart ramp in force

Regenerated by binary-searching value at fixed hue/saturation to hit an
alternating luminance target, rather than by picking colours and hoping.

- **Dark:** `#3274F9` `#3FE08A` `#B244F2` `#34D8EB` `#DB3D82` `#FFB726`
- **Light:** `#1041C7` `#0C9A53` `#8118A2` `#0990B9` `#9D1341` `#C17400`

Worst fill contrast **3.37:1** (was 3.31), worst *adjacent* pair **2.19:1**
(was 1.65) — a real improvement on the §3.3 limitation, because the ramp is
now constructed from the constraint instead of checked against it afterwards.

### 13.5 Motion contract

One mechanism, in `static/js/motion.js`, honouring `prefers-reduced-motion` in
exactly one place:

- A container gets `.reveal-group`, each animated child gets `--i` stamped, and
  `.is-revealed` releases them staggered by `--i × --stagger-step`.
- The rest state is scoped **inside** `.reveal-group`, which only JS adds — so
  markup that motion.js never reaches renders opaque rather than invisible.
- `reveal()` clears `.is-revealed` before re-arming, or a re-rendered view
  (Progress, Explore, AI re-render on every switch) would skip its entrance.
- `countUp()` reads the element's already-final text and writes it back on the
  last frame. The tween never formats anything, so a cancelled animation still
  leaves the correct string.
- Chart.js motion comes from `chartAnimation()` — the same switch — because
  `Chart.defaults.animation` is entirely separate from CSS transitions and
  would otherwise ignore the preference.

`--transition`, `--transition-slow` and `--stagger-step` are all neutralised in
the generated reduced-motion block, and `base.css` additionally resets the
reveal *rest state*: zeroing a duration still leaves an element 8px low and
transparent.

### 13.6 Structural changes that came with it

- **`static/js/kpi.js`** — the KPI tile markup existed in five copies across
  four view modules; adding two hooks to each would have meant keeping five
  copies in step. One `kpiTile()` / `renderKpiStrip()` pair now serves all of
  them, and it is the escaping boundary for every label, value and delta.
- **`formatNumber()` in `format.js`** — thousands grouping needed an owner. The
  `toLocaleString` ban in `tests/test_dashboard_js.py` now permits exactly one
  call site, in `format.js`, and only with `'en-GB'` pinned.
- **`/api/today` gained `totalFacts`, `totalReviews` and `collection`.** The
  Today view previously led on streak / facts-today, both legitimately zero
  before the first review of a day — three zeroes across the header read as an
  empty app. Lifetime figures lead now and the zeroes moved into delta lines,
  where they prompt rather than pronounce. `collection` replaced the "Categories
  viewed today" panel, which was empty on exactly the days the view needed to
  look alive.
- **Zero-review days are still drawn as nothing.** The chart baseline was
  restored so an empty stretch reads as empty rather than broken, but no stub
  bar is drawn for a zero — that would be a drawn lie.

### 13.7 Verification

615 tests pass. Every new or changed assertion was mutation-tested: **20
mutants, 20 killed** — covering the radius and shadow tokens, per-theme
elevation emission, both gradient-contrast rules, the motion switch on all
three surfaces (CSS rest state, `countUp`, `chartAnimation`), the reveal replay
reset, per-view `animateIn`, the escaping boundary in `kpi.js`, the narrowed
`toLocaleString` ban, and the three CSS token-boundary rules.

Live checks on real data at 1600px and 420px, both themes: KPI count-up lands
on the exact final string, 54 staggered children release, split segments reach
their computed shares, the theme toggle re-resolves chart colour
(`#5B8DEF` → `#2563EB`) and swaps both the gradient text fill and the shadow
set, `color-scheme` follows, and `scrollWidth === innerWidth` at both widths.

**A second form of the §8.2 trap.** §8.2 records that a stale *Flask* process
makes browser observations lie. The same thing happened once here through the
*browser's* memory cache: a freshly added `.panel .kpi-value` rule was present
in the served file (verified with `fetch(href, {cache:'reload'})`) but absent
from `document.styleSheets`, so a screenshot showed the pre-fix layout after
the fix was already correct. Checking the served bytes is not enough — check
`document.styleSheets` or hard-reload before trusting a screenshot.

---

## 14. Closing out §11.3, §11.4 and §12.5

### 14.1 What shipped

**§11.3 — the Explore filters that were missed, not deferred.** A coverage
control (has questions / no questions / recently refreshed / due for refresh),
an "Explained" column, and a "Refresh in" column.

"Recently refreshed" is deliberately **not** `QuestionsRefreshCountdown`. That
column cannot distinguish "refreshed recently" from "never refreshed" — a new
fact starts at the same 50 as one just regenerated. On live data a countdown
threshold matched **785 of 795 facts**, which is not a filter. `Questions.
GeneratedAt` records when generation actually happened; it matches 7.

The "Explained" count is scoped by `ai.ProfileID = f.CreatedBy`, not
`pf.ProfileID`. `ProfileFacts` is LEFT JOINed, so `pf.ProfileID` is NULL for
any fact the profile never interacted with, and `= NULL` is never true — it
would have silently reported zero explanations for exactly those facts.

**§11.4 — `LIKE` without `ESCAPE`.** A search for `%` matched all 795 rows;
it now matches the 18 facts that contain a literal percent sign. The escape
character is escaped first, or a user's literal backslash would swallow the
character behind it.

**§11.4 — the third London-date copy.** There were five, not three, and the
fifth (in `calculate_review_streak`) carried its own `to_date` normaliser.
All five now call `london_today(context)`.

**§11.4 — `pager()` untested, and a JS test runner.** Node 18+ ships
`node:test` in the standard library, so this needed no `package.json`, no npm
install and no vendored dependency — which is exactly what kept making it easy
to defer across three phases. `tests/js/` now covers `sortRows`, `pager` and
all of `format.js`; `tests/test_js_suite.py` runs it from `pytest`.

**§12.5 — the AI view's missing request-sequence guard, and the blocked
retry.** Both defects existed identically in `views/progress.js`, which no
list had recorded. Both files are fixed.

**§12.5 — the dead `Chart.getChart` calls.** Six, not seven: the count
included `views/today.js`, whose canvas is static template markup and is never
replaced, so its call is live and correct. A new `destroyChart(key)` goes
through the registry and runs before the first `innerHTML` write, so the
empty-data path drops the previous chart too — the leak was never only about
redraws.

### 14.2 Two tests of mine that could not fail

Both found by the §10.1 mutation gate, which is now the only reason I trust
any of this.

1. **`test_a_rejected_coverage_value_never_reaches_the_sql`** claimed the
   coverage allowlist protected the SQL. It does not: `coverage` is only ever
   compared with `==`, and each branch appends a fixed predicate, so deleting
   the allowlist opens nothing. The allowlist's real job is normalising the
   echoed value. Repointed at the property that can break — the code shape —
   and the allowlist's real job is covered by `test_coverage_is_allowlisted`.

2. **`pager disables Prev on the first page and Next on the last`** survived
   `ceil` → `floor`. With 795 rows at 50/page the mutant computes `last = 14`
   instead of 15, and `15 >= 14` is still true, so every assertion about page
   0 and page 15 passed while the final 45 rows became unreachable. The
   distinguishing case is the *second-to-last* page, which is now tested in
   both directions (a remainder total and an exact multiple).

### 14.3 A flaw in how I was running the mutation gate

My first three mutation harnesses treated **any non-zero pytest exit code as
"mutant killed"**. Pytest exits non-zero for an unknown node id too, so a
mutant aimed at a test that did not exist yet — or at one I had since renamed —
was reported as killed without ever running. This produced two false "killed"
lines before I noticed.

A mutation harness must confirm three things, not one: the node **passes on
clean source**, the mutant makes it **fail**, and the failure is an
**assertion failure** rather than a collection error. `scratchpad/mutate6.py`
is the corrected shape.

### 14.4 A defect the new JS suite found on its first run

`formatNumber(null)` returned `'0'`. `Number(null)` is `0` and
`Number.isFinite(0)` is true, so missing data rendered as a confident zero —
a different claim from "no data", and the one a reader believes. `null`,
`undefined` and `''` now return an em dash; a genuine `0` still renders as
`0`. This is the argument for the runner in one line: the source-inspection
test that "covered" `format.js` asserted it called `getDate`/`getMonth`/
`getFullYear`, which says nothing about what it returns.

### 14.5 Still open

- **§12.4's "Facts added" panel** is not built. Deliberately: the Today view
  now carries a Collection panel covering similar ground, and whether this is
  still wanted is the user's call, not an assumption to build on.
- **Sessions-table pagination** (§11.4). The table is bounded server-side by
  `TOP_N_SESSIONS` and sorted client-side; it does not clip rows, it just
  cannot reach past the cap.
- **The `uniqueFacts` / `totalReviews` ghost-row asymmetry** (§11.4) in the
  sessions query.
- **`tests/js/` covers only pure functions.** `renderTable`'s focus
  restoration and the reveal/count-up mechanics still rest on source
  inspection plus a live browser check, because testing them needs a DOM and
  that means a jsdom dependency — a bigger decision than adopting a runner
  that was already in the standard library.

### 14.6 Verification

665 Python tests plus 27 JavaScript tests pass. 32 more mutants across this
batch, all killed, each confirmed to die from a real assertion failure.
Live-checked against the database: coverage filters return 668 / 127 / 7 / 0
against a 795-fact collection (668 + 127 = 795), searching `%` returns 18 rows
rather than 795, and sorting by the new Explained column returns facts with
2 explanations at the top.

---

## 15. The long tail — §7.4, §8.3, §9.4, §10.5

An audit of every "Minor, optional" list across §7–§12 against current source:
**26 items, 10 already closed** by §13/§14, 16 open. This section closes the
ones that were real defects and names the rest as decisions.

### 15.1 Real defects, now fixed

- **`one()` fabricated KPIs out of failed queries** (§9.4). It swallowed
  `pyodbc.Error` and returned `{}`, so a transient failure on
  `GamificationProfile` rendered **"Level 1 · 0 / 100 XP" as though it were
  real**, with nothing on screen to say otherwise. It now propagates: the
  route 500s and the view shows the error state it already had. An empty
  result set is a fact; a failed query is not, and collapsing them was the
  bug.

- **Progress and Explore had no whole-view error state** (§10.5). Today and AI
  each had a `show*LoadError` from the start; Progress messaged one panel and
  Explore messaged one per loader, leaving four panels showing data from a
  load that never completed. All four views now share the contract.

- **`formatDate` read date-only strings as UTC** (§9.4). ISO 8601 makes a bare
  `YYYY-MM-DD` mean midnight **UTC**, while the same string with a time
  component is **local** — so `/api/progress`' `CONVERT(...,23)` dates rendered
  **one day early everywhere west of Greenwich** while the datetime endpoints
  rendered correctly. Inert in the UK, which is exactly why it survived six
  phases. `tests/test_js_suite.py` now runs the whole JS suite a second time
  under `TZ=America/Los_Angeles`; with the fix reverted, the local run passes
  and the LA run fails, which is the only way this class of bug is visible.

- **The sessions row disagreed with itself about ghost rows** (§11.4).
  `COUNT(DISTINCT rl.FactID)` ignores NULLs; `COUNT(rl.FactLogID)` counted
  them, so a session could report more views than unique facts on that basis
  alone. Sessions is a ranking/audit table, so per the deleted-fact policy
  both exclude them now.

- **The icon sprite was the one asset with no cache-busting stamp** (§8.3), so
  a cached sprite renders an empty box for every symbol added after it. Fixed,
  and `test_no_static_asset_is_referenced_without_a_stamp` now covers whatever
  the page actually references rather than a hand-maintained list — the list
  was the reason nobody noticed.

- **The reveal depended on `requestAnimationFrame` alone.** Not on any list;
  found while probing the live page. rAF is throttled to a crawl, and in some
  browsers stopped outright, in a background tab — and the rest state is
  `opacity: 0`, so a dashboard opened in a background tab and read later would
  show **nothing at all** until focused. Not merely unanimated: blank. Both
  `reveal()` and `growSplit()` now also release on a 120ms timer.

- **Two brittle tests rebounded.** `test_restyle_re_resolves_border_as_well_as_background`
  keyed on the `forEach` parameter's *name*, so renaming `set` to `dataset` —
  no behavioural change at all — would break it. `test_null_sort_values_order_last_in_both_directions`
  spanned two whole endpoint functions and killed its mutant only because the
  string happened to be unique across that span; it is scoped to one ORDER BY
  now. Both are the same shape as the §12.2 tally's causes 2 and 8.

- Dead `invalidate()` removed; `.sidebar-brand`'s duplicated visually-hidden
  block documented and given the modern `clip-path` half.

### 15.2 Two more tests of mine that could not fail

Both caught by the mutation gate, both written in this batch:

1. **`test_a_failed_kpi_query_is_not_reported_as_real_data`** used a blanket
   `fetch_query` side_effect. That 500s the route through one of the
   *unguarded* calls, so the assertion held whether `one()` swallowed the
   error or not — it proved nothing about the thing it names. Only the
   `GamificationProfile` query may fail now.

2. **`test_view_and_unique_counts_treat_deleted_facts_the_same_way`** tripped
   on the SQL comment *explaining why* `COUNT(rl.FactLogID)` is wrong — the
   identifier-in-a-comment failure mode from §12.2 cause 1, hit again by the
   fix's own documentation. It strips comments first.

### 15.3 Deliberately not done — these are product decisions

- **§12.4's "Facts added" panel.** The Today view now carries a Collection
  panel covering similar ground.
- **§10.5's achievement grid.** Only the recent-unlocks feed shipped, which
  also leaves §4.6's "unlocked tiles use `surface_sunken`" unexercised.
- **§11.4's sessions-table pagination.** Bounded server-side by
  `TOP_N_SESSIONS`; it degrades to scrolling, never clips.
- **§10.5's knowledge chart** is categorical (only days with data) and plots
  per-day deltas under the title "Knowledge over time". Either zero-fill the
  window and go cumulative, or retitle — both are judgement calls about what
  the chart is *for*.
- **§8.3's breakpoints.** One 900px breakpoint against §4.8's four. Verified
  working at 420px and 1600px; more breakpoints without a device to test on
  is speculation.
- **§7.4's `pytest-html`** is still absent from `FactDari-venv`, so bare
  `pytest` fails on `--html`. An environment choice, not a code one.

### 15.4 Verification

672 Python tests, 28 JavaScript tests across two timezones. 8 more mutants
this batch, all killed by real assertion failures. All seven routes return
200 with unchanged values (795 facts, 1510 reviews, 104 known, level 11), and
zero of the 43 session rows now report more views than unique facts.

---

## 16. §15.3 reconsidered — those were not decisions

§15.3 parked six items as "product decisions". Re-reading §2.2 and §4.4, five
of them are things the approved spec **asks for**, and calling them decisions
was over-deferring. They are built.

### 16.1 Knowledge over time now plots knowledge over time

§2.2 names this chart the replacement for "Facts Known Over Time"; it plotted
**per-day deltas** on an axis listing only days that had rows. Two problems
compounded: the day a fact was learned drew a `1`, and the axis spaced a
January burst evenly against an August trickle (§10.5).

The series is now **zero-filled across the window and cumulative**, seeded
from a count of what was known *before* the window opens — otherwise switching
from ALL to 7D restarts the line at zero and claims the collection just began.
On live data it draws the real curve: 16 → 104, steep in December, a long
plateau since.

Two consequences worth recording:

- **The "not enough data to plot a trend" branch is gone.** One active day
  inside a filled 30-day window is a plottable flat line with a step in it,
  which is the truth and more useful than a refusal to draw.
- **"Added per day" was removed from this chart.** Sharing an axis with a
  small daily count dragged the scale to zero and flattened a ~104 running
  total into a straight line at the top. It has its own panel now, so the
  axis fits the stock it is plotting. `beginAtZero` is deliberately absent.
- **`range=all` is capped** at `MAX_SERIES_POINTS` (3000). One bad `DateAdded`
  would otherwise zero-fill millions of points; the payload reports
  `knowledgeTruncated` rather than silently shortening.

### 16.2 Facts added, and the achievement grid

Both were listed in §2.2's table and neither was built (§12.4, §10.5). The
`added` figure was **already on every knowledge row** — nothing rendered it,
which is the whole of why §12.4 existed. The panel leads with the honest
headline for this data: 795 added across all time, 778 of them on one day.

The grid LEFT JOINs so **locked** achievements appear — a grid of only what
you already have shows no progress toward anything. Two details the tests
pin: the ProfileID predicate must sit in the `ON` clause, because a `WHERE`
after a LEFT JOIN silently turns it back into an inner join; and tiles order
by `Threshold`, not `Name`, because alphabetically "Add 1000" precedes
"Add 300".

Styling follows §4.6 exactly — amber rather than the blue accent, and the
unlocked fill is still the only fill in the system. Locked and unlocked differ
by fill, border **and** a word, never by colour alone.

### 16.3 Sessions pagination, and a broken test command

§4.4 says "pagination beyond 50 rows"; the sessions table rendered up to
`TOP_N_SESSIONS` with `page: null`. It pages a client-side slice now (the rows
are already in memory), resetting to page 0 on re-sort and on re-fetch.

`pytest.ini` required `--html` while nothing declared `pytest-html`, so a
clean install **could not run `pytest` at all**. Declared, installed, and the
generated `templates/report.html` is now git-ignored — it was showing up as an
untracked file after every run.

### 16.4 Responsive, verified rather than assumed

§8.3 flagged one 900px breakpoint against §4.8's four. Checked all four across
all four views: **no sideways scroll anywhere, no KPI value overflowing its
tile**, nav collapsing to a 44px-target bottom bar below 900, KPI strip 4-up →
2-up, panel grid 2-up → 1-up, achievement grid auto-filling down to one
column. Chrome will not size a window below ~500px, so 375 was verified by
constraining the shell to 375px with the ≤900 rules already active.

No additional breakpoints were added. Four widths render correctly with one;
adding more without a defect to fix would be decoration.

### 16.5 Still open — and now genuinely a decision

Only one item from §15.3 survives: **the knowledge chart's x-axis is still
categorical** (Chart.js labels), not a time scale. With a zero-filled series
every day is present, so spacing is now uniform and correct — a time axis
would change tick *selection*, not truthfulness. Left alone.

### 16.6 Verification

687 Python tests, 28 JavaScript across two timezones. 15 mutants this batch,
15 killed by real assertion failures — including one of mine that survived
first time: `"r.cumulative" in block` passed on the chart's aria-label and
data-table fallback, so swapping the plotted series back to the daily delta
left it green. Scoped to the datasets array.

All seven routes 200. Cross-checks hold: the cumulative series ends at 104,
which is the Known KPI; 80 achievement tiles, 18 unlocked; 795 facts added
across all time, matching `totalFacts`.

---

## 17. The last item — a real time axis

§16.5 left one thing open: the knowledge chart's x-axis was a list of labels
rather than a time scale.

### 17.1 Why it needed an adapter, and why not the usual one

Chart.js ships **no date adapter**. A `type: 'time'` scale without one does
not error — it silently degrades to a linear scale over raw timestamps, which
is worse than the category axis it replaced.

The standard answer is `chartjs-adapter-date-fns`, which means vendoring
date-fns too: a large dependency whose entire purpose is locale-aware
formatting. That is precisely what this project forbids — the `toLocaleString`
ban exists because en-US month-first format leaked into a UK-format UI.
Vendoring a locale library to format chart axes would reintroduce the problem
through the one surface not yet covered by it.

[static/js/time-adapter.js](static/js/time-adapter.js) implements the six
functions Chart.js calls (`parse`, `format`, `add`, `diff`, `startOf`,
`endOf`) in about 100 lines, formats every tick and tooltip through
`formatDate`, and adds nothing to the offline footprint.

Three details that matter:

- **`add` uses `setDate`, not `+ 86400000`.** A day is not always 86,400,000
  milliseconds. Adding a fixed day across a DST boundary lands an hour out and
  every later tick drifts.
- **`diff('day')` measures between local midnights.** A naive
  `(max - min) / 86400000` across a transition returns 30.958 instead of 31.
- **`parse` treats a bare `YYYY-MM-DD` as the local calendar day**, matching
  `format.js`. If the two disagreed, a tick and its tooltip would disagree
  about which day a point is on.

### 17.2 `minUnit: 'day'` is load-bearing

Without it, a 7-day range fits inside twelve hourly ticks and Chart.js picks
them — producing `00:00, 13:00, 02:00, 15:00`. That is not out of order: it is
six different days each rendered as a time of day. The data is one point per
calendar day, so the scale must never go below one.

### 17.3 Facts added moved too

Converting only the knowledge chart left the two Progress panels labelling the
same date domain two different ways, one panel above the other — an
inconsistency this change introduced. Both are on the same scale now, and
their tick sets are asserted to match.

### 17.4 A source test of mine that could not fail

`test_no_third_party_date_adapter_is_vendored` asserted `"formatDate" in
adapter`. Replacing the import with a local `const formatDate = (d) =>
d.toISOString()` satisfies that substring while doing the opposite of what the
test exists to guarantee — the identifier-anywhere failure mode from §12.2
cause 1, for the third time in this project. It now matches the import line.

The behavioural half was never in doubt: `tests/js/time-adapter.test.mjs`
asserts the returned string, and that test killed the same mutant.

### 17.5 Verification

690 Python tests, 43 JavaScript across two timezones (28 → 43 with the adapter
suite). 12 mutants this batch, all killed by real assertion failures.

Live, on the real data: all four ranges resolve to a `day` unit with sensible
ticks (7D gives every day; ALL gives `22 Dec, 12 Jan, 02 Feb …`), the tooltip
reads `20-02-2026`, the knowledge and facts-added axes produce identical tick
sets, and the Today, Explore and AI charts remain on category scales, untouched.
