"""What each technical signal, and blends of them, went on to do. Run on GitHub with the Replays workflow on the build's cached data.

Every share that traded in the period is in the panels, including those since delisted or out of the top 1,000, and a stock counts on a day only if it was liquid on that day: ranking the past with
today's list would favour yesterday's winners. Returns are measured from the close of the signal's session + 1 (you cannot trade the close you are ranking), against the average liquid stock.
"""
import glob, os, sys, time
import numpy as np
import pandas as pd
import corp, corp_feed, nse, panel
import pattern_replay as PR
import patterns as P
import technicals as TS

HZ = (10, 20, 40, 60)
STEP = 5


def load(root="data"):
    days = sorted(nse.load_parsed(root)); parsed = nse.parse_all(root, days); dates = sorted(parsed)
    isin_last = {}
    for d in dates:
        cm = parsed[d]["cm"]
        if cm is not None: isin_last.update(cm["isin"].dropna().to_dict())
    syms = sorted(s for s, i in isin_last.items() if str(i).startswith("INE"))               # shares only: no funds or trusts
    W = lambda part, col: panel.wide(parsed, dates, syms, part, col)
    raw = {k: W("cm", k) for k in ("open", "high", "low", "close")}
    dq = W("deliv", "dq") + W("bse", "dq").fillna(0); tq = W("deliv", "tq") + W("bse", "vol").fillna(0); oi = W("fo", "oi")
    here = os.path.dirname(os.path.abspath(__file__)); ov = pd.read_csv(os.path.join(here, "corp_actions.csv")); ov = ov.assign(symbol=ov["symbol"].replace(parsed.aliases))
    feed = corp_feed.load(root, dates[0], dates[-1]); feed = feed.assign(symbol=feed["symbol"].replace(parsed.aliases)) if len(feed) else feed
    ev = corp.find_events(raw["close"].ffill(limit=5), W("cm", "isin"), W("fo", "lot"), W("deliv", "turn_cr"), pd.concat([feed, ov], ignore_index=True))
    F = corp.factors(pd.DatetimeIndex(dates), syms, ev)
    import metrics
    C, quiet = metrics.carry_last_trade(raw["close"] * F)
    fill = lambda k: (raw[k] * F).where(~quiet, C)
    M = dict(C=C, O=fill("open"), H=fill("high"), L=fill("low"), DQ=dq / F, TQ=tq / F, fo=oi.notna() & (oi > 0), syms=syms, dates=dates, N=len(dates), T=len(dates) - 1,
             nifty=pd.Series({d: parsed[d]["nifty"] for d in dates}).astype(float).ffill(), memberships={})
    M["ma"] = {n: C.rolling(n, min_periods=n).mean() for n in (50, 100)}; M["dcode"] = np.sign(C.pct_change(fill_method=None))
    M["RAT"] = M["DQ"] / M["DQ"].shift(1).rolling(20, min_periods=15).mean()
    return M


def ranks(df, ok): return df.where(ok).rank(axis=1, pct=True) * 100


def fwd(C, h): return (C.shift(-1 - h) / C.shift(-1) - 1) * 100


def line(name, sc, ok, FW, dates, cut):
    """Top and bottom tenth against the average stock of the same day, per half of the history, with a t-value on non-overlapping windows."""
    out = [f"{name:26s}"]
    for h in (20, 60):
        f = FW[h]; days = [t for t in range(200, len(dates) - h - 1, STEP)]
        top, bot, ic, tt = [], [], [], []
        for t in days:
            s = sc.iloc[t]; m = ok.iloc[t] & s.notna() & f.iloc[t].notna()
            if m.sum() < 100: continue
            x, y = s[m], f.iloc[t][m].clip(-60, 120); r = x.rank(pct=True); y = y - y.mean()
            top.append(y[r > .9].mean()); bot.append(y[r <= .1].mean()); ic.append(r.corr(y.rank())); tt.append(t)
        a = pd.DataFrame(dict(top=top, bot=bot, ic=ic), index=tt); k = max(1, h // STEP)
        for lab, b in (("all", a), ("1st", a[a.index < cut]), ("2nd", a[a.index >= cut])):
            if not len(b): out.append(f"{h}d {lab} -"); continue
            sp = (b.top - b.bot); no = sp.iloc[::k]; tv = no.mean() / (no.std() / np.sqrt(len(no))) if len(no) > 2 else np.nan
            out.append(f"{h}d {lab}: top {b.top.mean():+5.2f} bot {b.bot.mean():+5.2f} ic {b.ic.mean():+.3f} t {tv:+4.1f} |")
    print(" ".join(out), flush=True)


def study(M):
    C = M["C"]; ok = TS.liquid(C, M["TQ"]) & C.notna(); S = TS.raw_signals(C, M["H"], M["L"], M["DQ"], M["nifty"]); FW = {h: fwd(C, h) for h in HZ}
    dates = M["dates"]; cut = 200 + (len(dates) - 260) // 2
    print("sessions", len(dates), dates[0], dates[-1], "stocks", C.shape[1], "liquid per day", int(ok.iloc[250:].sum(axis=1).median()), "split at", dates[cut])
    RK = {k: ranks(v, ok) for k, v in S.items()}
    for uni, u in (("ALL LIQUID", ok), ("F&O", ok & M["fo"])):
        print("==", uni, int(u.iloc[250:].sum(axis=1).median()))
        for k in S: line(k, RK[k], u, FW, dates, cut)
        for nm, ks in BLENDS.items(): line("BLEND " + nm, sum(RK[k] for k in ks) / len(ks), u, FW, dates, cut)
    return RK, ok, FW, cut


BLENDS = {"mom": ("rs6", "rs12_1", "high52"), "mom+trend": ("rs6", "rs12_1", "high52", "template"), "mom+calm": ("rs6", "rs12_1", "high52", "calm"),
          "mom+flow": ("rs6", "rs12_1", "high52", "delivery_flow"), "wide": ("rs6", "rs12_1", "high52", "template", "delivery_flow", "steady", "calm")}


SCORES = {"rs12+hi": ("rs12_1", "high52"), "rs12+hi+steady": ("rs12_1", "high52", "steady"), "rs12+hi+steady+calm": ("rs12_1", "high52", "steady", "calm"), "rs12+hi+steady+template": ("rs12_1", "high52", "steady", "template")}


def triggers(M, ok):
    """Every fresh trigger as (day, stock position, side, what): pattern breaks as the page finds them, and the first close beyond every close of the prior 55 sessions."""
    C = M["C"]; pos = {s: i for i, s in enumerate(C.columns)}; pc = C.shift(1).rolling(55, min_periods=55); out = []
    for side, E in ((1, C > pc.max()), (-1, C < pc.min())):
        E = E & ~(E.shift(1).rolling(20, min_periods=1).max() > 0)
        out += [(int(t), int(j), side, "close55", False) for t, j in np.argwhere((E & ok).to_numpy())]
    ever = set(ok.columns[ok.any()]); O = ok.to_numpy()
    for name in ("daily", "weekly"):
        for e in PR.events(M, name, ever=ever):
            t, j = e["t_day"], pos[e["sym"]]
            if O[t, j]: out.append((t, j, 1 if e["status"] == "BREAKOUT" else -1, f'{name[0]}-{"rect" if e["kind"] == "rectangle" else "tri"}', (e["ratio"] or 0) >= 1.25))
    return pd.DataFrame(out, columns=["t", "j", "side", "what", "conf"]).sort_values(["t", "j"]).reset_index(drop=True)


def dedupe(d, gap=20):
    """One entry per stock and side until it has been quiet for `gap` sessions: a stock with three triggers in a week is one idea."""
    keep, last = [], {}
    for r in d.itertuples():
        k = (r.j, r.side); keep.append(k not in last or r.t - last[k] > gap); last[k] = r.t if keep[-1] else last[k]
    return d[keep]


def stats(d, G, h):
    x = d.assign(x=G[h][d.t.to_numpy(), d.j.to_numpy()] * d.side).dropna(subset=["x"])
    if len(x) < 15: return f"{h}d n={len(x):4d} too few"
    m = x.groupby(x.t // 21).x.mean()                       # months, since breaks bunch together and are not independent
    return f"{h}d n={len(x):4d} avg {x.x.mean():+5.2f} med {x.x.median():+5.2f} right {(x.x > 0).mean() * 100:3.0f}% months+ {(m > 0).sum()}/{len(m)} |"


def shortlists(M, RK, ok, cut):
    """The list the page would show: a stock near the top (or bottom) of the technical score with a fresh trigger the same way. Moves are signed, so + means the call was right, against the average liquid stock."""
    CF = M["C"].ffill(); O = ok.to_numpy(); G = {}
    for h in HZ:
        g = np.where(O, fwd(CF, h).clip(-60, 120).to_numpy(), np.nan); G[h] = g - np.nanmean(g, axis=1, keepdims=True)
        v = G[h][252:][~np.isnan(G[h][252:])]; print(f"average stock {h}d: median {np.median(v):+.2f}, above average {(v > 0).mean() * 100:.0f}%")
    T = triggers(M, ok); T = T[T.t >= 252]; FO = M["fo"].to_numpy(); nf = M["nifty"]; bull = (nf > nf.rolling(50).mean()).to_numpy(); up20 = (nf > nf.shift(20)).to_numpy()
    show = lambda lab, d: print(f"{lab:58s} " + " ".join(stats(d, G, h) for h in (20, 40, 60)), flush=True)
    for side, nm in ((1, "UP"), (-1, "DOWN")):
        S = T[T.side == side]; show(f"{nm} old default: high-delivery pattern breaks", dedupe(S[(S.what != "close55") & S.conf])); show(f"{nm} all pattern breaks", dedupe(S[S.what != "close55"])); show(f"{nm} 55-session closes", dedupe(S[S.what == "close55"]))
    for sn, ks in SCORES.items():
        SC = ranks(sum(RK[k] for k in ks) / len(ks), ok); B = SC.to_numpy()
        for h in (20, 60):
            q = [np.nanmean(G[h][252:][(B[252:] >= lo) & (B[252:] < lo + 10.01)]) for lo in range(0, 100, 10)]; print(f"SCORE {sn} {h}d by tenth: " + " ".join(f"{x:+.2f}" for x in q))
        for side, nm in ((1, "UP"), (-1, "DOWN")):
            S = T[T.side == side]; b = B[S.t.to_numpy(), S.j.to_numpy()]; b = b if side == 1 else 100 - b
            for cutoff in (80, 90):
                X = S[b >= cutoff]
                show(f"{nm} {sn} >={cutoff} any trigger", dedupe(X)); show(f"{nm} {sn} >={cutoff} pattern break", dedupe(X[X.what != "close55"])); show(f"{nm} {sn} >={cutoff} weekly triangle", dedupe(X[X.what == "w-tri"]))
            X = dedupe(S[b >= 80]); XP = dedupe(S[(b >= 80) & (S.what != "close55")])
            for lab, Y in (("any", X), ("pattern", XP)):
                show(f"  {nm} >=80 {lab} 1st half", Y[Y.t < cut]); show(f"  {nm} >=80 {lab} 2nd half", Y[Y.t >= cut]); f = FO[Y.t.to_numpy(), Y.j.to_numpy()]; show(f"  {nm} >=80 {lab} F&O", Y[f]); r = bull[Y.t.to_numpy()]
                show(f"  {nm} >=80 {lab} Nifty above 50dma", Y[r]); show(f"  {nm} >=80 {lab} Nifty below 50dma", Y[~r])
            show(f"{nm} {sn} against the trend (<=20)", dedupe(S[b <= 20])); show(f"{nm} {sn} middle 20-80", dedupe(S[(b > 20) & (b < 80)]))
        n = [((B[t] >= 80) & np.isin(np.arange(B.shape[1]), T[(T.side == 1) & (T.t > t - 10) & (T.t <= t)].j)).sum() for t in range(300, len(B), 10)]; print(f"names on the up list a day: median {np.median(n):.0f}, most {max(n)}")


if __name__ == "__main__":
    t0 = time.time(); M = load(); C = M["C"]; ok = TS.liquid(C, M["TQ"]) & C.notna(); print(f"panels {time.time() - t0:.0f}s, {len(C)} sessions to {C.index[-1]:%d %b %Y}")
    if "--signals" in sys.argv: study(M)
    RK = {k: ranks(v, ok) for k, v in TS.raw_signals(C, M["H"], M["L"], M["DQ"], M["nifty"]).items()}
    shortlists(M, RK, ok, 252 + (len(C) - 312) // 2); print(f"done {time.time() - t0:.0f}s")
