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


def conditional(M, RK, ok, FW, cut):
    """Fresh pattern breaks, and plain 55-session closing highs/lows, split by the blend's rank on the day."""
    C = M["C"]; bl = ranks(sum(RK[k] for k in BLENDS["wide"]) / 7, ok); rows = []
    pc = C.shift(1).rolling(55, min_periods=55)
    up = (C > pc.max()) & ~((C > pc.max()).shift(1).rolling(20, min_periods=1).max() > 0); dn = (C < pc.min()) & ~((C < pc.min()).shift(1).rolling(20, min_periods=1).max() > 0)
    for lab, E in (("55d high", up), ("55d low", dn)):
        for t, j in np.argwhere((E & ok).to_numpy()):
            rows.append((lab, t, C.columns[j]))
    for name in ("daily", "weekly"):
        for e in PR.events(M, name): rows.append((f'{e["tf"]} {e["kind"]} {e["status"]}', e["t_day"], e["sym"]))
    pos = {s: i for i, s in enumerate(C.columns)}; B = bl.to_numpy(); R = M["RAT"].to_numpy(); G = {h: FW[h].where(ok).clip(-60, 120).to_numpy() for h in HZ}; G = {h: g - np.nanmean(g, axis=1, keepdims=True) for h, g in G.items()}
    FO = M["fo"].to_numpy()
    d = pd.DataFrame([(l, t, B[t, pos[s]], R[t, pos[s]], FO[t, pos[s]], *(G[h][t, pos[s]] for h in HZ)) for l, t, s in rows], columns=["ev", "t", "blend", "rat", "fo", *HZ]).dropna(subset=["blend"])
    for ev, g in d.groupby("ev"):
        for lab, q in (("blend <20", g[g.blend < 20]), ("20-50", g[(g.blend >= 20) & (g.blend < 50)]), ("50-80", g[(g.blend >= 50) & (g.blend < 80)]), (">=80", g[g.blend >= 80]), (">=80 & delivery", g[(g.blend >= 80) & (g.rat >= 1.25)]), (">=80 1st half", g[(g.blend >= 80) & (g.t < cut)]), (">=80 2nd half", g[(g.blend >= 80) & (g.t >= cut)]), ("<20 1st half", g[(g.blend < 20) & (g.t < cut)]), ("<20 2nd half", g[(g.blend < 20) & (g.t >= cut)])):
            print(f"{ev:34s} {lab:18s} n={len(q):5d} " + " ".join(f"{h}d {q[h].mean():+5.2f} (med {q[h].median():+5.2f}, up {(q[h].dropna() > 0).mean() * 100:3.0f}%)" for h in (20, 60)), flush=True)


if __name__ == "__main__":
    t0 = time.time(); M = load(); print(f"panels {time.time() - t0:.0f}s"); out = study(M); print(f"signals {time.time() - t0:.0f}s"); conditional(M, *out); print(f"done {time.time() - t0:.0f}s")
