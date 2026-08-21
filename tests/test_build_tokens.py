"""The generated tokens.css must never drift from design_tokens.py."""
import io
import os

import design_tokens as dt
from scripts import build_tokens

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_CSS = os.path.join(REPO_ROOT, "static", "css", "tokens.css")


def test_committed_tokens_css_matches_generator():
    """Regenerate and compare. Fails if tokens.css is stale."""
    on_disk = io.open(TOKENS_CSS, encoding="utf-8").read()
    assert on_disk == build_tokens.render_css(), (
        "static/css/tokens.css is stale. Run: python scripts/build_tokens.py"
    )


def test_light_palette_is_defined_on_bare_root():
    """Light must be the un-stamped default, not hidden behind a media query."""
    css = build_tokens.render_css()
    bare_root = css.split("@media")[0]
    for token, value in dt.LIGHT.items():
        assert f"--{token.replace('_', '-')}: {value};" in bare_root


def test_dark_overrides_exist_for_both_system_and_explicit():
    css = build_tokens.render_css()
    assert "@media (prefers-color-scheme: dark)" in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css


def test_every_dark_token_is_overridden_by_the_explicit_stamp():
    css = build_tokens.render_css()
    dark_section = css.split(':root[data-theme="dark"]')[1]
    for token, value in dt.DARK.items():
        assert f"--{token.replace('_', '-')}: {value};" in dark_section


def test_system_dark_block_carries_the_full_dark_palette():
    """A partial override would leave one theme's text on the other's ground."""
    css = build_tokens.render_css()
    media_block = css.split("@media (prefers-color-scheme: dark)")[1].split("}")[0]
    for token, value in dt.DARK.items():
        assert f"--{token.replace('_', '-')}: {value};" in media_block


def test_categorical_ramps_are_emitted():
    css = build_tokens.render_css()
    for i, colour in enumerate(dt.CATEGORICAL_LIGHT, start=1):
        assert f"--cat-{i}: {colour};" in css
    for i, colour in enumerate(dt.CATEGORICAL_DARK, start=1):
        assert f"--cat-{i}: {colour};" in css


def test_radius_and_shadow_are_flat():
    css = build_tokens.render_css()
    assert "--radius: 0;" in css
    assert "--shadow: none;" in css


def test_type_scale_is_emitted():
    css = build_tokens.render_css()
    for role, spec in dt.TYPE_SCALE.items():
        assert f"--fs-{role}: {spec['size']}px;" in css
        assert f"--lh-{role}: {spec['line_height']};" in css
        assert f"--fw-{role}: {spec['weight']};" in css


def test_font_families_are_emitted():
    css = build_tokens.render_css()
    assert "--font-ui:" in css
    assert "--font-mono:" in css


def test_generated_file_is_marked_do_not_edit():
    assert "DO NOT EDIT" in build_tokens.render_css()


def test_write_css_reports_no_change_when_current(tmp_path):
    target = tmp_path / "tokens.css"
    assert build_tokens.write_css(str(target)) is True
    assert build_tokens.write_css(str(target)) is False
