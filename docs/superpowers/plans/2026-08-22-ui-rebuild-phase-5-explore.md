# UI Rebuild — Phase 5: Explore View — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the data explorable — a real `table.js` with search, sort and pagination, then the facts table, sessions table and timing panels that replace eleven clipped top-10 previews.

**Architecture:** `table.js` lands first and immediately replaces the two bespoke renderers Phases 3–4 accumulated, so it is proven against existing screens before Explore depends on it. Search, sort and pagination execute **in SQL**, not by shipping every row to the browser.

**Tech Stack:** Flask/Jinja2, `pyodbc` against SQL Server, vanilla ES modules, Chart.js (vendored). No build tooling, no new dependencies.

**Spec:** [docs/superpowers/specs/2026-08-21-ui-rebuild-design.md](../specs/2026-08-21-ui-rebuild-design.md) — §2.3 defines this view; §4.4 the DataTable contract; §9.3, §10.1 and §10.4 carry obligations into it.

**Predecessors:** Phases 1–4, all complete.

## Global Constraints

- **Sort columns and directions come from an allowlist.** Never interpolate a request value into SQL. Search terms are bound parameters.
- **All datetimes via `dbo.LondonNow()`**; every query scoped to the active profile.
- **UK dates** via `format.js`. Never `toLocale*`.
- **Escape all database content** with `escapeHtml` before it reaches `innerHTML`.
- **Never write a literal colour.** Chart colours via `token()`; single-colour datasets carry `factdariToken`.
- **Charts go through `chartFrame()`** so they get `role="img"`, an `aria-label` and a hidden fallback. Never a bare `<canvas>`.
- **Tables live inside `.table-scroll`** or the sticky `<th>` is inert.
- Radius 0, no shadows, no gradients. Colour never carries meaning alone.
- New endpoints carry `@csrf.exempt` and `@limiter.limit(...)`.
- Do NOT touch `factdari.py`, `gamification.py`, `tokens.json`, `tokens_generated.py`, `scripts/build_tokens.py`.

### Testing constraint — non-negotiable this phase

Spec §10.1 records that **five tests added in Phase 4 could not fail**; a reviewer deleted four real behaviours at once and the whole JS/CSS suite stayed green. Every cause was an identifier satisfied by a comment, an import line, a `<caption>` or a neighbouring function inside the match window.

**Every test in this phase that asserts on file contents must be mutation-tested before its task is reported complete.** Break the exact thing it guards, run it, confirm it goes **red**, restore, confirm `git status` is clean. Report the result per test. A test that stays green under mutation is a failed step, not a passing one — fix the test, not the mutation.

Where a behaviour can be tested through the Flask test client instead of by reading source, prefer that: it cannot be satisfied by a comment.

---

## File Structure

| File | Responsibility |
|---|---|
| `static/js/table.js` *(create)* | The DataTable: sortable headers, `aria-sort`, keyboard sort, search, pagination. |
| `static/js/views/explore.js` *(create)* | The Explore view. |
| `static/js/views/today.js` *(modify)* | Drop `renderSimpleTable`, use `table.js`. |
| `static/js/views/progress.js` *(modify)* | Drop `renderCategoryTable`, use `table.js`. |
| `analytics_factdari.py` *(modify)* | `/api/explore/facts`, `/api/explore/sessions`, `/api/explore/timing`. |
| `static/css/components.css` *(modify)* | Table controls, pagination. |
| `templates/analytics_factdari.html` *(modify)* | Explore panels. |
| tests *(modify)* | Coverage, each mutation-verified. |

---

## Decisions taken, stated explicitly

**`table.js` lands first and migrates both existing call sites in the same task.** Spec §9.3 required replacing `renderSimpleTable`; §10.4 records that Phase 4 added a second renderer, `renderCategoryTable`. Building the component against two screens that already have real data proves it before Explore's larger tables depend on it, and discharges both obligations at once.

**Search, sort and pagination happen in SQL.** The facts table covers ~795 rows today, which would survive client-side filtering — but the old dashboard's habit of shipping everything and slicing in the browser is what produced "Random 10" previews. Doing it in SQL is the same work and scales.

**Sorting is by allowlist, never by interpolation.** A `sort` parameter reaching SQL as a string is an injection vector. The endpoint maps a small set of keys to fixed ORDER BY fragments and falls back on anything unrecognised — the same shape as Phase 4's `PROGRESS_RANGES`.

---

### Task 1: `table.js`, and retire both bespoke renderers

**Files:** create `static/js/table.js`; modify `static/js/views/today.js`, `static/js/views/progress.js`, `static/css/components.css`, `tests/test_dashboard_js.py`, `tests/test_dashboard_css.py`

**Interfaces:**
- Produces `export function renderTable(hostId, config)` where `config` is
  ```
  {
    columns: [{key, label, numeric?, sortable?, format?}],
    rows: [...],
    emptyText: string,
    sort: {key, dir} | null,     // controlled: caller re-renders on change
    onSort: (key, dir) => void,  // omit for a static table
    page: {index, size, total} | null,
    onPage: (index) => void,
  }
  ```
- Also `export function sortRows(rows, key, dir)` for client-side tables (Today, Progress).

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_dashboard_js.py` (add `"table.js"` and `"views/explore.js"` to `MODULES`):

```python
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
    block = _fn_block(_strip_comments(_src("table.js")), "export function renderTable")
    assert re.search(r"escapeHtml\s*\(", block), "cells must be escaped at the call site"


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
```

Add to `tests/test_dashboard_css.py` (add `"table-controls"` and `"pagination"` to `REQUIRED_CLASSES`).

- [ ] **Step 2: Run to verify it fails.** `pytest -m "not integration" -q -o addopts=""` → FAIL (`table.js` missing).

`pytest-html` is absent; always pass `-o addopts=""`.

- [ ] **Step 3: Write `static/js/table.js`**

```javascript
import { escapeHtml } from './format.js';

// The one table renderer. Two bespoke ones accumulated across Phases 3-4
// (spec 9.3, 10.4); this replaces both.

export function sortRows(rows, key, dir) {
  const factor = dir === 'desc' ? -1 : 1;
  return [...rows].sort((a, b) => {
    const x = a[key];
    const y = b[key];
    if (x === y) return 0;
    if (x === null || x === undefined) return 1;   // blanks last, either direction
    if (y === null || y === undefined) return -1;
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * factor;
    return String(x).localeCompare(String(y)) * factor;
  });
}

function headerCell(col, sort) {
  const classes = ['', ' class="num"'][col.numeric ? 1 : 0];
  if (!col.sortable) {
    return '<th' + classes + '>' + escapeHtml(col.label) + '</th>';
  }
  const active = sort && sort.key === col.key;
  const state = active ? (sort.dir === 'desc' ? 'descending' : 'ascending') : 'none';
  return (
    '<th' + classes + ' aria-sort="' + state + '" tabindex="0" role="columnheader"' +
    ' data-sort-key="' + escapeHtml(col.key) + '">' + escapeHtml(col.label) + '</th>'
  );
}

function bodyRows(columns, rows) {
  return rows.map((row) =>
    '<tr>' + columns.map((col) => {
      const raw = row[col.key];
      const shown = col.format ? col.format(raw, row)
        : (raw === null || raw === undefined ? '' : String(raw));
      return '<td' + (col.numeric ? ' class="num"' : '') + '>' + escapeHtml(shown) + '</td>';
    }).join('') + '</tr>'
  ).join('');
}

function pager(page) {
  if (!page || page.total <= page.size) return '';
  const last = Math.max(0, Math.ceil(page.total / page.size) - 1);
  const from = page.index * page.size + 1;
  const to = Math.min(page.total, (page.index + 1) * page.size);
  return (
    '<div class="pagination">' +
    '<button type="button" data-page="' + (page.index - 1) + '"' +
      (page.index <= 0 ? ' disabled' : '') + ' aria-label="Previous page">Prev</button>' +
    '<span class="num">' + from + '&ndash;' + to + ' of ' + page.total + '</span>' +
    '<button type="button" data-page="' + (page.index + 1) + '"' +
      (page.index >= last ? ' disabled' : '') + ' aria-label="Next page">Next</button>' +
    '</div>'
  );
}

export function renderTable(hostId, config) {
  const host = document.getElementById(hostId);
  if (!host) return;
  const { columns, rows, emptyText, sort, onSort, page, onPage } = config;

  if (!rows.length) {
    host.innerHTML = '<p class="empty-state">' + escapeHtml(emptyText || 'Nothing to show.') + '</p>';
    return;
  }

  host.innerHTML =
    '<div class="table-scroll">' +
    '<table class="data-table"><thead><tr>' +
    columns.map((c) => headerCell(c, sort)).join('') +
    '</tr></thead><tbody>' + bodyRows(columns, rows) + '</tbody></table>' +
    '</div>' + pager(page);

  if (onSort) {
    const activate = (th) => {
      const key = th.dataset.sortKey;
      const dir = sort && sort.key === key && sort.dir === 'asc' ? 'desc' : 'asc';
      onSort(key, dir);
    };
    host.querySelectorAll('th[data-sort-key]').forEach((th) => {
      th.addEventListener('click', () => activate(th));
      th.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();     // Space would scroll the page
          activate(th);
        }
      });
    });
  }

  if (onPage) {
    host.querySelectorAll('.pagination button[data-page]').forEach((button) => {
      button.addEventListener('click', () => onPage(Number(button.dataset.page)));
    });
  }
}
```

**Note:** `renderTable` writes its own `.table-scroll` wrapper, so callers pass a plain container — the markup contract from spec §9 is now the component's job rather than every caller's.

- [ ] **Step 4: Add the styles**

```css
/* --- Table controls ------------------------------------------------- */

.table-controls {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--border);
}

.table-controls input,
.table-controls select {
  min-height: 44px;
  padding: 0 var(--space-2);
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--border);
  font: inherit;
}

.table-controls input:focus-visible,
.table-controls select:focus-visible {
  border-color: var(--accent);
}

.pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-top: 1px solid var(--border);
  font-size: var(--fs-dense);
  color: var(--text-secondary);
}

.pagination button {
  min-height: 44px;
  padding: 0 var(--space-3);
  color: var(--text-secondary);
  border: 1px solid var(--border);
}

.pagination button:hover:not([disabled]) {
  color: var(--text);
  border-color: var(--border-strong);
}

.pagination button[disabled] {
  opacity: 0.4;
  cursor: not-allowed;
}

.data-table th[aria-sort] {
  cursor: pointer;
  user-select: none;
}
```

- [ ] **Step 5: Migrate Today and Progress**

In `views/today.js`, delete `renderSimpleTable` and call `renderTable` for the two panels. Today's tables are static — pass no `onSort`. The containers in the template are already `<div class="table-scroll" id="today-due">`; since `renderTable` now emits its own wrapper, **change those two to plain `<div id="today-due">`** (and `today-categories`) in the template, or you will nest two scroll containers.

In `views/progress.js`, delete `renderCategoryTable` and call `renderTable` for the mastery table. This one **is** sortable — hold `sort` in module state, pass `onSort` that updates it and re-renders using `sortRows`. Default sort: `facts` descending, matching the current order.

- [ ] **Step 6: Run the tests, then MUTATION-TEST each new test**

Run: `pytest -m "not integration" -q -o addopts=""` → PASS.

Then, per spec §10.1, for each of the six new tests: break exactly what it guards, confirm **red**, restore. Suggested mutations:
- remove `aria-sort` from `headerCell`
- remove the `keydown` listener
- replace `escapeHtml(shown)` with `shown`
- add `style="height:200px"` to the emitted table
- re-add a stub `function renderSimpleTable() {}` to `views/today.js`

Record a per-test result table in your report. **A test that stays green is a failed step.**

- [ ] **Step 7: Verify in the browser**

Restart Flask (kill stale `analytics_factdari.py` processes first — `TEMPLATES_AUTO_RELOAD` is off and duplicates on port 5000 have caused false readings repeatedly). Confirm: Today's two panels still render; Progress's mastery table sorts on header click **and** on Enter/Space with focus; `aria-sort` moves; no nested scroll containers.

- [ ] **Step 8: Commit**

```bash
git add static/js/table.js static/js/views static/css/components.css templates/analytics_factdari.html tests/
git commit -m "feat: add table.js and retire both bespoke table renderers

Spec 9.3 required replacing renderSimpleTable; 10.4 recorded that Phase 4
had added a second renderer beside it. One component now serves Today,
Progress and Explore, with aria-sort, keyboard sorting and its own
table-scroll wrapper so the sticky header contract is the component's
job rather than every caller's."
```

---

### Task 2: `/api/explore/facts`

**Files:** modify `analytics_factdari.py`, `tests/test_analytics.py`

**Interfaces:** `GET /api/explore/facts?search=&category=&status=&sort=&dir=&page=`
```
{"rows": [{"content", "category", "reviews", "isKnown", "isFavorite",
           "questions", "daysSince"}, ...],
 "total": int, "page": int, "pageSize": int,
 "sort": str, "dir": "asc"|"desc",
 "categories": [str, ...]}
```

- [ ] **Step 1: Write the failing tests**

Prefer the Flask test client over source inspection — a route's behaviour cannot be faked by a comment.

```python
class TestExploreFactsEndpoint:
    def _payload(self, url='/api/explore/facts'):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get(url).data)

    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert '/api/explore/facts' in [r.rule for r in app.url_map.iter_rules()]

    def test_returns_the_documented_keys(self):
        payload = self._payload()
        for key in ('rows', 'total', 'page', 'pageSize', 'sort', 'dir', 'categories'):
            assert key in payload

    @pytest.mark.parametrize("value,expected", [
        ('reviews', 'reviews'), ('category', 'category'), ('content', 'content'),
        ('daysSince', 'daysSince'),
        ('bogus', 'reviews'), ('', 'reviews'),
        ("content; DROP TABLE Facts--", 'reviews'),
    ])
    def test_sort_is_allowlisted(self, value, expected):
        """A sort key reaching SQL as a string is an injection vector."""
        payload = self._payload(f'/api/explore/facts?sort={value}')
        assert payload['sort'] == expected

    @pytest.mark.parametrize("value,expected", [
        ('asc', 'asc'), ('desc', 'desc'), ('sideways', 'desc'), ('', 'desc'),
    ])
    def test_direction_is_allowlisted(self, value, expected):
        payload = self._payload(f'/api/explore/facts?dir={value}')
        assert payload['dir'] == expected

    def test_search_term_is_never_interpolated(self):
        """The term must arrive as a bound parameter, not inside the SQL text."""
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.test_client().get("/api/explore/facts?search=O'Brien%25--")
        assert captured, "no query ran"
        for query, params in captured:
            assert "O'Brien" not in query, "search term was interpolated into SQL"
        assert any(params and any("O'Brien" in str(p) for p in params) for _, params in captured), (
            "search term never reached the parameters"
        )

    def test_page_size_is_not_client_controlled(self):
        """A client-supplied pageSize is a denial-of-service lever: one request
        for 1,000,000 rows would pull the whole table into memory.

        Asserting the constant alone would pass trivially, so this asserts the
        request cannot move it.
        """
        payload = self._payload('/api/explore/facts?pageSize=1000000')
        assert payload['pageSize'] <= 200, "pageSize must not be client-controlled"

    def test_negative_page_does_not_produce_a_negative_offset(self):
        """OFFSET -50 is a SQL error, and page=-1 is one keystroke away."""
        payload = self._payload('/api/explore/facts?page=-5')
        assert payload['page'] >= 0
```

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Add the endpoint**

```python
FACT_SORTS = {
    'content': 'f.Content',
    'category': 'c.CategoryName',
    'reviews': 'COALESCE(pf.PersonalReviewCount, 0)',
    'daysSince': 'pf.LastViewedByUser',
}
FACT_STATUSES = ('all', 'known', 'favorite', 'unseen')
FACTS_PAGE_SIZE = 50


@app.route('/api/explore/facts')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def explore_facts():
    """Searchable, sortable, paginated facts. All three happen in SQL."""
    profile_id = get_default_profile_id()

    search = (request.args.get('search') or '').strip()[:200]
    category = (request.args.get('category') or '').strip()[:100]
    status = (request.args.get('status') or 'all').strip()
    if status not in FACT_STATUSES:
        status = 'all'

    sort_key = (request.args.get('sort') or '').strip()
    if sort_key not in FACT_SORTS:
        sort_key = 'reviews'
    order_by = FACT_SORTS[sort_key]          # allowlisted fragment, never user text

    direction = (request.args.get('dir') or '').strip().lower()
    if direction not in ('asc', 'desc'):
        direction = 'desc'

    try:
        page = max(0, int(request.args.get('page') or 0))
    except (TypeError, ValueError):
        page = 0

    where = ["f.CreatedBy = ?", "c.CreatedBy = ?", "c.IsActive = 1"]
    params = [profile_id, profile_id, profile_id]   # first is the ProfileFacts join
    if search:
        where.append("f.Content LIKE ?")
        params.append('%' + search + '%')
    if category:
        where.append("c.CategoryName = ?")
        params.append(category)
    if status == 'known':
        where.append("COALESCE(pf.IsEasy, 0) = 1")
    elif status == 'favorite':
        where.append("COALESCE(pf.IsFavorite, 0) = 1")
    elif status == 'unseen':
        where.append("COALESCE(pf.PersonalReviewCount, 0) = 0")

    where_sql = " AND ".join(where)
    base_from = f"""
        FROM Facts f
        JOIN Categories c ON f.CategoryID = c.CategoryID
        LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
        WHERE {where_sql}
    """

    total_rows = fetch_query(f"SELECT COUNT(*) as Total {base_from}", tuple(params)) or []
    total = int(total_rows[0]['Total']) if total_rows else 0

    offset = page * FACTS_PAGE_SIZE
    rows = fetch_query(f"""
        SELECT
            f.Content,
            c.CategoryName,
            COALESCE(pf.PersonalReviewCount, 0) AS Reviews,
            COALESCE(pf.IsEasy, 0) AS IsKnown,
            COALESCE(pf.IsFavorite, 0) AS IsFavorite,
            (SELECT COUNT(*) FROM Questions q WHERE q.FactID = f.FactID) AS Questions,
            CASE WHEN pf.LastViewedByUser IS NULL THEN NULL
                 ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow()) END AS DaysSince
        {base_from}
        ORDER BY {order_by} {direction.upper()}, f.FactID
        OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
    """, tuple(params) + (offset, FACTS_PAGE_SIZE)) or []

    categories = fetch_query("""
        SELECT c.CategoryName FROM Categories c
        WHERE c.CreatedBy = ? AND c.IsActive = 1
        ORDER BY c.CategoryName
    """, (profile_id,)) or []

    return jsonify({
        'rows': [
            {
                'content': r.get('Content'),
                'category': r.get('CategoryName'),
                'reviews': int(r.get('Reviews') or 0),
                'isKnown': bool(r.get('IsKnown')),
                'isFavorite': bool(r.get('IsFavorite')),
                'questions': int(r.get('Questions') or 0),
                'daysSince': r.get('DaysSince'),
            } for r in rows
        ],
        'total': total,
        'page': page,
        'pageSize': FACTS_PAGE_SIZE,
        'sort': sort_key,
        'dir': direction,
        'categories': [r.get('CategoryName') for r in categories],
    })
```

`order_by` and `direction` are looked up from fixed dicts — the request never supplies SQL text. `f.FactID` is appended as a tiebreaker so pagination is stable across pages.

- [ ] **Step 4: Run the tests; MUTATION-TEST each one** (per spec §10.1). For the allowlist tests, the mutation is to interpolate the raw parameter instead of the mapped value and confirm they go red.

- [ ] **Step 5: Verify against the real database**

Restart Flask, then:
```bash
curl -s "http://localhost:5000/api/explore/facts?sort=reviews&dir=desc" | python -c "import sys,json; d=json.load(sys.stdin); print('total',d['total'],'rows',len(d['rows']),'cats',len(d['categories'])); print(d['rows'][0])"
curl -s "http://localhost:5000/api/explore/facts?search=parrot" | python -c "import sys,json; d=json.load(sys.stdin); print('search hits',d['total'])"
curl -s "http://localhost:5000/api/explore/facts?sort=bogus" | python -c "import sys,json; print('sort fallback:',json.load(sys.stdin)['sort'])"
```
`total` should be 795 unfiltered. Put the real output in your report.

- [ ] **Step 6: Commit.**

---

### Task 3: The Explore shell and facts table

**Files:** modify `templates/analytics_factdari.html`, create `static/js/views/explore.js`, modify `static/js/app.js`, tests.

- [ ] **Step 1: Write the failing tests** — assert the containers exist and the Phase 5 placeholder is gone from Explore only.

- [ ] **Step 2: Run to verify it fails.**

- [ ] **Step 3: Replace Explore's section** with a page header, a `.table-controls` bar (search input, category `<select>`, status `<select>`), and containers `explore-facts`, `explore-sessions`, `explore-timing`, `explore-actions`, `explore-questions`.

The search input must be a labelled control, not a bare placeholder:
```html
          <label class="visually-hidden" for="explore-search">Search facts</label>
          <input type="search" id="explore-search" placeholder="Search facts">
```

- [ ] **Step 4: Write `views/explore.js`** — fetch, render via `renderTable`, wire search (debounced ~250ms), the two selects, sorting and pagination. Every state change re-fetches, because sorting and paging are server-side.

Column set: Fact, Category, Reviews (numeric), Known, Favourite, Questions (numeric), Days since (numeric). Render `isKnown` / `isFavorite` as a word (`Yes` / blank) — **never a colour or an icon alone**, per spec §4.5.

A failed fetch renders a visible empty state.

- [ ] **Step 5: Run tests, mutation-test them, verify in the browser.** Confirm: typing filters; the category select narrows; clicking a header sorts and `aria-sort` moves; paging works and the count reads sensibly; a fact containing `<img onerror=...>` renders as text.

- [ ] **Step 6: Commit.**

---

### Task 4: `/api/explore/sessions` and the sessions table

**Files:** modify `analytics_factdari.py`, `static/js/views/explore.js`, tests.

**Interfaces:** `GET /api/explore/sessions` → `{"rows": [{"sessionId", "startTime", "durationSeconds", "uniqueFacts", "totalReviews", "factsPerMinute", "timedOut"}, ...]}`

Reuse the shape of the existing `sessionEfficiency` query (`analytics_factdari.py` ~line 665), adding `s.TimedOut` so efficiency and timeout become **columns** rather than the three separate panels the old dashboard had.

- [ ] **Step 1–6:** same rhythm — failing tests first (via the test client), endpoint, mutation-test, live `curl`, browser check, commit. Render duration as `Xm Ys` via a `format` callback, `startTime` via `formatDateTime`, and `timedOut` as the word `Yes`/blank.

---

### Task 5: Timing, actions and questions panels

**Files:** modify `analytics_factdari.py`, `static/js/views/explore.js`, tests.

**Interfaces:** `GET /api/explore/timing` → `{"durationBuckets": [...], "reviewTimeByCategory": [...], "readingTimes": {...}, "actions": {"add": int, "edit": int, "delete": int}, "questions": [{"date", "generated", "shown"}, ...]}`

This merges six old timing charts plus Action Breakdown, Session Actions, and the two question timelines. Charts go through `chartFrame()`. The questions series is one chart with two datasets, both carrying `factdariToken`.

- [ ] Same rhythm. Cap any categorical chart at 6 series; beyond that, sorted bars with direct labels.

---

## Phase 5 exit criteria

- [ ] `pytest -m "not integration" -q -o addopts=""` — 0 failed, 0 xfailed
- [ ] **Every new source-inspection test mutation-verified**, with results in the reports
- [ ] `renderSimpleTable` and `renderCategoryTable` no longer exist
- [ ] `/api/explore/facts?sort=<anything>` never reaches SQL unmapped; `total` is 795 unfiltered
- [ ] Explore renders the facts table with working search, category filter, status filter, sort and pagination
- [ ] Sorting works by keyboard (Enter and Space) with `aria-sort` moving
- [ ] Progress's mastery table sorts too
- [ ] Every chart is inside a `ChartFrame` with a populated hidden fallback
- [ ] Theme toggle restyles every chart without a reload
- [ ] No horizontal page scroll at 768 / 1024 / 1440
- [ ] Console clean

---

## What Phase 5 deliberately does not do

The Phase 4 carry-forward items in spec §10.5 — retrofitting Today's bare canvas into `ChartFrame`, the two "Reviews" definitions, the categorical x-axis, `chart_data`'s unscoped `knownFactsCount`, chart-instance leaks, the duplicated London-date block, the Progress KPI-strip duplication, and the missing achievement grid — stay deferred unless a task touches them directly. Phase 6 or a dedicated cleanup pass picks them up.
