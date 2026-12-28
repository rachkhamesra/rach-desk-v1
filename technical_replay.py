"""What each technical signal, and blends of them, went on to do. Run on GitHub with the Replays workflow on the build's cached data.

Every share that traded in the period is in the panels, including those since delisted or out of the top 1,000, and a stock counts on a day only if it was liquid on that day: ranking the past with
today's list would favour yesterday's winners. Returns are measured from the close of the signal's session + 1 (you cannot trade the close you are ranking), against the average liquid stock.
"""
import json, os, sys, time
import numpy as np
import pandas as pd
import corp, corp_feed, nse, panel
import pattern_replay as PR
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


ranks = TS.ranks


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


def triggers(M, ok):
    """Every fresh trigger as (day, stock position, side, what): pattern breaks as the page finds them, and the first close beyond every close of the prior 55 sessions."""
    C = M["C"]; pos = {s: i for i, s in enumerate(C.columns)}; up, dn, _, _ = TS.closing_breaks(C); out = []
    for side, E in ((1, up), (-1, dn)):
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


def stats(d, G, h, side):
    """Moves against the average liquid stock of the same day, as they happened (not signed). `right` is the share that went the way the list said."""
    x = d.assign(x=G[h][d.t.to_numpy(), d.j.to_numpy()]).dropna(subset=["x"])
    if not len(x): return dict(n=0)
    m = x.groupby(x.t // 21).x.mean() * side                       # by month, since breaks bunch together and are not independent
    return dict(n=int(len(x)), avg=round(float(x.x.mean()), 2), median=round(float(x.x.median()), 2), right=round(float((x.x * side > 0).mean() * 100), 1), months=int(len(m)), months_right=int((m > 0).sum()))


def results(M):
    """What the page's shortlist rule went on to do, and what the old default view did, for the page (config/technical_replay.json)."""
    C = M["C"]; ok = TS.liquid(C, M["TQ"]) & C.notna(); O = ok.to_numpy(); CF = C.ffill(); G, base = {}, {}      # a stock that stopped trading keeps its last price
    for h in HZ:
        g = np.where(O, fwd(CF, h).clip(-60, 120).to_numpy(), np.nan); g[:252] = np.nan; G[h] = g - np.nanmean(np.where(np.isnan(g).all(axis=1, keepdims=True), 0, g), axis=1, keepdims=True)
        v = G[h][~np.isnan(G[h])]; base[str(h)] = dict(n=int(len(v)), median=round(float(np.median(v)), 2), above=round(float((v > 0).mean() * 100), 1))
    B = TS.strength(C, M["H"], M["nifty"], ok).to_numpy(); T = triggers(M, ok); T = T[T.t >= 252].reset_index(drop=True); T["b"] = B[T.t.to_numpy(), T.j.to_numpy()]; T["fo"] = M["fo"].to_numpy()[T.t.to_numpy(), T.j.to_numpy()]
    nf = M["nifty"]; T["bull"] = (nf > nf.rolling(50).mean()).to_numpy()[T.t.to_numpy()]; cut = 252 + (len(C) - 252 - 60) // 2; pat = T.what != "close55"
    S, W = T.b >= TS.STRONG, T.b <= TS.WEAK
    rules = dict(up=(1, S & (T.side == 1)), up_weekly=(1, S & (T.side == 1) & (T.what == "w-tri")), up_daily=(1, S & (T.side == 1) & T.what.isin(["d-tri", "d-rect", "w-rect"])), up_close=(1, S & (T.side == 1) & ~pat),
                 down=(-1, W & (T.side == -1)), down_weekly=(-1, W & (T.side == -1) & (T.what == "w-tri")), down_daily=(-1, W & (T.side == -1) & T.what.isin(["d-tri", "d-rect", "w-rect"])), down_close=(-1, W & (T.side == -1) & ~pat),
                 rally=(-1, W & (T.side == 1)), dip=(1, S & (T.side == -1)), old_up=(1, pat & T.conf & (T.side == 1)), old_down=(-1, pat & T.conf & (T.side == -1)))
    groups = {}
    for k, (side, m) in rules.items():
        D = dedupe(T[m]); cuts = dict(all=D, fo=D[D.fo], first=D[D.t < cut], second=D[D.t >= cut], nifty_up=D[D.bull], nifty_down=D[~D.bull])
        groups[k] = {c: {str(h): stats(d, G, h, side) for h in HZ} for c, d in cuts.items()}
        print(f"{k:12s} " + " | ".join(f"{c} {h}d n={x['n']} " + (f"{x['avg']:+.2f} med {x['median']:+.2f} {x['right']:.0f}% m {x['months_right']}/{x['months']}" if x["n"] else "-") for c in cuts for h in (20, 60) for x in [groups[k][c][str(h)]]), flush=True)
    tenths = {str(h): [round(float(np.nanmean(G[h][(B > lo) & (B <= lo + 10)])), 2) for lo in range(0, 100, 10)] for h in (20, 60)}
    print("average stock", base); print("by tenth of strength", tenths)
    return dict(generated=f"{pd.Timestamp.now():%Y-%m-%d}", sessions=len(C), start=f"{C.index[252]:%Y-%m-%d}", split=f"{C.index[cut]:%Y-%m-%d}", asof=f"{C.index[-1]:%Y-%m-%d}", liquid=int(ok.iloc[252:].sum(axis=1).median()), baseline=base, tenths=tenths, groups=groups)


if __name__ == "__main__":
    t0 = time.time(); M = load(); print(f"panels {time.time() - t0:.0f}s, {len(M['C'])} sessions to {M['C'].index[-1]:%d %b %Y}")
    if "--signals" in sys.argv: study(M)
    out = results(M)
    with open(TS.SAVED, "w") as f: json.dump(out, f, indent=1)
    print(f"wrote {TS.SAVED} in {time.time() - t0:.0f}s")
