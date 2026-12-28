import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
import technicals as TS, webpage


def world(n=420, m=40, seed=3):
    """Forty liquid stocks: S0 climbs and S1 falls all year; the rest wander."""
    rng = np.random.default_rng(seed); idx = pd.bdate_range("2025-01-01", periods=n)
    r = rng.normal(0, .008, (n, m)); r[:, 0] += .004; r[:, 1] -= .004
    C = pd.DataFrame(100 * np.exp(np.cumsum(r, 0)), index=idx, columns=[f"S{i}" for i in range(m)])
    return C


def panels(C, fo=("S0", "S1")):
    one = pd.DataFrame(1.0, index=C.index, columns=C.columns); n = len(C)
    return dict(C=C, H=C * 1.002, L=C * .998, O=C.shift(1).fillna(C), DQ=one * 1e6, TQ=one * 2e6, nifty=pd.Series(100.0, index=C.index), dates=list(C.index), syms=list(C.columns), N=n, T=n - 1,
                memberships={"fo": list(fo)}, patterns=None)


def flat_then(C, sym, move, days=70, at=3):
    """The last `days` sessions held flat at the level reached, then a move `at` sessions before the end."""
    C = C.copy(); j = C.columns.get_loc(sym); base = C.iloc[-days, j]; C.iloc[-days:, j] = base; C.iloc[-at:, j] = base * (1 + move); return C


def test_a_fresh_high_in_a_strong_stock_is_bullish_and_a_plain_new_low_is_not_listed():
    C = flat_then(flat_then(world(), "S0", .05), "S1", -.05); X = TS.build(panels(C))
    up = {r["sym"]: r for r in X["up"]}
    assert up["S0"]["kind"] == "close55" and up["S0"]["ago"] == 2 and up["S0"]["score"] >= 80 and up["S0"]["fo"]
    assert X["score"]["S1"] <= 20 and "S1" not in {r["sym"] for r in X["down"]}                    # tested, no edge
    assert abs(up["S0"]["level"] - C["S0"].iloc[-10]) < 1e-9                                       # the level is the old closing high


def test_an_upside_break_in_a_weak_stock_is_listed_as_bearish_not_bullish():
    X = TS.build(panels(flat_then(world(), "S1", .05)))
    assert "S1" not in {r["sym"] for r in X["up"]} and [r["kind"] for r in X["down"] if r["sym"] == "S1"] == ["rally"]


def test_a_break_that_fell_back_or_is_old_drops_off():
    C = flat_then(world(), "S0", .05, at=5); C.iloc[-1, 0] = C["S0"].iloc[-20] * .99
    assert "S0" not in {r["sym"] for r in TS.build(panels(C))["up"]}                               # closed back under the level
    assert "S0" not in {r["sym"] for r in TS.build(panels(flat_then(world(), "S0", .05, at=TS.FRESH + 2)))["up"]}


def test_nothing_looks_ahead_and_thin_or_young_stocks_are_not_ranked():
    C = world(); M = panels(C); ok = TS.liquid(C, M["TQ"]) & C.notna(); full = TS.strength(C, M["H"], M["nifty"], ok)
    cut = C.iloc[:-30]; part = TS.strength(cut, M["H"].iloc[:-30], M["nifty"].iloc[:-30], ok.iloc[:-30])
    pd.testing.assert_series_equal(full.iloc[-31], part.iloc[-1])
    M["TQ"] = M["TQ"].copy(); M["TQ"]["S0"] = 1.0; C2 = C.copy(); C2.iloc[:-100, 5] = np.nan; M["C"] = C2; M["H"] = C2 * 1.002
    X = TS.build(M); assert "S0" not in X["score"] and "S5" not in X["score"] and X["scanned"] == 38
    assert TS.build(panels(C.iloc[:200])) is None


def test_a_pattern_break_beats_a_closing_high_and_setups_go_to_the_watch_line():
    C = flat_then(world(), "S0", .05); M = panels(C); T = M["T"]
    row = lambda sym, st, brk: dict(sym=sym, status=st, level=100.0, close=98.0, daily=dict(brk=brk))
    X0 = TS.build(M); strong = [s for s, v in X0["score"].items() if v >= 80 and s != "S0" and s not in {r["sym"] for r in X0["up"]}][0]
    M["patterns"] = {"daily": None, "weekly": {"found": {"ascending": [row("S0", "BREAKOUT", T - 4), row(strong, "SETUP", None)], "descending": [row(strong, "SETUP", None)], "rectangle": []}}}
    M["patterns"]["weekly"]["found"]["descending"].append(row("S1", "BREAKDOWN", T - 2)); assert [r["kind"] for r in TS.build(M)["down"] if r["sym"] == "S1"] == ["weekly"]
    X = TS.build(M); assert [r["kind"] for r in X["up"] if r["sym"] == "S0"] == ["weekly"] and X["up"][0]["sym"] == "S0"
    assert [(w["sym"], w["side"]) for w in X["watch"]] == [(strong, "up")]


def replay():
    g = lambda a, n=400: {c: {h: dict(n=n, avg=a, median=a, right=52.0, months=20, months_right=12) for h in ("10", "20", "40", "60")} for c in ("all", "fo", "first", "second", "nifty_up", "nifty_down")}
    G = {k: g(1.5) for k in ("up", "up_weekly", "old_up")} | {k: g(-1.2) for k in ("bear", "breakdown", "lows", "rally", "old_down")}; G["breakdown"]["fo"]["60"]["avg"] = 2.4; G["rally"]["fo"]["60"]["n"] = 5
    return dict(sessions=735, asof="2026-12-24", baseline={h: dict(n=9, median=-1.0, above=44.0) for h in ("20", "60")}, groups=G)


def test_the_shortlist_view_shows_the_record_and_says_when_a_side_has_not_worked():
    M = panels(flat_then(flat_then(world(), "S0", .05), "S1", .05)); M["technicals"] = TS.build(M); M["technical_replay"] = replay(); M["unresolved"] = set(); M["results"] = []
    h = webpage.tab_shortlist(M)
    assert 'data-s="S0"' in h and "New 55-day closing high" in h and "Rally in a weak stock" in h and "+1.5%" in h and "<svg" not in h            # charts are drawn in the browser
    fo = h[h.index('class="slcol down"'):]; every, only = fo[:fo.index('<ol>')].split('data-rec="fo"')
    assert "tended to rebound" not in every and "tended to rebound" in only and "rallies in weak stocks" not in only                              # five cases are too few to quote
    M["technical_replay"] = None; assert "Past record" not in webpage.tab_shortlist(M) and "about a year" in webpage.tab_shortlist({})
    M |= dict(cash_accumulation=None, cash_tracking=None, high52=pd.DataFrame(), breakout_bases=pd.DataFrame())
    fl = [f for f in webpage.screen_flags(M)["S0"]["fl"] if f["g"] == "tech"][0]; assert fl["sub"] == "shortlist" and fl["t"] == "up"


def test_the_shipped_replay_has_what_the_page_reads():
    R = TS.load_replay(); assert {"up", "up_weekly", "bear", "breakdown", "rally", "lows", "old_up", "old_down"} <= set(R["groups"]) and {"20", "60"} <= set(R["baseline"])
    for g in R["groups"].values(): assert {"all", "fo", "first", "second"} <= set(g)
