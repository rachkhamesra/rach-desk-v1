import re
import webpage


def undo(text):
    """What the page's ensurePanel does to the inert text before inserting it."""
    return text.replace("<\\/script", "</script").replace("<\\!--", "<!--")


def test_a_lazy_panel_round_trips_even_with_script_and_comment_markup_in_it():
    html = '<div>a</div><script>var x = "</script>";</script><!-- c --><script type="application/json">{"k":"<!--"}</script>'
    out = webpage.lazy_panel("patterns", html)
    assert out.startswith('<script type="text/plain" id="lazy-patterns">') and out.endswith("</script>")
    inner = out[len('<script type="text/plain" id="lazy-patterns">'):-len("</script>")]
    assert "</script" not in inner and "<!--" not in inner                                   # nothing in it can end the element or open a comment
    assert undo(inner) == html                                                                 # and it comes back exactly


def test_the_page_script_scopes_its_click_handlers_to_a_panel_and_loads_lazily():
    js = webpage.JS
    for fn in ("function bindPanel(R)", "function ensurePanel(k)", "function ensureStock(k)", "bindPanel(document)", "ensurePanel(b.dataset.t)"): assert fn in js, fn
    for cls in ("ptchip", "ptfbtn", "basetab", "h52tab", "h52cap", "urchip", "exswitchbtn", "exwd", "exrbtn", "subtab"):
        assert f"document.querySelectorAll('.{cls}')" not in js, cls                          # no handler for panel content is bound to the whole document any more
        assert f"R.querySelectorAll('.{cls}')" in js, cls
    assert "renderUpcoming();renderHeat()" not in js                                           # the calls panel is filled when it is first opened
    assert "last=m.last" in js and "[...S.c].reverse()" not in js                              # the watchlist does not need the price arrays
    assert js.count("ensureStock(cur)") == 2                                                   # both chart paths load the stock first
    assert "ALL.forEach(k=>{const S=D.stocks[k],n=S.c.length" not in js                       # no start-up pass over every stock's arrays


def test_unescape_in_the_page_matches_the_escape_in_the_server():
    m = re.search(r"p\.innerHTML=t\.textContent\.replace\((/.*?/g),'</script'\)\.replace\((/.*?/g),'<!--'\)", webpage.JS)
    assert m and m.group(1) == r"/<\\\/script/g" and m.group(2) == r"/<\\!--/g"             # the two patterns the browser uses to undo lazy_panel


def test_the_today_tab_is_first_and_links_through_to_its_sources():
    import inspect
    src = inspect.getsource(webpage.render)
    assert src.index('("today", "TODAY"') < src.index('("stocks", "STOCKS"')                 # the first tab is the one the page opens on
    assert "today-wl" in webpage.JS and "a[data-go]" in webpage.JS and "renderToday" in webpage.JS                              # the watchlist box is filled by the page; each card opens its full tab


def test_earlier_touches_get_a_whole_history_strip_only_when_some_fall_before_the_chart():
    ch = dict(full=[100.0 + (i % 7) for i in range(300)], full_first="01 Jan 24", off=150, dates=["01 Nov 26"] * 150)
    lines = [dict(a=[30, 105.0], b=[149, 105.0], role="support"), dict(a=[30, 120.0], b=[149, 108.0], role="resistance")]
    n, html = webpage.earlier_touches(ch, dict(lines=lines, touches=[[-100, 105.0], [-40, 105.0], [35, 105.0], [140, 106.0]]), start=20)
    assert n == 2 and "2 before it" in html and "4 touches in all" in html                 # two touches lie before the drawn part (negative = before the bars the chart carries)
    n, html = webpage.earlier_touches(ch, dict(lines=lines, touches=[[35, 105.0], [140, 106.0]]), start=20)
    assert n == 0 and html == ""


def test_the_jump_bar_sits_below_the_tab_bar_and_the_removed_sections_are_gone():
    import inspect
    assert ".tabs{height:42px" in webpage.CSS and ".tdjump{top:calc(42px" in webpage.CSS                 # both stick to the top: the second must start where the first ends
    src = inspect.getsource(webpage.tab_today)
    assert "td-visit" not in src and "From a call" not in src and "renderVisit" not in webpage.JS


def test_the_stock_list_starts_on_fo_and_search_looks_through_every_stock():
    M = dict(memberships={"top1000": ["AAA", "BBB"], "fo": ["BBB"], "nifty100": []})
    assert [k for k, _ in webpage.universe_choices(M)] == ["fo", "top1000"]                               # F&O first, empty lists left out
    assert "(q||wlOnly?ALL:SY).filter" in webpage.JS


def test_the_sector_map_averages_each_group_and_skips_small_ones(monkeypatch):
    import pandas as pd
    monkeypatch.setattr(webpage.sectors_mod, "load", lambda: {**{s: "Cables" for s in "ABCD"}, "E": "Tiny"})
    C = pd.DataFrame({"A": [100.0, 110], "B": [100, 100], "C": [100, 90], "D": [100, 108], "E": [100, 200]})
    rows = webpage.sector_moves({"C": C})
    assert [r[0] for r in rows] == ["Cables"] and rows[0][1] == [2.0, None, None, None] and rows[0][2][0][:2] == ["A", 10.0]
    assert rows[0][3] == 0 and webpage.sector_moves({"C": C, "market_cap_cr": {"A": 100.4, "B": 50, "E": 900}})[0][3] == 150    # market value adds up what is known; none is not an error


def test_the_page_always_opens_on_today_and_never_writes_a_stock_into_its_address():
    assert "if(D.stocks[h0])tab('stocks')" not in webpage.JS and "'#'+" not in webpage.JS
    assert "scrollRestoration='manual'" in webpage.JS and "a[data-jump]" in webpage.JS
