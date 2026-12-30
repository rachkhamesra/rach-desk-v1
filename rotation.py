"""The SECTORS tab: what the page needs beyond each stock's own history, and the default view worked out a second time in Python.

The page's engine is assets/sector_engine.js: it recalculates everything in the browser, so the universe, benchmark, weighting and lookback controls all act on the same numbers. This file
 * page_data(M): sector of each stock (config/sector_groups.csv), traded value, daily index levels, and implied share counts for market-cap weights;
 * summary(M): the default view (all classified stocks, equal weighted, against Nifty 50, 50-session average, 10-session momentum). Today shows it, and tests/test_rotation.py checks the
   browser engine against it, so the two are written separately on purpose.

Market-cap weights. NSE publishes market values only now and then (config/market_caps.csv: 31 Dec 2023, 28 Mar 2024, and the averages for Jul-Dec 2024 and Jul-Dec 2025). Each figure divided by the
adjusted price it was measured at gives an implied share count, used from the first session after its measuring period and never before. The weight on a day is that count times the PREVIOUS
session's price. Shares issued between two figures are missed until the next one.
"""
import csv, io, os, re
import numpy as np, pandas as pd, requests
import results, sectors

HERE = os.path.dirname(os.path.abspath(__file__))
CAPS = os.path.join(HERE, "config", "market_caps.csv")
RESULTS = os.path.join(HERE, "config", "results_dates_seed.csv")
SEED = os.path.join(HERE, "config", "index_closes_seed.csv")
INDICES = ["Nifty 50", "Nifty 100", "Nifty 500", "Nifty Midcap 150", "Nifty Smallcap 250"]
URL = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv"
HORIZONS, WEIGHTS, MIN_STOCKS = (5, 20, 60, 120), (20, 30, 30, 20), 4
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}


def parse_index_file(text, day):
    """Closing levels of the five indices in one of NSE's daily index files, or None if the file is for another day."""
    rows = {r["Index Name"].strip().lower(): r for r in csv.DictReader(io.StringIO(text)) if r.get("Index Name")}
    if "nifty 50" not in rows or rows["nifty 50"]["Index Date"].strip() != f"{day:%d-%m-%Y}": return None
    return [pd.to_numeric(rows.get(n.lower(), {}).get("Closing Index Value"), errors="coerce") for n in INDICES]


def load_indices(root, dates, log=print, limit=40, get=None):
    """Index levels for every session: the seed, what earlier builds saved (in data/power, a folder the build already keeps), and the sessions still missing. A session that cannot be had stays empty."""
    path = os.path.join(root, "power", "index_closes.csv"); parts = [pd.read_csv(p, parse_dates=["date"]) for p in (SEED, path) if os.path.exists(p)]
    have = pd.concat(parts).drop_duplicates("date", keep="last").set_index("date")[INDICES].astype(float) if parts else pd.DataFrame(columns=INDICES, dtype=float)
    want = [d for d in dates if d not in have.index]; new = {}
    get = get or (lambda u: requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=20))
    for d in want[-limit:]:
        try:
            r = get(URL.format(d)); v = parse_index_file(r.text, d) if r.status_code == 200 else None
            if v: new[d] = v
        except (requests.RequestException, ValueError, KeyError) as e: log(f"index levels for {d:%d %b %Y} not read: {type(e).__name__}")
    if new:
        have = pd.concat([have, pd.DataFrame.from_dict(new, orient="index", columns=INDICES)]).sort_index(); os.makedirs(os.path.dirname(path), exist_ok=True)
        have.rename_axis("date").reset_index().to_csv(path, index=False)
    if len(want) > len(new): log(f"index levels: {len(want) - len(new)} sessions missing")
    return have.reindex(pd.DatetimeIndex(dates))


def caps_period(url):
    """(first day, last day) of the average in NSE's file name, e.g. Average_MCAP_July2025ToDecember2025_..., or None."""
    m = re.search(r"([A-Za-z]+)[ _%20]*(\d{4})To([A-Za-z]+)[ _%20]*(\d{4})", url or "")
    if not m or m[1].lower() not in MONTHS or m[3].lower() not in MONTHS: return None
    return pd.Timestamp(int(m[2]), MONTHS[m[1].lower()], 1), pd.Timestamp(int(m[4]), MONTHS[m[3].lower()], 1) + pd.offsets.MonthEnd(0)


def load_caps(aliases=None, newest=None, url=None):
    """Official market values with the first date each may be used. `newest` ({symbol: crore}, from `url`) is added when its period is later than the file's."""
    d = pd.read_csv(CAPS, parse_dates=["effective", "basis_from", "basis_to"]); per = caps_period(url)
    if per and newest and per[1] > d["basis_to"].max():
        d = pd.concat([d, pd.DataFrame(dict(effective=per[1] + pd.Timedelta(days=1), basis_from=per[0], basis_to=per[1], symbol=list(newest), cap_cr=list(newest.values())))], ignore_index=True)
    if aliases: d["symbol"] = d["symbol"].replace(aliases)
    return d.drop_duplicates(["effective", "symbol"])


def implied_shares(C, caps):
    """(first session each set may be used on, DataFrame symbol x set of implied shares in crore, on today's share basis)."""
    dates = C.index; sets = sorted(caps["effective"].unique()); eff, out = [], {}
    for k, e in enumerate(sets):
        x = caps[caps["effective"] == e]; i = int(dates.searchsorted(e)); lo, hi = x["basis_from"].iloc[0], x["basis_to"].iloc[0]
        if i >= len(dates): continue
        px = C[(dates >= lo) & (dates <= hi)].mean() if ((dates >= lo) & (dates <= hi)).any() else C.iloc[i]          # the 31 Dec 2023 figure is read against the first session held, one day later
        eff.append(i); out[len(eff) - 1] = (x.set_index("symbol")["cap_cr"].reindex(C.columns) / px).replace([np.inf, -np.inf], np.nan)
    return eff, pd.DataFrame(out)


def _sig(v, n=4):
    return None if v is None or not np.isfinite(v) else float(f"{v:.{n}g}")


def results_sessions(dates, syms, cal=None, aliases=None):
    """{symbol: sessions on which results were due}, from the seed and the build's own calendar. A day without trading counts as the next session; meetings still to come are left out."""
    cols = ["symbol", "meeting_date", "announced_at"]; d = pd.read_csv(RESULTS, parse_dates=cols[1:])
    if cal is not None and len(cal): d = pd.concat([d, cal[cols].astype({c: "datetime64[ns]" for c in cols[1:]})], ignore_index=True)
    if aliases: d["symbol"] = d["symbol"].replace(aliases)
    dates = pd.DatetimeIndex(dates); d = results.latest_meetings(d[d["symbol"].isin(set(syms))]); d = d[(d["meeting_date"] >= dates[0]) & (d["meeting_date"] <= dates[-1])]
    return {s: sorted({int(dates.searchsorted(x)) for x in g["meeting_date"]}) for s, g in d.groupby("symbol")}


def page_data(M, idx):
    """What the page's engine needs besides the per-stock arrays it already has."""
    C, groups = M["C"], {s: g for s, g in sectors.load().items() if s in M["C"].columns}
    caps = load_caps(M.get("aliases"), M.get("market_cap_cr"), M.get("market_cap_url")); eff, sh = implied_shares(C, caps); tv = {}
    if M.get("TQ") is not None:
        val = (M["TQ"] * C / 1e7)
        tv = {s: "[" + ",".join("null" if not np.isfinite(x) else f"{x:.3g}" if x < 1000 else str(int(round(x))) for x in val[s].to_numpy(float)) + "]" for s in groups if s in val}
    idx = idx.copy(); idx["Nifty 50"] = idx["Nifty 50"].fillna(pd.Series(np.asarray(M["nifty"], float), index=idx.index))
    return dict(groups=groups, eff=eff, res=results_sessions(C.index, groups, M.get("results_calendar"), M.get("aliases")), sh={s: [_sig(x, 6) for x in sh.loc[s]] for s in C.columns if sh.loc[s].notna().any()}, tv=tv,
                idx={n: [None if pd.isna(x) else round(float(x), 2) for x in idx[n]] for n in INDICES}, basis=[f"{e:%d %b %Y}" for e in sorted(caps["effective"].unique())])


def equal_index(ret, first=None):
    """The plain average of the daily returns present each day, compounded from 100."""
    m = ret.mean(axis=1, skipna=True); start = m.first_valid_index()
    if start is None: return pd.Series(np.nan, index=ret.index)
    v = 100 * (1 + m.loc[start:].fillna(0)).cumprod(); i = ret.index.get_loc(start); v = v.where(m.loc[start:].notna())
    out = v.reindex(ret.index)
    if i: out.iloc[i - 1] = 100.0
    return out


def panel(M, bench=None, span=50, mom=10, min_stocks=MIN_STOCKS):
    """The default view as one table per measure (session x sector)."""
    C = M["C"]; ret = C.pct_change(fill_method=None); bench = pd.Series(np.asarray(M["nifty"] if bench is None else bench, float), index=C.index); by = {}
    for s, g in sectors.load().items():
        if s in C.columns: by.setdefault(g, []).append(s)
    ma50 = C.rolling(50, min_periods=50).mean(); above = (C > ma50 * (1 + 1e-9)).astype(float).where(C.notna() & ma50.notna()); rat = M["RAT"]
    ix = pd.DataFrame({g: equal_index(ret[s]) for g, s in by.items()}); n = pd.DataFrame({g: ret[s].notna().sum(axis=1) for g, s in by.items()})
    rp = ix.div(bench, axis=0); rs = 100 * (rp / rp.ewm(span=span, adjust=False, min_periods=span).mean() - 1)
    ex = {h: (ix / ix.shift(h) - 1).mul(100).sub((bench / bench.shift(h) - 1) * 100, axis=0) for h in HORIZONS}
    ok = n >= min_stocks
    for h in HORIZONS: ok &= ex[h].notna()
    pc = {h: ex[h].where(ok).rank(axis=1, method="average").sub(1).div(ok.sum(axis=1) - 1, axis=0) * 100 for h in HORIZONS}
    comp = sum(w * pc[h] for w, h in zip(WEIGHTS, HORIZONS)) / 100
    return dict(size={g: len(s) for g, s in by.items()}, ix=ix, rp=rp, rs=rs, rm=rs - rs.shift(mom), rm5=rs - rs.shift(5), ex=ex, pc=pc, rank=comp.round(9).rank(axis=1, ascending=False, method="min"),
                b50=pd.DataFrame({g: above[s].mean(axis=1) * 100 for g, s in by.items()}), dm=pd.DataFrame({g: rat[s].median(axis=1) for g, s in by.items()}), n=n)


QUADS = {(True, True): "Leading", (True, False): "Weakening", (False, False): "Lagging", (False, True): "Improving"}


def summary(M, P=None):
    """The four leadership lists for the last session, at most five sectors each and none in two. The same rules as leadership() in the page's engine."""
    P = P or panel(M); T = len(P["rank"]) - 1; rk = P["rank"]; R = [g for g in rk.columns if pd.notna(rk[g].iloc[T])]
    if T < 25 or len(R) < 6: return None
    N = len(R); third = int(np.ceil(N / 3)); at = lambda k, g, d=0: P[k][g].iloc[T - d]; ex = lambda h, g: P["ex"][h][g].iloc[T]; rp = lambda g, d: (rk.iloc[T - d].count() - at("rank", g, d)) / (rk.iloc[T - d].count() - 1) * 100
    dm5 = P["dm"].rolling(5, min_periods=5).mean().iloc[T]; feats = pd.DataFrame({g: [rp(g, 0) - rp(g, 5), at("b50", g) - at("b50", g, 5), dm5[g]] for g in R}, index=["u5", "b5", "dm5"]).T
    pct = feats.apply(lambda c: (c.rank(method="min") - 1) / (c.count() - 1) * 100); out = dict(emerging=[], established=[], losing=[], weak=[])
    for g in R:
        up5 = at("rank", g, 5) - at("rank", g); b5 = feats.loc[g, "b5"]
        if rk[g].iloc[T - 20:T].min() <= third and up5 < 0 and b5 < 0 and at("rm5", g) < 0: out["losing"].append((feats.loc[g, "u5"], g))
        elif at("rank", g) <= third and min(ex(20, g), ex(60, g), ex(120, g)) > 0: out["established"].append((-sum(P["pc"][h][g].iloc[T] for h in (20, 60, 120)), g))
        elif up5 > 0 and ex(5, g) > 0 and b5 > 0 and pct.loc[g].notna().all(): out["emerging"].append((-pct.loc[g].sum(), g))
        elif at("rank", g) > N - third and max(ex(20, g), ex(60, g), ex(120, g)) < 0 and at("b50", g) < 50: out["weak"].append((-at("rank", g), g))
    row = lambda g: dict(sector=g, n=P["size"][g], rank=int(at("rank", g)), of=N, up5=None if pd.isna(at("rank", g, 5)) else int(at("rank", g, 5) - at("rank", g)), ex5=float(ex(5, g)), b50=float(at("b50", g)),
                         quad=QUADS[(bool(at("rs", g) >= 0), bool(at("rm", g) >= 0))], spark=[float(x) for x in P["rp"][g].iloc[-60:].dropna()])
    return {k: [row(g) for _, g in sorted(v)[:5]] for k, v in out.items()}
