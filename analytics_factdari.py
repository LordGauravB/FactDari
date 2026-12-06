from flask import Flask, jsonify, request, render_template
from flask.json.provider import DefaultJSONProvider
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import pyodbc
from datetime import datetime, timedelta, date
import os
import statistics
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
        COALESCE(c.CategoryName, '') AS Detail,
        c.CategoryID AS CategoryID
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
        COALESCE(a.Category, '') AS Detail,
        CAST(NULL AS INT) AS CategoryID
    FROM AchievementUnlocks au
    JOIN Achievements a ON a.AchievementID = au.AchievementID
    WHERE au.ProfileID = ?

    UNION ALL

    SELECT
        ql.QuestionShownAt AS EventAt,
        'question' AS EventType,
        COALESCE(f.Content, 'Question') AS Title,
        COALESCE(c.CategoryName, '') AS Detail,
        c.CategoryID AS CategoryID
    FROM QuestionLogs ql
    JOIN Questions q ON q.QuestionID = ql.QuestionID
    LEFT JOIN Facts f ON f.FactID = q.FactID
    LEFT JOIN Categories c ON c.CategoryID = f.CategoryID
    WHERE ql.ProfileID = ?
) AS feed
ORDER BY EventAt DESC, EventType, Title
"""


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


def london_today(context):
    """Today's date according to SQL Server, in London time.

    Every window in this module is anchored to this rather than to the host's
    local date. FactLogs.ReviewDate, QuestionLogs.QuestionShownAt and
    Questions.GeneratedAt are all written via dbo.LondonNow(), so a window
    built from date.today() drifts by a day on a non-UK host and the rightmost
    bar of a chart stops meaning "today".

    The driver returns this as a date, a datetime or a string depending on
    version and column type, so all three are normalised here. `context` names
    the caller in the warning, which is the only thing the four inlined copies
    of this block ever varied.
    """
    try:
        rows = fetch_query("SELECT CAST(dbo.LondonNow() AS DATE) AS today")
        value = rows[0]['today'] if rows else None
    except Exception as e:
        logger.warning(f"Could not fetch London date for {context} window: {e}")
        return datetime.now().date()

    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return datetime.strptime(value, '%Y-%m-%d').date()
        except ValueError:
            return datetime.now().date()
    if isinstance(value, date):
        return value
    return datetime.now().date()


def london_now(context):
    """The current London wall-clock time from SQL, as a naive ISO string
    (YYYY-MM-DDTHH:MM:SS), for the `asOf` stamp on each response.

    Read from dbo.LondonNow() for the same reason london_today() is: the
    host's clock is not London's. A failure returns None rather than the
    host's local time - a stamp in the wrong zone would be a fabricated
    value, while None reads as "unknown".
    """
    try:
        rows = fetch_query("SELECT dbo.LondonNow() AS AsOf")
    except Exception as e:
        logger.warning(f"Could not fetch London time for {context} asOf: {e}")
        return None
    return iso_datetime(rows[0].get('AsOf') if rows else None)


def as_date(value):
    """Normalise a driver value (date, datetime or 'YYYY-MM-DD...' string)
    to a date, or None. The ODBC driver hands DATE columns back as strings
    on this setup, so string input is the common case, not an edge case."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip()[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


def iso_date(value):
    """YYYY-MM-DD, or None. JSON contract format, not a display format."""
    d = as_date(value)
    return d.isoformat() if d else None


def iso_datetime(value):
    """Naive ISO datetime to the second (YYYY-MM-DDTHH:MM:SS), or None.

    SQL Server DATETIME carries milliseconds, which isoformat() would emit
    as a microseconds suffix; the page's contract is whole seconds.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%dT%H:%M:%S')
    if isinstance(value, date):
        return value.isoformat() + 'T00:00:00'
    text = str(value).strip().replace(' ', 'T')
    try:
        return datetime.fromisoformat(text[:19]).strftime('%Y-%m-%dT%H:%M:%S')
    except ValueError:
        return None


def optional_int(value):
    """An id column that may be NULL (a deleted fact's category, an
    achievement's absent one): int, or None rather than a made-up 0."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# The page loads nothing from anywhere but this server: no CDN, no remote
# fonts, no inline script or style. Set on every response (page, static files
# and JSON alike) so no route can forget it.
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
    "form-action 'none'",
])

SECURITY_HEADERS = {
    'Content-Security-Policy': CONTENT_SECURITY_POLICY,
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
}


@app.after_request
def set_security_headers(response):
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    # The page and its files change with the code, not on a schedule. With
    # no Cache-Control the browser guesses a lifetime from Last-Modified and
    # keeps running old scripts after an update; no-cache makes it revalidate
    # every time, which costs a 304 for an unchanged file.
    if request.path == '/' or request.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-cache'
    return response


@app.route('/')
@csrf.exempt  # A GET page; CSRFProtect only guards unsafe methods anyway
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def index():
    """The analytics page. Its files are served from /static/ by Flask's
    default static route."""
    return render_template('index.html')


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
    today = london_today('Today')

    window_days = 14
    window_start = today - timedelta(days=window_days - 1)

    def one(query, params=None, default=None):
        """First row, or `default` when the query legitimately returns none.

        A DRIVER ERROR is deliberately NOT swallowed. Returning {} on failure
        meant a transient error on GamificationProfile rendered "Level 1 -
        0 / 100 XP" as though it were real data, with nothing to tell the
        reader it was fiction. Letting it propagate 500s the route, so a
        client can show an error state instead of invented numbers. An empty
        result set is a fact; a failed query is not.
        """
        rows = fetch_query(query, params)
        return rows[0] if rows else (default or {})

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

    # Lifetime totals. The Today view leads on these because the short-window
    # figures above are legitimately zero on a day with no reviews yet, and a
    # header of three zeroes reads as "nothing here" rather than "not today".
    # Scoped by CreatedBy like every other Facts query (see calculate_review_streak).
    totals = one("""
        SELECT COUNT(*) as TotalFacts
        FROM Facts f
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
    """, (profile_id, profile_id))

    # Deliberately NOT filtered on rl.FactID IS NOT NULL: this is an aggregate
    # total, and a review of a fact later deleted still happened. See the
    # deleted-fact policy in CLAUDE.md - ranking tables filter, totals do not.
    review_total = one("""
        SELECT COUNT(*) as TotalReviews
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
    """, (profile_id,))

    # Whole-collection shape, for the Today view's Collection panel. Sorted
    # descending and read as a share of TotalFacts above, so the six-colour
    # ramp cap still holds: the client draws the top six and folds the rest
    # into a single remainder segment rather than inventing a seventh colour.
    collection_rows = fetch_query("""
        SELECT c.CategoryName, COUNT(*) as Facts
        FROM Facts f
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
        GROUP BY c.CategoryName
        ORDER BY COUNT(*) DESC
    """, (profile_id, profile_id)) or []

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
            f.Content, f.QuestionsRefreshCountdown, c.CategoryName, c.CategoryID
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
    # level_progress is the module-level helper shared across the per-view endpoints.
    progress = level_progress(xp, level)
    xp_into = int(progress.get('xp_into_level', 0) or 0)
    xp_for = int(progress.get('next_level_requirement', 0) or 0)

    return jsonify({
        'asOf': london_now('Today'),
        'kpis': {
            'streak': int(review_streak.get('current_streak', 0) or 0),
            'longestStreak': int(review_streak.get('longest_streak', 0) or 0),
            'viewedToday': int((viewed_today or {}).get('ViewedTodayCount', 0) or 0),
            'known': int((known or {}).get('KnownCount', 0) or 0),
            'totalFacts': int((totals or {}).get('TotalFacts', 0) or 0),
            'totalReviews': int((review_total or {}).get('TotalReviews', 0) or 0),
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
                'categoryId': optional_int(r.get('CategoryID')),
                'countdown': int(r.get('QuestionsRefreshCountdown') or 0),
            } for r in due
        ],
        'collection': [
            {'category': r.get('CategoryName'), 'facts': int(r.get('Facts') or 0)}
            for r in collection_rows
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
                'categoryId': optional_int(r.get('CategoryID')),
            } for r in feed_rows
        ],
    })


PROGRESS_RANGES = {'7d': 7, '30d': 30, '6m': 182, 'all': None}

# A zero-filled series is one point per day, so range=all is bounded by the
# oldest row in the data. A single bad DateAdded (a typo, an import artefact)
# would otherwise emit millions of points and lock the browser. Roughly eight
# years, which no real collection reaches before the chart needs rethinking.
MAX_SERIES_POINTS = 3000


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

    today = london_today('Progress')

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

    # Zero-fill every day in the window rather than emitting only the days
    # that happen to have data. A categorical axis listing just those days
    # draws a January burst and an August trickle evenly spaced, which is a
    # picture of the row order rather than of time. It also retires the
    # "not enough data to plot a trend" special case: one active day inside
    # a filled 30-day window is a perfectly plottable flat line with one step
    # in it, which is the truth.
    #
    # range=all has no fixed start, so it spans the first day with any data
    # through today. A window of unbounded length would be zero-filled from
    # 1900.
    observed = sorted(set(known_by) | set(added_by))
    if start is not None:
        first_day = start
    elif observed:
        first_day = datetime.strptime(observed[0], '%Y-%m-%d').date()
    else:
        first_day = today

    # A pathological DateAdded far in the past would zero-fill millions of
    # points and lock the browser. Cap the series and say so in the payload
    # rather than silently truncating.
    span_days = (today - first_day).days + 1
    truncated = span_days > MAX_SERIES_POINTS
    if truncated:
        first_day = today - timedelta(days=MAX_SERIES_POINTS - 1)
        span_days = MAX_SERIES_POINTS

    # Facts known BEFORE the window opens, so a cumulative line starts from
    # where the collection actually stood rather than from zero every time
    # the range changes.
    prior_rows = fetch_query("""
        SELECT COUNT(*) as Known
        FROM ProfileFacts pf
        INNER JOIN Facts f ON f.FactID = pf.FactID
        INNER JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE pf.ProfileID = ? AND pf.IsEasy = 1
          AND f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
          AND pf.KnownSince IS NOT NULL AND pf.KnownSince < ?
    """, (profile_id, profile_id, profile_id, first_day.strftime('%Y-%m-%d'))) or []
    running = int(prior_rows[0]['Known'] or 0) if prior_rows else 0

    knowledge = []
    for offset in range(span_days):
        day = first_day + timedelta(days=offset)
        key = day.strftime('%Y-%m-%d')
        gained = known_by.get(key, 0)
        running += gained
        knowledge.append({
            'date': key,
            # `known` stays the per-day delta the category table sums; the
            # chart plots `cumulative`, which is what "Knowledge over time"
            # has always claimed to show.
            'known': gained,
            'cumulative': running,
            'added': added_by.get(key, 0),
        })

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
    #
    # Seen = a ProfileFacts row with PersonalReviewCount > 0 (a NULL row from
    # the LEFT JOIN fails the test, so never-touched facts count as unseen).
    # Grouped by CategoryID as well as the name so each row carries its id.
    categories = fetch_query("""
        SELECT
            c.CategoryID,
            c.CategoryName,
            COUNT(DISTINCT f.FactID) as Facts,
            SUM(CASE WHEN pf.IsEasy = 1 THEN 1 ELSE 0 END) as Known,
            SUM(CASE WHEN pf.IsFavorite = 1 THEN 1 ELSE 0 END) as Favourites,
            SUM(COALESCE(pf.PersonalReviewCount, 0)) as Reviews,
            SUM(qc.HasQuestions) as WithQuestions,
            SUM(CASE WHEN pf.PersonalReviewCount > 0 THEN 1 ELSE 0 END) as Seen,
            MAX(pf.LastViewedByUser) as LastReviewed
        FROM Categories c
        LEFT JOIN Facts f ON c.CategoryID = f.CategoryID AND f.CreatedBy = ?
        LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
        OUTER APPLY (
            SELECT CASE WHEN EXISTS (
                    SELECT 1 FROM Questions q WHERE q.FactID = f.FactID
                ) THEN 1 ELSE 0 END as HasQuestions
        ) qc
        WHERE c.CreatedBy = ? AND c.IsActive = 1
        GROUP BY c.CategoryID, c.CategoryName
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

    # The whole grid, locked and unlocked alike (spec 2.2). A LEFT JOIN, not
    # an INNER one: the locked achievements are the point - a grid of only
    # what you already have shows no progress toward anything.
    ach_all = fetch_query("""
        SELECT a.Name, a.Category, a.Threshold, a.RewardXP, au.UnlockDate
        FROM Achievements a
        LEFT JOIN AchievementUnlocks au
               ON au.AchievementID = a.AchievementID AND au.ProfileID = ?
        -- Threshold, not Name: an alphabetical sort on the name orders
        -- these 10, 100, 1000, 10000, 100000, 300, 30000, 5 - a numeric
        -- ladder shuffled into lexical order, which reads as random.
        ORDER BY a.Category, a.Threshold, a.Name
    """, (profile_id,)) or []

    all_achievements = [
        {
            'name': r.get('Name'),
            'category': r.get('Category'),
            'threshold': int(r.get('Threshold') or 0),
            'rewardXp': int(r.get('RewardXP') or 0),
            'at': r.get('UnlockDate'),
            'unlocked': r.get('UnlockDate') is not None,
        } for r in ach_all
    ]

    # Track progress, counted exactly the way
    # gamification.Gamification.get_achievements_with_status() counts
    # ProgressCurrent - replicated here as read-only SQL rather than importing
    # gamification.py, whose profile lookup can INSERT a profile row. known and
    # favorites are live counts over ProfileFacts (unscoped by category, as
    # there); the rest are the lifetime counters on GamificationProfile.
    track_profile = fetch_query("""
        SELECT TotalReviews, TotalAdds, TotalEdits, TotalDeletes,
               CurrentStreak, LastCheckinDate
        FROM GamificationProfile
        WHERE ProfileID = ?
    """, (profile_id,)) or []
    track_facts = fetch_query("""
        SELECT
            SUM(CASE WHEN IsEasy = 1 THEN 1 ELSE 0 END) AS EasyCount,
            SUM(CASE WHEN IsFavorite = 1 THEN 1 ELSE 0 END) AS FavoriteCount
        FROM ProfileFacts
        WHERE ProfileID = ?
    """, (profile_id,)) or []
    gp = track_profile[0] if track_profile else {}
    pf_counts = track_facts[0] if track_facts else {}

    # The stored CurrentStreak is only rewritten by daily_checkin(), which
    # counts a run as alive when the last review day is today or yesterday.
    # Once LastCheckinDate is older than London yesterday the stored value is
    # stale until the next check-in resets it, so report 0 - the value
    # daily_checkin() would write. No check-in ever also means 0.
    last_checkin = as_date(gp.get('LastCheckinDate'))
    streak_current = int(gp.get('CurrentStreak') or 0)
    if last_checkin is None or last_checkin < today - timedelta(days=1):
        streak_current = 0

    track_counters = {
        'reviews': int(gp.get('TotalReviews') or 0),
        'known': int(pf_counts.get('EasyCount') or 0),
        'streak': streak_current,
        'favorites': int(pf_counts.get('FavoriteCount') or 0),
        'edits': int(gp.get('TotalEdits') or 0),
        'deletes': int(gp.get('TotalDeletes') or 0),
        'adds': int(gp.get('TotalAdds') or 0),
    }

    streak = calculate_review_streak(profile_id)

    return jsonify({
        'asOf': london_now('Progress'),
        'range': range_key,
        'streak': {
            'current': int(streak.get('current_streak', 0) or 0),
            'longest': int(streak.get('longest_streak', 0) or 0),
            'lastReview': streak.get('last_review'),
        },
        'knowledge': knowledge,
        # True when the zero-filled series hit MAX_SERIES_POINTS, so the view
        # can say the window was shortened rather than quietly showing less.
        'knowledgeTruncated': truncated,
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
                'id': int(r['CategoryID']) if r.get('CategoryID') is not None else None,
                'seen': int(r.get('Seen') or 0),
                'neverSeen': int(r.get('Facts') or 0) - int(r.get('Seen') or 0),
                'lastReviewed': iso_datetime(r.get('LastReviewed')),
            } for r in categories
        ],
        'heatmap': heatmap,
        'velocity': {'medianDays': median, 'count': len(spans)},
        'achievements': {
            'unlocked': int(ach_unlocked[0]['Unlocked']) if ach_unlocked else 0,
            'total': int(ach_total[0]['Total']) if ach_total else 0,
            'all': all_achievements,
            'recent': [
                {'name': r.get('Name'), 'category': r.get('Category'), 'at': r.get('UnlockDate')}
                for r in ach_recent
            ],
            'tracks': achievement_tracks(all_achievements, track_counters),
        },
    })


# The order the page lists achievement tracks in; any category not named here
# follows, alphabetically.
TRACK_ORDER = ('reviews', 'known', 'streak', 'favorites', 'edits', 'deletes', 'adds')


def achievement_tracks(achievements, counters):
    """One entry per achievement category: progress, tiers unlocked, and the
    next tier - the lowest-threshold one not yet unlocked, or None for all
    three `next*` keys once every tier is unlocked.

    `achievements` is the /api/progress `achievements.all` list (one dict per
    achievement with category/threshold/name/rewardXp/unlocked); `counters`
    maps category -> current count. A category with no counter reports 0,
    as get_achievements_with_status() does.
    """
    by_track = {}
    for a in achievements:
        by_track.setdefault(str(a.get('category') or ''), []).append(a)

    ordered = [t for t in TRACK_ORDER if t in by_track]
    ordered += sorted(t for t in by_track if t not in TRACK_ORDER)

    tracks = []
    for track in ordered:
        tiers = by_track[track]
        locked = [a for a in tiers if not a.get('unlocked')]
        nxt = min(locked, key=lambda a: (a.get('threshold') or 0, a.get('name') or '')) if locked else None
        tracks.append({
            'track': track,
            'current': int(counters.get(track, 0) or 0),
            'unlocked': len(tiers) - len(locked),
            'total': len(tiers),
            'next': nxt['threshold'] if nxt else None,
            'nextName': nxt['name'] if nxt else None,
            'nextRewardXp': nxt['rewardXp'] if nxt else None,
        })
    return tracks


# Correlated subqueries, repeated verbatim in the SELECT list and here. They
# have to match exactly: a sort fragment that computes something subtly
# different from the column it claims to order is a silent lie, so both come
# from these constants rather than being written out twice.
QUESTION_COUNT_SQL = "(SELECT COUNT(*) FROM Questions q WHERE q.FactID = f.FactID)"
# Successful explanation calls only: a failed call cost money but produced no
# explanation, so counting it would overstate how well explained a fact is.
#
# Scoped by ai.ProfileID = f.CreatedBy, NOT pf.ProfileID. ProfileFacts is
# LEFT JOINed, so pf.ProfileID is NULL for any fact the profile has never
# interacted with - and `= NULL` is never true, which would have silently
# reported zero explanations for exactly those facts. f.CreatedBy is the
# owning profile, is never NULL, and needs no bound parameter (a ? here would
# land in the SELECT list, ahead of base_from's parameters in text order, and
# base_from is shared with the COUNT query that has no such placeholder).
EXPLANATION_COUNT_SQL = (
    "(SELECT COUNT(*) FROM AIUsageLogs ai "
    "WHERE ai.FactID = f.FactID AND ai.ProfileID = f.CreatedBy "
    "AND ai.OperationType = 'EXPLANATION' AND ai.Status = 'SUCCESS')"
)

FACT_SORTS = {
    'content': 'f.Content',
    'category': 'c.CategoryName',
    'reviews': 'COALESCE(pf.PersonalReviewCount, 0)',
    # The computed day-count, not the raw date: ascending by date is
    # descending by days-since, which inverts the column header's meaning.
    'daysSince': 'DATEDIFF(day, pf.LastViewedByUser, dbo.LondonNow())',
    'questions': QUESTION_COUNT_SQL,
    'explanations': EXPLANATION_COUNT_SQL,
    'refreshIn': 'COALESCE(f.QuestionsRefreshCountdown, 0)',
}
FACT_STATUSES = ('all', 'known', 'favorite', 'unseen')

# The question-coverage axis, orthogonal to FACT_STATUSES: a fact can be known
# AND have no questions. Spec 2.3 asks for a coverage filter and for "recently
# refreshed" to become one; both are about the same thing (the fact's question
# set), so they share one control rather than sprouting two.
FACT_COVERAGE = ('all', 'covered', 'uncovered', 'recent', 'due')

# QuestionsRefreshCountdown starts at 50 and decrements once per review; at 0
# the questions are regenerated and it resets to 50 (schema_definitions.md).
QUESTIONS_REFRESH_START = 50

# "Due for refresh" is the countdown, which is exactly what it measures:
# reviews remaining before regeneration. Same number the Today view's Due
# panel shows, so the two agree by construction.
REFRESH_DUE_MAX = 10

# "Recently refreshed" is deliberately NOT the countdown. A high countdown
# means "few reviews since the questions were last generated" - but it also
# means "never refreshed at all", because a brand new fact starts at 50 too.
# On live data the countdown-based version matched 785 of 795 facts, which is
# not a filter. Questions.GeneratedAt records when generation actually
# happened, so that is what this asks about (7 of 795 on the same data).
REFRESH_RECENT_DAYS = 30

# Backslash, as a one-character string. LIKE patterns declare it via
# ESCAPE so a literal %, _ or [ in a search term stays literal.
ESCAPE_CHAR = '\\'

FACTS_PAGE_SIZE = 20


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

    coverage = (request.args.get('coverage') or 'all').strip()
    if coverage not in FACT_COVERAGE:
        coverage = 'all'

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
        # ESCAPE, and the term escaped to match. Without this a search for
        # "100%" matches every fact (the % is a wildcard) and "_" matches any
        # single character - the user's literal text silently became a pattern.
        # The escape character itself must be escaped first, or escaping the
        # wildcards would double-escape it.
        escaped = (search.replace(ESCAPE_CHAR, ESCAPE_CHAR * 2)
                         .replace('%', ESCAPE_CHAR + '%')
                         .replace('_', ESCAPE_CHAR + '_')
                         .replace('[', ESCAPE_CHAR + '['))
        where.append("f.Content LIKE ? ESCAPE '" + ESCAPE_CHAR + "'")
        params.append('%' + escaped + '%')
    if category:
        where.append("c.CategoryName = ?")
        params.append(category)
    if status == 'known':
        where.append("COALESCE(pf.IsEasy, 0) = 1")
    elif status == 'favorite':
        where.append("COALESCE(pf.IsFavorite, 0) = 1")
    elif status == 'unseen':
        where.append("COALESCE(pf.PersonalReviewCount, 0) = 0")

    if coverage == 'covered':
        where.append("EXISTS (SELECT 1 FROM Questions q WHERE q.FactID = f.FactID)")
    elif coverage == 'uncovered':
        where.append("NOT EXISTS (SELECT 1 FROM Questions q WHERE q.FactID = f.FactID)")
    elif coverage == 'recent':
        where.append(
            "EXISTS (SELECT 1 FROM Questions q WHERE q.FactID = f.FactID "
            "AND q.GeneratedAt >= DATEADD(day, -?, dbo.LondonNow()))"
        )
        params.append(REFRESH_RECENT_DAYS)
    elif coverage == 'due':
        where.append("COALESCE(f.QuestionsRefreshCountdown, 0) <= ?")
        params.append(REFRESH_DUE_MAX)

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
            {QUESTION_COUNT_SQL} AS Questions,
            {EXPLANATION_COUNT_SQL} AS Explanations,
            COALESCE(f.QuestionsRefreshCountdown, 0) AS RefreshIn,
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
                'explanations': int(r.get('Explanations') or 0),
                'refreshIn': int(r.get('RefreshIn') or 0),
                'daysSince': r.get('DaysSince'),
            } for r in rows
        ],
        'total': total,
        'page': page,
        'pageSize': FACTS_PAGE_SIZE,
        'sort': sort_key,
        'dir': direction,
        'status': status,
        'coverage': coverage,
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
            -- COUNT(rl.FactID), not COUNT(rl.FactLogID): the FactLogID form
            -- counts rows whose fact has since been deleted, while the
            -- DISTINCT count above already excludes them (COUNT ignores
            -- NULLs). One row of this table was reporting more views than
            -- unique facts on that basis alone. Sessions is a ranking/audit
            -- table, so per the deleted-fact policy both exclude ghosts.
            COUNT(rl.FactID) as TotalReviews,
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

    # Lifetime summary over EVERY session, not just the TOP_N_SESSIONS rows
    # above, so the totals stay right after the 100th session. Same session
    # filter, duration column and unique-facts definition as the rows, so a
    # summary and a row can never disagree about what a session's length or
    # fact count is.
    all_sessions = fetch_query("""
        SELECT
            s.DurationSeconds,
            COUNT(DISTINCT rl.FactID) as UniqueFactsReviewed
        FROM ReviewSessions s
        LEFT JOIN FactLogs rl ON s.SessionID = rl.SessionID
            AND (rl.Action IS NULL OR rl.Action = 'view')
            AND COALESCE(rl.TimedOut, 0) = 0
        WHERE s.DurationSeconds IS NOT NULL
          AND s.ProfileID = ?
        GROUP BY s.SessionID, s.DurationSeconds
    """, (profile_id,)) or []

    return jsonify({
        'asOf': london_now('sessions'),
        'summary': session_summary(all_sessions),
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


def session_summary(sessions):
    """Count, total, medians and longest over a list of session rows
    (DurationSeconds, UniqueFactsReviewed). With no sessions the count is 0
    and every other figure is None: a median of nothing is undefined, not 0.
    """
    durations = [int(r.get('DurationSeconds') or 0) for r in sessions]
    facts = [int(r.get('UniqueFactsReviewed') or 0) for r in sessions]
    if not durations:
        return {'count': 0, 'totalSeconds': None, 'medianSeconds': None,
                'medianFacts': None, 'longestSeconds': None}
    return {
        'count': len(durations),
        'totalSeconds': sum(durations),
        'medianSeconds': statistics.median(durations),
        'medianFacts': statistics.median(facts),
        'longestSeconds': max(durations),
    }


TIMING_WINDOW_DAYS = 30


@app.route('/api/explore/timing')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def explore_timing():
    """Merges six old timing charts plus Action Breakdown, Session Actions,
    and the two question timelines into one payload."""
    profile_id = get_default_profile_id()

    # Shared by the average and the median below, so medianSeconds is taken
    # over exactly the rows avgSeconds averages.
    category_reading_from = """
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        JOIN Facts f ON f.FactID = rl.FactID
        JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE rl.FactReadingTime > 0
          AND COALESCE(rl.TimedOut, 0) = 0
          AND c.IsActive = 1
          AND rs.ProfileID = ?
    """

    category_rows = fetch_query(f"""
        SELECT
            c.CategoryID,
            c.CategoryName,
            AVG(CAST(rl.FactReadingTime AS FLOAT)) as AvgSeconds,
            COUNT(*) as Samples
        {category_reading_from}
        GROUP BY c.CategoryID, c.CategoryName
        ORDER BY AVG(CAST(rl.FactReadingTime AS FLOAT)) DESC
    """, (profile_id,)) or []

    # One row per (category, distinct reading time) with its frequency; the
    # median is taken in Python from these counts.
    category_spread_rows = fetch_query(f"""
        SELECT c.CategoryName, rl.FactReadingTime as Seconds, COUNT(*) as N
        {category_reading_from}
        GROUP BY c.CategoryName, rl.FactReadingTime
    """, (profile_id,)) or []
    category_counts = {}
    for r in category_spread_rows:
        category_counts.setdefault(r.get('CategoryName'), []).append(
            (r.get('Seconds'), r.get('N')))

    # Lifetime spread of per-view reading time: the fact_reading filter below
    # plus the TimedOut exclusion (a timed-out view's duration is the idle
    # timeout, not reading). Grouped by distinct value, binned in Python.
    spread_rows = fetch_query("""
        SELECT rl.FactReadingTime as Seconds, COUNT(*) as N
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE rl.FactReadingTime > 0
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
        GROUP BY rl.FactReadingTime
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
    today = london_today('timing')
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
                'id': optional_int(r.get('CategoryID')),
                'category': r.get('CategoryName'),
                'avgSeconds': float(r.get('AvgSeconds') or 0),
                'samples': int(r.get('Samples') or 0),
                'medianSeconds': median_of_counts(category_counts.get(r.get('CategoryName'), [])),
            } for r in category_rows
        ],
        'readingSpread': reading_spread(spread_rows),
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


# Bin edges for readingSpread, in seconds. Bins are half-open [from, to): a
# 2-second view lands in the 2-4 bin. The last bin, from the last edge, is
# open-ended (to = None).
READING_SPREAD_EDGES = (0, 2, 4, 6, 8, 10, 15, 20, 30, 60)


def median_of_counts(value_counts):
    """Median of a multiset given as (value, count) pairs, as a float, or
    None when it is empty. Same result as statistics.median over the
    expanded values (the mean of the middle two for an even total)."""
    values = []
    for value, count in value_counts:
        if value is None:
            continue
        values.extend([value] * int(count or 0))
    return float(statistics.median(values)) if values else None


def reading_spread(rows):
    """Histogram of reading times from rows of (Seconds, N): fixed bins at
    READING_SPREAD_EDGES, plus the median and sample count over the same rows.
    Every bin is always present, zero-filled, so the axis never shifts."""
    edges = READING_SPREAD_EDGES
    bins = [{'from': lo, 'to': hi, 'count': 0} for lo, hi in zip(edges, edges[1:])]
    bins.append({'from': edges[-1], 'to': None, 'count': 0})

    pairs = []
    for r in rows:
        seconds, count = r.get('Seconds'), int(r.get('N') or 0)
        if seconds is None or count <= 0:
            continue
        pairs.append((seconds, count))
        for b in bins:
            if seconds >= b['from'] and (b['to'] is None or seconds < b['to']):
                b['count'] += count
                break

    return {
        'bins': bins,
        'median': median_of_counts(pairs),
        'samples': sum(count for _, count in pairs),
    }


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

    today = london_today('AI')

    start = None if days is None else today - timedelta(days=days - 1)
    start_str = start.strftime('%Y-%m-%d') if start else '1900-01-01'

    def one(query, params=None, default=None):
        """First row, or `default` when the query legitimately returns none.

        A DRIVER ERROR is deliberately NOT swallowed. Returning {} on failure
        meant a transient error on GamificationProfile rendered "Level 1 -
        0 / 100 XP" as though it were real data, with nothing to tell the
        reader it was fiction. Letting it propagate 500s the route, so a
        client can show an error state instead of invented numbers. An empty
        result set is a fact; a failed query is not.
        """
        rows = fetch_query(query, params)
        return rows[0] if rows else (default or {})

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
            COALESCE(SUM(TotalTokens), 0) as TotalTokens,
            AVG(CAST(LatencyMs AS FLOAT)) as AvgLatency,
            SUM(CASE WHEN Status = 'SUCCESS' THEN 1 ELSE 0 END) as Successes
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

    # Same window and NULL-FactID-inclusive aggregation as byProvider, split
    # one level finer: one provider routes several model ids.
    model_rows = fetch_query("""
        SELECT
            COALESCE(ModelName, 'Unknown') as ModelName,
            COALESCE(Provider, 'Unknown') as Provider,
            COUNT(*) as CallCount,
            COALESCE(SUM(Cost), 0) as TotalCost,
            AVG(CAST(LatencyMs AS FLOAT)) as AvgLatency
        FROM AIUsageLogs
        WHERE ProfileID = ? AND CreatedAt >= ?
        GROUP BY ModelName, Provider
        ORDER BY COUNT(*) DESC, COALESCE(ModelName, 'Unknown')
    """, (profile_id, start_str)) or []

    # Lifetime, ignoring `range`: spend by calendar month (CreatedAt is London
    # time, so the month boundary is London's). Cost is the stored per-call
    # figure, never re-estimated.
    monthly_rows = fetch_query("""
        SELECT
            CONVERT(varchar(7), CreatedAt, 23) as Month,
            COUNT(*) as Calls,
            COALESCE(SUM(Cost), 0) as TotalCost
        FROM AIUsageLogs
        WHERE ProfileID = ?
        GROUP BY CONVERT(varchar(7), CreatedAt, 23)
        ORDER BY CONVERT(varchar(7), CreatedAt, 23)
    """, (profile_id,)) or []

    # Lifetime question figures. Questions has no ProfileID, so it is scoped
    # through the owning fact (f.CreatedBy), as explore_timing does; its rows
    # cascade-delete with the fact, so there are no ghost rows to include or
    # exclude. "Never shown" is a LEFT JOIN against the profile's distinct
    # shown question ids rather than a NOT EXISTS inside SUM, which SQL
    # Server rejects (error 130, see progress_data).
    question_totals = one("""
        SELECT
            COUNT(*) as Generated,
            COUNT(DISTINCT q.FactID) as FactsCovered,
            SUM(CASE WHEN shown.QuestionID IS NULL THEN 1 ELSE 0 END) as NeverShown
        FROM Questions q
        JOIN Facts f ON f.FactID = q.FactID
        LEFT JOIN (
            SELECT DISTINCT ql.QuestionID
            FROM QuestionLogs ql
            WHERE ql.ProfileID = ?
        ) shown ON shown.QuestionID = q.QuestionID
        WHERE f.CreatedBy = ? AND q.Status = 'SUCCESS'
    """, (profile_id, profile_id))

    # Reading time averages only positive durations, the same rule as
    # explore_timing's question reading tile, so the two figures agree.
    question_logs = one("""
        SELECT
            COUNT(*) as Shown,
            AVG(CASE WHEN QuestionReadingDurationSec > 0
                     THEN CAST(QuestionReadingDurationSec AS FLOAT) END) as AvgReadSeconds
        FROM QuestionLogs
        WHERE ProfileID = ?
    """, (profile_id,))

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
    avg_read = (question_logs or {}).get('AvgReadSeconds')

    return jsonify({
        'asOf': london_now('AI'),
        'range': range_key,
        # The currency the widget stamps on every AIUsageLogs row
        # (CurrencyCode), from the same config value.
        'currency': config.AI_PRICING.get('currency', 'USD') or 'USD',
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
                'avgLatencyMs': float(r['AvgLatency']) if r.get('AvgLatency') is not None else None,
                'successes': int(r.get('Successes') or 0),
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
        'byModel': [
            {
                'model': r.get('ModelName'),
                'provider': r.get('Provider'),
                'calls': int(r.get('CallCount') or 0),
                'cost': float(r.get('TotalCost') or 0),
                'avgLatencyMs': float(r['AvgLatency']) if r.get('AvgLatency') is not None else None,
            } for r in model_rows
        ],
        'monthly': [
            {
                'month': r.get('Month'),
                'calls': int(r.get('Calls') or 0),
                'cost': float(r.get('TotalCost') or 0),
            } for r in monthly_rows
        ],
        'questions': {
            'generated': int((question_totals or {}).get('Generated') or 0),
            'factsCovered': int((question_totals or {}).get('FactsCovered') or 0),
            'shown': int((question_logs or {}).get('Shown') or 0),
            'neverShown': int((question_totals or {}).get('NeverShown') or 0),
            'avgReadSeconds': float(avg_read) if avg_read is not None else None,
        },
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
        return {'current_streak': 0, 'longest_streak': 0, 'last_review': None,
                'longest_start': None, 'longest_end': None}

    # Coerce DB values to date objects
    def to_date(val):
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, date):
            return val
        # Fallback: assume ISO-like string
        return datetime.strptime(str(val), '%Y-%m-%d').date()

    ordered_dates = [to_date(row['ReviewDate']) for row in review_dates]

    # Use SQL's Europe/London date so "today" matches LastCheckinDate /
    # FactLogs.ReviewDate (both populated from dbo.LondonNow()). This was the
    # fifth hand-rolled copy of that lookup; london_today() is the one place
    # it lives now, and it does the same driver-shape normalisation to_date
    # does above.
    today = london_today('review streak')
    yesterday = today - timedelta(days=1)

    # Longest run in the same log data. Previously this read the check-in
    # high-water mark column on GamificationProfile, which meant current and
    # longest counted different things in one tile.
    #
    # The run's first and last day ride along. Only a strictly longer run
    # replaces the recorded one, so when two runs tie the earliest is kept.
    longest = 0
    longest_start = longest_end = None
    run = 0
    run_start = None
    previous = None
    for day in sorted(set(ordered_dates)):
        if previous is not None and (day - previous).days == 1:
            run += 1
        else:
            run = 1
            run_start = day
        if run > longest:
            longest = run
            longest_start, longest_end = run_start, day
        previous = day

    longest_range = {
        'longest_start': longest_start.isoformat() if longest_start else None,
        'longest_end': longest_end.isoformat() if longest_end else None,
    }

    # Determine starting day for streak (today or yesterday)
    start = ordered_dates[0]
    if start not in (today, yesterday):
        return {'current_streak': 0, 'longest_streak': longest,
                'last_review': start.isoformat(), **longest_range}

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
        'last_review': last_review,
        **longest_range,
    }


@app.route('/api/history')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def history_data():
    """Every day with at least one review, across all history (no window),
    plus the review streak and its longest run's dates.

    A view is counted exactly as /api/today's totalReviews counts one - same
    joins, same Action and TimedOut filters, same profile scoping through
    ReviewSessions - so sum(days[].views) equals kpis.totalReviews. There is
    deliberately no join to Facts and no FactID filter: this is an aggregate
    total, and a review of a fact since deleted (FactID NULL) still happened.
    ReviewDate is written via dbo.LondonNow(), so its date part is the London
    day.

    Each day also carries `categories`, its views split by category, and the
    payload a `categories` list naming every id that appears. That split is
    for colour, not counting, so it covers live facts only and can sum to
    less than the day's `views`.
    """
    profile_id = get_default_profile_id()
    today = london_today('history')

    day_rows = fetch_query("""
        SELECT
            CONVERT(date, rl.ReviewDate) as ReviewDay,
            COUNT(*) as Views,
            COUNT(DISTINCT rl.SessionID) as Sessions,
            COALESCE(SUM(CAST(rl.FactReadingTime AS BIGINT)), 0) as Seconds
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
        GROUP BY CONVERT(date, rl.ReviewDate)
        ORDER BY CONVERT(date, rl.ReviewDate)
    """, (profile_id,)) or []

    # Which categories each day's views went to, so the page can colour a
    # day by its main category. Not a total, so unlike day_rows it joins
    # Facts: a fact since deleted has no category left to colour by. Its
    # views stay in day_rows' totals above and drop out of this split only.
    split_rows = fetch_query("""
        SELECT
            CONVERT(date, rl.ReviewDate) AS SplitDay,
            c.CategoryID AS SplitCategoryID,
            c.CategoryName AS SplitCategoryName,
            COUNT(*) AS SplitViews
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        JOIN Facts f ON f.FactID = rl.FactID
        JOIN Categories c ON c.CategoryID = f.CategoryID
        WHERE (rl.Action IS NULL OR rl.Action = 'view')
          AND COALESCE(rl.TimedOut, 0) = 0
          AND rs.ProfileID = ?
        GROUP BY CONVERT(date, rl.ReviewDate), c.CategoryID, c.CategoryName
    """, (profile_id,)) or []

    split = {}
    names = {}
    for r in split_rows:
        day = iso_date(r.get('SplitDay'))
        category_id = optional_int(r.get('SplitCategoryID'))
        views = int(r.get('SplitViews') or 0)
        if day is None or category_id is None or views <= 0:
            continue
        split.setdefault(day, []).append([category_id, views])
        names[category_id] = r.get('SplitCategoryName')

    days = []
    for r in day_rows:
        day = iso_date(r.get('ReviewDay'))
        if day is None:
            continue
        days.append({
            'date': day,
            'views': int(r.get('Views') or 0),
            'sessions': int(r.get('Sessions') or 0),
            'seconds': int(r.get('Seconds') or 0),
            # [categoryId, views] pairs, most viewed first; ties by id so
            # the main category of a day never flips between loads.
            'categories': sorted(split.get(day, []), key=lambda p: (-p[1], p[0])),
        })
    days.sort(key=lambda d: d['date'])

    streak = calculate_review_streak(profile_id)

    return jsonify({
        'asOf': london_now('history'),
        'today': today.isoformat(),
        'firstDay': days[0]['date'] if days else None,
        'lastDay': days[-1]['date'] if days else None,
        'days': days,
        'categories': [{'id': i, 'name': names[i]} for i in sorted(names)],
        'streak': {
            'current': int(streak.get('current_streak', 0) or 0),
            'longest': int(streak.get('longest_streak', 0) or 0),
            'longestStart': streak.get('longest_start'),
            'longestEnd': streak.get('longest_end'),
            'lastReview': streak.get('last_review'),
        },
    })


# Display order of a fact's state within its category on the wall chart.
COLLECTION_STATE_ORDER = {'known': 0, 'seen': 1, 'unseen': 2}

COLLECTION_TEXT_CHARS = 140


def fact_state(is_known, reviews):
    """'known' if marked known, else 'seen' if reviewed at least once, else
    'unseen'. Known wins even at zero reviews: the flag is the user's own
    statement, and the review counter only counts views."""
    if is_known:
        return 'known'
    if int(reviews or 0) > 0:
        return 'seen'
    return 'unseen'


@app.route('/api/collection')
@csrf.exempt  # Exempt from CSRF (read-only endpoint)
@limiter.limit(f"{config.ANALYTICS_CONFIG['rate_limit_per_second']}/second")
def collection_data():
    """One short row per fact, for the wall chart, plus the categories.

    Scoped like /api/explore/facts and /api/progress's category query
    (f.CreatedBy, c.CreatedBy, c.IsActive) so per-category counts here match
    the facts/seen/neverSeen columns there. The question count reuses
    QUESTION_COUNT_SQL, the same correlated count explore/facts shows, and
    runs inside the one query - no per-fact round trips.
    """
    profile_id = get_default_profile_id()

    categories = fetch_query("""
        SELECT c.CategoryID, c.CategoryName
        FROM Categories c
        WHERE c.CreatedBy = ? AND c.IsActive = 1
        ORDER BY c.CategoryID
    """, (profile_id,)) or []

    rows = fetch_query(f"""
        SELECT
            f.FactID,
            f.CategoryID,
            COALESCE(pf.IsEasy, 0) AS IsKnown,
            COALESCE(pf.PersonalReviewCount, 0) AS Reviews,
            COALESCE(pf.IsFavorite, 0) AS IsFavorite,
            pf.LastViewedByUser AS LastSeen,
            {QUESTION_COUNT_SQL} AS Questions,
            LEFT(f.Content, {COLLECTION_TEXT_CHARS}) AS FactText
        FROM Facts f
        JOIN Categories c ON f.CategoryID = c.CategoryID
        LEFT JOIN ProfileFacts pf ON pf.FactID = f.FactID AND pf.ProfileID = ?
        WHERE f.CreatedBy = ? AND c.CreatedBy = ? AND c.IsActive = 1
    """, (profile_id, profile_id, profile_id)) or []

    facts = []
    for r in rows:
        reviews = int(r.get('Reviews') or 0)
        facts.append({
            'id': int(r.get('FactID') or 0),
            'categoryId': int(r.get('CategoryID') or 0),
            'state': fact_state(bool(r.get('IsKnown')), reviews),
            'reviews': reviews,
            'favourite': bool(r.get('IsFavorite')),
            'lastSeen': iso_datetime(r.get('LastSeen')),
            'questions': int(r.get('Questions') or 0),
            'text': r.get('FactText'),
        })

    # Sorted here rather than in SQL so the order is computed from the very
    # same `state` the payload reports - two derivations could disagree.
    facts.sort(key=lambda f: (f['categoryId'], COLLECTION_STATE_ORDER[f['state']],
                              -f['reviews'], f['id']))

    # Adds, edits and deletions, newest first. A record of what happened, so
    # deleted facts stay in it and read from the content snapshot taken when
    # the row was written (the deleted-fact policy's feed exception).
    change_rows = fetch_query(f"""
        SELECT TOP {TOP_N_REVIEWS}
            rl.ReviewDate AS EventAt,
            rl.Action,
            COALESCE(f.Content, rl.FactContentSnapshot, 'Deleted fact') AS Title,
            COALESCE(c.CategoryName, '') AS Category,
            CASE WHEN f.FactID IS NULL THEN 1 ELSE 0 END AS IsGone
        FROM FactLogs rl
        JOIN ReviewSessions rs ON rs.SessionID = rl.SessionID
        LEFT JOIN Facts f ON f.FactID = rl.FactID
        LEFT JOIN Categories c
               ON c.CategoryID = COALESCE(f.CategoryID, rl.CategoryIDSnapshot)
        WHERE rs.ProfileID = ?
          AND rl.Action IN ('add', 'edit', 'delete')
        ORDER BY rl.ReviewDate DESC
    """, (profile_id,)) or []

    return jsonify({
        'asOf': london_now('collection'),
        'categories': [
            {'id': int(r.get('CategoryID') or 0), 'name': r.get('CategoryName')}
            for r in categories
        ],
        'facts': facts,
        'changes': [
            {
                'at': iso_datetime(r.get('EventAt')),
                'type': r.get('Action'),
                'text': r.get('Title'),
                'category': r.get('Category'),
                'gone': bool(r.get('IsGone')),
            } for r in change_rows
        ],
    })


if __name__ == '__main__':
    # Use environment variable for debug mode (default: False for production safety)
    import os
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 'yes')
    app.run(debug=debug_mode)
