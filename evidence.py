"""Order the pattern and range lists by what the replays say past breaks of the same kind went on to do, rather than by the conviction score.

Patterns (config/pattern_replay.json): the edge of a break is the average move against Nifty about a month (20 sessions) after past fresh breaks of the same pattern, timeframe and
direction, minus what the average liquid stock did over the same windows, signed so that positive means the break went its way. A high-delivery break uses the high-delivery breaks when at
least MIN_N of them were replayed; otherwise all breaks. A setup (at the trigger, not yet through it) is shown the edge of the break it would make, from all breaks.

Ranges (config/range_replay.json): the expectancy in R of past breaks of the same timeframe and side, with the stop at the middle of the range and the trailing exit (the plan the tab shows),
split by whether the break continues the prior trend when that split has at least MIN_N trades.

Within a list, breaks still come before setups, and setups before the rest; the edge orders each of those groups, and the conviction score only breaks ties. With fewer than MIN_N replayed
breaks there is no edge, and those rows go after the ones that have one.
"""
MIN_N = 30
HORIZON = "20"
WHICH = {("ascending", "SETUP"): "BREAKOUT", ("descending", "SETUP"): "BREAKDOWN", ("rectangle", "AT TOP"): "BREAKOUT", ("rectangle", "AT BOTTOM"): "BREAKDOWN"}


def pattern_edge(RP, tf, kind, status, confirmed):
    """(edge in % against the average stock, number of breaks behind it, 'high-delivery' or 'all') or None."""
    if not RP: return None
    brk = status if status in ("BREAKOUT", "BREAKDOWN") else WHICH.get((kind, status))
    if not brk: return None
    g = (RP.get("groups") or {}).get(f"{tf}|{kind}|{brk}", {}).get(HORIZON)
    if not g: return None
    base = ((RP.get("baseline") or {}).get(HORIZON) or {}).get("avg") or 0.0
    sign = 1 if brk == "BREAKOUT" else -1
    if confirmed and status == brk and g.get("n_conf", 0) >= MIN_N and g.get("avg_conf") is not None: return (sign * (g["avg_conf"] - base), g["n_conf"], "high-delivery")
    if g.get("n", 0) >= MIN_N and g.get("avg") is not None: return (sign * (g["avg"] - base), g["n"], "all")
    return None


def range_edge(RR, tf, side, cont, variant="mid_trail"):
    """(expectancy in R, number of trades, 'continuation' / 'reversal' / 'all') or None."""
    if not RR: return None
    G = RR.get("groups") or {}; key = f"{tf}|new|{'up' if side > 0 else 'down'}"
    if cont is not None:
        lab = "continuation" if cont else "reversal"
        v = (G.get(f"{key}|{lab}") or {}).get("variants", {}).get(variant) or {}
        if v.get("n", 0) >= MIN_N: return (v["exp"], v["n"], lab)
    v = (G.get(key) or {}).get("variants", {}).get(variant) or {}
    return (v["exp"], v["n"], "all") if v.get("n", 0) >= MIN_N else None


STATUS_ORDER = {"BREAKOUT": 0, "BREAKDOWN": 0, "AT TOP": 1, "AT BOTTOM": 1, "SETUP": 1, "IN RANGE": 2, "FORMING": 2}


def _key(r):
    e = r.get("edge")
    return (STATUS_ORDER.get(r["status"], 3), e is None, -(e or 0), not r.get("confirmed"), -r.get("conv", 0), -r.get("score", 0))


def rank(M):
    """Attach edge, edge_n and edge_basis to every pattern and range row, and re-sort each list by them. Changes M in place."""
    RP, RR = M.get("pattern_replay"), M.get("range_replay")
    for tf, X in ((M.get("patterns") or {}).items()):
        if not X: continue
        for kind, rows in X["found"].items():
            for r in rows:
                e = pattern_edge(RP, tf, kind, r["status"], r.get("confirmed"))
                r["edge"], r["edge_n"], r["edge_basis"] = (None, 0, None) if e is None else e
            rows.sort(key=_key)
    for tf, X in ((M.get("ranges") or {}).items()):
        for r in X["found"]:
            e = range_edge(RR, tf, r["side"], r.get("cont"))
            r["edge"], r["edge_n"], r["edge_basis"] = (None, 0, None) if e is None else e
        X["found"].sort(key=_key)
