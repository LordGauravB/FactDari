"""The generated artifacts must never drift from tokens.json."""
import io
import os

import pytest

from scripts import build_tokens as bt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_CSS = os.path.join(REPO_ROOT, "static", "css", "tokens.css")
TOKENS_PY = os.path.join(REPO_ROOT, "tokens_generated.py")

TOKENS = bt.load_tokens()


def _read(path):
    return io.open(path, encoding="utf-8").read()


def test_committed_tokens_css_matches_generator():
    assert _read(TOKENS_CSS) == bt.render_css(), (
        "static/css/tokens.css is stale. Run: python scripts/build_tokens.py"
    )


def test_committed_tokens_py_matches_generator():
    assert _read(TOKENS_PY) == bt.render_python(), (
        "tokens_generated.py is stale. Run: python scripts/build_tokens.py"
    )


@pytest.mark.parametrize("path", [TOKENS_CSS, TOKENS_PY])
def test_generated_files_are_marked_do_not_edit(path):
    assert "DO NOT EDIT" in _read(path)


def test_light_palette_is_defined_on_bare_root():
    css = bt.render_css()
    bare = css.split(":root {", 1)[1].split("}", 1)[0]
    for name, value in TOKENS["palette"]["light"].items():
        assert f"--{name.replace('_', '-')}: {value};" in bare


def test_dark_overrides_exist_for_both_system_and_explicit():
    css = bt.render_css()
    assert '@media (prefers-color-scheme: dark)' in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css
    assert ':root[data-theme="light"]' in css


def test_color_scheme_is_stamped_per_theme():
    """color-scheme: light dark lets the OS override the chosen theme, so a
    user picking Light on a dark OS gets dark scrollbars and dropdowns."""
    css = bt.render_css()
    dark_block = css.split(':root[data-theme="dark"] {', 1)[1].split('}', 1)[0]
    light_block = css.split(':root[data-theme="light"] {', 1)[1].split('}', 1)[0]
    assert 'color-scheme: dark' in dark_block
    assert 'color-scheme: light' in light_block


def test_base_css_does_not_also_set_color_scheme():
    """One source of truth: the generator owns theme resolution."""
    import io, os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    base = io.open(os.path.join(root, 'static', 'css', 'base.css'), encoding='utf-8').read()
    assert 'color-scheme' not in base


@pytest.mark.parametrize("token", sorted(TOKENS["palette"]["dark"]))
def test_every_dark_token_is_overridden_by_the_explicit_stamp(token):
    css = bt.render_css()
    block = css.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
    value = TOKENS["palette"]["dark"][token]
    assert f"--{token.replace('_', '-')}: {value};" in block


def test_system_dark_block_carries_the_full_dark_palette():
    css = bt.render_css()
    block = css.split(':root:not([data-theme="light"]) {', 1)[1].split("}", 1)[0]
    for name, value in TOKENS["palette"]["dark"].items():
        assert f"--{name.replace('_', '-')}: {value};" in block, (
            f"partial override: {name} missing from the system-dark block"
        )


def test_categorical_ramps_are_emitted():
    css = bt.render_css()
    for i, colour in enumerate(TOKENS["categorical"]["light"], start=1):
        assert f"--cat-{i}: {colour};" in css
    for i, colour in enumerate(TOKENS["categorical"]["dark"], start=1):
        assert f"--cat-{i}: {colour};" in css


def test_radius_and_elevation_reach_the_stylesheet():
    css = bt.render_css()
    assert f"--radius: {TOKENS['spacing']['radius']};" in css
    assert f"--radius-pill: {TOKENS['spacing']['radius_pill']};" in css
    assert "--shadow: none;" not in css, (
        "a flat --shadow would silently revert Soft Depth"
    )


def test_elevation_is_emitted_into_every_theme_block():
    """A theme block that overrode colours but inherited the other theme's
    shadows would paint light-mode drop shadows over a dark card."""
    css = bt.render_css()
    blocks = {
        "system-dark": css.split(':root:not([data-theme="light"]) {', 1)[1].split("}", 1)[0],
        "explicit-dark": css.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0],
        "explicit-light": css.split(':root[data-theme="light"] {', 1)[1].split("}", 1)[0],
    }
    for label, block in blocks.items():
        theme = "light" if label.endswith("light") else "dark"
        for name, value in TOKENS["elevation"][theme].items():
            assert f"--{name.replace('_', '-')}: {value};" in block, (
                f"{label} block is missing elevation token {name}"
            )


def test_type_scale_is_emitted():
    css = bt.render_css()
    for role, spec in TOKENS["type_scale"].items():
        assert f"--fs-{role}: {spec['size']}px;" in css
        assert f"--lh-{role}: {spec['line_height']};" in css
        assert f"--fw-{role}: {spec['weight']};" in css
        assert f"--tr-{role}: {spec['tracking']};" in css


def test_text_transform_is_emitted_only_for_roles_that_declare_one():
    css = bt.render_css()
    assert "--tt-label: uppercase;" in css
    assert "--tt-body" not in css


def test_font_families_are_emitted():
    css = bt.render_css()
    assert f"--font-ui: {TOKENS['fonts']['dashboard']['ui']};" in css
    assert f"--font-mono: {TOKENS['fonts']['dashboard']['mono']};" in css


def test_reduced_motion_flattens_the_transition():
    css = bt.render_css()
    assert "@media (prefers-reduced-motion: reduce)" in css
    tail = css.split("@media (prefers-reduced-motion: reduce)", 1)[1]
    assert "--transition: none;" in tail


def test_generated_python_exposes_the_expected_names():
    import tokens_generated as tg
    assert tg.DARK == TOKENS["palette"]["dark"]
    assert tg.LIGHT == TOKENS["palette"]["light"]
    assert tg.CATEGORICAL_DARK == TOKENS["categorical"]["dark"]
    assert tg.CATEGORICAL_LIGHT == TOKENS["categorical"]["light"]
    assert tg.WIDGET_TYPE == TOKENS["widget_type"]
    assert tg.FONTS == TOKENS["fonts"]
    assert tg.SPACING == TOKENS["spacing"]
    assert tg.TYPE_SCALE == TOKENS["type_scale"]


def test_write_if_changed_reports_no_change_when_current(tmp_path):
    target = tmp_path / "out.txt"
    assert bt.write_if_changed(str(target), "hello") is True
    assert bt.write_if_changed(str(target), "hello") is False
    assert bt.write_if_changed(str(target), "goodbye") is True
