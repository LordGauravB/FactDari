"""
Integration sanity checks for the analytics page's endpoints against the real
FactDari database (config.get_connection_string()). Read-only: every endpoint
here only SELECTs. Skipped when the database cannot be reached.

These do not pin today's numbers (the data keeps growing); they check that
each payload agrees with itself, with the other endpoints and with a direct
count in SQL.
"""
import os
import sys
from collections import Counter
from datetime import date, timedelta

import pyodbc
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

pytestmark = pytest.mark.integration

# The view filter /api/today's totalReviews uses, and /api/history must too.
VIEW_FILTER = """
    FROM FactLogs rl
    JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
    WHERE (rl.Action IS NULL OR rl.Action = 'view')
      AND COALESCE(rl.TimedOut, 0) = 0
      AND rs.ProfileID = ?
"""


@pytest.fixture(scope='module')
def api():
    import analytics_factdari as a
    try:
        with pyodbc.connect(a.CONN_STR, timeout=5) as conn:
            conn.cursor().execute('SELECT dbo.LondonNow()').fetchone()
    except pyodbc.Error as exc:
        pytest.skip(f'FactDari database not reachable: {exc}')
    a.app.config['TESTING'] = True
    return a


@pytest.fixture(scope='module')
def profile_id(api):
    return api.get_default_profile_id()


def _get(api, url):
    api.limiter.enabled = False
    resp = api.app.test_client().get(url)
    assert resp.status_code == 200, resp.data[:500]
    return resp.get_json()


def _scalar(api, query, params=None):
    rows = api.fetch_query(query, params)
    return list(rows[0].values())[0] if rows else None


def _d(text):
    return date.fromisoformat(text)


class TestHistoryLive:
    def test_views_total_matches_today_and_sql(self, api, profile_id):
        history = _get(api, '/api/history')
        today = _get(api, '/api/today')
        views = sum(d['views'] for d in history['days'])
        assert views == today['kpis']['totalReviews']
        assert views == _scalar(api, 'SELECT COUNT(*) ' + VIEW_FILTER, (profile_id,))

    def test_deleted_fact_views_are_in_the_total(self, api, profile_id):
        history = _get(api, '/api/history')
        live = _scalar(api, 'SELECT COUNT(*) ' + VIEW_FILTER + ' AND rl.FactID IS NOT NULL',
                       (profile_id,))
        ghosts = _scalar(api, 'SELECT COUNT(*) ' + VIEW_FILTER + ' AND rl.FactID IS NULL',
                         (profile_id,))
        assert sum(d['views'] for d in history['days']) == live + ghosts

    def test_days_are_distinct_ascending_and_bounded(self, api, profile_id):
        history = _get(api, '/api/history')
        dates = [d['date'] for d in history['days']]
        assert dates == sorted(set(dates))
        assert len(dates) == _scalar(
            api, 'SELECT COUNT(DISTINCT CONVERT(date, rl.ReviewDate)) ' + VIEW_FILTER,
            (profile_id,))
        if dates:
            assert history['firstDay'] == dates[0]
            assert history['lastDay'] == dates[-1]
            assert history['streak']['lastReview'] == dates[-1]
        assert all(d['views'] > 0 and d['sessions'] > 0 and d['seconds'] >= 0
                   for d in history['days'])

    def test_today_is_the_sql_london_date(self, api):
        history = _get(api, '/api/history')
        assert history['today'] == api.london_today('integration').isoformat()
        assert history['asOf'][:10] == history['today']

    def test_longest_run_dates_are_a_real_run_of_that_length(self, api):
        history = _get(api, '/api/history')
        streak = history['streak']
        if not history['days']:
            assert streak['longestStart'] is None
            return
        start, end = _d(streak['longestStart']), _d(streak['longestEnd'])
        assert (end - start).days + 1 == streak['longest']
        active = {d['date'] for d in history['days']}
        run = [(start + timedelta(days=i)).isoformat() for i in range(streak['longest'])]
        assert all(day in active for day in run)
        # Maximal: neither neighbour is an active day.
        assert (start - timedelta(days=1)).isoformat() not in active
        assert (end + timedelta(days=1)).isoformat() not in active

    def test_streak_agrees_with_progress_and_today(self, api):
        history = _get(api, '/api/history')['streak']
        progress = _get(api, '/api/progress')['streak']
        today = _get(api, '/api/today')['kpis']
        assert history['current'] == progress['current'] == today['streak']
        assert history['longest'] == progress['longest'] == today['longestStreak']


class TestCollectionLive:
    def test_one_row_per_fact_in_scope(self, api, profile_id):
        collection = _get(api, '/api/collection')
        expected = _scalar(api, """
            SELECT COUNT(*) FROM Facts f
            JOIN Categories c ON c.CategoryID = f.CategoryID
            WHERE f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
        """, (profile_id, profile_id))
        assert len(collection['facts']) == expected
        assert len({f['id'] for f in collection['facts']}) == expected
        assert collection['asOf'] is not None

    def test_known_matches_the_sql_count_and_today(self, api, profile_id):
        collection = _get(api, '/api/collection')
        known = sum(1 for f in collection['facts'] if f['state'] == 'known')
        assert known == _scalar(api, """
            SELECT COUNT(*) FROM ProfileFacts pf
            JOIN Facts f ON f.FactID = pf.FactID
            JOIN Categories c ON c.CategoryID = f.CategoryID
            WHERE pf.ProfileID = ? AND pf.IsEasy = 1
              AND f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
        """, (profile_id, profile_id, profile_id))
        assert known == _get(api, '/api/today')['kpis']['known']

    def test_per_category_counts_match_progress(self, api):
        collection = _get(api, '/api/collection')
        progress = _get(api, '/api/progress')
        facts = Counter(f['categoryId'] for f in collection['facts'])
        seen = Counter(f['categoryId'] for f in collection['facts'] if f['reviews'] > 0)
        assert progress['categories'], 'no categories to compare'
        for cat in progress['categories']:
            assert cat['seen'] + cat['neverSeen'] == cat['facts']
            assert facts[cat['id']] == cat['facts'], cat['category']
            assert seen[cat['id']] == cat['seen'], cat['category']

    def test_rows_are_well_formed_and_ordered(self, api):
        collection = _get(api, '/api/collection')
        category_ids = [c['id'] for c in collection['categories']]
        assert category_ids == sorted(category_ids)
        rank = {'known': 0, 'seen': 1, 'unseen': 2}
        facts = collection['facts']
        assert facts == sorted(facts, key=lambda f: (f['categoryId'], rank[f['state']],
                                                     -f['reviews'], f['id']))
        for f in facts:
            assert f['categoryId'] in category_ids
            assert f['text'] is None or len(f['text']) <= 140
            assert (f['state'] == 'unseen') == (f['state'] != 'known' and f['reviews'] == 0)
            assert f['lastSeen'] is None or len(f['lastSeen']) == 19


class TestProgressTracksLive:
    def test_tracks_are_consistent_with_the_catalogue(self, api):
        achievements = _get(api, '/api/progress')['achievements']
        tracks = achievements['tracks']
        names = [t['track'] for t in tracks]
        known_order = [n for n in api.TRACK_ORDER if n in names]
        assert names[:len(known_order)] == known_order
        by_category = {}
        for a in achievements['all']:
            by_category.setdefault(a['category'], []).append(a)
        assert set(names) == set(by_category)
        for t in tracks:
            tiers = by_category[t['track']]
            assert t['total'] == len(tiers)
            assert t['unlocked'] == sum(1 for a in tiers if a['unlocked'])
            locked = sorted((a for a in tiers if not a['unlocked']),
                            key=lambda a: a['threshold'])
            if locked:
                assert t['next'] == locked[0]['threshold']
                assert t['nextName'] == locked[0]['name']
            else:
                assert t['next'] is None and t['nextName'] is None
        assert sum(t['unlocked'] for t in tracks) == achievements['unlocked']

    def test_current_counts_match_gamification_sources(self, api, profile_id):
        tracks = {t['track']: t['current'] for t in _get(api, '/api/progress')['achievements']['tracks']}
        gp = api.fetch_query("""
            SELECT TotalReviews, TotalEdits, TotalDeletes, TotalAdds, CurrentStreak, LastCheckinDate
            FROM GamificationProfile WHERE ProfileID = ?
        """, (profile_id,))[0]
        assert tracks.get('reviews') == gp['TotalReviews']
        assert tracks.get('edits') == gp['TotalEdits']
        assert tracks.get('deletes') == gp['TotalDeletes']
        assert tracks.get('adds') == gp['TotalAdds']
        assert tracks.get('known') == _scalar(
            api, 'SELECT COUNT(*) FROM ProfileFacts WHERE ProfileID = ? AND IsEasy = 1',
            (profile_id,))
        assert tracks.get('favorites') == _scalar(
            api, 'SELECT COUNT(*) FROM ProfileFacts WHERE ProfileID = ? AND IsFavorite = 1',
            (profile_id,))
        last = api.as_date(gp['LastCheckinDate'])
        yesterday = api.london_today('integration') - timedelta(days=1)
        expected_streak = gp['CurrentStreak'] if last is not None and last >= yesterday else 0
        assert tracks.get('streak') == expected_streak


class TestSessionsAndAILive:
    def test_sessions_summary_covers_all_sessions(self, api, profile_id):
        summary = _get(api, '/api/explore/sessions')['summary']
        row = api.fetch_query("""
            SELECT COUNT(*) AS N, SUM(DurationSeconds) AS Total, MAX(DurationSeconds) AS Longest
            FROM ReviewSessions WHERE DurationSeconds IS NOT NULL AND ProfileID = ?
        """, (profile_id,))[0]
        assert summary['count'] == row['N']
        if row['N']:
            assert summary['totalSeconds'] == row['Total']
            assert summary['longestSeconds'] == row['Longest']

    def test_ai_by_model_and_monthly_reconcile(self, api, profile_id):
        ai = _get(api, '/api/ai?range=all')
        assert sum(m['calls'] for m in ai['byModel']) == ai['kpis']['calls']
        assert abs(sum(m['cost'] for m in ai['byModel']) - ai['kpis']['totalCost']) < 1e-6
        lifetime = _scalar(api, 'SELECT COUNT(*) FROM AIUsageLogs WHERE ProfileID = ?',
                           (profile_id,))
        assert sum(m['calls'] for m in ai['monthly']) == lifetime
        months = [m['month'] for m in ai['monthly']]
        assert months == sorted(set(months))
        assert ai['currency'] == 'USD'

    def test_ai_question_figures(self, api, profile_id):
        q = _get(api, '/api/ai?range=7d')['questions']
        assert q['generated'] == _scalar(api, """
            SELECT COUNT(*) FROM Questions q JOIN Facts f ON f.FactID = q.FactID
            WHERE f.CreatedBy = ? AND q.Status = 'SUCCESS'
        """, (profile_id,))
        assert q['shown'] == _scalar(
            api, 'SELECT COUNT(*) FROM QuestionLogs WHERE ProfileID = ?', (profile_id,))
        assert 0 <= q['neverShown'] <= q['generated']
        assert q['factsCovered'] <= q['generated']


class TestTimingSpreadLive:
    SPREAD_FILTER = """
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE rl.FactReadingTime > 0
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
    """

    def test_spread_counts_and_median_match_sql(self, api, profile_id):
        spread = _get(api, '/api/explore/timing')['readingSpread']
        total = _scalar(api, 'SELECT COUNT(*) ' + self.SPREAD_FILTER, (profile_id,))
        assert spread['samples'] == total == sum(b['count'] for b in spread['bins'])
        for b in spread['bins']:
            upper = '' if b['to'] is None else ' AND rl.FactReadingTime < %d' % b['to']
            expected = _scalar(api, 'SELECT COUNT(*) ' + self.SPREAD_FILTER +
                               ' AND rl.FactReadingTime >= %d' % b['from'] + upper,
                               (profile_id,))
            assert b['count'] == expected, b
        if total:
            sql_median = _scalar(api, """
                SELECT TOP 1 PERCENTILE_CONT(0.5) WITHIN GROUP
                       (ORDER BY CAST(rl.FactReadingTime AS FLOAT)) OVER ()
            """ + self.SPREAD_FILTER, (profile_id,))
            assert abs(spread['median'] - float(sql_median)) < 1e-9

    def test_category_medians_match_sql(self, api, profile_id):
        rows = _get(api, '/api/explore/timing')['reviewTimeByCategory']
        medians = {r['CategoryName']: float(r['Median']) for r in api.fetch_query("""
            SELECT DISTINCT c.CategoryName,
                   PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY CAST(rl.FactReadingTime AS FLOAT))
                       OVER (PARTITION BY c.CategoryName) AS Median
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            JOIN Facts f ON f.FactID = rl.FactID
            JOIN Categories c ON c.CategoryID = f.CategoryID
            WHERE rl.FactReadingTime > 0 AND COALESCE(rl.TimedOut, 0) = 0
              AND c.IsActive = 1 AND rs.ProfileID = ?
        """, (profile_id,))}
        assert rows
        for r in rows:
            assert abs(r['medianSeconds'] - medians[r['category']]) < 1e-9, r['category']
