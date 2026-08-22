# UI Rebuild — Phase 3: Today View — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put real data on the screen — a `/api/today` endpoint and a Today view with a KPI strip, a 14-day review-activity chart, a unified activity feed, and two supporting panels.

**Architecture:** The first per-view endpoint splits off the 1,461-line `chart_data()` monolith, reusing its existing queries verbatim where they already exist and adding one new UNION query for the feed. On the frontend, a small `api.js` fetch wrapper feeds `views/today.js`, which renders into the shell Phase 2 built.

**Tech Stack:** Flask/Jinja2, `pyodbc` against SQL Server, vanilla ES modules, Chart.js (vendored locally). No build tooling, no new dependencies.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md) — §2.1 defines this view; §7 and §8 carry obligations into it.

**Predecessors:** [Phase 1 — Tokens](2026-08-21-ui-rebuild-phase-1-tokens.md), [Phase 2 — Shell](2026-08-21-ui-rebuild-phase-2-shell.md), both complete.

## Global Constraints

- **All datetimes via `dbo.LondonNow()`.** Never `GETDATE()`, never Python `date.today()` for comparisons against `ReviewDate` or `LastCheckinDate`.
- **Every query filters by the active `ProfileID`** — `Facts.CreatedBy` / `Categories.CreatedBy` for content, `ReviewSessions.ProfileID` for logs.
- **Flask emits naive ISO datetimes** via `NaiveDatetimeJSONProvider`. Do not reintroduce `http_date()`.
- **UK formats, browser-side only:** `formatDate` / `formatDateTime` from `format.js`. Never `toLocaleDateString`, `toLocaleString`, or `isoformat()` for display.
- **Never write a literal colour** in CSS, JS, or the template. Chart colours come from `token()` / `categoricalRamp()`.
- **Categorical ramp capped at 6**, enforced by a throw.
- **Radius 0, no shadows, no gradients.** Chart bar radius 0, `Chart.defaults.animation = false`.
- **Escape database content** with `escapeHtml` from `format.js` before it reaches `innerHTML`.
- **Tabular numerals** on every number: `var(--font-mono)` + `font-variant-numeric: tabular-nums` (the `.num` / `.kpi-value` classes already do this).
- New endpoints carry the same decorators as `/api/chart-data`: `@csrf.exempt` and `@limiter.limit(...)`.
- Do NOT touch `factdari.py`, `gamification.py`, `tokens.json`, `tokens_generated.py`, or `scripts/build_tokens.py`.

---

## File Structure

| File | Responsibility |
|---|---|
| `analytics_factdari.py` *(modify)* | Add `/api/today` and its query helpers. Leave `chart_data()` alone. |
| `static/js/api.js` *(create)* | `fetchJson()` — one place for fetch, HTTP errors, and JSON parsing. |
| `static/js/views/today.js` *(create)* | Renders the Today view from the endpoint payload. |
| `static/js/charts.js` *(modify)* | Add the per-chart guard spec §8.1 requires before the first chart is registered. |
| `static/css/components.css` *(modify)* | `.feed`, `.feed-item` styling. |
| `templates/analytics_factdari.html` *(modify)* | Replace Today's empty state with its panel containers. |
| `tests/test_analytics.py` *(modify)* | Endpoint shape, scoping, and SQL-convention tests. |
| `tests/test_dashboard_js.py` *(modify)* | Module tests for `api.js` and `views/today.js`. |
| `tests/test_dashboard_css.py` *(modify)* | Feed component tests. |

---

## Scoping decisions, stated explicitly

**`table.js` moves to Phase 5, not here.** Phase 2's plan said Phase 3 would build it. Having now looked at what Today actually needs: the activity feed is a chronological list, and "Due for refresh" is a fixed top-10 ordering. Neither sorts, searches, or paginates. Building a general DataTable engine against them would be guesswork that Phase 5 — which has the real facts and sessions tables — would rewrite. Phase 5 builds it against real requirements.

**`ActivityFeed` and `ChartFrame` from spec §4.1 land here**, as Phase 2 deferred them to.

**The feed includes deleted facts, deliberately.** CLAUDE.md's deleted-fact policy filters ghost rows out of *ranking* tables. The feed is not a ranking — it is a timeline of what happened, and a deletion is itself an event worth showing. So it follows the Recent AI Usage Log precedent and uses `COALESCE(f.Content, rl.FactContentSnapshot, 'Deleted fact')`, which `FactLogs.FactContentSnapshot` exists precisely to support.

---

### Task 1: The `/api/today` endpoint

**Files:**
- Modify: `analytics_factdari.py`
- Modify: `tests/test_analytics.py`

**Interfaces:**
- Consumes: existing module-level `fetch_query`, `get_default_profile_id`, `calculate_review_streak`, `limiter`, `csrf`, `config`.
- Produces: `GET /api/today` returning
  ```
  {
    "kpis":       {"streak": int, "longestStreak": int, "viewedToday": int,
                   "known": int, "level": int, "xp": int,
                   "xpIntoLevel": int, "xpForLevel": int},
    "activity":   [{"date": "YYYY-MM-DD", "reviews": int}, ...],   # 14 entries, zero-filled
    "dueForRefresh": [{"content": str, "category": str, "countdown": int}, ...],
    "categoriesToday": [{"category": str, "count": int}, ...],
    "feed":       [{"at": "ISO", "type": str, "title": str, "detail": str}, ...]
  }
  ```
  `type` is one of `view`, `add`, `edit`, `delete`, `achievement`, `question`.

- [ ] **Step 1: Write the failing test**

Append to `tests/test_analytics.py`:

```python
class TestTodayEndpoint:
    """The first per-view endpoint split out of the chart_data monolith."""

    def _client(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            app.config['TESTING'] = True
            return app.test_client()

    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            rules = [rule.rule for rule in app.url_map.iter_rules()]
            assert '/api/today' in rules

    def test_returns_the_documented_top_level_keys(self):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1), \
             patch.object(a, 'calculate_review_streak', return_value={}):
            a.app.config['TESTING'] = True
            resp = a.app.test_client().get('/api/today')
            assert resp.status_code == 200
            payload = json.loads(resp.data)
            for key in ('kpis', 'activity', 'dueForRefresh', 'categoriesToday', 'feed'):
                assert key in payload, f"missing top-level key: {key}"

    def test_kpis_have_every_documented_field(self):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1), \
             patch.object(a, 'calculate_review_streak', return_value={}):
            a.app.config['TESTING'] = True
            payload = json.loads(a.app.test_client().get('/api/today').data)
            for field in ('streak', 'longestStreak', 'viewedToday', 'known',
                          'level', 'xp', 'xpIntoLevel', 'xpForLevel'):
                assert field in payload['kpis'], f"missing kpi: {field}"

    def test_activity_is_zero_filled_to_fourteen_days(self):
        """A sparse review history must still draw a continuous 14-day axis."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1), \
             patch.object(a, 'calculate_review_streak', return_value={}):
            a.app.config['TESTING'] = True
            payload = json.loads(a.app.test_client().get('/api/today').data)
            assert len(payload['activity']) == 14
            assert all(row['reviews'] == 0 for row in payload['activity'])
            dates = [row['date'] for row in payload['activity']]
            assert dates == sorted(dates), "activity must be chronological"

    def test_endpoint_carries_the_same_decorators_as_chart_data(self):
        """Read-only API routes are CSRF-exempt and rate-limited."""
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index("@app.route('/api/today')")
        block = src[start:src.index('def today_data')]
        assert '@csrf.exempt' in block, "/api/today must be CSRF-exempt like /api/chart-data"
        assert '@limiter.limit' in block, "/api/today must be rate-limited like /api/chart-data"


class TestTodaySqlConventions:
    """CLAUDE.md conventions the Today queries must honour."""

    def _sources(self):
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()

    def test_today_queries_use_london_now_not_getdate(self):
        src = self._sources()
        start = src.index('def today_data')
        end = src.index('def ', start + 10)
        block = src[start:end]
        assert 'GETDATE()' not in block, "use dbo.LondonNow(), never GETDATE()"

    def test_feed_query_preserves_deleted_facts_via_snapshot(self):
        """A deletion is itself a feed event; FactContentSnapshot keeps it readable."""
        src = self._sources()
        assert 'FactContentSnapshot' in src
        assert 'Deleted fact' in src

    def test_feed_query_scopes_every_union_branch_by_profile(self):
        src = self._sources()
        start = src.index('FEED_QUERY')
        block = src[start:start + 4000]
        assert block.count('ProfileID = ?') >= 3, (
            "each UNION branch must be scoped: sessions, achievements, questions"
        )
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_analytics.py -q -o addopts=""`
Expected: **FAIL** — `/api/today` does not exist.

`pytest-html` is NOT installed in this venv, so bare `pytest` fails on `--html`. Always pass `-o addopts=""`.

- [ ] **Step 3: Add the feed query constant**

Insert near the other module-level constants in `analytics_factdari.py` (just below the `TOP_N_*` block):

```python
# One timeline replacing four separate "recent X" tables. Deleted facts are
# INCLUDED here on purpose: the deleted-fact policy filters ghost rows out of
# ranking tables, but this is a record of what happened, and a deletion is
# itself an event. FactLogs.FactContentSnapshot exists to keep those readable.
FEED_QUERY = """
SELECT TOP {top_n} * FROM (
    SELECT
        rl.ReviewDate AS EventAt,
        CASE
            WHEN rl.Action IN ('add', 'edit', 'delete') THEN rl.Action
            ELSE 'view'
        END AS EventType,
        COALESCE(f.Content, rl.FactContentSnapshot, 'Deleted fact') AS Title,
        COALESCE(c.CategoryName, '') AS Detail
    FROM FactLogs rl
    JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
    LEFT JOIN Facts f ON f.FactID = rl.FactID
    LEFT JOIN Categories c
           ON c.CategoryID = COALESCE(f.CategoryID, rl.CategoryIDSnapshot)
    WHERE rs.ProfileID = ?
      AND COALESCE(rl.TimedOut, 0) = 0

    UNION ALL

    SELECT
        au.UnlockDate AS EventAt,
        'achievement' AS EventType,
        a.Name AS Title,
        COALESCE(a.Category, '') AS Detail
    FROM AchievementUnlocks au
    JOIN Achievements a ON a.AchievementID = au.AchievementID
    WHERE au.ProfileID = ?

    UNION ALL

    SELECT
        ql.QuestionShownAt AS EventAt,
        'question' AS EventType,
        COALESCE(f.Content, 'Question') AS Title,
        COALESCE(c.CategoryName, '') AS Detail
    FROM QuestionLogs ql
    JOIN Questions q ON q.QuestionID = ql.QuestionID
    LEFT JOIN Facts f ON f.FactID = q.FactID
    LEFT JOIN Categories c ON c.CategoryID = f.CategoryID
    WHERE ql.ProfileID = ?
) AS feed
ORDER BY EventAt DESC
"""
```

- [ ] **Step 4: Add the endpoint**

Insert immediately after the `chart_data()` function ends (before `calculate_review_streak`):

```python
@app.route('/api/today')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def today_data():
    """Data for the Today view: KPIs, 14-day activity, feed, and two panels."""
    profile_id = get_default_profile_id()

    # Anchor the window to the SQL London date so the rightmost bar is the same
    # day FactLogs.ReviewDate was written with.
    try:
        rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = rows[0]['today'] if rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date for Today window: {e}")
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

    window_days = 14
    window_start = today - timedelta(days=window_days - 1)

    def one(query, params=None, default=None):
        try:
            rows = fetch_query(query, params)
            return rows[0] if rows else (default or {})
        except pyodbc.Error as e:
            logger.warning(f"Today query failed: {e}")
            return default or {}

    profile = one("""
        SELECT TOP 1 XP, Level, CurrentStreak, LongestStreak
        FROM GamificationProfile
        WHERE ProfileID = ?
        ORDER BY ProfileID
    """, (profile_id,))

    viewed_today = one("""
        SELECT COUNT(DISTINCT rl.FactID) as ViewedTodayCount
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE CONVERT(date, rl.ReviewDate) = CONVERT(date, dbo.LondonNow())
          AND (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
    """, (profile_id,))

    known = one("""
        SELECT COUNT(*) as KnownCount
        FROM ProfileFacts
        WHERE ProfileID = ? AND IsEasy = 1
    """, (profile_id,))

    activity_rows = fetch_query("""
        SELECT CONVERT(varchar, rl.ReviewDate, 23) as Date, COUNT(*) as Reviews
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE rl.ReviewDate >= ?
          AND (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
        GROUP BY CONVERT(varchar, rl.ReviewDate, 23)
    """, (window_start.strftime('%Y-%m-%d'), profile_id)) or []

    by_date = {str(r['Date']): int(r['Reviews'] or 0) for r in activity_rows}
    activity = []
    for offset in range(window_days):
        day = window_start + timedelta(days=offset)
        key = day.strftime('%Y-%m-%d')
        activity.append({'date': key, 'reviews': by_date.get(key, 0)})

    due = fetch_query(f"""
        SELECT TOP {TOP_N_DEFAULT}
            f.Content, f.QuestionsRefreshCountdown, c.CategoryName
        FROM Facts f
        JOIN Categories c ON f.CategoryID = c.CategoryID
        WHERE f.CreatedBy = ? AND c.IsActive = 1
        ORDER BY f.QuestionsRefreshCountdown ASC
    """, (profile_id,)) or []

    categories_today = fetch_query("""
        SELECT c.CategoryName, COUNT(DISTINCT rl.FactID) as ViewedCount
        FROM Categories c
        INNER JOIN Facts f ON c.CategoryID = f.CategoryID
        INNER JOIN FactLogs rl ON f.FactID = rl.FactID
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE CONVERT(date, rl.ReviewDate) = CONVERT(date, dbo.LondonNow())
          AND (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
          AND c.CreatedBy = ?
          AND f.CreatedBy = ?
        GROUP BY c.CategoryName
        ORDER BY COUNT(DISTINCT rl.FactID) DESC
    """, (profile_id, profile_id, profile_id)) or []

    feed_rows = fetch_query(
        FEED_QUERY.format(top_n=TOP_N_REVIEWS),
        (profile_id, profile_id, profile_id),
    ) or []

    xp = int((profile or {}).get('XP', 0) or 0)
    level = int((profile or {}).get('Level', 1) or 1)
    # level_progress is the module-level function extracted in Step 5 - the
    # single implementation of the banded curve, shared with chart_data().
    progress = level_progress(xp, level)
    xp_into = int(progress.get('xp_into_level', 0) or 0)
    xp_for = int(progress.get('next_level_requirement', 0) or 0)

    return jsonify({
        'kpis': {
            'streak': int((profile or {}).get('CurrentStreak', 0) or 0),
            'longestStreak': int((profile or {}).get('LongestStreak', 0) or 0),
            'viewedToday': int((viewed_today or {}).get('ViewedTodayCount', 0) or 0),
            'known': int((known or {}).get('KnownCount', 0) or 0),
            'level': level,
            'xp': xp,
            'xpIntoLevel': xp_into,
            'xpForLevel': xp_for,
        },
        'activity': activity,
        'dueForRefresh': [
            {
                'content': r.get('Content'),
                'category': r.get('CategoryName'),
                'countdown': int(r.get('QuestionsRefreshCountdown') or 0),
            } for r in due
        ],
        'categoriesToday': [
            {'category': r.get('CategoryName'), 'count': int(r.get('ViewedCount') or 0)}
            for r in categories_today
        ],
        'feed': [
            {
                'at': r.get('EventAt'),
                'type': r.get('EventType'),
                'title': r.get('Title'),
                'detail': r.get('Detail'),
            } for r in feed_rows
        ],
    })
```

- [ ] **Step 5: Extract `level_progress` to module level — do NOT reimplement it**

`chart_data()` defines `level_progress()` as a **closure**, so `today_data` cannot call it. Do not write a second version: the real curve is not a simple band lookup. It derives the constant-band step as `(total_xp_l100 − EARLY_SUM) // (const_levels + 1)`, gives level 99 the leftover remainder, returns 0 at level 100+, and clamps `xp_into` to `need_next`. `LEVELING_CONFIG` has **no `const_step` key** — anything that assumes one is wrong. Two copies of this arithmetic would drift, and the XP figures on Today would silently disagree with the rest of the app.

**Move it, unchanged.** Cut the entire `def level_progress(xp_val: int, stored_level: int):` closure out of `chart_data()` (it currently begins around line 1241 and ends with its `return { 'level': ..., 'next_level_requirement': ... }`) and paste it at module level, just above `today_data`. Change nothing inside it. Then in `chart_data()`, the existing call site

```python
    gamify = level_progress(profile.get('XP') if profile else 0, profile.get('Level', 1) if profile else 1)
```

keeps working untouched, now resolving to the module-level function.

In `today_data`, call it and read its documented keys:

```python
    progress = level_progress(xp, level)
    xp_into = int(progress.get('xp_into_level', 0) or 0)
    xp_for = int(progress.get('next_level_requirement', 0) or 0)
```

Add a test pinning the two endpoints to the same source of truth:

```python
def test_level_progress_is_module_level_and_shared():
    """One curve, one implementation. Two copies would silently drift."""
    import analytics_factdari as a
    assert callable(getattr(a, 'level_progress', None)), (
        "level_progress must be module-level so /api/today can reuse it"
    )
    result = a.level_progress(0, 1)
    for key in ('level', 'xp', 'xp_into_level', 'xp_to_next', 'next_level_requirement'):
        assert key in result


def test_level_progress_matches_the_configured_total_at_level_99():
    """The constant band is derived from total_xp_l100, not a const_step key."""
    import analytics_factdari as a
    import config
    total = int(config.LEVELING_CONFIG['total_xp_l100'])
    consumed = sum(a.level_progress(0, lvl)['next_level_requirement'] for lvl in range(1, 100))
    assert consumed == total, (
        f"levels 1-99 should require exactly {total} XP, got {consumed}"
    )
```

- [ ] **Step 6: Run the test to verify it passes**

Run: `pytest tests/test_analytics.py -q -o addopts=""`
Expected: **PASS**.

- [ ] **Step 7: Verify against the real database**

The unit tests mock `pyodbc`. Confirm the SQL is actually valid:

```bash
python analytics_factdari.py
```
then in another shell:
```bash
curl -s http://localhost:5000/api/today | head -c 600
```

Expect real JSON with populated `kpis` and a 14-element `activity` array. A SQL error surfaces as a 500 or an empty payload with a warning in `logs/`. Stop the server afterwards. Record the output in your report.

- [ ] **Step 8: Commit**

```bash
git add analytics_factdari.py tests/test_analytics.py
git commit -m "feat: add the /api/today endpoint

First per-view endpoint split from the 1,461-line chart_data monolith.
Reuses its existing queries verbatim and adds one UNION query that
replaces four separate 'recent X' tables with a single timeline.

The feed includes deleted facts on purpose: the deleted-fact policy
filters ghost rows from ranking tables, but a deletion is itself an
event, and FactLogs.FactContentSnapshot exists to keep it readable."
```

---

### Task 2: `api.js`

**Files:**
- Create: `static/js/api.js`
- Modify: `tests/test_dashboard_js.py`

**Interfaces:**
- Produces: `export async function fetchJson(url)` — resolves to the parsed body, throws an `Error` carrying the status on a non-2xx response.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_js.py`, and add `"api.js"` and `"views/today.js"` to the `MODULES` tuple:

```python
def test_api_module_throws_on_http_error():
    """A 500 must not resolve as though it were data."""
    src = _strip_comments(_src("api.js"))
    assert "response.ok" in src or "res.ok" in src
    assert re.search(r"throw\s+new\s+Error", src)


def test_api_module_has_no_hardcoded_host():
    """Endpoints are same-origin; a hardcoded host breaks offline use."""
    src = _strip_comments(_src("api.js"))
    assert "http://" not in src and "https://" not in src
```

Note `_src` joins `JS_DIR` with the name, so `"views/today.js"` resolves correctly on Windows via `os.path.join`.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_js.py -q -o addopts=""`
Expected: **FAIL** — `api.js` does not exist.

- [ ] **Step 3: Write `static/js/api.js`**

```javascript
// One place for fetch, HTTP-status handling and JSON parsing, so no view has
// to remember that fetch() resolves happily on a 500.
export async function fetchJson(url) {
  const response = await fetch(url, { headers: { Accept: 'application/json' } });
  if (!response.ok) {
    const error = new Error('Request failed: ' + response.status + ' ' + url);
    error.status = response.status;
    throw error;
  }
  return response.json();
}
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/test_dashboard_js.py -q -o addopts=""`
Expected: **FAIL** still — `views/today.js` is in `MODULES` but does not exist yet. Create a placeholder so the module tests pass:

`static/js/views/today.js`:
```javascript
// Populated in Task 3.
export function renderToday() {}
```

Re-run. Expected: **PASS**.

- [ ] **Step 5: Commit**

```bash
git add static/js/api.js static/js/views/today.js tests/test_dashboard_js.py
git commit -m "feat: add the api.js fetch wrapper

fetch() resolves on a 500, so every view would otherwise have to
remember to check response.ok. One place handles it."
```

---

### Task 3: The KPI strip

**Files:**
- Modify: `templates/analytics_factdari.html`
- Modify: `static/js/views/today.js`, `static/js/app.js`
- Modify: `tests/test_dashboard_shell.py`

**Interfaces:**
- Consumes: `fetchJson` from `api.js`; `escapeHtml` from `format.js`; the `.kpi-strip` / `.kpi` / `.kpi-label` / `.kpi-value` / `.kpi-delta` classes from Phase 2.
- Produces: `export async function renderToday()` — fetches `/api/today` and populates the view. `app.js` calls it when Today becomes visible.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_shell.py`:

```python
def test_today_view_has_its_panel_containers():
    src = _template()
    for container in ("today-kpis", "today-activity", "today-feed",
                      "today-due", "today-categories"):
        assert f'id="{container}"' in src, f"missing container: {container}"


def test_today_view_no_longer_shows_the_phase_placeholder():
    src = _template()
    today = src[src.index('id="view-today"'):src.index('id="view-progress"')]
    assert "built in Phase 3" not in today
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_shell.py -q -o addopts=""`
Expected: **FAIL** — the containers do not exist and the placeholder is still there.

- [ ] **Step 3: Replace Today's section in the template**

```html
      <section class="view" id="view-today" data-view="today">
        <div class="page-header">
          <h2>Today</h2>
          <span class="spacer"></span>
        </div>

        <div class="kpi-strip" id="today-kpis"></div>

        <div class="panel">
          <div class="panel-head"><h3>Review activity</h3><span class="spacer"></span></div>
          <div class="panel-body"><canvas id="today-activity" height="120"></canvas></div>
        </div>

        <div class="panel-grid">
          <div class="panel">
            <div class="panel-head"><h3>Due for refresh</h3><span class="spacer"></span></div>
            <div class="panel-body"><div class="table-scroll" id="today-due"></div></div>
          </div>
          <div class="panel">
            <div class="panel-head"><h3>Categories viewed today</h3><span class="spacer"></span></div>
            <div class="panel-body"><div class="table-scroll" id="today-categories"></div></div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head"><h3>Recent activity</h3><span class="spacer"></span></div>
          <div class="panel-body"><div class="feed" id="today-feed"></div></div>
        </div>
      </section>
```

Note the two tables sit inside `.table-scroll`, per the markup contract Phase 2 established — without it a sticky `<th>` is inert.

- [ ] **Step 4: Write the KPI renderer**

Replace `static/js/views/today.js`:

```javascript
import { fetchJson } from '../api.js';
import { escapeHtml } from '../format.js';

let cache = null;

function kpi(label, value, delta) {
  return (
    '<div class="kpi">' +
    '<div class="kpi-label">' + escapeHtml(label) + '</div>' +
    '<div class="kpi-value">' + escapeHtml(String(value)) + '</div>' +
    (delta ? '<div class="kpi-delta">' + escapeHtml(delta) + '</div>' : '') +
    '</div>'
  );
}

function renderKpis(kpis) {
  const host = document.getElementById('today-kpis');
  if (!host) return;
  host.innerHTML = [
    kpi('Streak', kpis.streak, 'best ' + kpis.longestStreak),
    kpi('Reviewed today', kpis.viewedToday),
    kpi('Known', kpis.known),
    kpi('Level', kpis.level, kpis.xpIntoLevel + ' / ' + kpis.xpForLevel + ' XP'),
  ].join('');
}

export async function renderToday() {
  const data = cache || (cache = await fetchJson('/api/today'));
  renderKpis(data.kpis);
  return data;
}

export function invalidate() {
  cache = null;
}
```

- [ ] **Step 5: Call it from `app.js`**

Import and invoke when Today is shown. Add to `app.js`:

```javascript
import { renderToday } from './views/today.js';
```

and inside `boot()`, after the initial `showView`:

```javascript
  renderToday().catch((err) => {
    console.error('FactDari: could not load Today', err);
    const host = document.getElementById('today-kpis');
    if (host) host.innerHTML = '<p class="empty-state">Could not load today’s data.</p>';
  });
```

An error must render an empty state, not a blank panel with nothing to explain it.

- [ ] **Step 6: Run the tests**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **PASS**, 0 failed.

- [ ] **Step 7: Commit**

```bash
git add templates/analytics_factdari.html static/js/views/today.js static/js/app.js tests/test_dashboard_shell.py
git commit -m "feat: render the Today KPI strip from /api/today"
```

---

### Task 4: The review-activity chart, and the §8.1 guard

**Files:**
- Modify: `static/js/charts.js` (the guard), `static/js/views/today.js`
- Modify: `tests/test_dashboard_js.py`

**Interfaces:**
- Consumes: `registerChart`, `applyChartDefaults`, `token` from `charts.js`; `formatDate` from `format.js`.
- Produces: the first chart registered in the registry — which is exactly why the guard must land in the same task.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_js.py`:

```python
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
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/test_dashboard_js.py -q -o addopts=""`
Expected: **FAIL** on both.

- [ ] **Step 3: Add the guard to `charts.js`**

Replace the body of `restyleAllCharts`:

```javascript
export function restyleAllCharts() {
  applyChartDefaults();
  registry.forEach((chart, key) => {
    if (!chart || !chart.config) return;
    // Guarded per chart: categoricalRamp throws above the six-colour cap, and
    // one offending dataset must not stop every other chart from restyling.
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
}
```

- [ ] **Step 4: Draw the chart**

Add to `static/js/views/today.js`:

```javascript
import { registerChart, token } from '../charts.js';
import { escapeHtml, formatDate } from '../format.js';

function renderActivity(activity) {
  const canvas = document.getElementById('today-activity');
  if (!canvas || typeof Chart === 'undefined') return;
  const chart = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: activity.map((d) => formatDate(d.date)),
      datasets: [{
        label: 'Reviews',
        data: activity.map((d) => d.reviews),
        backgroundColor: token('accent'),
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  });
  registerChart('today-activity', chart);
}
```

`maxRotation: 0` is deliberate — spec §4.3 forbids the rotated axis labels the old build used. `autoSkip` thins ticks instead.

Call `renderActivity(data.activity)` from `renderToday()`, after `renderKpis`.

**A chart must not be constructed twice** — `renderToday` may run again after a refresh. Guard it:

```javascript
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
```
immediately before `new Chart(...)`.

- [ ] **Step 5: Run the tests**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **PASS**.

- [ ] **Step 6: Commit**

```bash
git add static/js/charts.js static/js/views/today.js tests/test_dashboard_js.py
git commit -m "feat: draw the 14-day review activity chart

Also lands the per-chart guard spec 8.1 requires: categoricalRamp
throws above the six-colour cap, and this is the first chart to enter
the registry, so one offending dataset must not abort restyling for
all the others."
```

---

### Task 5: The activity feed and the two panels

**Files:**
- Modify: `static/js/views/today.js`, `static/css/components.css`
- Modify: `tests/test_dashboard_css.py`

**Interfaces:**
- Consumes: `escapeHtml`, `formatDateTime` from `format.js`.
- Produces: the rendered feed, due-for-refresh table, and categories-today table.

- [ ] **Step 1: Write the failing test**

Add to `tests/test_dashboard_css.py` — and add `"feed"` and `"feed-item"` to `REQUIRED_CLASSES`:

```python
def test_feed_event_types_are_not_colour_alone():
    """Spec 4.5: every feed row carries a text/icon type, not just a hue."""
    src = _strip_comments(_src("components.css"))
    assert ".feed-type" in src, "feed rows need a visible type label"
```

Add to `tests/test_dashboard_js.py`:

```python
def test_feed_escapes_database_content():
    """Fact text reaches innerHTML; it must be escaped."""
    src = _strip_comments(_src("views/today.js"))
    assert "escapeHtml" in src


def test_feed_uses_uk_datetime_formatter():
    src = _strip_comments(_src("views/today.js"))
    assert "formatDateTime" in src
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **FAIL**.

- [ ] **Step 3: Add the feed styles**

Append to `static/css/components.css`, before the responsive block:

```css
/* --- ActivityFeed --------------------------------------------------- */
/* One timeline replacing four separate "recent X" tables. */

.feed {
  display: flex;
  flex-direction: column;
}

.feed-item {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  padding: var(--space-2) 0;
  border-bottom: 1px solid var(--border);
  font-size: var(--fs-dense);
}

.feed-item:last-child {
  border-bottom: 0;
}

.feed-time {
  flex: 0 0 auto;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  color: var(--text-muted);
}

/* Type is a word, never a colour on its own - spec 4.5. */
.feed-type {
  flex: 0 0 5.5rem;
  font-size: var(--fs-label);
  letter-spacing: var(--tr-label);
  text-transform: var(--tt-label);
  color: var(--text-secondary);
}

.feed-item[data-type="delete"] .feed-type { color: var(--danger); }
.feed-item[data-type="achievement"] .feed-type { color: var(--warning); }

.feed-title {
  flex: 1;
  min-width: 0;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.feed-detail {
  flex: 0 0 auto;
  color: var(--text-muted);
}
```

- [ ] **Step 4: Render the feed and the two panels**

Add to `static/js/views/today.js`:

```javascript
function renderFeed(feed) {
  const host = document.getElementById('today-feed');
  if (!host) return;
  if (!feed.length) {
    host.innerHTML = '<p class="empty-state">No activity yet.</p>';
    return;
  }
  host.innerHTML = feed.map((e) =>
    '<div class="feed-item" data-type="' + escapeHtml(e.type) + '">' +
    '<span class="feed-time">' + escapeHtml(formatDateTime(e.at)) + '</span>' +
    '<span class="feed-type">' + escapeHtml(e.type) + '</span>' +
    '<span class="feed-title" title="' + escapeHtml(e.title || '') + '">' +
      escapeHtml(e.title || '') + '</span>' +
    '<span class="feed-detail">' + escapeHtml(e.detail || '') + '</span>' +
    '</div>'
  ).join('');
}

function renderSimpleTable(hostId, rows, columns, emptyText) {
  const host = document.getElementById(hostId);
  if (!host) return;
  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">' + escapeHtml(emptyText) + '</p>';
    return;
  }
  const head = columns.map((c) =>
    '<th' + (c.numeric ? ' class="num"' : '') + '>' + escapeHtml(c.label) + '</th>'
  ).join('');
  const body = rows.map((r) =>
    '<tr>' + columns.map((c) =>
      '<td' + (c.numeric ? ' class="num"' : '') + '>' +
      escapeHtml(String(r[c.key] === null || r[c.key] === undefined ? '' : r[c.key])) +
      '</td>'
    ).join('') + '</tr>'
  ).join('');
  host.innerHTML =
    '<table class="data-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}
```

Wire all three into `renderToday()`:

```javascript
  renderFeed(data.feed);
  renderSimpleTable('today-due', data.dueForRefresh, [
    { key: 'content', label: 'Fact' },
    { key: 'category', label: 'Category' },
    { key: 'countdown', label: 'Countdown', numeric: true },
  ], 'Nothing due.');
  renderSimpleTable('today-categories', data.categoriesToday, [
    { key: 'category', label: 'Category' },
    { key: 'count', label: 'Facts', numeric: true },
  ], 'Nothing reviewed today.');
```

- [ ] **Step 5: Run the tests**

Run: `pytest -m "not integration" -q -o addopts=""`
Expected: **PASS**, 0 failed.

- [ ] **Step 6: Verify in the browser**

**Restart Flask first** — `TEMPLATES_AUTO_RELOAD` is off outside debug mode, so a running server keeps serving the template it first compiled (spec §8.2). Then hard-reload.

Confirm: KPI values are real numbers; the activity chart draws 14 bars with unrotated date labels; the feed shows recent events with UK datetimes; both panels populate; the theme toggle restyles the chart without a reload; the console is clean.

- [ ] **Step 7: Commit**

```bash
git add static/js/views/today.js static/css/components.css tests/
git commit -m "feat: render the activity feed and the Today panels

Four separate 'recent X' tables become one timeline. Feed rows carry a
word for their type, never colour alone."
```

---

## Phase 3 exit criteria

- [ ] `pytest -m "not integration" -q -o addopts=""` — 0 failed, 0 xfailed
- [ ] `curl -s http://localhost:5000/api/today` returns real data with 14 activity entries
- [ ] Today renders KPIs, chart, feed and both panels with real values
- [ ] Toggling the theme restyles the chart **without a reload** (this is what the Phase 2 registry was for)
- [ ] No horizontal scroll at 768 / 1024 / 1440
- [ ] Console clean
- [ ] A fact containing `<script>` or `<img onerror=...>` renders as text, not markup

---

## What Phase 3 deliberately does not do

`table.js` — the general sort/search/filter/paginate engine — moves to **Phase 5**, where the facts and sessions tables actually need it. Today's two panels are fixed top-10 orderings and the feed is chronological; none of them sort or paginate, so building the engine here would be guesswork.
