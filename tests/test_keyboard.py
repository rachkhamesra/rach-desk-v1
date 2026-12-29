"""Keyboard control: the page carries the script, the help list and the button, and the old Enter-only search handler is gone."""
import re, keyboard, webpage


def test_the_page_is_built_with_the_keyboard_script_help_and_styles():
    src = open(webpage.__file__, encoding="utf-8").read()
    for part in ("JS + keyboard.JS", "CSS + keyboard.CSS", "{keyboard.BUTTON}", "{keyboard.DIALOG}"): assert part in src
    for key, does in keyboard.KEYS: assert f"<dt>{key}</dt><dd>{does}</dd>" in keyboard.DIALOG


def test_the_search_list_is_walked_with_the_arrows_and_enter_opens_the_highlight():
    assert "ArrowDown:1,ArrowUp:-1" in keyboard.JS and "pick(x.dataset.s)" in keyboard.JS and "aria-activedescendant" in keyboard.JS
    assert "getElementById('q').onkeydown" not in webpage.JS                       # Enter used to open the first match whatever was highlighted


def test_a_link_without_a_stock_is_left_alone():
    assert "closest('a.stk');" not in webpage.JS                                   # the pharma "full page" link has the style but names no stock


def test_colours_are_named_roles():
    assert not re.search(r"#[0-9a-fA-F]{3,6}\\b(?=[;} ,)])", keyboard.CSS)
