from flask import Flask, render_template, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import pyodbc
from datetime import datetime, timedelta, date
import os
import config  # Import the config module

# Set up logging
logger = config.setup_logging('factdari.analytics')


class NaiveDatetimeJSONProvider(DefaultJSONProvider):
    """Emit datetimes as naive ISO strings (no timezone suffix).

    DB values are already Europe/London wall clock via dbo.LondonNow(). Flask's default
    http_date() formatter would tag them as GMT, causing the browser to apply a second
    offset and display BST times an hour off.
    """

    def default(self, o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        return super().default(o)


app = Flask(__name__)
app.json = NaiveDatetimeJSONProvider(app)

# Secret key for CSRF protection (use environment variable in production)
app.config['SECRET_KEY'] = config.ANALYTICS_SECRET_KEY

def _asset_version(filename):
    """Return a cache-busting stamp from a static file's mtime.

    base.css and components.css hard-depend on the custom properties in
    tokens.css: if a browser serves a stale page that predates the tokens
    link, every var() resolves to nothing and the dashboard renders
    unstyled. Stamping the URLs makes a changed asset a different URL, so
    that cannot happen silently.
    """
    try:
        path = os.path.join(app.static_folder, filename)
        return str(int(os.path.getmtime(path)))
    except OSError:
        return '0'


@app.context_processor
def _inject_asset_version():
    return {'asset_version': _asset_version}


@app.after_request
def _no_store_html(response):
    """Never let the browser reuse a stale page shell."""
    if response.mimetype == 'text/html':
        response.headers['Cache-Control'] = 'no-store, must-revalidate'
    return response


# CSRF Protection
csrf = CSRFProtect(app)

# Rate limiting configuration
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=[f"{config.ANALYTICS_CONFIG['rate_limit_per_minute']}/minute"],
    storage_uri="memory://"
)

# Get database connection string from config
CONN_STR = config.get_connection_string()

TOP_N_DEFAULT = int(config.ANALYTICS_CONFIG.get('top_n_default', 10) or 10)
TOP_N_SESSIONS = int(config.ANALYTICS_CONFIG.get('top_n_sessions', 100) or 100)
TOP_N_REVIEWS = int(config.ANALYTICS_CONFIG.get('top_n_reviews', 50) or 50)
TOP_N_REVIEWS_EXPANDED = int(config.ANALYTICS_CONFIG.get('top_n_reviews_expanded', 500) or 500)
TOP_N_HOURS = int(config.ANALYTICS_CONFIG.get('top_n_hours', 5) or 5)
MONTHLY_PROGRESS_MONTHS = int(config.ANALYTICS_CONFIG.get('monthly_progress_months', 6) or 6)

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
ORDER BY EventAt DESC, EventType, Title
"""

def _format_latency_seconds(ms_value: int) -> str:
    seconds = ms_value / 1000.0
    return f"{seconds:g}"

def _build_latency_case_expr(edges_ms) -> str:
    edges = sorted({int(x) for x in (edges_ms or []) if x is not None})
    if not edges:
        edges = [500, 1000, 2000, 5000]
    parts = []
    prev = None
    for edge in edges:
        if prev is None:
            label = f"< {_format_latency_seconds(edge)}s"
        else:
            label = f"{_format_latency_seconds(prev)}-{_format_latency_seconds(edge)}s"
        parts.append(f"WHEN LatencyMs < {edge} THEN '{label}'")
        prev = edge
    else_label = f"> {_format_latency_seconds(edges[-1])}s"
    case_expr = "CASE\n                " + "\n                ".join(parts) + f"\n                ELSE '{else_label}'\n            END"
    return case_expr


def _to_uk_date_label(val):
    """Normalise a date-ish value (date, datetime, or 'YYYY-MM-DD' string) to 'DD-MM-YYYY'.

    Used wherever a chart label is built from a SQL-returned date value so that axes
    display UK-format dates consistently with the rest of the dashboard.
    """
    if val is None or val == '':
        return ''
    if hasattr(val, 'strftime'):
        return val.strftime('%d-%m-%Y')
    try:
        return datetime.strptime(str(val), '%Y-%m-%d').strftime('%d-%m-%Y')
    except (ValueError, TypeError):
        return str(val)


LATENCY_CASE_EXPR = _build_latency_case_expr(
    config.ANALYTICS_CONFIG.get('latency_bucket_edges_ms', [500, 1000, 2000, 5000])
)

def fetch_query(query, params=None):
    """Execute a SELECT query and return the results"""
    with pyodbc.connect(CONN_STR) as conn:
        with conn.cursor() as cursor:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            columns = [column[0] for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

def get_default_profile_id():
    """Fetch the first profile id, defaulting to 1 if not found.

    Note: In a multi-user system, this should use session-based authentication
    to determine the correct profile. The hardcoded default of 1 is a fallback
    for single-user deployments.
    """
    try:
        rows = fetch_query("SELECT TOP 1 ProfileID FROM GamificationProfile ORDER BY ProfileID")
        if rows:
            pid = rows[0].get('ProfileID') if isinstance(rows[0], dict) else rows[0][0]
            if pid is not None:
                return int(pid)
            logger.warning("ProfileID was None in GamificationProfile, using default 1")
            return 1
        logger.info("No profiles found in GamificationProfile, using default 1")
        return 1
    except pyodbc.Error as e:
        logger.error(f"Database error fetching profile ID: {e}")
        return 1
    except (ValueError, TypeError) as e:
        logger.error(f"Error parsing profile ID: {e}")
        return 1

@app.route('/')
def index():
    """Render the main analytics page"""
    return render_template(
        'analytics_factdari.html',
        # Not read by the current template; retained for Phase 6's AI cost
        # view, which needs a rate source for format.js's convertCurrency().
        analytics_web_config=config.ANALYTICS_WEB_CONFIG
    )

# No static resource route is needed; static assets (JS modules, CSS, the
# Lucide sprite, vendored Chart.js) are served from static/ and referenced
# with root-relative paths in the template - not CDN-only.

# No favicon route; allow browser default or static hosting if desired

@app.route('/api/chart-data')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def chart_data():
    """Get all chart data for FactDari analytics"""
    # Use config constants instead of hardcoded values
    recent_days = config.ANALYTICS_CONFIG['recent_days_window']
    history_days = config.ANALYTICS_CONFIG['history_days_window']
    # Anchor windows to SQL London date so the leftmost/rightmost bar lands on the
    # same day as FactLogs.ReviewDate (which is written via dbo.LondonNow()).
    try:
        today_rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = today_rows[0]['today'] if today_rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date for window anchors, falling back to local: {e}")
        today = datetime.now().date()
    # pyodbc/ODBC may return DATE columns as datetime, date, or string depending on driver.
    if isinstance(today, datetime):
        today = today.date()
    elif isinstance(today, str):
        try:
            today = datetime.strptime(today, '%Y-%m-%d').date()
        except ValueError:
            today = datetime.now().date()
    elif not isinstance(today, date):
        today = datetime.now().date()
    seven_days_ago = (today - timedelta(days=recent_days)).strftime('%Y-%m-%d')
    thirty_days_ago = (today - timedelta(days=history_days)).strftime('%Y-%m-%d')
    today_str = today.strftime('%Y-%m-%d')
    profile_id = get_default_profile_id()

    # Check if we need to return all facts (explicit whitelist validation)
    return_all = request.args.get('all', '') == 'true'
    
    data = {
        # Category distribution (active categories only)
        'categoryDistribution': fetch_query("""
            SELECT c.CategoryName, COUNT(f.FactID) as FactCount
            FROM Categories c
            LEFT JOIN Facts f 
              ON c.CategoryID = f.CategoryID
             AND f.CreatedBy = ?
            WHERE c.IsActive = 1
              AND c.CreatedBy = ?
            GROUP BY c.CategoryName
            ORDER BY COUNT(f.FactID) DESC
        """, (profile_id, profile_id)),

        # Count of active categories
        'activeCategoriesCount': fetch_query("""
            SELECT COUNT(*) as ActiveCount
            FROM Categories
            WHERE IsActive = 1 AND CreatedBy = ?
        """, (profile_id,)),
        
        # Facts viewed per day (last 30 days)
        'factsViewedPerDay': fetch_query("""
            SELECT 
                CONVERT(varchar, rl.ReviewDate, 23) as Date,
                COUNT(DISTINCT rl.FactID) as FactsReviewed,
                COUNT(*) as TotalReviews
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.ReviewDate >= ? AND (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rs.ProfileID = ?
            GROUP BY CONVERT(varchar, rl.ReviewDate, 23)
            ORDER BY CONVERT(varchar, rl.ReviewDate, 23)
        """, (thirty_days_ago, profile_id)),
        
        # Most reviewed facts (top 10 for display)
        'mostReviewedFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
              AND c.CreatedBy = ?
              AND COALESCE(pf.PersonalReviewCount, 0) > 0
            ORDER BY COALESCE(pf.PersonalReviewCount, 0) DESC
        """, (profile_id, profile_id, profile_id)),
        
        # Least reviewed facts (include 0 reviews; show zeros first, then oldest last viewed)
        'leastReviewedFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY 
                COALESCE(pf.PersonalReviewCount, 0) ASC,
                CASE WHEN pf.LastViewedByUser IS NULL THEN 0 ELSE 1 END ASC,
                pf.LastViewedByUser ASC
        """, (profile_id, profile_id, profile_id)),
        
        # Facts added over time
        'factsAddedOverTime': fetch_query(f"""
            SELECT Date, FactsAdded
            FROM (
                SELECT TOP {TOP_N_DEFAULT}
                    CONVERT(varchar, DateAdded, 23) as Date,
                    COUNT(FactID) as FactsAdded
                FROM Facts
                WHERE CreatedBy = ?
                GROUP BY CONVERT(varchar, DateAdded, 23)
                ORDER BY CONVERT(varchar, DateAdded, 23) DESC
            ) as RecentDates
            ORDER BY Date ASC
        """, (profile_id,)),

        # Facts known over time (by KnownSince of surviving ProfileFacts)
        'factsKnownOverTime': fetch_query(f"""
            SELECT Date, FactsLearned
            FROM (
                SELECT TOP {TOP_N_DEFAULT}
                    CONVERT(varchar, pf.KnownSince, 23) as Date,
                    COUNT(*) as FactsLearned
                FROM ProfileFacts pf
                INNER JOIN Facts f ON f.FactID = pf.FactID
                WHERE pf.ProfileID = ?
                  AND f.CreatedBy = ?
                  AND pf.KnownSince IS NOT NULL
                GROUP BY CONVERT(varchar, pf.KnownSince, 23)
                ORDER BY CONVERT(varchar, pf.KnownSince, 23) DESC
            ) as RecentDates
            ORDER BY Date ASC
        """, (profile_id, profile_id)),
        
        # Review frequency heatmap data (last 30 days, by hour)
        'reviewHeatmap': fetch_query("""
            SET DATEFIRST 7; -- Ensure Sunday=1 for consistent weekday mapping
            SELECT 
                DATEPART(hour, rl.ReviewDate) as Hour,
                DATEPART(weekday, rl.ReviewDate) as DayOfWeek,
                COUNT(*) as ReviewCount
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.ReviewDate >= ? AND (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rs.ProfileID = ?
            GROUP BY DATEPART(hour, rl.ReviewDate), DATEPART(weekday, rl.ReviewDate)
            ORDER BY DATEPART(weekday, rl.ReviewDate), DATEPART(hour, rl.ReviewDate)
        """, (thirty_days_ago, profile_id)),
        
        # Category distribution for favorite cards
        'favoriteCategoryDistribution': fetch_query("""
            SELECT c.CategoryName, COUNT(pf.FactID) as FavoriteCount
            FROM Categories c
            LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ? AND pf.IsFavorite = 1
            WHERE c.CreatedBy = ?
            GROUP BY c.CategoryName
            HAVING COUNT(pf.FactID) > 0
            ORDER BY COUNT(pf.FactID) DESC
        """, (profile_id, profile_id, profile_id)),
        
        # Category distribution for known/easy cards
        'knownCategoryDistribution': fetch_query("""
            SELECT c.CategoryName, COUNT(pf.FactID) as KnownCount
            FROM Categories c
            LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ? AND pf.IsEasy = 1
            WHERE c.CreatedBy = ?
            GROUP BY c.CategoryName
            HAVING COUNT(pf.FactID) > 0
            ORDER BY COUNT(pf.FactID) DESC
        """, (profile_id, profile_id, profile_id)),
        
        # All favorite facts
        'allFavoriteFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE COALESCE(pf.IsFavorite, 0) = 1
              AND f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY NEWID()
        """ if not return_all else """
            SELECT
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE COALESCE(pf.IsFavorite, 0) = 1
              AND f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY COALESCE(pf.PersonalReviewCount, 0) DESC
        """, (profile_id, profile_id, profile_id) if not return_all else (profile_id, profile_id, profile_id)),
        
        # All known facts
        'allKnownFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE COALESCE(pf.IsEasy, 0) = 1
              AND f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY NEWID()
        """ if not return_all else """
            SELECT
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE COALESCE(pf.IsEasy, 0) = 1
              AND f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY COALESCE(pf.PersonalReviewCount, 0) DESC
        """, (profile_id, profile_id, profile_id) if not return_all else (profile_id, profile_id, profile_id)),
        
        # Categories viewed today
        'categoriesViewedToday': fetch_query("""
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
        """, (profile_id, profile_id, profile_id)),
        
        # Review streak data
        'reviewStreak': calculate_review_streak(profile_id),
        
        # Category review distribution
        'categoryReviews': fetch_query("""
            SELECT 
                c.CategoryName,
                SUM(COALESCE(pf.PersonalReviewCount, 0)) as TotalReviews,
                AVG(COALESCE(pf.PersonalReviewCount, 0)) as AvgReviewsPerFact
            FROM Categories c
            LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            WHERE c.CreatedBy = ?
            GROUP BY c.CategoryName
            ORDER BY SUM(COALESCE(pf.PersonalReviewCount, 0)) DESC
        """, (profile_id, profile_id, profile_id)),
        
        # Count of favorite facts
        'favoritesCount': fetch_query("""
            SELECT COUNT(*) as FavoriteCount
            FROM ProfileFacts
            WHERE ProfileID = ? AND IsFavorite = 1
        """, (profile_id,)),
        
        # Count of known facts (marked as easy)
        'knownFactsCount': fetch_query("""
            SELECT COUNT(*) as KnownCount
            FROM ProfileFacts
            WHERE ProfileID = ? AND IsEasy = 1
        """, (profile_id,)),

        # Count of distinct facts viewed today
        'viewedTodayCount': fetch_query("""
            SELECT COUNT(DISTINCT rl.FactID) as ViewedTodayCount
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE CONVERT(date, rl.ReviewDate) = CONVERT(date, dbo.LondonNow())
              AND (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rs.ProfileID = ?
        """, (profile_id,)),

        # Duration-based analytics
        'sessionDurationStats': fetch_query("""
            SELECT 
                AVG(DurationSeconds) as AvgDuration,
                MIN(DurationSeconds) as MinDuration,
                MAX(DurationSeconds) as MaxDuration,
                SUM(DurationSeconds) as TotalDuration,
                COUNT(*) as SessionCount
            FROM ReviewSessions
            WHERE DurationSeconds IS NOT NULL AND DurationSeconds > 0
              AND ProfileID = ?
        """, (profile_id,)),
        
        # Additional session metrics
        'avgFactsPerSession': fetch_query("""
            SELECT 
                AVG(CAST(FactCount as FLOAT)) as AvgFactsPerSession
            FROM (
                SELECT 
                    s.SessionID,
                    COUNT(DISTINCT rl.FactID) as FactCount
                FROM ReviewSessions s
                LEFT JOIN FactLogs rl ON s.SessionID = rl.SessionID AND (rl.Action IS NULL OR rl.Action = 'view') AND COALESCE(rl.TimedOut, 0) = 0
                WHERE s.DurationSeconds IS NOT NULL AND s.DurationSeconds > 0
                  AND s.ProfileID = ?
                GROUP BY s.SessionID
            ) as SessionFacts
        """, (profile_id,)),
        
        'bestEfficiency': fetch_query("""
            SELECT TOP 1
                CASE 
                    WHEN s.DurationSeconds > 0 
                    THEN CAST(COUNT(DISTINCT rl.FactID) * 60.0 / s.DurationSeconds as DECIMAL(10,2))
                    ELSE 0 
                END as BestFactsPerMinute
            FROM ReviewSessions s
            LEFT JOIN FactLogs rl ON s.SessionID = rl.SessionID AND (rl.Action IS NULL OR rl.Action = 'view') AND COALESCE(rl.TimedOut, 0) = 0
            WHERE s.DurationSeconds IS NOT NULL AND s.DurationSeconds > 0
              AND s.ProfileID = ?
            GROUP BY s.SessionID, s.DurationSeconds
            ORDER BY BestFactsPerMinute DESC
        """, (profile_id,)),
        
        'sessionDurationDistribution': fetch_query("""
            SELECT 
                CASE 
                    WHEN DurationSeconds < 60 THEN '< 1 min'
                    WHEN DurationSeconds < 300 THEN '1-5 min'
                    WHEN DurationSeconds < 600 THEN '5-10 min'
                    WHEN DurationSeconds < 1800 THEN '10-30 min'
                    WHEN DurationSeconds < 3600 THEN '30-60 min'
                    ELSE '> 1 hour'
                END as DurationRange,
                COUNT(*) as SessionCount
            FROM ReviewSessions
            WHERE DurationSeconds IS NOT NULL AND DurationSeconds > 0
              AND ProfileID = ?
            GROUP BY 
                CASE 
                    WHEN DurationSeconds < 60 THEN '< 1 min'
                    WHEN DurationSeconds < 300 THEN '1-5 min'
                    WHEN DurationSeconds < 600 THEN '5-10 min'
                    WHEN DurationSeconds < 1800 THEN '10-30 min'
                    WHEN DurationSeconds < 3600 THEN '30-60 min'
                    ELSE '> 1 hour'
                END
            ORDER BY 
                MIN(DurationSeconds)
        """, (profile_id,)),
        
        'avgReviewTimePerFact': fetch_query("""
            SELECT
                AVG(FactReadingTime) as AvgTimePerReview,
                MIN(FactReadingTime) as MinTimePerReview,
                MAX(FactReadingTime) as MaxTimePerReview,
                COUNT(*) as TotalReviews
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.FactReadingTime IS NOT NULL AND rl.FactReadingTime > 0
              AND (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rs.ProfileID = ?
        """, (profile_id,)),
        
        'categoryReviewTime': fetch_query("""
            SELECT
                c.CategoryName,
                AVG(rl.FactReadingTime) as AvgReviewTime,
                SUM(rl.FactReadingTime) as TotalReviewTime,
                COUNT(rl.FactLogID) as ReviewCount
            FROM Categories c
            JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
            JOIN FactLogs rl ON f.FactID = rl.FactID
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.FactReadingTime IS NOT NULL AND rl.FactReadingTime > 0
              AND (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rs.ProfileID = ?
              AND c.CreatedBy = ?
            GROUP BY c.CategoryName
            ORDER BY AVG(rl.FactReadingTime) DESC
        """, (profile_id, profile_id, profile_id)),
        
        'dailySessionDuration': fetch_query("""
            SELECT 
                CONVERT(varchar, StartTime, 23) as Date,
                AVG(DurationSeconds) as AvgDuration,
                SUM(DurationSeconds) as TotalDuration,
                COUNT(*) as SessionCount
            FROM ReviewSessions
            WHERE DurationSeconds IS NOT NULL AND DurationSeconds > 0
                AND StartTime >= ?
                AND ProfileID = ?
            GROUP BY CONVERT(varchar, StartTime, 23)
            ORDER BY CONVERT(varchar, StartTime, 23)
        """, (thirty_days_ago, profile_id)),
        
        'sessionEfficiency': fetch_query(f"""
            SELECT TOP {TOP_N_SESSIONS}
                s.SessionID,
                s.StartTime,
                s.DurationSeconds,
                COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed,
                COUNT(rl.FactLogID) as TotalReviews,
                CASE 
                    WHEN s.DurationSeconds > 0 
                    THEN CAST(COUNT(DISTINCT rl.FactID) * 60.0 / s.DurationSeconds as DECIMAL(10,2))
                    ELSE 0 
                END as FactsPerMinute,
                CASE 
                    WHEN s.DurationSeconds > 0 
                    THEN CAST(COUNT(rl.FactLogID) * 60.0 / s.DurationSeconds as DECIMAL(10,2))
                    ELSE 0 
                END as ReviewsPerMinute
            FROM ReviewSessions s
            LEFT JOIN FactLogs rl ON s.SessionID = rl.SessionID AND (rl.Action IS NULL OR rl.Action = 'view') AND COALESCE(rl.TimedOut, 0) = 0
            WHERE s.DurationSeconds IS NOT NULL AND s.DurationSeconds > 0
              AND s.ProfileID = ?
            GROUP BY s.SessionID, s.StartTime, s.DurationSeconds
            ORDER BY s.SessionID DESC
        """, (profile_id,)),
        
        # Session Timeout Analysis (last 30 days)
        'timeoutAnalysis': fetch_query("""
            SELECT 
                CONVERT(varchar, rl.ReviewDate, 23) as Date,
                COUNT(CASE WHEN rl.TimedOut = 1 THEN 1 END) as TimeoutCount,
                COUNT(*) as TotalReviews,
                CAST(COUNT(CASE WHEN rl.TimedOut = 1 THEN 1 END) * 100.0 / COUNT(*) as DECIMAL(5,2)) as TimeoutPercentage
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.ReviewDate >= ? AND (rl.Action IS NULL OR rl.Action = 'view')
              AND rs.ProfileID = ?
            GROUP BY CONVERT(varchar, rl.ReviewDate, 23)
            ORDER BY CONVERT(varchar, rl.ReviewDate, 23)
        """, (thirty_days_ago, profile_id)),

        # Daily Learning Progress (last 30 days) - facts reviewed not known vs facts marked as known
        'dailyLearningProgress': fetch_query("""
            WITH ReviewedNotKnown AS (
                SELECT
                    CONVERT(varchar, rl.ReviewDate, 23) AS Date,
                    COUNT(DISTINCT rl.FactID) AS FactsReviewedNotKnown
                FROM FactLogs rl
                JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
                LEFT JOIN ProfileFacts pf ON pf.FactID = rl.FactID AND pf.ProfileID = rs.ProfileID
                WHERE rl.ReviewDate >= ?
                  AND (rl.Action IS NULL OR rl.Action = 'view')
                  AND COALESCE(rl.TimedOut, 0) = 0
                  AND rs.ProfileID = ?
                  AND (pf.IsEasy IS NULL OR pf.IsEasy = 0)
                GROUP BY CONVERT(varchar, rl.ReviewDate, 23)
            ),
            MarkedKnown AS (
                SELECT
                    CONVERT(varchar, pf.KnownSince, 23) AS Date,
                    COUNT(*) AS FactsMarkedKnown
                FROM ProfileFacts pf
                JOIN Facts f ON f.FactID = pf.FactID
                WHERE pf.KnownSince >= ?
                  AND pf.IsEasy = 1
                  AND pf.ProfileID = ?
                  AND f.CreatedBy = ?
                GROUP BY CONVERT(varchar, pf.KnownSince, 23)
            )
            SELECT
                COALESCE(rn.Date, mk.Date) AS Date,
                COALESCE(rn.FactsReviewedNotKnown, 0) AS FactsReviewedNotKnown,
                COALESCE(mk.FactsMarkedKnown, 0) AS FactsMarkedKnown
            FROM ReviewedNotKnown rn
            FULL OUTER JOIN MarkedKnown mk ON rn.Date = mk.Date
            ORDER BY Date
        """, (thirty_days_ago, profile_id, thirty_days_ago, profile_id, profile_id)),

        # New analytics for Overview tab
        'knownVsUnknownRatio': fetch_query("""
            SELECT
                SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) AS KnownFacts,
                SUM(CASE WHEN pf.IsEasy <> 1 OR pf.IsEasy IS NULL THEN 1 ELSE 0 END) AS UnknownFacts,
                COUNT(*) AS TotalFacts
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            WHERE f.CreatedBy = ?
        """, (profile_id, profile_id)),
        
        'weeklyReviewPattern': fetch_query("""
            SET DATEFIRST 7;
            SELECT 
                CASE DATEPART(weekday, ReviewDate)
                    WHEN 1 THEN 'Sunday'
                    WHEN 2 THEN 'Monday'
                    WHEN 3 THEN 'Tuesday'
                    WHEN 4 THEN 'Wednesday'
                    WHEN 5 THEN 'Thursday'
                    WHEN 6 THEN 'Friday'
                    WHEN 7 THEN 'Saturday'
                END as DayName,
                COUNT(*) as ReviewCount,
                COUNT(DISTINCT FactID) as UniqueFactsCount
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE (rl.Action IS NULL OR rl.Action = 'view') AND rs.ProfileID = ?
              AND COALESCE(rl.TimedOut, 0) = 0
            GROUP BY DATEPART(weekday, ReviewDate)
            ORDER BY DATEPART(weekday, ReviewDate)
        """, (profile_id,)),
        
        'topReviewHours': fetch_query(f"""
            SELECT TOP {TOP_N_HOURS}
                DATEPART(hour, ReviewDate) as Hour,
                COUNT(*) as ReviewCount
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE (rl.Action IS NULL OR rl.Action = 'view') AND rs.ProfileID = ?
              AND COALESCE(rl.TimedOut, 0) = 0
            GROUP BY DATEPART(hour, ReviewDate)
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        # New chart for Progress tab
        'monthlyProgress': fetch_query(f"""
            SELECT
                YEAR(ReviewDate) as Year,
                MONTH(ReviewDate) as Month,
                COUNT(*) as TotalReviews,
                COUNT(DISTINCT FactID) as UniqueFactsReviewed,
                COUNT(DISTINCT CONVERT(date, ReviewDate)) as ActiveDays
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rl.ReviewDate >= DATEADD(month, -{MONTHLY_PROGRESS_MONTHS}, dbo.LondonNow())
              AND (rl.Action IS NULL OR rl.Action = 'view') AND rs.ProfileID = ?
              AND COALESCE(rl.TimedOut, 0) = 0
            GROUP BY YEAR(ReviewDate), MONTH(ReviewDate)
            ORDER BY YEAR(ReviewDate), MONTH(ReviewDate)
        """, (profile_id,)),

        # AI Usage Analytics
        'aiUsageSummary': fetch_query("""
            SELECT
                COUNT(*) as TotalCalls,
                COALESCE(SUM(InputTokens), 0) as TotalInputTokens,
                COALESCE(SUM(OutputTokens), 0) as TotalOutputTokens,
                COALESCE(SUM(TotalTokens), 0) as TotalTokens,
                COALESCE(SUM(Cost), 0) as TotalCost,
                COALESCE(AVG(Cost), 0) as AvgCost,
                COALESCE(AVG(LatencyMs), 0) as AvgLatency,
                SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as SuccessCount,
                SUM(CASE WHEN Status = 'FAILED' THEN 1 ELSE 0 END) as FailedCount,
                COALESCE(AVG(CASE WHEN OperationType = 'EXPLANATION' AND Status = 'SUCCESS' AND ReadingDurationSec > 0 THEN ReadingDurationSec END), 0) as AvgReadingTime,
                COALESCE(MIN(CASE WHEN OperationType = 'EXPLANATION' AND Status = 'SUCCESS' AND ReadingDurationSec > 0 THEN ReadingDurationSec END), 0) as MinReadingTime,
                COALESCE(MAX(CASE WHEN OperationType = 'EXPLANATION' AND Status = 'SUCCESS' AND ReadingDurationSec > 0 THEN ReadingDurationSec END), 0) as MaxReadingTime
            FROM AIUsageLogs
            WHERE ProfileID = ?
        """, (profile_id,)),

        'aiCostTimeline': fetch_query("""
            SELECT
                CONVERT(varchar, CreatedAt, 23) as Date,
                COUNT(*) as Calls,
                COALESCE(SUM(Cost), 0) as DailyCost,
                COALESCE(SUM(TotalTokens), 0) as DailyTokens
            FROM AIUsageLogs
            WHERE ProfileID = ? AND CreatedAt >= ?
            GROUP BY CONVERT(varchar, CreatedAt, 23)
            ORDER BY CONVERT(varchar, CreatedAt, 23)
        """, (profile_id, thirty_days_ago)),

        'aiTokenDistribution': fetch_query("""
            SELECT
                COALESCE(SUM(InputTokens), 0) as InputTokens,
                COALESCE(SUM(OutputTokens), 0) as OutputTokens
            FROM AIUsageLogs
            WHERE ProfileID = ?
        """, (profile_id,)),

        'aiUsageByCategory': fetch_query("""
            SELECT
                COALESCE(c.CategoryName, 'Unknown') as CategoryName,
                COUNT(*) as CallCount,
                COALESCE(SUM(ai.Cost), 0) as TotalCost
            FROM AIUsageLogs ai
            LEFT JOIN Facts f ON ai.FactID = f.FactID
            LEFT JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE ai.ProfileID = ? AND ai.OperationType = 'EXPLANATION'
            GROUP BY c.CategoryName
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        'aiQuestionGenByCategory': fetch_query("""
            SELECT
                COALESCE(c.CategoryName, 'Unknown') as CategoryName,
                COUNT(*) as CallCount,
                COALESCE(SUM(ai.Cost), 0) as TotalCost
            FROM AIUsageLogs ai
            LEFT JOIN Facts f ON ai.FactID = f.FactID
            LEFT JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE ai.ProfileID = ? AND ai.OperationType = 'QUESTION_GENERATION'
            GROUP BY c.CategoryName
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        'aiLatencyDistribution': fetch_query(f"""
            SELECT
                {LATENCY_CASE_EXPR} as LatencyRange,
                COUNT(*) as CallCount
            FROM AIUsageLogs
            WHERE ProfileID = ? AND LatencyMs IS NOT NULL
            GROUP BY {LATENCY_CASE_EXPR}
            ORDER BY MIN(LatencyMs)
        """, (profile_id,)),

        'aiMostExplainedFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                f.Content as Content,
                c.CategoryName as CategoryName,
                COUNT(*) as CallCount,
                COALESCE(SUM(ai.Cost), 0) as TotalCost
            FROM AIUsageLogs ai
            INNER JOIN Facts f ON ai.FactID = f.FactID
            INNER JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE ai.ProfileID = ? AND ai.OperationType = 'EXPLANATION'
            GROUP BY f.Content, c.CategoryName
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        'aiRecentUsage': fetch_query(f"""
            SELECT TOP {TOP_N_REVIEWS}
                ai.CreatedAt,
                COALESCE(LEFT(f.Content, 100), LEFT(ai.FactContentSnapshot, 100), 'Deleted Fact') as FactContent,
                ai.OperationType,
                ai.TotalTokens,
                ai.Cost,
                ai.LatencyMs,
                ai.Status,
                ai.ModelName as Model
            FROM AIUsageLogs ai
            LEFT JOIN Facts f ON ai.FactID = f.FactID
            WHERE ai.ProfileID = ?
            ORDER BY ai.CreatedAt DESC
        """, (profile_id,)),

        # Category Completion Rate - % of facts marked as "known" per category
        'categoryCompletionRate': fetch_query("""
            SELECT
                c.CategoryName,
                COUNT(f.FactID) as TotalFacts,
                SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) as KnownFacts,
                CASE
                    WHEN COUNT(f.FactID) > 0
                    THEN CAST(SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(f.FactID) as DECIMAL(5,2))
                    ELSE 0
                END as CompletionRate
            FROM Categories c
            LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            WHERE c.CreatedBy = ?
            GROUP BY c.CategoryName
            HAVING COUNT(f.FactID) > 0
            ORDER BY CompletionRate DESC
        """, (profile_id, profile_id, profile_id)),

        # Learning Velocity - Time from first view to first marked as known
        'learningVelocity': fetch_query("""
            SELECT
                c.CategoryName,
                AVG(CAST(DATEDIFF(day, first_view.FirstSeen, pf.KnownSince) AS FLOAT)) AS AvgDaysToKnow,
                MIN(DATEDIFF(day, first_view.FirstSeen, pf.KnownSince)) AS MinDaysToKnow,
                MAX(DATEDIFF(day, first_view.FirstSeen, pf.KnownSince)) AS MaxDaysToKnow,
                COUNT(*) AS KnownFactsCount
            FROM ProfileFacts pf
            JOIN Facts f ON pf.FactID = f.FactID
            JOIN Categories c ON f.CategoryID = c.CategoryID
            JOIN (
                SELECT rl.FactID, MIN(rl.ReviewDate) AS FirstSeen
                FROM FactLogs rl
                JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
                WHERE rl.Action = 'view' AND rs.ProfileID = ?
                GROUP BY rl.FactID
            ) first_view ON f.FactID = first_view.FactID
            WHERE pf.ProfileID = ? AND pf.IsEasy = 1 AND pf.KnownSince IS NOT NULL
              AND f.CreatedBy = ?
              AND c.CreatedBy = ?
            GROUP BY c.CategoryName
            HAVING COUNT(*) > 0
            ORDER BY AVG(DATEDIFF(day, first_view.FirstSeen, pf.KnownSince)) ASC
        """, (profile_id, profile_id, profile_id, profile_id)),

        # Peak Productivity Times - Session efficiency by hour of day
        'peakProductivityTimes': fetch_query("""
            SELECT
                session_stats.Hour,
                COUNT(*) as SessionCount,
                AVG(session_stats.DurationSeconds) as AvgDuration,
                AVG(CAST(session_stats.UniqueFactsReviewed as FLOAT)) as AvgFactsReviewed,
                AVG(CAST(session_stats.FactsPerMinute as FLOAT)) as AvgEfficiency
            FROM (
                SELECT
                    s.SessionID,
                    DATEPART(hour, s.StartTime) as Hour,
                    s.DurationSeconds,
                    COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed,
                    CASE
                        WHEN s.DurationSeconds > 0
                        THEN CAST(COUNT(DISTINCT rl.FactID) * 60.0 / s.DurationSeconds as DECIMAL(10,2))
                        ELSE 0
                    END as FactsPerMinute
                FROM ReviewSessions s
                JOIN FactLogs rl ON s.SessionID = rl.SessionID
                WHERE (rl.Action IS NULL OR rl.Action = 'view')
                  AND COALESCE(rl.TimedOut, 0) = 0
                  AND s.DurationSeconds IS NOT NULL AND s.DurationSeconds > 0
                  AND s.ProfileID = ?
                GROUP BY s.SessionID, s.StartTime, s.DurationSeconds
            ) as session_stats
            GROUP BY session_stats.Hour
            ORDER BY session_stats.Hour
        """, (profile_id,)),

        # Action Breakdown - Distribution of action types.
        # Excludes timed-out view rows so the 'view' slice agrees with factsViewedPerDay,
        # which also filters TimedOut = 0. Add/edit/delete logs are unaffected.
        'actionBreakdown': fetch_query("""
            SELECT
                COALESCE(rl.Action, 'view') as ActionType,
                COUNT(*) as ActionCount
            FROM FactLogs rl
            JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
            WHERE rs.ProfileID = ?
              AND COALESCE(rl.TimedOut, 0) = 0
            GROUP BY COALESCE(rl.Action, 'view')
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        # AI Provider Comparison - Compare costs/latency by provider
        'aiProviderComparison': fetch_query("""
            SELECT
                COALESCE(Provider, 'Unknown') as Provider,
                COUNT(*) as CallCount,
                COALESCE(SUM(Cost), 0) as TotalCost,
                COALESCE(AVG(Cost), 0) as AvgCost,
                COALESCE(AVG(LatencyMs), 0) as AvgLatency,
                COALESCE(SUM(TotalTokens), 0) as TotalTokens,
                SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as SuccessCount,
                SUM(CASE WHEN Status = 'FAILED' THEN 1 ELSE 0 END) as FailedCount
            FROM AIUsageLogs
            WHERE ProfileID = ?
            GROUP BY Provider
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        # AI Usage by Operation Type (EXPLANATION vs QUESTION_GENERATION)
        'aiUsageByOperationType': fetch_query("""
            SELECT
                COALESCE(OperationType, 'EXPLANATION') as OperationType,
                COUNT(*) as CallCount,
                COALESCE(SUM(TotalTokens), 0) as TotalTokens,
                COALESCE(SUM(Cost), 0) as TotalCost,
                COALESCE(AVG(Cost), 0) as AvgCost,
                COALESCE(AVG(LatencyMs), 0) as AvgLatency,
                SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as SuccessCount,
                SUM(CASE WHEN Status = 'FAILED' THEN 1 ELSE 0 END) as FailedCount
            FROM AIUsageLogs
            WHERE ProfileID = ?
            GROUP BY OperationType
            ORDER BY COUNT(*) DESC
        """, (profile_id,)),

        # AI Cost Timeline by Operation Type
        'aiCostByOperationTimeline': fetch_query("""
            SELECT
                CONVERT(varchar, CreatedAt, 23) as Date,
                COALESCE(OperationType, 'EXPLANATION') as OperationType,
                COUNT(*) as Calls,
                COALESCE(SUM(Cost), 0) as DailyCost,
                COALESCE(SUM(TotalTokens), 0) as DailyTokens
            FROM AIUsageLogs
            WHERE ProfileID = ? AND CreatedAt >= ?
            GROUP BY CONVERT(varchar, CreatedAt, 23), OperationType
            ORDER BY CONVERT(varchar, CreatedAt, 23), OperationType
        """, (profile_id, thirty_days_ago)),

        # ==================== QUESTION ANALYTICS ====================

        # Question Summary Stats
        'questionSummary': fetch_query("""
            SELECT
                COUNT(*) as TotalQuestions,
                SUM(q.TimesShown) as TotalTimesShown,
                COALESCE(AVG(CAST(q.TimesShown as FLOAT)), 0) as AvgTimesShown,
                SUM(CASE WHEN q.Status = 'SUCCESS' THEN 1 ELSE 0 END) as SuccessfulQuestions,
                SUM(CASE WHEN q.Status = 'FAILED' THEN 1 ELSE 0 END) as FailedQuestions
            FROM Questions q
            JOIN Facts f ON q.FactID = f.FactID
            WHERE f.CreatedBy = ?
        """, (profile_id,)),

        # Questions Generated Today
        'questionsGeneratedToday': fetch_query("""
            SELECT COUNT(*) as Count
            FROM Questions q
            JOIN Facts f ON q.FactID = f.FactID
            WHERE CONVERT(date, q.GeneratedAt) = CONVERT(date, dbo.LondonNow())
              AND f.CreatedBy = ?
        """, (profile_id,)),

        # Questions Shown Today
        'questionsShownToday': fetch_query("""
            SELECT COUNT(*) as Count
            FROM QuestionLogs
            WHERE CONVERT(date, QuestionShownAt) = CONVERT(date, dbo.LondonNow())
              AND ProfileID = ?
        """, (profile_id,)),

        # Average Question Reading Time (time to reveal answer)
        'avgQuestionReadingTime': fetch_query("""
            SELECT
                COALESCE(AVG(QuestionReadingDurationSec), 0) as AvgReadingTime,
                COALESCE(MIN(QuestionReadingDurationSec), 0) as MinReadingTime,
                COALESCE(MAX(QuestionReadingDurationSec), 0) as MaxReadingTime,
                COUNT(*) as TotalAnswered
            FROM QuestionLogs
            WHERE QuestionReadingDurationSec IS NOT NULL
              AND ProfileID = ?
        """, (profile_id,)),

        # Questions by Category
        'questionsByCategory': fetch_query("""
            SELECT
                c.CategoryName,
                COUNT(q.QuestionID) as QuestionCount,
                SUM(q.TimesShown) as TotalShown
            FROM Questions q
            JOIN Facts f ON q.FactID = f.FactID
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
            GROUP BY c.CategoryName
            ORDER BY COUNT(q.QuestionID) DESC
        """, (profile_id,)),

        # Facts with Questions vs Without Questions (for pie chart)
        'factsQuestionCoverage': fetch_query("""
            SELECT
                CASE WHEN q.FactID IS NOT NULL THEN 'With Questions' ELSE 'Without Questions' END as Status,
                COUNT(DISTINCT f.FactID) as FactCount
            FROM Facts f
            JOIN Categories c ON f.CategoryID = c.CategoryID
            LEFT JOIN Questions q ON f.FactID = q.FactID
            WHERE f.CreatedBy = ? AND c.IsActive = 1
            GROUP BY CASE WHEN q.FactID IS NOT NULL THEN 'With Questions' ELSE 'Without Questions' END
        """, (profile_id,)),

        # Facts with/without Questions by Category (for stacked bar chart)
        'factsQuestionCoverageByCategory': fetch_query("""
            SELECT
                c.CategoryName,
                COUNT(DISTINCT CASE WHEN q.FactID IS NOT NULL THEN f.FactID END) as WithQuestions,
                COUNT(DISTINCT CASE WHEN q.FactID IS NULL THEN f.FactID END) as WithoutQuestions
            FROM Facts f
            JOIN Categories c ON f.CategoryID = c.CategoryID
            LEFT JOIN Questions q ON f.FactID = q.FactID
            WHERE f.CreatedBy = ? AND c.IsActive = 1
            GROUP BY c.CategoryName
            ORDER BY c.CategoryName
        """, (profile_id,)),

        # Question Reading Time Distribution
        'questionReadingTimeDistribution': fetch_query("""
            SELECT
                CASE
                    WHEN QuestionReadingDurationSec < 5 THEN '< 5s'
                    WHEN QuestionReadingDurationSec < 15 THEN '5-15s'
                    WHEN QuestionReadingDurationSec < 30 THEN '15-30s'
                    WHEN QuestionReadingDurationSec < 60 THEN '30-60s'
                    ELSE '> 60s'
                END as TimeRange,
                COUNT(*) as Count
            FROM QuestionLogs
            WHERE QuestionReadingDurationSec IS NOT NULL
              AND ProfileID = ?
            GROUP BY
                CASE
                    WHEN QuestionReadingDurationSec < 5 THEN '< 5s'
                    WHEN QuestionReadingDurationSec < 15 THEN '5-15s'
                    WHEN QuestionReadingDurationSec < 30 THEN '15-30s'
                    WHEN QuestionReadingDurationSec < 60 THEN '30-60s'
                    ELSE '> 60s'
                END
            ORDER BY MIN(QuestionReadingDurationSec)
        """, (profile_id,)),

        # Questions Generated Over Time (last 30 days)
        'questionsGeneratedTimeline': fetch_query("""
            SELECT
                CONVERT(varchar, q.GeneratedAt, 23) as Date,
                COUNT(*) as QuestionsGenerated,
                SUM(CASE WHEN q.Status = 'SUCCESS' THEN 1 ELSE 0 END) as Successful,
                SUM(CASE WHEN q.Status = 'FAILED' THEN 1 ELSE 0 END) as Failed
            FROM Questions q
            JOIN Facts f ON q.FactID = f.FactID
            WHERE q.GeneratedAt >= ? AND f.CreatedBy = ?
            GROUP BY CONVERT(varchar, q.GeneratedAt, 23)
            ORDER BY CONVERT(varchar, q.GeneratedAt, 23)
        """, (thirty_days_ago, profile_id)),

        # Questions Shown Timeline (last 30 days)
        'questionsShownTimeline': fetch_query("""
            SELECT
                CONVERT(varchar, QuestionShownAt, 23) as Date,
                COUNT(*) as QuestionsShown,
                COALESCE(AVG(QuestionReadingDurationSec), 0) as AvgReadingTime
            FROM QuestionLogs
            WHERE QuestionShownAt >= ? AND ProfileID = ?
            GROUP BY CONVERT(varchar, QuestionShownAt, 23)
            ORDER BY CONVERT(varchar, QuestionShownAt, 23)
        """, (thirty_days_ago, profile_id)),

        # Most Questioned Facts (facts with most questions shown)
        'mostQuestionedFacts': fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT}
                LEFT(f.Content, 100) as FactContent,
                c.CategoryName,
                COUNT(q.QuestionID) as QuestionCount,
                SUM(q.TimesShown) as TotalTimesShown
            FROM Questions q
            JOIN Facts f ON q.FactID = f.FactID
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
            GROUP BY f.Content, c.CategoryName
            ORDER BY SUM(q.TimesShown) DESC
        """, (profile_id,)),

        # Recent Question Activity
        'recentQuestionActivity': fetch_query(f"""
            SELECT TOP {TOP_N_REVIEWS}
                ql.QuestionShownAt,
                LEFT(q.QuestionText, 100) as QuestionText,
                LEFT(f.Content, 100) as FactContent,
                c.CategoryName,
                ql.QuestionReadingDurationSec
            FROM QuestionLogs ql
            JOIN Questions q ON ql.QuestionID = q.QuestionID
            JOIN Facts f ON q.FactID = f.FactID
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE ql.ProfileID = ?
            ORDER BY ql.QuestionShownAt DESC
        """, (profile_id,)),

        # Question Engagement by Hour
        'questionEngagementByHour': fetch_query("""
            SELECT
                DATEPART(hour, QuestionShownAt) as Hour,
                COUNT(*) as QuestionsAnswered,
                COALESCE(AVG(QuestionReadingDurationSec), 0) as AvgReadingTime
            FROM QuestionLogs
            WHERE ProfileID = ? AND QuestionReadingDurationSec IS NOT NULL
            GROUP BY DATEPART(hour, QuestionShownAt)
            ORDER BY DATEPART(hour, QuestionShownAt)
        """, (profile_id,)),

        # Facts with highest QuestionsRefreshCountdown (recently refreshed, countdown near 50)
        'factsHighestRefreshCountdown': fetch_query(f"""
            SELECT TOP {TOP_N_REVIEWS}
                f.Content,
                f.QuestionsRefreshCountdown,
                c.CategoryName,
                (SELECT COUNT(*) FROM Questions q WHERE q.FactID = f.FactID) as QuestionCount
            FROM Facts f
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ? AND c.IsActive = 1
            ORDER BY f.QuestionsRefreshCountdown DESC
        """, (profile_id,)),

        # Facts with lowest QuestionsRefreshCountdown (due for refresh soon, countdown near 0)
        'factsLowestRefreshCountdown': fetch_query(f"""
            SELECT TOP {TOP_N_REVIEWS}
                f.Content,
                f.QuestionsRefreshCountdown,
                c.CategoryName,
                (SELECT COUNT(*) FROM Questions q WHERE q.FactID = f.FactID) as QuestionCount
            FROM Facts f
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ? AND c.IsActive = 1
            ORDER BY f.QuestionsRefreshCountdown ASC
        """, (profile_id,))
    }

    # Gamification: level/xp and achievements
    def safe_fetch_one(q, params=None, default=None):
        try:
            rows = fetch_query(q, params)
            return rows[0] if rows else (default or {})
        except pyodbc.Error as e:
            logger.error(f"Database error in safe_fetch_one: {e}")
            return default or {}
        except (IndexError, KeyError) as e:
            logger.warning(f"Data access error in safe_fetch_one: {e}")
            return default or {}

    # Profile snapshot
    profile = safe_fetch_one("""
        SELECT TOP 1 XP, Level, CurrentStreak, LongestStreak, LastCheckinDate,
               TotalReviews, TotalAdds, TotalEdits, TotalDeletes
        FROM GamificationProfile
        WHERE ProfileID = ?
        ORDER BY ProfileID
    """, (profile_id,))

    # Derive total_reviews directly from FactLogs so the KPI agrees with the
    # Reviews-Per-Day chart. GamificationProfile.TotalReviews only counts views
    # past the XP grace period, which would undercount sub-grace glances that
    # the chart does include.
    total_reviews_row = safe_fetch_one("""
        SELECT COUNT(*) as TotalReviews
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
    """, (profile_id,))
    total_reviews_from_logs = int((total_reviews_row or {}).get('TotalReviews', 0) or 0)

    # Compute level progression aligned with stored Level (gated at 99 unless all achievements unlocked)
    gamify = level_progress(profile.get('XP') if profile else 0, profile.get('Level', 1) if profile else 1)

    # Achievements summary
    totals = safe_fetch_one("SELECT COUNT(*) AS Total FROM Achievements")
    unlocked = safe_fetch_one("SELECT COUNT(*) AS Unlocked FROM AchievementUnlocks WHERE ProfileID = ?", (profile_id,))
    achievements_summary = {
        'total': totals.get('Total', 0) if totals else 0,
        'unlocked': unlocked.get('Unlocked', 0) if unlocked else 0
    }

    # Recent unlocked achievements
    try:
        recent_achievements = fetch_query(f"""
            SELECT TOP {TOP_N_DEFAULT} a.Code, a.Name, a.RewardXP, u.UnlockDate
            FROM AchievementUnlocks u
            JOIN Achievements a ON a.AchievementID = u.AchievementID
            WHERE u.ProfileID = ?
            ORDER BY u.UnlockDate DESC, u.UnlockID DESC
        """, (profile_id,))
    except pyodbc.Error as e:
        logger.error(f"Database error fetching recent achievements: {e}")
        recent_achievements = []

    # Full achievements with status and progress
    # Build counters: known/favorites from Facts, others from profile
    try:
        known_count_row = fetch_query("SELECT COUNT(*) AS C FROM ProfileFacts WHERE ProfileID = ? AND IsEasy = 1", (profile_id,))
        known_count = int(known_count_row[0]['C']) if known_count_row else 0
    except pyodbc.Error as e:
        logger.error(f"Database error fetching known count: {e}")
        known_count = 0
    except (ValueError, TypeError, IndexError, KeyError) as e:
        logger.warning(f"Data error parsing known count: {e}")
        known_count = 0
    try:
        fav_count_row = fetch_query("SELECT COUNT(*) AS C FROM ProfileFacts WHERE ProfileID = ? AND IsFavorite = 1", (profile_id,))
        favorites_count_val = int(fav_count_row[0]['C']) if fav_count_row else 0
    except pyodbc.Error as e:
        logger.error(f"Database error fetching favorites count: {e}")
        favorites_count_val = 0
    except (ValueError, TypeError, IndexError, KeyError) as e:
        logger.warning(f"Data error parsing favorites count: {e}")
        favorites_count_val = 0

    counters = {
        'known': known_count,
        'favorites': favorites_count_val,
        'reviews': int((profile or {}).get('TotalReviews', 0) or 0),
        'adds': int((profile or {}).get('TotalAdds', 0) or 0),
        'edits': int((profile or {}).get('TotalEdits', 0) or 0),
        'deletes': int((profile or {}).get('TotalDeletes', 0) or 0),
        'streak': int((profile or {}).get('CurrentStreak', 0) or 0),
    }

    try:
        ach_rows = fetch_query(
            """
            SELECT a.AchievementID, a.Code, a.Name, a.Category, a.Threshold, a.RewardXP,
                   u.UnlockID, u.UnlockDate, u.Notified
            FROM Achievements a
            LEFT JOIN AchievementUnlocks u ON u.AchievementID = a.AchievementID AND u.ProfileID = ?
            ORDER BY a.Category, a.Threshold
            """
        , (profile_id,))
    except pyodbc.Error as e:
        logger.error(f"Database error fetching achievements: {e}")
        ach_rows = []
    achievements_full = []
    for r in ach_rows:
        progress = counters.get(str(r.get('Category')), 0)
        achievements_full.append({
            'Code': r.get('Code'),
            'Name': r.get('Name'),
            'Category': r.get('Category'),
            'Threshold': int(r.get('Threshold') or 0),
            'RewardXP': int(r.get('RewardXP') or 0),
            'Unlocked': r.get('UnlockID') is not None,
            'UnlockDate': r.get('UnlockDate'),
            'Notified': bool(r.get('Notified')) if r.get('UnlockID') is not None else False,
            'ProgressCurrent': int(progress),
        })
    
    # Format data for frontend
    formatted_data = {
        'category_distribution': format_pie_chart(data['categoryDistribution'], 'CategoryName', 'FactCount'),
        'active_categories_count': data['activeCategoriesCount'][0]['ActiveCount'] if data['activeCategoriesCount'] else 0,
        'reviews_per_day': format_line_chart(data['factsViewedPerDay'], start_date=thirty_days_ago, end_date=today_str),
        'most_reviewed_facts': format_table_data(data['mostReviewedFacts']),
        'least_reviewed_facts': format_table_data(data['leastReviewedFacts']),
        'facts_added_timeline': format_timeline(data['factsAddedOverTime']),
        'facts_known_timeline': format_facts_known_timeline(data['factsKnownOverTime']),
        'review_heatmap': format_heatmap(data['reviewHeatmap']),
        'favorite_category_distribution': format_pie_chart(data['favoriteCategoryDistribution'], 'CategoryName', 'FavoriteCount'),
        'known_category_distribution': format_pie_chart(data['knownCategoryDistribution'], 'CategoryName', 'KnownCount'),
        'categories_viewed_today': format_pie_chart(data['categoriesViewedToday'], 'CategoryName', 'ViewedCount'),
        'review_streak': data['reviewStreak'],
        'category_reviews': format_bar_chart(data['categoryReviews'], 'CategoryName', 'TotalReviews'),
        'favorites_count': data['favoritesCount'][0]['FavoriteCount'] if data['favoritesCount'] else 0,
        'known_facts_count': data['knownFactsCount'][0]['KnownCount'] if data['knownFactsCount'] else 0,
        'viewed_today_count': data['viewedTodayCount'][0]['ViewedTodayCount'] if data['viewedTodayCount'] else 0,
        # Include favorite/known fact tables for the frontend
        'allFavoriteFacts': format_table_data(data['allFavoriteFacts']),
        'allKnownFacts': format_table_data(data['allKnownFacts']),
        # Duration analytics
        'session_duration_stats': data['sessionDurationStats'][0] if data['sessionDurationStats'] else {},
        'avg_facts_per_session': data['avgFactsPerSession'][0] if data['avgFactsPerSession'] else {},
        'best_efficiency': data['bestEfficiency'][0] if data['bestEfficiency'] else {},
        'session_duration_distribution': format_pie_chart(data['sessionDurationDistribution'], 'DurationRange', 'SessionCount'),
        'avg_review_time_per_fact': data['avgReviewTimePerFact'][0] if data['avgReviewTimePerFact'] else {},
        'category_review_time': format_bar_chart(data['categoryReviewTime'], 'CategoryName', 'AvgReviewTime', 'Avg Review Time (s)'),
        'daily_session_duration': format_duration_line_chart(data['dailySessionDuration'], start_date=thirty_days_ago, end_date=today_str),
        'session_efficiency': format_table_data(data['sessionEfficiency']),
        'timeout_analysis': format_timeout_chart(data['timeoutAnalysis'], start_date=thirty_days_ago, end_date=today_str),
        'daily_learning_progress': format_daily_learning_progress(data['dailyLearningProgress'], start_date=thirty_days_ago, end_date=today_str),
        # New Overview charts
        'known_vs_unknown': format_known_unknown_chart(data['knownVsUnknownRatio']),
        'weekly_review_pattern': format_weekly_pattern(data['weeklyReviewPattern']),
        'top_review_hours': format_top_hours(data['topReviewHours']),
        # New Progress chart
        'monthly_progress': format_monthly_progress(data['monthlyProgress']),
        # Gamification exports
        'gamification': gamify,
        'achievements_summary': achievements_summary,
        'recent_achievements': recent_achievements,
        'achievements': achievements_full,
        # AI Usage Analytics
        'ai_usage_summary': data['aiUsageSummary'][0] if data['aiUsageSummary'] else {},
        'ai_cost_timeline': format_ai_cost_timeline(data['aiCostTimeline'], start_date=thirty_days_ago, end_date=today_str),
        'ai_token_distribution': format_ai_token_distribution(data['aiTokenDistribution']),
        'ai_usage_by_category': format_pie_chart(data['aiUsageByCategory'], 'CategoryName', 'CallCount'),
        'ai_question_gen_by_category': format_pie_chart(data['aiQuestionGenByCategory'], 'CategoryName', 'CallCount'),
        'ai_latency_distribution': format_pie_chart(data['aiLatencyDistribution'], 'LatencyRange', 'CallCount'),
        'ai_most_explained_facts': format_table_data(data['aiMostExplainedFacts']),
        'ai_recent_usage': format_table_data(data['aiRecentUsage']),
        'ai_provider_comparison': format_table_data(data['aiProviderComparison']),
        # AI Usage by Operation Type
        'ai_usage_by_operation': format_pie_chart(data['aiUsageByOperationType'], 'OperationType', 'CallCount'),
        'ai_operation_details': format_table_data(data['aiUsageByOperationType']),
        'ai_cost_by_operation_timeline': format_ai_cost_by_operation_timeline(data['aiCostByOperationTimeline'], start_date=thirty_days_ago, end_date=today_str),
        # Question Analytics
        'question_summary': data['questionSummary'][0] if data['questionSummary'] else {},
        'questions_generated_today': data['questionsGeneratedToday'][0].get('Count', 0) if data['questionsGeneratedToday'] else 0,
        'questions_shown_today': data['questionsShownToday'][0].get('Count', 0) if data['questionsShownToday'] else 0,
        'avg_question_reading_time': data['avgQuestionReadingTime'][0] if data['avgQuestionReadingTime'] else {},
        'questions_by_category': format_pie_chart(data['questionsByCategory'], 'CategoryName', 'QuestionCount'),
        'facts_question_coverage': format_pie_chart(data['factsQuestionCoverage'], 'Status', 'FactCount'),
        'facts_question_coverage_by_category': format_stacked_bar_chart(data['factsQuestionCoverageByCategory']),
        'question_reading_time_distribution': format_pie_chart(data['questionReadingTimeDistribution'], 'TimeRange', 'Count'),
        'questions_generated_timeline': format_questions_timeline(data['questionsGeneratedTimeline'], start_date=thirty_days_ago, end_date=today_str),
        'questions_shown_timeline': format_questions_shown_timeline(data['questionsShownTimeline'], start_date=thirty_days_ago, end_date=today_str),
        'most_questioned_facts': format_table_data(data['mostQuestionedFacts']),
        'recent_question_activity': format_table_data(data['recentQuestionActivity']),
        'question_engagement_by_hour': format_table_data(data['questionEngagementByHour']),
        'facts_highest_refresh_countdown': format_table_data(data['factsHighestRefreshCountdown']),
        'facts_lowest_refresh_countdown': format_table_data(data['factsLowestRefreshCountdown']),
        # New analytics
        'category_completion_rate': format_table_data(data['categoryCompletionRate']),
        'learning_velocity': format_table_data(data['learningVelocity']),
        'peak_productivity_times': format_table_data(data['peakProductivityTimes']),
        'action_breakdown': format_pie_chart(data['actionBreakdown'], 'ActionType', 'ActionCount'),
        # Lifetime stats from profile
        'lifetime_stats': {
            'total_adds': int((profile or {}).get('TotalAdds', 0) or 0),
            'total_edits': int((profile or {}).get('TotalEdits', 0) or 0),
            'total_deletes': int((profile or {}).get('TotalDeletes', 0) or 0),
            'total_reviews': total_reviews_from_logs,
            'current_streak': int((profile or {}).get('CurrentStreak', 0) or 0),
            'longest_streak': int((profile or {}).get('LongestStreak', 0) or 0),
        }
    }

    # If all=true, also include ALL facts (including those with 0 reviews)
    if return_all:
        # Get ALL facts sorted by review count (including 0 reviews)
        formatted_data['all_most_reviewed_facts'] = format_table_data(fetch_query("""
            SELECT
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY COALESCE(pf.PersonalReviewCount, 0) DESC, f.Content
        """, (profile_id, profile_id, profile_id)))
        
        # Get ALL facts sorted by least reviewed (including 0 reviews)
        formatted_data['all_least_reviewed_facts'] = format_table_data(fetch_query("""
            SELECT
                f.Content,
                COALESCE(pf.PersonalReviewCount, 0) AS ReviewCount,
                c.CategoryName,
                CASE 
                    WHEN pf.LastViewedByUser IS NULL THEN NULL
                    ELSE DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())
                END as DaysSinceReview,
                COALESCE(pf.IsFavorite, 0) AS IsFavorite,
                COALESCE(pf.IsEasy, 0) AS IsEasy
            FROM Facts f
            LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
            JOIN Categories c ON f.CategoryID = c.CategoryID
            WHERE f.CreatedBy = ?
              AND c.CreatedBy = ?
            ORDER BY 
                COALESCE(pf.PersonalReviewCount, 0) ASC,
                CASE WHEN pf.LastViewedByUser IS NULL THEN 0 ELSE 1 END ASC,
                pf.LastViewedByUser ASC
        """, (profile_id, profile_id, profile_id)))

    # removed avg per-view duration series

    # Add recent session summaries (last 100 sessions)
    recent_sessions = fetch_query(f"""
        SELECT TOP {TOP_N_SESSIONS}
            s.SessionID,
            s.StartTime,
            s.EndTime,
            s.DurationSeconds,
            COUNT(rl.FactLogID) AS Views,
            COUNT(DISTINCT rl.FactID) AS DistinctFacts
        FROM ReviewSessions s
        LEFT JOIN FactLogs rl ON rl.SessionID = s.SessionID AND (rl.Action IS NULL OR rl.Action = 'view') AND COALESCE(rl.TimedOut, 0) = 0
        WHERE s.ProfileID = ?
        GROUP BY s.SessionID, s.StartTime, s.EndTime, s.DurationSeconds
        ORDER BY s.SessionID DESC
    """, (profile_id,))
    formatted_data['recent_sessions'] = recent_sessions

    # Last card reviews (top 50 by latest session start time, then review time)
    # rl.FactID IS NOT NULL excludes view rows whose fact has since been deleted
    # (FK is ON DELETE SET NULL) — matches the filter-deleted approach used for
    # ranking tables like Most Explained Facts.
    recent_card_reviews = fetch_query(f"""
        SELECT TOP {TOP_N_REVIEWS}
            rl.FactLogID,
            s.StartTime,
            rl.ReviewDate,
            COALESCE(c.CategoryName, c2.CategoryName) AS CategoryName,
            COALESCE(f.Content, rl.FactContentSnapshot) AS Content
        FROM FactLogs rl
        JOIN ReviewSessions s ON s.SessionID = rl.SessionID
        LEFT JOIN Facts f ON f.FactID = rl.FactID
        LEFT JOIN Categories c ON f.CategoryID = c.CategoryID
        LEFT JOIN Categories c2 ON rl.CategoryIDSnapshot = c2.CategoryID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rl.FactID IS NOT NULL
          AND s.ProfileID = ?
        ORDER BY ISNULL(s.StartTime, rl.ReviewDate) DESC, rl.ReviewDate DESC, rl.FactLogID DESC
    """, (profile_id,))
    formatted_data['recent_card_reviews'] = format_table_data(recent_card_reviews)

    # If all=true also provide the last 500 reviews for modal expansion
    if return_all:
        all_recent_card_reviews = fetch_query(f"""
            SELECT TOP {TOP_N_REVIEWS_EXPANDED}
                rl.FactLogID,
                s.StartTime,
                rl.ReviewDate,
                COALESCE(c.CategoryName, c2.CategoryName) AS CategoryName,
                COALESCE(f.Content, rl.FactContentSnapshot) AS Content
            FROM FactLogs rl
            JOIN ReviewSessions s ON s.SessionID = rl.SessionID
            LEFT JOIN Facts f ON f.FactID = rl.FactID
            LEFT JOIN Categories c ON f.CategoryID = c.CategoryID
            LEFT JOIN Categories c2 ON rl.CategoryIDSnapshot = c2.CategoryID
            WHERE (rl.Action IS NULL OR rl.Action = 'view')
              AND COALESCE(rl.TimedOut, 0) = 0
              AND rl.FactID IS NOT NULL
              AND s.ProfileID = ?
            ORDER BY ISNULL(s.StartTime, rl.ReviewDate) DESC, rl.ReviewDate DESC, rl.FactLogID DESC
        """, (profile_id,))
        formatted_data['all_recent_card_reviews'] = format_table_data(all_recent_card_reviews)

    # Session actions (Add/Edit/Delete) per recent sessions
    session_actions_rows = fetch_query(f"""
        SELECT TOP {TOP_N_SESSIONS}
            s.SessionID,
            s.StartTime,
            ISNULL(s.FactsAdded, 0) AS FactsAdded,
            ISNULL(s.FactsEdited, 0) AS FactsEdited,
            ISNULL(s.FactsDeleted, 0) AS FactsDeleted
        FROM ReviewSessions s
        WHERE s.StartTime IS NOT NULL AND s.ProfileID = ?
        ORDER BY s.SessionID DESC
    """, (profile_id,))

    # Build grouped bar payload (oldest first for readability)
    labels = []
    added = []
    edited = []
    deleted = []
    for r in reversed(session_actions_rows):
        # Label with short datetime or session id fallback
        st = r.get('StartTime')
        try:
            lbl = st.strftime('%d-%m-%Y %H:%M') if isinstance(st, datetime) else str(st)
        except (AttributeError, ValueError, TypeError):
            lbl = f"#{r.get('SessionID')}"
        labels.append(lbl)
        added.append(int(r.get('FactsAdded') or 0))
        edited.append(int(r.get('FactsEdited') or 0))
        deleted.append(int(r.get('FactsDeleted') or 0))

    formatted_data['session_actions_chart'] = {
        'labels': labels,
        'datasets': [
            {
                'label': 'Added',
                'data': added,
                'backgroundColor': '#10b981'
            },
            {
                'label': 'Edited',
                'data': edited,
                'backgroundColor': '#3b82f6'
            },
            {
                'label': 'Deleted',
                'data': deleted,
                'backgroundColor': '#ef4444'
            }
        ]
    }
    formatted_data['session_actions_table'] = session_actions_rows

    return jsonify(formatted_data)


def level_progress(xp_val: int, stored_level: int):
    try:
        xp_val = int(xp_val or 0)
    except (ValueError, TypeError):
        xp_val = 0
    try:
        stored_level = int(stored_level or 1)
    except (ValueError, TypeError):
        stored_level = 1

    cfg = getattr(config, 'LEVELING_CONFIG', {})
    b1_end = int(cfg.get('band1_end', 4))
    b1_step = int(cfg.get('band1_step', 100))
    b2_end = int(cfg.get('band2_end', 9))
    b2_step = int(cfg.get('band2_step', 500))
    b3_end = int(cfg.get('band3_end', 14))
    b3_step = int(cfg.get('band3_step', 1000))
    b4_end = int(cfg.get('band4_end', 19))
    b4_step = int(cfg.get('band4_step', 5000))
    const_end = int(cfg.get('const_end', 98))
    total_target = int(cfg.get('total_xp_l100', 1_000_000))

    def early_band_step(lvl: int) -> int:
        if lvl <= b1_end:
            return b1_step
        if lvl <= b2_end:
            return b2_step
        if lvl <= b3_end:
            return b3_step
        if lvl <= b4_end:
            return b4_step
        return 0

    EARLY_SUM = sum(early_band_step(l) for l in range(1, b4_end + 1))
    const_start = b4_end + 1
    const_levels = max(0, const_end - const_start + 1)
    MID_CONST = (total_target - EARLY_SUM) // (const_levels + 1) if (const_levels + 1) > 0 else 0

    def step_for_level(lvl: int) -> int:
        if lvl >= 100:
            return 0
        if lvl <= b4_end:
            return early_band_step(lvl)
        if lvl <= const_end:
            return int(MID_CONST)
        # lvl == 99
        sum_const = MID_CONST * const_levels
        final_needed = total_target - (EARLY_SUM + sum_const)
        return int(final_needed)

    # Total XP required to reach stored_level
    total_required = 0
    cur = 1
    while cur < stored_level:
        total_required += step_for_level(cur)
        cur += 1

    need_next = step_for_level(stored_level)
    xp_into = max(0, xp_val - total_required)
    if stored_level < 100:
        xp_into = min(xp_into, need_next)
    xp_to_next = 0 if stored_level >= 100 else max(0, need_next - xp_into)
    return {
        'level': stored_level,
        'xp': xp_val,
        'xp_into_level': int(xp_into),
        'xp_to_next': int(xp_to_next),
        'next_level_requirement': 0 if stored_level >= 100 else int(need_next)
    }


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
        SELECT TOP 1 XP, Level
        FROM GamificationProfile
        WHERE ProfileID = ?
        ORDER BY ProfileID
    """, (profile_id,))

    # Same source as /api/progress - days actually reviewed, not the
    # check-in high-water mark on GamificationProfile. One streak definition
    # across the app; see calculate_review_streak.
    review_streak = calculate_review_streak(profile_id)

    # DISTINCT facts, not review events - the activity chart counts events, so
    # these two numbers legitimately differ when a fact is reviewed more than
    # once in a day. The UI labels them "Facts today" and "Review events".
    viewed_today = one("""
        SELECT COUNT(DISTINCT rl.FactID) as ViewedTodayCount
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE CONVERT(date, rl.ReviewDate) = CONVERT(date, dbo.LondonNow())
          AND (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
    """, (profile_id,))

    # Scoped the same way as /api/progress's category query (CreatedBy +
    # IsActive) so the two tiles both labelled "Known" cannot silently
    # diverge when a category holding known facts gets deactivated. Keep
    # this in step with the categories query in progress_data().
    known = one("""
        SELECT COUNT(*) as KnownCount
        FROM ProfileFacts pf
        INNER JOIN Facts f ON f.FactID = pf.FactID
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE pf.ProfileID = ? AND pf.IsEasy = 1
          AND f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
    """, (profile_id, profile_id, profile_id))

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
    # level_progress is the module-level function shared with chart_data().
    progress = level_progress(xp, level)
    xp_into = int(progress.get('xp_into_level', 0) or 0)
    xp_for = int(progress.get('next_level_requirement', 0) or 0)

    return jsonify({
        'kpis': {
            'streak': int(review_streak.get('current_streak', 0) or 0),
            'longestStreak': int(review_streak.get('longest_streak', 0) or 0),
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

    # Must stay scoped like the category query below: this chart's total
    # sits right next to the KPI that sums that query's Known column, and a
    # different filter set here would put two contradicting numbers one
    # panel apart (Ruling 10 removed this same divergence from Today).
    known_rows = fetch_query("""
        SELECT CONVERT(varchar, pf.KnownSince, 23) as Date, COUNT(*) as Known
        FROM ProfileFacts pf
        INNER JOIN Facts f ON f.FactID = pf.FactID
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE pf.ProfileID = ? AND pf.IsEasy = 1
          AND f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
          AND pf.KnownSince IS NOT NULL AND pf.KnownSince >= ?
        GROUP BY CONVERT(varchar, pf.KnownSince, 23)
        ORDER BY CONVERT(varchar, pf.KnownSince, 23)
    """, (profile_id, profile_id, profile_id, start_str)) or []

    # Same scoping as known_rows/the category query, minus IsEasy: this counts
    # facts added, not facts known, but must still respect category
    # deactivation and profile ownership so its total matches the Facts
    # column next to it.
    added_rows = fetch_query("""
        SELECT CONVERT(varchar, f.DateAdded, 23) as Date, COUNT(*) as Added
        FROM Facts f
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
          AND f.DateAdded >= ?
        GROUP BY CONVERT(varchar, f.DateAdded, 23)
        ORDER BY CONVERT(varchar, f.DateAdded, 23)
    """, (profile_id, profile_id, start_str)) or []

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
    #
    # SQL Server rejects a subquery - EXISTS or scalar - directly inside a CASE
    # that is itself an argument to an aggregate ("Cannot perform an aggregate
    # function on an expression containing an aggregate or a subquery", error
    # 130), even correlated against a joined column and not itself an
    # aggregate. Verified live against the real DB in Step 6. OUTER APPLY
    # evaluates the correlated EXISTS per row first, so SUM only ever
    # aggregates a plain 0/1 column.
    categories = fetch_query("""
        SELECT
            c.CategoryName,
            COUNT(DISTINCT f.FactID) as Facts,
            SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) as Known,
            SUM(CASE WHEN pf.IsFavorite = 1 THEN 1 ELSE 0 END) as Favourites,
            SUM(COALESCE(pf.PersonalReviewCount, 0)) as Reviews,
            SUM(qc.HasQuestions) as WithQuestions
        FROM Categories c
        LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
        LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
        OUTER APPLY (
            SELECT CASE WHEN EXISTS (
                    SELECT 1 FROM Questions q WHERE q.FactID = f.FactID
                ) THEN 1 ELSE 0 END as HasQuestions
        ) qc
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


FACT_SORTS = {
    'content': 'f.Content',
    'category': 'c.CategoryName',
    'reviews': 'COALESCE(pf.PersonalReviewCount, 0)',
    # The computed day-count, not the raw date: ascending by date is
    # descending by days-since, which inverts the column header's meaning.
    'daysSince': 'DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())',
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
        ORDER BY CASE WHEN {order_by} IS NULL THEN 1 ELSE 0 END,
                 {order_by} {direction.upper()}, f.FactID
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


@app.route('/api/explore/sessions')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def explore_sessions():
    """Bounded, sortable session list.

    Replaces three old panels ('Recent Sessions', 'Session Efficiency
    Analysis', 'Session Timeout Analysis') - efficiency and timeout become
    columns here rather than separate charts/tables. A timed-out session is
    exactly what the TimedOut column exists to show, so it is never filtered
    out on that basis.
    """
    profile_id = get_default_profile_id()

    rows = fetch_query(f"""
        SELECT TOP {TOP_N_SESSIONS}
            s.SessionID,
            s.StartTime,
            s.DurationSeconds,
            COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed,
            COUNT(rl.FactLogID) as TotalReviews,
            CASE
                WHEN s.DurationSeconds > 0
                THEN CAST(COUNT(DISTINCT rl.FactID) * 60.0 / s.DurationSeconds as DECIMAL(10,2))
                ELSE 0
            END as FactsPerMinute,
            s.TimedOut
        FROM ReviewSessions s
        LEFT JOIN FactLogs rl ON s.SessionID = rl.SessionID
            AND (rl.Action IS NULL OR rl.Action = 'view')
            AND COALESCE(rl.TimedOut, 0) = 0
        WHERE s.DurationSeconds IS NOT NULL
          AND s.ProfileID = ?
        GROUP BY s.SessionID, s.StartTime, s.DurationSeconds, s.TimedOut
        ORDER BY s.StartTime DESC
    """, (profile_id,)) or []

    return jsonify({
        'rows': [
            {
                'sessionId': int(r.get('SessionID')),
                'startTime': r.get('StartTime'),
                'durationSeconds': int(r.get('DurationSeconds') or 0),
                'uniqueFacts': int(r.get('UniqueFactsReviewed') or 0),
                'totalReviews': int(r.get('TotalReviews') or 0),
                'factsPerMinute': float(r.get('FactsPerMinute') or 0),
                'timedOut': bool(r.get('TimedOut')),
            } for r in rows
        ],
    })


TIMING_WINDOW_DAYS = 30


@app.route('/api/explore/timing')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def explore_timing():
    """Merges six old timing charts plus Action Breakdown, Session Actions,
    and the two question timelines into one payload."""
    profile_id = get_default_profile_id()

    category_rows = fetch_query("""
        SELECT
            c.CategoryName,
            AVG(CAST(rl.FactReadingTime AS FLOAT)) as AvgSeconds,
            COUNT(*) as Samples
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        JOIN Facts f ON f.FactID = rl.FactID
        JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE rl.FactReadingTime > 0
          AND COALESCE(rl.TimedOut, 0) = 0
          AND c.IsActive = 1
          AND rs.ProfileID = ?
        GROUP BY c.CategoryName
        ORDER BY AVG(CAST(rl.FactReadingTime AS FLOAT)) DESC
    """, (profile_id,)) or []

    fact_reading = fetch_query("""
        SELECT AVG(CAST(rl.FactReadingTime AS FLOAT)) as AvgSeconds, COUNT(*) as Samples
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE rl.FactReadingTime > 0 AND rs.ProfileID = ?
    """, (profile_id,)) or []

    question_reading = fetch_query("""
        SELECT AVG(CAST(QuestionReadingDurationSec AS FLOAT)) as AvgSeconds, COUNT(*) as Samples
        FROM QuestionLogs
        WHERE QuestionReadingDurationSec > 0 AND ProfileID = ?
    """, (profile_id,)) or []

    # Spec 2.4: AI explanation reading time folds into this panel rather than
    # getting its own chart. A failed call has no reading time and a
    # question-generation call has no reader, so both are excluded alongside
    # the zero/negative-duration guard the other two tiles already use.
    ai_reading = fetch_query("""
        SELECT AVG(CAST(ReadingDurationSec AS FLOAT)) as AvgSeconds, COUNT(*) as Samples
        FROM AIUsageLogs
        WHERE ProfileID = ?
          AND OperationType = 'EXPLANATION'
          AND Status = 'SUCCESS'
          AND ReadingDurationSec > 0
    """, (profile_id,)) or []

    action_rows = fetch_query("""
        SELECT rl.Action, COUNT(*) as Cnt
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE rl.Action IN ('add', 'edit', 'delete') AND rs.ProfileID = ?
        GROUP BY rl.Action
    """, (profile_id,)) or []
    actions = {'add': 0, 'edit': 0, 'delete': 0}
    for r in action_rows:
        key = r.get('Action')
        if key in actions:
            actions[key] = int(r.get('Cnt') or 0)

    # Last 30 days, anchored to SQL's London date so the window lines up with
    # FactLogs.ReviewDate / QuestionLogs.QuestionShownAt / Questions.GeneratedAt
    # (all written via dbo.LondonNow()) rather than the host's local date.
    try:
        today_rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = today_rows[0]['today'] if today_rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date for timing window, falling back to local: {e}")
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
    window_start = today - timedelta(days=TIMING_WINDOW_DAYS - 1)
    window_start_str = window_start.strftime('%Y-%m-%d')

    generated_rows = fetch_query("""
        SELECT CONVERT(varchar, q.GeneratedAt, 23) as Date, COUNT(*) as Generated
        FROM Questions q
        JOIN Facts f ON f.FactID = q.FactID
        WHERE q.GeneratedAt >= ? AND f.CreatedBy = ?
        GROUP BY CONVERT(varchar, q.GeneratedAt, 23)
    """, (window_start_str, profile_id)) or []

    shown_rows = fetch_query("""
        SELECT CONVERT(varchar, ql.QuestionShownAt, 23) as Date, COUNT(*) as Shown
        FROM QuestionLogs ql
        WHERE ql.QuestionShownAt >= ? AND ql.ProfileID = ?
        GROUP BY CONVERT(varchar, ql.QuestionShownAt, 23)
    """, (window_start_str, profile_id)) or []

    generated_by_date = {r.get('Date'): int(r.get('Generated') or 0) for r in generated_rows}
    shown_by_date = {r.get('Date'): int(r.get('Shown') or 0) for r in shown_rows}

    questions = []
    for i in range(TIMING_WINDOW_DAYS):
        d = (window_start + timedelta(days=i)).strftime('%Y-%m-%d')
        questions.append({
            'date': d,
            'generated': generated_by_date.get(d, 0),
            'shown': shown_by_date.get(d, 0),
        })

    fact_avg = fact_reading[0].get('AvgSeconds') if fact_reading else None
    fact_samples = fact_reading[0].get('Samples') if fact_reading else 0
    question_avg = question_reading[0].get('AvgSeconds') if question_reading else None
    question_samples = question_reading[0].get('Samples') if question_reading else 0
    ai_avg = ai_reading[0].get('AvgSeconds') if ai_reading else None
    ai_samples = ai_reading[0].get('Samples') if ai_reading else 0

    return jsonify({
        'reviewTimeByCategory': [
            {
                'category': r.get('CategoryName'),
                'avgSeconds': float(r.get('AvgSeconds') or 0),
                'samples': int(r.get('Samples') or 0),
            } for r in category_rows
        ],
        'readingTimes': {
            'factAvgSeconds': float(fact_avg) if fact_avg is not None else None,
            'questionAvgSeconds': float(question_avg) if question_avg is not None else None,
            'aiAvgSeconds': float(ai_avg) if ai_avg is not None else None,
            'factSamples': int(fact_samples or 0),
            'questionSamples': int(question_samples or 0),
            'aiSamples': int(ai_samples or 0),
        },
        'actions': actions,
        'questions': questions,
    })


@app.route('/api/ai')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def ai_data():
    """Data for the AI view: KPIs, cost timeline, operation/category/provider
    breakdowns, latency, and the recent-usage audit log.

    Deleted-fact policy (CLAUDE.md) is asymmetric here. The KPI, cost
    timeline, operation, latency and provider queries below aggregate
    AIUsageLogs alone - no join to Facts - so rows whose fact was later
    deleted (FactID is NULL) are included by construction: the spend really
    happened. The category breakdown cannot attribute a NULL-FactID row to
    any category, so it buckets those under a literal deleted-fact marker via
    a LEFT JOIN rather than dropping them with an INNER JOIN, which would
    stop its total reconciling with the KPI total. The recent-usage log is the
    audit trail and falls back through the insert-time content snapshot so a
    since-deleted fact's entry still renders instead of vanishing.
    """
    profile_id = get_default_profile_id()

    # Allowlist, never interpolated into SQL.
    requested = (request.args.get('range') or '').strip()
    range_key = requested if requested in PROGRESS_RANGES else '30d'
    days = PROGRESS_RANGES[range_key]

    try:
        rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = rows[0]['today'] if rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date for AI window: {e}")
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

    def one(query, params=None, default=None):
        try:
            rows = fetch_query(query, params)
            return rows[0] if rows else (default or {})
        except pyodbc.Error as e:
            logger.warning(f"AI query failed: {e}")
            return default or {}

    # Aggregate over all rows for this profile in the window - no join to
    # Facts, so a deleted fact's spend still counts here.
    summary = one("""
        SELECT
            COALESCE(SUM(Cost), 0) as TotalCost,
            COALESCE(SUM(TotalTokens), 0) as TotalTokens,
            COUNT(*) as Calls,
            AVG(CAST(LatencyMs AS FLOAT)) as AvgLatencyMs,
            SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as SuccessCount
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ?
    """, (profile_id, start_str))

    cost_rows = fetch_query("""
        SELECT
            CONVERT(varchar, CreatedAt, 23) as Date,
            COUNT(*) as Calls,
            COALESCE(SUM(Cost), 0) as DailyCost,
            COALESCE(SUM(TotalTokens), 0) as DailyTokens
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ?
        GROUP BY CONVERT(varchar, CreatedAt, 23)
        ORDER BY CONVERT(varchar, CreatedAt, 23)
    """, (profile_id, start_str)) or []

    operation_rows = fetch_query("""
        SELECT
            COALESCE(OperationType, 'EXPLANATION') as OperationType,
            COUNT(*) as CallCount,
            COALESCE(SUM(Cost), 0) as TotalCost,
            COALESCE(SUM(TotalTokens), 0) as TotalTokens
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ?
        GROUP BY OperationType
        ORDER BY COUNT(*) DESC
    """, (profile_id, start_str)) or []

    # A NULL-FactID row (its fact was deleted) cannot be attributed to a
    # category. LEFT JOIN through Facts/Categories and COALESCE it into a
    # literal '(deleted)' bucket instead of losing it to an INNER JOIN, so
    # this column's costs still sum to kpis.totalCost above.
    category_rows = fetch_query("""
        SELECT
            COALESCE(c.CategoryName, '(deleted)') as CategoryName,
            COUNT(*) as CallCount,
            COALESCE(SUM(ai.Cost), 0) as TotalCost
        FROM AIUsageLogs ai
        LEFT JOIN Facts f ON ai.FactID = f.FactID
        LEFT JOIN Categories c ON f.CategoryID = c.CategoryID
        WHERE ai.ProfileID = ? AND ai.CreatedAt >= ?
        GROUP BY c.CategoryName
        ORDER BY COUNT(*) DESC
    """, (profile_id, start_str)) or []

    latency = one("""
        SELECT
            AVG(CAST(LatencyMs AS FLOAT)) as AvgMs,
            COUNT(*) as Samples
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ? AND LatencyMs IS NOT NULL
    """, (profile_id, start_str))

    # PERCENTILE_CONT is a window function - it needs its own OVER () and
    # cannot sit in the same plain-aggregate SELECT as the AVG/COUNT above,
    # so it gets its own scalar query.
    p95_row = one("""
        SELECT TOP 1
            PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY CAST(LatencyMs AS FLOAT)) OVER () as P95Ms
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ? AND LatencyMs IS NOT NULL
    """, (profile_id, start_str))

    provider_rows = fetch_query("""
        SELECT
            COALESCE(Provider, 'Unknown') as Provider,
            COUNT(*) as CallCount,
            COALESCE(SUM(Cost), 0) as TotalCost,
            AVG(CAST(LatencyMs AS FLOAT)) as AvgLatency
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ?
        GROUP BY Provider
        ORDER BY COUNT(*) DESC
    """, (profile_id, start_str)) or []

    # Audit log: falls back through the content snapshot captured at insert
    # time, then a placeholder label, so a since-deleted fact's entry still
    # renders instead of vanishing - CLAUDE.md's documented exception to the
    # drop-deleted-rows rule.
    recent_rows = fetch_query(f"""
        SELECT TOP {TOP_N_REVIEWS}
            ai.CreatedAt,
            COALESCE(LEFT(f.Content, 100), LEFT(ai.FactContentSnapshot, 100), 'Deleted Fact') as FactContent,
            ai.OperationType,
            ai.TotalTokens,
            ai.Cost,
            ai.LatencyMs,
            ai.Status,
            ai.ModelName as Model
        FROM AIUsageLogs ai
        LEFT JOIN Facts f ON ai.FactID = f.FactID
        WHERE ai.ProfileID = ? AND ai.CreatedAt >= ?
        ORDER BY ai.CreatedAt DESC
    """, (profile_id, start_str)) or []

    calls = int((summary or {}).get('Calls', 0) or 0)
    success_count = (summary or {}).get('SuccessCount')
    avg_latency_ms = (summary or {}).get('AvgLatencyMs')
    latency_avg = (latency or {}).get('AvgMs')
    latency_samples = int((latency or {}).get('Samples', 0) or 0)
    p95 = (p95_row or {}).get('P95Ms')

    return jsonify({
        'range': range_key,
        'kpis': {
            'totalCost': float((summary or {}).get('TotalCost', 0) or 0),
            'totalTokens': int((summary or {}).get('TotalTokens', 0) or 0),
            'calls': calls,
            'avgLatencyMs': float(avg_latency_ms) if avg_latency_ms is not None else None,
            'successRate': round((int(success_count or 0) / calls) * 100, 1) if calls else None,
        },
        'costOverTime': [
            {
                'date': r.get('Date'),
                'cost': float(r.get('DailyCost') or 0),
                'tokens': int(r.get('DailyTokens') or 0),
                'calls': int(r.get('Calls') or 0),
            } for r in cost_rows
        ],
        'byOperation': [
            {
                'operation': r.get('OperationType'),
                'calls': int(r.get('CallCount') or 0),
                'cost': float(r.get('TotalCost') or 0),
                'tokens': int(r.get('TotalTokens') or 0),
            } for r in operation_rows
        ],
        'byCategory': [
            {
                'category': r.get('CategoryName'),
                'calls': int(r.get('CallCount') or 0),
                'cost': float(r.get('TotalCost') or 0),
            } for r in category_rows
        ],
        'latency': {
            'avgMs': float(latency_avg) if latency_avg is not None else None,
            'p95Ms': float(p95) if p95 is not None else None,
            'samples': latency_samples,
        },
        'byProvider': [
            {
                'provider': r.get('Provider'),
                'calls': int(r.get('CallCount') or 0),
                'cost': float(r.get('TotalCost') or 0),
                'avgLatencyMs': float(r['AvgLatency']) if r.get('AvgLatency') is not None else None,
            } for r in provider_rows
        ],
        'recent': [
            {
                'at': r.get('CreatedAt'),
                'fact': r.get('FactContent'),
                'operation': r.get('OperationType'),
                'tokens': int(r.get('TotalTokens') or 0),
                'cost': float(r.get('Cost') or 0),
                'latencyMs': int(r.get('LatencyMs') or 0),
                'status': r.get('Status'),
                'model': r.get('Model'),
            } for r in recent_rows
        ],
    })


def calculate_review_streak(profile_id: int):
    """Calculate the current review streak for a profile"""
    query = """
    SELECT DISTINCT CONVERT(date, rl.ReviewDate) as ReviewDate
    FROM FactLogs rl
    JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
    WHERE (rl.Action IS NULL OR rl.Action = 'view')
      AND COALESCE(rl.TimedOut, 0) = 0
      AND rs.ProfileID = ?
    ORDER BY CONVERT(date, rl.ReviewDate) DESC
    """

    review_dates = fetch_query(query, (profile_id,))

    if not review_dates:
        return {'current_streak': 0, 'longest_streak': 0, 'last_review': None}

    # Coerce DB values to date objects
    def to_date(val):
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, date):
            return val
        # Fallback: assume ISO-like string
        return datetime.strptime(str(val), '%Y-%m-%d').date()

    ordered_dates = [to_date(row['ReviewDate']) for row in review_dates]

    # Use SQL's Europe/London date so "today" matches LastCheckinDate / FactLogs.ReviewDate
    # (both populated from dbo.LondonNow()). Falls back to local date if the query fails.
    try:
        today_rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        today = to_date(today_rows[0]['today']) if today_rows else datetime.now().date()
    except Exception as e:
        logger.warning(f"Could not fetch London date, falling back to local: {e}")
        today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    # Longest run in the same log data. Previously this read the check-in
    # high-water mark column on GamificationProfile, which meant current and
    # longest counted different things in one tile.
    longest = 0
    run = 0
    previous = None
    for day in sorted(set(ordered_dates)):
        run = run + 1 if previous is not None and (day - previous).days == 1 else 1
        longest = max(longest, run)
        previous = day

    # Determine starting day for streak (today or yesterday)
    start = ordered_dates[0]
    if start not in (today, yesterday):
        return {'current_streak': 0, 'longest_streak': longest, 'last_review': start.isoformat()}

    # Count consecutive days backward from the start day
    current_streak = 1
    base = start
    for next_date in ordered_dates[1:]:
        if next_date == base - timedelta(days=current_streak):
            current_streak += 1
        else:
            break

    last_review = ordered_dates[0].isoformat() if ordered_dates else None

    return {
        'current_streak': current_streak,
        'longest_streak': longest,
        'last_review': last_review
    }

def _parse_date_value(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None
    try:
        return datetime.strptime(str(value), '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return None

def _date_range(start_date, end_date):
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)

def _fill_date_rows(data, start_date=None, end_date=None, date_field='Date'):
    rows_by_date = {}
    for row in data or []:
        if not isinstance(row, dict):
            continue
        d = _parse_date_value(row.get(date_field))
        if d is not None:
            rows_by_date[d] = row

    start = _parse_date_value(start_date) if start_date else (min(rows_by_date.keys()) if rows_by_date else None)
    end = _parse_date_value(end_date) if end_date else (max(rows_by_date.keys()) if rows_by_date else None)

    if start is None or end is None:
        return []
    if start > end:
        start, end = end, start

    return [(d, rows_by_date.get(d)) for d in _date_range(start, end)]

def format_pie_chart(data, label_field, value_field):
    """Format data for pie charts"""
    return {
        'labels': [row[label_field] for row in data],
        'data': [row[value_field] for row in data]
    }

def format_stacked_bar_chart(data):
    """Format data for stacked bar chart showing facts with/without questions by category"""
    if not data:
        return {'labels': [], 'datasets': []}

    labels = [row['CategoryName'] for row in data]
    with_questions = [row.get('WithQuestions', 0) or 0 for row in data]
    without_questions = [row.get('WithoutQuestions', 0) or 0 for row in data]

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'With Questions',
                'data': with_questions
            },
            {
                'label': 'Without Questions',
                'data': without_questions
            }
        ]
    }

def format_line_chart(data, start_date=None, end_date=None):
    """Format data for line charts showing reviews per day"""
    labels = []
    facts_reviewed = []
    total_reviews = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            facts_reviewed.append(row.get('FactsReviewed', 0) or 0)
            total_reviews.append(row.get('TotalReviews', 0) or 0)
    else:
        for row in data:
            labels.append(row['Date'])
            facts_reviewed.append(row['FactsReviewed'])
            total_reviews.append(row['TotalReviews'])

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Unique Facts Reviewed',
                'data': facts_reviewed,
                'borderColor': '#4CAF50',
                'backgroundColor': 'rgba(76, 175, 80, 0.1)',
                'fill': True
            },
            {
                'label': 'Total Reviews',
                'data': total_reviews,
                'borderColor': '#2196F3',
                'backgroundColor': 'rgba(33, 150, 243, 0.1)',
                'fill': True
            }
        ]
    }

def format_daily_learning_progress(data, start_date=None, end_date=None):
    """Format data for daily learning progress dual line chart"""
    labels = []
    facts_reviewed_not_known = []
    facts_marked_known = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            facts_reviewed_not_known.append(row.get('FactsReviewedNotKnown', 0) or 0)
            facts_marked_known.append(row.get('FactsMarkedKnown', 0) or 0)
    else:
        for row in (data or []):
            labels.append(_to_uk_date_label(row.get('Date', '')))
            facts_reviewed_not_known.append(row.get('FactsReviewedNotKnown', 0) or 0)
            facts_marked_known.append(row.get('FactsMarkedKnown', 0) or 0)

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Reviewed (Not Known)',
                'data': facts_reviewed_not_known,
                'borderColor': '#f59e0b',
                'backgroundColor': 'rgba(245, 158, 11, 0.1)',
                'fill': False,
                'tension': 0.3
            },
            {
                'label': 'Marked as Known',
                'data': facts_marked_known,
                'borderColor': '#10b981',
                'backgroundColor': 'rgba(16, 185, 129, 0.1)',
                'fill': False,
                'tension': 0.3
            }
        ]
    }

def format_table_data(data):
    """Format data for table display"""
    return data

def format_timeline(data):
    """Format data for timeline chart"""
    labels = [_to_uk_date_label(row.get('Date', '')) for row in data]
    values = [row['FactsAdded'] for row in data]

    # Calculate cumulative
    cumulative = []
    total = 0
    for value in values:
        total += value
        cumulative.append(total)

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Facts Added',
                'data': values,
                'type': 'bar',
                'backgroundColor': '#FFC107'
            },
            {
                'label': 'Cumulative Total',
                'data': cumulative,
                'type': 'line',
                'borderColor': '#4CAF50',
                'backgroundColor': 'transparent',
                'borderWidth': 2
            }
        ]
    }

def format_facts_known_timeline(data):
    """Daily bars + cumulative line of facts whose KnownSince falls on each date."""
    labels = [_to_uk_date_label(row.get('Date', '')) for row in data]
    values = [row['FactsLearned'] for row in data]

    cumulative = []
    total = 0
    for value in values:
        total += value
        cumulative.append(total)

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Facts Learned',
                'data': values,
                'type': 'bar',
                'backgroundColor': '#10b981'
            },
            {
                'label': 'Cumulative Known',
                'data': cumulative,
                'type': 'line',
                'borderColor': '#3b82f6',
                'backgroundColor': 'transparent',
                'borderWidth': 2
            }
        ]
    }

def format_heatmap(data):
    """Format data for heatmap visualization"""
    # Create a 7x24 matrix for week days x hours
    heatmap_matrix = [[0 for _ in range(24)] for _ in range(7)]
    
    for row in data:
        day = row['DayOfWeek'] - 1  # Convert to 0-based index
        hour = row['Hour']
        count = row['ReviewCount']
        if 0 <= day < 7 and 0 <= hour < 24:
            heatmap_matrix[day][hour] = count
    
    days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    
    return {
        'data': heatmap_matrix,
        'days': days,
        'hours': list(range(24))
    }

def format_bar_chart(data, label_field, value_field, legend_label='Total Reviews'):
    """Format data for bar charts"""
    return {
        'labels': [row[label_field] for row in data],
        'datasets': [{
            'label': legend_label,
            'data': [row[value_field] for row in data],
            'backgroundColor': '#9C27B0'
        }]
    }

def format_duration_line_chart(data, start_date=None, end_date=None):
    """Format duration data for line chart with multiple metrics"""
    labels = []
    avg_duration = []
    total_duration = []
    session_count = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            avg_val = row.get('AvgDuration', 0) or 0
            total_val = row.get('TotalDuration', 0) or 0
            avg_duration.append(round(avg_val / 60, 2) if avg_val else 0)
            total_duration.append(round(total_val / 60, 2) if total_val else 0)
            session_count.append(row.get('SessionCount', 0) or 0)
    else:
        for row in data:
            labels.append(_to_uk_date_label(row.get('Date', '')))
            avg_duration.append(round(row['AvgDuration'] / 60, 2) if row['AvgDuration'] else 0)
            total_duration.append(round(row['TotalDuration'] / 60, 2) if row['TotalDuration'] else 0)
            session_count.append(row['SessionCount'])

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Avg Duration (min)',
                'data': avg_duration,
                'borderColor': '#10b981',
                'backgroundColor': 'rgba(16, 185, 129, 0.1)',
                'yAxisID': 'y',
                'fill': True
            },
            {
                'label': 'Total Duration (min)',
                'data': total_duration,
                'borderColor': '#3b82f6',
                'backgroundColor': 'rgba(59, 130, 246, 0.1)',
                'yAxisID': 'y',
                'fill': True
            },
            {
                'label': 'Sessions',
                'data': session_count,
                'borderColor': '#f59e0b',
                'backgroundColor': 'rgba(245, 158, 11, 0.1)',
                'yAxisID': 'y1',
                'type': 'bar'
            }
        ]
    }

def format_timeout_chart(data, start_date=None, end_date=None):
    """Format timeout analysis data for chart"""
    labels = []
    timeout_count = []
    timeout_percentage = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            timeout_count.append(row.get('TimeoutCount', 0) or 0)
            timeout_percentage.append(float(row.get('TimeoutPercentage') or 0))
    else:
        for row in data:
            labels.append(row['Date'])
            timeout_count.append(row['TimeoutCount'])
            timeout_percentage.append(float(row['TimeoutPercentage']) if row['TimeoutPercentage'] else 0)

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Timeout Count',
                'data': timeout_count,
                'type': 'bar',
                'backgroundColor': '#ef4444',
                'yAxisID': 'y'
            },
            {
                'label': 'Timeout %',
                'data': timeout_percentage,
                'type': 'line',
                'borderColor': '#dc2626',
                'backgroundColor': 'transparent',
                'borderWidth': 2,
                'yAxisID': 'y1'
            }
        ]
    }

def format_known_unknown_chart(data):
    """Format known vs unknown facts for doughnut chart"""
    if not data or not data[0]:
        return {'labels': [], 'data': []}
    row = data[0]
    return {
        'labels': ['Known Facts', 'Unknown Facts'],
        'data': [row.get('KnownFacts', 0), row.get('UnknownFacts', 0)]
    }

def format_weekly_pattern(data):
    """Format weekly review pattern as radar chart data"""
    days_order = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    day_data = {row['DayName']: row['ReviewCount'] for row in data if row.get('DayName')}
    
    return {
        'labels': days_order,
        'datasets': [{
            'label': 'Reviews',
            'data': [day_data.get(day, 0) for day in days_order],
            'backgroundColor': 'rgba(59, 130, 246, 0.2)',
            'borderColor': '#3b82f6',
            'pointBackgroundColor': '#3b82f6',
            'pointBorderColor': '#fff',
            'pointHoverBackgroundColor': '#fff',
            'pointHoverBorderColor': '#3b82f6'
        }]
    }

def format_top_hours(data):
    """Format top review hours as horizontal bar chart"""
    hours = []
    counts = []
    for row in data:
        hour = row.get('Hour', 0)
        hour_str = f"{hour:02d}:00-{(hour+1)%24:02d}:00"
        hours.append(hour_str)
        counts.append(row.get('ReviewCount', 0))
    
    return {
        'labels': hours,
        'datasets': [{
            'label': 'Reviews',
            'data': counts,
            'backgroundColor': '#10b981',
            'borderColor': '#059669',
            'borderWidth': 1
        }]
    }

def format_monthly_progress(data):
    """Format monthly progress data"""
    labels = []
    reviews = []
    unique_facts = []
    active_days = []

    month_names = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

    for row in data:
        year = row.get('Year', 2024)
        month = row.get('Month', 1)
        labels.append(f"{month_names[month]} {year}")
        reviews.append(row.get('TotalReviews', 0))
        unique_facts.append(row.get('UniqueFactsReviewed', 0))
        active_days.append(row.get('ActiveDays', 0))

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Total Reviews',
                'data': reviews,
                'type': 'line',
                'borderColor': '#3b82f6',
                'backgroundColor': 'transparent',
                'borderWidth': 2,
                'tension': 0.4,
                'yAxisID': 'y'
            },
            {
                'label': 'Unique Facts',
                'data': unique_facts,
                'type': 'bar',
                'backgroundColor': '#10b981',
                'yAxisID': 'y'
            },
            {
                'label': 'Active Days',
                'data': active_days,
                'type': 'line',
                'borderColor': '#f59e0b',
                'backgroundColor': 'transparent',
                'borderWidth': 2,
                'borderDash': [5, 5],
                'yAxisID': 'y1'
            }
        ]
    }

def format_ai_cost_timeline(data, start_date=None, end_date=None):
    """Format AI cost timeline data for chart.

    The returned payload also feeds the AI Usage Trend chart, which reads the
    `calls` and `tokens` arrays directly (rendered by the Phase 6 AI view module).
    Any change to the upstream aiCostTimeline query needs to keep those fields populated.
    """
    labels = []
    costs = []
    tokens = []
    calls = []
    cumulative_cost = []
    running_total = 0

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            cost = float(row.get('DailyCost', 0) or 0)
            costs.append(round(cost, 4))
            tokens.append(row.get('DailyTokens', 0) or 0)
            calls.append(row.get('Calls', 0) or 0)
            running_total += cost
            cumulative_cost.append(round(running_total, 4))
    else:
        for row in data:
            labels.append(_to_uk_date_label(row.get('Date', '')))
            cost = float(row.get('DailyCost', 0) or 0)
            costs.append(round(cost, 4))
            tokens.append(row.get('DailyTokens', 0))
            calls.append(row.get('Calls', 0))
            running_total += cost
            cumulative_cost.append(round(running_total, 4))

    return {
        'labels': labels,
        'costs': costs,
        'cumulative_cost': cumulative_cost,
        'tokens': tokens,
        'calls': calls,
        'datasets': [
            {
                'label': 'Daily Cost ($)',
                'data': costs,
                'type': 'bar',
                'backgroundColor': '#10b981',
                'yAxisID': 'y'
            },
            {
                'label': 'Cumulative Cost ($)',
                'data': cumulative_cost,
                'type': 'line',
                'borderColor': '#3b82f6',
                'backgroundColor': 'transparent',
                'borderWidth': 2,
                'tension': 0.4,
                'yAxisID': 'y'
            }
        ]
    }

def format_ai_token_distribution(data):
    """Format AI token distribution for doughnut chart"""
    if not data or not data[0]:
        return {'labels': [], 'data': []}
    row = data[0]
    return {
        'labels': ['Input Tokens', 'Output Tokens'],
        'data': [row.get('InputTokens', 0), row.get('OutputTokens', 0)]
    }

def format_ai_cost_by_operation_timeline(data, start_date=None, end_date=None):
    """Format AI cost timeline split by operation type for stacked chart"""
    if not data and not (start_date and end_date):
        return {'labels': [], 'datasets': []}

    start = _parse_date_value(start_date) if start_date else None
    end = _parse_date_value(end_date) if end_date else None

    if start and end:
        dates = [d.strftime('%d-%m-%Y') for d in _date_range(start, end)]
    else:
        dates = sorted({_to_uk_date_label(row.get('Date', '')) for row in data if row.get('Date', '')})

    # Group by date, then by operation type
    operation_types = sorted(set(row.get('OperationType', 'EXPLANATION') for row in data))
    if not operation_types:
        return {'labels': dates, 'datasets': []}

    # Create a lookup dict keyed by the same DD-MM-YYYY labels so it matches `dates`
    lookup = {}
    for row in data:
        key = (_to_uk_date_label(row.get('Date', '')), row.get('OperationType', 'EXPLANATION'))
        lookup[key] = {
            'cost': float(row.get('DailyCost', 0) or 0),
            'tokens': row.get('DailyTokens', 0),
            'calls': row.get('Calls', 0)
        }

    # Colors for operation types
    colors = {
        'EXPLANATION': '#3b82f6',
        'QUESTION_GENERATION': '#10b981',
    }

    datasets = []
    for op_type in operation_types:
        costs = [round(lookup.get((d, op_type), {}).get('cost', 0), 4) for d in dates]
        label = 'Explanations' if op_type == 'EXPLANATION' else 'Questions'
        datasets.append({
            'label': f'{label} Cost ($)',
            'data': costs,
            'backgroundColor': colors.get(op_type, '#9333ea'),
            'stack': 'cost'
        })

    return {
        'labels': dates,
        'datasets': datasets
    }

def format_questions_timeline(data, start_date=None, end_date=None):
    """Format questions generated timeline for chart"""
    if not data and not (start_date and end_date):
        return {'labels': [], 'datasets': []}

    labels = []
    generated = []
    successful = []
    failed = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            generated.append(row.get('QuestionsGenerated', 0) or 0)
            successful.append(row.get('Successful', 0) or 0)
            failed.append(row.get('Failed', 0) or 0)
    else:
        for row in data:
            labels.append(_to_uk_date_label(row.get('Date', '')))
            generated.append(row.get('QuestionsGenerated', 0))
            successful.append(row.get('Successful', 0))
            failed.append(row.get('Failed', 0))

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Questions Generated',
                'data': generated,
                'backgroundColor': '#10b981'
            },
            {
                'label': 'Failed',
                'data': failed,
                'backgroundColor': '#ef4444'
            }
        ]
    }

def format_questions_shown_timeline(data, start_date=None, end_date=None):
    """Format questions shown timeline for chart"""
    if not data and not (start_date and end_date):
        return {'labels': [], 'datasets': []}

    labels = []
    shown = []
    avg_reading_time = []

    filled_rows = _fill_date_rows(data, start_date, end_date)
    if filled_rows:
        for day, row in filled_rows:
            row = row or {}
            labels.append(day.strftime('%d-%m-%Y'))
            shown.append(row.get('QuestionsShown', 0) or 0)
            avg_reading_time.append(round(float(row.get('AvgReadingTime', 0) or 0), 1))
    else:
        for row in data:
            labels.append(_to_uk_date_label(row.get('Date', '')))
            shown.append(row.get('QuestionsShown', 0))
            avg_reading_time.append(round(float(row.get('AvgReadingTime', 0) or 0), 1))

    return {
        'labels': labels,
        'datasets': [
            {
                'label': 'Questions Shown',
                'data': shown,
                'type': 'bar',
                'backgroundColor': '#8b5cf6',
                'yAxisID': 'y'
            },
            {
                'label': 'Avg Reading Time (s)',
                'data': avg_reading_time,
                'type': 'line',
                'borderColor': '#f59e0b',
                'backgroundColor': 'transparent',
                'borderWidth': 2,
                'tension': 0.4,
                'yAxisID': 'y1'
            }
        ]
    }

if __name__ == '__main__':
    # Use environment variable for debug mode (default: False for production safety)
    import os
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 'yes')
    app.run(debug=debug_mode)
