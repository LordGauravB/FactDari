"""
Unit tests for config.py module.
Tests configuration loading, environment variable handling, and helper functions.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestDatabaseConfig:
    """Tests for database configuration."""

    def test_default_db_server(self):
        """Test default database server value."""
        import config
        assert config.DB_CONFIG['server'] == os.environ.get(
            'FACTDARI_DB_SERVER', 'localhost\\SQLEXPRESS'
        )

    def test_default_db_name(self):
        """Test default database name."""
        import config
        assert config.DB_CONFIG['database'] == os.environ.get(
            'FACTDARI_DB_NAME', 'FactDari'
        )

    def test_db_trusted_connection(self):
        """Test trusted connection setting."""
        import config
        assert config.DB_CONFIG['trusted_connection'] in ('yes', 'no')

    def test_connection_string_format(self):
        """Test connection string is properly formatted."""
        import config
        conn_str = config.get_connection_string()
        assert 'DRIVER=' in conn_str
        assert 'SERVER=' in conn_str
        assert 'DATABASE=' in conn_str
        assert 'Trusted_Connection=' in conn_str

    def test_connection_string_driver_braces(self):
        """Test that driver name is wrapped in braces."""
        import config
        conn_str = config.get_connection_string()
        assert 'DRIVER={' in conn_str
        assert '};' in conn_str


class TestUIConfig:
    """Tests for UI configuration."""

    def test_window_dimensions_exist(self):
        """Test that window dimensions are defined."""
        import config
        assert 'window_width' in config.UI_CONFIG
        assert 'window_height' in config.UI_CONFIG
        assert isinstance(config.UI_CONFIG['window_width'], int)
        assert isinstance(config.UI_CONFIG['window_height'], int)

    def test_window_dimensions_positive(self):
        """Test that window dimensions are positive."""
        import config
        assert config.UI_CONFIG['window_width'] > 0
        assert config.UI_CONFIG['window_height'] > 0

    def test_colors_are_hex(self):
        """Every widget colour is a hex value drawn from a semantic role."""
        import config
        color_keys = ['ground', 'surface', 'surface_sunken', 'ink', 'ink_muted',
                      'rule', 'accent', 'success', 'warning', 'danger', 'on_fill']
        for key in color_keys:
            color = config.UI_CONFIG[key]
            assert color.startswith('#'), f"{key} = {color!r} is not hex"

    def test_font_family_exists(self):
        """Test that font family is defined."""
        import config
        assert 'font_family' in config.UI_CONFIG
        assert isinstance(config.UI_CONFIG['font_family'], str)
        assert len(config.UI_CONFIG['font_family']) > 0

    def test_font_sizes_positive(self):
        """Test that font sizes are positive integers."""
        import config
        font_size_keys = ['title_font_size', 'normal_font_size', 'small_font_size',
                          'large_font_size', 'stats_font_size']
        for key in font_size_keys:
            assert config.UI_CONFIG[key] > 0


class TestXPConfig:
    """Tests for XP reward configuration."""

    def test_xp_values_are_integers(self):
        """Test that all XP values are integers."""
        import config
        for key, value in config.XP_CONFIG.items():
            assert isinstance(value, int), f"{key} should be int, got {type(value)}"

    def test_xp_values_non_negative(self):
        """Test that XP values are non-negative."""
        import config
        for key, value in config.XP_CONFIG.items():
            assert value >= 0, f"{key} should be non-negative, got {value}"

    def test_review_base_xp_default(self):
        """Test default review base XP."""
        import config
        assert config.XP_CONFIG['review_base_xp'] >= 1

    def test_review_grace_seconds_reasonable(self):
        """Test grace period is reasonable (0-60 seconds)."""
        import config
        assert 0 <= config.XP_CONFIG['review_grace_seconds'] <= 60


class TestLevelingConfig:
    """Tests for leveling configuration."""

    def test_leveling_config_exists(self):
        """Test that leveling config is defined."""
        import config
        assert hasattr(config, 'LEVELING_CONFIG')
        assert isinstance(config.LEVELING_CONFIG, dict)

    def test_total_xp_l100_positive(self):
        """Test total XP for level 100 is positive."""
        import config
        assert config.LEVELING_CONFIG['total_xp_l100'] > 0

    def test_band_ends_increasing(self):
        """Test that band end levels are in increasing order."""
        import config
        cfg = config.LEVELING_CONFIG
        assert cfg['band1_end'] < cfg['band2_end']
        assert cfg['band2_end'] < cfg['band3_end']
        assert cfg['band3_end'] < cfg['band4_end']
        assert cfg['band4_end'] < cfg['const_end']

    def test_band_steps_increasing(self):
        """Test that band step sizes generally increase."""
        import config
        cfg = config.LEVELING_CONFIG
        assert cfg['band1_step'] <= cfg['band2_step']
        assert cfg['band2_step'] <= cfg['band3_step']
        assert cfg['band3_step'] <= cfg['band4_step']


class TestAIPricingConfig:
    """Tests for AI pricing configuration."""

    def test_ai_pricing_exists(self):
        """Test that AI pricing config exists."""
        import config
        assert hasattr(config, 'AI_PRICING')
        assert isinstance(config.AI_PRICING, dict)

    def test_ai_provider_default(self):
        """Test default AI provider."""
        import config
        assert config.AI_PRICING['provider'] == 'openrouter'

    def test_ai_model_default(self):
        """Test default AI model."""
        import config
        assert 'deepseek' in config.AI_PRICING['model'].lower()

    def test_ai_costs_non_negative(self):
        """Test that AI costs are non-negative."""
        import config
        assert config.AI_PRICING['prompt_cost_per_1k'] >= 0
        assert config.AI_PRICING['completion_cost_per_1k'] >= 0

    def test_ai_currency_code(self):
        """Test currency code is valid."""
        import config
        assert len(config.AI_PRICING['currency']) == 3  # ISO currency code

    def test_ai_model_default_is_v4_pro(self):
        """Test default AI model is DeepSeek V4 Pro (OpenRouter slug)."""
        import config
        assert config.AI_PRICING['model'] == 'deepseek/deepseek-v4-pro'

    def test_ai_default_prices_match_openrouter_catalogue(self):
        """Fallback prices match OpenRouter's list price for deepseek/deepseek-v4-pro.

        These apply only when a response omits usage.cost; the actual billed
        cost returned by OpenRouter is preferred everywhere else.
        """
        import config
        assert config.AI_PRICING['prompt_cost_per_1k'] == 0.0016
        assert config.AI_PRICING['completion_cost_per_1k'] == 0.0032

    def test_ai_endpoint_default_is_openrouter(self):
        """Test default AI endpoint points at OpenRouter."""
        import config
        assert config.AI_REQUEST_CONFIG['endpoint'] == 'https://openrouter.ai/api/v1/chat/completions'

    def test_ai_reasoning_default_disabled(self):
        """Test reasoning defaults to Non-Think mode (disabled)."""
        import config
        assert config.AI_REQUEST_CONFIG['reasoning_enabled'] is False


class TestHelperFunctions:
    """Tests for config helper functions."""

    def test_get_icon_path(self):
        """Test get_icon_path returns valid path."""
        import config
        path = config.get_icon_path('test.png')
        assert path.endswith('test.png')
        assert 'application_icons' in path or 'icons' in path.lower()

    def test_get_font_title(self):
        """Test get_font returns tuple for title."""
        import config
        font = config.get_font('title')
        assert isinstance(font, tuple)
        assert len(font) == 3
        assert font[2] == 'bold'

    def test_get_font_normal(self):
        """Test get_font returns tuple for normal."""
        import config
        font = config.get_font('normal')
        assert isinstance(font, tuple)
        assert len(font) == 2

    def test_get_font_invalid_returns_default(self):
        """Test get_font returns default for invalid type."""
        import config
        font = config.get_font('invalid_type')
        assert isinstance(font, tuple)
        assert len(font) == 2

    def test_get_openrouter_api_key_from_env(self, monkeypatch):
        """Test API key retrieval from environment."""
        monkeypatch.setenv('FACTDARI_OPENROUTER_API_KEY', 'test-key-123')
        # Need to reload config to pick up new env var
        import importlib
        import config
        importlib.reload(config)
        key = config.get_openrouter_api_key()
        assert key == 'test-key-123'

    def test_get_openrouter_api_key_fallback(self, monkeypatch):
        """Test API key fallback to alternative env vars."""
        monkeypatch.delenv('FACTDARI_OPENROUTER_API_KEY', raising=False)
        monkeypatch.setenv('OPENROUTER_API_KEY', 'fallback-key')
        import importlib
        import config
        importlib.reload(config)
        key = config.get_openrouter_api_key()
        assert key == 'fallback-key'


class TestIdleConfig:
    """Tests for idle timeout configuration."""

    def test_idle_timeout_positive(self):
        """Test idle timeout is positive."""
        import config
        assert config.IDLE_TIMEOUT_SECONDS > 0

    def test_idle_timeout_reasonable(self):
        """Test idle timeout is reasonable (1-3600 seconds)."""
        import config
        assert 1 <= config.IDLE_TIMEOUT_SECONDS <= 3600

    def test_idle_end_session_is_bool(self):
        """Test idle end session flag is boolean."""
        import config
        assert isinstance(config.IDLE_END_SESSION, bool)

    def test_idle_navigate_home_is_bool(self):
        """Test idle navigate home flag is boolean."""
        import config
        assert isinstance(config.IDLE_NAVIGATE_HOME, bool)


class TestEnvironmentOverrides:
    """Tests for environment variable overrides."""

    def test_db_server_override(self, monkeypatch):
        """Test database server can be overridden."""
        monkeypatch.setenv('FACTDARI_DB_SERVER', 'custom-server')
        import importlib
        import config
        importlib.reload(config)
        assert config.DB_CONFIG['server'] == 'custom-server'

    def test_xp_values_override(self, monkeypatch):
        """Test XP values can be overridden."""
        monkeypatch.setenv('FACTDARI_XP_FAVORITE', '99')
        import importlib
        import config
        importlib.reload(config)
        assert config.XP_CONFIG['xp_favorite'] == 99

    def test_idle_timeout_override(self, monkeypatch):
        """Test idle timeout can be overridden."""
        monkeypatch.setenv('FACTDARI_IDLE_TIMEOUT_SECONDS', '600')
        import importlib
        import config
        importlib.reload(config)
        assert config.IDLE_TIMEOUT_SECONDS == 600


class TestFloatEnvHelper:
    """Tests for _get_float_env helper function."""

    def test_get_float_env_valid(self, monkeypatch):
        """Test parsing valid float from env."""
        monkeypatch.setenv('TEST_FLOAT', '1.5')
        import config
        result = config._get_float_env('TEST_FLOAT', '0')
        assert result == 1.5

    def test_get_float_env_default(self, monkeypatch):
        """Test default value when env not set."""
        monkeypatch.delenv('TEST_FLOAT_MISSING', raising=False)
        import config
        result = config._get_float_env('TEST_FLOAT_MISSING', '2.5')
        assert result == 2.5

    def test_get_float_env_invalid_returns_default(self, monkeypatch):
        """Test invalid value returns default."""
        monkeypatch.setenv('TEST_FLOAT_INVALID', 'not-a-number')
        import config
        result = config._get_float_env('TEST_FLOAT_INVALID', '3.0')
        assert result == 3.0


class TestBoolEnvHelper:
    """Tests for _get_bool_env helper function."""

    def test_get_bool_env_truthy(self, monkeypatch):
        """Test that 1/true/yes/on parse as True (case-insensitive)."""
        import config
        for val in ('1', 'true', 'TRUE', 'Yes', 'on'):
            monkeypatch.setenv('TEST_BOOL', val)
            assert config._get_bool_env('TEST_BOOL', 'false') is True

    def test_get_bool_env_falsy(self, monkeypatch):
        """Test that other values parse as False."""
        import config
        for val in ('0', 'false', 'no', 'off', ''):
            monkeypatch.setenv('TEST_BOOL', val)
            assert config._get_bool_env('TEST_BOOL', 'true') is False

    def test_get_bool_env_default(self, monkeypatch):
        """Test default is used when env var is missing."""
        import config
        monkeypatch.delenv('TEST_BOOL_MISSING', raising=False)
        assert config._get_bool_env('TEST_BOOL_MISSING', 'true') is True
        assert config._get_bool_env('TEST_BOOL_MISSING', 'false') is False


class TestAnalyticsConfig:
    """Tests for analytics configuration."""

    def test_analytics_config_exists(self):
        """Test that analytics config is defined."""
        import config
        assert hasattr(config, 'ANALYTICS_CONFIG')
        assert isinstance(config.ANALYTICS_CONFIG, dict)

    def test_time_windows_positive(self):
        """Test time windows are positive integers."""
        import config
        assert config.ANALYTICS_CONFIG['recent_days_window'] > 0
        assert config.ANALYTICS_CONFIG['history_days_window'] > 0

    def test_pagination_limits_positive(self):
        """Test pagination limits are positive integers."""
        import config
        assert config.ANALYTICS_CONFIG['top_n_default'] > 0
        assert config.ANALYTICS_CONFIG['top_n_sessions'] > 0
        assert config.ANALYTICS_CONFIG['top_n_reviews'] > 0
        assert config.ANALYTICS_CONFIG['top_n_reviews_expanded'] > 0

    def test_rate_limits_positive(self):
        """Test rate limits are positive integers."""
        import config
        assert config.ANALYTICS_CONFIG['rate_limit_per_minute'] > 0
        assert config.ANALYTICS_CONFIG['rate_limit_per_second'] > 0


class TestLoggingConfig:
    """Tests for logging configuration."""

    def test_logging_config_exists(self):
        """Test that logging config is defined."""
        import config
        assert hasattr(config, 'LOGGING_CONFIG')
        assert isinstance(config.LOGGING_CONFIG, dict)

    def test_log_level_valid(self):
        """Test log level is a valid level."""
        import config
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        assert config.LOGGING_CONFIG['log_level'].upper() in valid_levels

    def test_log_file_is_string(self):
        """Test log file path is a string."""
        import config
        assert isinstance(config.LOGGING_CONFIG['log_file'], str)
        assert len(config.LOGGING_CONFIG['log_file']) > 0

    def test_log_max_bytes_positive(self):
        """Test max log file size is positive."""
        import config
        assert config.LOGGING_CONFIG['log_max_bytes'] > 0

    def test_log_backup_count_non_negative(self):
        """Test backup count is non-negative."""
        import config
        assert config.LOGGING_CONFIG['log_backup_count'] >= 0


class TestSetupLogging:
    """Tests for setup_logging function."""

    def test_setup_logging_returns_logger(self):
        """Test setup_logging returns a logger instance."""
        import config
        import logging
        logger = config.setup_logging('test_logger')
        assert isinstance(logger, logging.Logger)

    def test_setup_logging_with_name(self):
        """Test setup_logging uses provided name."""
        import config
        logger = config.setup_logging('custom_test_name')
        assert logger.name == 'custom_test_name'

    def test_setup_logging_default_name(self):
        """Test setup_logging uses default name."""
        import config
        logger = config.setup_logging()
        assert logger.name == 'factdari'

    def test_setup_logging_has_handlers(self):
        """Test setup_logging adds handlers."""
        import config
        logger = config.setup_logging('test_with_handlers')
        # Should have at least one handler (console)
        assert len(logger.handlers) >= 1


class TestWidgetDrawsFromTokens:
    """The widget must draw every colour and font from the generated tokens."""

    # UI_CONFIG key -> tokens_generated.DARK key. The left side must not change:
    # factdari.py reads UI_CONFIG['ground'], ['ink'], ['rule'] and friends.
    COLOUR_MAP = {
        'ground': 'bg',
        'surface': 'surface',
        'surface_sunken': 'surface_sunken',
        'ink': 'text',
        'ink_muted': 'text_muted',
        'rule': 'border',
        'accent': 'accent',
        'success': 'success',
        'warning': 'warning',
        'danger': 'danger',
    }

    def test_every_widget_colour_comes_from_the_dark_palette(self):
        import config
        import tokens_generated as tg
        for ui_key, token_key in self.COLOUR_MAP.items():
            assert config.UI_CONFIG[ui_key] == tg.DARK[token_key], (
                f"UI_CONFIG['{ui_key}'] should be DARK['{token_key}']"
            )

    def test_widget_config_keys_are_unchanged(self):
        """factdari.py reads these names directly - renaming breaks the widget."""
        import config
        for ui_key in self.COLOUR_MAP:
            assert ui_key in config.UI_CONFIG

    def test_widget_fonts_come_from_tokens(self):
        import config
        import tokens_generated as tg
        assert config.UI_CONFIG['font_family'] == tg.FONTS['widget']['ui']
        assert config.UI_CONFIG['font_family_mono'] == tg.FONTS['widget']['mono']

    def test_widget_type_sizes_come_from_tokens(self):
        import config
        import tokens_generated as tg
        assert config.UI_CONFIG['title_font_size'] == tg.WIDGET_TYPE['title']
        assert config.UI_CONFIG['normal_font_size'] == tg.WIDGET_TYPE['normal']
        assert config.UI_CONFIG['small_font_size'] == tg.WIDGET_TYPE['small']
        assert config.UI_CONFIG['large_font_size'] == tg.WIDGET_TYPE['large']
        assert config.UI_CONFIG['stats_font_size'] == tg.WIDGET_TYPE['stats']

    def test_colour_env_overrides_still_work(self, monkeypatch):
        monkeypatch.setenv('FACTDARI_COLOR_ACCENT', '#ABCDEF')
        import importlib
        import config as config_module
        importlib.reload(config_module)
        assert config_module.UI_CONFIG['accent'] == '#ABCDEF'
        monkeypatch.delenv('FACTDARI_COLOR_ACCENT')
        importlib.reload(config_module)

    def test_design_tokens_module_is_gone(self):
        with pytest.raises(ImportError):
            import design_tokens  # noqa: F401

    def test_widget_is_flat(self):
        import config
        assert config.UI_CONFIG['corner_radius'] == 0

    def test_old_appearance_keys_are_gone(self):
        import config
        for dead in ('bg_color', 'text_color', 'green_color', 'blue_color',
                     'red_color', 'yellow_color', 'gray_color', 'status_color',
                     'listbox_bg_color', 'title_bg_color',
                     'brand_fact_color', 'brand_dari_color'):
            assert dead not in config.UI_CONFIG, f"{dead} should have been renamed"
