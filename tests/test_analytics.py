"""
Unit tests for analytics_factdari.py module.
Tests Flask routes, data formatting, and query logic.
"""
from unittest.mock import patch, MagicMock
import os
import sys
import json
from urllib.parse import quote
import pyodbc
from datetime import date, datetime
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestFlaskApp:
    """Tests for Flask application setup."""

    def test_app_exists(self):
        """Test Flask app is created."""
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert app is not None

    def test_app_has_routes(self):
        """Test Flask app has expected routes."""
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            rules = [rule.rule for rule in app.url_map.iter_rules()]
            assert '/api/today' in rules


class TestFetchQuery:
    """Tests for the fetch_query function."""

    @patch('pyodbc.connect')
    def test_fetch_query_returns_list(self, mock_connect):
        """Test fetch_query returns a list of dicts."""
        mock_cursor = MagicMock()
        mock_cursor.description = [('col1',), ('col2',)]
        mock_cursor.fetchall.return_value = [('val1', 'val2'), ('val3', 'val4')]
        mock_connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value = mock_cursor

        from analytics_factdari import fetch_query
        result = fetch_query("SELECT * FROM test")

        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0] == {'col1': 'val1', 'col2': 'val2'}

    @patch('pyodbc.connect')
    def test_fetch_query_with_params(self, mock_connect):
        """Test fetch_query passes parameters correctly."""
        mock_cursor = MagicMock()
        mock_cursor.description = [('id',)]
        mock_cursor.fetchall.return_value = [(1,)]
        mock_connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value = mock_cursor

        from analytics_factdari import fetch_query
        result = fetch_query("SELECT * FROM test WHERE id = ?", (1,))

        mock_cursor.execute.assert_called_once()
        # Verify params were passed
        call_args = mock_cursor.execute.call_args
        assert call_args[0][1] == (1,)

    @patch('pyodbc.connect')
    def test_fetch_query_empty_result(self, mock_connect):
        """Test fetch_query handles empty results."""
        mock_cursor = MagicMock()
        mock_cursor.description = [('col1',)]
        mock_cursor.fetchall.return_value = []
        mock_connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value = mock_cursor

        from analytics_factdari import fetch_query
        result = fetch_query("SELECT * FROM empty_table")

        assert result == []


class TestGetDefaultProfileId:
    """Tests for get_default_profile_id function."""

    @patch('analytics_factdari.fetch_query')
    def test_returns_profile_id(self, mock_fetch):
        """Test returns profile ID from database."""
        mock_fetch.return_value = [{'ProfileID': 5}]

        from analytics_factdari import get_default_profile_id
        result = get_default_profile_id()

        assert result == 5

    @patch('analytics_factdari.fetch_query')
    def test_returns_default_on_empty(self, mock_fetch):
        """Test returns 1 when no profile found."""
        mock_fetch.return_value = []

        from analytics_factdari import get_default_profile_id
        result = get_default_profile_id()

        assert result == 1

    @patch('analytics_factdari.fetch_query')
    def test_returns_default_on_exception(self, mock_fetch):
        """Test returns 1 on database error."""
        import pyodbc
        mock_fetch.side_effect = pyodbc.Error("DB Error")

        from analytics_factdari import get_default_profile_id
        result = get_default_profile_id()

        assert result == 1


class TestCalculateReviewStreak:
    """Tests for review streak calculation."""

    @patch('analytics_factdari.fetch_query')
    def test_returns_dict(self, mock_fetch):
        """Test returns dictionary with streak info."""
        mock_fetch.return_value = []

        from analytics_factdari import calculate_review_streak
        result = calculate_review_streak(1)

        assert isinstance(result, dict)
        assert 'current_streak' in result
        assert 'longest_streak' in result

    @patch('analytics_factdari.fetch_query')
    def test_empty_reviews_zero_streak(self, mock_fetch):
        """Test zero streak when no reviews."""
        mock_fetch.return_value = []

        from analytics_factdari import calculate_review_streak
        result = calculate_review_streak(1)

        assert result['current_streak'] == 0
        assert result['longest_streak'] == 0

    def test_old_review_returns_zero_streak(self):
        from datetime import datetime, timedelta
        from analytics_factdari import calculate_review_streak

        old_date = (datetime.now().date() - timedelta(days=5)).isoformat()
        with patch('analytics_factdari.fetch_query') as mock_fetch:
            mock_fetch.side_effect = [
                [{'ReviewDate': old_date}],
                [],
            ]

            result = calculate_review_streak(1)

        assert result['current_streak'] == 0
        assert result['last_review'] == old_date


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
        tile could read "current 5, best 14" with the two numbers counting
        different things.
        """
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def calculate_review_streak')
        end = src.index('\ndef ', start + 10) if '\ndef ' in src[start + 10:] else \
            src.index("if __name__", start + 10)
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

        Comments are stripped first: the surrounding block explains the
        EXISTS/OUTER APPLY design in prose ("Question coverage uses a
        correlated EXISTS..."), so a bare substring check passes on that
        explanation alone even if the real query stopped using one.
        """
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def progress_data')
        end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        category_start = block.index('as Facts')
        category_block = block[category_start - 400:category_start + 900]
        assert 'JOIN Questions' not in category_block, (
            "use a correlated EXISTS for question coverage, not a join"
        )
        assert 'EXISTS' in category_block, (
            "question coverage must be computed with a correlated subquery"
        )


class TestTodayStreakMatchesProgress:
    def test_today_streak_comes_from_the_review_derived_source(self):
        """Spec 9.1: one definition across the app. The switch lives
        server-side in today_data, not in whatever renders it.

        Comments are stripped first: the block also MENTIONS
        calculate_review_streak in a comment, and a bare substring check would
        pass on that alone even if the real call were removed.
        """
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def today_data')
        end = src.index('\n@app.route', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        assert re.search(r'=\s*calculate_review_streak\s*\(', block), (
            "today_data must CALL calculate_review_streak, not merely mention it"
        )
        assert 'CurrentStreak' not in block, (
            "the check-in streak must no longer be read here"
        )

    def test_today_known_count_is_scoped_like_the_progress_category_query(self):
        """Both views label a number 'Known'. They must count the same thing."""
        known = _sql_containing('analytics_factdari.py', 'today_data', 'KnownCount')
        assert 'IsEasy = 1' in known, "Today's known count must count known facts"
        assert 'IsActive = 1' in known, "Today's known count must exclude inactive categories"
        assert 'CreatedBy = ?' in known, "Today's known count must be profile-scoped"


def test_knowledge_series_is_scoped_like_the_category_query():
    """The chart's total sits beside the KPI that sums the category query.
    Different filters would put two contradicting numbers one panel apart.
    """
    known = _sql_containing('analytics_factdari.py', 'progress_data', 'as Known')
    assert 'IsEasy = 1' in known
    assert 'IsActive = 1' in known
    assert 'CreatedBy = ?' in known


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

    def _spy(self, url):
        """Capture the SQL and params that actually executed."""
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.test_client().get(url)
        return captured

    def test_sort_is_allowlisted_in_the_sql_not_just_the_response(self):
        """The echoed payload['sort'] is computed from the sanitised key; the
        ORDER BY can still use the raw one. Assert on the SQL itself, not the
        echoed field - `order_by = request.args.get('sort') or FACT_SORTS[key]`
        would still echo the sanitised key while injecting the raw one.
        """
        import analytics_factdari as a
        payload_attack = "content; DROP TABLE Facts--"
        captured = self._spy(f'/api/explore/facts?sort={payload_attack}')
        for query, _ in captured:
            assert 'DROP TABLE' not in query.upper(), "raw sort reached the SQL"
        facts_queries = [q for q, _ in captured if 'OFFSET' in q.upper()]
        assert facts_queries, "no paginated facts query ran"
        # Extract the ORDER BY clause to check only that part (not SELECT columns)
        order_by_start = facts_queries[-1].upper().find('ORDER BY')
        order_by_clause = facts_queries[-1][order_by_start:] if order_by_start >= 0 else ""
        assert any(frag in order_by_clause for frag in a.FACT_SORTS.values()), (
            "ORDER BY must use an allowlisted fragment"
        )

    def test_negative_page_never_reaches_sql_as_a_negative_offset(self):
        """`offset = int(request.args.get('page') or 0) * FACTS_PAGE_SIZE`
        would bypass the max(0, ...) clamp on `page` while still echoing the
        clamped `page` in the response. Assert on the bound OFFSET param.
        """
        captured = self._spy('/api/explore/facts?page=-5')
        checked_offset_query = False
        for query, params in captured:
            if params and 'OFFSET' in query.upper():
                checked_offset_query = True
                assert all((not isinstance(p, int)) or p >= 0 for p in params), (
                    f"negative value bound into OFFSET/FETCH: {params}"
                )
        assert checked_offset_query, "no OFFSET query ran"

    def test_page_size_is_not_client_controlled_in_the_sql(self):
        """A client `pageSize` reaching FETCH NEXT is a denial-of-service
        lever. The echoed payload['pageSize'] is a hardcoded constant, so it
        can't catch a mutant that only changes the bound FETCH NEXT param -
        assert on the params actually bound instead.
        """
        import analytics_factdari as a
        captured = self._spy('/api/explore/facts?pageSize=1000000')
        checked_fetch_query = False
        for query, params in captured:
            if params and 'FETCH NEXT' in query.upper():
                checked_fetch_query = True
                assert a.FACTS_PAGE_SIZE in params, "server constant not used"
                assert 1000000 not in params, "client pageSize reached the SQL"
        assert checked_fetch_query, "no FETCH NEXT query ran"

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

    def test_days_since_sorts_by_the_computed_count_not_the_raw_date(self):
        """Ascending by LastViewedByUser is descending by days-since, which
        inverts what the column header promises."""
        import analytics_factdari as a
        assert 'DATEDIFF' in a.FACT_SORTS['daysSince'], (
            "daysSince must sort by the computed day-count"
        )
        assert 'LastViewedByUser' not in a.FACT_SORTS['daysSince'].replace('DATEDIFF(day, pf.LastViewedByUser', ''), (
            "it must not fall back to the raw date"
        )

    def test_null_sort_values_order_last_in_both_directions(self):
        """The window used to run from explore_facts all the way to
        calculate_review_streak - two whole endpoint functions - and killed
        its mutant only because the string happened to be unique across that
        span. Scoped to the ORDER BY of the one query it is about."""
        query = _sql_containing('analytics_factdari.py', 'explore_facts', 'ORDER BY')
        order_by = query[query.index('ORDER BY'):]
        assert 'IS NULL THEN 1 ELSE 0 END' in order_by, (
            "never-viewed facts must sort last, not first - in both "
            "directions, which is what the leading CASE achieves"
        )


def _sql_containing(source, function_name, needle):
    """The one SQL literal inside `function_name` that contains `needle`.

    Tests below used a fixed character window around the needle instead
    (block[i - 600:i + 350]). That window is a magic number: it silently
    stopped covering the WHERE clause the moment an unrelated 14-line block
    was extracted out of the same function, and the test failed for a reason
    that had nothing to do with what it asserts. Scoping to the enclosing
    triple-quoted literal makes the window mean "this query" no matter what
    moves around it.
    """
    import io as _io
    import os as _os
    root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    src = _io.open(_os.path.join(root, source), encoding='utf-8').read()
    start = src.index('def ' + function_name)
    end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)
    block = src[start:end]
    at = block.index(needle)
    quote_start = block.rindex('"""', 0, at)
    quote_end = block.index('"""', at)
    literal = block[quote_start + 3:quote_end]
    assert needle in literal, needle + ' is not inside a SQL literal'
    return literal


class TestLondonTodayHelper:
    """Four endpoints inlined the same 14-line block to read SQL's London date
    and normalise whatever the driver handed back. They are one helper now."""

    def test_every_endpoint_goes_through_the_helper(self):
        """A fifth inlined copy is how the five drift apart. This is a source
        check because the property is 'nobody hand-rolls this again', which no
        behavioural test can see."""
        import io
        import os
        import re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        body = re.sub(r'(?m)#.*$', '', src)
        # The helper itself is the one legitimate site of the raw query.
        helper_at = body.index('def london_today')
        helper_end = body.index('\ndef ', helper_at + 10)
        outside = body[:helper_at] + body[helper_end:]
        assert 'CAST(dbo.LondonNow() AS DATE)' not in outside, (
            'an endpoint is reading the London date directly again instead of '
            'calling london_today()'
        )
        assert body.count('london_today(') >= 5, (
            'expected the definition plus one call per endpoint'
        )

    @pytest.mark.parametrize("driver_value,expected", [
        (date(2026, 8, 22), date(2026, 8, 22)),
        (datetime(2026, 8, 22, 23, 30), date(2026, 8, 22)),
        ('2026-08-22', date(2026, 8, 22)),
    ])
    def test_normalises_every_shape_the_driver_can_return(self, driver_value, expected):
        """pyodbc hands back a date, a datetime or a string depending on
        version and column type. A datetime that is never .date()'d compares
        unequal to every date in the window and silently empties a chart."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[{'today': driver_value}]):
            assert a.london_today('test') == expected

    def test_falls_back_to_local_date_when_sql_is_unreachable(self):
        """The window still has to be built; a raised exception here would
        500 the whole endpoint over a date lookup."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', side_effect=Exception('db down')):
            assert a.london_today('test') == datetime.now().date()

    @pytest.mark.parametrize("bad", [[], [{'today': None}], [{'today': 'not-a-date'}]])
    def test_unusable_values_fall_back_rather_than_raising(self, bad):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=bad):
            assert a.london_today('test') == datetime.now().date()

    def test_the_context_argument_reaches_the_warning(self):
        """Four callers share one helper now; a warning that does not say
        which window failed sends you reading all four."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', side_effect=Exception('db down')), \
             patch.object(a.logger, 'warning') as warn:
            a.london_today('Progress')
        assert warn.called
        assert 'Progress' in warn.call_args[0][0]


class TestFailedQueriesAreNotReportedAsData:
    """A query that FAILS and a query that returns NO ROWS are different
    facts, and one() was collapsing them into the same empty dict."""

    def test_a_failed_kpi_query_is_not_reported_as_real_data(self):
        """one() used to swallow pyodbc.Error and return {}, so a transient
        failure on GamificationProfile rendered "Level 1 - 0 / 100 XP" as
        though it were the truth, with nothing on screen to say otherwise.
        Propagating 500s the route, which every view already handles with a
        whole-view error state.
        """
        import analytics_factdari as a

        # ONLY the GamificationProfile query fails. A blanket side_effect
        # 500s the route through one of the UNGUARDED fetch_query calls
        # instead, so the assertion holds whether one() swallows the error
        # or not - it would prove nothing about the thing it names. Caught
        # by the mutation gate, which is the only reason this is here.
        def selective(query, params=None):
            if 'GamificationProfile' in query:
                raise pyodbc.Error('driver went away')
            return []

        with patch.object(a, 'fetch_query', side_effect=selective), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.config['PROPAGATE_EXCEPTIONS'] = False
            response = a.app.test_client().get('/api/today')

        assert response.status_code >= 500, (
            'a failed XP/Level query must not return 200 with a fabricated '
            + chr(34) + 'Level 1 - 0 / 100 XP' + chr(34) + '; got %s' % response.status_code
        )

    def test_an_empty_result_set_is_still_a_legitimate_default(self):
        """The other half: no rows is a fact about the data, not an error,
        and must keep returning the default rather than 500ing."""
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            response = a.app.test_client().get('/api/today')
        assert response.status_code == 200
        assert json.loads(response.data)['kpis']['known'] == 0


class TestKnowledgeSeries:
    """Spec 2.2 titles this "Knowledge over time" and names it the replacement
    for "Facts Known Over Time". It emitted per-day deltas on a categorical
    axis listing only days that had data (spec 10.5)."""

    def _payload(self, rows_by_query=None, url='/api/progress?range=30d'):
        import analytics_factdari as a

        def fake(query, params=None):
            for needle, rows in (rows_by_query or {}).items():
                if needle in query:
                    return rows
            return []

        with patch.object(a, 'fetch_query', side_effect=fake), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get(url).data)

    def test_the_window_is_zero_filled_not_only_days_with_data(self):
        """A categorical axis listing just the days that have rows draws a
        January burst and an August trickle evenly spaced - a picture of the
        row order, not of time."""
        payload = self._payload({'today': [{'today': date(2026, 8, 22)}]})
        assert len(payload['knowledge']) == 30, (
            'range=30d must emit 30 points, got %d' % len(payload['knowledge'])
        )
        dates = [r['date'] for r in payload['knowledge']]
        assert dates == sorted(dates)
        assert dates[0] == '2026-07-24' and dates[-1] == '2026-08-22'

    def test_the_series_is_cumulative_and_never_decreases(self):
        payload = self._payload({
            'today': [{'today': date(2026, 8, 22)}],
            'as Known': [{'Date': '2026-08-01', 'Known': 3},
                         {'Date': '2026-08-10', 'Known': 2}],
        })
        run = [r['cumulative'] for r in payload['knowledge']]
        assert run == sorted(run), 'a running total must never decrease'
        assert run[-1] == run[0] + 5 - payload['knowledge'][0]['known']

    def test_per_day_deltas_survive_alongside_the_running_total(self):
        """The category table sums per-day values, so removing `known` in
        favour of `cumulative` would break the panel beside this one."""
        payload = self._payload({
            'today': [{'today': date(2026, 8, 22)}],
            'as Known': [{'Date': '2026-08-01', 'Known': 3}],
        })
        by_date = {r['date']: r for r in payload['knowledge']}
        assert by_date['2026-08-01']['known'] == 3
        assert by_date['2026-08-02']['known'] == 0

    def test_the_running_total_is_seeded_from_before_the_window(self):
        """Otherwise switching from ALL to 7D restarts the line at zero and
        claims the collection just began."""
        import analytics_factdari as a
        captured = []

        def fake(query, params=None):
            captured.append(query)
            if 'KnownSince <' in query:
                return [{'Known': 100}]
            if 'today' in query and 'LondonNow' in query:
                return [{'today': date(2026, 8, 22)}]
            return []

        with patch.object(a, 'fetch_query', side_effect=fake), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            payload = json.loads(a.app.test_client().get('/api/progress?range=7d').data)
        assert any('KnownSince <' in q for q in captured), (
            'no query asked what was known before the window opened'
        )
        assert payload['knowledge'][0]['cumulative'] == 100

    def test_an_unbounded_range_is_capped_and_says_so(self):
        """range=all has no fixed start. One bad DateAdded far in the past
        would zero-fill millions of points and lock the browser."""
        import analytics_factdari as a
        assert a.MAX_SERIES_POINTS > 0
        payload = self._payload({
            'today': [{'today': date(2026, 8, 22)}],
            'as Added': [{'Date': '1970-01-01', 'Added': 1}],
        }, url='/api/progress?range=all')
        assert len(payload['knowledge']) == a.MAX_SERIES_POINTS
        assert payload['knowledgeTruncated'] is True

    def test_a_normal_range_is_not_flagged_as_truncated(self):
        payload = self._payload({'today': [{'today': date(2026, 8, 22)}]})
        assert payload['knowledgeTruncated'] is False


class TestAchievementGrid:
    """Spec 2.2 lists an achievement grid; only the recent-unlocks feed ever
    shipped (spec 10.5, 12.4)."""

    def _spy(self, url='/api/progress?range=30d'):
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append(query)
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.test_client().get(url)
        return captured

    def _grid_query(self):
        queries = [q for q in self._spy() if 'FROM Achievements' in q]
        assert queries, 'no query selects the achievement catalogue'
        return queries[-1]

    def test_locked_achievements_are_included(self):
        """An INNER JOIN returns only what you already have, which shows no
        progress toward anything - the locked tiles are the point."""
        query = self._grid_query()
        assert 'LEFT JOIN AchievementUnlocks' in query, (
            'the grid must LEFT JOIN, or it lists only unlocked achievements'
        )

    def test_the_profile_filter_is_on_the_join_not_the_where(self):
        """`WHERE au.ProfileID = ?` after a LEFT JOIN silently turns it back
        into an inner join: the NULL rows it just produced fail that test."""
        query = self._grid_query()
        join_at = query.index('LEFT JOIN AchievementUnlocks')
        tail = query[join_at:]
        assert 'ON au.AchievementID = a.AchievementID AND au.ProfileID = ?' in tail, (
            'the ProfileID predicate must sit in the ON clause'
        )
        assert 'WHERE' not in tail, (
            'a WHERE after the LEFT JOIN would drop every locked achievement'
        )

    def test_tiles_are_ordered_by_threshold_not_name(self):
        """Alphabetically, "Add 1000" precedes "Add 300" - a numeric ladder
        shuffled into lexical order reads as random."""
        query = self._grid_query()
        order_by = query[query.index('ORDER BY'):]
        assert 'a.Threshold' in order_by
        assert order_by.index('a.Threshold') < order_by.index('a.Name')

    def test_the_payload_marks_each_tile_locked_or_unlocked(self):
        import analytics_factdari as a

        def fake(query, params=None):
            if 'FROM Achievements a' in query and 'LEFT JOIN' in query:
                return [
                    {'Name': 'Add 10 facts', 'Category': 'adds', 'Threshold': 10,
                     'RewardXP': 15, 'UnlockDate': None},
                    {'Name': 'Add 5 facts', 'Category': 'adds', 'Threshold': 5,
                     'RewardXP': 10, 'UnlockDate': datetime(2026, 2, 28, 9, 12)},
                ]
            return []

        with patch.object(a, 'fetch_query', side_effect=fake), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            payload = json.loads(a.app.test_client().get('/api/progress?range=30d').data)

        tiles = payload['achievements']['all']
        assert [t['unlocked'] for t in tiles] == [False, True]
        assert tiles[0]['threshold'] == 10 and tiles[0]['at'] is None
        assert tiles[1]['at'] is not None

class TestExploreFactsCoverageAndSearch:
    """Spec 2.3 asked for a coverage filter, for 'recently refreshed' to become
    a filter, and named 'Most Explained Facts' among the panels this table
    replaces. None of the three shipped in the original build (spec 11.3)."""

    def _spy(self, url):
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            a.app.test_client().get(url)
        return captured

    def _payload(self, url):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[]), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get(url).data)

    def _facts_query(self, captured):
        facts = [(q, p) for q, p in captured if 'OFFSET' in q.upper()]
        assert facts, 'no paginated facts query ran'
        return facts[-1]

    @pytest.mark.parametrize("value,expected", [
        ('covered', 'covered'), ('uncovered', 'uncovered'),
        ('recent', 'recent'), ('due', 'due'), ('all', 'all'),
        ('bogus', 'all'), ('', 'all'),
        ("covered' OR 1=1--", 'all'),
    ])
    def test_coverage_is_allowlisted(self, value, expected):
        payload = self._payload('/api/explore/facts?coverage=' + value)
        assert payload['coverage'] == expected

    def test_coverage_is_never_interpolated_into_sql(self):
        """`coverage` is safe today because it only ever appears on the left
        of an == comparison; each branch appends a FIXED predicate string. So
        the allowlist is what normalises the echoed value, not what protects
        the SQL - deleting it does not open an injection, and a test claiming
        otherwise cannot fail.

        The property that CAN break is the code shape itself: an f-string or
        concatenation that builds a predicate out of the parameter. This pins
        that shape, in the source, where a future refactor would show up.
        """
        import inspect
        import analytics_factdari as a
        src = inspect.getsource(a.explore_facts)
        body = src[src.index('coverage = '):]
        for line in body.splitlines():
            stripped = line.strip()
            if 'coverage' not in stripped or stripped.startswith('#'):
                continue
            # Every legitimate use is a comparison or the response echo.
            assert ('==' in stripped
                    or 'not in FACT_COVERAGE' in stripped
                    or "coverage = (request.args" in stripped
                    or "coverage = 'all'" in stripped
                    or "'coverage': coverage" in stripped), (
                'coverage is used somewhere other than a comparison or the '
                'response echo, which is how it would reach SQL: ' + stripped
            )

    @pytest.mark.parametrize("value,fragment", [
        ('covered', 'EXISTS (SELECT 1 FROM Questions'),
        ('uncovered', 'NOT EXISTS (SELECT 1 FROM Questions'),
        ('recent', 'GeneratedAt'),
        ('due', 'QuestionsRefreshCountdown'),
    ])
    def test_each_coverage_value_actually_constrains_the_query(self, value, fragment):
        """A coverage value that is accepted, echoed, and then ignored looks
        like a working filter while silently returning every row."""
        query, _ = self._facts_query(self._spy('/api/explore/facts?coverage=' + value))
        assert fragment in query, (
            'coverage=' + value + ' did not add its predicate: ' + fragment
        )

    def test_covered_and_uncovered_are_actual_opposites(self):
        """Two filters that both return most of the table would look like they
        work. Live check: 668 + 127 = 795, the whole collection."""
        covered, _ = self._facts_query(self._spy('/api/explore/facts?coverage=covered'))
        uncovered, _ = self._facts_query(self._spy('/api/explore/facts?coverage=uncovered'))
        assert 'NOT EXISTS (SELECT 1 FROM Questions' in uncovered
        assert 'NOT EXISTS (SELECT 1 FROM Questions' not in covered

    def test_recently_refreshed_asks_about_generation_time_not_the_countdown(self):
        """The countdown cannot tell 'refreshed recently' from 'never
        refreshed': a brand new fact starts at the same 50 as one whose
        questions were just regenerated. On live data a countdown threshold
        matched 785 of 795 facts. Questions.GeneratedAt is the real signal,
        and matches 7.
        """
        import analytics_factdari as a
        query, _ = self._facts_query(self._spy('/api/explore/facts?coverage=recent'))
        assert 'GeneratedAt' in query
        assert 'QuestionsRefreshCountdown >= ' not in query, (
            "'recently refreshed' must not be a countdown threshold"
        )
        assert a.REFRESH_RECENT_DAYS > 0

    def test_due_for_refresh_uses_the_same_countdown_the_today_panel_shows(self):
        import analytics_factdari as a
        query, params = self._facts_query(self._spy('/api/explore/facts?coverage=due'))
        assert 'QuestionsRefreshCountdown' in query
        assert a.REFRESH_DUE_MAX in params, (
            'the due threshold must be a bound parameter, not inlined'
        )

    def test_explanations_column_counts_only_successful_explanation_calls(self):
        """A failed call cost money but produced no explanation, so counting
        it would overstate how well explained a fact is."""
        import analytics_factdari as a
        sql = a.EXPLANATION_COUNT_SQL
        assert "OperationType = 'EXPLANATION'" in sql
        assert "Status = 'SUCCESS'" in sql

    def test_explanation_count_is_not_scoped_through_the_left_joined_alias(self):
        """ProfileFacts is LEFT JOINed, so pf.ProfileID is NULL for any fact
        the profile never interacted with - and `ai.ProfileID = NULL` is never
        true, which would report zero explanations for exactly those facts.
        f.CreatedBy is the owning profile and is never NULL.
        """
        import analytics_factdari as a
        assert 'pf.ProfileID' not in a.EXPLANATION_COUNT_SQL, (
            'scoping the explanation count through the LEFT JOINed alias '
            'silently zeroes it for never-reviewed facts'
        )
        assert 'ai.ProfileID = f.CreatedBy' in a.EXPLANATION_COUNT_SQL

    @pytest.mark.parametrize("key", ['questions', 'explanations', 'refreshIn'])
    def test_the_new_columns_are_sortable_through_the_allowlist(self, key):
        import analytics_factdari as a
        assert key in a.FACT_SORTS
        payload = self._payload('/api/explore/facts?sort=' + key)
        assert payload['sort'] == key

    def test_the_new_columns_are_actually_selected(self):
        """A sortable key whose column is never SELECTed reorders the table by
        a number the user cannot see."""
        query, _ = self._facts_query(self._spy('/api/explore/facts'))
        for alias in ('AS Questions', 'AS Explanations', 'AS RefreshIn'):
            assert alias in query, 'missing from the SELECT list: ' + alias

    def test_sort_fragments_reuse_the_same_sql_as_the_select_list(self):
        """A sort fragment that computes something subtly different from the
        column it claims to order is a silent lie."""
        import analytics_factdari as a
        assert a.FACT_SORTS['questions'] == a.QUESTION_COUNT_SQL
        assert a.FACT_SORTS['explanations'] == a.EXPLANATION_COUNT_SQL

    def test_search_treats_sql_wildcards_as_literal_text(self):
        """Without ESCAPE, a search for '100%' matches every fact, because the
        % the user typed is a LIKE wildcard. Verified live: searching '%'
        returned all 795 rows before this change and 18 after.
        """
        import analytics_factdari as a
        query, params = self._facts_query(self._spy('/api/explore/facts?search=8%25'))
        assert 'ESCAPE' in query.upper(), 'LIKE has no ESCAPE clause'
        like_param = [p for p in params if isinstance(p, str) and '8' in p]
        assert like_param, 'no LIKE parameter was bound'
        assert a.ESCAPE_CHAR + '%' in like_param[0], (
            'the wildcard in the search term was not escaped: ' + repr(like_param[0])
        )

    def test_the_escape_character_itself_is_escaped_first(self):
        """Escaping the wildcards before the escape character turns a user's
        literal backslash into an escape and swallows the next character."""
        import analytics_factdari as a
        typed = a.ESCAPE_CHAR + '%'
        captured = self._spy('/api/explore/facts?search=' + quote(typed))
        _, params = self._facts_query(captured)
        like_param = [p for p in params if isinstance(p, str) and a.ESCAPE_CHAR in p][0]
        expected = '%' + (a.ESCAPE_CHAR * 2) + a.ESCAPE_CHAR + '%' + '%'
        assert like_param == expected, (
            'unexpected escaping: ' + repr(like_param) + ' != ' + repr(expected)
        )

    def test_underscore_is_escaped_too(self):
        """_ is LIKE's single-character wildcard, so an unescaped underscore
        quietly widens every search that contains one."""
        import analytics_factdari as a
        _, params = self._facts_query(self._spy('/api/explore/facts?search=a_b'))
        like_param = [p for p in params if isinstance(p, str) and 'a' in p][0]
        assert a.ESCAPE_CHAR + '_' in like_param, repr(like_param)


class TestExploreSessionsEndpoint:
    def _payload(self, rows=None):
        import analytics_factdari as a
        with patch.object(a, 'fetch_query', return_value=[] if rows is None else rows), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get('/api/explore/sessions').data)

    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert '/api/explore/sessions' in [r.rule for r in app.url_map.iter_rules()]

    def test_returns_the_documented_shape(self):
        rows = [{
            'SessionID': 42, 'StartTime': '2026-08-01T10:00:00',
            'DurationSeconds': 125, 'UniqueFactsReviewed': 7, 'TotalReviews': 9,
            'FactsPerMinute': 3.36, 'TimedOut': True,
        }]
        payload = self._payload(rows)
        assert 'rows' in payload
        row = payload['rows'][0]
        for key in ('sessionId', 'startTime', 'durationSeconds', 'uniqueFacts',
                    'totalReviews', 'factsPerMinute', 'timedOut'):
            assert key in row
        assert row['sessionId'] == 42
        assert row['durationSeconds'] == 125
        assert row['uniqueFacts'] == 7
        assert row['totalReviews'] == 9
        assert row['factsPerMinute'] == 3.36
        assert row['timedOut'] is True

    def test_timed_out_sessions_are_not_filtered_out(self):
        """A timed-out session is exactly what the timeout column exists to
        show - the query must not carry a WHERE TimedOut = 0 filter that
        would silently drop the row a new column is meant to render."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_sessions')
        end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else \
            src.index('\ndef ', start + 30)
        block = re.sub(r'--.*$', '', src[start:end], flags=re.M)
        assert 'TimedOut = 0' not in block and 'TimedOut=0' not in block

    def test_uses_top_n_sessions_and_orders_by_start_time_desc(self):
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_sessions')
        end = src.index('\ndef ', start + 30)
        block = src[start:end]
        assert 'TOP_N_SESSIONS' in block or 'TOP {TOP_N_SESSIONS}' in block
        assert 'ORDER BY s.StartTime DESC' in block

    def test_scoped_by_profile_id(self):
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=7):
            a.app.config['TESTING'] = True
            a.app.test_client().get('/api/explore/sessions')
        assert captured
        query, params = captured[0]
        assert 's.ProfileID = ?' in query
        assert 7 in params

    def test_empty_rows_produce_an_empty_list_not_an_error(self):
        payload = self._payload([])
        assert payload['rows'] == []

    def test_sessions_do_not_filter_out_zero_duration(self):
        """A timed-out session can have DurationSeconds = 0 (factdari.py's
        end_active_session computes duration from the last-activity marker,
        which can equal the session start, or falls back to 0 on an
        exception) - and that is precisely what the TimedOut column exists
        to show. Filtering on DurationSeconds > 0 would silently drop it.

        Sliced to the WHERE...GROUP BY span specifically: the CASE expression
        that guards FactsPerMinute legitimately contains the literal text
        'DurationSeconds > 0' (and sits in the SELECT list, before WHERE in
        the query text) - a bare substring check anywhere in the function, or
        a split on 'CASE' taken before WHERE even appears, would either always
        find that unrelated text or never see the WHERE clause at all.
        """
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_sessions')
        end = src.index('\n@app.route', start + 10)
        block = src[start:end]
        where_start = block.index('WHERE s.DurationSeconds')
        where_end = block.index('GROUP BY', where_start)
        where_clause = block[where_start:where_end]
        assert 'DurationSeconds > 0' not in where_clause, (
            "the WHERE clause must not exclude zero-duration sessions"
        )

    def test_view_and_unique_counts_treat_deleted_facts_the_same_way(self):
        """One row was reporting more views than unique facts purely because
        the two counts disagreed about ghost rows: COUNT(DISTINCT rl.FactID)
        ignores NULLs, COUNT(rl.FactLogID) counts them. Sessions is a
        ranking/audit table, so per the deleted-fact policy both exclude
        them - the aggregate totals elsewhere are where ghosts belong."""
        import analytics_factdari as a
        import inspect
        import re as _re
        # Strip SQL comments first: the query carries a comment EXPLAINING
        # why COUNT(rl.FactLogID) is wrong, and a bare substring check fails
        # on that explanation - the identifier-in-a-comment failure mode from
        # the spec 12.2 tally, hit again by the fix's own documentation.
        src = _re.sub(r'(?m)--.*$', '', inspect.getsource(a.explore_sessions))
        assert 'COUNT(rl.FactLogID)' not in src, (
            'COUNT(rl.FactLogID) counts rows whose fact was deleted, while '
            'the unique count beside it does not'
        )
        assert 'COUNT(rl.FactID) as TotalReviews' in src
        assert 'COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed' in src


class TestExploreTimingEndpoint:
    def _payload(self, side_effect=None):
        import analytics_factdari as a
        if side_effect is None:
            side_effect = lambda query, params=None: []
        with patch.object(a, 'fetch_query', side_effect=side_effect), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get('/api/explore/timing').data)

    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert '/api/explore/timing' in [r.rule for r in app.url_map.iter_rules()]

    def test_returns_the_documented_keys(self):
        payload = self._payload()
        for key in ('reviewTimeByCategory', 'readingTimes', 'actions', 'questions'):
            assert key in payload
        for key in ('factAvgSeconds', 'questionAvgSeconds', 'aiAvgSeconds',
                    'factSamples', 'questionSamples', 'aiSamples'):
            assert key in payload['readingTimes']
        for key in ('add', 'edit', 'delete'):
            assert key in payload['actions']

    def test_reading_time_average_is_null_with_zero_samples(self):
        """An average over zero rows is not zero - it is undefined. Reporting
        0 would look like 'people read instantly', which is a lie."""
        payload = self._payload()
        assert payload['readingTimes']['factAvgSeconds'] is None
        assert payload['readingTimes']['questionAvgSeconds'] is None
        assert payload['readingTimes']['aiAvgSeconds'] is None
        assert payload['readingTimes']['factSamples'] == 0
        assert payload['readingTimes']['questionSamples'] == 0
        assert payload['readingTimes']['aiSamples'] == 0

    def test_reading_time_average_passes_through_when_samples_exist(self):
        def side_effect(query, params=None):
            if 'FactReadingTime' in query and 'AvgSeconds' in query:
                return [{'AvgSeconds': 12.5, 'Samples': 40}]
            if 'QuestionReadingDurationSec' in query:
                return [{'AvgSeconds': 8.25, 'Samples': 15}]
            return []
        payload = self._payload(side_effect)
        assert payload['readingTimes']['factAvgSeconds'] == 12.5
        assert payload['readingTimes']['factSamples'] == 40
        assert payload['readingTimes']['questionAvgSeconds'] == 8.25
        assert payload['readingTimes']['questionSamples'] == 15

    def test_timing_includes_ai_reading_time(self):
        """Spec 2.4 folds AI explanation reading time into this panel."""
        payload = self._payload()
        assert 'aiAvgSeconds' in payload['readingTimes']
        assert 'aiSamples' in payload['readingTimes']

    def test_ai_reading_time_average_is_null_with_zero_samples(self):
        """Same null-vs-zero contract as the fact/question tiles: an average
        over zero rows must read as 'no data', never 0 ('instant')."""
        payload = self._payload()
        assert payload['readingTimes']['aiAvgSeconds'] is None
        assert payload['readingTimes']['aiSamples'] == 0

    def test_ai_reading_time_query_filters_to_successful_explanations(self):
        """A failed call has no reading time; a question-generation call has no
        reader. Only successful EXPLANATION rows carry a meaningful duration.

        The window spans from explore_timing through ai_data (Phase 6 Task 3
        added ai_data after explore_timing, so ai_data - not explore_timing -
        is now the last route in the file): the boundary is the next
        top-level def (calculate_review_streak) rather than the next
        `@app.route`, which does not recur after ai_data. The window covering
        both functions is harmless here because 'FROM AIUsageLogs' is
        anchored with .index(), which finds explore_timing's own occurrence
        (the one this test targets) first, before ai_data's later ones.

        Anchored on 'FROM AIUsageLogs' rather than 'ReadingDurationSec': the
        latter is also a substring of QuestionLogs' own
        QuestionReadingDurationSec column, used a few lines above in the
        question-reading query, so index() on the bare column name would
        find that earlier, unrelated query first and never actually look at
        the AI query's own filters.
        """
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_timing')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        anchor = block.index('FROM AIUsageLogs')
        ai = block[max(0, anchor - 200):anchor + 400]
        assert "OperationType = 'EXPLANATION'" in ai
        assert "Status = 'SUCCESS'" in ai

    def test_actions_default_missing_action_types_to_zero(self):
        """Only one action type existing in the data must not silently drop
        the other two keys from the payload."""
        def side_effect(query, params=None):
            if 'Action' in query and 'IN (' in query:
                return [{'Action': 'add', 'Cnt': 3}]
            return []
        payload = self._payload(side_effect)
        assert payload['actions'] == {'add': 3, 'edit': 0, 'delete': 0}

    def test_actions_query_is_scoped_by_profile_via_review_sessions(self):
        """Behavioural, not source-inspection: the query text alone proves
        nothing about which bound parameter actually reaches SQL. A prior
        version of this test asserted only the IN-clause text and would have
        passed even with the ProfileID filter deleted."""
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=9):
            a.app.config['TESTING'] = True
            a.app.test_client().get('/api/explore/timing')
        assert captured
        action_calls = [(q, p) for q, p in captured if "rl.Action IN (" in q]
        assert action_calls, "no query selected rl.Action"
        query, params = action_calls[0]
        assert "rs.ProfileID = ?" in query
        assert 9 in (params or ())

    def test_reading_time_by_category_reports_sample_count(self):
        def side_effect(query, params=None):
            if 'CategoryName' in query and 'AvgSeconds' in query:
                return [{'CategoryID': 4, 'CategoryName': 'History', 'AvgSeconds': 5.0,
                         'Samples': 3}]
            return []
        payload = self._payload(side_effect)
        # medianSeconds comes from a separate per-value query this fake
        # leaves empty, so it is null here; tests/test_analytics_page_api.py
        # covers it.
        assert payload['reviewTimeByCategory'] == [
            {'id': 4, 'category': 'History', 'avgSeconds': 5.0, 'samples': 3,
             'medianSeconds': None}
        ]

    def test_category_query_filters_timed_out_and_active_categories(self):
        """Bounded to explore_timing itself: `COALESCE(rl.TimedOut, 0) = 0`
        also appears downstream in calculate_review_streak, so an unbounded
        slice to end-of-file would let that unrelated occurrence satisfy the
        assertion even if explore_timing's own filter were deleted."""
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_timing')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = src[start:end]
        assert "COALESCE(rl.TimedOut, 0) = 0" in block
        assert "c.IsActive = 1" in block

    def test_questions_uses_the_real_generated_at_column(self):
        """Questions has no CreatedDate column - GeneratedAt is the actual
        creation timestamp (schema_definitions.md / factdari_setup.sql).
        Bounded to explore_timing itself, same reasoning as the test above."""
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_timing')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = src[start:end]
        assert 'GeneratedAt' in block
        assert 'CreatedDate' not in block

    def test_questions_series_is_zero_filled_across_the_window(self):
        """The London date is pinned: the fixture rows sit in August 2026,
        and with the real clock the 30-day window walked past them, so this
        failed on every run from mid-September on."""
        def side_effect(query, params=None):
            if 'LondonNow' in query and 'today' in query:
                return [{'today': date(2026, 8, 22)}]
            if 'GeneratedAt' in query:
                return [{'Date': '2026-08-10', 'Generated': 4}]
            if 'QuestionShownAt' in query:
                return [{'Date': '2026-08-12', 'Shown': 2}]
            return []
        payload = self._payload(side_effect)
        dates = [row['date'] for row in payload['questions']]
        assert '2026-08-10' in dates
        assert '2026-08-12' in dates
        for row in payload['questions']:
            assert 'generated' in row and 'shown' in row
            assert isinstance(row['generated'], int)
            assert isinstance(row['shown'], int)
        # 30-day window, one entry per day, ending on the London date
        assert len(payload['questions']) == 30
        assert dates[-1] == '2026-08-22'


class TestAIEndpoint:
    def _payload(self, side_effect=None, url='/api/ai'):
        import analytics_factdari as a
        if side_effect is None:
            side_effect = lambda query, params=None: []
        with patch.object(a, 'fetch_query', side_effect=side_effect), \
             patch.object(a, 'get_default_profile_id', return_value=1):
            a.app.config['TESTING'] = True
            return json.loads(a.app.test_client().get(url).data)

    def test_route_is_registered(self):
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            assert '/api/ai' in [r.rule for r in app.url_map.iter_rules()]

    def test_returns_the_documented_top_level_keys(self):
        payload = self._payload()
        for key in ('range', 'kpis', 'costOverTime', 'byOperation',
                    'byCategory', 'latency', 'byProvider', 'recent'):
            assert key in payload, f"missing key: {key}"
        for key in ('totalCost', 'totalTokens', 'calls', 'avgLatencyMs', 'successRate'):
            assert key in payload['kpis']
        for key in ('avgMs', 'p95Ms', 'samples'):
            assert key in payload['latency']

    @pytest.mark.parametrize("value,expected", [
        ('7d', '7d'), ('30d', '30d'), ('6m', '6m'), ('all', 'all'),
        ('bogus', '30d'), ('', '30d'), (None, '30d'),
    ])
    def test_range_is_validated_against_an_allowlist(self, value, expected):
        url = '/api/ai' if value is None else f'/api/ai?range={value}'
        payload = self._payload(url=url)
        assert payload['range'] == expected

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

    def test_every_aiusagelogs_query_is_scoped_by_profile(self):
        """Spec 2.5 / CLAUDE.md make profile scoping an invariant, and
        today/explore-sessions/explore-timing each have a scoping test for
        their own queries. /api/ai is the last endpoint and had none: deleting
        `ProfileID = ?` from all eight of its queries left the suite green,
        which would silently blend another profile's AI spend into these
        KPIs. Behavioural, not source-inspection - the query text alone
        proves nothing about which bound parameter actually reaches SQL, so
        this spies on fetch_query and asserts on what was actually captured,
        same as test_actions_query_is_scoped_by_profile_via_review_sessions
        above."""
        import re
        import analytics_factdari as a
        captured = []

        def spy(query, params=None):
            captured.append((query, params))
            return []

        with patch.object(a, 'fetch_query', side_effect=spy), \
             patch.object(a, 'get_default_profile_id', return_value=42):
            a.app.config['TESTING'] = True
            a.app.test_client().get('/api/ai')
        ai_queries = [(q, p) for q, p in captured if 'AIUsageLogs' in q]
        assert len(ai_queries) >= 8, (
            f"expected at least 8 AIUsageLogs queries, got {len(ai_queries)}")
        for query, params in ai_queries:
            assert re.search(r'\bProfileID\s*=\s*\?', query), (
                f"query missing a ProfileID filter: {query[:120]!r}")
            assert 42 in (params or ()), (
                f"ProfileID param not bound to the query: {query[:120]!r}")

    def test_kpis_and_latency_are_null_with_zero_samples(self):
        """An average/rate over zero rows is undefined, not zero - reporting
        0 would read as 'instant, all failed' rather than 'no data yet'."""
        payload = self._payload()
        assert payload['kpis']['avgLatencyMs'] is None
        assert payload['kpis']['successRate'] is None
        assert payload['kpis']['totalCost'] == 0
        assert payload['kpis']['totalTokens'] == 0
        assert payload['kpis']['calls'] == 0
        assert payload['latency']['avgMs'] is None
        assert payload['latency']['p95Ms'] is None
        assert payload['latency']['samples'] == 0

    def test_kpis_success_rate_computed_from_summary_row(self):
        def side_effect(query, params=None):
            if 'AvgLatencyMs' in query and 'SuccessCount' in query:
                return [{'TotalCost': 1.5, 'TotalTokens': 1000, 'Calls': 4,
                          'AvgLatencyMs': 250.0, 'SuccessCount': 3}]
            return []
        payload = self._payload(side_effect)
        assert payload['kpis']['totalCost'] == 1.5
        assert payload['kpis']['totalTokens'] == 1000
        assert payload['kpis']['calls'] == 4
        assert payload['kpis']['avgLatencyMs'] == 250.0
        assert payload['kpis']['successRate'] == 75.0

    def test_by_category_buckets_deleted_facts_under_a_literal_label(self):
        """The COALESCE that turns a NULL CategoryName into '(deleted)' runs
        in SQL, which this mock bypasses entirely - so the row handed back
        here simulates SQL's own output (already coalesced), and the
        assertion is that ai_data passes it through rather than dropping or
        relabelling it. The companion source-inspection test below is what
        actually proves the SQL performs that COALESCE."""
        def side_effect(query, params=None):
            if 'CategoryName' in query:
                return [{'CategoryName': '(deleted)', 'CallCount': 2, 'TotalCost': 0.5},
                        {'CategoryName': 'Science', 'CallCount': 5, 'TotalCost': 1.2}]
            return []
        payload = self._payload(side_effect)
        categories = {row['category']: row for row in payload['byCategory']}
        assert '(deleted)' in categories
        assert categories['(deleted)']['calls'] == 2
        assert categories['(deleted)']['cost'] == 0.5
        assert 'Science' in categories

    def test_by_category_sql_coalesces_null_category_to_the_deleted_marker(self):
        """Bounded to ai_data itself: ai_data is now the last route in the
        file (Phase 6 Task 3 added it after explore_timing), so the boundary
        is the next top-level def (calculate_review_streak) rather than the
        next `@app.route`, which does not recur after this function - the
        same reasoning as explore_timing's own source-inspection tests."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        assert "COALESCE(c.CategoryName, '(deleted)')" in block

    def test_by_category_uses_left_join_not_inner(self):
        """An INNER JOIN through Facts would silently drop NULL-FactID rows,
        so byCategory's total would stop reconciling with kpis.totalCost."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        anchor = block.index("'(deleted)'")
        category_block = block[max(0, anchor - 100):anchor + 500]
        assert 'LEFT JOIN Facts' in category_block
        assert 'INNER JOIN Facts' not in category_block

    def test_aggregates_include_deleted_fact_rows(self):
        """CLAUDE.md: aggregate AI totals include FactID IS NULL rows - the
        spend really happened. Only ranking/audit tables filter them."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        summary = block[:block.index('byCategory')] if 'byCategory' in block else block
        assert 'FactID IS NOT NULL' not in summary, (
            "aggregate AI queries must not exclude deleted-fact rows"
        )

    def test_recent_log_preserves_deleted_facts_via_snapshot(self):
        """Comments are stripped first: an earlier draft of this function had
        a comment ABOVE the query that mentioned both FactContentSnapshot and
        'Deleted Fact' in prose, which let a bare substring check pass even
        after the fallback was deleted from the actual SQL."""
        import io, os, re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def ai_data')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = re.sub(r'(?m)#.*$', '', src[start:end])
        assert 'FactContentSnapshot' in block
        assert "'Deleted Fact'" in block
