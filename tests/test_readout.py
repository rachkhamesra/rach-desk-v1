import numpy as np
import pandas as pd

import readout as R


def world():
    n = 30; idx = range(n)
    C = pd.DataFrame({"UPP": np.linspace(100, 130, n), "DWN": np.linspace(100, 70, n), "FLT": np.full(n, 100.0)}, index=idx)
    OI = pd.DataFrame({"UPP": np.linspace(1e6, 2e6, n), "DWN": np.linspace(1e6, 2e6, n), "FLT": np.full(n, 1e6)}, index=idx)
    pat = lambda sym, st, conf: dict(sym=sym, status=st, confirmed=conf)
    return dict(C=C, OIadj=OI, T=n - 1, memberships={"fo": ["UPP", "DWN", "FLT"]},
                patterns={"daily": {"found": {"ascending": [pat("UPP", "BREAKOUT", True)], "descending": [pat("DWN", "BREAKDOWN", True), pat("FLT", "SETUP", False)], "rectangle": [pat("UPP", "AT TOP", False)]}}, "weekly": None},
                breakout_bases=pd.DataFrame([dict(sym="UPP", stage="fresh"), dict(sym="DWN", stage="building")]),
                cash_accumulation=pd.DataFrame([dict(sym="UPP", days=4, ratio=1.6)]), cash_tracking=pd.DataFrame([dict(sym="FLT", days=2, ratio=1.3)]),
                shorts={"screens": {"a": {"title": "LAGGARDS", "rows": pd.DataFrame([dict(sym="DWN")])}, "b": {"title": "CASH SELLING", "rows": pd.DataFrame([dict(sym="DWN")])},
                                    "c": {"title": "RETEST", "rows": pd.DataFrame([dict(sym="DWN")])}}},
                sector_clusters=[{"group": "Cables", "members": [{"sym": "UPP"}]}])


def test_each_kind_of_evidence_counts_once_and_shorts_cap_at_two():
    r = R.build(world())
    up = r["UPP"]; assert (up["score"], up["bull"], up["bear"]) == (2 + 1 + 1 + 1, 5, 0) and up["lean"] == "LEANS UP"     # breakout on delivery 2 (the at-top setup is listed, not added), base, long build-up, sector
    assert [w[3] for w in up["why"] if w[1] == "pattern"] == [1, 0]                                                         # both patterns listed, only the breakout added
    assert [w[0] for w in up["why"] if w[1] == "delivery"] == [0]                                                            # confirmed accumulation is listed with no points
    for s in r.values(): assert sum(w[0] for w in s["why"] if w[3]) == s["score"]                                           # the counted lines add up to the score
    dn = r["DWN"]; assert (dn["bull"], dn["bear"]) == (0, -2 - 1 - 2) and dn["lean"] == "LEANS DOWN"                         # breakdown, short build-up, three short screens capped at -2
    flt = r["FLT"]; assert flt["score"] == -1 and any(w[0] == 0 and "tracking" in w[2] for w in flt["why"])                 # a descending setup; tracking listed with no points


def test_conflicting_readouts_are_named_and_kept_when_their_total_clears_the_bar():
    M = world(); M["shorts"]["screens"]["a"]["rows"] = pd.DataFrame([dict(sym="UPP"), dict(sym="DWN")]); M["shorts"]["screens"]["b"]["rows"] = pd.DataFrame([dict(sym="UPP")])
    M["patterns"]["daily"]["found"]["descending"].append(dict(sym="UPP", status="BREAKDOWN", confirmed=True))
    r = R.build(M); assert r["UPP"]["lean"] == "CONFLICTING" and r["UPP"]["bull"] == 5 and r["UPP"]["bear"] == -4
    ups, downs = R.top(r); assert ups == [] and [s for s, _ in downs] == ["DWN"]                                   # UPP nets +1, not above it
    assert [s for s, _ in R.top(r, beyond=0)[0]] == ["UPP"]                                                       # a conflicting stock still counts when its total clears the bar


def test_today_lists_every_stock_beyond_plus_or_minus_two_and_nothing_at_exactly_two():
    mk = lambda sc: dict(score=sc, bull=max(sc, 0), bear=min(sc, 0), lean="", why=[])
    R_ = {f"S{i}": mk(sc) for i, sc in enumerate([5, 3, 2, 1, 0, -2, -3, -4, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13])}
    ups, downs = R.top(R_)
    assert [r["score"] for _, r in ups] == [13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 3] and [r["score"] for _, r in downs] == [-4, -3]
    assert len(R.top(R_, n=3)[0]) == 3


def test_open_interest_needs_both_moves_and_falling_interest_is_not_scored():
    M = world(); M["OIadj"]["UPP"] = np.linspace(2e6, 1e6, 30)
    w = [x for x in R.build(M)["UPP"]["why"] if x[1] == "oi"]; assert w and w[0][0] == 0 and w[0][2].startswith("short covering")
    M["C"]["UPP"] = np.full(30, 100.0); assert not [x for x in R.build(M)["UPP"]["why"] if x[1] == "oi"]
