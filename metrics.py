"""Everything the pages show, computed from adjusted panels."""
import hashlib, os, pickle, time
import numpy as np, pandas as pd
import corp, panel

MA_SET = (32, 50, 100, 200, 233, 377, 610)
HORIZONS = [("5 days", 5), ("20 days", 20), ("3 months", 63), ("6 months", 126), ("12 months", 252)]
SIGMA_WINDOW = 60       # sessions of daily returns used for the 0.5 sigma "at a moving average" rule
LIST_N = 30             # names per side in the relative-performance lists
CASH_MAS = (50, 100, 200)
CASH_MIN_DAYS = 2
BASE_WINDOWS = (40, 60, 90)


def pctile(series, value):
    s = series.dropna()
    return float((s < value).mean() * 100) if len(s) > 20 and pd.notna(value) else np.nan


def episode_state(flags, cooldown=2):
    """Count qualifying days in an episode, retaining it through short pauses."""
    hits, misses, last_hit = 0, cooldown + 1, None
    for i, value in enumerate(flags):
        is_hit = pd.notna(value) and bool(value)
        if is_hit:
            hits = hits + 1 if hits and misses <= cooldown else 1
            misses, last_hit = 0, i
        elif hits:
            misses += 1
            if misses > cooldown: hits, last_hit = 0, None
    return dict(days=hits, cooldown=misses, last_hit=last_hit) if hits else None


def split_cash_signals(base, above):
    """Keep confirmed setups and below-MA tracking candidates mutually exclusive."""
    return base & above, base & ~above


def appeared_today(flags, cooldown=2, min_days=1):
    """True when an episode is on today's table but was absent yesterday."""
    values = list(flags)
    now, prev = episode_state(values, cooldown), episode_state(values[:-1], cooldown)
    return bool(now and now["days"] >= min_days and (not prev or prev["days"] < min_days))


RECORD_HORIZONS = (5, 20, 63)


def list_entries(flags, cooldown=2, min_days=CASH_MIN_DAYS):
    """The sessions on which an episode reached `min_days` qualifying days: the close after which the stock would first have appeared on the table."""
    hits, misses, out = 0, cooldown + 1, []
    for i, hit in enumerate(flags):
        if hit:
            hits = hits + 1 if hits and misses <= cooldown else 1; misses = 0
            if hits == min_days: out.append(i)
        elif hits:
            misses += 1
            if misses > cooldown: hits = 0
    return out


def signal_record(flags, C, symbols):
    """What each past listing went on to do: the stock's move over each horizon less the average move of all `symbols` over the same sessions.
    Returns ({horizon: {n, avg, median, beat}}, {symbol: [count, average after about a month]}); a listing too recent for a horizon is left out of it."""
    symbols = [s for s in symbols if s in C.columns]; F = C[symbols].ffill(); entries = {s: list_entries(flags[s].tolist()) for s in symbols}; total, each = {}, {}
    for h in RECORD_HORIZONS:
        move = (F.shift(-h) / F - 1) * 100; gap = move.sub(move.mean(axis=1), axis=0); vals = []
        for s in symbols:
            v = gap[s].iloc[entries[s]].dropna().tolist(); vals += v
            if h == 20 and v: each[s] = [len(v), float(np.mean(v))]
        a = np.array(vals); total[h] = dict(n=len(a), avg=float(a.mean()), median=float(np.median(a)), beat=float((a > 0).mean() * 100)) if len(a) else None
    return total, each


def _touches(values, level, tolerance=.02):
    """Count separate visits to the resistance zone, not consecutive days in one visit."""
    inside = values.notna() & (values >= level * (1 - tolerance)) & (values <= level * (1 + tolerance))
    return int((inside & ~inside.shift(1, fill_value=False)).sum())


def _base_pre(C, H, L, DQ, RAT):
    """Plain arrays the base scan reads on every day, built once for the whole panel."""
    prev = C.shift(1)
    tr = np.fmax(np.fmax((H - L).abs(), (H - prev).abs()), (L - prev).abs())
    arr = lambda df: df.to_numpy(dtype=float)
    return dict(col={c: i for i, c in enumerate(C.columns)}, C=arr(C), H=arr(H.reindex(columns=C.columns)), L=arr(L.reindex(columns=C.columns)),
                DQ=arr(DQ.reindex(columns=C.columns)), RAT=arr(RAT.reindex(columns=C.columns)),
                atr20=arr(tr.rolling(20, min_periods=1).mean()), atr60=arr(tr.rolling(60, min_periods=1).mean()),
                ma50=arr(C.rolling(50, min_periods=50).mean()))


def _nanmean(a):
    a = a[~np.isnan(a)]
    return a.mean() if a.size else np.nan


def breakout_bases(C, H, L, DQ, RAT, symbols, T, pre=None):
    """Build an F&O base universe; the page applies optional quality filters."""
    rows = []
    pre = pre or _base_pre(C, H, L, DQ, RAT)
    Cn, Hn, Ln, DQn, RATn = pre["C"], pre["H"], pre["L"], pre["DQ"], pre["RAT"]
    for symbol in symbols:
        if symbol not in pre["col"] or T < min(BASE_WINDOWS): continue
        j = pre["col"][symbol]; best = None
        for window in BASE_WINDOWS:
            if T - window < 1: continue
            # Establish the range through yesterday so a genuine current breakout is measurable.
            c = Cn[T - window:T, j]; h = Hn[T - window:T, j]; l = Ln[T - window:T, j]
            if (~np.isnan(c)).sum() < window * .9 or (~np.isnan(h)).sum() < window * .9 or (~np.isnan(l)).sum() < window * .9: continue
            resistance, support = np.nanquantile(h, .90), np.nanquantile(l, .10)
            if np.isnan(resistance) or np.isnan(support) or support <= 0 or resistance <= support: continue
            width = (resistance / support - 1) * 100
            range_ok = width <= 10
            atr20, atr60 = pre["atr20"][T, j], pre["atr60"][T, j]
            compression = atr20 / atr60 if not np.isnan(atr60) and atr60 else np.nan
            compression_ok = not np.isnan(compression) and compression <= 1.0
            ma50 = pre["ma50"][:, j]
            slope = (ma50[T] / ma50[T - 20] - 1) * 100 if T >= 70 and not np.isnan(ma50[T - 20]) else np.nan
            trend_ok = not np.isnan(slope) and slope >= -2
            close = Cn[T, j]
            if np.isnan(close): continue
            location = (close - support) / (resistance - support)
            inside = ~np.isnan(h) & (h >= resistance * .98) & (h <= resistance * 1.02)
            touches = int(inside[0]) + int((inside[1:] & ~inside[:-1]).sum())
            touches_ok = touches >= 2
            recent_rat = RATn[max(0, T - 9):T + 1, j]
            delivery_days = int((recent_rat >= 1.25).sum())
            prior20 = _nanmean(DQn[T - 24:T - 4, j]); recent5 = _nanmean(DQn[T - 4:T + 1, j])
            delivery5 = recent5 / prior20 if not np.isnan(prior20) and prior20 else np.nan
            delivery_ok = delivery_days >= 2 or (not np.isnan(delivery5) and delivery5 >= 1.0)
            prior3 = Cn[max(0, T - 3):T, j]
            fresh = close > resistance * 1.005 and not (prior3 > resistance * 1.005).any()
            distance = (resistance / close - 1) * 100
            if fresh:
                delivery_ok = delivery_ok and bool((recent_rat[-3:] >= 1.25).any())
                stage = "fresh"
            elif distance <= 3 and location >= .75:
                stage = "near"
            elif location >= .75:
                stage = "building"
            else:
                continue
            score = ({"fresh": 3, "near": 2, "building": 1}[stage] * 100 + touches * 5 + delivery_days * 3
                     + (max(0, 1 - compression) * 20 if not np.isnan(compression) else 0) - max(distance, 0))
            item = dict(sym=symbol, stage=stage, base_days=window, support=support, resistance=resistance,
                        range_width=width, distance=distance, touches=touches, compression=compression,
                        ma50_slope=slope, delivery_days=delivery_days, delivery5=delivery5,
                        close=close, ratio=RATn[T, j], score=score,
                        range_ok=range_ok, compression_ok=compression_ok, trend_ok=trend_ok,
                        touches_ok=touches_ok, delivery_ok=delivery_ok)
            quality = sum((range_ok, compression_ok, trend_ok, touches_ok, delivery_ok))
            item["quality"] = quality
            if best is None or (item["quality"], item["score"]) > (best["quality"], best["score"]): best = item
        if best: rows.append(best)
    columns = ["sym", "stage", "base_days", "support", "resistance", "range_width", "distance", "touches",
               "compression", "ma50_slope", "delivery_days", "delivery5", "close", "ratio", "score",
               "range_ok", "compression_ok", "trend_ok", "touches_ok", "delivery_ok"]
    return pd.DataFrame(rows, columns=columns).sort_values(["stage", "score"], ascending=[True, False]).reset_index(drop=True)


FOLLOW_HORIZONS = (5, 10, 20)
FOLLOW_FLAGS = ("range_ok", "trend_ok", "compression_ok", "touches_ok", "delivery_ok")
FOLLOW_COLUMNS = ["sym", "t", "stage", "support", "close", "quality", *FOLLOW_FLAGS,
                  "r5", "r10", "r20", "x5", "x10", "x20", "mdd20", "fail20", "to_date", "age"]


BASE_CACHE_VERSION = 1


def _data_fingerprint(C, H, L, DQ, symbols, t):
    """A hash of everything the base scan reads up to and including session t, to 4 decimals: it changes if any earlier price or delivery figure is restated."""
    h = hashlib.sha1()
    for df in (C, H, L, DQ):
        h.update(np.round(np.nan_to_num(df[list(symbols)].iloc[:t + 1].to_numpy(float), nan=-1.0), 4).tobytes())
    return h.hexdigest()


def base_followthrough(C, H, L, DQ, RAT, symbols, T, nifty=None, cooldown=10, cache_path=None):
    """Replay the base scan on every past session and measure what happened next.

    A signal is the first day a stock appears in a stage after at least `cooldown` sessions out of
    it. Returns are from that day's close, so nothing after the signal date feeds the signal.
    `fail20` means the low undercut the base support within 20 sessions; it is only set once those
    20 sessions exist. `mdd20` is the worst low versus the signal close over the sessions seen.

    The signals found at each session depend only on data up to that session, so with `cache_path` they are kept between builds and only the newest
    sessions are scanned. The cache is used only if the earlier data is unchanged (see _data_fingerprint) and the symbol list is the same; otherwise everything is
    scanned again. What happened after each signal is always recomputed from the current data.
    """
    symbols = list(symbols); start = max(BASE_WINDOWS) + 1
    events, last_seen, done = [], {}, start - 1
    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, "rb") as f: c = pickle.load(f)
            if (c.get("v") == BASE_CACHE_VERSION and c["symbols"] == symbols and start - 1 <= c["t"] <= T and c["sig"] == _data_fingerprint(C, H, L, DQ, symbols, c["t"])):
                events, last_seen, done = c["events"], dict(c["last_seen"]), c["t"]
        except Exception:
            events, last_seen, done = [], {}, start - 1                                     # an unreadable cache is no cache
    pre = _base_pre(C, H, L, DQ, RAT)
    for t in range(done + 1, T + 1):
        frame = breakout_bases(C, H, L, DQ, RAT, symbols, t, pre=pre)
        for r in frame.itertuples():
            key = (r.sym, r.stage)
            fresh_signal = key not in last_seen or t - last_seen[key] > cooldown
            last_seen[key] = t
            if fresh_signal:
                events.append(dict(sym=r.sym, t=t, stage=r.stage, support=r.support, close=C[r.sym].iloc[t], quality=sum(getattr(r, f) for f in FOLLOW_FLAGS),
                                   flags={f: bool(getattr(r, f)) for f in FOLLOW_FLAGS}))
    if cache_path:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
            with open(cache_path, "wb") as f:
                pickle.dump(dict(v=BASE_CACHE_VERSION, symbols=symbols, t=T, last_seen=last_seen, events=events, sig=_data_fingerprint(C, H, L, DQ, symbols, T)), f)
        except OSError:
            pass
    nifty = None if nifty is None else np.asarray(nifty, dtype=float)
    series = {s: (C[s].to_numpy(float), L[s].to_numpy(float)) for s in {e["sym"] for e in events}}
    rows = []
    for e in events:
        t, close = e["t"], e["close"]; c, lo = series[e["sym"]]
        item = dict(sym=e["sym"], t=t, stage=e["stage"], support=e["support"], close=close, quality=e["quality"], age=T - t,
                    to_date=(c[-1] / close - 1) * 100 if t + 1 < len(c) and not np.isnan(c[-1]) else np.nan)
        for f in FOLLOW_FLAGS: item[f] = e["flags"][f]
        for h in FOLLOW_HORIZONS:
            ok = t + h <= T and not np.isnan(c[t + h]) and close > 0
            item[f"r{h}"] = (c[t + h] / close - 1) * 100 if ok else np.nan
            bench = nifty is not None and ok and nifty[t] and not np.isnan(nifty[t]) and not np.isnan(nifty[t + h])
            item[f"x{h}"] = item[f"r{h}"] - (nifty[t + h] / nifty[t] - 1) * 100 if bench else np.nan
        lows = lo[t + 1:t + 1 + max(FOLLOW_HORIZONS)]; lows = lows[~np.isnan(lows)]
        item["mdd20"] = (lows.min() / close - 1) * 100 if len(lows) else np.nan
        item["fail20"] = (bool(lows.min() < e["support"]) if len(lows) else None) if t + max(FOLLOW_HORIZONS) <= T else None
        rows.append(item)
    return pd.DataFrame(rows, columns=FOLLOW_COLUMNS)


def carry_last_trade(adj):
    """Prices with the sessions a stock did not trade filled in: the last traded price carries forward whatever the length of the gap (a suspension, a thin stock), but never beyond the
    stock's last real trade, so a delisted stock does not run on. Returns (prices, mask of the sessions that were filled)."""
    inside = adj.notna()[::-1].cummax()[::-1]                         # True up to each stock's last real trade
    C = adj.ffill(limit=5).fillna(adj.ffill().where(inside))           # a trailing run of up to 5 sessions is still carried, as before
    return C, adj.isna() & C.notna()


def closes_above_prior_closes(close, prior_close_high):
    """A fresh 52-week high counts only if the day closes above every close of the prior 252 sessions, not merely touches a new high intraday."""
    return bool(pd.notna(close) and pd.notna(prior_close_high) and close > prior_close_high)


def build(parsed, overrides=None, memberships=None, cache_dir=None):
    dates = sorted(parsed); memberships = memberships or {}
    fo_date = [d for d in dates if parsed[d]["fo"] is not None][-1]
    memberships["fo"] = list(parsed[fo_date]["fo"].index)
    requested = list(dict.fromkeys(memberships.get("top1000", []) + sum((memberships.get(k, []) for k in ("nifty500", "smallcap250", "nifty250", "nifty100", "fo")), [])))
    syms = panel.universe(parsed, requested); N = len(dates); T = N - 1
    W = lambda part, col: panel.wide(parsed, dates, syms, part, col)
    open_raw, high_raw, low_raw, close_raw = W("cm", "open"), W("cm", "high"), W("cm", "low"), W("cm", "close")
    isin, lot = W("cm", "isin"), W("fo", "lot")
    nse_dq, nse_tq = W("deliv", "dq"), W("deliv", "tq")
    bse_dq = panel.wide(parsed, dates, syms, "bse", "dq").fillna(0); bse_vol = panel.wide(parsed, dates, syms, "bse", "vol").fillna(0)
    dq_raw, tq_raw = nse_dq + bse_dq, nse_tq + bse_vol                      # NSE + BSE, in shares, as on the reference page
    bse_share = (bse_dq / dq_raw * 100)
    oi, doi = W("fo", "oi"), W("fo", "doi")
    # continuity check: the change a session reports must equal the difference between its closing total and the previous session's (a break means missing contract rows, a restated series,
    # or a special session such as a Saturday budget session that is not in the sessions held). oi_audit.py runs this over every session held.
    base = oi.shift(1).iloc[-1]; resid = ((oi - oi.shift(1)) - doi).iloc[-1]
    off = [s_ for s_ in resid.index if pd.notna(resid[s_]) and pd.notna(base[s_]) and abs(resid[s_]) > 2000 and abs(resid[s_]) > 0.02 * abs(base[s_])]
    n_oi = int(oi.iloc[-1].notna().sum())
    if off: print(f"open-interest check: {len(off)} of {n_oi} F&O stocks' reported change differs from the change in their totals on {dates[-1]:%d %b %Y} ({', '.join(off[:6])}{' ...' if len(off) > 6 else ''})")
    else: print(f"open-interest check: all {n_oi} F&O stocks' reported changes match the change in their totals on {dates[-1]:%d %b %Y}")
    nifty = pd.Series({d: parsed[d]["nifty"] for d in dates}).astype(float).ffill()
    turn = W("deliv", "turn_cr")
    ev = corp.find_events(close_raw.ffill(limit=5), isin, lot, turn, overrides, open_raw)
    F = corp.factors(pd.DatetimeIndex(dates), syms, ev)
    C, quiet = carry_last_trade(close_raw * F)
    O = (open_raw * F).where(~quiet, C); H = (high_raw * F).where(~quiet, C); L = (low_raw * F).where(~quiet, C); DQ = dq_raw / F; TQ = tq_raw / F      # flat candles on filled days
    allowed = set(syms)
    memberships = {k: [s for s in v if s in allowed] for k, v in memberships.items()}
    M = dict(bse_share=bse_share, dates=dates, syms=syms, memberships=memberships, N=N, T=T, events=ev, O=O, C=C, H=H, L=L, DQ=DQ, TQ=TQ, oi=oi, doi=doi, fut=W("fo", "fut"), nifty=nifty, close_raw=close_raw, dq_raw=dq_raw, tq_raw=tq_raw)
    M["unresolved"] = set()

    ret1 = C.pct_change(fill_method=None); sig_prev = ret1.rolling(60, min_periods=30).std().shift(1)
    small = ret1.abs() < 0.5 * sig_prev
    M["ret1"] = ret1; M["zmove"] = ret1 / sig_prev; M["OIadj"] = oi / F
    M["dcode"] = pd.DataFrame(np.where(ret1.isna(), np.nan, np.where(small, 0.0, np.sign(ret1))), index=ret1.index, columns=ret1.columns)
    A20 = DQ.shift(1).rolling(20, min_periods=15).mean(); RAT = DQ / A20; M["RAT"] = RAT
    ret1 = C.pct_change(fill_method=None)

    # ---------------- fresh 52-week highs (intraday high versus prior 252 sessions)
    # Use adjusted exchange highs so splits/bonuses do not create false breakouts.
    prior_52w = H.shift(1).rolling(252, min_periods=252).max()
    prior_close_52w = C.shift(1).rolling(252, min_periods=252).max()
    fo_set = set(memberships.get("fo", [])); highs = []
    for s in memberships.get("top1000", syms):
        today, prior = H[s].iloc[T], prior_52w[s].iloc[T]
        if pd.isna(today) or pd.isna(prior) or today < prior * (1 - 1e-10): continue
        close = C[s].iloc[T]
        if not closes_above_prior_closes(close, prior_close_52w[s].iloc[T]): continue          # a new intraday high that closes back under an earlier close in the window does not count
        highs.append(dict(sym=s, fo=s in fo_set, day_high=today, prior_high=prior, close=close,
                          close_from_high=(close / today - 1) * 100 if pd.notna(close) and today else np.nan,
                          px1d=ret1[s].iloc[T] * 100, ratio=RAT[s].iloc[T]))
    M["high52"] = pd.DataFrame(highs, columns=["sym", "fo", "day_high", "prior_high", "close", "close_from_high", "px1d", "ratio"])

    # ---------------- 1-day screen
    rows = []
    for s in syms:
        r = RAT[s].iloc[T]
        if pd.isna(r) or pd.isna(DQ[s].iloc[T]): continue
        o, d_ = oi[s].iloc[T], doi[s].iloc[T]
        rows.append(dict(sym=s, dq=DQ[s].iloc[T], ratio=r, delivpct=dq_raw[s].iloc[T] / tq_raw[s].iloc[T] * 100, px1d=ret1[s].iloc[T] * 100,
                         oi=o, doi=d_, doi_pct=d_ / (o - d_) * 100 if pd.notna(o) and pd.notna(d_) and (o - d_) else np.nan,
                         d_over_doi=DQ[s].iloc[T] / d_ if pd.notna(d_) and d_ != 0 else np.nan, pct=pctile(DQ[s], DQ[s].iloc[T]),
                         value_cr=dq_raw[s].iloc[T] * close_raw[s].iloc[T] / 1e7))
    M["screen"] = pd.DataFrame(rows).sort_values("ratio", ascending=False).reset_index(drop=True)

    # ---------------- persistent delivery (last 5 sessions)
    ret5 = C.pct_change(5, fill_method=None)
    sig5 = ret5.rolling(SIGMA_WINDOW, min_periods=30).std().shift(1)
    rows = []
    for s in syms:
        r5 = RAT[s].iloc[T - 4:T + 1]
        if r5.isna().any(): continue
        d125, d150 = int((r5 >= 1.25).sum()), int((r5 >= 1.5).sum())
        base = DQ[s].iloc[T - 24:T - 4].mean(); avg5 = DQ[s].iloc[T - 4:T + 1].mean()
        o, o0 = oi[s].iloc[T], oi[s].iloc[T - 5]
        d5 = doi[s].iloc[T - 4:T + 1].sum(min_count=5)
        hist5 = DQ[s].rolling(5).mean()
        rows.append(dict(sym=s, d125=d125, d150=d150, ratio=avg5 / base if base else np.nan, dq5=DQ[s].iloc[T - 4:T + 1].sum(),
                         delivpct=dq_raw[s].iloc[T - 4:T + 1].sum() / tq_raw[s].iloc[T - 4:T + 1].sum() * 100, px5=ret5[s].iloc[T] * 100,
                         px5_z=ret5[s].iloc[T] / sig5[s].iloc[T] if pd.notna(sig5[s].iloc[T]) and sig5[s].iloc[T] else np.nan,
                         oi=o, doi5=d5, doi_pct=d5 / o0 * 100 if pd.notna(o0) and o0 and pd.notna(d5) else np.nan,
                         d_over_doi=DQ[s].iloc[T - 4:T + 1].sum() / d5 if pd.notna(d5) and d5 != 0 else np.nan, pct=pctile(hist5, hist5.iloc[T])))
    pers = pd.DataFrame(rows)
    M["persist_all"] = pers
    M["persist"] = pers[pers["d125"] >= 3].sort_values("ratio", ascending=False).reset_index(drop=True)
    M["persist_from"] = dates[T - 5]

    # ---------------- moving averages
    ma = {n: C.rolling(n, min_periods=n).mean() for n in MA_SET}
    M["ma"] = ma; M["active_ma"] = [n for n in MA_SET if N >= n + 1]
    M["inactive_ma"] = [(n, n + 1 - N) for n in MA_SET if N < n + 1]
    dist = {n: (C / ma[n] - 1) * 100 for n in MA_SET}; M["dist"] = dist

    # ---------------- cash accumulation watch (F&O only)
    oi_adj = M["OIadj"]; oi_change = oi_adj.diff(); active_cash_mas = [n for n in CASH_MAS if N >= n]
    above = pd.DataFrame(True, index=C.index, columns=C.columns)
    known = pd.DataFrame(True, index=C.index, columns=C.columns)
    for n in active_cash_mas:
        above &= C > ma[n]
        known &= ma[n].notna()
    base = (ret1 > 0) & (RAT > 1.0) & (oi_change < 0) & known
    qualifies, tracking = split_cash_signals(base, above)

    def episode_rows(flags, track=False):
        rows = []; record, each = signal_record(flags, C, memberships.get("fo", [])); M.setdefault("cash_record", {})["tracking" if track else "confirmed"] = record
        for s in memberships.get("fo", []):
            state = episode_state(flags[s].tolist(), cooldown=2)
            if not state or state["days"] < CASH_MIN_DAYS: continue
            i = state["last_hit"]; prior_oi = oi_adj[s].iloc[i - 1] if i else np.nan; delta = oi_change[s].iloc[i]
            ma_distance = {f"ma{n}": dist[n][s].iloc[i] if n in active_cash_mas else np.nan for n in CASH_MAS}
            rows.append(dict(sym=s, days=state["days"], cooldown=state["cooldown"], new=appeared_today(flags[s].tolist(), min_days=CASH_MIN_DAYS), signal_date=dates[i],
                             ratio=RAT[s].iloc[i], px1d=ret1[s].iloc[i] * 100, **ma_distance,
                             oi=oi_adj[s].iloc[i], doi=delta, doi_pct=delta / prior_oi * 100 if pd.notna(prior_oi) and prior_oi else np.nan,
                             close=C[s].iloc[i], hits=[int(k) for k in np.flatnonzero(flags[s].to_numpy(dtype=bool))], past=each.get(s)))
        out = pd.DataFrame(rows)
        if len(out): out = out.sort_values(["cooldown", "days", "ratio"], ascending=[True, False, False]).reset_index(drop=True)
        return out

    M["cash_accumulation"] = episode_rows(qualifies)
    M["cash_tracking"] = episode_rows(tracking, track=True)
    M["cash_mas"] = active_cash_mas

    # ---------------- F&O consolidation and breakout candidates
    M["breakout_bases"] = breakout_bases(C, H, L, DQ, RAT, memberships.get("fo", []), T)
    started = time.time()
    M["base_signals"] = base_followthrough(C, H, L, DQ, RAT, memberships.get("fo", []), T, nifty=M.get("nifty"), cache_path=os.path.join(cache_dir, "base_events.pkl") if cache_dir else None)
    print(f"base follow-through: {len(M['base_signals'])} past signals replayed in {time.time() - started:.0f}s")

    # ---------------- relative performance
    def rel_at(t, h):
        if t - h < 0: return pd.Series(np.nan, index=syms)
        rs = C.iloc[t] / C.iloc[t - h] - 1; rn = nifty.iloc[t] / nifty.iloc[t - h] - 1
        return ((1 + rs) / (1 + rn) - 1) * 100
    rel = {}; lists = {}
    for name, h in HORIZONS:
        now, prev = rel_at(T, h).dropna(), rel_at(T - 1, h).dropna()
        top, bot = now.sort_values(ascending=False).head(LIST_N), now.sort_values().head(LIST_N)
        ptop, pbot = set(prev.sort_values(ascending=False).head(LIST_N).index), set(prev.sort_values().head(LIST_N).index)
        lists[name] = dict(top=top, bot=bot, new_top=set(top.index) - ptop, new_bot=set(bot.index) - pbot, n=len(now))
    relT = {name: rel_at(T, h) for name, h in HORIZONS}; M["relT"] = relT
    M["relPrev"] = {name: rel_at(T - 1, h) for name, h in HORIZONS}
    M["relrank"] = {name: relT[name].rank(ascending=False, method="min") for name, _ in HORIZONS}
    cnt_top = pd.Series(0, index=syms); cnt_bot = pd.Series(0, index=syms)
    for name, _ in HORIZONS:
        for s in lists[name]["top"].index: cnt_top[s] += 1
        for s in lists[name]["bot"].index: cnt_bot[s] += 1
    M["rel"] = lists; M["cnt_top"] = cnt_top; M["cnt_bot"] = cnt_bot

    # ---------------- names at a moving average (within 0.5 sigma of daily moves)
    sig = ret1.rolling(SIGMA_WINDOW, min_periods=40).std() * 100
    at = {}
    for n in M["active_ma"]:
        items = []
        for s in syms:
            d_now, d_prev, sg, sg_p = dist[n][s].iloc[T], dist[n][s].iloc[T - 1], sig[s].iloc[T], sig[s].iloc[T - 1]
            if pd.isna(d_now) or pd.isna(sg) or sg == 0: continue
            k = abs(d_now) / sg
            if k > 0.5: continue
            crossed = pd.notna(d_prev) and np.sign(d_now) != np.sign(d_prev)
            new = not (pd.notna(d_prev) and pd.notna(sg_p) and sg_p > 0 and abs(d_prev) / sg_p <= 0.5)
            items.append(dict(sym=s, above=d_now >= 0, crossed=bool(crossed), new=bool(new), dist=d_now, k=k, sigma=sg))
        at[n] = sorted(items, key=lambda x: x["k"])
    M["at"] = at; M["sigma"] = sig.iloc[T]

    # ---------------- delivery / relative-strength / moving-average confluence
    # Relative strength means a top-30 rank on at least one configured horizon.
    # The three tables are mutually exclusive strength tiers.
    nearest_ma = {}
    for n, items in at.items():
        for item in items:
            hit = dict(ma=n, dist=item["dist"], k=item["k"], crossed=item["crossed"], new=item["new"])
            if item["sym"] not in nearest_ma or hit["k"] < nearest_ma[item["sym"]]["k"]:
                nearest_ma[item["sym"]] = hit
    rows = []
    for _, r in M["persist"].iterrows():
        s = r.sym
        horizons = [name for name, _ in HORIZONS if pd.notna(M["relrank"][name].get(s)) and M["relrank"][name].get(s) <= LIST_N]
        values = [(name, M["relT"][name].get(s)) for name in horizons]
        strongest = max(values, key=lambda x: x[1]) if values else ("", np.nan)
        ma_hit = nearest_ma.get(s)
        rows.append(dict(sym=s, d125=r.d125, d150=r.d150, ratio=r.ratio, px5=r.px5, px5_z=r.px5_z,
                         rs_count=len(horizons), rs_horizons=", ".join(horizons), rs_best=strongest[1],
                         ma=np.nan if ma_hit is None else ma_hit["ma"], ma_dist=np.nan if ma_hit is None else ma_hit["dist"],
                         ma_sigma=np.nan if ma_hit is None else ma_hit["k"], ma_cross=False if ma_hit is None else ma_hit["crossed"]))
    confluence = pd.DataFrame(rows)
    if len(confluence):
        has_rs, has_ma = confluence.rs_count > 0, confluence.ma.notna()
        M["signal_all_three"] = confluence[has_rs & has_ma].sort_values(["rs_count", "ratio"], ascending=False).reset_index(drop=True)
        M["signal_delivery_rs"] = confluence[has_rs & ~has_ma].sort_values(["rs_count", "ratio"], ascending=False).reset_index(drop=True)
        M["signal_delivery_ma"] = confluence[~has_rs & has_ma].sort_values(["ma_sigma", "ratio"], ascending=[True, False]).reset_index(drop=True)
    else:
        empty = pd.DataFrame(columns=["sym", "d125", "d150", "ratio", "px5", "px5_z", "rs_count", "rs_horizons", "rs_best", "ma", "ma_dist", "ma_sigma", "ma_cross"])
        M["signal_all_three"] = M["signal_delivery_rs"] = M["signal_delivery_ma"] = empty
    return M
