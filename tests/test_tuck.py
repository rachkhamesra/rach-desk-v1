import webpage

LONG = "Every qualifying day closes higher, on more delivered shares than usual, while open interest falls. " * 2


def test_long_explanations_fold_and_keep_their_words():
    html = webpage.tuck(f'<h2>T</h2><div class="subl">Sub</div><p class="desc">{LONG}<b>x</b></p><h3 class="cashsub">H</h3><p class="desc">{LONG}</p><p class="desc">{LONG}</p>')
    assert html.count('<details class="why">') == 3 and html.count(LONG) == 3 and "<b>x</b>" in html
    assert '<span class="subl">Sub</span>' in html and '<h3 class="cashsub">H</h3><i' in html and html.count("About this") == 1


def test_short_lines_stay_and_cautions_keep_their_label():
    short = '<div class="subl">Sub</div><p class="desc">Sorted by the day.</p>'
    assert webpage.tuck(short) == short
    care = webpage.tuck('<div class="expnote"><b>Read with care.</b> Model estimates.</div>')
    assert "<span>Read with care</span>" in care and "Model estimates." in care


def test_explanations_in_a_row_share_a_line():
    html = webpage.tuck(f'<p class="desc">{LONG}</p><div class="expnote"><b>Read with care.</b> Estimates.</div><p>x</p>')
    assert html.startswith('<div class="whys"><details') and html.endswith("</details></div><p>x</p>") and html.count("</details>") == 2


def test_tabs_open_with_a_title_a_line_and_then_buttons():
    import re
    html = webpage.tab_catalysts({"results": [], "syms": [], "dates": [__import__("pandas").Timestamp("2026-12-28")], "unresolved": [], "memberships": {}, "market_cap_cr": {}})
    assert re.match(r'<h2>Catalysts</h2><div class="subl">[^<]+</div><div class="subtabs"', html)


def test_sub_tabs_inside_a_shared_button_row_still_find_their_views():
    src = open(webpage.__file__, encoding="utf-8").read()
    assert "root=subRoot(bar)" in src and "function subRoot(bar){return (bar.closest('.btnrow')||bar).parentElement}" in src
    assert "closest('.subtabs').parentElement" not in src          # looked inside the row itself, so Copy Table on 52W Highs opened nothing
