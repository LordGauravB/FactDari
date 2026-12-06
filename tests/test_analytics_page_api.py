"""
Unit tests for the server half of the analytics page: the `/` route and its
security headers, `asOf`, /api/history, /api/collection, and the additions to
/api/progress, /api/explore/sessions and /api/ai.

Same approach as tests/test_analytics.py: fetch_query is replaced by a fake
that routes on a needle in the SQL text and records every (query, params)
pair, so assertions can be made on what actually reached the database.
conftest.py's autouse fixture disables the rate limiter.
"""
import inspect
import io
import json
import os
import re
import sys
from datetime import date, datetime
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analytics_factdari as a  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A London date deliberately far from the host's date, so anything that
# leaned on date.today() instead of SQL shows up as a wrong answer.
LONDON_TODAY = date(2026, 8, 22)
LONDON_NOW = datetime(2026, 8, 22, 21, 15, 7, 123000)


def _source():
    return io.open(os.path.join(ROOT, 'analytics_factdari.py'), encoding='utf-8').read()


def _function_source(func):
    """A function's source with Python comments and SQL comments removed, so
    a needle cannot be satisfied by prose explaining it."""
    src = inspect.getsource(func)
    src = re.sub(r'(?m)#.*$', '', src)
    return re.sub(r'(?m)--.*$', '', src)


class FakeDB:
    """Route each query to rows by needle (first match wins) and record it."""

    def __init__(self, routes=None, today=LONDON_TODAY, now=LONDON_NOW):
        self.routes = list(routes or [])
        self.today = today
        self.now = now
        self.calls = []

    def __call__(self, query, params=None):
        self.calls.append((query, params))
        if 'AS AsOf' in query:
            return [{'AsOf': self.now}] if self.now is not None else []
        if 'LondonNow' in query and 'today' in query:
            return [{'today': self.today}]
        for needle, rows in self.routes:
            if needle in query:
                return rows
        return []

    def queries_with(self, needle):
        return [(q, p) for q, p in self.calls if needle in q]


def _get(url, fake, profile_id=1):
    with patch.object(a, 'fetch_query', side_effect=fake), \
         patch.object(a, 'get_default_profile_id', return_value=profile_id):
        a.app.config['TESTING'] = True
        resp = a.app.test_client().get(url)
    return resp


def _json(url, fake, profile_id=1):
    resp = _get(url, fake, profile_id)
    assert resp.status_code == 200, resp.data[:500]
    return json.loads(resp.data)


# --------------------------------------------------------------------------
# GET /, static files and security headers
# --------------------------------------------------------------------------

EXPECTED_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
)


@pytest.fixture
def stub_template(monkeypatch):
    """Serve a stand-in index.html from memory, so these tests neither need
    nor touch the real templates/ folder (built separately)."""
    from jinja2 import DictLoader
    monkeypatch.setattr(a.app.jinja_env, 'loader',
                        DictLoader({'index.html': '<!doctype html><title>stub</title>'}))


class TestIndexRoute:
    def test_route_is_registered(self):
        assert '/' in [r.rule for r in a.app.url_map.iter_rules()]

    def test_renders_index_html(self, stub_template):
        resp = _get('/', FakeDB())
        assert resp.status_code == 200
        assert b'stub' in resp.data
        assert resp.mimetype == 'text/html'

    def test_asks_for_the_index_template(self):
        with patch.object(a, 'render_template', return_value='ok') as render:
            resp = _get('/', FakeDB())
        assert resp.status_code == 200
        render.assert_called_once_with('index.html')

    def test_get_is_not_blocked_by_csrf(self, stub_template):
        """CSRFProtect is on app-wide; a plain GET of the page must not need a
        token. WTF_CSRF_ENABLED is left at its real value here."""
        assert a.app.config.get('WTF_CSRF_ENABLED', True) is not False
        resp = _get('/', FakeDB())
        assert resp.status_code == 200

    def test_the_real_template_renders_when_it_exists(self):
        path = os.path.join(ROOT, 'templates', 'index.html')
        if not os.path.exists(path):
            pytest.skip('templates/index.html not built yet')
        resp = _get('/', FakeDB())
        assert resp.status_code == 200
        assert resp.mimetype == 'text/html'


class TestStaticFiles:
    def test_flask_static_route_is_enabled_at_slash_static(self):
        assert a.app.static_url_path == '/static'
        assert a.app.static_folder and os.path.normcase(a.app.static_folder) == \
            os.path.normcase(os.path.join(ROOT, 'static'))
        assert 'static' in {r.endpoint for r in a.app.url_map.iter_rules()}

    def test_a_static_file_is_served_with_the_security_headers(self):
        static_root = os.path.join(ROOT, 'static')
        found = None
        for dirpath, _dirs, files in os.walk(static_root):
            for name in files:
                found = os.path.relpath(os.path.join(dirpath, name), static_root)
                break
            if found:
                break
        if not found:
            pytest.skip('no static files yet')
        url = '/static/' + found.replace(os.sep, '/')
        resp = a.app.test_client().get(url)
        try:
            assert resp.status_code == 200
            assert resp.headers['Content-Security-Policy'] == EXPECTED_CSP
            assert resp.headers['X-Content-Type-Options'] == 'nosniff'
            # Revalidated on every load, so an update never runs old scripts.
            assert resp.headers['Cache-Control'] == 'no-cache'
        finally:
            resp.close()

    def test_the_page_revalidates_but_data_keeps_its_own_caching(self, stub_template):
        assert _get('/', FakeDB()).headers['Cache-Control'] == 'no-cache'
        assert _get('/api/history', FakeDB()).headers.get('Cache-Control') != 'no-cache'


class TestSecurityHeaders:
    @pytest.mark.parametrize('url', ['/', '/api/history', '/api/today'])
    def test_every_response_carries_the_headers(self, url, stub_template):
        resp = _get(url, FakeDB())
        assert resp.status_code == 200
        assert resp.headers['Content-Security-Policy'] == EXPECTED_CSP
        assert resp.headers['X-Content-Type-Options'] == 'nosniff'
        assert resp.headers['Referrer-Policy'] == 'no-referrer'

    def test_an_error_response_carries_them_too(self):
        resp = a.app.test_client().get('/no-such-page')
        assert resp.status_code == 404
        assert resp.headers['Content-Security-Policy'] == EXPECTED_CSP

    def test_the_policy_allows_nothing_inline_or_remote(self):
        csp = a.CONTENT_SECURITY_POLICY
        assert 'unsafe-inline' not in csp and 'unsafe-eval' not in csp
        assert 'http:' not in csp and 'https:' not in csp and '*' not in csp


class TestEveryRouteIsRateLimited:
    """CLAUDE.md: every route carries its own per-second @limiter.limit."""

    def test_each_registered_view_has_a_per_second_limit(self):
        missing = []
        for rule in a.app.url_map.iter_rules():
            if rule.endpoint == 'static':
                continue   # Flask's own route; covered by default_limits
            view = a.app.view_functions[rule.endpoint]
            src = inspect.getsource(view)   # unwraps to the decorated def
            head = src[:src.index('def ')]
            if '@limiter.limit(' not in head or 'rate_limit_per_second' not in head:
                missing.append(rule.rule)
        assert not missing, 'routes without a per-second limiter: %s' % missing

    def test_every_app_route_in_the_source_is_followed_by_a_limit(self):
        """Source-level twin of the test above: each @app.route decorator
        block must include @limiter.limit before its def."""
        src = _source()
        for m in re.finditer(r"@app\.route\('([^']+)'\)", src):
            block = src[m.start():src.index('\ndef ', m.start())]
            assert '@limiter.limit(' in block, m.group(1)
            assert 'rate_limit_per_second' in block, m.group(1)

    @pytest.mark.parametrize('route', ['/', '/api/history', '/api/collection'])
    def test_new_routes_are_registered(self, route):
        assert route in [r.rule for r in a.app.url_map.iter_rules()]


# --------------------------------------------------------------------------
# asOf
# --------------------------------------------------------------------------

class TestAsOf:
    @pytest.mark.parametrize('driver_value,expected', [
        (datetime(2026, 8, 22, 21, 15, 7, 123000), '2026-08-22T21:15:07'),
        ('2026-08-22 21:15:07.123', '2026-08-22T21:15:07'),
        ('2026-08-22T21:15:07', '2026-08-22T21:15:07'),
        (date(2026, 8, 22), '2026-08-22T00:00:00'),
        (None, None),
        ('garbage', None),
    ])
    def test_normalises_driver_values_to_whole_seconds(self, driver_value, expected):
        with patch.object(a, 'fetch_query', return_value=[{'AsOf': driver_value}]):
            assert a.london_now('test') == expected

    def test_reads_london_time_from_sql(self):
        fake = FakeDB()
        with patch.object(a, 'fetch_query', side_effect=fake):
            a.london_now('test')
        query = fake.calls[0][0]
        assert 'dbo.LondonNow()' in query and 'GETDATE' not in query.upper()

    def test_failure_is_none_not_the_host_clock(self):
        with patch.object(a, 'fetch_query', side_effect=Exception('db down')):
            assert a.london_now('test') is None

    def test_no_rows_is_none(self):
        with patch.object(a, 'fetch_query', return_value=[]):
            assert a.london_now('test') is None

    @pytest.mark.parametrize('url', [
        '/api/today', '/api/progress', '/api/explore/sessions', '/api/ai',
        '/api/history', '/api/collection',
    ])
    def test_each_page_endpoint_carries_asof(self, url):
        with patch.object(a, 'calculate_review_streak', return_value={}):
            payload = _json(url, FakeDB())
        assert payload['asOf'] == '2026-08-22T21:15:07'

    def test_asof_is_null_when_the_clock_query_returns_nothing(self):
        payload = _json('/api/history', FakeDB(now=None))
        assert payload['asOf'] is None


# --------------------------------------------------------------------------
# /api/history
# --------------------------------------------------------------------------

def _history_fake(day_rows, review_dates=None, split_rows=None):
    """review_dates feed calculate_review_streak (DESC, like its SQL);
    split_rows feed each day's per-category split."""
    return FakeDB(routes=[
        ('AS SplitDay', split_rows or []),
        ('as ReviewDay', day_rows),
        ('as ReviewDate', review_dates or []),
    ])


class TestHistoryEndpoint:
    DAYS = [
        {'ReviewDay': '2026-08-20', 'Views': 5, 'Sessions': 1, 'Seconds': 40},
        {'ReviewDay': date(2026, 8, 21), 'Views': 3, 'Sessions': 2, 'Seconds': None},
        {'ReviewDay': datetime(2026, 8, 22, 0, 0), 'Views': 1, 'Sessions': 1, 'Seconds': 7},
    ]

    def test_shape_and_key_names(self):
        payload = _json('/api/history', _history_fake(self.DAYS))
        assert set(payload) == {'asOf', 'today', 'firstDay', 'lastDay', 'days', 'streak',
                                'categories'}
        assert set(payload['streak']) == {'current', 'longest', 'longestStart',
                                          'longestEnd', 'lastReview'}
        for day in payload['days']:
            assert set(day) == {'date', 'views', 'sessions', 'seconds', 'categories'}

    def test_days_are_iso_dates_ascending_with_first_and_last(self):
        payload = _json('/api/history', _history_fake(self.DAYS))
        dates = [d['date'] for d in payload['days']]
        assert dates == ['2026-08-20', '2026-08-21', '2026-08-22']
        assert payload['firstDay'] == '2026-08-20'
        assert payload['lastDay'] == '2026-08-22'

    def test_null_reading_time_sums_to_zero_seconds(self):
        payload = _json('/api/history', _history_fake(self.DAYS))
        assert payload['days'][1]['seconds'] == 0
        assert payload['days'][0] == {'date': '2026-08-20', 'views': 5,
                                      'sessions': 1, 'seconds': 40, 'categories': []}

    def test_today_is_the_sql_london_date_not_the_host_date(self):
        payload = _json('/api/history', _history_fake(self.DAYS))
        assert payload['today'] == '2026-08-22'
        assert 'date.today()' not in _function_source(a.history_data)

    def test_no_history_gives_nulls_and_an_empty_list(self):
        payload = _json('/api/history', _history_fake([]))
        assert payload['days'] == []
        assert payload['firstDay'] is None and payload['lastDay'] is None
        assert payload['streak'] == {'current': 0, 'longest': 0, 'longestStart': None,
                                     'longestEnd': None, 'lastReview': None}

    def test_scoped_to_the_profile_through_review_sessions(self):
        fake = _history_fake(self.DAYS)
        _json('/api/history', fake, profile_id=7)
        (query, params), = fake.queries_with('as ReviewDay')
        assert 'rs.ProfileID = ?' in query
        assert 'JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID' in query
        assert params == (7,)

    def test_views_of_deleted_facts_are_included(self):
        """An aggregate total: a review of a fact since deleted (FactID NULL)
        still happened. No join to Facts, no FactID filter at all."""
        fake = _history_fake(self.DAYS)
        _json('/api/history', fake)
        (query, _), = fake.queries_with('as ReviewDay')
        sql = re.sub(r'(?m)--.*$', '', query)
        assert 'JOIN Facts' not in sql
        assert 'FactID' not in sql

    def test_views_are_counted_exactly_like_today_total_reviews(self):
        """sum(days[].views) must equal /api/today's kpis.totalReviews, so
        both must use the same filter set."""
        fake = _history_fake(self.DAYS)
        _json('/api/history', fake)
        (history_sql, _), = fake.queries_with('as ReviewDay')
        today_fake = FakeDB()
        with patch.object(a, 'calculate_review_streak', return_value={}):
            _json('/api/today', today_fake)
        (total_sql, _), = today_fake.queries_with('as TotalReviews')
        for predicate in ("(rl.Action IS NULL OR rl.Action = 'view')",
                          'COALESCE(rl.TimedOut, 0) = 0',
                          'rs.ProfileID = ?',
                          'JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID'):
            assert predicate in history_sql, predicate
            assert predicate in total_sql, predicate
        assert 'COUNT(*) as Views' in history_sql
        assert 'COUNT(DISTINCT rl.SessionID) as Sessions' in history_sql
        assert 'SUM(CAST(rl.FactReadingTime AS BIGINT))' in history_sql

    def test_days_are_grouped_by_the_london_review_date_with_no_window(self):
        fake = _history_fake(self.DAYS)
        _json('/api/history', fake)
        (query, params), = fake.queries_with('as ReviewDay')
        assert 'GROUP BY CONVERT(date, rl.ReviewDate)' in query
        assert 'ReviewDate >=' not in query and len(params) == 1

    def test_streak_comes_from_calculate_review_streak(self):
        streak = {'current_streak': 2, 'longest_streak': 14, 'last_review': '2026-08-22',
                  'longest_start': '2025-12-22', 'longest_end': '2026-01-04'}
        with patch.object(a, 'calculate_review_streak', return_value=streak) as calc:
            payload = _json('/api/history', _history_fake(self.DAYS), profile_id=3)
        calc.assert_called_once_with(3)
        assert payload['streak'] == {'current': 2, 'longest': 14,
                                     'longestStart': '2025-12-22',
                                     'longestEnd': '2026-01-04',
                                     'lastReview': '2026-08-22'}
        assert 'LongestStreak' not in _function_source(a.history_data)

    def test_no_getdate(self):
        assert 'GETDATE' not in _function_source(a.history_data).upper()


class TestHistoryCategorySplit:
    """Each day's views split by category, so the calendar can colour a day
    by its main category."""
    DAYS = [
        {'ReviewDay': '2026-08-20', 'Views': 9, 'Sessions': 1, 'Seconds': 40},
        {'ReviewDay': '2026-08-21', 'Views': 4, 'Sessions': 1, 'Seconds': 12},
    ]
    SPLIT = [
        {'SplitDay': '2026-08-20', 'SplitCategoryID': 7, 'SplitCategoryName': 'Space',
         'SplitViews': 2},
        {'SplitDay': date(2026, 8, 20), 'SplitCategoryID': 3, 'SplitCategoryName': 'History',
         'SplitViews': 5},
        {'SplitDay': '2026-08-20', 'SplitCategoryID': 9, 'SplitCategoryName': 'Music',
         'SplitViews': 2},
    ]

    def _payload(self, split=None, profile_id=1):
        return _json('/api/history', _history_fake(self.DAYS, split_rows=split or self.SPLIT),
                     profile_id=profile_id)

    def test_a_day_lists_its_categories_most_viewed_first(self):
        day = self._payload()['days'][0]
        assert day['categories'] == [[3, 5], [7, 2], [9, 2]]

    def test_ties_are_broken_by_id_so_the_main_category_never_flips(self):
        reordered = list(reversed(self.SPLIT))
        assert self._payload(reordered)['days'][0]['categories'] == [[3, 5], [7, 2], [9, 2]]

    def test_a_day_with_no_live_facts_has_an_empty_split(self):
        assert self._payload()['days'][1]['categories'] == []

    def test_the_payload_names_every_category_in_id_order(self):
        assert self._payload()['categories'] == [
            {'id': 3, 'name': 'History'}, {'id': 7, 'name': 'Space'},
            {'id': 9, 'name': 'Music'}]

    def test_rows_without_a_category_or_views_are_dropped(self):
        split = self.SPLIT + [
            {'SplitDay': '2026-08-21', 'SplitCategoryID': None, 'SplitViews': 4},
            {'SplitDay': '2026-08-21', 'SplitCategoryID': 5, 'SplitCategoryName': 'Art',
             'SplitViews': 0},
            {'SplitDay': None, 'SplitCategoryID': 6, 'SplitCategoryName': 'Maths',
             'SplitViews': 3},
        ]
        payload = self._payload(split)
        assert payload['days'][1]['categories'] == []
        assert [c['id'] for c in payload['categories']] == [3, 7, 9]

    def test_the_split_never_changes_the_day_totals(self):
        """The split covers live facts only; the day's views stay the full
        count, deleted facts included."""
        day = self._payload()['days'][0]
        assert day['views'] == 9
        assert sum(v for _, v in day['categories']) == 9
        assert self._payload([self.SPLIT[1]])['days'][0]['views'] == 9

    def test_counted_and_scoped_like_the_views(self):
        fake = _history_fake(self.DAYS, split_rows=self.SPLIT)
        _json('/api/history', fake, profile_id=7)
        (split_sql, params), = fake.queries_with('AS SplitDay')
        (views_sql, _), = fake.queries_with('as ReviewDay')
        for predicate in ("(rl.Action IS NULL OR rl.Action = 'view')",
                          'COALESCE(rl.TimedOut, 0) = 0',
                          'rs.ProfileID = ?',
                          'JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID'):
            assert predicate in split_sql, predicate
            assert predicate in views_sql, predicate
        assert params == (7,)
        assert 'GROUP BY CONVERT(date, rl.ReviewDate), c.CategoryID' in split_sql
        assert 'ReviewDate >=' not in split_sql


# --------------------------------------------------------------------------
# /api/today: category ids on the feed and on questions due for refresh
# --------------------------------------------------------------------------

class TestTodayCategoryIds:
    def _payload(self, routes):
        with patch.object(a, 'calculate_review_streak', return_value={}):
            return _json('/api/today', FakeDB(routes=routes))

    def test_feed_rows_carry_their_category_id_or_null(self):
        rows = [
            {'EventAt': LONDON_NOW, 'EventType': 'view', 'Title': 'A fact',
             'Detail': 'History', 'CategoryID': 3},
            {'EventAt': LONDON_NOW, 'EventType': 'achievement', 'Title': 'First steps',
             'Detail': 'reviews', 'CategoryID': None},
        ]
        feed = self._payload([('AS EventType', rows)])['feed']
        assert [f['categoryId'] for f in feed] == [3, None]
        assert set(feed[0]) == {'at', 'type', 'title', 'detail', 'categoryId'}

    def test_every_feed_branch_selects_a_category_id(self):
        """UNION ALL needs the same columns in every branch; achievements
        have no category, so theirs is a typed NULL."""
        assert a.FEED_QUERY.count('AS CategoryID') == 3
        assert 'CAST(NULL AS INT) AS CategoryID' in a.FEED_QUERY

    def test_questions_due_carry_their_category_id(self):
        rows = [{'Content': 'A fact', 'QuestionsRefreshCountdown': 4,
                 'CategoryName': 'Space', 'CategoryID': 7}]
        due = self._payload([('QuestionsRefreshCountdown ASC', rows)])['dueForRefresh']
        assert due == [{'content': 'A fact', 'category': 'Space', 'categoryId': 7,
                        'countdown': 4}]


# --------------------------------------------------------------------------
# calculate_review_streak: longest run's start and end
# --------------------------------------------------------------------------

def _streak(dates_desc, today=date(2026, 8, 22)):
    rows = [{'ReviewDate': d} for d in dates_desc]
    with patch.object(a, 'fetch_query', side_effect=[rows, [{'today': today}]]):
        return a.calculate_review_streak(1)


class TestReviewStreakRunDates:
    def test_ties_keep_the_earliest_run(self):
        result = _streak(['2026-01-12', '2026-01-11', '2026-01-10',
                          '2026-01-03', '2026-01-02', '2026-01-01'])
        assert result['longest_streak'] == 3
        assert (result['longest_start'], result['longest_end']) == ('2026-01-01', '2026-01-03')

    def test_a_longer_later_run_wins(self):
        result = _streak(['2026-02-04', '2026-02-03', '2026-02-02', '2026-02-01',
                          '2026-01-03', '2026-01-02'])
        assert result['longest_streak'] == 4
        assert (result['longest_start'], result['longest_end']) == ('2026-02-01', '2026-02-04')

    def test_a_single_day_is_its_own_run(self):
        result = _streak([date(2026, 3, 5)])
        assert result['longest_streak'] == 1
        assert result['longest_start'] == result['longest_end'] == '2026-03-05'

    def test_no_reviews_means_no_run(self):
        result = _streak([])
        assert result['longest_start'] is None and result['longest_end'] is None

    def test_current_and_longest_are_unchanged(self):
        """The run dates ride along; the numbers are computed as before."""
        result = _streak(['2026-08-22', '2026-08-21', '2026-08-19', '2026-08-18',
                          '2026-08-17'])
        assert result['current_streak'] == 2
        assert result['longest_streak'] == 3
        assert result['last_review'] == '2026-08-22'
        assert (result['longest_start'], result['longest_end']) == ('2026-08-17', '2026-08-19')

    def test_existing_callers_still_render_with_the_extra_keys(self):
        streak = {'current_streak': 1, 'longest_streak': 3, 'last_review': '2026-08-22',
                  'longest_start': '2026-08-20', 'longest_end': '2026-08-22'}
        with patch.object(a, 'calculate_review_streak', return_value=streak):
            today = _json('/api/today', FakeDB())
            progress = _json('/api/progress', FakeDB())
        assert today['kpis']['streak'] == 1 and today['kpis']['longestStreak'] == 3
        assert progress['streak'] == {'current': 1, 'longest': 3, 'lastReview': '2026-08-22'}


# --------------------------------------------------------------------------
# /api/progress: categories and achievement tracks
# --------------------------------------------------------------------------

CATEGORY_ROW = {
    'CategoryID': 4, 'CategoryName': 'Technology', 'Facts': 147, 'Known': 13,
    'Favourites': 2, 'Reviews': 267, 'WithQuestions': 118, 'Seen': 118,
    'LastReviewed': datetime(2026, 8, 13, 19, 48, 46, 997000),
}


def _ach(name, category, threshold, unlocked, reward=10):
    return {'Name': name, 'Category': category, 'Threshold': threshold, 'RewardXP': reward,
            'UnlockDate': datetime(2026, 1, 1, 9, 0) if unlocked else None}


def _progress_fake(achievements=None, profile=None, pf_counts=None, categories=None,
                   today=LONDON_TODAY):
    return FakeDB(routes=[
        ('as WithQuestions', categories if categories is not None else [CATEGORY_ROW]),
        ('LEFT JOIN AchievementUnlocks', achievements or []),
        ('FROM GamificationProfile', [profile] if profile else []),
        ('AS EasyCount', [pf_counts] if pf_counts else []),
    ], today=today)


class TestProgressCategories:
    def test_each_category_gains_id_seen_never_seen_and_last_reviewed(self):
        payload = _json('/api/progress', _progress_fake())
        cat = payload['categories'][0]
        assert cat['id'] == 4
        assert cat['seen'] == 118
        assert cat['neverSeen'] == 147 - 118
        assert cat['lastReviewed'] == '2026-08-13T19:48:46'

    def test_existing_keys_are_untouched(self):
        cat = _json('/api/progress', _progress_fake())['categories'][0]
        assert cat['category'] == 'Technology'
        assert cat['facts'] == 147 and cat['known'] == 13
        assert cat['reviews'] == 267 and cat['favourites'] == 2
        assert cat['pct'] == 8.8 and cat['questionCoverage'] == 80.3

    def test_never_reviewed_category_has_null_last_reviewed(self):
        row = dict(CATEGORY_ROW, Seen=0, LastReviewed=None)
        cat = _json('/api/progress', _progress_fake(categories=[row]))['categories'][0]
        assert cat['seen'] == 0 and cat['neverSeen'] == 147
        assert cat['lastReviewed'] is None

    def test_category_query_defines_seen_and_groups_by_id(self):
        fake = _progress_fake()
        _json('/api/progress', fake, profile_id=5)
        (query, params), = fake.queries_with('as WithQuestions')
        assert 'c.CategoryID' in query
        assert 'GROUP BY c.CategoryID, c.CategoryName' in query
        assert 'SUM(CASE WHEN pf.PersonalReviewCount > 0 THEN 1 ELSE 0 END) as Seen' in query
        assert 'MAX(pf.LastViewedByUser) as LastReviewed' in query
        assert 'pf.ProfileID = ?' in query
        assert params == (5, 5, 5)


ALL_TRACK_ACHIEVEMENTS = [
    _ach('Add 5 facts', 'adds', 5, False),
    _ach('Delete 5 facts', 'deletes', 5, True),
    _ach('Edit 5 facts', 'edits', 5, True),
    _ach('Favorite 5 facts', 'favorites', 5, True),
    _ach('Favorite 10 facts', 'favorites', 10, False),
    _ach('Know 10 facts', 'known', 10, True),
    _ach('Know 100 facts', 'known', 100, True),
    _ach('Know 300 facts', 'known', 300, False, reward=100),
    _ach('Know 1000 facts', 'known', 1000, False),
    _ach('Review 1000 times', 'reviews', 1000, True),
    _ach('Review 5000 times', 'reviews', 5000, False, reward=600),
    _ach('3-day review streak', 'streak', 3, True),
    _ach('Zeta thing', 'zeta', 1, False),
    _ach('Alpha thing', 'alpha', 1, False),
]

PROFILE_ROW = {'TotalReviews': 1485, 'TotalAdds': 0, 'TotalEdits': 8, 'TotalDeletes': 23,
               'CurrentStreak': 4, 'LastCheckinDate': '2026-08-21'}


class TestAchievementTracks:
    def _tracks(self, achievements=ALL_TRACK_ACHIEVEMENTS, profile=PROFILE_ROW,
                pf_counts=None, today=LONDON_TODAY, profile_id=1):
        fake = _progress_fake(achievements, profile,
                              pf_counts or {'EasyCount': 104, 'FavoriteCount': 9}, today=today)
        payload = _json('/api/progress', fake, profile_id=profile_id)
        return payload['achievements']['tracks'], fake

    def test_shape_and_key_names(self):
        tracks, _ = self._tracks()
        for t in tracks:
            assert set(t) == {'track', 'current', 'unlocked', 'total', 'next',
                              'nextName', 'nextRewardXp'}

    def test_fixed_order_then_other_categories_alphabetically(self):
        tracks, _ = self._tracks()
        assert [t['track'] for t in tracks] == [
            'reviews', 'known', 'streak', 'favorites', 'edits', 'deletes', 'adds',
            'alpha', 'zeta']

    def test_next_is_the_lowest_threshold_still_locked(self):
        tracks = {t['track']: t for t in self._tracks()[0]}
        known = tracks['known']
        assert (known['unlocked'], known['total']) == (2, 4)
        assert (known['next'], known['nextName'], known['nextRewardXp']) == \
            (300, 'Know 300 facts', 100)
        assert tracks['reviews']['next'] == 5000
        assert tracks['reviews']['nextRewardXp'] == 600

    def test_next_is_null_when_every_tier_is_unlocked(self):
        tracks = {t['track']: t for t in self._tracks()[0]}
        for name in ('streak', 'edits', 'deletes'):
            t = tracks[name]
            assert t['unlocked'] == t['total']
            assert t['next'] is None and t['nextName'] is None and t['nextRewardXp'] is None

    def test_current_is_counted_like_get_achievements_with_status(self):
        tracks = {t['track']: t['current'] for t in self._tracks()[0]}
        assert tracks['reviews'] == 1485       # GamificationProfile.TotalReviews
        assert tracks['known'] == 104          # COUNT ProfileFacts IsEasy = 1
        assert tracks['favorites'] == 9        # COUNT ProfileFacts IsFavorite = 1
        assert tracks['edits'] == 8
        assert tracks['deletes'] == 23
        assert tracks['adds'] == 0
        assert tracks['alpha'] == 0            # no counter: 0, as there

    def test_counter_queries_mirror_gamification(self):
        _, fake = self._tracks(profile_id=6)
        (pf_sql, pf_params), = fake.queries_with('AS EasyCount')
        assert 'FROM ProfileFacts' in pf_sql and 'WHERE ProfileID = ?' in pf_sql
        assert 'IsEasy = 1' in pf_sql and 'IsFavorite = 1' in pf_sql
        assert pf_params == (6,)
        gp = [(q, p) for q, p in fake.queries_with('FROM GamificationProfile')
              if 'TotalReviews' in q]
        assert len(gp) == 1
        query, params = gp[0]
        for col in ('TotalReviews', 'TotalAdds', 'TotalEdits', 'TotalDeletes',
                    'CurrentStreak', 'LastCheckinDate'):
            assert col in query
        assert 'ProfileID = ?' in query and params == (6,)

    @pytest.mark.parametrize('last_checkin,expected', [
        ('2026-08-22', 4),               # checked in today
        ('2026-08-21', 4),               # yesterday: the run is still alive
        (date(2026, 8, 21), 4),
        ('2026-08-20', 0),               # older than yesterday: stale
        (datetime(2026, 8, 1, 0, 0), 0),
        (None, 0),                       # never checked in
    ])
    def test_streak_current_is_zero_once_the_last_checkin_is_stale(self, last_checkin, expected):
        profile = dict(PROFILE_ROW, LastCheckinDate=last_checkin)
        tracks = {t['track']: t['current'] for t in self._tracks(profile=profile)[0]}
        assert tracks['streak'] == expected

    def test_staleness_is_judged_against_the_sql_london_date(self):
        """With LastCheckinDate one day before the London date the streak is
        alive. The host clock (2026-12 when this was written) would call it
        stale, so a date.today() comparison fails this test."""
        profile = dict(PROFILE_ROW, LastCheckinDate='2026-08-21')
        tracks = {t['track']: t['current'] for t in self._tracks(profile=profile)[0]}
        assert tracks['streak'] == 4
        assert 'date.today()' not in _function_source(a.progress_data)

    def test_missing_profile_row_reports_zeros(self):
        fake = _progress_fake(ALL_TRACK_ACHIEVEMENTS, None, None)
        tracks = _json('/api/progress', fake)['achievements']['tracks']
        assert all(t['current'] == 0 for t in tracks)

    def test_the_api_does_not_import_gamification(self):
        """gamification.Gamification looks up its profile with a helper that
        can INSERT; the read-only API replicates the counting instead."""
        src = _source()
        assert not re.search(r'(?m)^\s*(import gamification|from gamification)', src)

    def test_achievement_tracks_helper_directly(self):
        tracks = a.achievement_tracks([
            {'name': 'B', 'category': 'known', 'threshold': 10, 'rewardXp': 5, 'unlocked': False},
            {'name': 'A', 'category': 'known', 'threshold': 5, 'rewardXp': 3, 'unlocked': False},
        ], {'known': 2})
        assert tracks == [{'track': 'known', 'current': 2, 'unlocked': 0, 'total': 2,
                           'next': 5, 'nextName': 'A', 'nextRewardXp': 3}]
        assert a.achievement_tracks([], {}) == []


# --------------------------------------------------------------------------
# /api/collection
# --------------------------------------------------------------------------

def _fact(fact_id, category, known=0, reviews=0, favourite=0, last_seen=None,
          questions=0, text='text'):
    return {'FactID': fact_id, 'CategoryID': category, 'IsKnown': known, 'Reviews': reviews,
            'IsFavorite': favourite, 'LastSeen': last_seen, 'Questions': questions,
            'FactText': text}


COLLECTION_ROWS = [
    _fact(10, 2, reviews=0),
    _fact(11, 1, reviews=3, favourite=1, last_seen=datetime(2026, 8, 13, 19, 48, 46, 500000),
          questions=3, text='Seen fact'),
    _fact(12, 1, known=1, reviews=1),
    _fact(13, 1, reviews=0),
    _fact(14, 1, reviews=7),
    _fact(15, 1, known=1, reviews=9),
    _fact(16, 1, reviews=3),
]


CHANGE_ROWS = [
    {'EventAt': datetime(2026, 8, 13, 19, 44, 1, 450000), 'Action': 'delete',
     'Title': 'Snapshot of a deleted fact', 'Category': 'Science', 'IsGone': 1},
    {'EventAt': datetime(2026, 7, 26, 8, 14, 11), 'Action': 'edit',
     'Title': 'An edited fact', 'Category': 'History', 'IsGone': 0},
]


def _collection_fake(rows=COLLECTION_ROWS, categories=None, changes=CHANGE_ROWS):
    return FakeDB(routes=[
        ("rl.Action IN ('add', 'edit', 'delete')", changes),
        ('AS FactText', rows),
        ('SELECT c.CategoryID, c.CategoryName', categories if categories is not None else [
            {'CategoryID': 1, 'CategoryName': 'General Knowledge'},
            {'CategoryID': 2, 'CategoryName': 'Science'},
        ]),
    ])


class TestCollectionEndpoint:
    def test_shape_and_key_names(self):
        payload = _json('/api/collection', _collection_fake())
        assert set(payload) == {'asOf', 'categories', 'facts', 'changes'}
        assert payload['categories'] == [{'id': 1, 'name': 'General Knowledge'},
                                         {'id': 2, 'name': 'Science'}]
        for fact in payload['facts']:
            assert set(fact) == {'id', 'categoryId', 'state', 'reviews', 'favourite',
                                 'lastSeen', 'questions', 'text'}

    def test_row_values(self):
        facts = {f['id']: f for f in _json('/api/collection', _collection_fake())['facts']}
        f = facts[11]
        assert f == {'id': 11, 'categoryId': 1, 'state': 'seen', 'reviews': 3,
                     'favourite': True, 'lastSeen': '2026-08-13T19:48:46',
                     'questions': 3, 'text': 'Seen fact'}
        assert facts[10]['lastSeen'] is None and facts[10]['favourite'] is False

    @pytest.mark.parametrize('known,reviews,state', [
        (True, 5, 'known'), (True, 0, 'known'), (False, 1, 'seen'),
        (False, 0, 'unseen'), (False, None, 'unseen'),
    ])
    def test_state_derivation(self, known, reviews, state):
        assert a.fact_state(known, reviews) == state

    def test_order_is_category_then_state_then_reviews_desc_then_id(self):
        facts = _json('/api/collection', _collection_fake())['facts']
        assert [f['id'] for f in facts] == [15, 12, 14, 11, 16, 13, 10]
        assert [f['state'] for f in facts] == ['known', 'known', 'seen', 'seen', 'seen',
                                               'unseen', 'unseen']

    def test_scoped_to_the_profile(self):
        fake = _collection_fake()
        _json('/api/collection', fake, profile_id=8)
        (facts_sql, facts_params), = fake.queries_with('AS FactText')
        assert 'f.CreatedBy = ?' in facts_sql and 'c.CreatedBy = ?' in facts_sql
        assert 'c.IsActive = 1' in facts_sql
        assert 'pf.ProfileID = ?' in facts_sql
        assert facts_params == (8, 8, 8)
        (cat_sql, cat_params), = fake.queries_with('SELECT c.CategoryID, c.CategoryName')
        assert 'c.CreatedBy = ?' in cat_sql and 'c.IsActive = 1' in cat_sql
        assert 'ORDER BY c.CategoryID' in cat_sql
        assert cat_params == (8,)

    def test_text_is_the_first_140_characters_and_questions_match_explore(self):
        fake = _collection_fake()
        _json('/api/collection', fake)
        (facts_sql, _), = fake.queries_with('AS FactText')
        assert 'LEFT(f.Content, 140)' in facts_sql
        assert a.QUESTION_COUNT_SQL + ' AS Questions' in facts_sql

    def test_one_query_for_every_fact_no_n_plus_one(self):
        small, big = _collection_fake(rows=COLLECTION_ROWS[:1]), _collection_fake()
        _json('/api/collection', small)
        _json('/api/collection', big)
        assert len(small.calls) == len(big.calls) <= 4

    def test_empty_collection(self):
        payload = _json('/api/collection', _collection_fake(rows=[], categories=[], changes=[]))
        assert payload['facts'] == [] and payload['categories'] == [] and payload['changes'] == []

    def test_changes_keep_deleted_facts_readable(self):
        changes = _json('/api/collection', _collection_fake())['changes']
        assert changes == [
            {'at': '2026-08-13T19:44:01', 'type': 'delete', 'text': 'Snapshot of a deleted fact',
             'category': 'Science', 'gone': True},
            {'at': '2026-07-26T08:14:11', 'type': 'edit', 'text': 'An edited fact',
             'category': 'History', 'gone': False},
        ]

    def test_changes_query_is_scoped_newest_first_and_falls_back_to_snapshots(self):
        fake = _collection_fake()
        _json('/api/collection', fake, profile_id=8)
        (sql, params), = fake.queries_with("rl.Action IN ('add', 'edit', 'delete')")
        assert params == (8,)
        assert 'rs.ProfileID = ?' in sql
        # A record of what happened: deleted facts stay, via the snapshot.
        assert 'LEFT JOIN Facts f' in sql
        assert 'COALESCE(f.Content, rl.FactContentSnapshot' in sql
        assert 'rl.CategoryIDSnapshot' in sql
        assert 'ORDER BY rl.ReviewDate DESC' in sql
        assert f'TOP {a.TOP_N_REVIEWS}' in sql


# --------------------------------------------------------------------------
# /api/explore/sessions summary
# --------------------------------------------------------------------------

def _sessions_fake(top_rows, all_rows):
    return FakeDB(routes=[
        ('TOP ', top_rows),
        ('GROUP BY s.SessionID, s.DurationSeconds', all_rows),
    ])


def _session(duration, facts):
    return {'SessionID': 1, 'StartTime': datetime(2026, 8, 1, 10, 0), 'DurationSeconds': duration,
            'UniqueFactsReviewed': facts, 'TotalReviews': facts, 'FactsPerMinute': 1.0,
            'TimedOut': False}


class TestSessionsSummary:
    def test_summary_covers_every_session_not_just_the_returned_rows(self):
        all_rows = [_session(60, 2)] * 150
        payload = _json('/api/explore/sessions', _sessions_fake(all_rows[:100], all_rows))
        assert len(payload['rows']) == 100
        assert payload['summary']['count'] == 150
        assert payload['summary']['totalSeconds'] == 150 * 60

    def test_summary_figures(self):
        all_rows = [_session(100, 4), _session(300, 10), _session(200, 1), _session(0, 0)]
        summary = _json('/api/explore/sessions', _sessions_fake([], all_rows))['summary']
        assert summary == {'count': 4, 'totalSeconds': 600, 'medianSeconds': 150,
                           'medianFacts': 2.5, 'longestSeconds': 300}

    def test_odd_count_median_is_the_middle_value(self):
        all_rows = [_session(10, 1), _session(50, 9), _session(20, 3)]
        summary = _json('/api/explore/sessions', _sessions_fake([], all_rows))['summary']
        assert summary['medianSeconds'] == 20 and summary['medianFacts'] == 3

    def test_no_sessions_gives_zero_count_and_nulls(self):
        summary = _json('/api/explore/sessions', _sessions_fake([], []))['summary']
        assert summary == {'count': 0, 'totalSeconds': None, 'medianSeconds': None,
                           'medianFacts': None, 'longestSeconds': None}

    def test_summary_query_uses_the_row_definitions_and_is_scoped(self):
        fake = _sessions_fake([], [])
        _json('/api/explore/sessions', fake, profile_id=4)
        (query, params), = fake.queries_with('GROUP BY s.SessionID, s.DurationSeconds\n')
        assert 'TOP' not in query
        assert 'COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed' in query
        assert "(rl.Action IS NULL OR rl.Action = 'view')" in query
        assert 'COALESCE(rl.TimedOut, 0) = 0' in query
        assert 'WHERE s.DurationSeconds IS NOT NULL' in query
        assert 's.ProfileID = ?' in query and params == (4,)

    def test_rows_are_unchanged(self):
        payload = _json('/api/explore/sessions', _sessions_fake([_session(125, 7)], []))
        assert payload['rows'][0]['durationSeconds'] == 125
        assert payload['rows'][0]['uniqueFacts'] == 7


# --------------------------------------------------------------------------
# /api/ai additions
# --------------------------------------------------------------------------

def _ai_fake(models=None, months=None, totals=None, logs=None):
    return FakeDB(routes=[
        ('GROUP BY ModelName, Provider', models or []),
        ('as Month', months or []),
        ('as FactsCovered', [totals] if totals else []),
        ('as AvgReadSeconds', [logs] if logs else []),
    ])


class TestAIAdditions:
    MODELS = [
        {'ModelName': 'deepseek-ai/DeepSeek-V3.1', 'Provider': 'together', 'CallCount': 736,
         'TotalCost': 0.1039838, 'AvgLatency': 1853.18},
        {'ModelName': 'deepseek/deepseek-v4-pro', 'Provider': 'openrouter', 'CallCount': 1,
         'TotalCost': 0.000364848, 'AvgLatency': None},
    ]

    def test_shape_and_key_names(self):
        payload = _json('/api/ai', _ai_fake(
            self.MODELS,
            [{'Month': '2025-12', 'Calls': 566, 'TotalCost': 0.0774017}],
            {'Generated': 2004, 'FactsCovered': 668, 'NeverShown': 675},
            {'Shown': 1462, 'AvgReadSeconds': 5.566}))
        assert payload['byModel'][0] == {'model': 'deepseek-ai/DeepSeek-V3.1',
                                         'provider': 'together', 'calls': 736,
                                         'cost': 0.1039838, 'avgLatencyMs': 1853.18}
        assert payload['byModel'][1]['avgLatencyMs'] is None
        assert payload['monthly'] == [{'month': '2025-12', 'calls': 566, 'cost': 0.0774017}]
        assert payload['questions'] == {'generated': 2004, 'factsCovered': 668, 'shown': 1462,
                                        'neverShown': 675, 'avgReadSeconds': 5.566}
        assert payload['currency'] == 'USD'

    def test_empty_data(self):
        payload = _json('/api/ai', _ai_fake())
        assert payload['byModel'] == [] and payload['monthly'] == []
        assert payload['questions'] == {'generated': 0, 'factsCovered': 0, 'shown': 0,
                                        'neverShown': 0, 'avgReadSeconds': None}

    @pytest.mark.parametrize('range_key,start', [
        ('7d', '2026-08-16'), ('30d', '2026-07-24'), ('all', '1900-01-01'),
    ])
    def test_by_model_honours_range_like_by_provider(self, range_key, start):
        fake = _ai_fake()
        _json('/api/ai?range=' + range_key, fake, profile_id=42)
        (model_sql, model_params), = fake.queries_with('GROUP BY ModelName, Provider')
        (prov_sql, prov_params), = fake.queries_with('GROUP BY Provider\n')
        assert model_params == prov_params == (42, start)
        assert 'CreatedAt >= ?' in model_sql
        assert 'ORDER BY COUNT(*) DESC' in model_sql

    def test_monthly_is_lifetime_ascending_and_scoped(self):
        fake = _ai_fake()
        _json('/api/ai?range=7d', fake, profile_id=42)
        (query, params), = fake.queries_with('as Month')
        assert 'CreatedAt >=' not in query, 'monthly must ignore range'
        assert params == (42,)
        assert 'ProfileID = ?' in query
        assert re.search(r'ORDER BY CONVERT\(varchar\(7\), CreatedAt, 23\)\s*$', query.strip())

    def test_costs_are_the_stored_per_call_costs(self):
        fake = _ai_fake()
        _json('/api/ai', fake)
        for needle in ('GROUP BY ModelName, Provider', 'as Month'):
            (query, _), = fake.queries_with(needle)
            assert 'SUM(Cost)' in query
        src = _function_source(a.ai_data)
        assert '_estimate_ai_cost' not in src and 'cost_per_1k' not in src

    def test_question_figures_are_lifetime_and_scoped(self):
        fake = _ai_fake()
        _json('/api/ai?range=7d', fake, profile_id=42)
        (totals_sql, totals_params), = fake.queries_with('as FactsCovered')
        assert "q.Status = 'SUCCESS'" in totals_sql
        assert 'f.CreatedBy = ?' in totals_sql and 'ql.ProfileID = ?' in totals_sql
        assert 'COUNT(DISTINCT q.FactID) as FactsCovered' in totals_sql
        assert 'GeneratedAt' not in totals_sql, 'question figures are lifetime'
        assert totals_params == (42, 42)
        (logs_sql, logs_params), = fake.queries_with('as AvgReadSeconds')
        assert 'FROM QuestionLogs' in logs_sql and 'ProfileID = ?' in logs_sql
        assert 'QuestionReadingDurationSec > 0' in logs_sql
        assert 'QuestionShownAt' not in logs_sql
        assert logs_params == (42,)

    def test_by_operation_carries_response_time_and_successes(self):
        rows = [
            {'OperationType': 'QUESTION_GENERATION', 'CallCount': 683, 'TotalCost': 0.09,
             'TotalTokens': 900000, 'AvgLatency': 1801.5, 'Successes': 683},
            {'OperationType': 'EXPLANATION', 'CallCount': 75, 'TotalCost': 0.03,
             'TotalTokens': 60000, 'AvgLatency': None, 'Successes': 74},
        ]
        fake = FakeDB(routes=[('GROUP BY OperationType', rows)])
        payload = _json('/api/ai?range=all', fake, profile_id=42)
        assert payload['byOperation'] == [
            {'operation': 'QUESTION_GENERATION', 'calls': 683, 'cost': 0.09, 'tokens': 900000,
             'avgLatencyMs': 1801.5, 'successes': 683},
            {'operation': 'EXPLANATION', 'calls': 75, 'cost': 0.03, 'tokens': 60000,
             'avgLatencyMs': None, 'successes': 74},
        ]
        (sql, params), = fake.queries_with('GROUP BY OperationType')
        assert "SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as Successes" in sql
        assert 'AVG(CAST(LatencyMs AS FLOAT)) as AvgLatency' in sql
        assert params[0] == 42

    def test_existing_keys_survive(self):
        payload = _json('/api/ai', _ai_fake())
        for key in ('range', 'kpis', 'costOverTime', 'byOperation', 'byCategory',
                    'latency', 'byProvider', 'recent'):
            assert key in payload


# --------------------------------------------------------------------------
# /api/explore/timing: readingSpread and per-category medianSeconds
# --------------------------------------------------------------------------

def _timing_fake(spread=None, category_avg=None, category_values=None):
    return FakeDB(routes=[
        ('GROUP BY c.CategoryName, rl.FactReadingTime', category_values or []),
        ('GROUP BY rl.FactReadingTime', spread or []),
        ('as AvgSeconds,\n            COUNT(*) as Samples', category_avg or []),
    ])


EXPECTED_BIN_EDGES = [(0, 2), (2, 4), (4, 6), (6, 8), (8, 10), (10, 15), (15, 20),
                      (20, 30), (30, 60), (60, None)]


class TestReadingSpread:
    def test_shape_and_fixed_bin_edges(self):
        spread = _json('/api/explore/timing', _timing_fake())['readingSpread']
        assert set(spread) == {'bins', 'median', 'samples'}
        assert [(b['from'], b['to']) for b in spread['bins']] == EXPECTED_BIN_EDGES
        for b in spread['bins']:
            assert set(b) == {'from', 'to', 'count'}

    def test_empty_history_is_zero_filled_with_a_null_median(self):
        spread = _json('/api/explore/timing', _timing_fake())['readingSpread']
        assert all(b['count'] == 0 for b in spread['bins'])
        assert spread['median'] is None and spread['samples'] == 0

    def test_values_land_in_half_open_bins(self):
        rows = [{'Seconds': 1, 'N': 3}, {'Seconds': 2, 'N': 1}, {'Seconds': 9, 'N': 2},
                {'Seconds': 10, 'N': 1}, {'Seconds': 59, 'N': 1}, {'Seconds': 60, 'N': 1},
                {'Seconds': 900, 'N': 4}]
        spread = _json('/api/explore/timing', _timing_fake(spread=rows))['readingSpread']
        counts = {(b['from'], b['to']): b['count'] for b in spread['bins']}
        assert counts[(0, 2)] == 3          # 1s x3
        assert counts[(2, 4)] == 1          # exactly 2s goes up a bin
        assert counts[(8, 10)] == 2
        assert counts[(10, 15)] == 1
        assert counts[(30, 60)] == 1
        assert counts[(60, None)] == 5      # 60s and the long tail
        assert spread['samples'] == 13 == sum(counts.values())

    @pytest.mark.parametrize('rows,median', [
        ([{'Seconds': 3, 'N': 1}, {'Seconds': 5, 'N': 1}, {'Seconds': 40, 'N': 1}], 5.0),
        ([{'Seconds': 3, 'N': 2}, {'Seconds': 6, 'N': 2}], 4.5),
        ([{'Seconds': 4, 'N': 5}, {'Seconds': 100, 'N': 1}], 4.0),
    ])
    def test_median_is_weighted_by_frequency(self, rows, median):
        spread = _json('/api/explore/timing', _timing_fake(spread=rows))['readingSpread']
        assert spread['median'] == median
        assert isinstance(spread['median'], float)

    def test_query_is_lifetime_positive_untimed_out_and_scoped(self):
        fake = _timing_fake()
        _json('/api/explore/timing', fake, profile_id=11)
        (query, params), = [(q, p) for q, p in fake.queries_with('GROUP BY rl.FactReadingTime')
                            if 'CategoryName' not in q]
        assert 'rl.FactReadingTime > 0' in query
        assert 'COALESCE(rl.TimedOut, 0) = 0' in query
        assert 'JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID' in query
        assert 'rs.ProfileID = ?' in query and params == (11,)
        assert 'ReviewDate' not in query, 'the spread is lifetime, not windowed'

    def test_helper_directly(self):
        spread = a.reading_spread([{'Seconds': 7, 'N': 2}, {'Seconds': None, 'N': 9},
                                   {'Seconds': 12, 'N': 0}])
        assert spread['samples'] == 2 and spread['median'] == 7.0
        assert a.median_of_counts([]) is None


class TestCategoryMedianSeconds:
    AVG_ROWS = [{'CategoryID': 3, 'CategoryName': 'History', 'AvgSeconds': 6.0, 'Samples': 4},
                {'CategoryID': 8, 'CategoryName': 'Science', 'AvgSeconds': 3.0, 'Samples': 1}]
    VALUE_ROWS = [{'CategoryName': 'History', 'Seconds': 2, 'N': 1},
                  {'CategoryName': 'History', 'Seconds': 4, 'N': 2},
                  {'CategoryName': 'History', 'Seconds': 14, 'N': 1},
                  {'CategoryName': 'Science', 'Seconds': 3, 'N': 1}]

    def test_each_row_gains_its_median(self):
        rows = _json('/api/explore/timing', _timing_fake(
            category_avg=self.AVG_ROWS, category_values=self.VALUE_ROWS))['reviewTimeByCategory']
        assert rows == [
            {'id': 3, 'category': 'History', 'avgSeconds': 6.0, 'samples': 4,
             'medianSeconds': 4.0},
            {'id': 8, 'category': 'Science', 'avgSeconds': 3.0, 'samples': 1,
             'medianSeconds': 3.0},
        ]

    def test_median_uses_exactly_the_rows_the_average_uses(self):
        fake = _timing_fake()
        _json('/api/explore/timing', fake, profile_id=12)
        (avg_sql, avg_params), = [(q, p) for q, p in fake.queries_with('as AvgSeconds')
                                  if 'c.CategoryName' in q]
        (med_sql, med_params), = fake.queries_with('GROUP BY c.CategoryName, rl.FactReadingTime')

        def from_where(sql):
            return sql[sql.index('FROM FactLogs'):sql.index('GROUP BY')]

        assert from_where(avg_sql) == from_where(med_sql)
        for predicate in ('rl.FactReadingTime > 0', 'COALESCE(rl.TimedOut, 0) = 0',
                          'c.IsActive = 1', 'rs.ProfileID = ?'):
            assert predicate in med_sql
        assert avg_params == med_params == (12,)

    def test_existing_timing_keys_survive(self):
        payload = _json('/api/explore/timing', _timing_fake())
        for key in ('reviewTimeByCategory', 'readingTimes', 'actions', 'questions',
                    'readingSpread'):
            assert key in payload
