# UI Rebuild — Phase 4: Progress View — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Answer "am I actually learning?" — knowledge over time with a real range selector, a category mastery table that replaces seven overlapping charts, a lifetime rhythm heatmap, and achievements.

**Architecture:** A second per-view endpoint, `/api/progress?range=`, following the pattern `/api/today` established. The frontend adds `ChartFrame` (spec §9.2), a `views/progress.js` module, and settles the streak-definition question spec §9.1 recorded.

**Tech Stack:** Flask/Jinja2, `pyodbc` against SQL Server, vanilla ES modules, Chart.js (vendored). No build tooling, no new dependencies.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md) — §2.2 defines this view; §9 carries obligations into it.

**Predecessors:** Phases [1](2026-08-21-ui-rebuild-phase-1-tokens.md), [2](2026-08-21-ui-rebuild-phase-2-shell.md), [3](2026-08-22-ui-rebuild-phase-3-today.md), all complete.

## Global Constraints

- **All datetimes via `dbo.LondonNow()`.** Never `GETDATE()`, never Python `date.today()` for `ReviewDate` / `KnownSince` comparisons.
- **Every query scoped to the active profile.**
- **Never write a literal colour.** Chart colours from `token()` / `categoricalRamp()`, and every single-colour dataset carries a `factdariToken` so it re-resolves on a theme change.
- **Categorical ramp capped at 6**, enforced by a throw. Beyond six series: a sorted bar with direct labels, or top-5 plus "Other".
- **Every `<canvas>` gets `role="img"`, a meaningful `aria-label`, and a visually-hidden data-table fallback.** This is the audit's headline defect; Phase 3 set the pattern in `views/today.js` — follow it.
- **No rotated axis labels.** `maxRotation: 0` with `autoSkip`.
- **Escape all database content** with `escapeHtml` before it reaches `innerHTML`.
- **UK dates** via `format.js`. Never `toLocale*`.
- Radius 0, no shadows, no gradients. Chart bar radius 0, animation off.
- Colour never carries meaning alone.
- New endpoints carry `@csrf.exempt` and `@limiter.limit(...)`.
- Do NOT touch `factdari.py`, `gamification.py`, `tokens.json`, `tokens_generated.py`, `scripts/build_tokens.py`.

---

## File Structure

| File | Responsibility |
|---|---|
| `analytics_factdari.py` *(modify)* | Add `/api/progress`; fix `calculate_review_streak`'s mixed definition. Leave `chart_data()` alone. |
| `static/js/views/progress.js` *(create)* | Renders the Progress view. |
| `static/js/chart-frame.js` *(create)* | `ChartFrame` — bounded-height chart host with the accessible-name + fallback pattern baked in. |
| `static/js/views/today.js` *(modify)* | Switch the streak KPI to the review-derived definition. |
| `static/css/components.css` *(modify)* | `.chart-frame`, `.heatmap` styling. |
| `templates/analytics_factdari.html` *(modify)* | Replace Progress's empty state with its panels. |
| `tests/test_analytics.py`, `tests/test_dashboard_js.py`, `tests/test_dashboard_css.py`, `tests/test_dashboard_shell.py` *(modify)* | Coverage for the above. |

---

## Decisions taken, stated explicitly

**The streak is review-derived.** Spec §9.1 recorded two competing definitions; the user chose "days you actually reviewed" — `calculate_review_streak`, driven by `FactLogs.ReviewDate`. Consequence, accepted knowingly: XP and streak *achievements* are still awarded off `GamificationProfile.CurrentStreak`, so a displayed streak can differ from the streak an achievement is tracking. **Phase 4 surfaces that honestly** rather than hiding it (Task 5), and switches Today's KPI to the same definition so the app shows one number, not two.

**`calculate_review_streak` currently mixes both definitions itself** — it derives `current_streak` from `FactLogs` but reads `longest_streak` from `GamificationProfile.LongestStreak`, which is the *check-in* high-water mark. Displaying "current 5, best 14" would put two definitions in one tile. Task 1 computes the longest run from the same date sequence.

**The heatmap is a `<table>`, not a canvas.** 7 rows × 24 columns of counts is tabular data. A real table is semantic, screen-reader navigable without a separate fallback, and styleable with tokens — strictly better than the old build's div grid or a canvas.

**The mastery table is statically ordered.** Sorting arrives with `table.js` in Phase 5. Per spec §9.3, Phase 5 **replaces** `renderSimpleTable`; do not grow it here.

---

### Task 1: `/api/progress` and the streak fix

**Files:** modify `analytics_factdari.py`, `tests/test_analytics.py`

**Interfaces:**
- Produces `GET /api/progress?range=7d|30d|6m|all`:
  ```
  {
    "range": "30d",
    "streak": {"current": int, "longest": int, "lastReview": "ISO"|null},
    "knowledge": [{"date": "YYYY-MM-DD", "known": int, "added": int}, ...],
    "categories": [{"category": str, "facts": int, "known": int, "pct": float,
                    "reviews": int, "favourites": int, "questionCoverage": float}, ...],
    "heatmap": [[int x24], ... x7],          # rows Mon..Sun, lifetime
    "velocity": {"medianDays": float|null, "count": int},
    "achievements": {"unlocked": int, "total": int,
                     "recent": [{"name": str, "category": str, "at": "ISO"}, ...]}
  }
  ```

- [ ] **Step 1: Write the failing test**

Append to `tests/test_analytics.py`:

```python
class TestProgressEndpoint:
    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert '/api/progress' in [r.rule for r in app.url_map.iter_rules()]

    def test_returns_the_documented_top_level_keys(self):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            resp = a.app.test_client().get('/api/progress')
            assert resp.status_code == 200
            payload = json.loads(resp.data)
            for key in ('range', 'streak', 'knowledge', 'categories',
                        'heatmap', 'velocity', 'achievements'):
                assert key in payload, f"missing key: {key}"

    def test_heatmap_is_always_seven_by_twentyfour(self):
        """A sparse history must still produce a complete grid."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            payload = json.loads(a.app.test_client().get('/api/progress').data)
            assert len(payload['heatmap']) == 7
            assert all(len(row) == 24 for row in payload['heatmap'])
            assert all(cell == 0 for row in payload['heatmap'] for cell in row)

    @pytest.mark.parametrize("value,expected", [
        ('7d', '7d'), ('30d', '30d'), ('6m', '6m'), ('all', 'all'),
        ('bogus', '30d'), ('', '30d'), (None, '30d'),
    ])
    def test_range_is_validated_against_an_allowlist(self, value, expected):
        """An unrecognised range must fall back, never reach SQL."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            url = '/api/progress' if value is None else f'/api/progress?range={value}'
            payload = json.loads(a.app.test_client().get(url).data)
            assert payload['range'] == expected


class TestReviewStreakDefinition:
    def test_longest_streak_is_derived_from_the_same_log_data(self):
        """current and longest must share one definition, not mix two.

        The old code took current from FactLogs but longest from
        GamificationProfile.LongestStreak - a check-in high-water mark - so a
        tile could read "current 5, best 14" with the two counting
        different things.
        """
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def calculate_review_streak')
        end = src.index('\ndef ', start + 10)
        block = src[start:end]
        assert 'LongestStreak' not in block, (
            "calculate_review_streak must compute longest from its own date "
            "sequence, not read the check-in high-water mark"
        )


class TestCategoryAggregatesAreNotInflated:
    def test_category_query_does_not_join_questions(self):
        """A fact has MANY questions, so joining Questions multiplies its row
        and inflates every SUM in the same SELECT - known, favourites and
        reviews would all read high. Coverage must use a correlated EXISTS.
        """
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def progress_data')
        end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)
        block = src[start:end]
        category_start = block.index('as Facts')
        category_block = block[category_start - 400:category_start + 900]
        assert 'JOIN Questions' not in category_block, (
            "use a correlated EXISTS for question coverage, not a join"
        )
        assert 'EXISTS' in category_block, (
            "question coverage must be computed with a correlated subquery"
        )
```

Add `import pytest` to `tests/test_analytics.py` if absent.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_analytics.py -q -o addopts=""`
Expected: **FAIL** — `/api/progress` does not exist and `LongestStreak` is still read.

`pytest-html` is absent; always pass `-o addopts=""`.

- [ ] **Step 3: Fix `calculate_review_streak`**

Delete the `profile_longest` block at the top of the function (the `try` that selects `LongestStreak`, and its two `except` clauses). Change the empty-result return to `{'current_streak': 0, 'longest_streak': 0, 'last_review': None}`.

Then, after `ordered_dates` is built and before the current-streak walk, compute the longest run from the same data:

```python
    # Longest run in the same log data. Previously this read
    # GamificationProfile.LongestStreak - the CHECK-IN high-water mark - which
    # meant current and longest counted different things in one tile.
    longest = 0
    run = 0
    previous = None
    for day in sorted(set(ordered_dates)):
        run = run + 1 if previous is not None and (day - previous).days == 1 else 1
        longest = max(longest, run)
        previous = day
```

and return `longest` as `longest_streak`.

- [ ] **Step 4: Add the endpoint**

Insert after `today_data`:

```python
PROGRESS_RANGES = {'7d': 7, '30d': 30, '6m': 182, 'all': None}


@app.route('/api/progress')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def progress_data():
    """Data for the Progress view."""
    profile_id = get_default_profile_id()

    # Allowlist, never interpolated into SQL.
    requested = (request.args.get('range') or '').strip()
    range_key = requested if requested in PROGRESS_RANGES else '30d'
    days = PROGRESS_RANGES[range_key]

    try:
        rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = rows[0]['today'] if rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date for Progress window: {e}")
        today = datetime.now().date()
    if isinstance(today, datetime):
        today = today.date()
    elif isinstance(today, str):
        try:
            today = datetime.strptime(today, '%Y-%m-%d').date()
        except ValueError:
            today = datetime.now().date()
    elif not isinstance(today, date):
        today = datetime.now().date()

    start = None if days is None else today - timedelta(days=days - 1)
    start_str = start.strftime('%Y-%m-%d') if start else '1900-01-01'

    known_rows = fetch_query("""
        SELECT CONVERT(varchar, pf.KnownSince, 23) as Date, COUNT(*) as Known
        FROM ProfileFacts pf
        INNER JOIN Facts f ON f.FactID = pf.FactID
        WHERE pf.ProfileID = ? AND f.CreatedBy = ?
          AND pf.KnownSince IS NOT NULL AND pf.KnownSince >= ?
        GROUP BY CONVERT(varchar, pf.KnownSince, 23)
        ORDER BY CONVERT(varchar, pf.KnownSince, 23)
    """, (profile_id, profile_id, start_str)) or []

    added_rows = fetch_query("""
        SELECT CONVERT(varchar, f.DateAdded, 23) as Date, COUNT(*) as Added
        FROM Facts f
        WHERE f.CreatedBy = ? AND f.DateAdded >= ?
        GROUP BY CONVERT(varchar, f.DateAdded, 23)
        ORDER BY CONVERT(varchar, f.DateAdded, 23)
    """, (profile_id, start_str)) or []

    known_by = {str(r['Date']): int(r['Known'] or 0) for r in known_rows}
    added_by = {str(r['Date']): int(r['Added'] or 0) for r in added_rows}
    all_days = sorted(set(known_by) | set(added_by))
    knowledge = [
        {'date': d, 'known': known_by.get(d, 0), 'added': added_by.get(d, 0)}
        for d in all_days
    ]

    # One query replacing seven overlapping category charts.
    #
    # Question coverage uses a correlated EXISTS, NOT a join. A fact has MANY
    # questions (the refresh lifecycle regenerates a set of them), so joining
    # Questions would multiply each fact's row and silently inflate every SUM
    # below - known counts, favourites and reviews alike. ProfileFacts is safe
    # to join: it is one row per (profile, fact).
    categories = fetch_query("""
        SELECT
            c.CategoryName,
            COUNT(DISTINCT f.FactID) as Facts,
            SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) as Known,
            SUM(CASE WHEN pf.IsFavorite = 1 THEN 1 ELSE 0 END) as Favourites,
            SUM(COALESCE(pf.PersonalReviewCount, 0)) as Reviews,
            SUM(CASE WHEN EXISTS (
                    SELECT 1 FROM Questions q WHERE q.FactID = f.FactID
                ) THEN 1 ELSE 0 END) as WithQuestions
        FROM Categories c
        LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
        LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
        WHERE c.CreatedBy = ? AND c.IsActive = 1
        GROUP BY c.CategoryName
        HAVING COUNT(DISTINCT f.FactID) > 0
        ORDER BY COUNT(DISTINCT f.FactID) DESC
    """, (profile_id, profile_id, profile_id)) or []

    heat_rows = fetch_query("""
        SET DATEFIRST 1; -- Monday = 1
        SELECT DATEPART(weekday, rl.ReviewDate) as Dow,
               DATEPART(hour, rl.ReviewDate) as Hr,
               COUNT(*) as Reviews
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
        GROUP BY DATEPART(weekday, rl.ReviewDate), DATEPART(hour, rl.ReviewDate)
    """, (profile_id,)) or []

    heatmap = [[0] * 24 for _ in range(7)]
    for r in heat_rows:
        dow = int(r.get('Dow') or 1) - 1
        hr = int(r.get('Hr') or 0)
        if 0 <= dow < 7 and 0 <= hr < 24:
            heatmap[dow][hr] = int(r.get('Reviews') or 0)

    velocity_rows = fetch_query("""
        SELECT DATEDIFF(day, f.DateAdded, pf.KnownSince) as Days
        FROM ProfileFacts pf
        INNER JOIN Facts f ON f.FactID = pf.FactID
        WHERE pf.ProfileID = ? AND f.CreatedBy = ?
          AND pf.KnownSince IS NOT NULL AND f.DateAdded IS NOT NULL
          AND DATEDIFF(day, f.DateAdded, pf.KnownSince) >= 0
    """, (profile_id, profile_id)) or []
    spans = sorted(int(r['Days']) for r in velocity_rows if r.get('Days') is not None)
    median = None
    if spans:
        mid = len(spans) // 2
        median = float(spans[mid]) if len(spans) % 2 else (spans[mid - 1] + spans[mid]) / 2.0

    ach_total = fetch_query("SELECT COUNT(*) as Total FROM Achievements") or []
    ach_unlocked = fetch_query(
        "SELECT COUNT(*) as Unlocked FROM AchievementUnlocks WHERE ProfileID = ?",
        (profile_id,)) or []
    ach_recent = fetch_query(f"""
        SELECT TOP {TOP_N_DEFAULT} a.Name, a.Category, au.UnlockDate
        FROM AchievementUnlocks au
        JOIN Achievements a ON a.AchievementID = au.AchievementID
        WHERE au.ProfileID = ?
        ORDER BY au.UnlockDate DESC
    """, (profile_id,)) or []

    streak = calculate_review_streak(profile_id)

    return jsonify({
        'range': range_key,
        'streak': {
            'current': int(streak.get('current_streak', 0) or 0),
            'longest': int(streak.get('longest_streak', 0) or 0),
            'lastReview': streak.get('last_review'),
        },
        'knowledge': knowledge,
        'categories': [
            {
                'category': r.get('CategoryName'),
                'facts': int(r.get('Facts') or 0),
                'known': int(r.get('Known') or 0),
                'pct': round((int(r.get('Known') or 0) / int(r.get('Facts') or 1)) * 100, 1),
                'reviews': int(r.get('Reviews') or 0),
                'favourites': int(r.get('Favourites') or 0),
                'questionCoverage': round(
                    (int(r.get('WithQuestions') or 0) / int(r.get('Facts') or 1)) * 100, 1),
            } for r in categories
        ],
        'heatmap': heatmap,
        'velocity': {'medianDays': median, 'count': len(spans)},
        'achievements': {
            'unlocked': int(ach_unlocked[0]['Unlocked']) if ach_unlocked else 0,
            'total': int(ach_total[0]['Total']) if ach_total else 0,
            'recent': [
                {'name': r.get('Name'), 'category': r.get('Category'), 'at': r.get('UnlockDate')}
                for r in ach_recent
            ],
        },
    })
```

- [ ] **Step 5: Run the tests**

Run: `pytest tests/test_analytics.py -q -o addopts=""` → **PASS**.
Then the full suite: `pytest -m "not integration" -q -o addopts=""` → 0 failed.

Note `chart_data()` also calls `calculate_review_streak`; its `reviewStreak` payload now reports a log-derived longest. That is the intended correction, not a regression.

- [ ] **Step 6: Verify against the real database**

Restart Flask (kill stale `analytics_factdari.py` processes first — `TEMPLATES_AUTO_RELOAD` is off and duplicates on port 5000 have caused false readings repeatedly), then:

```bash
curl -s "http://localhost:5000/api/progress?range=30d" | head -c 800
curl -s "http://localhost:5000/api/progress?range=bogus" | python -c "import sys,json; print(json.load(sys.stdin)['range'])"
```
The second must print `30d`. Put both outputs in your report.

- [ ] **Step 7: Commit**

```bash
git add analytics_factdari.py tests/test_analytics.py
git commit -m "feat: add /api/progress and settle the streak definition

The streak is now review-derived throughout. calculate_review_streak
previously took current from FactLogs but longest from
GamificationProfile.LongestStreak - a check-in high-water mark - so one
tile could show two different definitions. Longest now comes from the
same date sequence.

One category query replaces seven overlapping charts."
```

---

### Task 2: `ChartFrame` and the knowledge chart

**Files:** create `static/js/chart-frame.js`; modify `templates/analytics_factdari.html`, `static/js/views/progress.js` (create), `static/css/components.css`, tests.

**Why `ChartFrame` exists:** spec §9.2. Phase 3 drew its chart directly into `.panel-body`, which sets no height, while using `responsive: true` with `maintainAspectRatio: false` — inside an auto-height parent that is the classic resize feedback loop. It settled only because the canvas carried a `height` attribute. Phase 4 adds two more charts; make the bounded height explicit and bake in the accessible-name pattern so no future chart can forget it.

**Interfaces:** `export function chartFrame({id, label, height})` returns the markup string for a bounded chart host with `role="img"`, an `aria-label`, and a `.visually-hidden` fallback container; `export function setChartFallback(id, headers, rows, caption)` populates it.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_js.py` (add `"chart-frame.js"` and `"views/progress.js"` to `MODULES`):

```python
def test_chart_frame_bakes_in_the_accessible_name():
    src = _strip_comments(_src("chart-frame.js"))
    assert 'role="img"' in src
    assert "aria-label" in src
    assert "visually-hidden" in src


def test_chart_frame_escapes_its_inputs():
    src = _strip_comments(_src("chart-frame.js"))
    assert "escapeHtml" in src
```

Add to `tests/test_dashboard_css.py` (add `"chart-frame"` to `REQUIRED_CLASSES`):

```python
def test_chart_frame_bounds_its_height():
    """Spec 9.2: responsive + maintainAspectRatio:false inside an auto-height
    parent is a resize feedback loop. The frame must bound it."""
    src = _strip_comments(_src("components.css"))
    block = re.search(r"\.chart-frame[^{]*\{([^}]*)\}", src)
    assert block, ".chart-frame is not defined"
    assert "height" in block.group(1)
```

- [ ] **Step 2: Run to verify it fails.** `pytest -m "not integration" -q -o addopts=""` → FAIL.

- [ ] **Step 3: Write `static/js/chart-frame.js`**

```javascript
import { escapeHtml } from './format.js';

// A bounded host for a chart, with the accessible-name pattern baked in so no
// chart can ship without one. Chart.js with responsive + maintainAspectRatio
// false needs a parent of known height, or it grows on every resize tick.
export function chartFrame({ id, label, height = 220 }) {
  return (
    '<div class="chart-frame" style="height:' + Number(height) + 'px">' +
    '<canvas id="' + escapeHtml(id) + '" role="img" aria-label="' + escapeHtml(label) + '"></canvas>' +
    '</div>' +
    '<div class="visually-hidden" id="' + escapeHtml(id) + '-table"></div>'
  );
}

// Screen readers get the numbers, not an opaque image.
export function setChartFallback(id, headers, rows, caption) {
  const host = document.getElementById(id + '-table');
  if (!host) return;
  const head = headers.map((h) => '<th>' + escapeHtml(h) + '</th>').join('');
  const body = rows.map((r) =>
    '<tr>' + r.map((cell) => '<td>' + escapeHtml(String(cell)) + '</td>').join('') + '</tr>'
  ).join('');
  host.innerHTML =
    '<table><caption>' + escapeHtml(caption) + '</caption>' +
    '<thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}
```

The inline `style="height:Npx"` is a layout dimension, not a colour — it does not violate the no-literal-colour rule. `Number(height)` keeps it non-injectable.

- [ ] **Step 4: Add `.chart-frame` to `components.css`**

```css
/* --- ChartFrame ----------------------------------------------------- */
/* Chart.js with responsive + maintainAspectRatio:false needs a parent of
   known height. Without one it grows a little on every resize tick. */

.chart-frame {
  position: relative;
  width: 100%;
  min-height: 120px;
}

.chart-frame > canvas {
  width: 100% !important;
  height: 100% !important;
}
```

- [ ] **Step 5: Add the Progress section to the template**

Replace Progress's `<section>` body (keep its `<h2>`), adding a range selector and five containers:

```html
        <div class="page-header">
          <h2>Progress</h2>
          <span class="spacer"></span>
          <div class="range-selector" id="progress-range" role="group" aria-label="Time range">
            <button type="button" data-range="7d" aria-pressed="false">7D</button>
            <button type="button" data-range="30d" aria-pressed="true">30D</button>
            <button type="button" data-range="6m" aria-pressed="false">6M</button>
            <button type="button" data-range="all" aria-pressed="false">ALL</button>
          </div>
        </div>

        <div class="kpi-strip" id="progress-kpis"></div>

        <div class="panel">
          <div class="panel-head"><h3>Knowledge over time</h3><span class="spacer"></span></div>
          <div class="panel-body" id="progress-knowledge"></div>
        </div>

        <div class="panel">
          <div class="panel-head"><h3>Category mastery</h3><span class="spacer"></span></div>
          <div class="panel-body" id="progress-categories-bar"></div>
          <div class="panel-body"><div class="table-scroll" id="progress-categories"></div></div>
        </div>

        <div class="panel">
          <div class="panel-head"><h3>Review rhythm</h3><span class="spacer"></span></div>
          <div class="panel-body"><div class="table-scroll" id="progress-heatmap"></div></div>
        </div>

        <div class="panel">
          <div class="panel-head"><h3>Achievements</h3><span class="spacer"></span></div>
          <div class="panel-body" id="progress-achievements"></div>
        </div>
```

- [ ] **Step 6: Write `views/progress.js` with the knowledge chart and range selector**

Create `static/js/views/progress.js`:

```javascript
import { fetchJson } from '../api.js';
import { escapeHtml, formatDate, formatDateTime } from '../format.js';
import { registerChart, token } from '../charts.js';
import { chartFrame, setChartFallback } from '../chart-frame.js';

let currentRange = '30d';

function renderKnowledge(rows) {
  const host = document.getElementById('progress-knowledge');
  if (!host) return;
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">Nothing learned in this range yet.</p>';
    return;
  }
  const total = rows.reduce((sum, r) => sum + r.known, 0);
  host.innerHTML = chartFrame({
    id: 'progress-knowledge-chart',
    label: 'Facts marked known per day, ' + total + ' total in this range',
    height: 220,
  });
  const canvas = document.getElementById('progress-knowledge-chart');
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
  const chart = new Chart(canvas, {
    type: 'line',
    data: {
      labels: rows.map((r) => formatDate(r.date)),
      datasets: [
        { label: 'Known', data: rows.map((r) => r.known),
          borderColor: token('accent'), factdariToken: 'accent',
          backgroundColor: token('accent'), fill: false },
        { label: 'Added', data: rows.map((r) => r.added),
          borderColor: token('text-muted'), factdariToken: 'text-muted',
          backgroundColor: token('text-muted'), fill: false },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  });
  registerChart('progress-knowledge', chart);
  setChartFallback('progress-knowledge-chart', ['Date', 'Known', 'Added'],
    rows.map((r) => [formatDate(r.date), r.known, r.added]),
    'Facts known and added per day');
}

export async function renderProgress(range) {
  currentRange = range || currentRange;
  const data = await fetchJson('/api/progress?range=' + encodeURIComponent(currentRange));
  renderKnowledge(data.knowledge);
  return data;
}

export function initRange() {
  const group = document.getElementById('progress-range');
  if (!group) return;
  group.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-range]');
    if (!button) return;
    group.querySelectorAll('button[data-range]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b === button));
    });
    renderProgress(button.dataset.range).catch((err) =>
      console.error('FactDari: could not load Progress', err));
  });
}
```

Wire `initRange()` and a first `renderProgress()` from `app.js` when Progress becomes visible.

- [ ] **Step 7: Run the tests and verify in the browser.** Restart Flask, hard-reload, click each range button, confirm the chart redraws and `aria-pressed` moves. Report what you saw.

- [ ] **Step 8: Commit**

```bash
git add static/js/chart-frame.js static/js/views/progress.js static/css/components.css templates/analytics_factdari.html tests/
git commit -m "feat: add ChartFrame and the knowledge-over-time chart

ChartFrame bounds the chart height explicitly and bakes in role=img,
aria-label and a hidden data-table fallback, so no future chart can
ship without an accessible name."
```

---

### Task 3: The category mastery table and top-N bar

**Files:** modify `static/js/views/progress.js`, tests.

**Why this matters:** it replaces seven overlapping category charts, including the 16-slice pie where Technology and DIY got the identical blue. Sixteen categories exceed both the 6-colour ramp cap and the 15-category bar guidance, so: a **sorted horizontal bar of the top 6 by fact count with direct labels**, plus the full table beneath.

- [ ] **Step 1: Write the failing test**

```python
def test_category_bar_respects_the_six_colour_cap():
    """16 categories exceeded the ramp and produced duplicate colours."""
    src = _strip_comments(_src("views/progress.js"))
    assert re.search(r"slice\(0,\s*6\)", src), (
        "the category bar must cap at 6 series; the rest live in the table"
    )
```

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Add the renderers**

```javascript
function renderCategoryBar(categories) {
  const host = document.getElementById('progress-categories-bar');
  if (!host) return;
  if (!categories.length) {
    host.innerHTML = '<p class="empty-state">No categories yet.</p>';
    return;
  }
  const top = categories.slice(0, 6);
  host.innerHTML = chartFrame({
    id: 'progress-categories-chart',
    label: 'Top ' + top.length + ' categories by fact count',
    height: 200,
  });
  const canvas = document.getElementById('progress-categories-chart');
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: top.map((c) => c.category),
      datasets: [{ label: 'Facts', data: top.map((c) => c.facts),
                   backgroundColor: token('accent'), factdariToken: 'accent' }],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true, ticks: { precision: 0 } },
                y: { grid: { display: false } } },
    },
  });
  registerChart('progress-categories', chart);
  setChartFallback('progress-categories-chart', ['Category', 'Facts'],
    top.map((c) => [c.category, c.facts]), 'Top categories by fact count');
}

function renderCategoryTable(categories) {
  const host = document.getElementById('progress-categories');
  if (!host) return;
  if (!categories.length) {
    host.innerHTML = '<p class="empty-state">No categories yet.</p>';
    return;
  }
  const head = ['Category', 'Facts', 'Known', '%', 'Reviews', 'Favourites', 'Questions %'];
  const rows = categories.map((c) =>
    '<tr>' +
    '<td>' + escapeHtml(c.category || '') + '</td>' +
    '<td class="num">' + escapeHtml(String(c.facts)) + '</td>' +
    '<td class="num">' + escapeHtml(String(c.known)) + '</td>' +
    '<td class="num">' + escapeHtml(String(c.pct)) + '</td>' +
    '<td class="num">' + escapeHtml(String(c.reviews)) + '</td>' +
    '<td class="num">' + escapeHtml(String(c.favourites)) + '</td>' +
    '<td class="num">' + escapeHtml(String(c.questionCoverage)) + '</td>' +
    '</tr>').join('');
  host.innerHTML =
    '<table class="data-table"><thead><tr>' +
    head.map((h, i) => '<th' + (i ? ' class="num"' : '') + '>' + escapeHtml(h) + '</th>').join('') +
    '</tr></thead><tbody>' + rows + '</tbody></table>';
}
```

Call both from `renderProgress`.

- [ ] **Step 4: Run tests, verify in browser, commit.**

```bash
git commit -m "feat: replace seven category charts with one mastery table

The 16-slice pie exceeded the six-colour ramp and gave Technology and
DIY the same blue. Top six by fact count get a sorted bar with direct
labels; every category lives in the table."
```

---

### Task 4: The rhythm heatmap

**Files:** modify `static/js/views/progress.js`, `static/css/components.css`, tests.

**Why a table:** 7 × 24 counts are tabular. A real `<table>` is semantic, screen-reader navigable without a separate fallback, and token-styleable. The old build drew 720 divs for 30 days and showed 2 values; this aggregates lifetime and is 168 cells.

- [ ] **Step 1: Write the failing test**

```python
def test_heatmap_is_a_real_table_with_headers():
    """7x24 counts are tabular data; a div grid is not navigable."""
    src = _strip_comments(_src("views/progress.js"))
    assert "<th" in src and "heatmap" in src.lower()


def test_heatmap_cells_carry_a_numeric_label_not_only_colour():
    """Spec 4.5: colour must never be the only channel."""
    src = _strip_comments(_src("views/progress.js"))
    assert re.search(r"aria-label|title=", src)
```

Add `"heatmap"` and `"heat-cell"` to `REQUIRED_CLASSES` in `tests/test_dashboard_css.py`.

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Add the styles**

```css
/* --- Heatmap -------------------------------------------------------- */
/* Intensity is carried by a token-driven opacity over the accent, so it
   follows the theme. Every cell also states its count for screen readers -
   colour is never the only channel. */

.heatmap {
  border-collapse: collapse;
  font-size: var(--fs-label);
}

.heatmap th {
  padding: 2px var(--space-1);
  color: var(--text-muted);
  font-weight: var(--fw-label);
  text-align: center;
  white-space: nowrap;
}

.heatmap th[scope="row"] {
  text-align: right;
  padding-right: var(--space-2);
}

.heat-cell {
  width: 14px;
  height: 14px;
  padding: 0;
  border: 1px solid var(--bg);
  background: var(--surface-sunken);
}
```

Intensity is applied inline as `background-color: var(--accent); opacity: <0..1>` — a token reference, not a literal.

- [ ] **Step 4: Add the renderer**

```javascript
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function renderHeatmap(grid) {
  const host = document.getElementById('progress-heatmap');
  if (!host) return;
  const peak = Math.max(1, ...grid.flat());
  if (peak <= 1 && grid.flat().every((v) => v === 0)) {
    host.innerHTML = '<p class="empty-state">No reviews recorded yet.</p>';
    return;
  }
  const hours = Array.from({ length: 24 }, (_, h) => h);
  const head = '<tr><td></td>' +
    hours.map((h) => '<th scope="col">' + (h % 6 === 0 ? h : '') + '</th>').join('') + '</tr>';
  const body = grid.map((row, d) =>
    '<tr><th scope="row">' + DAYS[d] + '</th>' +
    row.map((count, h) => {
      const intensity = count === 0 ? 0 : 0.15 + 0.85 * (count / peak);
      const style = count === 0
        ? ''
        : ' style="background-color: var(--accent); opacity: ' + intensity.toFixed(2) + '"';
      return '<td class="heat-cell"' + style +
        ' title="' + escapeHtml(DAYS[d] + ' ' + h + ':00 — ' + count + ' reviews') + '"' +
        ' aria-label="' + escapeHtml(DAYS[d] + ' ' + h + ':00, ' + count + ' reviews') + '"></td>';
    }).join('') + '</tr>').join('');
  host.innerHTML =
    '<table class="heatmap"><caption class="visually-hidden">' +
    'Reviews by day of week and hour, lifetime</caption>' +
    '<thead>' + head + '</thead><tbody>' + body + '</tbody></table>';
}
```

- [ ] **Step 5: Run tests, verify in browser, commit.**

---

### Task 5: KPIs, achievements, and the Today streak switch

**Files:** modify `static/js/views/progress.js`, `static/js/views/today.js`, tests.

- [ ] **Step 1: Write the failing test**

```python
def test_today_uses_the_review_derived_streak():
    """Spec 9.1: one definition across the app - days actually reviewed."""
    src = _strip_comments(_src("views/today.js"))
    assert "reviewStreak" in src or "streak" in src


def test_achievements_note_their_different_streak_basis():
    """Streak achievements track check-ins, not the displayed review streak.
    Surfacing that beats two unexplained numbers."""
    src = _strip_comments(_src("views/progress.js"))
    assert "check-in" in src.lower()
```

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Add the Progress KPI strip and achievements panel**

```javascript
function renderProgressKpis(data) {
  const host = document.getElementById('progress-kpis');
  if (!host) return;
  const v = data.velocity.medianDays;
  const tiles = [
    ['Review streak', data.streak.current, 'best ' + data.streak.longest],
    ['Known', data.categories.reduce((s, c) => s + c.known, 0), ''],
    ['Median days to know', v === null ? '—' : v, data.velocity.count + ' facts'],
    ['Achievements', data.achievements.unlocked + ' / ' + data.achievements.total, ''],
  ];
  host.innerHTML = tiles.map(([label, value, delta]) =>
    '<div class="kpi">' +
    '<div class="kpi-label">' + escapeHtml(label) + '</div>' +
    '<div class="kpi-value">' + escapeHtml(String(value)) + '</div>' +
    (delta ? '<div class="kpi-delta">' + escapeHtml(delta) + '</div>' : '') +
    '</div>').join('');
}

function renderAchievements(ach) {
  const host = document.getElementById('progress-achievements');
  if (!host) return;
  const recent = ach.recent.length
    ? '<div class="feed">' + ach.recent.map((a) =>
        '<div class="feed-item" data-type="achievement">' +
        '<span class="feed-time">' + escapeHtml(formatDateTime(a.at)) + '</span>' +
        '<span class="feed-type">unlocked</span>' +
        '<span class="feed-title">' + escapeHtml(a.name || '') + '</span>' +
        '<span class="feed-detail">' + escapeHtml(a.category || '') + '</span>' +
        '</div>').join('') + '</div>'
    : '<p class="empty-state">No achievements unlocked yet.</p>';
  host.innerHTML = recent +
    '<p class="panel-note">Streak achievements are awarded on daily check-in, ' +
    'which can differ from the review streak shown above.</p>';
}
```

That note is the honest surfacing of the accepted mismatch — do not remove it.

- [ ] **Step 4: Switch Today's streak KPI**

`views/today.js` currently reads `kpis.streak` / `kpis.longestStreak` from `/api/today`, which come from `GamificationProfile`. Change `/api/today`'s `kpis` to use `calculate_review_streak(profile_id)` instead, so both views report the same thing:

```python
    review_streak = calculate_review_streak(profile_id)
    ...
        'streak': int(review_streak.get('current_streak', 0) or 0),
        'longestStreak': int(review_streak.get('longest_streak', 0) or 0),
```

and relabel the Today tile from `'Streak'` to `'Review streak'`.

- [ ] **Step 5: Run the full suite, verify both views in the browser, commit.**

---

## Phase 4 exit criteria

- [ ] `pytest -m "not integration" -q -o addopts=""` — 0 failed, 0 xfailed
- [ ] `/api/progress?range=bogus` returns `range: "30d"`, never reaching SQL
- [ ] Progress renders KPIs, knowledge chart, category bar + table, heatmap and achievements with real values
- [ ] Every range button redraws the chart and moves `aria-pressed`
- [ ] Today and Progress show the **same** streak number
- [ ] Theme toggle restyles every chart without a reload
- [ ] Every `<canvas>` has `role="img"`, an `aria-label`, and a populated hidden table
- [ ] No horizontal scroll at 768 / 1024 / 1440; heatmap scrolls inside its own container
- [ ] Console clean

---

## What Phase 4 deliberately does not do

Sorting on the mastery table waits for `table.js` in **Phase 5**, which per spec §9.3 must **replace** `renderSimpleTable` rather than extend it.
