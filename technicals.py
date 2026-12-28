"""Technical strength: how a stock's trend, relative strength, position in its range and delivery compare with every other liquid stock on the same day.

Each signal is computed from prices, delivered shares and Nifty up to that session only, then turned into a 0 to 100 rank among the liquid shares of that day, so a reading means the same in a rising
and a falling market. technical_replay.py measures what each one, and the blend, went on to do; signals that did not hold up there are not in the blend.
"""
import numpy as np
import pandas as pd

MIN_TURNOVER_CR = 2.0          # median daily rupee turnover over 60 sessions, as for the pattern scans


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
        rs3=rel(0, 63), rs6=rel(0, 126), rs12_1=rel(21, 252),
        high52=C / hi, template=template, rs_line_high=rsl / rsl.rolling(126, min_periods=100).max(),
        delivery_flow=(us - ds) / (us + ds).replace(0, np.nan),
        steady=(np.sign(ret).rolling(126, min_periods=100).mean()),
        calm=-ret.rolling(60, min_periods=40).std(),
        tight=-(tr.rolling(10, min_periods=8).mean() / tr.rolling(60, min_periods=40).mean()),
        not_extended=-(C / ma[50] - 1).abs(), pullback5=-(C / C.shift(5) - 1),
        gap50=C / ma[50] - 1)


def liquid(C, TQ):
    return ((C * TQ) / 1e7).rolling(60, min_periods=30).median() >= MIN_TURNOVER_CR
