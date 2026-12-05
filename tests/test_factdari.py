"""
Unit tests for factdari.py logic.
These tests use stubs/mocks to avoid GUI and database dependencies.
"""
from datetime import datetime, timedelta
from unittest.mock import MagicMock
import time

import pytest
import requests

import config
import factdari


class DummyVar:
    def __init__(self, value=None):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


def make_app():
    return factdari.FactDariApp.__new__(factdari.FactDariApp)


def make_mock_conn(mock_cursor):
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.__exit__.return_value = None
    mock_cursor.__enter__.return_value = mock_cursor
    mock_cursor.__exit__.return_value = None
    mock_conn.cursor.return_value = mock_cursor
    return mock_conn


def test_tooltip_binds_events():
    widget = MagicMock()
    tooltip = factdari.ToolTip(widget, "Help text", delay=100)
    widget.bind.assert_any_call("<Enter>", tooltip._schedule)
    widget.bind.assert_any_call("<Leave>", tooltip._hide)
    widget.bind.assert_any_call("<ButtonPress>", tooltip._hide)


def test_tooltip_cancel_clears_after_id():
    widget = MagicMock()
    widget.after.return_value = "after-id"
    tooltip = factdari.ToolTip(widget, "Help text", delay=50)
    tooltip._schedule()
    assert tooltip._after_id == "after-id"
    tooltip._cancel()
    widget.after_cancel.assert_called_once_with("after-id")
    assert tooltip._after_id is None


def test_pause_review_timer_sets_pause_state():
    app = make_app()
    app.pause_depth = 0
    app.current_fact_start_time = datetime.now()
    app.timer_paused = False
    app.pause_started_at = None

    app.pause_review_timer()

    assert app.timer_paused is True
    assert app.pause_depth == 1
    assert app.pause_started_at is not None


def test_pause_review_timer_nested_does_not_reset_pause_start():
    app = make_app()
    app.pause_depth = 1
    app.current_fact_start_time = datetime.now()
    app.timer_paused = True
    original_pause = datetime.now() - timedelta(seconds=5)
    app.pause_started_at = original_pause

    app.pause_review_timer()

    assert app.pause_depth == 2
    assert app.pause_started_at == original_pause


def test_resume_review_timer_decrements_depth_only():
    app = make_app()
    app.pause_depth = 2
    app.timer_paused = True
    app.pause_started_at = datetime.now() - timedelta(seconds=5)

    app.resume_review_timer()

    assert app.pause_depth == 1
    assert app.timer_paused is True


def test_resume_review_timer_shifts_start_time():
    app = make_app()
    app.pause_depth = 1
    app.timer_paused = True
    app.current_fact_start_time = datetime.now() - timedelta(seconds=30)
    original_start = app.current_fact_start_time
    app.pause_started_at = datetime.now() - timedelta(seconds=5)
    app.category_dropdown_open = True

    app.resume_review_timer()

    assert app.pause_depth == 0
    assert app.timer_paused is False
    assert app.pause_started_at is None
    assert app.category_dropdown_open is False
    assert app.current_fact_start_time > original_start


def test_record_activity_updates_timestamp_and_resets_idle():
    app = make_app()
    old_time = datetime.now() - timedelta(seconds=10)
    app.last_activity_time = old_time
    app.idle_triggered = True

    app.record_activity()

    assert app.idle_triggered is False
    assert app.last_activity_time > old_time


def test_update_ui_triggers_idle_timeout_when_threshold_exceeded():
    app = make_app()
    app.update_coordinates = MagicMock()
    app.update_fact_count = MagicMock()
    app.update_review_stats = MagicMock()
    app.update_level_progress = MagicMock()
    app.handle_idle_timeout = MagicMock()
    app.root = MagicMock()
    app.root.after = MagicMock()
    app.UI_UPDATE_INTERVAL_MS = 123

    app.is_home_page = False
    app.current_session_id = 1
    app.timer_paused = False
    app.idle_triggered = False
    app.idle_timeout_seconds = 300
    app.last_activity_time = datetime.now() - timedelta(seconds=301)

    app.update_ui()

    app.handle_idle_timeout.assert_called_once()
    args = app.root.after.call_args[0]
    assert args[0] == 123


def test_update_ui_skips_idle_check_when_paused():
    app = make_app()
    app.update_coordinates = MagicMock()
    app.update_fact_count = MagicMock()
    app.update_review_stats = MagicMock()
    app.update_level_progress = MagicMock()
    app.handle_idle_timeout = MagicMock()
    app.root = MagicMock()
    app.root.after = MagicMock()
    app.UI_UPDATE_INTERVAL_MS = 100

    app.is_home_page = False
    app.current_session_id = 1
    app.timer_paused = True
    app.idle_triggered = False
    app.idle_timeout_seconds = 300
    app.last_activity_time = datetime.now() - timedelta(seconds=400)

    app.update_ui()

    app.handle_idle_timeout.assert_not_called()


def test_update_ui_skips_idle_check_without_session():
    app = make_app()
    app.update_coordinates = MagicMock()
    app.update_fact_count = MagicMock()
    app.update_review_stats = MagicMock()
    app.update_level_progress = MagicMock()
    app.handle_idle_timeout = MagicMock()
    app.root = MagicMock()
    app.root.after = MagicMock()
    app.UI_UPDATE_INTERVAL_MS = 100

    app.is_home_page = False
    app.current_session_id = None
    app.timer_paused = False
    app.idle_triggered = False
    app.idle_timeout_seconds = 300
    app.last_activity_time = datetime.now() - timedelta(seconds=400)

    app.update_ui()

    app.handle_idle_timeout.assert_not_called()


def test_is_action_allowed_false_on_home():
    app = make_app()
    app.is_home_page = True
    app.answer_revealed = True
    app._block_popup_when_questioning = MagicMock()

    assert app._is_action_allowed() is False
    app._block_popup_when_questioning.assert_not_called()


def test_is_action_allowed_false_when_answer_hidden():
    app = make_app()
    app.is_home_page = False
    app.answer_revealed = False
    app._block_popup_when_questioning = MagicMock(return_value=True)

    assert app._is_action_allowed("toggle favorite") is False
    app._block_popup_when_questioning.assert_called_once()


def test_is_action_allowed_true_when_reviewing_and_revealed():
    app = make_app()
    app.is_home_page = False
    app.answer_revealed = True
    app._block_popup_when_questioning = MagicMock()

    assert app._is_action_allowed() is True


def test_award_for_elapsed_awards_expected_xp(monkeypatch):
    app = make_app()
    app.gamify = MagicMock()
    app.status_label = MagicMock()
    app.clear_status_after_delay = MagicMock()
    app.update_level_progress = MagicMock()
    app.SUCCESS = "#00ff00"
    app.gamify.increment_counter.return_value = 7
    app.gamify.unlock_achievements_if_needed.return_value = []

    monkeypatch.setattr(
        config,
        "XP_CONFIG",
        {
            "review_base_xp": 1,
            "review_bonus_step_seconds": 5,
            "review_grace_seconds": 2,
            "review_bonus_cap": 5,
        },
    )

    app._award_for_elapsed(12, timed_out=False)

    app.gamify.increment_counter.assert_called_once_with("TotalReviews", 1)
    app.gamify.award_xp.assert_called_once_with(3)


def test_award_for_elapsed_below_grace_skips_award(monkeypatch):
    app = make_app()
    app.gamify = MagicMock()

    monkeypatch.setattr(
        config,
        "XP_CONFIG",
        {
            "review_base_xp": 1,
            "review_bonus_step_seconds": 5,
            "review_grace_seconds": 3,
            "review_bonus_cap": 5,
        },
    )

    app._award_for_elapsed(1, timed_out=False)

    app.gamify.increment_counter.assert_not_called()
    app.gamify.award_xp.assert_not_called()


def test_award_for_elapsed_timed_out_skips_award():
    app = make_app()
    app.gamify = MagicMock()

    app._award_for_elapsed(10, timed_out=True)

    app.gamify.increment_counter.assert_not_called()
    app.gamify.award_xp.assert_not_called()


def test_finalize_current_fact_view_uses_last_activity_on_timeout():
    app = make_app()
    app.current_fact_log_id = 123
    app.current_fact_start_time = datetime(2024, 1, 1, 0, 0, 0)
    app.last_activity_time = datetime(2024, 1, 1, 0, 1, 0)
    app.timer_paused = False
    app.pause_started_at = None
    app.execute_update = MagicMock(return_value=True)
    app._award_for_elapsed = MagicMock()

    app.finalize_current_fact_view(timed_out=True)

    query, params = app.execute_update.call_args[0]
    assert params == (60, 1, 123)
    app._award_for_elapsed.assert_called_once_with(60, timed_out=True)
    assert app.current_fact_log_id is None
    assert app.current_fact_start_time is None


def test_adjust_font_size_bounds():
    app = make_app()
    assert app.adjust_font_size("Short text") == 11
    assert app.adjust_font_size("A" * 900) == 8
    assert app.adjust_font_size("") == 12


def test_estimate_ai_cost_typical():
    app = make_app()
    app.ai_prompt_cost_per_1k = 0.0006
    app.ai_completion_cost_per_1k = 0.0017

    cost = app._estimate_ai_cost(150, 200)

    assert abs(cost - 0.00043) < 0.00001


def test_call_openrouter_ai_timeout_sets_failed(monkeypatch):
    app = make_app()
    app.ai_endpoint = "https://example.com"
    app.ai_timeout_seconds = 5
    app.ai_explanation_max_tokens = 100
    app.ai_explanation_temperature = 0.5

    monkeypatch.setattr(factdari.requests, "post", MagicMock(side_effect=requests.exceptions.Timeout))

    message, usage = app._call_openrouter_ai("Fact text", "key")

    assert "Timed out" in message
    assert usage["status"] == "FAILED"


def test_call_openrouter_ai_connection_error_sets_failed(monkeypatch):
    app = make_app()
    app.ai_endpoint = "https://example.com"
    app.ai_timeout_seconds = 5
    app.ai_explanation_max_tokens = 100
    app.ai_explanation_temperature = 0.5

    monkeypatch.setattr(factdari.requests, "post", MagicMock(side_effect=requests.exceptions.ConnectionError))

    message, usage = app._call_openrouter_ai("Fact text", "key")

    assert "Network error" in message
    assert usage["status"] == "FAILED"


def test_call_openrouter_ai_payload_uses_v4_pro_non_think(monkeypatch):
    app = make_app()
    app.ai_endpoint = "https://example.com"
    app.ai_timeout_seconds = 5
    app.ai_explanation_max_tokens = 100
    app.ai_explanation_temperature = 0.5
    app.ai_model = "deepseek/deepseek-v4-pro"
    app.ai_provider = "openrouter"
    app.ai_reasoning_enabled = False

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "An explanation."}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
    }
    mock_post = MagicMock(return_value=mock_resp)
    monkeypatch.setattr(factdari.requests, "post", mock_post)

    message, usage = app._call_openrouter_ai("Fact text", "key")

    assert message == "An explanation."
    assert usage["status"] == "SUCCESS"
    payload = mock_post.call_args.kwargs["json"]
    assert payload["model"] == "deepseek/deepseek-v4-pro"
    assert payload["reasoning"] == {"enabled": False}


def test_speak_text_returns_early_on_home_page():
    app = make_app()
    app.is_home_page = True
    app.stop_speaking = MagicMock()

    app.speak_text()

    app.stop_speaking.assert_not_called()


def test_stop_speaking_stops_engine_and_clears_reference():
    app = make_app()
    engine = MagicMock()
    app.active_tts_engine = engine
    app.speaking_thread = MagicMock()
    app.speaking_thread.is_alive.return_value = False

    app.stop_speaking()

    engine.stop.assert_called_once()
    assert app.active_tts_engine is None


def test_set_static_position_applies_geometry_and_updates_coordinates():
    app = make_app()
    app.WINDOW_STATIC_POS = "+100+100"
    app.root = MagicMock()
    app.update_coordinates = MagicMock()

    app.set_static_position()

    app.root.geometry.assert_called_once_with("+100+100")
    app.update_coordinates.assert_called_once()


def test_update_category_dropdown_preserves_selection():
    app = make_app()
    app.load_categories = MagicMock(return_value=["All Categories", "Science"])
    app.category_dropdown = {}
    app.category_var = DummyVar("Science")

    app.update_category_dropdown()

    assert app.category_dropdown["values"] == ["All Categories", "Science"]
    assert app.category_var.get() == "Science"


def test_update_category_dropdown_defaults_when_missing():
    app = make_app()
    app.load_categories = MagicMock(return_value=["All Categories", "Science"])
    app.category_dropdown = {}
    app.category_var = DummyVar("History")

    app.update_category_dropdown()

    assert app.category_var.get() == "All Categories"


def test_get_or_generate_question_blocks_duplicate_inflight(monkeypatch):
    app = make_app()
    app.fetch_query = MagicMock(return_value=[])
    app.question_request_inflight = True
    app.question_generation_fact_id = 42
    app.question_generation_last_attempt = {}
    app.question_generation_cooldown_seconds = 60
    app.root = MagicMock()

    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")

    question, q_id = app._get_or_generate_question(42, "Fact text")

    assert question is None
    assert q_id is None


def test_get_or_generate_question_respects_cooldown(monkeypatch):
    app = make_app()
    app.fetch_query = MagicMock(return_value=[])
    app.question_request_inflight = False
    app.question_generation_fact_id = None
    app.question_generation_last_attempt = {42: time.time() - 10}
    app.question_generation_cooldown_seconds = 60
    app.root = MagicMock()

    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")

    question, q_id = app._get_or_generate_question(42, "Fact text")

    assert question == "What does this fact say?"
    assert q_id is None


def test_show_next_fact_advances_index():
    app = make_app()
    app.is_home_page = False
    app.answer_revealed = True
    app.all_facts = [(1, "Fact 1"), (2, "Fact 2"), (3, "Fact 3")]
    app.current_fact_index = 0
    app.stop_speaking = MagicMock()
    app.finalize_current_fact_view = MagicMock()
    app._finalize_question_view = MagicMock()
    app.load_all_facts = MagicMock()
    app.display_current_fact = MagicMock()

    app.show_next_fact()

    assert app.current_fact_index == 1
    app.display_current_fact.assert_called_once()
    assert app.answer_revealed is False
    assert app.current_question_id is None


def test_show_previous_fact_wraps_index():
    app = make_app()
    app.is_home_page = False
    app.answer_revealed = True
    app.all_facts = [(1, "Fact 1"), (2, "Fact 2"), (3, "Fact 3")]
    app.current_fact_index = 0
    app.stop_speaking = MagicMock()
    app.finalize_current_fact_view = MagicMock()
    app._finalize_question_view = MagicMock()
    app.load_all_facts = MagicMock()
    app.display_current_fact = MagicMock()

    app.show_previous_fact()

    assert app.current_fact_index == 2
    app.display_current_fact.assert_called_once()
    assert app.answer_revealed is False
    assert app.current_question_id is None


def test_display_current_fact_handles_empty_list():
    app = make_app()
    app.all_facts = []
    app.stop_speaking = MagicMock()
    app.fact_label = MagicMock()
    app.NORMAL_FONT = ("Segoe UI", 10)
    app.white_star_icon = object()
    app.easy_icon = object()
    app.star_button = MagicMock()
    app.easy_button = MagicMock()
    app.prev_button = MagicMock()
    app.next_button = MagicMock()
    app.single_card_label = MagicMock()
    app.INK_MUTED = "#888888"
    app.ACCENT = "#0000ff"

    app.display_current_fact()

    assert app.current_fact_id is None
    app.prev_button.config.assert_called_with(state="disabled", bg=app.INK_MUTED)
    app.next_button.config.assert_called_with(state="disabled", bg=app.INK_MUTED)


def test_fetch_query_passes_params(monkeypatch):
    app = make_app()
    app.CONN_STR = "conn"
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [("row1",)]
    mock_conn = make_mock_conn(mock_cursor)
    monkeypatch.setattr(factdari.pyodbc, "connect", MagicMock(return_value=mock_conn))

    result = app.fetch_query("SELECT * FROM table WHERE id = ?", (1,))

    mock_cursor.execute.assert_called_once_with("SELECT * FROM table WHERE id = ?", (1,))
    assert result == [("row1",)]


def test_fetch_query_returns_empty_on_error(monkeypatch):
    app = make_app()
    app.CONN_STR = "conn"
    monkeypatch.setattr(factdari.pyodbc, "connect", MagicMock(side_effect=Exception("boom")))

    assert app.fetch_query("SELECT 1") == []


def test_execute_update_returns_false_on_error(monkeypatch):
    app = make_app()
    app.CONN_STR = "conn"
    monkeypatch.setattr(factdari.pyodbc, "connect", MagicMock(side_effect=Exception("boom")))

    assert app.execute_update("UPDATE table SET col = 1") is False


def test_execute_insert_return_id_returns_none_on_error(monkeypatch):
    app = make_app()
    app.CONN_STR = "conn"
    monkeypatch.setattr(factdari.pyodbc, "connect", MagicMock(side_effect=Exception("boom")))

    assert app.execute_insert_return_id("INSERT INTO table OUTPUT INSERTED.ID VALUES (1)") is None


def test_execute_insert_return_id_returns_new_id(monkeypatch):
    app = make_app()
    app.CONN_STR = "conn"
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = (99,)
    mock_conn = make_mock_conn(mock_cursor)
    monkeypatch.setattr(factdari.pyodbc, "connect", MagicMock(return_value=mock_conn))

    assert app.execute_insert_return_id("INSERT INTO table OUTPUT INSERTED.ID VALUES (1)") == 99


def test_get_or_generate_question_returns_cached_question(monkeypatch):
    app = make_app()
    app.fetch_query = MagicMock(return_value=[(10, "Cached question", 1)])
    app.question_request_inflight = False
    app.question_generation_fact_id = None
    app.question_generation_last_attempt = {}
    app.question_generation_cooldown_seconds = 60

    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")

    question, q_id = app._get_or_generate_question(42, "Fact text")

    assert question == "Cached question"
    assert q_id == 10


def test_get_or_generate_question_falls_back_without_api_key(monkeypatch):
    app = make_app()
    app.fetch_query = MagicMock(return_value=[])
    app.question_request_inflight = False
    app.question_generation_fact_id = None
    app.question_generation_last_attempt = {}
    app.question_generation_cooldown_seconds = 60

    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: None)

    question, q_id = app._get_or_generate_question(42, "Fact text")

    assert question == "What does this fact say?"
    assert q_id is None


def test_disable_ui_during_generation_disables_controls():
    app = make_app()
    app.home_button = MagicMock()
    app.prev_button = MagicMock()
    app.next_button = MagicMock()
    app._disable_fact_action_buttons = MagicMock()

    app._disable_ui_during_generation()

    app.home_button.config.assert_called_once_with(state="disabled")
    app.prev_button.config.assert_called_once_with(state="disabled")
    app.next_button.config.assert_called_once_with(state="disabled")
    app._disable_fact_action_buttons.assert_called_once()


def test_enable_ui_after_generation_enables_controls():
    app = make_app()
    app.home_button = MagicMock()
    app.prev_button = MagicMock()
    app.next_button = MagicMock()

    app._enable_ui_after_generation()

    app.home_button.config.assert_called_once_with(state="normal")
    app.prev_button.config.assert_called_once_with(state="normal")
    app.next_button.config.assert_called_once_with(state="normal")


def test_show_next_fact_noop_with_single_fact():
    app = make_app()
    app.is_home_page = False
    app.answer_revealed = True
    app.all_facts = [(1, "Fact 1")]
    app.current_fact_index = 0
    app.stop_speaking = MagicMock()
    app.finalize_current_fact_view = MagicMock()
    app._finalize_question_view = MagicMock()
    app.load_all_facts = MagicMock()
    app.display_current_fact = MagicMock()

    app.show_next_fact()

    assert app.current_fact_index == 0
    app.display_current_fact.assert_not_called()


def test_display_current_fact_single_fact_shows_warning_label():
    app = make_app()
    app.all_facts = [(1, "Fact 1", False, False)]
    app.current_fact_index = 0
    app.answer_revealed = True
    app.stop_speaking = MagicMock()
    app.fact_label = MagicMock()
    app.NORMAL_FONT = ("Segoe UI", 10)
    app.white_star_icon = object()
    app.gold_star_icon = object()
    app.easy_icon = object()
    app.easy_gold_icon = object()
    app.star_button = MagicMock()
    app.easy_button = MagicMock()
    app.prev_button = MagicMock()
    app.next_button = MagicMock()
    app.single_card_label = MagicMock()
    app.INK_MUTED = "#888888"
    app.ACCENT = "#0000ff"
    app.status_label = MagicMock()
    app.WARNING = "#111111"
    app.clear_status_after_delay = MagicMock()
    app.adjust_font_size = MagicMock(return_value=10)
    app.track_fact_view = MagicMock()

    app.display_current_fact()

    app.single_card_label.pack.assert_called_once()
    app.prev_button.config.assert_called_with(state="disabled", bg=app.INK_MUTED)
    app.next_button.config.assert_called_with(state="disabled", bg=app.INK_MUTED)
    app.track_fact_view.assert_called_once_with(1)


def test_show_home_page_resets_state_and_calls_session_end():
    app = make_app()
    app.end_active_session = MagicMock()
    app._finalize_question_view = MagicMock()
    app.stop_speaking = MagicMock()
    app.clear_status_after_delay = MagicMock()
    app.apply_rounded_corners = MagicMock()
    app.root = MagicMock()
    app.root.update_idletasks = MagicMock()

    app.stats_frame = MagicMock()
    app.icon_buttons_frame = MagicMock()
    app.nav_frame = MagicMock()
    app.category_frame = MagicMock()
    app.single_card_label = MagicMock()
    app.star_button = MagicMock()
    app.easy_button = MagicMock()
    app.ai_button = MagicMock()
    app.reveal_button = MagicMock()
    app.level_label = MagicMock()
    app.info_button = MagicMock()
    app.speaker_button = MagicMock()
    app.brand_frame = MagicMock()
    app.fact_label = MagicMock()
    app.slogan_label = MagicMock()
    app.start_button = MagicMock()
    app.status_label = MagicMock()
    app.WARNING = "#222222"
    app.is_home_page = False
    app.answer_revealed = True
    app.current_question_id = 12

    app.show_home_page()

    app.end_active_session.assert_called_once()
    assert app.is_home_page is True
    assert app.answer_revealed is False
    assert app.current_question_id is None


def _questions_response(cost=None):
    usage = {"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300}
    if cost is not None:
        usage["cost"] = cost
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": '["Q1?", "Q2?", "Q3?"]'}}],
        "usage": usage,
    }
    return mock_resp


def _explanation_response(cost=None):
    usage = {"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300}
    if cost is not None:
        usage["cost"] = cost
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "An explanation."}}],
        "usage": usage,
    }
    return mock_resp


def _prepare_ai_app():
    app = make_app()
    app.ai_endpoint = "https://example.com"
    app.ai_timeout_seconds = 5
    app.ai_explanation_max_tokens = 100
    app.ai_explanation_temperature = 0.5
    app.ai_question_max_tokens = 100
    app.ai_question_temperature = 0.7
    app.ai_model = "deepseek/deepseek-v4-pro"
    app.ai_provider = "openrouter"
    app.ai_reasoning_enabled = False
    app.ai_prompt_cost_per_1k = 0.0016
    app.ai_completion_cost_per_1k = 0.0032
    return app


def test_call_openrouter_ai_captures_actual_cost(monkeypatch):
    """OpenRouter returns the true billed amount in usage.cost - capture it."""
    app = _prepare_ai_app()
    monkeypatch.setattr(factdari.requests, "post", MagicMock(return_value=_explanation_response(cost=0.000556452)))

    _message, usage = app._call_openrouter_ai("Fact text", "key")

    assert usage["cost"] == 0.000556452


def test_call_openrouter_ai_cost_none_when_api_omits_it(monkeypatch):
    """No usage.cost in the response leaves cost None so callers fall back to the estimate."""
    app = _prepare_ai_app()
    monkeypatch.setattr(factdari.requests, "post", MagicMock(return_value=_explanation_response()))

    _message, usage = app._call_openrouter_ai("Fact text", "key")

    assert usage.get("cost") is None


def test_call_openrouter_ai_ignores_non_numeric_cost(monkeypatch):
    app = _prepare_ai_app()
    monkeypatch.setattr(factdari.requests, "post", MagicMock(return_value=_explanation_response(cost="not-a-number")))

    _message, usage = app._call_openrouter_ai("Fact text", "key")

    assert usage.get("cost") is None


def test_call_openrouter_ai_for_questions_captures_actual_cost(monkeypatch):
    app = _prepare_ai_app()
    monkeypatch.setattr(factdari.requests, "post", MagicMock(return_value=_questions_response(cost=0.000097005)))

    questions, usage = app._call_openrouter_ai_for_questions("Fact text", "key")

    assert len(questions) == 3
    assert usage["cost"] == 0.000097005


def test_record_ai_usage_prefers_actual_cost_over_estimate():
    """Actual billed cost must win over the per-1K estimate."""
    app = _prepare_ai_app()
    app._log_ai_usage = MagicMock(return_value=1)
    app.current_session_id = 7

    app._record_ai_usage(
        {"input_tokens": 100, "output_tokens": 200, "total_tokens": 300,
         "cost": 0.000556452, "status": "SUCCESS"},
        fact_id=1,
    )

    assert app._log_ai_usage.call_args.kwargs["cost"] == 0.000556452


def test_record_ai_usage_falls_back_to_estimate_without_actual_cost():
    app = _prepare_ai_app()
    app._log_ai_usage = MagicMock(return_value=1)
    app.current_session_id = 7

    app._record_ai_usage(
        {"input_tokens": 100, "output_tokens": 200, "total_tokens": 300, "status": "SUCCESS"},
        fact_id=1,
    )

    # 100/1000*0.0016 + 200/1000*0.0032 = 0.00080
    assert abs(app._log_ai_usage.call_args.kwargs["cost"] - 0.0008) < 1e-9


def test_generate_questions_logs_actual_cost(monkeypatch):
    """The question-generation path must log billed cost, not the per-1K estimate."""
    app = _prepare_ai_app()
    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")
    app._call_openrouter_ai_for_questions = MagicMock(return_value=(
        ["Q1?", "Q2?", "Q3?"],
        {"input_tokens": 100, "output_tokens": 200, "total_tokens": 300,
         "cost": 0.000097005, "status": "SUCCESS", "latency_ms": 900,
         "model": "deepseek/deepseek-v4-pro", "provider": "openrouter"},
    ))
    app._log_ai_usage = MagicMock(return_value=1)
    app.execute_insert_return_id = MagicMock(return_value=1)
    app.current_session_id = 7

    app._generate_questions_for_fact(1, "Fact text")

    assert app._log_ai_usage.call_args.kwargs["cost"] == 0.000097005


def test_generate_questions_falls_back_to_estimate(monkeypatch):
    app = _prepare_ai_app()
    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")
    app._call_openrouter_ai_for_questions = MagicMock(return_value=(
        ["Q1?", "Q2?", "Q3?"],
        {"input_tokens": 100, "output_tokens": 200, "total_tokens": 300,
         "status": "SUCCESS", "latency_ms": 900,
         "model": "deepseek/deepseek-v4-pro", "provider": "openrouter"},
    ))
    app._log_ai_usage = MagicMock(return_value=1)
    app.execute_insert_return_id = MagicMock(return_value=1)
    app.current_session_id = 7

    app._generate_questions_for_fact(1, "Fact text")

    assert abs(app._log_ai_usage.call_args.kwargs["cost"] - 0.0008) < 1e-9


def test_generate_questions_logs_usage_when_parse_fails(monkeypatch):
    """A billed HTTP 200 whose content fails to parse must still reach AIUsageLogs.

    OpenRouter charges for the call regardless of whether we can use the output,
    so returning early without logging silently loses real spend.
    """
    app = _prepare_ai_app()
    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")
    app._call_openrouter_ai_for_questions = MagicMock(return_value=(
        [],  # unparseable content -> no questions, but tokens were billed
        {"input_tokens": 135, "output_tokens": 400, "total_tokens": 535,
         "cost": 0.000998, "status": "FAILED", "latency_ms": 1200,
         "model": "deepseek/deepseek-v4-pro", "provider": "openrouter"},
    ))
    app._log_ai_usage = MagicMock(return_value=1)
    app.execute_insert_return_id = MagicMock(return_value=1)
    app.current_session_id = 7

    result = app._generate_questions_for_fact(1, "Fact text")

    assert result == []
    app._log_ai_usage.assert_called_once()
    kwargs = app._log_ai_usage.call_args.kwargs
    assert kwargs["cost"] == 0.000998
    assert kwargs["status"] == "FAILED"
    assert kwargs["input_tokens"] == 135
    assert kwargs["output_tokens"] == 400


def test_generate_questions_logs_usage_on_transport_failure(monkeypatch):
    """Timeouts/connection errors still get a FAILED row so failures stay visible."""
    app = _prepare_ai_app()
    monkeypatch.setattr(config, "get_openrouter_api_key", lambda: "key")
    app._call_openrouter_ai_for_questions = MagicMock(return_value=(
        [], {"status": "FAILED", "latency_ms": 30000,
             "model": "deepseek/deepseek-v4-pro", "provider": "openrouter"},
    ))
    app._log_ai_usage = MagicMock(return_value=1)
    app.execute_insert_return_id = MagicMock(return_value=1)
    app.current_session_id = 7

    app._generate_questions_for_fact(1, "Fact text")

    app._log_ai_usage.assert_called_once()
    assert app._log_ai_usage.call_args.kwargs["status"] == "FAILED"


# --- design token wiring -----------------------------------------------------

def test_widget_colour_attributes_are_semantic():
    """Appearance-based names are gone; roles resolve from tokens."""
    import tokens_generated as tg
    app = make_app()
    factdari.FactDariApp._init_theme(app)

    assert app.GROUND == tg.DARK['bg']
    assert app.INK == tg.DARK['text']
    assert app.SURFACE == tg.DARK['surface']
    assert app.SURFACE_SUNKEN == tg.DARK['surface_sunken']
    assert app.INK_MUTED == tg.DARK['text_muted']
    assert app.RULE == tg.DARK['border']
    assert app.ACCENT == tg.DARK['accent']
    assert app.SUCCESS == tg.DARK['success']
    assert app.WARNING == tg.DARK['warning']
    assert app.DANGER == tg.DARK['danger']


def test_old_appearance_colour_attributes_are_removed():
    app = make_app()
    factdari.FactDariApp._init_theme(app)
    for dead in ('BG_COLOR', 'TEXT_COLOR', 'GREEN_COLOR', 'BLUE_COLOR',
                 'RED_COLOR', 'YELLOW_COLOR', 'GRAY_COLOR', 'STATUS_COLOR',
                 'LISTBOX_BG_COLOR', 'TITLE_BG_COLOR',
                 'BRAND_FACT_COLOR', 'BRAND_DARI_COLOR'):
        assert not hasattr(app, dead), f"{dead} should have been renamed"


def test_no_literal_hex_colours_in_factdari():
    """Every colour must resolve through a token."""
    import io
    import os
    import re
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'factdari.py')
    source = io.open(path, encoding='utf-8').read()
    literals = re.findall(r'#[0-9a-fA-F]{6}\b', source)
    assert literals == [], f"literal hex colours found: {sorted(set(literals))}"


def test_factdari_only_reads_config_keys_that_exist():
    """Guards against config.py and factdari.py drifting apart.

    The suite builds FactDariApp with __new__, so __init__ never runs and a
    missing UI_CONFIG key would otherwise only surface when the widget is
    launched by hand.
    """
    import io
    import os
    import re
    import config
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'factdari.py')
    source = io.open(path, encoding='utf-8').read()
    referenced = set(re.findall(r"UI_CONFIG\[['\"]([a-z_]+)['\"]\]", source))
    referenced |= set(re.findall(r"UI_CONFIG\.get\(['\"]([a-z_]+)['\"]", source))
    missing = sorted(k for k in referenced if k not in config.UI_CONFIG)
    assert missing == [], f"factdari.py reads UI_CONFIG keys that no longer exist: {missing}"


def _factdari_source():
    import io
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'factdari.py')
    return io.open(path, encoding='utf-8').read()


def _blank_out_comments(source):
    """Replace comment text with spaces, character-for-character, so line
    numbers and byte offsets in the un-commented source stay aligned with the
    original file. Uses tokenize (not a naive '#' split) so a literal '#'
    inside a string or raw-string regex (e.g. the markdown heading pattern
    elsewhere in factdari.py) is never mistaken for a comment marker.
    """
    import io
    import tokenize

    chars = list(source)
    lines = source.splitlines(keepends=True)
    line_start_offset = [0]
    for line in lines:
        line_start_offset.append(line_start_offset[-1] + len(line))

    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            srow, scol = tok.start
            erow, ecol = tok.end
            start = line_start_offset[srow - 1] + scol
            end = line_start_offset[erow - 1] + ecol
            for i in range(start, end):
                chars[i] = ' '
    return ''.join(chars)


def _enclosing_call_statement(source, match_start):
    """Return the full `name(...)` statement that contains position
    match_start, by walking outward to the nearest unmatched '(' and then
    forward to its matching ')' (tracking nesting depth). This finds the
    real end of a multi-line tk.Button(...)/config(...) call instead of
    guessing with a fixed-width character window, which can either cut off
    a wrapped fg= argument or bleed into an unrelated following statement.
    """
    depth = 0
    i = match_start
    start = None
    while i > 0:
        i -= 1
        if source[i] == ')':
            depth += 1
        elif source[i] == '(':
            if depth == 0:
                start = i
                break
            depth -= 1
    if start is None:
        return source[match_start:match_start + 200]

    depth = 0
    j = start
    while j < len(source):
        if source[j] == '(':
            depth += 1
        elif source[j] == ')':
            depth -= 1
            if depth == 0:
                return source[start:j + 1]
        j += 1
    return source[start:]


class TestWidgetFilledControlsMeetAA:
    """Spec 7.1: fg=self.INK on a filled control measured 2.05-2.73:1 against
    the current dark palette, below the 4.5:1 AA text threshold. The fix
    exposes tokens_generated.DARK['accent_ink'] to the widget as
    UI_CONFIG['on_fill'] and re-points every filled control's fg at it.

    Round 1 fix: a fixed-width scan found three Cancel/Close buttons filled
    with bg=self.INK_MUTED at 2.99:1 (fg=INK on INK_MUTED) — spec 7.1 only
    ever enumerated accent/success/danger/warning, but a muted-fill button
    fails AA by the same mechanism, so ink_muted is covered here too.
    """

    FILLS = ('accent', 'success', 'danger', 'warning', 'ink_muted')

    def test_on_fill_ink_is_exposed_to_the_widget(self):
        assert 'on_fill' in config.UI_CONFIG

    @pytest.mark.parametrize("fill", FILLS)
    def test_on_fill_ink_clears_aa_on_every_filled_control(self, fill):
        from scripts.build_tokens import contrast_ratio
        ratio = contrast_ratio(config.UI_CONFIG['on_fill'], config.UI_CONFIG[fill])
        assert ratio >= 4.5, f"on_fill on {fill} is {ratio:.2f}:1"

    def test_no_filled_control_still_paints_ink(self):
        """Every bg=self.<FILL> or selectbackground=self.<FILL> control
        (accent/success/danger/warning, and ink_muted — a muted fill is
        still a filled control) must pair with fg=self.ON_FILL /
        selectforeground=self.ON_FILL, not the INK variant.

        Comments are stripped first (via tokenize, so string literals
        containing '#' are untouched) and each candidate is checked against
        the whole enclosing call statement, found by walking out to the
        nearest unmatched '(' and forward to its matching ')' — not a fixed
        character window. A fixed window is exactly what produced a false
        positive during review: it spilled past a filled button into the
        next line's text, at 260 chars. It also happened to point at a real
        bug (three bg=self.INK_MUTED Cancel/Close buttons at 2.99:1), but
        that was luck, not the scan being correct — a real regression must
        not depend on a window happening to be wide enough. The offending
        pattern is matched with a trailing word boundary so a legitimate
        fg=self.INK_MUTED can never be mistaken for the forbidden fg=self.INK
        (the same class of bug as an 'ai-category' substring matching inside
        'ai-category-chart').

        A second pass at spec 7.1 found the vocabulary above too narrow: the
        Manage-Categories listbox pairs selectbackground=self.SUCCESS with
        selectforeground=self.INK (2.07:1, the worst ratio in the whole 7.1
        table) — neither token contains a bare 'bg=' or 'fg=' substring, so
        the original scan walked right past it. That pair is checked in its
        own loop below rather than folded into the bg=/fg= alternation: a
        Listbox legitimately carries both a base bg=self.SURFACE,
        fg=self.INK pair (correct — INK on SURFACE passes AA) and a
        select* pair in the same constructor call, so matching
        'selectbackground' but checking for a bare 'fg=self.INK' would flag
        the correct base pair as an offender. activebackground/
        activeforeground/highlightbackground are not included: factdari.py
        never pairs any of them with a fill colour (the one
        activebackground use is bg=self.GROUND, not a fill), so adding
        those tokens would only be dead pattern-matching.
        """
        import re

        source = _blank_out_comments(_factdari_source())
        offenders = []
        for match in re.finditer(r'bg=self\.(?:ACCENT|SUCCESS|DANGER|WARNING|INK_MUTED)\b', source):
            statement = _enclosing_call_statement(source, match.start())
            if re.search(r'fg=self\.INK\b', statement):
                line = source[:match.start()].count('\n') + 1
                offenders.append(line)
        for match in re.finditer(r'selectbackground=self\.(?:ACCENT|SUCCESS|DANGER|WARNING|INK_MUTED)\b', source):
            statement = _enclosing_call_statement(source, match.start())
            if re.search(r'selectforeground=self\.INK\b', statement):
                line = source[:match.start()].count('\n') + 1
                offenders.append(line)
        assert offenders == [], f"filled controls still using INK at lines {offenders}"

    def test_option_add_select_background_pairs_with_on_fill_foreground(self):
        """The category dropdown styles its popup listbox via
        root.option_add(...) rather than widget constructor kwargs — a
        different shape entirely from the bg=/fg= calls above (two separate
        statements, not one call), so it needs its own check.

        Whenever '*<path>selectBackground' is option_add'd to a fill colour,
        the matching '*<path>selectForeground' must be option_add'd to
        self.ON_FILL. Before the fix, only selectBackground was set, so the
        highlighted dropdown item fell back to fg=self.INK (2.07:1) or the
        platform default white (2.54:1) — both fail AA.
        """
        import re

        source = _blank_out_comments(_factdari_source())
        fill_pattern = re.compile(
            r"option_add\(\s*'([^']*?)selectBackground'\s*,\s*self\."
            r"(?:ACCENT|SUCCESS|DANGER|WARNING|INK_MUTED)\b")
        missing = []
        for match in fill_pattern.finditer(source):
            prefix = match.group(1)
            fg_pattern = re.compile(
                r"option_add\(\s*'" + re.escape(prefix) + r"selectForeground'"
                r"\s*,\s*self\.ON_FILL\b")
            if not fg_pattern.search(source):
                line = source[:match.start()].count('\n') + 1
                missing.append(line)
        assert missing == [], (
            f"option_add selectBackground at lines {missing} has no matching "
            f"selectForeground pinned to self.ON_FILL")
