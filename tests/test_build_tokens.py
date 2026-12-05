"""The generated artifact must never drift from tokens.json."""
import io
import os

from scripts import build_tokens as bt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_PY = os.path.join(REPO_ROOT, "tokens_generated.py")

TOKENS = bt.load_tokens()


def _read(path):
    return io.open(path, encoding="utf-8").read()


def test_committed_tokens_py_matches_generator():
    assert _read(TOKENS_PY) == bt.render_python(), (
        "tokens_generated.py is stale. Run: python scripts/build_tokens.py"
    )


def test_generated_file_is_marked_do_not_edit():
    assert "DO NOT EDIT" in _read(TOKENS_PY)


def test_generated_python_exposes_the_expected_names():
    import tokens_generated as tg
    assert tg.DARK == TOKENS["palette"]["dark"]
    assert tg.WIDGET_TYPE == TOKENS["widget_type"]
    assert tg.FONTS == TOKENS["fonts"]


def test_committed_tokens_css_matches_generator():
    assert _read(bt.CSS_PATH) == bt.render_css(), (
        "static/css/tokens.css is stale. Run: python scripts/build_tokens.py"
    )


def test_generated_css_is_marked_do_not_edit():
    assert "DO NOT EDIT" in _read(bt.CSS_PATH)


def test_generated_css_carries_every_web_token():
    css = _read(bt.CSS_PATH)
    web = TOKENS["web"]
    for key, value in web["palette"].items():
        assert f"--{key.replace('_', '-')}: {value};" in css
    for ramp, steps in web["ramps"].items():
        for index, value in enumerate(steps, start=1):
            assert f"--{ramp.replace('_', '-')}-{index}: {value};" in css
    for n, colours in enumerate(web["categories"], start=1):
        assert f"--cat-{n}-soft: {colours['soft']};" in css
        assert f"--cat-{n}-mid: {colours['mid']};" in css
        assert f"--cat-{n}: {colours['strong']};" in css
        assert f'[data-hue="{n}"] {{' in css
    assert '--font-ui: "Libre Franklin", "Segoe UI", system-ui, sans-serif;' in css


def test_write_if_changed_reports_no_change_when_current(tmp_path):
    target = tmp_path / "out.txt"
    assert bt.write_if_changed(str(target), "hello") is True
    assert bt.write_if_changed(str(target), "hello") is False
    assert bt.write_if_changed(str(target), "goodbye") is True
