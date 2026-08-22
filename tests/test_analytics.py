"""
Unit tests for analytics_factdari.py module.
Tests Flask routes, data formatting, and query logic.
"""
from unittest.mock import patch, MagicMock
import os
import sys
import json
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
            assert '/' in rules
            assert '/api/chart-data' in rules


class TestIndexRoute:
    """Tests for the index route."""

    def test_index_returns_html(self):
        """Test index route returns HTML."""
        with patch('pyodbc.connect'):
            from analytics_factdari import app
            client = app.test_client()
            response = client.get('/')
            assert response.status_code == 200
            assert response.content_type.startswith('text/html')


class TestChartDataRoute:
    """Tests for the chart data API route."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_chart_data_returns_json(self, mock_profile, mock_streak, mock_fetch):
        """Test chart data route returns JSON."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 5, 'longest_streak': 10}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')

        assert response.status_code == 200
        assert response.content_type == 'application/json'

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_chart_data_structure(self, mock_profile, mock_streak, mock_fetch):
        """Test chart data contains expected keys."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 5, 'longest_streak': 10}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        # Check for key data sections
        expected_keys = [
            'category_distribution',
            'reviews_per_day',
            'most_reviewed_facts',
            'least_reviewed_facts',
            'review_streak',
        ]
        for key in expected_keys:
            assert key in data, f"Missing key: {key}"

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_chart_data_all_param(self, mock_profile, mock_streak, mock_fetch):
        """Test chart data with all=true parameter."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 5}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data?all=true')

        assert response.status_code == 200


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


class TestDataFormatting:
    """Tests for data formatting functions."""

    def test_format_pie_chart(self):
        """Test pie chart data formatting."""
        from analytics_factdari import format_pie_chart

        data = [
            {'CategoryName': 'Science', 'FactCount': 10},
            {'CategoryName': 'History', 'FactCount': 5},
        ]
        result = format_pie_chart(data, 'CategoryName', 'FactCount')

        assert 'labels' in result
        assert 'data' in result
        assert result['labels'] == ['Science', 'History']
        assert result['data'] == [10, 5]

    def test_format_pie_chart_empty(self):
        """Test pie chart with empty data."""
        from analytics_factdari import format_pie_chart

        result = format_pie_chart([], 'label', 'value')

        assert result['labels'] == []
        assert result['data'] == []

    def test_format_line_chart(self):
        """Test line chart data formatting."""
        from analytics_factdari import format_line_chart

        # format_line_chart expects data with Date, FactsReviewed, TotalReviews keys
        data = [
            {'Date': '2024-01-01', 'FactsReviewed': 5, 'TotalReviews': 8},
            {'Date': '2024-01-02', 'FactsReviewed': 10, 'TotalReviews': 15},
        ]
        result = format_line_chart(data)

        assert 'labels' in result
        assert 'datasets' in result
        assert len(result['datasets']) == 2  # Unique Facts Reviewed + Total Reviews
        assert result['datasets'][0]['label'] == 'Unique Facts Reviewed'
        assert result['datasets'][0]['data'] == [5, 10]
        assert result['datasets'][1]['label'] == 'Total Reviews'
        assert result['datasets'][1]['data'] == [8, 15]

    def test_format_bar_chart(self):
        """Test bar chart data formatting."""
        from analytics_factdari import format_bar_chart

        data = [
            {'Hour': 9, 'Count': 20},
            {'Hour': 10, 'Count': 15},
        ]
        result = format_bar_chart(data, 'Hour', 'Count', 'Activity')

        assert 'labels' in result
        assert 'datasets' in result
        assert result['labels'] == [9, 10]

    def test_format_heatmap(self):
        """Test heatmap data formatting."""
        from analytics_factdari import format_heatmap

        data = [
            {'Hour': 9, 'DayOfWeek': 1, 'ReviewCount': 5},
            {'Hour': 10, 'DayOfWeek': 2, 'ReviewCount': 10},
        ]
        result = format_heatmap(data)

        assert 'data' in result
        assert isinstance(result['data'], list)
        # Should be 7x24 matrix
        assert len(result['data']) == 7
        assert len(result['data'][0]) == 24

    def test_format_table_data(self):
        """Test table data passthrough."""
        from analytics_factdari import format_table_data

        data = [{'col1': 'val1'}, {'col1': 'val2'}]
        result = format_table_data(data)

        assert result == data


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


class TestAIUsageData:
    """Tests for AI usage analytics."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_ai_usage_in_response(self, mock_profile, mock_streak, mock_fetch):
        """Test AI usage data is included in chart data."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        ai_keys = [
            'ai_usage_summary',
            'ai_cost_timeline',
            'ai_token_distribution',
            'ai_usage_by_category',
            'ai_latency_distribution',
            'ai_most_explained_facts',
            'ai_recent_usage',
        ]
        for key in ai_keys:
            assert key in data, f"Missing AI key: {key}"


class TestGamificationData:
    """Tests for gamification analytics."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_gamification_in_response(self, mock_profile, mock_streak, mock_fetch):
        """Test gamification data is included in chart data."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        gamification_keys = [
            'gamification',
            'achievements_summary',
            'recent_achievements',
            'achievements',
        ]
        for key in gamification_keys:
            assert key in data, f"Missing gamification key: {key}"


class TestSessionAnalytics:
    """Tests for session analytics data."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_session_data_in_response(self, mock_profile, mock_streak, mock_fetch):
        """Test session data is included in chart data."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        session_keys = [
            'session_duration_stats',
            'avg_facts_per_session',
            'session_duration_distribution',
            'session_efficiency',
        ]
        for key in session_keys:
            assert key in data, f"Missing session key: {key}"


class TestProgressAnalytics:
    """Tests for progress analytics."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_progress_data_in_response(self, mock_profile, mock_streak, mock_fetch):
        """Test progress data is included in chart data."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        progress_keys = [
            'monthly_progress',
            'category_completion_rate',
            'learning_velocity',
        ]
        for key in progress_keys:
            assert key in data, f"Missing progress key: {key}"


class TestQuestionAnalytics:
    """Tests for question analytics data."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_question_data_in_response(self, mock_profile, mock_streak, mock_fetch):
        """Test question analytics data is included in chart data."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')
        data = json.loads(response.data)

        question_keys = [
            'question_summary',
            'questions_generated_today',
            'questions_shown_today',
            'questions_by_category',
            'questions_generated_timeline',
            'questions_shown_timeline',
            'most_questioned_facts',
            'recent_question_activity',
        ]
        for key in question_keys:
            assert key in data, f"Missing question key: {key}"


class TestErrorHandling:
    """Tests for error handling in analytics."""

    @patch('analytics_factdari.fetch_query')
    @patch('analytics_factdari.calculate_review_streak')
    @patch('analytics_factdari.get_default_profile_id')
    def test_handles_db_error_gracefully(self, mock_profile, mock_streak, mock_fetch):
        """Test API handles database errors gracefully."""
        mock_profile.return_value = 1
        mock_streak.return_value = {'current_streak': 0}
        # Simulate DB returning empty results (not crashing)
        mock_fetch.return_value = []

        from analytics_factdari import app
        client = app.test_client()
        response = client.get('/api/chart-data')

        # Should not crash, should return 200
        assert response.status_code == 200


class TestAnalyticsHelpers:
    """Tests for analytics helper utilities."""

    def test_fill_date_rows_fills_missing_dates(self):
        from analytics_factdari import _fill_date_rows

        data = [
            {'Date': '2024-01-01', 'FactsReviewed': 1, 'TotalReviews': 1},
            {'Date': '2024-01-03', 'FactsReviewed': 2, 'TotalReviews': 2},
        ]
        filled = _fill_date_rows(data, start_date='2024-01-01', end_date='2024-01-03')

        assert len(filled) == 3
        assert filled[1][1] is None

    def test_format_line_chart_fills_gaps(self):
        from analytics_factdari import format_line_chart

        data = [{'Date': '2024-01-01', 'FactsReviewed': 2, 'TotalReviews': 3}]
        result = format_line_chart(data, start_date='2024-01-01', end_date='2024-01-03')

        assert result['labels'] == ['01-01-2024', '02-01-2024', '03-01-2024']
        assert result['datasets'][0]['data'] == [2, 0, 0]
        assert result['datasets'][1]['data'] == [3, 0, 0]

    def test_format_duration_line_chart_converts_minutes(self):
        from analytics_factdari import format_duration_line_chart

        data = [{'Date': '2024-01-01', 'AvgDuration': 120, 'TotalDuration': 600, 'SessionCount': 2}]
        result = format_duration_line_chart(data)

        assert result['datasets'][0]['data'] == [2.0]
        assert result['datasets'][1]['data'] == [10.0]
        assert result['datasets'][2]['data'] == [2]

    def test_format_timeout_chart_fills_missing_dates(self):
        from analytics_factdari import format_timeout_chart

        data = [{'Date': '2024-01-01', 'TimeoutCount': 2, 'TimeoutPercentage': 10.0}]
        result = format_timeout_chart(data, start_date='2024-01-01', end_date='2024-01-02')

        assert result['labels'] == ['01-01-2024', '02-01-2024']
        assert result['datasets'][0]['data'] == [2, 0]
        assert result['datasets'][1]['data'] == [10.0, 0.0]

    def test_format_ai_cost_by_operation_timeline(self):
        from analytics_factdari import format_ai_cost_by_operation_timeline

        data = [
            {'Date': '2024-01-01', 'OperationType': 'EXPLANATION', 'DailyCost': 0.1},
            {'Date': '2024-01-01', 'OperationType': 'QUESTION_GENERATION', 'DailyCost': 0.2},
        ]
        result = format_ai_cost_by_operation_timeline(data)

        labels = [ds['label'] for ds in result['datasets']]
        assert 'Explanations Cost ($)' in labels
        assert 'Questions Cost ($)' in labels

    def test_calculate_review_streak_old_review_returns_zero(self):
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
        """Spec 9.1: one definition across the app. The switch lives in
        today_data, not views/today.js.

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
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def today_data')
        end = src.index('\n@app.route', start + 10)
        block = src[start:end]
        known = block[block.index('KnownCount') - 200:block.index('KnownCount') + 500]
        assert 'IsActive = 1' in known, "Today's known count must exclude inactive categories"


def test_knowledge_series_is_scoped_like_the_category_query():
    """The chart's total sits beside the KPI that sums the category query.
    Different filters would put two contradicting numbers one panel apart.
    """
    import io, os, re
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
    start = src.index('def progress_data')
    end = src.index('\n@app.route', start + 10) if '\n@app.route' in src[start:] else len(src)
    block = re.sub(r'(?m)#.*$', '', src[start:end])
    known = block[block.index('as Known') - 600:block.index('as Known') + 350]
    assert 'IsEasy = 1' in known
    assert 'IsActive = 1' in known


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
        import io, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = io.open(os.path.join(root, 'analytics_factdari.py'), encoding='utf-8').read()
        start = src.index('def explore_facts')
        end = src.index('\ndef calculate_review_streak', start + 10)
        block = src[start:end]
        assert 'IS NULL THEN 1 ELSE 0 END' in block, (
            "never-viewed facts must sort last, not first"
        )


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
        the other two keys the frontend's KPI strip depends on."""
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
                return [{'CategoryName': 'History', 'AvgSeconds': 5.0, 'Samples': 3}]
            return []
        payload = self._payload(side_effect)
        assert payload['reviewTimeByCategory'] == [
            {'category': 'History', 'avgSeconds': 5.0, 'samples': 3}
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
        def side_effect(query, params=None):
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
        # 30-day window, one entry per day
        assert len(payload['questions']) >= 29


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
