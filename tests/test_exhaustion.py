"""The Exhaustion engine (assets/exhaustion_engine.js), run in Node on hand-built bars and checked against separate calculations here."""
import json, os, shutil, subprocess
import numpy as np, pandas as pd, pytest
import exhaustion

HERE = os.path.dirname(os.path.abspath(__file__))
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
LOOSE = dict(free=True, sig=0, retr=0, diff=2)


def run(tmp_path, stocks, n=None, **kw):
    n = n or len(next(iter(stocks.values()))["c"])
    d = dict(stocks=stocks, dates=kw.pop("dates", None) or [f"{x:%Y-%m-%d}" for x in pd.bdate_range("2025-01-01", periods=n)], **kw)
    a, b = tmp_path / "i.json", tmp_path / "o.json"; a.write_text(json.dumps(d)); subprocess.run(["node", os.path.join(HERE, "run_exhaustion.js"), str(a), str(b)], check=True, timeout=60); return json.loads(b.read_text())


def bars(c, wide=0.4, **more):
    c = [float(x) for x in c]; o = [c[0]] + c[:-1]
    return dict(o=o, h=[max(a, b) + wide for a, b in zip(o, c)], l=[min(a, b) - wide for a, b in zip(o, c)], c=c, dq=[1000.0] * len(c), **more)


def legs(*points):
    """Straight lines through (session, price) points."""
    x, y = zip(*points); return np.interp(range(x[-1] + 1), x, y).round(4).tolist()


# a steep fall to a low at 40, a bounce, then a slower drift to a slightly lower low at 60, and a recovery
W_LOW = legs((0, 100), (28, 102), (40, 70), (48, 82), (60, 68), (75, 85))


def wild(seed, n=420):
    r = np.random.default_rng(seed); c = 100 * np.exp(np.cumsum(r.normal(0, .022, n))); o = np.r_[c[0], c[:-1]] * (1 + r.normal(0, .004, n)); f = lambda x: x.round(4).tolist()
    return dict(o=f(o), h=f(np.maximum(o, c) * (1 + abs(r.normal(0, .008, n)))), l=f(np.minimum(o, c) * (1 - abs(r.normal(0, .008, n)))), c=f(c), dq=f(r.lognormal(8, .5, n)), v=f(r.lognormal(9, .5, n)), oi=f(1e5 * np.exp(np.cumsum(r.normal(0, .03, n)))))


def flip(b, k=200):
    g = lambda x: [round(k - v, 6) for v in x]; return {**b, "o": g(b["o"]), "h": g(b["l"]), "l": g(b["h"]), "c": g(b["c"])}


def test_rsi_is_wilders(tmp_path):
    b = wild(1); c = b["c"]; got = run(tmp_path, {"A": b})["A"]["rsi"]; d = np.diff(c); u, v = np.clip(d, 0, None), np.clip(-d, 0, None); g, l = u[:14].mean(), v[:14].mean(); want = [None] * 14 + [100 - 100 / (1 + g / l)]
    for i in range(14, len(d)): g, l = (g * 13 + u[i]) / 14, (l * 13 + v[i]) / 14; want.append(100 - 100 / (1 + g / l))
    assert got[:14] == [None] * 14 and np.allclose(got[14:], want[14:], atol=1e-9)
    # the published Wilder worked example (first RSI 70.46 on these closes in the common reference table)
    ref = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28, 46.00]
    r = run(tmp_path, {"A": bars(ref)})["A"]["rsi"]; assert abs(r[14] - 70.46) < .1 and abs(r[15] - 66.25) < .1


def test_bullish_and_mirrored_bearish_divergence_with_its_dates(tmp_path):
    o = run(tmp_path, {"UP": bars(W_LOW), "DN": flip(bars(W_LOW))}, tf=["M"])
    for s, d in (("UP", 1), ("DN", -1)):
        x = [q for q in o[s]["setups"] if q["kind"] == "reg" and q["dir"] == d]; assert len(x) == 1; q = x[0]; h = q["hist"][-1]
        assert (h["s1"], h["s2"]) == (40, 60) or (h["s1"], h["s2"]) == (41, 61)
        assert h["r2"] - h["r1"] >= 5 and q["det"] == h["s2"] + 3 and q["dev"] <= h["s2"]              # confirmed only once three later candles closed
        assert q["trig"] == q["det"] and q["first"] > h["s2"] and q["first"] < q["det"]                # met earlier, but never dated before the confirmation
    a, b = (next(q for q in o[s]["setups"] if q["kind"] == "reg") for s in ("UP", "DN")); assert [a[k] for k in ("dev", "det", "trig", "ft")] == [b[k] for k in ("dev", "det", "trig", "ft")]


def test_developing_signal_that_vanishes_is_kept_as_cancelled(tmp_path):
    c = legs((0, 100), (28, 102), (40, 70), (48, 82), (60, 68)) + [60, 50, 40, 34, 33, 36, 39, 42, 44]
    x = [q for q in run(tmp_path, {"A": bars(c)}, tf=["M"], asof=[60, 63])["A"]["setups"] if q["kind"] == "reg" and q["dir"] == 1]
    assert x and x[0]["dev"] <= 60 and x[0]["cancel"] > 60 and x[0]["det"] is None
    a = run(tmp_path, {"A": bars(c)}, tf=["M"], asof=[60, 66])["A"]["asof"]; assert any(r[4] == "DEVELOPING" for r in a[0]) and all(r[4] == "CANCELLED" for r in a[1] if r[0] == "reg" and r[1] == 1)


def test_later_prices_never_change_what_was_seen(tmp_path):
    full = {f"S{i}": wild(i) for i in range(8)}; cut = 300; A = run(tmp_path, full, asof=[cut], tf=["S", "M", "L"], p=LOOSE)
    B = run(tmp_path, {s: {k: v[:cut + 1] for k, v in b.items()} for s, b in full.items()}, asof=[cut], tf=["S", "M", "L"], p=LOOSE); n = 0
    for s in full: assert sorted(map(str, A[s]["asof"][0])) == sorted(map(str, B[s]["asof"][0])); n += len(B[s]["asof"][0])
    assert n > 60
    C = run(tmp_path, full, asof=[cut], tf=["W"], T=cut, p=LOOSE); D = run(tmp_path, {s: {k: v[:cut + 1] for k, v in b.items()} for s, b in full.items()}, asof=[cut], tf=["W"], p=LOOSE)
    for s in full: assert C[s]["asof"] == D[s]["asof"]


def test_one_live_setup_at_a_time_and_every_stage_in_order(tmp_path):
    o = run(tmp_path, {f"S{i}": wild(i) for i in range(12)}, p=LOOSE); seen = 0
    for x in o.values():
        for tf in "SMLW":
            for d in (1, -1):
                q = sorted((s for s in x["setups"] if s["kind"] == "reg" and s["tf"] == tf and s["dir"] == d and s["det"] is not None), key=lambda s: s["det"])
                for a, b in zip(q, q[1:]): assert min(v for v in (a["inv"], a["exp"], 1e9) if v is not None) <= b["det"]
                for s in q:
                    seen += 1; assert s["dev"] <= s["det"] and (s["trig"] is None or s["trig"] >= s["det"]) and (s["ft"] is None or s["ft"] > s["trig"]) and not (s["inv"] and s["exp"])
                    if s["why"] == "untriggered" and tf != "W": assert s["exp"] - s["det"] == 10
    assert seen > 50


def test_invalidated_on_a_close_beyond_the_second_pivot(tmp_path):
    c = legs((0, 100), (28, 102), (40, 70), (48, 82), (60, 68), (65, 73)) + [70, 66.5, 60, 58]
    q = next(s for s in run(tmp_path, {"A": bars(c)}, tf=["M"])["A"]["setups"] if s["kind"] == "reg" and s["det"] is not None); assert c[q["inv"]] < 67.6 <= c[q["inv"] - 1]


def test_weeks_are_built_from_sessions(tmp_path):
    d = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15", "2026-01-19", "2026-01-20"]        # the second week's Friday is a holiday; the third is unfinished
    b = dict(o=[10, 11, 12, 13, 14, 20, 21, 22, 23, 30, 31], h=[11, 19, 13, 14, 15, 21, 22, 29, 24, 31, 33], l=[9, 10, 5, 12, 13, 19, 20, 21, 18, 29, 30], c=[11, 12, 13, 14, 14.5, 21, 22, 23, 23.5, 31, 32], dq=[1] * 11)
    w = run(tmp_path, {"A": b}, dates=d)["A"]["week"]
    assert (w["o"], w["h"], w["l"], w["c"]) == ([10, 20, 30], [19, 29, 33], [5, 18, 29], [14.5, 23.5, 32]) and w["end"] == [4, 9, 10] and w["part"]      # known complete only when the next week opened


def test_missing_data_stays_missing_and_out_of_the_maximum(tmp_path):
    b = bars(W_LOW); x = run(tmp_path, {"A": b}, tf=["M"])["A"]; e = x["ev"][0]; f = {k: (g, m) for k, g, m in e["fam"]}
    assert f["oi"] == [0, 0] or f["oi"] == (0, 0); assert e["max"] < e["of"] and f["tf"][1] == 0
    h = {**bars(W_LOW), "h": bars(W_LOW)["h"][:]}; h["o"][30] = h["h"][30] = h["l"][30] = h["c"][30]; h["dq"] = [None if i == 20 else 1000.0 for i in range(len(h["dq"]))]
    y = run(tmp_path, {"A": h})["A"]; assert y["clv"][30] is None and y["dm"][20] is None and y["dm"][25] == 1; assert not run(tmp_path, {"A": bars([100, 101, 102])})["A"]["setups"]


def test_price_impact_cut_by_hand(tmp_path):
    q = run(tmp_path, {"A": bars(W_LOW)}, tf=["M"])["A"]; s = q["setups"][0]["hist"][-1]; c = np.array(W_LOW); dv = pd.Series(1000 * c); dv[0] = np.nan; nd = dv / dv.shift(1).rolling(20, min_periods=15).mean(); ret = pd.Series(c).pct_change(); im = (-ret).clip(lower=0) / nd
    leg = lambda a, b: np.median([im[i] for i in range(a, b + 1) if ret[i] < 0]); p1, p2 = s["s1"], s["s2"]; assert abs(q["ev"][0]["cut"] - (1 - leg(max(p1 + 1, p2 - 9), p2) / leg(p1 - 9, p1))) < 1e-9


def test_failed_break_and_entries(tmp_path):
    c = [100 + (i % 3) for i in range(40)] + [97, 96, 101, 103, 104, 105, 106]; x = run(tmp_path, {"A": bars(c)}, fw=[[42, 1, "open"], [42, -1, "close"]], nifty=[100 + i for i in range(len(c))])["A"]
    b = [e for e in x["breaks"] if e["b"] == 40][0]; assert b["r"] == 42 and abs(b["lvl"] - 99.6) < 1e-9 and b["out"] == 2 and abs(b["ext"] - 95.6) < 1e-9
    o, k = x["fw"]; assert o["e"] == 43 and o["px"] == 101 and abs(o["r"]["1"] - (103 / 101 - 1) * 100) < 1e-9 and abs(o["n"]["1"] - (o["r"]["1"] - (143 / 142 - 1) * 100)) < 1e-9     # next open, out at that day's close
    assert k["px"] == 103 and abs(k["r"]["1"] - (104 / 103 - 1) * 100) < 1e-9 and "20" not in o["r"]


def test_open_interest_is_measured_against_the_median(tmp_path):
    n = len(W_LOW); oi = [1000.0] * n; oi[50:] = [900.0] * (n - 50); m = [0.0] * n; m[50] = -.1; x = run(tmp_path, {"A": bars(W_LOW, oi=oi)}, oim=m)["A"]["oid"]; assert max(abs(v) for v in x[1:]) < 1e-12        # an expiry that took a tenth off everyone is no change


def test_the_packed_data_reads_back():
    q, t = pd.Series([50.0, np.nan, 7.0, 0.0]), pd.Series([100.0, 10.0, 7.0, 5.0]); s = exhaustion.pack_share(q, t); v = [None if s[i:i + 2] == "--" else int(s[i:i + 2], 36) for i in range(0, 8, 2)]; assert v == [500, None, 1000, None]
    oi = pd.DataFrame({k: [100, 101, 94, 95.0] for k in "abc"}); assert exhaustion.expiry_sessions(oi) == [2] and exhaustion.oi_median(oi)[0] is None and abs(exhaustion.oi_median(oi)[1] - .01) < 1e-9


def test_repeats_are_dropped_in_the_order_they_were_seen(tmp_path):
    """A signal that later vanished must count if it came first, whatever order the list arrives in."""
    k = run(tmp_path, {"A": bars(W_LOW)}, thin=[dict(t=50, end="confirmed"), dict(t=23, end="confirmed"), dict(t=20, end="vanished"), dict(t=30, end="vanished")]); assert [(x["t"], x["end"]) for x in k] == [(20, "vanished"), (30, "vanished"), (50, "confirmed")]
