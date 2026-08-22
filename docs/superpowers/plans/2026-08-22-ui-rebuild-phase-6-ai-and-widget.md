# UI Rebuild — Phase 6: AI View and Widget Restyle — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the rebuild — an AI cost view backed by its own endpoint, and a widget restyle that fixes the oldest outstanding defect in the project.

**Architecture:** The fifth and last per-view endpoint, following the pattern the previous four established. The widget half re-points `factdari.py`'s filled controls at a verified on-fill ink, closing spec §7.1.

**Tech Stack:** Flask/Jinja2, `pyodbc`, vanilla ES modules, Chart.js (vendored), tkinter. No build tooling, no new dependencies.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md) — §2.4 defines the AI view; §7.1 the widget defect; §11.1–11.3 carry obligations in.

**Predecessors:** Phases 1–5, all complete.

## Global Constraints

- **All datetimes via `dbo.LondonNow()`**; every query scoped to the active profile.
- **Aggregate AI totals must include rows whose `FactID` is now NULL** — the spend really happened. The **Recent AI Usage Log** keeps `COALESCE(f.Content, ai.FactContentSnapshot, 'Deleted Fact')` so deleted-fact entries stay readable. This is the one audit table with that exception; do not "clean" it.
- **Cost comes from `usage.cost`** captured at insert; never recompute it from `AI_PRICING`.
- Sort/direction/range parameters come from allowlists, never interpolated.
- **Never write a literal colour.** Chart colours via `token()`; single-colour datasets carry `factdariToken`.
- **Every `<canvas>` goes through `chartFrame()`**; ramp capped at 6; no rotated axis labels.
- Tables render through `renderTable`, which emits its own `.table-scroll`.
- Escape all database content with `escapeHtml`.
- UK dates via `format.js`; currency via `formatCurrency` (4 decimal places — per-call costs are fractions of a cent).
- `@csrf.exempt` and `@limiter.limit(...)` on new routes.
- Do NOT touch `gamification.py`, `tokens.json`'s palette values, or `chart_data()` beyond what a task names.

### Testing constraint — the §11.1 rule, widened

Six tests in this rebuild have proved unable to fail; three were written by the planner. §10.1's rule covered tests asserting on **file contents**. Phase 5's final review then found three tests guarding the **injection surface** that were exempt — because they asserted on an *echoed response field* rather than source text — and all three were dead.

**The rule for this phase: any test whose docstring claims a property of code it does not directly read must be mutation-tested.** Break exactly the thing it guards, confirm RED, restore, confirm `git status` clean.

**And: a test with two assertions needs two separate mutations.** One half otherwise hides behind the other — that is how a test was recorded as passing its mutation while half of it was never exercised.

Report a per-test, per-assertion mutation table. A test that stays green under its mutant is a failed step.

---

## File Structure

| File | Responsibility |
|---|---|
| `analytics_factdari.py` *(modify)* | Add `/api/ai`; add the AI reading tile to `/api/explore/timing` (§11.2). |
| `static/js/views/ai.js` *(create)* | The AI view. |
| `static/js/views/explore.js` *(modify)* | Third reading-time tile. |
| `templates/analytics_factdari.html` *(modify)* | AI panels. |
| `config.py` *(modify)* | Expose the on-fill ink to the widget. |
| `factdari.py` *(modify)* | Route every filled control's `fg` through it. |
| tests *(modify)* | Coverage, each mutation-verified per assertion. |

---

### Task 1: Resolve §11.2 — AI reading time gets a home

**Files:** modify `analytics_factdari.py`, `static/js/views/explore.js`, tests.

**Why first:** spec §2.4 says AI explanation reading time is "folded into the Explore timing panel", and §2.3 lists it there — but Phase 5 never implemented it. Building the AI view first would mean building against a table that has already delegated the metric away. Close the gap before it compounds.

- [ ] **Step 1: Write the failing test**

```python
def test_timing_includes_ai_reading_time(self):
    """Spec 2.4 folds AI explanation reading time into this panel."""
    import analytics_factdari as a
    with patch.object(a, 'fetch_query', return_value=[]), \
         patch.object(a, 'get_default_profile_id', return_value=1):
        a.app.config['TESTING'] = True
        payload = json.loads(a.app.test_client().get('/api/explore/timing').data)
    assert 'aiAvgSeconds' in payload['readingTimes']
    assert 'aiSamples' in payload['readingTimes']


def test_ai_reading_time_query_filters_to_successful_explanations(self):
    """A failed call has no reading time; a question-generation call has no
    reader. Only successful EXPLANATION rows carry a meaningful duration."""
    import io, os, re
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
    start = src.index('def explore_timing')
    end = src.index('\n@app.route', start + 10)
    block = re.sub(r'(?m)#.*$', '', src[start:end])
    ai = block[block.index('ReadingDurationSec') - 500:block.index('ReadingDurationSec') + 400]
    assert "OperationType = 'EXPLANATION'" in ai
    assert "Status = 'SUCCESS'" in ai
```

**Mutate each assertion separately** — remove the `OperationType` filter alone, confirm RED; restore; remove the `Status` filter alone, confirm RED.

- [ ] **Step 2: Run to verify it fails.** `pytest -m "not integration" -q -o addopts=""` (`pytest-html` absent; always pass `-o addopts=""`).

- [ ] **Step 3: Extend `explore_timing`'s `readingTimes`**

Add a third scalar aggregate alongside the fact and question ones:

```python
    ai_row = one("""
        SELECT AVG(CAST(ReadingDurationSec AS FLOAT)) AS AvgSeconds,
               COUNT(*) AS Samples
        FROM AIUsageLogs
        WHERE ProfileID = ?
          AND OperationType = 'EXPLANATION'
          AND Status = 'SUCCESS'
          AND ReadingDurationSec > 0
    """, (profile_id,))
```

Return `aiAvgSeconds` as `None` when `Samples` is 0 — never `0`, which would read as "instant" rather than "no data". Match the null handling the fact and question tiles already use.

- [ ] **Step 4: Add the third tile** in `views/explore.js`'s reading summary, labelled "AI explanation", with its sample count like the other two.

- [ ] **Step 5: Run tests, mutation-test per assertion, verify live** with `curl -s http://localhost:5000/api/explore/timing`. Report the real `readingTimes` object.

- [ ] **Step 6: Commit.**

---

### Task 2: `/api/ai`

**Files:** modify `analytics_factdari.py`, `tests/test_analytics.py`

**Interfaces:** `GET /api/ai?range=7d|30d|6m|all` (reuse `PROGRESS_RANGES`, or a parallel allowlist — do not interpolate):
```
{"range": str,
 "kpis": {"totalCost": float, "totalTokens": int, "calls": int,
          "avgLatencyMs": float|null, "successRate": float|null},
 "costOverTime": [{"date": "YYYY-MM-DD", "cost": float, "tokens": int, "calls": int}, ...],
 "byOperation": [{"operation": str, "calls": int, "cost": float, "tokens": int}, ...],
 "byCategory":  [{"category": str, "calls": int, "cost": float}, ...],
 "latency": {"avgMs": float|null, "p95Ms": float|null, "samples": int},
 "byProvider": [{"provider": str, "calls": int, "cost": float, "avgLatencyMs": float|null}, ...],
 "recent": [{"at": "ISO", "fact": str, "operation": str, "tokens": int,
             "cost": float, "latencyMs": int, "status": str, "model": str}, ...]}
```

**The deleted-fact policy applies asymmetrically here and it matters:**
- `kpis`, `costOverTime`, `byOperation`, `latency`, `byProvider` are **aggregates** — they include rows with `FactID IS NULL`. The spend happened.
- `byCategory` cannot attribute a NULL-fact row to a category; group those under a literal `'(deleted)'` bucket rather than dropping them, so the category totals still reconcile with the KPI.
- `recent` is the **audit log** — it keeps `COALESCE(LEFT(f.Content, 100), LEFT(ai.FactContentSnapshot, 100), 'Deleted Fact')`, which is exactly why `FactContentSnapshot` exists.

Base the queries on the existing `aiUsageSummary`, `aiCostTimeline`, `aiUsageByOperationType`, `aiUsageByCategory`, `aiLatencyDistribution`, `aiProviderComparison` and `aiRecentUsage` in `chart_data()` — read them first and reuse their shapes.

- [ ] **Step 1: Write the failing tests** — via the Flask test client, plus a spy-based test that the `range` allowlist reaches the SQL (not just the echoed field). **This is the §11.1 lesson: assert on the query text and bound parameters, not on `payload['range']` alone.**

```python
    def test_range_allowlist_reaches_the_sql_not_just_the_response(self):
        """payload['range'] is computed from the sanitised key; the WHERE can
        still use the raw one. Assert on what actually executed."""
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.test_client().get("/api/ai?range=all'; DROP TABLE AIUsageLogs--")
        assert captured
        for query, _ in captured:
            assert 'DROP TABLE' not in query.upper()


    def test_aggregates_include_deleted_fact_rows(self):
        """CLAUDE.md: aggregate AI totals include FactID IS NULL rows - the
        spend really happened. Only ranking/audit tables filter them."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        summary = block[:block.index('byCategory')] if 'byCategory' in block else block
        assert 'FactID IS NOT NULL' not in summary, (
            "aggregate AI queries must not exclude deleted-fact rows"
        )


    def test_recent_log_preserves_deleted_facts_via_snapshot(self):
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        block = src[start:src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)]
        assert 'FactContentSnapshot' in block
        assert "'Deleted Fact'" in block
```

- [ ] **Step 2: Run to verify it fails.** `pytest tests/test_analytics.py -q -o addopts=""` — expect failure: `/api/ai` does not exist.

- [ ] **Step 3: Read the existing AI queries before writing anything.**

In `chart_data()`, read `aiUsageSummary` (~line 805), `aiCostTimeline` (~823), `aiTokenDistribution` (~835), `aiUsageByCategory` (~843), `aiLatencyDistribution` (~869), `aiRecentUsage` (~893), `aiProviderComparison` (~1002) and `aiUsageByOperationType` (~1019). Reuse their shapes rather than reinventing them — they already encode the deleted-fact policy and the `COALESCE` guards. Find them by name, not line number; earlier phases have shifted the file.

- [ ] **Step 4: Add the endpoint**

Follow the structure of `progress_data`: allowlisted range dict, the London-date coercion, a `one()` helper for scalar rows, `@csrf.exempt` + `@limiter.limit(...)`. Name the view function `ai_data` — the tests slice on `def ai_data`.

Two things to get right:
- **`byCategory` must bucket NULL-fact rows** under a literal `'(deleted)'` rather than dropping them, so its costs still sum to `kpis.totalCost`. Use `COALESCE(c.CategoryName, '(deleted)')` with a `LEFT JOIN` through `Facts`, not an `INNER JOIN`.
- **`p95Ms`** — SQL Server has `PERCENTILE_CONT`, but it is a window function requiring `WITHIN GROUP (ORDER BY ...) OVER ()`, which does not combine with a plain aggregate `SELECT`. Compute it in its own scalar query, or return `null` and say so in your report rather than emitting a wrong number.

- [ ] **Step 5: Run the tests, then mutation-test each assertion separately**

Per §11.1: the range-allowlist test must be mutated by making the SQL use the raw request value while the echoed field stays sanitised — that is precisely the shape that left three Phase 5 tests dead. The deleted-fact tests get one mutation each: add a `FactID IS NOT NULL` filter to an aggregate; remove the `COALESCE`/`'Deleted Fact'` fallback from the recent log.

- [ ] **Step 6: Verify live against the real database**

Unit tests mock `pyodbc` and prove nothing about SQL validity — Phase 4 shipped invalid T-SQL that only a live call caught, and Phase 5's `OUTER APPLY` rewrite came from the same lesson. Kill stale `analytics_factdari.py` processes first, start one clean instance, then:
```bash
curl -s "http://localhost:5000/api/ai?range=all" | python -c "import sys,json; d=json.load(sys.stdin); print(d['kpis']); print('ops',len(d['byOperation']),'cats',len(d['byCategory']),'recent',len(d['recent']))"
curl -s "http://localhost:5000/api/ai?range=bogus" | python -c "import sys,json; print(json.load(sys.stdin)['range'])"
```
Paste the real output. Report whether `sum(byCategory costs)` reconciles with `kpis.totalCost` — if it does not, the `(deleted)` bucket is missing rows.

- [ ] **Step 7: Commit.**

---

### Task 3: The AI view

**Files:** modify `templates/analytics_factdari.html`, create `static/js/views/ai.js`, modify `static/js/app.js`, tests.

Replace AI's placeholder section with: a page header carrying a range selector (same markup as Progress's), a `.kpi-strip` (`ai-kpis`), and panels for `ai-cost` (chart), `ai-operations` (table), `ai-latency` (summary + provider table), and `ai-recent` (the audit log table).

- **KPI strip:** total cost via `formatCurrency` (4dp), total tokens, calls, average latency in ms, success rate as a percentage.
- **Cost over time:** one chart, two datasets (cost, tokens) — tokens on a second y-axis, both carrying `factdariToken`. Through `chartFrame()`.
- **By operation:** `renderTable`, columns operation / calls / cost / tokens.
- **By category:** capped at the top 6 by cost in any chart; the full list goes in a table. The `(deleted)` bucket must be visible, not hidden.
- **Latency:** average and p95 with the sample count — an average without its basis overstates its authority (the lesson from §11's timing chart).
- **Recent usage log:** `renderTable`, UK datetimes, cost at 4dp, status as a word.

A failed fetch renders a visible empty state across **all** panels, not just one — the gap §9 recorded for Today.

- [ ] **Step 1: Write the failing tests**

In `tests/test_dashboard_shell.py` (add `"views/ai.js"` to `MODULES` in `tests/test_dashboard_js.py` at the same time):

```python
def test_ai_view_has_its_panel_containers():
    src = _template()
    for container in ("ai-kpis", "ai-cost", "ai-operations", "ai-latency", "ai-recent"):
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
    assert 'aria-label=' in ai[ai.index('id="ai-range"') - 200:ai.index('id="ai-range"') + 200]
```

In `tests/test_dashboard_js.py`:

```python
def test_ai_view_formats_currency_at_four_decimals():
    """Per-call OpenRouter costs are fractions of a cent; 2dp renders them
    all as 0.00 (spec 7, Phase 1 finding)."""
    src = _strip_comments(_src("views/ai.js"))
    assert "formatCurrency" in src


def test_ai_view_escapes_database_content():
    src = _strip_comments(_src("views/ai.js"))
    assert re.search(r"escapeHtml\s*\(", src)


def test_ai_cost_chart_datasets_carry_their_token():
    """Without factdariToken a dataset keeps its construction-time colour."""
    src = _strip_comments(_src("views/ai.js"))
    assert src.count("factdariToken") >= 2, "both cost and token series must be tagged"


def test_ai_view_shows_an_error_state_across_all_panels():
    """Spec 9 recorded Today failing this: one message, four blank panels."""
    src = _strip_comments(_src("views/ai.js"))
    assert "ai-kpis" in src and "ai-recent" in src
    assert "empty-state" in src
```

- [ ] **Step 2: Run to verify it fails.** `pytest -m "not integration" -q -o addopts=""`.

- [ ] **Step 3: Replace AI's section in the template**

```html
        <div class="page-header">
          <h2>AI</h2>
          <span class="spacer"></span>
          <div class="range-selector" id="ai-range" role="group" aria-label="Time range">
            <button type="button" data-range="7d" aria-pressed="false">7D</button>
            <button type="button" data-range="30d" aria-pressed="true">30D</button>
            <button type="button" data-range="6m" aria-pressed="false">6M</button>
            <button type="button" data-range="all" aria-pressed="false">ALL</button>
          </div>
        </div>

        <div class="kpi-strip" id="ai-kpis"></div>

        <div class="panel">
          <div class="panel-head"><h3>Cost over time</h3><span class="spacer"></span></div>
          <div class="panel-body" id="ai-cost"></div>
        </div>

        <div class="panel-grid">
          <div class="panel">
            <div class="panel-head"><h3>By operation</h3><span class="spacer"></span></div>
            <div class="panel-body"><div id="ai-operations"></div></div>
          </div>
          <div class="panel">
            <div class="panel-head"><h3>Latency and providers</h3><span class="spacer"></span></div>
            <div class="panel-body" id="ai-latency"></div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head"><h3>Recent AI usage</h3><span class="spacer"></span></div>
          <div class="panel-body"><div id="ai-recent"></div></div>
        </div>
```

`#ai-operations` and `#ai-recent` are **plain divs** — `renderTable` emits its own `.table-scroll`.

- [ ] **Step 4: Write `static/js/views/ai.js`**

Follow `views/progress.js` for structure: module-level `currentRange`, an `initAiRange()` that attaches listeners once and guards against re-fetching the already-active range, and `renderAi(range)` that fetches and renders. Reuse `fetchJson`, `renderTable`, `chartFrame`/`setChartFallback`, `registerChart`, `token`, `escapeHtml`, `formatDateTime`, `formatCurrency`.

The cost chart is two datasets on two axes:
```javascript
      datasets: [
        { label: 'Cost', data: rows.map((r) => r.cost), yAxisID: 'y',
          borderColor: token('accent'), backgroundColor: token('accent'),
          factdariToken: 'accent', fill: false },
        { label: 'Tokens', data: rows.map((r) => r.tokens), yAxisID: 'y1',
          borderColor: token('text-muted'), backgroundColor: token('text-muted'),
          factdariToken: 'text-muted', fill: false },
      ],
```
with `scales: { y: { beginAtZero: true, position: 'left' }, y1: { beginAtZero: true, position: 'right', grid: { drawOnChartArea: false } }, x: { ticks: { maxRotation: 0, autoSkip: true }, grid: { display: false } } }`.

The error path writes an empty state into **all five** containers:
```javascript
export function showAiLoadError() {
  const message = '<p class="empty-state">Could not load AI usage data.</p>';
  ['ai-kpis', 'ai-cost', 'ai-operations', 'ai-latency', 'ai-recent'].forEach((id) => {
    const host = document.getElementById(id);
    if (host) host.innerHTML = message;
  });
}
```

Latency panel: average and p95 **with the sample count** — an average without its basis overstates its authority (§11's timing lesson) — then the provider table beneath.

- [ ] **Step 5: Wire it in `app.js`** the way Progress and Explore are wired: render when the AI view becomes visible, attach listeners once, catch failures into `showAiLoadError()`.

- [ ] **Step 6: Run tests and mutation-test each assertion separately.**

- [ ] **Step 7: Browser verification.** Restart Flask first (kill stale processes; template edits need a restart, not just a reload). Confirm and report:
1. KPI strip shows real cost, tokens, calls, latency, success rate.
2. The cost chart draws two series on two axes with unrotated date labels.
3. Every range button refetches and moves `aria-pressed`; clicking the active one does not refetch.
4. The operations and recent tables render; the recent log shows any `Deleted Fact` entries.
5. The theme toggle restyles the chart without a reload.
6. `document.querySelectorAll('.table-scroll .table-scroll').length === 0`.
7. No view shows a "built in Phase N" placeholder any more.
8. Console clean apart from the known `/favicon.ico` 404.

- [ ] **Step 8: Commit.**

---

### Task 4: Widget restyle — close spec §7.1

**Files:** modify `config.py`, `factdari.py`, `tests/test_config.py`, `tests/test_factdari.py`

**The defect, unresolved since Phase 1.** `factdari.py` paints `fg=self.INK` on filled controls. Measured against the current dark palette:

| Fill | Ratio | Status |
|---|---|---|
| `accent` `#4C8DFF` | 2.60:1 | below AA |
| `success` `#3FB950` | 2.07:1 | below AA |
| `danger` `#F85149` | 2.73:1 | below AA |
| `warning` `#D29922` | 2.05:1 | below AA |

`accent_ink` `#06121F` already clears AA on all four — accent 5.89, success 7.42, danger 5.62, warning 7.47 — and is already in `tokens.json`, verified by `tests/test_design_tokens.py`. It is simply never exposed to the widget.

- [ ] **Step 1: Write the failing tests**

```python
class TestWidgetFilledControlsMeetAA:
    FILLS = ('accent', 'success', 'danger', 'warning')

    def test_on_fill_ink_is_exposed_to_the_widget(self):
        import config
        assert 'on_fill' in config.UI_CONFIG

    @pytest.mark.parametrize("fill", FILLS)
    def test_on_fill_ink_clears_aa_on_every_filled_control(self, fill):
        """Spec 7.1: fg=INK on a filled button measured 2.05-2.73:1."""
        import config
        from scripts.build_tokens import contrast_ratio
        ratio = contrast_ratio(config.UI_CONFIG['on_fill'], config.UI_CONFIG[fill])
        assert ratio >= 4.5, f"on_fill on {fill} is {ratio:.2f}:1"

    def test_no_filled_control_still_paints_ink(self):
        """Every bg=self.<FILL> button must use fg=self.ON_FILL."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'factdari.py'), encoding='utf-8').read()
        offenders = []
        for match in re.finditer(r'bg=self\.(ACCENT|SUCCESS|DANGER|WARNING)', src):
            window = src[match.start():match.start() + 200]
            if 'fg=self.INK' in window.split(')')[0]:
                line = src[:match.start()].count('\n') + 1
                offenders.append(line)
        assert offenders == [], f"filled controls still using INK at lines {offenders}"
```

**Mutate each separately:** remove `on_fill` from `UI_CONFIG`; point `on_fill` at `ink`; revert one call site to `fg=self.INK`. Each must go RED.

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Expose the ink in `config.py`**

```python
    # Text that sits ON a filled control. UI_CONFIG['ink'] is for text on the
    # ground/surface; on a filled accent/success/danger/warning button it
    # measures 2.05-2.73:1, below AA. See spec 7.1.
    'on_fill': os.environ.get('FACTDARI_COLOR_ON_FILL', tokens_generated.DARK['accent_ink']),
```

- [ ] **Step 4: Re-point every filled control in `factdari.py`**

Add `self.ON_FILL = config.UI_CONFIG['on_fill']` beside the other colour assignments, then change every `bg=self.ACCENT|SUCCESS|DANGER|WARNING` control's `fg=self.INK` to `fg=self.ON_FILL`. The sites are around lines 352, 364, 370, 652, 804, 846, 3015, 3020, 3233, 3434, 3514 — **but find them by search, not by line number**, since earlier edits shift them. Also check `bg=self.SUCCESS` at ~441 and the `config(bg=self.ACCENT)` calls at ~2287-2288, which may set `fg` elsewhere.

- [ ] **Step 5: Launch the widget and look at it**

Run `python factdari.py`. The controller cannot do this inside a subagent — the GUI blocks — so **report what you changed and let the controller launch it.** Do not attempt to run it yourself; instead confirm via the non-blocking check:
```
python -c "import config; from scripts.build_tokens import contrast_ratio as cr; [print(f, round(cr(config.UI_CONFIG['on_fill'], config.UI_CONFIG[f]),2)) for f in ('accent','success','danger','warning')]"
```

- [ ] **Step 6: Run the full suite, mutation-test per assertion, commit.**

---

## Phase 6 exit criteria

- [ ] `pytest -m "not integration" -q -o addopts=""` — 0 failed, 0 xfailed
- [ ] **Every new test mutation-verified, per assertion**, with results in the reports
- [ ] `/api/ai?range=<anything>` never reaches SQL unmapped
- [ ] AI aggregates include deleted-fact rows; the recent log renders them via snapshot
- [ ] The AI view renders KPIs, cost chart, operations, latency, providers and the audit log with real values
- [ ] `/api/explore/timing` returns a third AI reading tile
- [ ] All four widget filled controls clear 4.5:1
- [ ] No view still shows a "built in Phase N" placeholder
- [ ] Theme toggle restyles every chart without a reload; no horizontal scroll at 768/1024/1440; console clean

---

## What Phase 6 deliberately does not do

The §11.4 minors — `pager()` test coverage, sessions pagination, the dead `Chart.getChart` destroys, the third London-date copy, `LIKE` without `ESCAPE`, the `uniqueFacts`/`totalReviews` ghost-row asymmetry, the remaining multi-function test window, and adopting a JS test runner — stay deferred to a cleanup pass unless a task touches them directly. The §11.3 missing facts-table filters (coverage, recently-refreshed) likewise remain open.
