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
