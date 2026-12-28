"""The dark and light tones: both complete and readable, and no part of the page bypasses them."""
import inspect, re
import pytest
import theme, webpage


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_text_is_readable_in_both_tones(mode):
    v = theme.TONES[mode]
    for surface in ("bg", "panel", "inset"):
        for role in ("ink", "ink2", "mut", "ac", "g", "r", "am", "blue", "vio", "teal", "pink", "org", "yel", "lime", "slate2"):
            assert theme.contrast(v[role], v[surface]) >= 4.5, (role, surface)
    for fill in ("ac", "am", "g", "r", "blue", "ink"):
        assert theme.contrast(v["on"], v[fill]) >= 4.5, fill
    for cell in ("hg", "hr", "hb"):
        for share in (.3, .6, .85): assert theme.contrast(v["ink"], theme.mix(v[cell], v["panel"], share)) >= 4, cell


def test_both_tones_define_the_same_roles_and_the_page_uses_only_those():
    roles = {frozenset(v) for v in theme.TONES.values()}
    assert len(roles) == 1
    src = inspect.getsource(webpage)
    used = set(re.findall(r"var\(--([a-z0-9]+)\)", src)) - {"mono", "sans"}
    assert used <= set(next(iter(roles))), used - set(next(iter(roles)))


def test_no_fixed_colour_is_left_in_the_page_so_nothing_stays_dark_in_light_mode():
    src = inspect.getsource(webpage).replace('content="#0a0a0a"', "")                       # the browser bar's first colour, replaced by the script
    assert not re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", src)


def test_the_choice_applies_before_the_first_paint_and_dark_is_the_default():
    assert webpage.HTML.index("%%THEME%%") < webpage.HTML.index("%%CSS%%")
    assert "m==='light'?'light':'dark'" in theme.HEAD_JS and theme.css().startswith(":root{color-scheme:dark;") and theme.css().count("color-scheme:") == 2
    assert 'id="thbtn"' in theme.BUTTON and "getElementById('thbtn')" in webpage.JS
