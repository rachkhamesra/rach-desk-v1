"""The day's intelligence: the store's rules, the shipped days, and how the Today page shows them."""
import copy, os
import pandas as pd
import intel, webpage

SRC = [["CNBC-TV18", "https://example.com/a"]]


def day(date, *threads, **k):
    return dict(dict(date=date, headline="A headline", story=["One paragraph."], threads=list(threads), industries=[], voices=[]), **k)


def th(key="gold", stance="new", **k):
    return dict(dict(key=key, title="Gold loans", stance=stance, today="Said today.", industries=["Lenders"], src=SRC), **k)


def test_the_shipped_days_keep_the_rules_and_the_story_file_is_current():
    days = intel.read(); assert days and intel.problems(days) == []
    assert open(os.path.join(intel.ROOT, "STORY.md"), encoding="utf-8").read() == intel.story_md(days)


def test_a_thread_can_only_build_on_or_contradict_an_earlier_stored_day():
    first = day("2026-01-01", th()); ok = day("2026-01-02", th(stance="against", before="Said before.", before_date="2026-01-01"))
    assert intel.problems([first, ok]) == []
    for change, words in ((dict(before_date="2025-12-31"), "not an earlier stored day"), (dict(before_date="2026-01-02"), "not an earlier stored day"), (dict(before=""), "before: empty"), (dict(key="oil"), "not an earlier stored day")):
        bad = copy.deepcopy(ok); bad["threads"][0].update(change)
        assert any(words in p for p in intel.problems([first, bad])), change
    assert any("marked new but first seen" in p for p in intel.problems([first, day("2026-01-02", th())]))


def test_missing_links_long_text_and_unknown_labels_are_refused():
    assert any("at least one source" in p for p in intel.problems([day("2026-01-01", th(src=[]))]))
    assert any("https link" in p for p in intel.problems([day("2026-01-01", th(src=[["X", "javascript:alert(1)"]]))]))
    assert any("the limit is" in p for p in intel.problems([day("2026-01-01", th(today="x" * 500))]))
    assert any("stance must be" in p for p in intel.problems([day("2026-01-01", th(stance="maybe"))]))
    assert any("effect must be" in p for p in intel.problems([day("2026-01-01", industries=[dict(name="Banks", effect="up", why="x")])]))
    assert any("two files" in p for p in intel.problems([day("2026-01-01"), day("2026-01-01")]))


def test_threads_gather_their_history_latest_first():
    T = intel.threads([day("2026-01-01", th("a"), th("b")), day("2026-01-02", th("b", "builds", before="x", before_date="2026-01-01"))])
    assert [t["key"] for t in T] == ["b", "a"] and [p[0] for p in T[0]["points"]] == ["2026-01-01", "2026-01-02"]


def M_with(days):
    return dict(intel=days, memberships={"top1000": ["AAA"]}, unresolved=set(), dates=[pd.Timestamp("2026-01-02")], results=[])


def test_the_today_section_shows_contradictions_first_links_known_stocks_and_escapes_text():
    d2 = day("2026-01-02", th("b", "builds", title="Builds", before="b", before_date="2026-01-01"), th("a", "against", title="Against <x>", before="Old <view>.", before_date="2026-01-01"),
             industries=[dict(name="Banks", effect="hurt", why="Costs.", stocks=["AAA", "ZZZ"])], voices=[dict(sym="AAA", company="A Ltd", said="Said.", src=SRC * 2)])
    h = webpage.intel_html(M_with([day("2026-01-01", th("a"), th("b"), headline="Yesterday"), d2]))
    assert h.index("Against &lt;x&gt;") < h.index(">Builds") and "<view>" not in h and "1 Jan:" in h
    assert 'data-s="AAA"' in h and 'data-s="ZZZ"' not in h and "<b>ZZZ</b>" in h
    assert "2 FROM 1 COMPANY" in h and "EARLIER DAYS · 1" in h and "Yesterday" in h
    assert webpage.intel_html(M_with([])) == ""


def test_guidance_shifts_is_gone_from_catalysts():
    import inspect
    assert not hasattr(webpage, "tab_guidance_shifts") and "GUIDANCE" not in inspect.getsource(webpage.tab_catalysts)


def test_the_section_is_one_set_of_rows_that_group_the_industries_and_carry_no_result_badges():
    d = day("2026-01-02", th(), industries=[dict(name="Mix", effect="mixed", why="w"), dict(name="Up", effect="helped", why="w"), dict(name="Down", effect="hurt", why="w", stocks=["AAA"])])
    M = M_with([d]); M["_next_result"] = {"AAA": dict(event_date=pd.Timestamp("2026-01-09"))}
    h = webpage.intel_html(M)
    assert h.index(">Down<") < h.index(">Up<") < h.index(">Mix<") and h.count('class="inrow"') == 4      # hurt, helped, mixed, then the one topic
    assert "RESULT" not in h and "ingrid" not in h
