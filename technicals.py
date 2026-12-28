"""The Technicals shortlist: which liquid stocks look bullish or bearish on the chart, by a rule that was tested before it was put on the page.

Strength (0 to 100) is a stock's rank among the liquid shares of the day on two things only: its 12-month return against Nifty leaving out the last month, and how close it is to its 52-week high.
technical_replay.py tried eleven more signals (3 and 6-month strength, the moving-average template, delivery on up days against down days, steadiness, calmness, tightness, pullbacks and others). None improved on
these two by enough to keep, and several, delivery flow and 3-month strength among them, pointed one way in the first half of the history and the other way in the second.

A stock makes the list when its strength and a fresh trigger agree:
  bullish   strength 80 or more, and a first close above every close of the prior 55 sessions, or a pattern breakout
  bearish   strength 20 or less, and either of the same upside breaks: a rally in a weak stock, which has tended to fade
  bearish   strength 20 or less, and a pattern breakdown
A first closing low of 55 sessions in a weak stock was tested too and left out: close to no edge over about 1,000 cases.
Triggers stay on the list for FRESH sessions while the close holds beyond the level (a weak rally stays whether it holds or not).
"""
import json, os
import numpy as np
import pandas as pd

MIN_TURNOVER_CR = 2.0          # median daily rupee turnover over 60 sessions, as for the pattern scans
STRONG, WEAK = 80, 20
FRESH = 10                     # sessions a trigger stays on the list
LOOK, QUIET = 55, 20           # a closing high or low of LOOK sessions, the first in QUIET sessions
SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "technical_replay.json")


def rel_12_1(C, nifty):
    nf = nifty.reindex(C.index).ffill()
    return (C.shift(21) / C.shift(252)).div(nf.shift(21) / nf.shift(252), axis=0) - 1


def near_high(C, H):
    return C / H.rolling(252, min_periods=200).max()


def ranks(df, ok):
    return df.where(ok).rank(axis=1, pct=True) * 100


def strength(C, H, nifty, ok):
    """Sessions x stocks, 0 to 100. Empty for a stock that is not liquid that day or has under a year of history."""
    return ranks((ranks(rel_12_1(C, nifty), ok) + ranks(near_high(C, H), ok)) / 2, ok)


def closing_breaks(C):
    """(up, down, prior high, prior low): the first close in QUIET sessions beyond every close of the prior LOOK sessions."""
    prior = C.shift(1).rolling(LOOK, min_periods=LOOK); hi, lo = prior.max(), prior.min()
    first = lambda E: E & ~(E.shift(1).rolling(QUIET, min_periods=1).max() > 0)
    return first(C > hi), first(C < lo), hi, lo


def raw_signals(C, H, L, DQ, nifty):
    """{name: sessions x stocks}, higher = more bullish. No session looks past itself."""
    nf = nifty.reindex(C.index).ffill(); ret = C.pct_change(fill_method=None)
    rel = lambda a, b: (C.shift(a) / C.shift(b)).div(nf.shift(a) / nf.shift(b), axis=0) - 1
    ma = {n: C.rolling(n, min_periods=n).mean() for n in (50, 150, 200)}
    hi = H.rolling(252, min_periods=200).max(); lo = L.rolling(252, min_periods=200).min()
    tr = pd.DataFrame(np.maximum(H - L, np.maximum((H - C.shift(1)).abs(), (L - C.shift(1)).abs())), index=C.index, columns=C.columns) / C
    template = sum(x.astype(float) for x in (C > ma[50], ma[50] > ma[150], ma[150] > ma[200], C > ma[200], ma[200] > ma[200].shift(20), C >= lo * 1.3, C >= hi * .75)).where(ma[200].shift(20).notna())
    val = DQ * C; up, dn = val.where(ret > 0, 0.0), val.where(ret < 0, 0.0)
    us, ds = up.rolling(50, min_periods=40).sum(), dn.rolling(50, min_periods=40).sum()
    rsl = C.div(nf, axis=0)
    return dict(
        rs3=rel(0, 63), rs6=rel(0, 126), rs12_1=rel_12_1(C, nifty),
        high52=near_high(C, H), template=template, rs_line_high=rsl / rsl.rolling(126, min_periods=100).max(),
        delivery_flow=(us - ds) / (us + ds).replace(0, np.nan),
        steady=(np.sign(ret).rolling(126, min_periods=100).mean()),
        calm=-ret.rolling(60, min_periods=40).std(),
        tight=-(tr.rolling(10, min_periods=8).mean() / tr.rolling(60, min_periods=40).mean()),
        not_extended=-(C / ma[50] - 1).abs(), pullback5=-(C / C.shift(5) - 1),
        gap50=C / ma[50] - 1)


def liquid(C, TQ):
    return ((C * TQ) / 1e7).rolling(60, min_periods=30).median() >= MIN_TURNOVER_CR


def build(M):
    """Today's list: dict(asof, up, down, watch, score, scanned), or None with under a year of history. Bullish rows lead with weekly triangle breaks and bearish rows with rallies in weak stocks (the triggers with the best record), then by strength."""
    C, T = M["C"], M["T"]
    if M["N"] < 253: return None
    n = min(len(C), 253 + LOOK + QUIET + FRESH); tail = lambda k: M[k].iloc[-n:]
    Ct = tail("C"); ok = liquid(Ct, tail("TQ")) & Ct.notna()
    S = strength(Ct, tail("H"), M["nifty"], ok).iloc[-1].dropna()
    if not len(S): return None
    up, _, hi, _ = closing_breaks(Ct); fo = set((M.get("memberships") or {}).get("fo", [])); last = n - 1; best = {}

    def offer(sym, way, what, ago, level, holds):
        s = S.get(sym)
        if s is None or not 0 <= ago <= FRESH: return
        if way > 0 and s >= STRONG and holds: side, kind = "up", what
        elif way < 0 and s <= WEAK and holds and what != "close55": side, kind = "down", what
        elif way > 0 and s <= WEAK: side, kind = "down", "rally"
        else: return
        order = {"rally": 0, "weekly": 0 if side == "up" else 1, "daily": 1, "range": 1, "close55": 2}[kind]; old = best.get((sym, side))
        if old and (old["order"], old["ago"]) <= (order, ago): return
        c = Ct[sym]; best[(sym, side)] = dict(sym=sym, side=side, kind=kind, order=order, ago=int(ago), level=float(level), score=int(round(s)), fo=sym in fo, close=float(c.iloc[-1]),
                                              px1d=float((c.iloc[-1] / c.iloc[-2] - 1) * 100) if pd.notna(c.iloc[-2]) else np.nan)

    a = up.to_numpy()[-FRESH - 1:]
    for i, j in np.argwhere(a):
        t = last - (len(a) - 1 - i); sym = Ct.columns[j]; level = hi[sym].iloc[t]
        offer(sym, 1, "close55", last - t, level, Ct[sym].iloc[-1] > level)
    watch = []
    for tf, X in (M.get("patterns") or {}).items():
        for kind, rows in (X["found"].items() if X else ()):
            for r in rows:
                st, s = r["status"], S.get(r["sym"])
                if st in ("BREAKOUT", "BREAKDOWN") and (r.get("daily") or {}).get("brk") is not None:
                    offer(r["sym"], 1 if st == "BREAKOUT" else -1, "range" if kind == "rectangle" else tf, T - r["daily"]["brk"], r["level"], True)
                elif s is not None and ((s >= STRONG and (st == "AT TOP" or (st == "SETUP" and kind == "ascending"))) or (s <= WEAK and (st == "AT BOTTOM" or (st == "SETUP" and kind == "descending")))):
                    lvl = r["level"]; watch.append(dict(sym=r["sym"], side="up" if s >= STRONG else "down", tf=tf, pattern=kind, level=float(lvl), gap=float((lvl / r["close"] - 1) * 100), score=int(round(s)), fo=r["sym"] in fo))
    pick = lambda side: sorted((r for (_, sd), r in best.items() if sd == side), key=lambda r: (r["order"], -r["score"] if side == "up" else r["score"], r["ago"], r["sym"]))
    seen, near = set(best), []
    for w in sorted(watch, key=lambda w: (w["tf"] != "weekly", abs(w["gap"]))):
        if (w["sym"], w["side"]) not in seen: seen.add((w["sym"], w["side"])); near.append(w)
    return dict(asof=M["dates"][T], up=pick("up"), down=pick("down"), watch=near, score={s: int(round(v)) for s, v in S.items()}, scanned=int(len(S)))


def load_replay(path=SAVED):
    try:
        with open(path) as f: return json.load(f)
    except (OSError, ValueError):
        return None
