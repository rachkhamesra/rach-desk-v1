"""The colour schemes: every one is complete and readable in both modes, and no part of the page bypasses them."""
import inspect, re
import pytest
import theme, webpage


@pytest.mark.parametrize("scheme", theme.SCHEMES)
@pytest.mark.parametrize("mode", ["dark", "light"])
def test_text_is_readable_in_every_scheme_and_mode(scheme, mode):
    v = theme.values(scheme, mode)
    for surface in ("bg", "panel", "inset"):
        for role in ("ink", "ink2", "mut", "ac", "g", "r", "am", "blue", "vio", "teal", "pink", "org", "yel", "lime", "slate2"):
            assert theme.contrast(v[role], v[surface]) >= 4.5, (role, surface)
    for fill in ("ac", "am", "g", "r", "blue", "ink"):
        assert theme.contrast(v["on"], v[fill]) >= 4.5, fill
    for cell in ("hg", "hr", "hb"):
        for share in (.3, .6, .85): assert theme.contrast(v["ink"], theme.mix(v[cell], v["panel"], share)) >= 4, cell


def test_every_scheme_defines_the_same_roles_and_the_page_uses_only_those():
    roles = {frozenset(theme.values(s, m)) for s in theme.SCHEMES for m in ("dark", "light")}
    assert len(roles) == 1
    src = inspect.getsource(webpage)
    used = set(re.findall(r"var\(--([a-z0-9]+)\)", src)) - {"mono", "sans"}
    assert used <= set(next(iter(roles))), used - set(next(iter(roles)))


def test_no_fixed_colour_is_left_in_the_page_so_nothing_stays_dark_in_light_mode():
    src = inspect.getsource(webpage).replace('content="#0a0a0a"', "")                       # the browser bar's first colour, replaced by the script
    assert not re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", src)


def test_the_picks_apply_before_the_first_paint_and_only_known_values_are_used():
    assert webpage.HTML.index("%%THEME%%") < webpage.HTML.index("%%CSS%%")
    assert "|".join(theme.SCHEMES) in theme.HEAD_JS and "desk-mode" in theme.HEAD_JS
    assert theme.css().startswith(":root{color-scheme:dark;") and theme.css().count("data-scheme=") == 2 * len(theme.SCHEMES)
    assert all(f'data-scheme-pick="{k}"' in theme.picker() for k in theme.SCHEMES)
