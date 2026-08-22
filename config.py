# config.py
import os

import tokens_generated
import logging
from logging.handlers import RotatingFileHandler

def _get_float_env(var_name: str, default: str = "0") -> float:
    """Safely parse a float from environment variables."""
    try:
        return float(os.environ.get(var_name, default))
    except (ValueError, TypeError) as e:
        # Log at debug level since this is expected for invalid env vars
        logger = logging.getLogger('factdari.config')
        logger.debug(f"Could not parse {var_name} as float, using default: {e}")
        try:
            return float(default)
        except (ValueError, TypeError):
            return 0.0

def _get_bool_env(var_name: str, default: str = "false") -> bool:
    """Parse a boolean from environment variables (1/true/yes/on are truthy)."""
    return os.environ.get(var_name, default).strip().lower() in ("1", "true", "yes", "on")

def _get_int_list_env(var_name: str, default_csv: str) -> list:
    """Parse a comma-separated list of ints from env, with a safe fallback."""
    raw = os.environ.get(var_name, default_csv)
    values = []
    for part in (raw or '').split(','):
        part = part.strip()
        if not part:
            continue
        try:
            values.append(int(part))
        except (ValueError, TypeError) as e:
            logger = logging.getLogger('factdari.config')
            logger.debug(f"Could not parse {var_name} as int list, using default: {e}")
            return [int(p.strip()) for p in default_csv.split(',') if p.strip()]
    if values:
        return values
    return [int(p.strip()) for p in default_csv.split(',') if p.strip()]

# Base directory where the application is installed
# Use environment variable if provided, otherwise use relative path
BASE_DIR = os.environ.get('FACTDARI_BASE_DIR', os.path.dirname(os.path.abspath(__file__)))

# Resource paths - allow override via environment variables
RESOURCES_DIR = os.environ.get('FACTDARI_RESOURCES_DIR', os.path.join(BASE_DIR, "Resources"))
ICONS_DIR = os.environ.get('FACTDARI_ICONS_DIR', os.path.join(RESOURCES_DIR, "application_icons"))


# Database configuration
DB_CONFIG = {
    'server': os.environ.get('FACTDARI_DB_SERVER', 'localhost\\SQLEXPRESS'),
    'database': os.environ.get('FACTDARI_DB_NAME', 'FactDari'),
    'trusted_connection': os.environ.get('FACTDARI_DB_TRUSTED', 'yes'),
    # Optional ODBC driver override. Examples: 'ODBC Driver 18 for SQL Server', 'ODBC Driver 17 for SQL Server'
    'driver': os.environ.get('FACTDARI_DB_DRIVER', 'SQL Server'),
    # Optional security toggles (useful with ODBC 18 where Encrypt defaults to yes)
    # Set FACTDARI_DB_ENCRYPT to 'yes'/'no' to force Encrypt parameter
    # Set FACTDARI_DB_TRUST_CERT to 'yes'/'no' to force TrustServerCertificate
    'encrypt': os.environ.get('FACTDARI_DB_ENCRYPT', ''),
    'trust_server_certificate': os.environ.get('FACTDARI_DB_TRUST_CERT', ''),
}

# Idle timeout behavior (inactivity)
# Seconds before considering the user idle (default: 300s = 5 minutes)
IDLE_TIMEOUT_SECONDS = int(os.environ.get('FACTDARI_IDLE_TIMEOUT_SECONDS', '300'))
# If true, also end the session when idle; otherwise just finalize current view
IDLE_END_SESSION = os.environ.get('FACTDARI_IDLE_END_SESSION', 'true').lower() in ('1', 'true', 'yes', 'y')
# If true, auto-navigate to Home on idle timeout (only if ending session)
IDLE_NAVIGATE_HOME = os.environ.get('FACTDARI_IDLE_NAVIGATE_HOME', 'true').lower() in ('1', 'true', 'yes', 'y')

# XP rewards and tuning (can be overridden via env vars)
XP_CONFIG = {
    # Base XP for review and time-based bonus
    'review_base_xp': int(os.environ.get('FACTDARI_XP_REVIEW_BASE', '1')),
    # Bonus XP: +1 for each N seconds after grace
    'review_bonus_step_seconds': int(os.environ.get('FACTDARI_XP_REVIEW_BONUS_STEP_SECONDS', '5')),
    # Grace before timing bonus starts
    'review_grace_seconds': int(os.environ.get('FACTDARI_XP_REVIEW_GRACE_SECONDS', '2')),
    # Max bonus increments added to base
    'review_bonus_cap': int(os.environ.get('FACTDARI_XP_REVIEW_BONUS_CAP', '5')),

    # Action XP
    'xp_favorite': int(os.environ.get('FACTDARI_XP_FAVORITE', '1')),
    'xp_known': int(os.environ.get('FACTDARI_XP_KNOWN', '10')),
    'xp_add': int(os.environ.get('FACTDARI_XP_ADD', '2')),
    'xp_edit': int(os.environ.get('FACTDARI_XP_EDIT', '1')),
    'xp_delete': int(os.environ.get('FACTDARI_XP_DELETE', '0')),

    # Daily check-in for streaks
    'xp_daily_checkin': int(os.environ.get('FACTDARI_XP_DAILY_CHECKIN', '2')),
}

# UI Configuration
UI_CONFIG = {
    # Window dimensions
    'window_width': 540,
    'window_height': 380,
    'window_static_pos': "-1927+7",
    'popup_position': "-1923+400",
    'popup_add_card_size': "496x400",
    'popup_edit_card_size': "496x520",
    'popup_categories_size': "400x520",
    'popup_info_size': "420x560",
    # Dedicated width for the Achievements popup (slightly wider)
    'popup_achievements_size': os.environ.get('FACTDARI_POPUP_ACHIEVEMENTS_SIZE', "518x480"),
    'popup_confirm_size': "360x180",
    'popup_rename_size': "420x200",
    'corner_radius': 0,   # Swiss: flat, separation by rules not radii
    'window_opacity_default': _get_float_env('FACTDARI_WINDOW_OPACITY_DEFAULT', '0.9'),
    'window_opacity_focus': _get_float_env('FACTDARI_WINDOW_OPACITY_FOCUS', '1.0'),
    'window_opacity_blur': _get_float_env('FACTDARI_WINDOW_OPACITY_BLUR', '0.7'),
    'tooltip_delay_ms': int(os.environ.get('FACTDARI_TOOLTIP_DELAY_MS', '400')),
    'status_clear_delay_ms': int(os.environ.get('FACTDARI_STATUS_CLEAR_DELAY_MS', '3000')),
    'ui_update_initial_delay_ms': int(os.environ.get('FACTDARI_UI_UPDATE_INITIAL_DELAY_MS', '250')),
    'ui_update_interval_ms': int(os.environ.get('FACTDARI_UI_UPDATE_INTERVAL_MS', '100')),
    
    # Colors - semantic roles from tokens_generated.DARK (the widget is dark-only).
    # The UI_CONFIG key names are deliberately stable: factdari.py reads
    # UI_CONFIG['ground'], ['ink'], ['rule'] and friends directly.
    # Env overrides are kept so a colour can be tuned without a code change.
    'ground': os.environ.get('FACTDARI_COLOR_GROUND', tokens_generated.DARK['bg']),
    'surface': os.environ.get('FACTDARI_COLOR_SURFACE', tokens_generated.DARK['surface']),
    'surface_sunken': os.environ.get('FACTDARI_COLOR_SURFACE_SUNKEN', tokens_generated.DARK['surface_sunken']),
    'ink': os.environ.get('FACTDARI_COLOR_INK', tokens_generated.DARK['text']),
    'ink_muted': os.environ.get('FACTDARI_COLOR_INK_MUTED', tokens_generated.DARK['text_muted']),
    'rule': os.environ.get('FACTDARI_COLOR_RULE', tokens_generated.DARK['border']),
    'accent': os.environ.get('FACTDARI_COLOR_ACCENT', tokens_generated.DARK['accent']),
    'success': os.environ.get('FACTDARI_COLOR_SUCCESS', tokens_generated.DARK['success']),
    'warning': os.environ.get('FACTDARI_COLOR_WARNING', tokens_generated.DARK['warning']),
    'danger': os.environ.get('FACTDARI_COLOR_DANGER', tokens_generated.DARK['danger']),
    # Text that sits ON a filled control. UI_CONFIG['ink'] is for text on the
    # ground/surface; on a filled accent/success/danger/warning button it
    # measures 2.05-2.73:1, below AA. See spec 7.1.
    'on_fill': os.environ.get('FACTDARI_COLOR_ON_FILL', tokens_generated.DARK['accent_ink']),

    # Fonts - tkinter can only use locally installed faces.
    'font_family': tokens_generated.FONTS['widget']['ui'],
    'font_family_mono': tokens_generated.FONTS['widget']['mono'],
    'title_font_size': tokens_generated.WIDGET_TYPE['title'],
    'normal_font_size': tokens_generated.WIDGET_TYPE['normal'],
    'small_font_size': tokens_generated.WIDGET_TYPE['small'],
    'large_font_size': tokens_generated.WIDGET_TYPE['large'],
    'stats_font_size': tokens_generated.WIDGET_TYPE['stats'],
}


# AI pricing/configuration (used for cost estimation and logging)
AI_PRICING = {
    'provider': os.environ.get('FACTDARI_AI_PROVIDER', 'openrouter'),
    'model': os.environ.get('FACTDARI_AI_MODEL', 'deepseek/deepseek-v4-pro'),
    # Fallback prices ONLY. The real billed amount comes back as usage.cost on every
    # OpenRouter response and is what gets logged; these are used solely when a response
    # omits it. OpenRouter routes one model id to different upstream providers, so the
    # effective rate varies per call and no static price can be exact.
    # Defaults per 1M tokens (DeepSeek V4 Pro list price): $1.60 input, $3.20 output.
    'prompt_cost_per_1k': _get_float_env('FACTDARI_AI_PROMPT_COST_PER_1K', '0.0016'),
    'completion_cost_per_1k': _get_float_env('FACTDARI_AI_COMPLETION_COST_PER_1K', '0.0032'),
    'currency': os.environ.get('FACTDARI_AI_CURRENCY', 'USD'),
}

AI_REQUEST_CONFIG = {
    'endpoint': os.environ.get('FACTDARI_AI_ENDPOINT', 'https://openrouter.ai/api/v1/chat/completions'),
    'timeout_seconds': int(os.environ.get('FACTDARI_AI_TIMEOUT_SECONDS', '30')),
    'explanation_max_tokens': int(os.environ.get('FACTDARI_AI_EXPLANATION_MAX_TOKENS', '800')),
    'explanation_temperature': _get_float_env('FACTDARI_AI_EXPLANATION_TEMPERATURE', '0.35'),
    'question_max_tokens': int(os.environ.get('FACTDARI_AI_QUESTION_MAX_TOKENS', '400')),
    'question_temperature': _get_float_env('FACTDARI_AI_QUESTION_TEMPERATURE', '0.7'),
    'question_cooldown_seconds': int(os.environ.get('FACTDARI_AI_QUESTION_COOLDOWN_SECONDS', '60')),
    # DeepSeek V4 Pro reasoning toggle. Default off = Non-Think mode (fast, direct,
    # no chain-of-thought). Set FACTDARI_AI_REASONING_ENABLED=true for Think mode.
    'reasoning_enabled': _get_bool_env('FACTDARI_AI_REASONING_ENABLED', 'false'),
    # Optional OpenRouter attribution headers (HTTP-Referer / X-Title). Safe to leave as defaults.
    'referer': os.environ.get('FACTDARI_AI_REFERER', 'https://github.com/gaurav3815/FactDari'),
    'app_title': os.environ.get('FACTDARI_AI_TITLE', 'FactDari'),
}


# Helper functions
def get_icon_path(icon_name):
    """Get path to application icons"""
    return os.path.join(ICONS_DIR, icon_name)

def get_connection_string():
    driver = DB_CONFIG.get('driver', 'SQL Server')
    parts = [
        "DRIVER={" + driver + "};",
        f"SERVER={DB_CONFIG['server']};",
        f"DATABASE={DB_CONFIG['database']};",
        f"Trusted_Connection={DB_CONFIG['trusted_connection']};",
    ]
    # Append optional security flags if provided (empty values are ignored)
    enc = (DB_CONFIG.get('encrypt') or '').strip()
    if enc:
        parts.append(f"Encrypt={enc};")
    tsc = (DB_CONFIG.get('trust_server_certificate') or '').strip()
    if tsc:
        parts.append(f"TrustServerCertificate={tsc};")
    return "".join(parts)

def get_font(font_type):
    """Get font tuple based on predefined settings.

    The 'stats' role carries counts, levels and timings, so it uses the
    monospace family for tabular figures. Everything else uses the UI family.
    """
    ui = UI_CONFIG['font_family']
    mono = UI_CONFIG['font_family_mono']
    if font_type == 'title':
        return (ui, UI_CONFIG['title_font_size'], 'bold')
    elif font_type == 'normal':
        return (ui, UI_CONFIG['normal_font_size'])
    elif font_type == 'small':
        return (ui, UI_CONFIG['small_font_size'])
    elif font_type == 'large':
        return (ui, UI_CONFIG['large_font_size'], 'bold')
    elif font_type == 'stats':
        return (mono, UI_CONFIG['stats_font_size'])
    else:
        return (ui, UI_CONFIG['normal_font_size'])

def get_openrouter_api_key():
    """Fetch OpenRouter API key from environment."""
    return (
        os.environ.get('FACTDARI_OPENROUTER_API_KEY')
        or os.environ.get('OPENROUTER_API_KEY')
    )

# (no chart config helpers are needed; Chart.js is configured in the template)

# Analytics configuration constants (extracted magic numbers)
ANALYTICS_CONFIG = {
    # Time windows for analytics queries (in days)
    'recent_days_window': int(os.environ.get('FACTDARI_ANALYTICS_RECENT_DAYS', '7')),
    'history_days_window': int(os.environ.get('FACTDARI_ANALYTICS_HISTORY_DAYS', '30')),
    'monthly_progress_months': int(os.environ.get('FACTDARI_ANALYTICS_MONTHLY_PROGRESS_MONTHS', '6')),

    # Pagination limits
    'top_n_default': int(os.environ.get('FACTDARI_ANALYTICS_TOP_N', '10')),
    'top_n_sessions': int(os.environ.get('FACTDARI_ANALYTICS_TOP_SESSIONS', '100')),
    'top_n_reviews': int(os.environ.get('FACTDARI_ANALYTICS_TOP_REVIEWS', '50')),
    'top_n_reviews_expanded': int(os.environ.get('FACTDARI_ANALYTICS_TOP_REVIEWS_EXPANDED', '500')),
    'top_n_hours': int(os.environ.get('FACTDARI_ANALYTICS_TOP_HOURS', '5')),
    'latency_bucket_edges_ms': _get_int_list_env(
        'FACTDARI_ANALYTICS_LATENCY_BUCKETS_MS',
        '500,1000,2000,5000'
    ),

    # Rate limiting
    'rate_limit_per_minute': int(os.environ.get('FACTDARI_RATE_LIMIT_PER_MINUTE', '60')),
    'rate_limit_per_second': int(os.environ.get('FACTDARI_RATE_LIMIT_PER_SECOND', '5')),
}

ANALYTICS_WEB_CONFIG = {
    'auto_refresh_seconds': int(os.environ.get('FACTDARI_ANALYTICS_AUTO_REFRESH_SECONDS', '300')),
    'default_currency': os.environ.get('FACTDARI_ANALYTICS_DEFAULT_CURRENCY', 'USD'),
    'usd_to_gbp_rate': _get_float_env('FACTDARI_ANALYTICS_USD_TO_GBP_RATE', '0.79'),
}

ANALYTICS_APP_CONFIG = {
    'url': os.environ.get('FACTDARI_ANALYTICS_URL', 'http://localhost:5000'),
    'launch_delay_ms': int(os.environ.get('FACTDARI_ANALYTICS_LAUNCH_DELAY_MS', '1000')),
}

ANALYTICS_SECRET_KEY = os.environ.get('FACTDARI_SECRET_KEY', os.urandom(32).hex())

# Logging configuration
LOGGING_CONFIG = {
    'log_level': os.environ.get('FACTDARI_LOG_LEVEL', 'INFO'),
    'log_file': os.environ.get('FACTDARI_LOG_FILE', os.path.join(BASE_DIR, 'logs', 'factdari.log')),
    'log_max_bytes': int(os.environ.get('FACTDARI_LOG_MAX_BYTES', '10485760')),  # 10MB
    'log_backup_count': int(os.environ.get('FACTDARI_LOG_BACKUP_COUNT', '5')),
    'log_format': os.environ.get('FACTDARI_LOG_FORMAT',
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
}


def setup_logging(name: str = 'factdari') -> logging.Logger:
    """Configure and return a logger instance with file and console handlers."""
    logger = logging.getLogger(name)

    # Avoid adding handlers multiple times
    if logger.handlers:
        return logger

    log_level = getattr(logging, LOGGING_CONFIG['log_level'].upper(), logging.INFO)
    logger.setLevel(log_level)

    formatter = logging.Formatter(LOGGING_CONFIG['log_format'])

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler with rotation (create logs directory if needed)
    log_file = LOGGING_CONFIG['log_file']
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        try:
            os.makedirs(log_dir, exist_ok=True)
        except OSError:
            # Fall back to current directory if can't create logs dir
            log_file = os.path.join(BASE_DIR, 'factdari.log')

    try:
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=LOGGING_CONFIG['log_max_bytes'],
            backupCount=LOGGING_CONFIG['log_backup_count']
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except (OSError, IOError) as e:
        # If file logging fails, just use console
        logger.warning(f"Could not set up file logging: {e}")

    return logger


# Leveling configuration (makes Level 100 total XP adjustable and early band sizes tunable)
LEVELING_CONFIG = {
    # Total XP required to reach Level 100 (used to fit constant and final steps)
    'total_xp_l100': int(os.environ.get('FACTDARI_LEVEL_TOTAL_XP_L100', '1000000')),

    # Early bands (inclusive end levels and per-level step sizes)
    'band1_end': int(os.environ.get('FACTDARI_LEVEL_BAND1_END', '4')),
    'band1_step': int(os.environ.get('FACTDARI_LEVEL_BAND1_STEP', '100')),
    'band2_end': int(os.environ.get('FACTDARI_LEVEL_BAND2_END', '9')),
    'band2_step': int(os.environ.get('FACTDARI_LEVEL_BAND2_STEP', '500')),
    'band3_end': int(os.environ.get('FACTDARI_LEVEL_BAND3_END', '14')),
    'band3_step': int(os.environ.get('FACTDARI_LEVEL_BAND3_STEP', '1000')),
    'band4_end': int(os.environ.get('FACTDARI_LEVEL_BAND4_END', '19')),
    'band4_step': int(os.environ.get('FACTDARI_LEVEL_BAND4_STEP', '5000')),

    # End of the constant step band (start is band4_end + 1; final step is at level 99)
    'const_end': int(os.environ.get('FACTDARI_LEVEL_CONST_END', '98')),
}
