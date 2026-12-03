import evidence as E

RP = {"baseline": {"20": {"avg": 0.5}}, "groups": {
    "daily|ascending|BREAKOUT": {"20": {"n": 200, "avg": 2.5, "n_conf": 80, "avg_conf": 4.5}},
    "daily|rectangle|BREAKOUT": {"20": {"n": 100, "avg": 0.4, "n_conf": 10, "avg_conf": 9.0}},
    "daily|rectangle|BREAKDOWN": {"20": {"n": 100, "avg": -3.5, "n_conf": 40, "avg_conf": -1.5}}}}
RR = {"groups": {"daily|new|up": {"variants": {"mid_trail": {"n": 300, "exp": 0.05}}}, "daily|new|up|continuation": {"variants": {"mid_trail": {"n": 100, "exp": 0.2}}},
                 "daily|new|up|reversal": {"variants": {"mid_trail": {"n": 12, "exp": 1.0}}}}}


def test_edges_are_signed_net_of_the_average_stock_and_need_enough_breaks():
    assert E.pattern_edge(RP, "daily", "ascending", "BREAKOUT", True) == (4.0, 80, "high-delivery")
    assert E.pattern_edge(RP, "daily", "ascending", "BREAKOUT", False) == (2.0, 200, "all")
    assert E.pattern_edge(RP, "daily", "ascending", "SETUP", False) == (2.0, 200, "all")                  # a setup gets the edge of the break it would make
    assert E.pattern_edge(RP, "daily", "rectangle", "BREAKOUT", True)[2] == "all"                       # 10 high-delivery breaks are too few
    assert E.pattern_edge(RP, "daily", "rectangle", "BREAKDOWN", True) == (2.0, 40, "high-delivery")   # down 1.5 against an average stock up 0.5
    assert E.pattern_edge(RP, "weekly", "ascending", "BREAKOUT", True) is None and E.pattern_edge(RP, "daily", "rectangle", "IN RANGE", False) is None
    assert E.range_edge(RR, "daily", 1, True) == (0.2, 100, "continuation") and E.range_edge(RR, "daily", 1, False) == (0.05, 300, "all") and E.range_edge(RR, "daily", -1, None) is None


def test_lists_are_ordered_by_status_then_edge_and_conviction_only_breaks_ties():
    row = lambda sym, st, conf, conv: dict(sym=sym, status=st, confirmed=conf, conv=conv, score=0)
    rect = [row("A", "BREAKOUT", True, 5), row("B", "BREAKDOWN", True, 2), row("C", "AT TOP", False, 5), row("D", "BREAKDOWN", True, 4), row("E", "IN RANGE", False, 5)]
    M = {"pattern_replay": RP, "range_replay": RR, "patterns": {"daily": {"found": {"rectangle": rect}}, "weekly": None},
         "ranges": {"daily": {"found": [dict(sym="X", status="BREAKOUT", side=1, cont=False), dict(sym="Y", status="BREAKOUT", side=1, cont=True), dict(sym="Z", status="AT TOP", side=1, cont=True)]}}}
    E.rank(M)
    assert [r["sym"] for r in rect] == ["D", "B", "A", "C", "E"]                    # breakdowns' edge 2.0 beats the breakout's -0.1; D before B on conviction
    assert [r["sym"] for r in M["ranges"]["daily"]["found"]] == ["Y", "X", "Z"] and M["ranges"]["daily"]["found"][0]["edge_basis"] == "continuation"
