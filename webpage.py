"""Static page: tabs, tables and an in-page chart. Everything is inline (no external requests), so it works on GitHub Pages or from a file."""
import shorts as shorts_mod
import patterns as patterns_mod
import technicals
import intel
import theme, keyboard
import sectors as sectors_mod
import readout as readout_mod
import html, json, re
import numpy as np, pandas as pd
import metrics
from guidance import validated_changes
import outlook

ARCHIVED_TABS = {"signals", "calls", "credit", "timeline"}     # tab keys switched off (not built or shown). Remove a key from this set to bring that tab back.
MINUS = "\u2212"
esc = html.escape


def fs(x):
    if x is None or pd.isna(x): return "–"
    a = abs(x)
    if a >= 1e7: return f"{x / 1e7:,.2f} cr"
    if a >= 1e5: return f"{x / 1e5:,.1f} L"
    return f"{x:,.0f}"


def fl(x):
    return "–" if x is None or pd.isna(x) else f"{x / 1e5:+,.1f} L".replace("-", MINUS)


def pc(x, d=1, plus=True):
    if x is None or pd.isna(x): return "–"
    s = f"{x:+.{d}f}%" if plus else f"{x:.{d}f}%"
    return s.replace("-", MINUS)


def mult(x, d=1):
    if x is None or pd.isna(x): return "–"
    if x < -99: return f"<{MINUS}99×"
    if x > 99: return ">99×"
    return f"{x:+.{d}f}×".replace("-", MINUS)


def zscore(x, d=1):
    return "–" if x is None or pd.isna(x) else f"{x:+.{d}f}σ".replace("-", MINUS)


def heat(v, full):
    if v is None or pd.isna(v): return ""
    a = min(abs(v) / full, 1.0) * 0.78
    role = "hg" if v > 0 else "hr"
    return f' style="background:color-mix(in srgb,var(--{role}) {a * 100:.0f}%,transparent)"'


def pct_badge(p):
    if p is None or pd.isna(p): return '<span class="pb">–</span>'
    a = max(0.0, (p - 50) / 50) * 0.8
    return f'<span class="pb" style="background:color-mix(in srgb,var(--hr) {a * 100:.0f}%,transparent)">{p:.0f}</span>'


def stk(s, M):
    w = ' <span class="warn" title="Unresolved price jump in this stock\'s history (see Corporate Actions). Moving averages may be distorted.">⚠</span>' if s in M["unresolved"] else ""
    if "_next_result" not in M:
        today, nxt = M["dates"][-1].normalize(), {}
        for r in M.get("results", []):
            if r["event_date"].normalize() >= today and (r["symbol"] not in nxt or r["event_date"] < nxt[r["symbol"]]["event_date"]): nxt[r["symbol"]] = r
        M["_next_result"] = nxt
    event = M["_next_result"].get(s)
    result = ""
    if event:
        result = f' <span class="resultmark" title="Upcoming result: {event["event_date"]:%d %b %Y}">Results {event["event_date"]:%-d %b}</span>'
    return f'<a class="stk" data-s="{esc(s)}">{esc(s)}</a>{result}{w}'


def bar(v, mx):
    w = max(0.03, min(1.0, v / mx)) * 120 if pd.notna(v) and mx else 3
    return f'<span class="bar" style="width:{w:.0f}px"></span>'


def table(head, rows, cls=""):
    th = "".join(f'<th class="{c}">{h}</th>' for h, c in head)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


# ------------------------------------------------------------------ tabs
def tab_screen(M, n=30, allowed=None):
    df = M["screen"]
    if allowed is not None: df = df[df.sym.isin(allowed)]
    df = df.head(n).reset_index(drop=True); mx = df["ratio"].max(); rows = []
    for i, r in df.iterrows():
        bse = M["bse_share"][r.sym].iloc[-1]
        rows.append(f'<tr><td class="mut">{i + 1}</td><td class="l">{stk(r.sym, M)}</td><td>{fs(r.dq)}</td><td class="mut">{bse:.0f}</td>'
                    f'<td class="l">{bar(r.ratio, mx)}<span class="bv">{r.ratio:.2f}×</span></td><td>{r.delivpct:.1f}</td><td{heat(r.px1d, 6)}>{pc(r.px1d)}</td>'
                    f'<td>{fs(r.oi)}</td><td{heat(r.doi_pct, 12)}>{fl(r.doi)}</td><td{heat(r.doi_pct, 12)}>{pc(r.doi_pct)}</td><td>{mult(r.d_over_doi)}</td>'
                    f'<td>{pct_badge(r.pct)}</td><td class="mut">{r.value_cr:,.0f}</td></tr>')
    head = [("#", "mut"), ("STOCK", "l"), ("DELIVERED", ""), ("BSE %", ""), (f"÷ 20-DAY AVG", "l"), ("DELIV %", ""), ("PX 1D", ""), ("SSF OI", ""), ("ΔOI 1D", ""), ("ΔOI %", ""), ("DELIV ÷ ΔOI", ""), (f"{M['hist_label']} PCT", ""), ("₹ CR", "")]
    return (f'<h2>1-day delivery vs 20-day average <span class="sub">TOP {n}</span></h2>'
            f'<p class="desc">Selected universe, {len(allowed or M["syms"])} names; shares, NSE + BSE. Deliv % = share of traded quantity that went home. {M["hist_label"]} pct = today\'s deliverable quantity against the stock\'s own history in this file ({M["N"]} sessions so far). '
            f'The 20-day average is the mean of the previous 20 sessions\' delivered shares. Futures OI is shares summed over all expiries. ₹ cr = delivered value.</p>' + table(head, rows))


def tab_persist(M, n=40, allowed=None):
    all_df = M["persist"]
    if allowed is not None: all_df = all_df[all_df.sym.isin(allowed)]
    df = all_df.head(n).reset_index(drop=True); mx = df["ratio"].max() if len(df) else 1; rows = []
    for i, r in df.iterrows():
        rows.append(f'<tr><td class="mut">{i + 1}</td><td class="l">{stk(r.sym, M)}</td><td>{int(r.d125)} <span class="mut">/</span> {int(r.d150)}</td><td class="l">{bar(r.ratio, mx)}<span class="bv">{r.ratio:.2f}×</span></td>'
                    f'<td>{fs(r.dq5)}</td><td>{r.delivpct:.1f}</td><td{heat(r.px5, 10)}>{pc(r.px5)}</td><td{heat(r.px5_z, 3)}>{zscore(r.px5_z)}</td><td>{fs(r.oi)}</td><td{heat(r.doi_pct, 25)}>{fl(r.doi5)}</td><td{heat(r.doi_pct, 25)}>{pc(r.doi_pct)}</td>'
                    f'<td>{mult(r.d_over_doi)}</td><td>{pct_badge(r.pct)}</td></tr>')
    head = [("#", "mut"), ("STOCK", "l"), ("DAYS ≥1.25× / 1.5×", ""), ("5-DAY AVG ÷ 20D", "l"), ("5D DELIVERED", ""), ("DELIV %", ""), ("PX 5D", ""), ("PX 5D Z", ""), ("SSF OI", ""), ("ΔOI 5D", ""), ("ΔOI %", ""), ("DELIV ÷ ΔOI", ""), (f"{M['hist_label']} PCT", "")]
    q = len(all_df); q15 = int((all_df["d150"] >= 3).sum())
    return (f'<h2>Persistent delivery <span class="sub">≥3 OF THE LAST 5 SESSIONS ABOVE 1.25× 20D</span></h2>'
            f'<p class="desc">{q} qualify ({q15} at 1.5×); sorted by 5-day average ÷ 20d (the 5-day mean of delivered shares over the mean of the 20 sessions before them). Price and OI change from {M["persist_from"]:%d %b}. '
            f'PX 5D Z compares the five-session price move with the stock\'s own prior 60-session distribution of five-session moves. {M["hist_label"]} pct ranks the 5-day average against the stock\'s own rolling 5-day averages.</p>' + table(head, rows))


def tab_signal_confluence(M, allowed=None):
    allowed = set(allowed or M["syms"])

    def block(frame, title, subtitle):
        frame = frame[frame.sym.isin(allowed)].head(35).reset_index(drop=True)
        rows = []
        for i, r in frame.iterrows():
            ma = "–" if pd.isna(r.ma) else f'{int(r.ma)}D · {pc(r.ma_dist)}' + (' · crossed' if r.ma_cross else '')
            rs = "–" if not r.rs_horizons else f'{esc(r.rs_horizons)} · best {pc(r.rs_best)}'
            rows.append(f'<tr><td class="mut">{i+1}</td><td class="l">{stk(r.sym, M)}</td>'
                        f'<td>{int(r.d125)}/5</td><td>{r.ratio:.2f}×</td><td>{pc(r.px5)}</td><td>{zscore(r.px5_z)}</td>'
                        f'<td class="l">{rs}</td><td class="l">{ma}</td></tr>')
        head = [("#", "mut"), ("STOCK", "l"), ("DELIVERY DAYS", ""), ("5D ÷ 20D", ""), ("PX 5D", ""), ("PX Z", ""), ("RELATIVE STRENGTH", "l"), ("NEAREST MA", "l")]
        content = table(head, rows, "signals") if rows else '<div class="card rempty">No stocks currently qualify for this tier.</div>'
        return f'<h3 class="signalsub">{esc(title)}</h3><p class="desc">{esc(subtitle)}</p>{content}'

    return ('<h2>Signal Confluence</h2><div class="subl">PERSISTENT DELIVERY · RELATIVE STRENGTH · MOVING-AVERAGE PROXIMITY</div>'
            '<p class="desc">Persistent delivery requires at least three of the last five sessions at 1.25× or more of the prior 20-day average. Relative strength means a top-30 rank versus Nifty on at least one tracked horizon. MA proximity means within 0.5σ of an active moving average. The tiers are mutually exclusive.</p>'
            + block(M["signal_all_three"], "1 · DELIVERY + RELATIVE STRENGTH + MA", "Strongest confluence: all three conditions are present.")
            + block(M["signal_delivery_rs"], "2 · DELIVERY + RELATIVE STRENGTH", "Persistent accumulation with market outperformance, but not currently close to a moving average.")
            + block(M["signal_delivery_ma"], "3 · DELIVERY + MA", "Persistent delivery near a moving average without a current top-30 relative-strength rank; monitoring tier."))


def tab_52w_highs(M):
    def points(values, lo=None, hi=None, width=420, height=132, left=8, right=8, top=8, bottom=8):
        values = pd.Series(values).astype(float)
        valid = values.dropna()
        if valid.empty: return ""
        if lo is None or hi is None:
            lo, hi = valid.min(), valid.max(); pad = (hi - lo) * .07 or max(abs(hi) * .02, 1)
            lo, hi = lo - pad, hi + pad
        xs = np.linspace(left, width - right, len(values))
        out, pen = [], False
        for x, value in zip(xs, values):
            if pd.isna(value): pen = False; continue
            y = top + (1 - (value - lo) / (hi - lo)) * (height - top - bottom)
            out.append(("L" if pen else "M") + f"{x:.1f},{y:.1f}"); pen = True
        return " ".join(out)

    def card(row):
        s = row.sym; start = max(0, M["T"] - 251); close = M["C"][s].iloc[start:M["T"] + 1]
        dq = M["DQ"][s].iloc[start:M["T"] + 1]; ratio = M["RAT"][s].iloc[start:M["T"] + 1]
        mas = [(n, close.rolling(n, min_periods=n).mean()) for n in (50, 100, 200)]
        plotted = pd.concat([close] + [series for _, series in mas]); lo, hi = plotted.min(), plotted.max()
        pad = (hi - lo) * .07 or max(abs(hi) * .02, 1); lo, hi = lo - pad, hi + pad
        price_paths = ''.join(f'<path class="h52ma ma{n}" d="{points(series, lo, hi)}"/>' for n, series in mas)
        width, y0, bar_h = 420, 150, 52
        max_dq = dq.max(skipna=True) or 1; bw = max(.7, width / max(1, len(dq)) * .72)
        bars = []
        for i, (value, hot) in enumerate(zip(dq, ratio >= 1.25)):
            if pd.isna(value): continue
            h = value / max_dq * bar_h; x = i * width / max(1, len(dq) - 1) - bw / 2
            bars.append(f'<rect class="h52bar{(" hot" if bool(hot) else "")}" x="{x:.1f}" y="{y0 + bar_h - h:.1f}" width="{bw:.1f}" height="{max(.7,h):.1f}"/>')
        result = stk(s, M); cap = M.get("market_cap_cr", {}).get(s)
        bucket = "unknown" if cap is None else "under5" if cap < 5000 else "5to10" if cap < 10000 else "10to20" if cap <= 20000 else "over20"
        cap_text = "Market cap unavailable" if cap is None else f'₹{cap:,.0f} cr market cap'
        return (f'<article class="h52card" data-mcap="{bucket}"><div class="h52head"><h3>{result}</h3><b class="{("g" if row.px1d >= 0 else "r")}">{pc(row.px1d)} on the day</b></div>'
                f'<svg class="h52svg" viewBox="0 0 420 210" role="img" aria-label="One-year price and delivered-share chart for {esc(s)}">'
                f'<path class="h52price" d="{points(close, lo, hi)}"/>{price_paths}<line x1="0" x2="420" y1="202" y2="202"/> {"".join(bars)}</svg>'
                f'<div class="h52meta"><span>HIGH <b>{row.day_high:,.2f}</b></span><span>CLOSE <b>{row.close:,.2f}</b></span><span>FROM HIGH <b>{pc(row.close_from_high)}</b></span><span>DELIVERY <b>{row.ratio:.2f}×</b></span></div>'
                f'<div class="h52legend"><i></i> PRICE <i class="m50"></i> 50D <i class="m100"></i> 100D <i class="m200"></i> 200D · {cap_text}</div></article>')

    def group(is_fo):
        frame = M["high52"]
        frame = frame[frame.fo == is_fo].sort_values(["ratio", "px1d"], ascending=False)
        if frame.empty: return '<div class="card rempty">No stocks in this group reached a fresh 52-week intraday high today.</div>'
        return '<div class="h52grid">' + ''.join(card(r) for r in frame.itertuples()) + '</div>'

    def copy_table():
        """Two small plain tables of the fresh 52-week highs, F&O names and non-F&O names, each with its own copy button, for pasting into a spreadsheet: name, last price, one-day change, and the distance from the 52-week high and from the 50-day average."""
        fr = M["high52"]
        if fr.empty: return '<div class="card rempty">No stock reached a fresh 52-week intraday high today.</div>'
        head = ["Stock", "Last price", "1D change", "% from 52W high", "% from 50DMA"]
        f = lambda v: "" if v is None or pd.isna(v) else f"{v:.2f}"

        def block(title, is_fo):
            sub = fr[fr.fo == is_fo].sort_values("px1d", ascending=False)
            if sub.empty: return f'<h3 class="fuh">{title} · 0</h3><div class="card rempty">None today.</div>'
            rows = []
            for r in sub.itertuples():
                s_ = r.sym; hi52 = max(r.day_high, r.prior_high); ma50 = M["ma"][50][s_].iloc[-1] if 50 in M.get("ma", {}) and s_ in M["ma"][50] else np.nan
                rows.append(f'<tr><td class="l">{esc(s_)}</td><td>{f(r.close)}</td><td>{f(r.px1d)}%</td><td>{f((r.close / hi52 - 1) * 100)}%</td><td>{"" if pd.isna(ma50) else f((r.close / ma50 - 1) * 100) + "%"}</td></tr>')
            return (f'<div class="copyblock"><div class="fobar"><h3 class="fuh">{title} · {len(sub)}</h3><button type="button" class="seg copytbl">COPY TABLE</button><span class="copymsg mut" aria-live="polite"></span></div>'
                    f'<table class="copytable"><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        return (block("F&amp;O", True) + block("NON F&amp;O", False)
                + f'<p class="desc">As of {M["dates"][-1]:%d %b %Y}. Sorted by the day\'s change. Each Copy Table button puts its table on the clipboard, tab-separated, ready to paste into a spreadsheet.</p>')

    charts = (f'<div class="h52group" data-h52-group="fo">{group(True)}</div><div class="h52group" data-h52-group="nonfo" hidden>'
              '<div class="h52caps"><button class="h52cap on" data-mcap-filter="all">ALL</button><button class="h52cap" data-mcap-filter="under5">&lt; ₹5,000 CR</button>'
              '<button class="h52cap" data-mcap-filter="5to10">₹5,000–10,000 CR</button><button class="h52cap" data-mcap-filter="10to20">₹10,000–20,000 CR</button>'
              '<button class="h52cap" data-mcap-filter="over20">&gt; ₹20,000 CR</button></div>'
              f'{group(False)}</div>')
    return ('<h2>Fresh 52-Week Highs</h2><div class="subl">Today’s intraday high reached the prior 252-session high, and the close is above every close in that window</div>'
            '<p class="desc">Three compact one-year charts per row. Delivery bars are highlighted when they are at least 1.25× the prior 20-session average. Click a ticker to open its full Stocks chart.</p>'
            + '<div class="btnrow">' + _subtabs([("charts", "CHARTS"), ("copy", "COPY TABLE")])
            + '<div class="h52tabs"><button class="h52tab on" data-h52="fo">F&amp;O</button><button class="h52tab" data-h52="nonfo">NON F&amp;O</button></div></div>'
            + f'<div class="subview" data-sub="charts">{charts}</div><div class="subview" data-sub="copy" hidden>{copy_table()}</div>')


def _subtabs(items):
    return ('<div class="subtabs" role="group">' + "".join(
        f'<button type="button" class="subtab{" on" if i == 0 else ""}" data-sub="{k}" aria-pressed="{"true" if i == 0 else "false"}">{label}</button>' for i, (k, label) in enumerate(items)) + '</div>')


BASE_FILTER_BUTTONS = (
    '<div class="basefilters" role="group" aria-label="Breakout base filters">'
    '<button class="basefilter on" data-base-filter="range" aria-pressed="true"><i></i>NARROW RANGE ≤10%</button>'
    '<button class="basefilter on" data-base-filter="compression" aria-pressed="true"><i></i>VOLATILITY COMPRESSION</button>'
    '<button class="basefilter on" data-base-filter="trend" aria-pressed="true"><i></i>FLAT / RISING 50DMA</button>'
    '<button class="basefilter on" data-base-filter="touches" aria-pressed="true"><i></i>2+ RESISTANCE TESTS</button>'
    '<button class="basefilter on" data-base-filter="delivery" aria-pressed="true"><i></i>DELIVERY CONFIRMATION</button>'
    '<span class="basecount" aria-live="polite"></span></div>'
)


def tab_breakout_bases(M):
    frame = M.get("breakout_bases", pd.DataFrame())
    by_sym = sectors_mod.by_symbol(M.get("sector_clusters") or [])

    def card(row):
        symbol = row.sym; end = M["T"] + 1; start = max(0, end - 120)
        o, h, l, c = (M[key][symbol].iloc[start:end] for key in ("O", "H", "L", "C"))
        dq, rat = M["DQ"][symbol].iloc[start:end], M["RAT"][symbol].iloc[start:end]
        mas = {n: M["C"][symbol].rolling(n, min_periods=n).mean().iloc[start:end] for n in (50, 100, 200)}
        valid = pd.concat([l, h] + list(mas.values())).dropna(); lo, hi = valid.min(), valid.max()
        pad = (hi - lo) * .06 or max(abs(hi) * .02, 1); lo, hi = lo - pad, hi + pad
        width, price_top, price_h, delivery_top, delivery_h = 420, 10, 145, 177, 48
        xs = np.linspace(8, width - 8, len(c)); bw = max(1.4, (width - 16) / max(1, len(c)) * .62)
        py = lambda value: price_top + (1 - (value - lo) / (hi - lo)) * price_h
        candles = []
        for x, ov, hv, lv, cv in zip(xs, o, h, l, c):
            if any(pd.isna(v) for v in (ov, hv, lv, cv)): continue
            colour = "var(--g)" if cv >= ov else "var(--r)"; top, bottom = py(max(ov, cv)), py(min(ov, cv))
            candles.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{py(hv):.1f}" y2="{py(lv):.1f}" stroke="{colour}"/>'
                           f'<rect x="{x-bw/2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(1,bottom-top):.1f}" fill="{colour}"/>')
        def path(values, cls):
            parts, pen = [], False
            for x, value in zip(xs, values):
                if pd.isna(value): pen = False; continue
                parts.append(("L" if pen else "M") + f"{x:.1f},{py(value):.1f}"); pen = True
            return f'<path class="basechartline {cls}" d="{" ".join(parts)}"/>'
        max_dq = dq.max(skipna=True) or 1; bars = []
        for x, value, ratio in zip(xs, dq, rat):
            if pd.isna(value): continue
            height = value / max_dq * delivery_h
            bars.append(f'<rect class="basevol{(" hot" if pd.notna(ratio) and ratio >= 1.25 else "")}" x="{x-bw/2:.1f}" y="{delivery_top+delivery_h-height:.1f}" width="{bw:.1f}" height="{max(1,height):.1f}"/>')
        base_start = xs[max(0, len(xs) - int(row.base_days))] if len(xs) else 8
        stage_label = {"building": "BUILDING A BASE", "near": "NEAR BREAKOUT", "fresh": "FRESH BREAKOUT"}[row.stage]
        distance_label = f'{row.distance:+.1f}% to resistance' if row.distance >= 0 else f'{abs(row.distance):.1f}% above resistance'
        flags = {"range": bool(row.range_ok), "compression": bool(row.compression_ok), "trend": bool(row.trend_ok),
                 "touches": bool(row.touches_ok), "delivery": bool(row.delivery_ok)}
        attrs = ' '.join(f'data-{key}="{str(value).lower()}"' for key, value in flags.items())
        cl = by_sym.get(symbol); ctag = f'<span class="ptst {"up" if row.stage == "fresh" else "near"}" title="Stocks of the same kind of business that are near a breakout or through one">{esc(cl["group"]).upper()} · {len(cl["members"])} TOGETHER</span>' if cl else ""
        return (f'<article class="basecard" {attrs}><div class="basehead"><div><h3>{stk(symbol, M)}</h3><span class="basestage {esc(row.stage)}">{stage_label}</span> {ctag}</div>'
                f'<b>{distance_label}</b></div><svg class="basechart" viewBox="0 0 420 238" role="img" aria-label="Candlestick consolidation chart for {esc(symbol)}">'
                f'<rect class="basezone" x="{base_start:.1f}" y="{py(row.resistance):.1f}" width="{width-base_start-8:.1f}" height="{max(1,py(row.support)-py(row.resistance)):.1f}"/>'
                f'<line class="baseres" x1="{base_start:.1f}" x2="412" y1="{py(row.resistance):.1f}" y2="{py(row.resistance):.1f}"/>'
                f'<line class="basesup" x1="{base_start:.1f}" x2="412" y1="{py(row.support):.1f}" y2="{py(row.support):.1f}"/>'
                f'{"".join(candles)}{path(mas[50], "ma50")}{path(mas[100], "ma100")}{path(mas[200], "ma200")}'
                f'<line class="baseaxis" x1="8" x2="412" y1="{delivery_top+delivery_h:.1f}" y2="{delivery_top+delivery_h:.1f}"/>{"".join(bars)}</svg>'
                f'<div class="basestats"><span>BASE <b>{int(row.base_days)}D</b></span><span>RANGE <b>{row.range_width:.1f}%</b></span><span>TESTS <b>{int(row.touches)}</b></span>'
                f'<span>20D/60D ATR <b>{row.compression:.2f}×</b></span><span>DELIVERY DAYS <b>{int(row.delivery_days)}/10</b></span><span>5D DELIVERY <b>{row.delivery5:.2f}×</b></span></div>'
                '<div class="baselegend"><i class="candle"></i> CANDLES <i class="m50"></i> 50D <i class="m100"></i> 100D <i class="m200"></i> 200D · blue bars = ≥1.25× delivery</div></article>')

    def group(stage):
        subset = frame[frame.stage == stage].sort_values("score", ascending=False) if len(frame) else frame
        return ('<div class="basegrid">' + ''.join(card(row) for row in subset.head(60).itertuples()) + '</div>'
                if len(subset) else '<div class="card rempty">No F&amp;O stocks currently qualify for this stage.</div>')

    scan = (cluster_html(M, compact=True, charts=0) + '<p class="desc">All cards are in the upper quarter of a valid 40-, 60- or 90-session base. Turn individual quality filters on or off above; your choices are remembered on this device.</p>'
            '<div class="basetabs"><button class="basetab on" data-base="near">NEAR BREAKOUT</button><button class="basetab" data-base="fresh">FRESH BREAKOUT</button><button class="basetab" data-base="building">BUILDING A BASE</button></div>'
            f'<div class="basegroup" data-base-group="near">{group("near")}</div><div class="basegroup" data-base-group="fresh" hidden>{group("fresh")}</div>'
            f'<div class="basegroup" data-base-group="building" hidden>{group("building")}</div>')
    return ('<h2>Breakout Bases</h2><div class="subl">F&amp;O stocks that have gone sideways near the top of their range</div>'
            + _subtabs([("scan", "SCANNER"), ("follow", "FOLLOW-THROUGH")]) + BASE_FILTER_BUTTONS
            + f'<div class="subview" data-sub="scan">{scan}</div><div class="subview" data-sub="follow" hidden>{tab_followthrough(M)}</div>')


def regime(M):
    """Where Nifty stands against its own 50 and 100-day averages, as a flag for how much a breakout should count: level 0 above both, 1 under the 50, 2 under the 100."""
    if "_regime" in M: return M["_regime"]
    n = M["nifty"].dropna() if M.get("nifty") is not None else []; out = None
    if len(n) >= 100:
        last = float(n.iloc[-1]); m50 = float(n.rolling(50).mean().iloc[-1]); m100 = float(n.rolling(100).mean().iloc[-1])
        lvl = 2 if last < m100 else 1 if last < m50 else 0
        text = {0: "Nifty is above its 50 and 100-day averages: breakouts have a supportive market behind them.",
                1: "Nifty is below its 50-day average: breakouts count for less than usual.",
                2: "Nifty is below its 100-day average: breakouts count for even less."}[lvl]
        out = dict(level=lvl, nifty=last, ma50=m50, ma100=m100, d50=(last / m50 - 1) * 100, d100=(last / m100 - 1) * 100, text=text,
                   label={0: "NIFTY ABOVE 50 & 100DMA", 1: "NIFTY BELOW 50DMA", 2: "NIFTY BELOW 100DMA"}[lvl])
    M["_regime"] = out
    return out


def _strip_line(v, colour="var(--ink)", avg=None, lo=None, hi=None, mid=None, w=300, h=56):
    """A plain line for the market strip: optional dashed average, optional fixed scale with a dotted line at `mid`."""
    v = [float(x) for x in v]; a = [None if x is None or pd.isna(x) else float(x) for x in (avg if avg is not None else [])]
    if len(v) < 3: return ""
    every = v + [x for x in a if x is not None]; lo = min(every) if lo is None else lo; hi = max(every) if hi is None else hi; span = (hi - lo) or 1
    X = lambda i: 2 + i * (w - 6) / (len(v) - 1); Y = lambda x: h - 3 - (x - lo) / span * (h - 6)
    path = lambda s: " ".join(f"{X(i):.1f},{Y(x):.1f}" for i, x in enumerate(s) if x is not None)
    return (f'<svg class="mkline" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            + (f'<line x1="0" x2="{w}" y1="{Y(mid):.1f}" y2="{Y(mid):.1f}" stroke="var(--line2)" stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>' if mid is not None else "")
            + (f'<polyline points="{path(a)}" fill="none" stroke="var(--am)" stroke-width="1.3" stroke-dasharray="4 3" vector-effect="non-scaling-stroke"/>' if a else "")
            + f'<polyline points="{path(v)}" fill="none" stroke="{colour}" stroke-width="1.8" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>')


STRIP_N = 126                        # about six months of sessions


def breadth(M):
    """How widely the market is moving: the share of stocks above their 50 and 200-day averages on each recent session, and today's advances and declines. Stocks that did not trade, or are too new for the average, are left out."""
    C = M.get("C"); ma = M.get("ma") or {}; out = {}
    if C is None or len(C) < 2: return out
    for n in (50, 200):
        if n not in ma: continue
        c, m = C.tail(STRIP_N), ma[n].tail(STRIP_N); ok = c.notna() & m.notna(); cnt = ok.sum(axis=1)
        s = ((c > m) & ok).sum(axis=1)[cnt >= 100] / cnt[cnt >= 100] * 100
        if len(s) and s.index[-1] == C.index[-1]: out[n] = dict(series=s, now=float(s.iloc[-1]), before=float(s.iloc[-21]) if len(s) > 20 else None, n=int(cnt.iloc[-1]))
    move = (C.iloc[-1] / C.iloc[-2] - 1).dropna(); out["ad"] = dict(up=int((move > 0).sum()), down=int((move < 0).sum()), flat=int((move == 0).sum()), median=float(move.median() * 100)) if len(move) else None
    return out


def market_strip(M):
    """The four panels at the top of Today: Nifty with its 50-day average, the share of stocks above two averages, and how many rose and fell."""
    nifty = M["nifty"].dropna(); g = regime(M); B = breadth(M); cells = []
    if len(nifty) > 1:
        chg = (nifty.iloc[-1] / nifty.iloc[-2] - 1) * 100
        note = f'{g["d50"]:+.1f}% from its 50-day average, {g["d100"]:+.1f}% from its 100-day'.replace("-", MINUS).replace(f"50{MINUS}day", "50-day").replace(f"100{MINUS}day", "100-day") if g else "Six months"
        cells.append(f'<div class="mkc {"" if not g else {0: "ok", 1: "caution", 2: "weak"}[g["level"]]}"{"" if not g else f" title={chr(34)}{esc(g["text"])}{chr(34)}"}><span class="mklab">Nifty 50</span><div class="mknum"><b>{nifty.iloc[-1]:,.0f}</b><span class="{"pup" if chg >= 0 else "pdn"}">{pc(chg, 2)}</span></div>'
                     f'{_strip_line(nifty.tail(STRIP_N), avg=nifty.rolling(50).mean().tail(STRIP_N))}<small>{note}</small>'
                     + (f'<small class="mkwarn">{esc(g["text"])}</small>' if g and g["level"] else "") + '</div>')
    for n in (50, 200):
        if n not in B: continue
        b = B[n]; d = None if b["before"] is None else b["now"] - b["before"]
        cells.append(f'<div class="mkc"><span class="mklab">Stocks above their {n}-day average</span><div class="mknum"><b>{b["now"]:.0f}%</b>' + (f'<span class="{"pup" if d >= 0 else "pdn"}">{d:+.0f} pts in a month</span>'.replace("-", MINUS) if d is not None else "")
                     + f'</div>{_strip_line(b["series"], colour="var(--blue)", lo=0, hi=100, mid=50)}<small>of {b["n"]:,} stocks · dotted line is 50%</small></div>')
    a = B.get("ad")
    if a:
        tot = a["up"] + a["down"] + a["flat"]
        cells.append(f'<div class="mkc"><span class="mklab">Rose and fell today</span><div class="mknum"><b class="pup">{a["up"]}</b><span class="mut">up</span><b class="pdn">{a["down"]}</b><span class="mut">down</span></div>'
                     f'<div class="mkbar" role="img" aria-label="{a["up"]} rose, {a["down"]} fell, {a["flat"]} unchanged"><i style="flex:{a["up"]};background:var(--g)"></i><i style="flex:{a["flat"]};background:var(--line2)"></i><i style="flex:{a["down"]};background:var(--r)"></i></div>'
                     f'<small>The middle stock moved {pc(a["median"], 1)}{f" · {a['flat']} unchanged" if a["flat"] else ""} · {tot:,} stocks</small></div>')
    return f'<div class="mkstrip">{"".join(cells)}</div>'


def price_line(M, sym, n=63, w=84, h=24):
    """About three months of closes as a tiny line, green when the stock is higher than at the start and red when lower."""
    C = M.get("C")
    if C is None or sym not in C: return ""
    v = [float(x) for x in C[sym].tail(n).dropna()]
    if len(v) < 10: return ""
    lo, hi = min(v), max(v); span = (hi - lo) or 1; pts = " ".join(f"{1 + i * (w - 5) / (len(v) - 1):.1f},{h - 3 - (x - lo) / span * (h - 6):.1f}" for i, x in enumerate(v)); chg = (v[-1] / v[0] - 1) * 100
    col = "var(--g)" if chg >= 0 else "var(--r)"
    return (f'<svg class="pline" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(sym)} over three months: {pc(chg, 0)}"><title>{pc(chg, 0)} in three months</title><polyline points="{pts}" fill="none" stroke="{col}" stroke-width="1.4" stroke-linejoin="round"/>'
            f'<circle cx="{w - 4}" cy="{pts.rsplit(",", 1)[1]}" r="2" fill="{col}"/></svg>')


def regime_badge(M, status):
    g = regime(M)
    if not g or g["level"] == 0 or status != "BREAKOUT": return ""
    t = ("Nifty is below its 50-day average: a breakout counts for less" if g["level"] == 1 else "Nifty is below its 100-day average: a breakout counts for even less")
    return f'<span class="ptst {"near" if g["level"] == 1 else "down"}" title="{t}">{"NIFTY < 50DMA" if g["level"] == 1 else "NIFTY < 100DMA"}</span>'


def mini_chart(M, symbol, n=70, w=220, ph=82, dh=26):
    """A small chart of the last n sessions: candles with the 50, 100 and 200-day averages over delivered-share bars (blue when delivery is at least 1.25x its average), as on the Breakout Bases cards."""
    T = M["T"]; end = T + 1; start = max(0, end - n)
    if symbol not in M["C"]: return ""
    o, h, l, c = (M[k][symbol].iloc[start:end] for k in ("O", "H", "L", "C")); dq, rat = M["DQ"][symbol].iloc[start:end], M["RAT"][symbol].iloc[start:end]
    mas = {k: M["ma"][k][symbol].iloc[start:end] for k in (50, 100, 200) if k in M["ma"]}
    valid = pd.concat([l, h] + list(mas.values())).dropna()
    if len(c) < 10 or not len(valid): return ""
    lo, hi = float(valid.min()), float(valid.max()); pad = (hi - lo) * .06 or max(abs(hi) * .02, 1); lo -= pad; hi += pad
    top, gap = 3, 4; dtop = top + ph + gap; H = dtop + dh
    xs = np.linspace(3, w - 3, len(c)); bw = max(1.0, (w - 6) / max(1, len(c)) * .62); py = lambda v: top + (1 - (v - lo) / (hi - lo)) * ph
    g = []
    for x, ov, hv, lv, cv in zip(xs, o, h, l, c):
        if any(pd.isna(v) for v in (ov, hv, lv, cv)): continue
        col = "var(--g)" if cv >= ov else "var(--r)"
        g.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{py(hv):.1f}" y2="{py(lv):.1f}" stroke="{col}" stroke-width=".8"/><rect x="{x - bw / 2:.1f}" y="{py(max(ov, cv)):.1f}" width="{bw:.1f}" height="{max(.8, abs(py(ov) - py(cv))):.1f}" fill="{col}"/>')
    for k, ser in mas.items():
        pts = [f"{x:.1f},{py(v):.1f}" for x, v in zip(xs, ser) if pd.notna(v)]
        if len(pts) > 1: g.append(f'<polyline class="basechartline ma{k}" points="{" ".join(pts)}"/>')
    mx = dq.max(skipna=True) or 1
    for x, v, r in zip(xs, dq, rat):
        if pd.isna(v): continue
        bh = max(.8, v / mx * (dh - 2)); g.append(f'<rect class="basevol{" hot" if pd.notna(r) and r >= 1.25 else ""}" x="{x - bw / 2:.1f}" y="{dtop + dh - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}"/>')
    return f'<svg class="minichart" viewBox="0 0 {w} {H}" role="img" aria-label="{esc(symbol)}: last {n} sessions with moving averages and delivery">{"".join(g)}</svg>'


def cluster_html(M, compact=False, limit=None, charts=None, rows=False):
    """Sector clusters as cards: the group, how many of its stocks are near a breakout or through one, each member with its delivery, and one line on what delivery says for the group."""
    cl = sorted(M.get("sector_clusters") or [], key=lambda c: -len(c["members"]) * (c["avg5"] or 1)); rest = 0
    if not cl: return ""
    if limit and len(cl) > limit: rest = len(cl) - limit; cl = cl[:limit]
    cards = []
    for c in cl:
        n = len(c["members"])
        count = f'{c["n_near"]} NEAR BREAKOUT' + (f' · {c["n_broke"]} BROKE OUT' if c["n_broke"] else "")
        k = len(c["members"]) if charts is None else charts
        chips = "".join(
            f'<div class="tdmem {"up" if m["state"] == "BROKE OUT" else ""}"><div class="tdmh"><b>{stk(m["sym"], M)}</b><span class="ptst {"up" if m["state"] == "BROKE OUT" else "near"}">{"BROKE OUT" if m["state"] == "BROKE OUT" else "NEAR"}</span></div>'
            f'{mini_chart(M, m["sym"])}<span class="tdmd {"hotd" if (m["today"] or 0) >= 1.25 else ""}">{"–" if m["today"] is None else f"{m["today"]:.1f}×"} <small>today</small> · {"–" if m["five"] is None else f"{m["five"]:.1f}×"} <small>5D</small></span></div>'
            for m in c["members"][:k])
        names = c["members"][k:]
        if names:
            lead = "ALSO" if k else "MEMBERS"
            chips += ('<div class="tdmem tdmore"><span class="tdlab">' + lead + '</span>' + " ".join(
                f'<span class="tdnm">{stk(m["sym"], M)} <small class="{"up" if m["state"] == "BROKE OUT" else ""}">{"BROKE OUT" if m["state"] == "BROKE OUT" else "NEAR"}</small> <small class="{"hotd" if (m["today"] or 0) >= 1.25 else "mut"}">{"–" if m["today"] is None else f"{m["today"]:.1f}×"}</small></span>' for m in names) + '</div>')
        tone = {"ABOVE NORMAL": f'Delivery is <b>above normal</b> across the group: {c["hot"]} of {n} at or over 1.25× their own average today, {c["avg5"]:.1f}× on average over five sessions.' if c["avg5"] is not None else "",
                "NORMAL": f'Delivery is <b>about normal</b>: {c["hot"]} of {n} over 1.25× today, {c["avg5"]:.1f}× over five sessions on average. Price is leading, not volume.' if c["avg5"] is not None else "",
                "LIGHT": f'Delivery is <b>light</b>: {c["avg5"]:.1f}× over five sessions on average, {c["hot"]} of {n} over 1.25× today. A breakout here would be on thin participation.' if c["avg5"] is not None else "",
                "NO DATA": ""}[c["tone"]]
        card = (f'<article class="tdclus {c["tone"].lower().replace(" ", "")}"><div class="tdclh"><span class="tdtag">SECTOR CLUSTER · {n} STOCKS</span><h3>{esc(c["group"])}</h3><span class="tdclcount">{count}</span></div>'
                     f'<div class="tdmems">{chips}</div><p class="tdcltone">{tone}</p></article>')
        if rows:
            five = f' <span class="mut">{c["avg5"]:.1f}× over 5 sessions</span>' if c["avg5"] is not None else ""
            word = {"ABOVE NORMAL": "Above normal", "NORMAL": "Normal", "LIGHT": "Light", "NO DATA": "No data"}[c["tone"]]
            card = (f'<details class="clrow"><summary><b class="clname">{esc(c["group"])}</b><span class="clcount">{c["n_near"]} near' + (f' · <b class="pup">{c["n_broke"]} broke out</b>' if c["n_broke"] else "")
                    + f'</span><span class="cltone {c["tone"].lower().replace(" ", "")}">{word}{five}</span><span class="clnames mut">{esc(", ".join(m["sym"] for m in c["members"][:6]))}{f" and {n - 6} more" if n > 6 else ""}</span></summary>{card}</details>')
        cards.append(card)
    more = f'<p class="tdsmall"><span class="mut">{rest} more sector cluster{"s" if rest != 1 else ""}</span> <a class="tdlink" data-go="patterns">SEE ALL ON BREAKOUT BASES →</a></p>' if rest else ""
    return f'<div class="{"clrows" if rows else "tdclusters"}{" compact" if compact else ""}">{"".join(cards)}</div>{more}'


def _breaks(M):
    """Fresh breakouts and breakdowns that came on high delivery, best first: those that broke on the latest session, then by the replayed edge of their kind of break (evidence.py), then by conviction and delivery multiple."""
    P = M.get("patterns") or {}; out = []
    for tf in ("daily", "weekly"):
        XX = P.get(tf)
        if not XX: continue
        for kind, _, _ in patterns_mod.KINDS:
            for r in XX["found"][kind]:
                x = r.get("brk_ratio")
                if r["status"] in ("BREAKOUT", "BREAKDOWN") and r.get("confirmed") and x is not None and not pd.isna(x): out.append((r, tf, kind))
    out.sort(key=lambda t: (t[0].get("event") != "BROKE", t[0].get("edge") is None, -(t[0].get("edge") or 0), -t[0].get("conv", 0), -t[0]["brk_ratio"]))
    return out


def today_data(M):
    """The three pattern charts the Today page draws in the browser (the stock's candles are only loaded there): which stock, and which of its patterns."""
    if "_today" in M: return M["_today"]
    br = _breaks(M); pick = []
    for want in ("BREAKOUT", "BREAKDOWN"):
        for r, tf, kind in br:
            if r["status"] == want and r["sym"] not in [p["s"] for p in pick]:
                pick.append(dict(s=r["sym"], k=kind, tf=tf[0], st=want)); break
    M["_today"] = dict(focus=pick)
    return M["_today"]


def _spark(vals, colour="var(--am)", w=220, h=46):
    v = [float(x) for x in vals if x is not None and not pd.isna(x)]
    if len(v) < 3: return ""
    lo, hi = min(v), max(v); span = (hi - lo) or 1
    pts = " ".join(f"{i * (w - 4) / (len(v) - 1) + 2:.1f},{h - 4 - (x - lo) / span * (h - 8):.1f}" for i, x in enumerate(v))
    return (f'<svg class="tdspark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true"><polyline points="{pts} {w - 2},{h} 2,{h}" fill="{colour}" opacity=".13"/>'
            f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="1.8" stroke-linejoin="round"/><circle cx="{w - 2}" cy="{h - 4 - (v[-1] - lo) / span * (h - 8):.1f}" r="2.6" fill="{colour}"/></svg>')


def _nice(name):
    return name.replace("BSE", "BSE").replace("MCX", "MCX").capitalize().replace("Bse", "BSE").replace("Mcx", "MCX")


def _pace(now, before):
    if not before: return "", ""
    d = (now / before - 1) * 100
    return f"{d:+.0f}%".replace("-", MINUS), "pup" if d >= 0 else "pdn"


SECTOR_MIN = 4                       # fewer stocks than this and one name decides the group's average


def sector_moves(M):
    """[group, [average % move over each period], [[symbol, move, ...], ...], market value in ₹ crore] for every business group with enough stocks: a plain average, so a large company counts the same as a small one."""
    C = M.get("C"); groups = {}; caps = M.get("market_cap_cr") or {}
    if C is None: return []
    for s, g in sectors_mod.load().items():
        if s in C.columns: groups.setdefault(g, []).append(s)
    filled = C.ffill(); last = filled.iloc[-1]; moves = {n: (last / filled.iloc[-1 - n] - 1) * 100 for n in SECTOR_PERIODS if len(C) > n}
    clean = lambda v: None if v is None or pd.isna(v) or not np.isfinite(v) else round(float(v), 1)
    out = []
    for g, syms in groups.items():
        if len(syms) < SECTOR_MIN: continue
        avg = [clean(moves[n][syms].mean()) if n in moves else None for n in SECTOR_PERIODS]
        if avg[0] is not None: out.append([g, avg, [[s] + [clean(moves[n][s]) if n in moves else None for n in SECTOR_PERIODS] for s in syms], int(sum(caps.get(s, 0) or 0 for s in syms))])
    return sorted(out, key=lambda x: -x[1][0])


SECTOR_PERIODS = (1, 5, 20, 63)


def sector_map_html(M):
    rows = sector_moves(M)
    if not rows: return ""
    M.setdefault("_sector_moves", rows)
    segs = "".join(f'<button type="button" class="fochip smp{" on" if i == 0 else ""}" data-p="{i}">{lab}</button>' for i, lab in enumerate(("TODAY", "5 DAYS", "1 MONTH", "3 MONTHS")))
    return (f'<section class="tdsec" id="td-sectors"><div class="tdsech"><h2>Sector map</h2><span class="mut">Bigger tiles are bigger groups by market value; colour is the average move of their stocks. Click one for its stocks</span><div class="urgrp smseg">{segs}</div></div>'
            '<div class="smgrid"></div><div class="smopen" hidden></div><p class="smends"></p></section>')


def tab_today(M):
    """The landing page: a headline, the three charts worth a look, what exchange and power activity says, the short ideas, and the rest of what is new. The market strip opens it."""
    br = _breaks(M); focus = today_data(M)["focus"]; date = M["dates"][-1]
    ups = [t for t in br if t[0]["status"] == "BREAKOUT"]; downs = [t for t in br if t[0]["status"] == "BREAKDOWN"]
    X = M.get("shorts") or {}; conf = X.get("confluence"); newshort = {}
    for k, v in (X.get("screens") or {}).items():
        for r in v["rows"].itertuples():
            if getattr(r, "new", False) and bool(getattr(r, "fo", True)): newshort.setdefault(r.sym, []).append(v["title"])
    multi = conf[conf["count"] >= 2] if conf is not None and len(conf) else None
    cash = M.get("cash_accumulation"); newcash = cash[cash["new"]] if cash is not None and len(cash) and "new" in cash else None
    bases = M.get("breakout_bases"); fresh = bases[bases["stage"] == "fresh"].sort_values("score", ascending=False) if bases is not None and len(bases) else None
    kinds = {k: t for k, t, _ in patterns_mod.KINDS}

    def why(r, tf, kind):
        unit = "weeks" if tf == "weekly" else "sessions"; way = "broke out of" if r["status"] == "BREAKOUT" else "broke down from"
        t = f'{esc(r["sym"])} {way} a {r["days"]}-{unit[:-1]} {kinds[kind].lower()} on <b>{r["brk_ratio"]:.1f}×</b> its normal delivery'
        return f'{t}. Conviction {int(r.get("conv", 0))} of 5 · target {r["target"]:,.0f} ({(r["target"] / r["close"] - 1) * 100:+.0f}%) · {r["touches_flat"]} touches on the flat side.'

    lead = ups[0] if ups else (downs[0] if downs else None)
    link = lambda n, what, to: f'<a data-jump="{to}" href="#" role="button"><b>{n}</b> {what}</a>'; s_ = lambda n, one, many=None: one if n == 1 else (many or one + "s")
    nc, nf = 0 if newcash is None else len(newcash), 0 if fresh is None else len(fresh); C0 = (M.get("sector_clusters") or [None])[0]
    headline = (f'At the close, {link(len(ups), s_(len(ups), "breakout"), "td-new")} and {link(len(downs), s_(len(downs), "breakdown"), "td-new")} came through on above-normal delivery' + (f', led by <b>{esc(lead[0]["sym"])}</b>' if lead else "")
                + (f'. <b>{esc(C0["group"])}</b> is a sector cluster: {link(len(C0["members"]), "of its stocks", "td-clusters")} are near a breakout together' if C0 else "")
                + f'. Also new: {link(len(newshort), s_(len(newshort), "short idea"), "td-short")}, {link(nc, s_(nc, "stock") + " in accumulation", "td-new")} and {link(nf, s_(nf, "fresh base"), "td-new")}.')
    hero = f'<section class="tdhero"><h1>{date:%A, %-d %B %Y}</h1>{market_strip(M)}<p class="tdlead">{headline}</p></section>'

    clus = cluster_html(M, charts=3, rows=True)
    clus_html = (f'<section class="tdsec" id="td-clusters"><div class="tdsech"><h2>Sector clusters</h2><span class="mut">Groups with several stocks near a breakout together, and whether delivery is above normal. Open one for its charts</span></div>{clus}</section>' if clus else "")
    # three charts to focus on: the best breakout and breakdown (drawn in the browser) and the strongest short idea
    cards = []
    for f in focus:
        r, tf, kind = next((t for t in br if t[0]["sym"] == f["s"] and t[0]["status"] == f["st"] and kinds[t[2]] == kinds[f["k"]]), (None, None, None))
        if r is None: continue
        up = r["status"] == "BREAKOUT"
        cards.append(f'<article class="tdfocus {"up" if up else "down"}" data-s="{esc(f["s"])}" data-k="{f["k"]}" data-tf="{f["tf"]}" data-st="{f["st"]}"><div class="tdfh"><span class="tdtag">{"BREAKOUT" if up else "BREAKDOWN"} · {tf.upper()}</span>{regime_badge(M, r["status"])}'
                     f'<h3>{stk(f["s"], M)}</h3></div><div class="tdchart"></div><p>{why(r, tf, kind)}</p></article>')
    if multi is not None and len(multi) and X.get("charts"):
        row = multi.iloc[0]; titles = {k: t for k, t, _ in shorts_mod.SCREENS}
        card = short_cards([row.sym], M, X, lambda sym: list(row.screens), cap=1)
        card = re.sub(r'<div class="shlegend">.*?</div>', "", card, count=1, flags=re.S)
        cards.append(f'<article class="tdfocus short"><div class="tdfh"><span class="tdtag">SHORT IDEA · {int(row["count"])} SCREENS AGREE</span></div>{card}'
                     f'<p>{esc(row.sym)} is flagged by <b>{" · ".join(esc(titles[k].title()) for k in row.screens)}</b>. A screen, not a recommendation.</p></article>')
    focus_html = (f'<section class="tdsec" id="td-charts"><div class="tdsech"><h2>Charts worth a look</h2><span class="mut">The best high-delivery break each way and the strongest short idea</span></div><div class="tdfocusgrid n{len(cards)}">{"".join(cards)}</div></section>' if cards else "")

    # exchange and power activity
    tiles2 = []
    XB = M.get("exchange_tracker") or {}
    if XB.get("available"):
        s_ = XB["series"]; r5 = s_["roll5"].iloc[-1]; r5b = s_["roll5"].iloc[-6] if len(s_) > 6 else None; d, c = _pace(r5, r5b)
        tiles2.append(('BSE OPTIONS', f'₹{r5:,.0f} cr', '5-session average a day, against five sessions ago', _spark(s_["roll5"].tail(80)), f'As of {XB["asof"]:%d %b %Y}', d, c, "exchange"))
    XM = M.get("mcx_tracker") or {}
    if XM.get("available"):
        s_ = XM["series"]; r5 = s_["roll5"].iloc[-1]; r5b = s_["roll5"].iloc[-6] if len(s_) > 6 else None; d, c = _pace(r5, r5b)
        tiles2.append(('MCX OPTIONS', f'₹{r5:,.0f} cr', '5-session average a day, against five sessions ago', _spark(s_["roll5"].tail(80), "var(--blue)"), f'Latest verified {XM["asof"]:%d %b %Y}', d, c, "exchange"))
    PW = M.get("power") or {}; ser = (PW.get("series") or {}).get("ALL")
    if ser:
        ys = sorted(ser["years"]); cur, prev = ser["years"][ys[-1]], ser["years"][ys[-2]] if len(ys) > 1 else None
        cur = [x for x in cur]; k = len([x for x in cur if x is not None]); win = [x for x in cur[max(0, k - 14):k] if x is not None]
        if win and prev:
            pw = [x for x in prev[max(0, k - 14):k] if x is not None]; d, c = _pace(sum(win) / len(win), sum(pw) / len(pw) if pw else None)
            iex = (PW.get("iex") or {}).get("latest") or {}
            tiles2.append(('POWER GENERATION', f'{sum(win) / len(win):,.0f} MU/day', 'Last 14 days, against the same days last year', _spark(cur[max(0, k - 80):k], "var(--g)"), f'Through {esc(PW["asof"])}', d, c, "alt"))
    t2 = "".join(f'<a class="tdact" data-go="{go}"><span class="tdlab">{n}</span><span class="tdnum"><b class="tdbig">{big}</b><span class="tdmeta {c}">{d}</span></span>{sp}<small class="mut">{basis} · {foot}</small></a>' for n, big, basis, sp, foot, d, c, go in tiles2)
    act_html = f'<section class="tdsec" id="td-activity"><div class="tdsech"><h2>Exchange and power activity</h2><span class="mut">Options premium turnover and power generation</span></div><div class="tdactgrid n{len(tiles2)}">{t2}</div></section>' if tiles2 else ""

    # short ideas
    chips = ""
    if multi is not None and len(multi):
        titles = {k: t for k, t, _ in shorts_mod.SCREENS}
        chips = "".join(f'<div class="tdchip"><div><b>{stk(r.sym, M)}</b><span class="mut">{" · ".join(esc(titles[k].title()) for k in r.screens)}</span></div>{price_line(M, r.sym)}</div>' for r in multi.head(8).itertuples())
    newchips = " ".join(f'<span class="tdpill">{stk(s_, M)}</span>' for s_ in list(newshort)[:14])
    short_html = ('<section class="tdsec" id="td-short"><div class="tdsech"><h2>Short ideas</h2><span class="mut">Flagged by two or more screens. Lines are the last three months</span><a class="tdlink" data-go="patterns">OPEN SHORT IDEAS →</a></div>'
                  + (f'<div class="tdchips">{chips}</div>' if chips else '<p class="mut">No F&amp;O stock is flagged by two screens today.</p>')
                  + (f'<p class="tdsmall"><span class="mut">NEW TODAY</span> {newchips}{" and " + str(len(newshort) - 14) + " more" if len(newshort) > 14 else ""}</p>' if newshort else "") + '</section>')

    # the strongest single readouts each way
    ups, downs = readout_mod.top(M.get("readout"))
    fo_set = set(M["memberships"].get("fo", []))
    def rdlist(items, sign):
        if not items: return '<p class="mut">None today.</p>'
        li = [f'<li data-fo="{int(s_ in fo_set)}"><b class="{"up" if sign > 0 else "dn"}">{"+" if r["score"] > 0 else MINUS}{abs(r["score"])}</b><span class="rdt">{stk(s_, M)}{" <span class=\"fotag\">F&amp;O</span>" if s_ in fo_set else ""}'
              f'{" <span class=\"ptst near\">MIXED</span>" if r["lean"] == "CONFLICTING" else ""} <span class="mut">{esc(" · ".join(dict.fromkeys(w[2].split(":")[0] for w in r["why"] if w[0] * sign > 0 and w[3])))}</span></span>{price_line(M, s_)}</li>' for s_, r in items]
        return f'<ol>{"".join(li)}</ol><p class="rdnone mut" hidden>No F&amp;O stock today.</p><button type="button" class="tdrdmore" hidden></button>'
    def rdhead(lab, items):
        nfo = sum(1 for s_, _ in items if s_ in fo_set)
        return f'<span class="tdlab">{lab} · <span class="rdcount" data-all="{len(items)}" data-fo="{nfo}">{len(items)}</span> <span class="rdword">STOCK{"" if len(items) == 1 else "S"}</span></span>'
    nfo_all = sum(1 for s_, _ in ups + downs if s_ in fo_set)
    rd_html = ('<section class="tdsec tdreadouts" id="td-readouts"><div class="tdsech"><h2>Stock readouts</h2><span class="mut">Stocks scoring above +2 or below −2 when every screen is added up. A tally, not a forecast. Lines are the last three months</span></div>'
               f'<div class="fobar"><span class="mut">SHOW</span><div class="urgrp"><button type="button" class="fochip rdfo on" data-fo="all">ALL · {len(ups) + len(downs)}</button><button type="button" class="fochip rdfo" data-fo="1">F&amp;O ONLY · {nfo_all}</button></div></div>'
               f'<div class="tdrdgrid"><div class="tdrd">{rdhead("ABOVE +2", ups)}{rdlist(ups, 1)}</div><div class="tdrd">{rdhead("BELOW −2", downs)}{rdlist(downs, -1)}</div></div></section>')

    # the rest
    def pills(items): return " ".join(f'<span class="tdpill">{x}</span>' for x in items)
    cashp = [f'{stk(r.sym, M)} <span class="mut">{int(r.days)}D · {r.ratio:.1f}×</span>' for r in newcash.itertuples()] if newcash is not None and len(newcash) else []
    basep = [f'{stk(r.sym, M)} <span class="mut">{int(r.base_days)}D base</span>' for r in fresh.head(12).itertuples()] if fresh is not None and len(fresh) else []
    morebr = [f'{stk(r["sym"], M)} <span class="mut">{kinds[k].title()} · {tf} · {r["brk_ratio"]:.1f}×</span>' for r, tf, k in br[:40] if r["sym"] not in [f["s"] for f in focus]][:14]
    blocks = [("HIGH-DELIVERY BREAKS", morebr, "patterns"), ("ACCUMULATION", cashp, "cash"), ("BREAKOUT BASES", basep, "patterns")]
    none = [lab.lower() for lab, items, _ in blocks if not items]
    rest = ('<section class="tdsec" id="td-new"><div class="tdsech"><h2>Also new today</h2></div><div class="tdrest">'
            + "".join(f'<div><span class="tdlab">{lab} · <a class="tdlink" data-go="{go}">SEE ALL →</a></span><p>{pills(items)}</p></div>' for lab, items, go in blocks if items)
            + '<div><span class="tdlab">YOUR WATCHLIST</span><div id="today-wl" class="ptwl"></div></div></div>'
            + (f'<p class="mut tdnone">Nothing {"else " if len(none) < 3 else ""}new in {" or ".join([", ".join(none[:-1]), none[-1]] if len(none) > 1 else none)}.</p>' if none else "") + '</section>')
    parts = [("td-sectors", "Sector map", sector_map_html(M)), ("td-intel", "Intelligence", intel_html(M)), ("td-activity", "Exchange and power", act_html), ("td-charts", "Charts", focus_html), ("td-short", "Short ideas", short_html), ("td-readouts", "Readouts", rd_html), ("td-clusters", "Sector clusters", clus_html),
             ("td-new", "Also new", rest)]
    jump = '<nav class="tdjump" aria-label="On this page">' + "".join(f'<a data-jump="{k}" href="#" role="button">{lab}</a>' for k, lab, h in parts if h) + '</nav>'
    return f'<div class="today">{hero}{jump}{"".join(h for _, _, h in parts)}</div>'


def intel_html(M):
    """The day's intelligence (intel/days, written by the daily StockScans run): the story, the industries it touches, and each running thread against what was said before."""
    days = M.get("intel") or []
    if not days: return ""
    d = days[-1]; known = set(M["memberships"].get("top1000", []))
    sym = lambda s: f'<a class="stk" data-s="{esc(s)}">{esc(s)}</a>' if s in known else f'<b>{esc(s)}</b>'          # no result badge: it breaks the lines, and the stock's page has it
    row = lambda cls, lab, name, text, side, sub="": f'<div class="inrow"><span class="intag {cls}">{lab}</span><b class="inname">{esc(name)}{sub}</b><div class="intext">{text}</div><div class="inside">{side}</div></div>'
    links = lambda src: " · ".join(f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(n)}</a>' for n, u in src)
    short = lambda x: f"{pd.Timestamp(x):%-d %b}"
    story = "".join(f"<p>{esc(p)}</p>" for p in d["story"])
    inds = "".join(row(x["effect"], intel.EFFECTS[x["effect"]], x["name"], esc(x["why"]), " ".join(sym(s) for s in x.get("stocks", []))) for x in sorted(d.get("industries", []), key=lambda x: ["hurt", "helped", "mixed"].index(x["effect"])))
    rank = {"against": 0, "new": 1, "builds": 2}
    ths = [row(t["stance"], intel.STANCES[t["stance"]], t["title"], esc(t["today"]) + (f'<p class="inwas">{short(t["before_date"])}: {esc(t["before"])}</p>' if t.get("before") else ""),
               f'<span class="insrc">{links(t["src"])}</span>', f'<small>{esc(", ".join(t["industries"]))}</small>') for t in sorted(d["threads"], key=lambda t: rank[t["stance"]])]
    nv = sum(len(v["src"]) for v in d.get("voices", []))
    voices = "".join(row("insym", sym(v["sym"]), v["company"], esc(v["said"]), f'<span class="insrc">{links(v["src"])}</span>') for v in d.get("voices", []))
    checks = "".join(f"<li>{esc(c)}</li>" for c in d.get("checks", []))
    past = "".join(f'<details class="inpast"><summary>{esc(o.get("covers") or short(o["date"]))} · {esc(o["headline"])}</summary>{"".join(f"<p>{esc(p)}</p>" for p in o["story"])}</details>' for o in reversed(days[-11:-1]))
    return (f'<section class="tdsec tdintel" id="td-intel"><div class="tdsech"><h2>The day\'s intelligence</h2><span class="mut">{esc(d.get("covers") or short(d["date"]))} · management interviews and news, from StockScans</span></div>'
            f'<h3>{esc(d["headline"])}</h3><div class="instory">{story}</div>'
            + (f'<h4>Industries affected</h4><div class="inrows">{inds}</div>' if inds else "")
            + (f'<h4>Compared with earlier days</h4><div class="inrows">{"".join(ths[:3])}</div>' if ths else "")
            + (_fold(f"{len(ths) - 3} MORE RUNNING TOPIC{'' if len(ths) == 4 else 'S'}", f'<div class="inrows">{"".join(ths[3:])}</div>') if len(ths) > 3 else "")
            + (_fold(f'EVERY INTERVIEW · {nv} FROM {len(d["voices"])} COMPAN{"Y" if len(d["voices"]) == 1 else "IES"}', f'<div class="inrows">{voices}</div>') if voices else "")
            + (_fold("CHECKED OR SET ASIDE", f"<ul>{checks}</ul>") if checks else "") + (_fold(f"EARLIER DAYS · {len(days) - 1}", past) if past else "") + '</section>')


def tab_catalysts(M):
    """Catalysts: the pharma tracker, plus upcoming result meetings (moved here from the switched-off Call Library)."""
    return ('<h2>Catalysts</h2><div class="subl">Dated pharma events, updated weekly, and company result meetings to come</div>'
            + _subtabs([("pharma", "PHARMA"), ("results", "UPCOMING RESULTS")])
            + f'<div class="subview" data-sub="pharma">{_tab_pharma_catalysts(M)}</div>'
            f'<div class="subview" data-sub="results" hidden>{_embed(tab_upcoming_results(M))}</div>')


def _tab_pharma_catalysts(M):
    """Pharma catalyst tracker: its own page (catalysts/index.html, written by catalysts/build.py and copied into the Pages build), shown here in a frame."""
    return ('<p class="desc">Dated catalysts for Indian pharma above 30,000 cr, with what each could mean for FY28E revenue, EBITDA or PAT. '
            'Open the <a class="stk" href="catalysts/index.html" target="_blank" rel="noopener">full page</a>.</p>'
            '<iframe src="catalysts/index.html?embed=1" loading="lazy" title="Pharma catalyst tracker" '
            'style="width:100%;height:calc(100vh - 190px);min-height:620px;border:0;background:var(--bg)"></iframe>')


def tab_timeline(M):
    """How the page evolved: a strip of numbers, the commit activity, what was removed, and the timeline itself, phase by phase."""
    T = M.get("timeline")
    if not T: return '<h2>Timeline</h2><div class="card rempty">The timeline is not available in this build.</div>'
    st = T["stats"]; kinds = dict(T["kinds"]); repo = T.get("repo", "")
    days = (pd.Timestamp(M["dates"][-1]).normalize() - pd.Timestamp(st["first"])).days + 1
    tile = lambda big, lab: f'<div class="tdtile"><b>{big}</b><span>{lab}</span></div>'
    tiles = (tile(f"{days}", "DAYS FROM THE FIRST COMMIT") + tile("–" if st["prs"] is None else str(st["prs"]), "PULL REQUESTS MERGED") + tile("–" if st["commits"] is None else str(st["commits"]), "COMMITS")
             + tile(str(M.get("_ntabs", "–")), "TABS TODAY") + tile(str(M["N"]), "SESSIONS OF HISTORY") + tile(str(st["removed"]), "THINGS TAKEN OUT"))
    act = _timeline_activity(T)
    gone = "".join(f'<li><a data-tl="{i}">{esc(n["title"])}</a> <span class="mut">{pd.Timestamp(n["date"]):%d %b}</span></li>' for i, n in _tl_nodes(T) if n["kind"] == "removed")
    filters = '<button type="button" class="tlfilter on" data-k="all">ALL</button>' + "".join(f'<button type="button" class="tlfilter" data-k="{k}">{lab}</button>' for k, lab in T["kinds"])
    blocks = []
    idx = 0
    for ph in T["phases"]:
        if not ph["nodes"]: continue
        items = []
        for n in ph["nodes"]:
            prs = "".join(f'<a class="tlpr" href="https://github.com/{esc(repo)}/pull/{p}" target="_blank" rel="noopener">#{p}</a>' if repo else f'<span class="tlpr">#{p}</span>' for p in n.get("prs", [])[:6])
            more = f'<span class="tlpr mut">+{len(n["prs"]) - 6}</span>' if len(n.get("prs", [])) > 6 else ""
            body = (f'<p class="tlwhat">{esc(n["what"])}</p>' if n.get("what") else "") + (f'<div class="tlwhy"><span>{"WHAT IT SHOWED" if n["kind"] != "removed" else "WHY IT WENT"}</span>{esc(n["insight"])}</div>' if n.get("insight") else "")
            tabchip = f'<span class="tltab">{esc(n["tab"])}</span>' if n.get("tab") else ""
            items.append(f'<li class="tlnode k-{n["kind"]}{" auto" if n.get("auto") else ""}" data-k="{n["kind"]}" id="tl-{idx}"><i class="tldot"></i><div class="tlcard"><div class="tlmeta"><time>{pd.Timestamp(n["date"]):%d %b %Y}</time>'
                         f'<span class="tlkind k-{n["kind"]}">{esc(kinds.get(n["kind"], n["kind"].upper()))}</span>{tabchip}</div>'
                         f'<h4>{esc(n["title"])}</h4>{body}<div class="tlprs">{prs}{more}</div></div></li>')
            idx += 1
        blocks.append(f'<section class="tlphase" data-phase="{esc(ph["key"])}"><header><span class="tlspan">{esc(ph["span"])}</span><h3>{esc(ph["label"])}</h3><p>{esc(ph["blurb"])}</p><span class="tlcount mut">{len(ph["nodes"])} CHANGE{"S" if len(ph["nodes"]) != 1 else ""}</span></header><ol class="tl">{"".join(items)}</ol></section>')
    return ('<div class="timeline"><section class="tdhero tlhero"><div class="tdkick">THE BUILD LOG, READ AS A STORY</div><h1>How this page<br>got here.</h1>'
            '<p class="tdlead">From a single cash-market screen to a briefing page: what was added, what was tried and taken out, and what each step showed. New changes appear here as they are merged.</p>'
            f'<div class="tdtiles">{tiles}</div></section>'
            f'<section class="tdsec"><div class="tdsech"><h2>Activity</h2><span class="mut">Commits per day; the first week was transcript batches, the later peaks are the larger features</span></div>{act}</section>'
            + (f'<section class="tdsec"><div class="tdsech"><h2>Taken out along the way</h2><span class="mut">Removing things is part of the history</span></div><ul class="tlgone">{gone}</ul></section>' if gone else "")
            + f'<section class="tdsec"><div class="tdsech"><h2>Timeline</h2><div class="tlfilters" role="group" aria-label="Filter by kind of change">{filters}</div></div>{"".join(blocks)}</section></div>')


def _tl_nodes(T):
    out, i = [], 0
    for ph in T["phases"]:
        for n in ph["nodes"]: out.append((i, n)); i += 1
    return out


def _timeline_activity(T):
    """Bars of commits per calendar day between the first commit and the last, with the start of each phase marked."""
    a = T.get("activity") or []
    if not a: return '<p class="mut">The commit history is not available in this build.</p>'
    days = pd.date_range(a[0][0], a[-1][0]); counts = {d: c for d, c in a}
    vals = [counts.get(f"{d:%Y-%m-%d}", 0) for d in days]; mx = max(vals) or 1; w, h, l, b = 1000, 96, 4, 20; bw = (w - l * 2) / len(vals)
    bars = "".join(f'<rect x="{l + i * bw:.1f}" y="{h - b - v / mx * (h - b - 6):.1f}" width="{max(1, bw - 3):.1f}" height="{max(0, v / mx * (h - b - 6)):.1f}" fill="var(--am)" opacity=".85"><title>{d:%d %b}: {v} commit{"s" if v != 1 else ""}</title></rect>' for i, (d, v) in enumerate(zip(days, vals)) if v)
    marks, legend, k = "", [], 0
    for ph in T["phases"]:
        if ph["key"] == "latest" or not ph["nodes"]: continue
        k += 1; d0 = pd.Timestamp(ph["nodes"][0]["date"]); i = (d0 - days[0]).days
        marks += f'<line x1="{l + i * bw:.1f}" x2="{l + i * bw:.1f}" y1="0" y2="{h - b}" stroke="var(--line2)" stroke-dasharray="2 3"/><text x="{l + i * bw + 3:.1f}" y="{h - 6}" fill="var(--ac)" font-size="11" font-weight="700" font-family="monospace">{k}</text>'
        legend.append(f'<span><b>{k}</b> {esc(ph["label"])}</span>')
    return f'<svg class="tlactivity" viewBox="0 0 {w} {h}" role="img" aria-label="Commits per day">{marks}{bars}</svg><div class="tllegend mut">{"".join(legend)}</div>'


def cash_record_html(M):
    """What stocks did after past listings, for both lists, against the average F&O stock over the same sessions."""
    R = M.get("cash_record") or {}; body = ""
    for key, name, note in (("confirmed", "Confirmed", "above every average"), ("tracking", "Tracking", "below at least one")):
        r = R.get(key) or {}
        if not any(r.values()): continue
        cells = ""
        for h, _ in RECORD_WORDS:
            x = r.get(h)
            cells += '<div class="acell mut">Too few yet</div>' if not x or x["n"] < 20 else (
                f'<div class="acell" title="{x["n"]:,} past listings, middle one {pc(x["median"], 1)}"><b class="{"pup" if x["avg"] >= 0 else "pdn"}">{pc(x["avg"], 1)}</b>'
                f'<span class="abar" aria-hidden="true"><i style="width:{x["beat"]:.0f}%"></i></span><small>{x["beat"]:.0f}% beat the average · {x["n"]:,} cases</small></div>')
        body += f'<div class="arow"><div class="aname"><b>{name}</b><small>{note}</small></div>{cells}</div>'
    if not body: return ""
    return ('<h3 class="cashsub">How past signals did</h3><p class="desc">Average move after a stock first joined each list, less the average F&amp;O stock over the same days. The mark on each bar is one half: a bar short of it means most stocks lagged.</p>'
            f'<div class="arec"><div class="arow ahead"><div></div>{"".join(f"<div>{word}</div>" for _, word in RECORD_WORDS)}</div>{body}</div>'
            '<p class="desc">Uses today\'s F&amp;O list, so stocks that have since left it are missing. Trading costs are not included.</p>')


RECORD_WORDS = ((5, "After a week"), (20, "After a month"), (63, "After three months"))


def tab_cash_accumulation(M):
    def card(r):
        state = '<span class="setupstate active">Active</span>' if r.cooldown == 0 else f'<span class="setupstate cool">Cooldown {int(r.cooldown)}/2</span>'
        past = getattr(r, "past", None); n_ = past[0] if isinstance(past, list) else 0
        record = f'Earlier listings: {n_}, averaging <b class="{"pup" if past[1] >= 0 else "pdn"}">{pc(past[1], 1)}</b> against the average F&amp;O stock a month later' if n_ else "No earlier listing old enough to measure"
        return (f'<div class="card ptc acc" data-s="{esc(r.sym)}" data-hits="{",".join(map(str, getattr(r, "hits", [])))}"><div class="ptch"><b>{stk(r.sym, M)}</b><span class="mut">{r.close:,.2f}</span><span class="{"pup" if r.px1d >= 0 else "pdn"}">{pc(r.px1d)}</span>'
                f'<span class="ptcs">{"<span class=newcash>New today</span>" if r.new else ""}{state}</span></div><div class="ptcc"></div>'
                f'<div class="ptci"><b>{int(r.days)}</b> signal days, last {r.signal_date:%d %b} · delivery <b>{r.ratio:.2f}×</b> · open interest <b>{pc(r.doi_pct)}</b><br>{record}</div></div>')

    def block(df, empty_text):
        rows = []
        for i, r in df.iterrows():
            state = f'<span class="setupstate active">Active</span>' if r.cooldown == 0 else f'<span class="setupstate cool">Cooldown {int(r.cooldown)}/2</span>'
            fresh = '<span class="newcash">New today</span>' if r.new else ''
            rows.append(f'<tr class="{"cashnew" if r.new else ""}"><td class="mut">{i + 1}</td><td class="l">{stk(r.sym, M)} {fresh}</td><td>{state}</td><td><b>{int(r.days)}D</b></td>'
                        f'<td>{r.signal_date:%d %b}</td><td{heat(r.ratio - 1, 1.5)}>{r.ratio:.2f}×</td><td{heat(r.px1d, 5)}>{pc(r.px1d)}</td>'
                        f'<td>{fs(r.oi)}</td><td{heat(r.doi_pct, 8)}>{fl(r.doi)}</td><td{heat(r.doi_pct, 8)}>{pc(r.doi_pct)}</td><td>{r.close:,.2f}</td>'
                        f'<td{heat(r.ma50, 15)}>{pc(r.ma50)}</td><td{heat(r.ma100, 15)}>{pc(r.ma100)}</td><td{heat(r.ma200, 15)}>{pc(r.ma200)}</td></tr>')
        head = [("#", "mut"), ("STOCK", "l"), ("STATUS", ""), ("SETUP DAYS", ""), ("LAST SIGNAL", ""),
                ("DELIVERY ÷ 20D", ""), ("PX 1D", ""), ("SSF OI", ""), ("ΔOI", ""), ("ΔOI %", ""), ("CLOSE", ""),
                ("50MA DIST", ""), ("100MA DIST", ""), ("200MA DIST", "")]
        if not rows: return f'<div class="card rempty">{empty_text}</div>'
        return f'<div class="ptcgrid" data-accview="charts">{"".join(card(r) for r in df.itertuples())}</div><div data-accview="table" hidden>{table(head, rows, "cashwatch")}</div>'
    confirmed = block(M["cash_accumulation"], "No F&amp;O stocks currently meet the confirmed setup or its two-session cooldown.")
    tracking = block(M["cash_tracking"], "No below-MA F&amp;O tracking candidates currently qualify or remain in cooldown.")
    return ('<h2>Accumulation Watch</h2><div class="subl">F&amp;O stocks rising on above-average delivery while open interest falls</div>'
            f'<p class="desc">A qualifying day closes higher and above the {" / ".join(str(n) for n in M["cash_mas"])}-day averages, with delivered shares above the prior 20-session average and total SSF OI falling. '
            f'Both lists require at least {metrics.CASH_MIN_DAYS} setup days. Setup Days counts qualifying sessions in the current episode; a pause remains visible for two trading sessions and resumes the same episode if the signal returns.</p>'
            '<div class="accbar"><span class="exswitch"><button type="button" class="ptchip accmode on" data-v="charts">CHARTS</button><button type="button" class="ptchip accmode" data-v="table">TABLE</button></span>'
            '<span class="mut"><i class="ackey"></i>signal day <i class="ackey avg"></i>50-day average. Bars are delivered shares</span></div>'
            '<h3 class="cashsub">Confirmed: above every average</h3>' + confirmed +
            '<h3 class="cashsub track">Tracking: same signal, below at least one average</h3>'
            '<p class="desc">These names have positive price, above-average delivery and declining SSF OI, but still sit below one or more required averages. In the table, the final three columns show each name\'s distance from its 50-, 100- and 200-day moving averages at the last signal.</p>' + tracking + cash_record_html(M))


def tab_rel(M, allowed=None):
    active = M["active_ma"]; blocks = []; allowed = set(allowed or M["syms"])
    cnt_top = pd.Series(0, index=M["syms"]); cnt_bot = pd.Series(0, index=M["syms"]); lists = {}
    for name, _ in metrics.HORIZONS:
        now = M["relT"][name].loc[list(allowed)].dropna(); prev = M["relPrev"][name].loc[list(allowed)].dropna()
        top, bot = now.nlargest(metrics.LIST_N), now.nsmallest(metrics.LIST_N)
        lists[name] = dict(top=top, bot=bot, new_top=set(top.index) - set(prev.nlargest(metrics.LIST_N).index), new_bot=set(bot.index) - set(prev.nsmallest(metrics.LIST_N).index))
        cnt_top.loc[top.index] += 1; cnt_bot.loc[bot.index] += 1
    for k, (name, h) in enumerate(metrics.HORIZONS):
        L = lists[name]; parts = []
        for side, title, col in (("top", "Outperformers", "g"), ("bot", "Underperformers", "r")):
            ser = L[side]; newset = L["new_" + side]; cnt = cnt_top if side == "top" else cnt_bot; rows = []
            for s, v in ser.items():
                cells = "".join(f'<td{heat(M["dist"][n][s].iloc[M["T"]], 25)}>{pc(M["dist"][n][s].iloc[M["T"]], 0)}</td>' if pd.notna(M["dist"][n][s].iloc[M["T"]]) else '<td class="mut">–</td>' for n in active)
                strong = ' class="strong ' + col + '"' if cnt[s] >= 3 else ""
                rows.append(f'<tr class="{"newrow" if s in newset else ""}"><td class="l tk {col}"><span{strong}>{stk(s, M)}</span></td><td class="{col}">{pc(v)}</td>{cells}</tr>')
            head = [("TICKER", "l"), ("REL %", "")] + [(str(n), "") for n in active]
            parts.append(f'<div class="card"><div class="ch"><span class="ct {col}">{title}</span><span class="mut">{name}</span></div>{table(head, rows, "rel")}</div>')
        blocks.append(f'<div class="hz" data-h="{k}"{"" if k == 0 else " hidden"}>{"".join(parts)}</div>')
    btns = "".join(f'<button class="seg{" on" if k == 0 else ""}" data-h="{k}">{name}</button>' for k, (name, _) in enumerate(metrics.HORIZONS))
    return (f'<h2>Relative performance</h2><div class="subl">TOP AND BOTTOM {metrics.LIST_N} OF {len(allowed)} VS NIFTY</div><div class="segs">{btns}</div>{"".join(blocks)}'
            f'<p class="desc">Rel % = return relative to the Nifty over the horizon ((1 + stock) ÷ (1 + Nifty) − 1); the numbered columns = % distance from that moving average (green above, red below, full depth at 25%). '
            f'A red bar = new on that list since the previous session; green / red bold ticker = on three or more of the five horizons.</p>')


def tab_results(M, allowed=None):
    rows = []
    events = M.get("results", [])
    allowed = set(allowed or M["syms"])
    for r in events:
        if r["symbol"] not in allowed: continue
        hits = [x for x in r["sessions"] if x["hit"]]
        signal = ('<span class="rsig">Pre-result activity</span>' if hits else '<span class="mut">—</span>')
        trail = []
        by_lag = {x["lag"]: x for x in r["sessions"]}
        for lag in (3, 2, 1):
            x = by_lag.get(lag)
            if not x:
                trail.append('<td class="mut">—</td>'); continue
            cls = ' class="rhit"' if x["hit"] else ''
            trail.append(f'<td{cls}><b>D−{lag}</b> {x["ratio"]:.2f}× / {pc(x["move"])} / {x["z"]:+.2f}σ</td>')
        when = f'{r["declared_at"]:%d %b %H:%M}' if pd.notna(r["declared_at"]) else f'{r["event_date"]:%d %b}'
        source = f'<a class="src" href="{esc(str(r["source_url"]))}" target="_blank" rel="noopener">NSE ↗</a>' if r.get("source_url") else ''
        rows.append(f'<tr><td class="l">{stk(r["symbol"], M)}</td><td>{when}</td><td>{r["status"]}</td><td>{signal}</td>{"".join(trail)}<td>{source}</td></tr>')
    head = [("STOCK", "l"), ("RESULT DATE", ""), ("STATUS", ""), ("SIGNAL", ""),
            ("D−3: DELIVERY / MOVE / σ", ""), ("D−2", ""), ("D−1", ""), ("FILING", "")]
    if not rows:
        empty = '<div class="card rempty">No result dates in the current F&amp;O window. The calendar will fill automatically as NSE filings arrive.</div>'
        return '<h2>Results calendar</h2>' + empty
    return (f'<h2>Results calendar</h2><div class="subl">PRE-RESULT DELIVERY AND PRICE ACTIVITY</div>'
            '<p class="desc">A signal requires delivered shares above the prior 20-session average and an absolute price move above 0.8σ on the same session. '
            'σ is the stock’s prior-60-session daily-return volatility. D−1 to D−3 are completed trading sessions before the declaration date; no future data is used.</p>'
            + table(head, rows, "results"))


def tab_at(M, allowed=None):
    out = []
    allowed = set(allowed or M["syms"])
    for n in M["active_ma"]:
        items = [x for x in M["at"][n] if x["sym"] in allowed]
        chips = "".join(f'<span class="chip {"u" if x["above"] else "d"}{" cr" if x["crossed"] else ""}{" nw" if x["new"] else ""}" title="{x["dist"]:+.2f}% from the {n}-day average = {x["k"]:.2f} σ (σ = {x["sigma"]:.2f}% daily)">'
                        f'{"▲" if x["above"] else "▼"} <a class="stk" data-s="{esc(x["sym"])}">{esc(x["sym"])}</a></span>' for x in items) or '<span class="mut">none</span>'
        out.append(f'<div class="atrow"><div class="atn"><div class="big">{n}</div><div class="mut">{len(items)} NAMES</div></div><div class="chips">{chips}</div></div>')
    for n, need in M["inactive_ma"]:
        out.append(f'<div class="atrow off"><div class="atn"><div class="big">{n}</div><div class="mut">OFF</div></div><div class="chips mut">Needs {n + 1} sessions of history; have {M["N"]}. Switches on in {need} sessions.</div></div>')
    return (f'<h2>Stocks at a moving average</h2><div class="subl">WITHIN 0.5σ, CLOSEST FIRST</div>'
            f'<p class="desc">▲ above · ▼ below · boxed = crossed today · underlined = new on the list. “Within 0.5σ” means the close is within half of the stock\'s own daily standard deviation ({metrics.SIGMA_WINDOW}-session) of the average, so a stock that moves 2% a day counts as at its average when it is within 1% of it. Hover a name for its exact distance.</p>'
            f'<div class="card">{"".join(out)}</div>')


def _line_points(values, width, height, left=44, top=18, right=18, bottom=30):
    vals = pd.Series(values, dtype=float); good = vals.dropna()
    if good.empty: return "", np.nan, np.nan
    lo, hi = float(good.min()), float(good.max())
    if hi == lo: hi = lo + 1
    xs = np.linspace(left, width - right, len(vals))
    ys = top + (hi - vals) / (hi - lo) * (height - top - bottom)
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys) if pd.notna(y))
    return points, lo, hi


def tab_turnover_tracker(X, title, subtitle, heading=True):
    heading_html = f'<h2>{esc(title)}</h2>' if heading else ''
    if not X.get("available"):
        return (f'{heading_html}<div class="subl">{esc(subtitle)}</div>'
                f'<div class="card rempty">{esc(X.get("commentary", ["Turnover data is not available yet."])[0])}</div>')
    price_label = X.get("price_label", "share price")
    source_label = X.get("source_label", "SOURCE")
    series = X["series"].dropna(subset=["roll5"]).reset_index(drop=True)
    end = pd.Timestamp(X["asof"])
    ranges = [("ytd", "YTD", end.replace(month=1, day=1)), ("6m", "6M", end - pd.DateOffset(months=6)),
              ("3m", "3M", end - pd.DateOffset(months=3)), ("1y", "1YR", end - pd.DateOffset(years=1)),
              ("2y", "2YR", end - pd.DateOffset(years=2))]

    def hero(start, key):
        # Match the bar-chart aspect ratio so all three panels remain balanced.
        # The SVG viewBox is redrawn at this size, so no chart is stretched.
        s = series[series.date >= start].reset_index(drop=True); W, H = 480, 236
        tp, tlo, thi = _line_points(s["roll5"], W, H, left=50, right=50, bottom=30)
        pp, plo, phi = _line_points(s["price"], W, H, left=50, right=50, bottom=30)
        x0, xb, base = 50, W - 50, H - 30
        area = f'{x0},{base} {tp} {xb},{base}'
        ticks = "".join(f'<text x="{x0 + (xb - x0) * i / 3:.0f}" y="{H-10}" text-anchor="middle">{s.date.iloc[round((len(s)-1)*i/3)]:%b %y}</text>' for i in range(4))
        grid = []
        for i in range(5):
            y = 18 + (base - 18) * i / 4
            turnover = thi - (thi - tlo) * i / 4
            price = np.nan if pd.isna(phi) else phi - (phi - plo) * i / 4
            grid.append(f'<line class="exgridline" x1="{x0}" x2="{xb}" y1="{y:.1f}" y2="{y:.1f}"/>'
                        f'<text class="exaxis" x="{x0-6}" y="{y+3:.1f}" text-anchor="end">{turnover:,.0f}</text>'
                        + ("" if pd.isna(price) else f'<text class="exaxis price" x="{xb+6}" y="{y+3:.1f}">{price:,.0f}</text>'))
        note = "" if s.price.notna().all() else f' It starts later than the turnover'
        return (f'<div class="exrange" data-xr="{key}"{("" if key == "ytd" else " hidden")}><div class="exnote">₹ crore on the left, {esc(price_label)} on the right.{note}</div><svg class="exsvg hero" viewBox="0 0 {W} {H}" role="img" aria-label="Premium turnover and {esc(price_label)}">'
                '<defs><linearGradient id="turnoverFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--blue)" stop-opacity=".34"/><stop offset="1" stop-color="var(--blue)" stop-opacity=".025"/></linearGradient></defs>'
                f'{"".join(grid)}<polygon points="{area}" class="exarea"/><polyline points="{tp}" class="exto"/><polyline points="{pp}" class="expx"/>'
                f'{ticks}</svg></div>')

    def bars(df, label, value, colour, current=False, month_axis=False, comparison=None, avg=None, w=480, h=236, note=None):
        l, top, bot = 50, 18, 30; every = max(1, -(-len(df) // 6))
        vals = pd.to_numeric(df[value], errors="coerce"); mx = max(float(vals.max()), 1)
        bw = (w - l - 12) / max(len(df), 1); out = []
        for j in range(5):
            val = mx * j / 4; y = h - bot - (h - top - bot) * j / 4
            out.append(f'<line class="exbargrid" x1="{l}" x2="{w-8}" y1="{y:.1f}" y2="{y:.1f}"/>'
                       f'<text x="{l-5}" y="{y+3:.1f}" text-anchor="end">{val:,.0f}</text>')
        for i, (_, r) in enumerate(df.iterrows()):
            bh = float(r[value]) / mx * (h - top - bot); x = l + i * bw + 2; y = h - bot - bh
            cls = colour + (" latest" if current and i == len(df)-1 else "")
            barw = max(2.5, bw * (.48 if month_axis else .62)); bx = x + (bw - barw) / 2
            tip = f'{r[label]} · ₹{r[value]:,.0f} cr'
            if month_axis and "count" in r:
                tip += f' average · {int(r["count"])} sessions'
            hover_y = max(top + 11, y - 6)
            out.append(f'<g class="exbaritem"><rect class="{cls}" x="{bx:.1f}" y="{y:.1f}" width="{barw:.1f}" height="{bh:.1f}" tabindex="0" aria-label="{esc(tip)}"><title>{esc(tip)}</title></rect>'
                       + (f'<text class="exbarhover" x="{bx + barw / 2:.1f}" y="{hover_y:.1f}" text-anchor="middle">₹{r[value]:,.0f}cr</text>' if month_axis else '')
                       + '</g>')
            if not month_axis and (len(df) - 1 - i) % every == 0: out.append(f'<text x="{min(x + bw / 2, w - 24):.1f}" y="{h-10}" text-anchor="middle">{r[label]}</text>')
        if month_axis:
            months = pd.to_datetime(df["date"]).dt.to_period("M")
            for month in months.drop_duplicates():
                idx = np.flatnonzero((months == month).to_numpy()); mid = l + (idx[0] + idx[-1] + 1) * bw / 2
                out.append(f'<text class="monthtag" x="{mid:.1f}" y="{h-10}" text-anchor="middle">{month.strftime("%b")}</text>')
        if avg is not None and pd.notna(avg):
            ya = h - bot - float(avg) / mx * (h - top - bot)
            out.append(f'<line x1="{l}" x2="{w-8}" y1="{ya:.1f}" y2="{ya:.1f}" style="stroke:var(--ac)" stroke-dasharray="4 3" stroke-width="1.2"/>')
        said = [] if comparison is None or pd.isna(comparison) else [f'Latest <b class="{"pup" if comparison >= 0 else "pdn"}">{pc(comparison, 0)}</b> {esc(note or X.get("comparison_annotation", "against the average so far this year"))}']
        if avg is not None and pd.notna(avg): said.append(f'dashed line: average ₹{avg:,.0f} cr')
        return f'<div class="exnote">{" · ".join(said) or "₹ crore a session"}</div><svg class="exsvg" viewBox="0 0 {w} {h}" role="img"><line x1="{l}" y1="{h-bot}" x2="{w-8}" y2="{h-bot}"/>' + "".join(out) + '</svg>'

    def duo(a, b): return f'<div class="exduo">{a}{b}</div>' if b else a

    def weekday_card():
        full = X["series"][["date", "premium_turnover_cr"]].dropna().copy(); full["date"] = pd.to_datetime(full["date"]); full["wd"] = full.date.dt.day_name()
        if len(full) < 10: return ""
        periods = [("ytd", "YTD", end.replace(month=1, day=1)), ("6m", "LAST 6 MONTHS", end - pd.DateOffset(months=6)), ("all", "ALL HISTORY", full.date.min())]
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]; default = X["weekday"] if X["weekday"] in days else "Wednesday"
        views = []
        for pk, _, start in periods:
            win = full[full.date >= start]
            avgs = win.groupby("wd")["premium_turnover_cr"].mean()
            for d in days:
                df = win[win.wd == d].copy()
                shown = (d == default and pk == "ytd")
                if len(df) < 2:
                    body = f'<div class="mut pnote">Fewer than two {d}s in this window.</div>'
                else:
                    df["label"] = df.date.dt.strftime("%d %b %y"); av = float(df.premium_turnover_cr.mean()); last_v = float(df.premium_turnover_cr.iloc[-1])
                    prior = df.premium_turnover_cr.iloc[:-1].mean(); chg = (last_v / prior - 1) * 100 if prior else np.nan
                    hi, lo = df.loc[df.premium_turnover_cr.idxmax()], df.loc[df.premium_turnover_cr.idxmin()]
                    strip = " · ".join((f"<b>{x[:3]} ₹{avgs[x]:,.0f}</b>" if x == d else f"{x[:3]} ₹{avgs[x]:,.0f}") for x in days if x in avgs.index)
                    body = (bars(df, "label", "premium_turnover_cr", "exbar", True, True, chg, avg=av, w=640, h=236, note=f"against earlier {d}s")
                            + f'<div class="msum">{len(df)} {d}s · average <b>₹{av:,.0f} cr</b> · median ₹{df.premium_turnover_cr.median():,.0f} cr · highest ₹{hi.premium_turnover_cr:,.0f} cr ({hi.date:%d %b %y}) · lowest ₹{lo.premium_turnover_cr:,.0f} cr ({lo.date:%d %b %y}) · '
                              f'last {df.date.iloc[-1]:%d %b %y} ₹{last_v:,.0f} cr ({chg:+.0f}% vs the earlier {d} average)</div>'
                            + f'<div class="msum">Average by weekday in this window: {strip}</div>')
                views.append(f'<div class="wdview" data-wd="{d}" data-wp="{pk}"{"" if shown else " hidden"}>{body}</div>')
        opts_d = "".join(f'<option{" selected" if d == default else ""}>{d}</option>' for d in days)
        opts_p = "".join(f'<option value="{k}">{lbl}</option>' for k, lbl, _ in periods)
        return (f'<div class="exwdwrap"><div class="card excard exwd"><div class="ch"><span class="ct">Any weekday</span><span class="exwdctl"><label>Day <select class="exsel wdsel">{opts_d}</select></label>'
                f'<label>Window <select class="exsel wdper">{opts_p}</select></label></span></div>{"".join(views)}</div></div>')

    comparison = X.get("comparison", X.get("same_weekday", pd.DataFrame())).copy()
    comparison["date"] = pd.to_datetime(comparison["date"])
    comparison["label"] = comparison.date.dt.strftime("%b %y" if not X.get("comparison_month_axis", True) else "%d %b %y")
    comparison_prior_avg = comparison.iloc[:-1]["premium_turnover_cr"].mean() if len(comparison) > 1 else np.nan
    comparison_change = ((comparison.iloc[-1]["premium_turnover_cr"] / comparison_prior_avg - 1) * 100
                         if len(comparison) and pd.notna(comparison_prior_avg) and comparison_prior_avg else np.nan)
    monthly = X["monthly"].copy(); monthly["label"] = pd.to_datetime(monthly.month + "-01").dt.strftime("%b %y")
    comments = "".join(f'<li>{esc(x)}</li>' for x in X["commentary"])
    range_buttons = "".join(f'<button class="exrbtn{(" on" if key == "ytd" else "")}" data-xr="{key}">{label}</button>' for key, label, _ in ranges)
    hero_ranges = "".join(hero(start, key) for key, _, start in ranges)
    status = X.get("update_status", "")
    status_html = f'<div class="exstatus">{esc(status)}</div>' if status else ''
    return (f'{heading_html}<div class="subl">{esc(subtitle)}</div>'
            f'<div class="exheadline"><div><span>LATEST</span><b>₹{X["latest"]:,.0f} cr</b></div><div><span>AS OF</span><b>{X["asof"]:%d %b %Y}</b></div><div><span>DAY</span><b>{esc(X["weekday"])}</b></div></div>'
            f'{status_html}'
            f'<div class="exlayout"><div class="card excard exmain"><div class="ch"><span class="ct">Premium turnover, 5-day average</span><span><i class="exkey to"></i>Premium <i class="exkey px"></i>Price</span></div>{hero_ranges}</div>'
            f'<div class="card excard"><div class="ch"><span class="ct">{esc(X.get("comparison_title", X["weekday"] + "s this year"))}</span><span class="mut">{len(comparison)} {esc(X.get("comparison_count_label", "SESSIONS"))}</span></div>{bars(comparison,"label","premium_turnover_cr","exbar",True,X.get("comparison_month_axis", True),comparison_change)}</div>'
            f'<div class="card excard"><div class="ch"><span class="ct">Daily average by month</span><span class="mut">current month so far</span></div>{bars(monthly,"label","mean","exbar month",True)}</div>'
            f'<div class="exranges exrangesbelow">{range_buttons}</div></div>'
            f'<div class="card excomment"><h3>Daily read</h3><ul>{comments}</ul><a href="{esc(X["source"])}" target="_blank" rel="noopener">{esc(source_label)} ↗</a></div>'
            f'{duo(weekday_card(), expiry_calendar(X))}'
            '<p class="desc">Premium turnover is the exchange-reported daily options premium value. The current month updates incrementally; if a new session is unavailable, the last verified observation remains visible with its exact date and refresh status.</p>')


def _share_card(df, col, title, sub, colour):
    """A small line chart of one rolling share (percent) over time, with the latest value marked."""
    w, h, l, r, t, b = 600, 200, 46, 52, 14, 28
    v = df[col].to_numpy(float); lo, hi = float(np.nanmin(v)), float(np.nanmax(v)); pad = (hi - lo) * .15 or 1; lo, hi = max(0, lo - pad), hi + pad
    xs = lambda i: l + (w - l - r) * i / max(1, len(v) - 1); ys = lambda x: t + (1 - (x - lo) / (hi - lo)) * (h - t - b)
    g = "".join(f'<line class="exbargrid" x1="{l}" x2="{w - r}" y1="{ys(lo + (hi - lo) * j / 3):.1f}" y2="{ys(lo + (hi - lo) * j / 3):.1f}"/><text x="{l - 5}" y="{ys(lo + (hi - lo) * j / 3) + 3:.1f}" text-anchor="end">{lo + (hi - lo) * j / 3:.1f}%</text>' for j in range(4))
    pts = " ".join(f"{xs(i):.1f},{ys(x):.1f}" for i, x in enumerate(v))
    g += f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="2"/><circle cx="{xs(len(v) - 1):.1f}" cy="{ys(v[-1]):.1f}" r="3.5" fill="{colour}"/><text x="{xs(len(v) - 1) + 7:.1f}" y="{ys(v[-1]) + 4:.1f}" fill="{colour}" font-size="11" font-weight="700">{v[-1]:.1f}%</text>'
    dates = pd.to_datetime(df["date"])
    for i in range(0, len(v) - len(v) // 8, max(1, len(v) // 5)): g += f'<text x="{xs(i):.1f}" y="{h - 10}" text-anchor="middle">{dates.iloc[i]:%b %y}</text>'
    g += f'<text x="{xs(len(v) - 1):.1f}" y="{h - 10}" text-anchor="end">{dates.iloc[-1]:%d %b}</text>'
    return (f'<div class="card excard"><div class="ch"><span class="ct">{title}</span><span class="mut">{sub}</span></div>'
            f'<svg class="exsvg" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">{g}</svg></div>')


def _nse_commodity(C, combined=None):
    """NSE commodity options: how the premium turnover has trended, what trades on expiry day and the session before it, and the month's cumulative turnover against earlier months."""
    if not C or not C.get("available"):
        return '<div class="card rempty">NSE commodity options data is not available yet.</div>'
    daily, months, events = C["daily"], C["monthly"], C["events"]; kc = {"E": "var(--am)", "E-1": "var(--blue)", "other": "var(--slate)"}
    last = daily.iloc[-1]; recent = months.iloc[-4:-1] if len(months) > 3 else months.iloc[:-1]
    share = ((recent["p_E"].sum() + recent["p_E-1"].sum()) / recent["premium"].sum() * 100) if len(recent) and recent["premium"].sum() else float("nan")
    head = (f'<div class="exheadline"><div><span>LATEST SESSION</span><b>₹{last["premium_cr"]:,.1f} cr</b></div><div><span>CONTRACTS</span><b>{last["contracts"]:,.0f}</b></div>'
            f'<div><span>AS OF</span><b>{C["asof"]:%d %b %Y}</b></div><div><span>ON EXPIRY + DAY BEFORE · LAST 3 FULL MONTHS</span><b>{"–" if pd.isna(share) else f"{share:.0f}%"}</b></div></div>')
    # daily bars, last 100 sessions
    d = daily.tail(100).reset_index(drop=True); w, h, l, top, bot = 1360, 300, 46, 14, 34; mx = max(float(d["premium_cr"].max()), 1); bw = (w - l - 10) / len(d)
    g = "".join(f'<line class="exbargrid" x1="{l}" x2="{w - 8}" y1="{h - bot - (h - top - bot) * j / 4:.1f}" y2="{h - bot - (h - top - bot) * j / 4:.1f}"/><text x="{l - 5}" y="{h - bot - (h - top - bot) * j / 4 + 3:.1f}" text-anchor="end">{mx * j / 4:,.0f}</text>' for j in range(5))
    for i, r in d.iterrows():
        bh = r["premium_cr"] / mx * (h - top - bot); tip = f'{r["date"]:%a %d %b} · ₹{r["premium_cr"]:,.1f} cr · {r["contracts"]:,.0f} contracts' + (" · expiry day" if r["kind"] == "E" else " · session before expiry" if r["kind"] == "E-1" else "")
        g += f'<rect x="{l + i * bw + 1:.1f}" y="{h - bot - bh:.1f}" width="{max(2, bw - 2):.1f}" height="{max(.5, bh):.1f}" fill="{kc[r["kind"]]}"><title>{esc(tip)}</title></rect>'
    for q in range(0, len(d), max(1, len(d) // 6)): g += f'<text x="{l + q * bw:.1f}" y="{h - 14}" text-anchor="middle">{d["date"].iloc[q]:%d %b}</text>'
    legend = '<span class="cokey"><i style="background:var(--am)"></i>EXPIRY DAY</span><span class="cokey"><i style="background:var(--blue)"></i>SESSION BEFORE EXPIRY</span><span class="cokey"><i style="background:var(--slate)"></i>OTHER SESSIONS</span>'
    daily_card = (f'<div class="card excard"><div class="ch"><span class="ct">Daily premium turnover, last {len(d)} sessions</span><span class="mut">₹ CRORE · ALL COMMODITY OPTIONS</span></div>'
                  f'<svg class="exsvg" viewBox="0 0 {w} {h}" role="img" aria-label="Daily commodity option premium turnover">{g}</svg><div class="colegend">{legend}</div></div>')
    # monthly stacked bars (this and the cumulative chart sit side by side, so they are drawn at half width)
    w, h = 600, 280
    m = months.tail(24).reset_index(drop=True); mx2 = max(float(m["premium"].max()), 1); bw2 = (w - l - 10) / len(m); g2 = ""
    for j in range(5):
        y = h - bot - (h - top - bot) * j / 4; g2 += f'<line class="exbargrid" x1="{l}" x2="{w - 8}" y1="{y:.1f}" y2="{y:.1f}"/><text x="{l - 5}" y="{y + 3:.1f}" text-anchor="end">{mx2 * j / 4:,.0f}</text>'
    for i, r in m.iterrows():
        y = h - bot; x = l + i * bw2 + bw2 * .15; ww = bw2 * .7
        for k, lab in (("p_other", "other sessions"), ("p_E-1", "session before expiry"), ("p_E", "expiry day")):
            bh = r[k] / mx2 * (h - top - bot); y -= bh
            g2 += f'<rect x="{x:.1f}" y="{y:.1f}" width="{ww:.1f}" height="{max(0, bh):.1f}" fill="{kc[{"p_other": "other", "p_E-1": "E-1", "p_E": "E"}[k]]}"><title>{r["month"]} · {lab} · ₹{r[k]:,.1f} cr</title></rect>'
        g2 += f'<text x="{x + ww / 2:.1f}" y="{max(top + 8, y - 4):.1f}" text-anchor="middle" class="monthtag">{"" if pd.isna(r["share_ee1"]) else f"{r['share_ee1']:.0f}%"}</text>' + (f'<text x="{x + ww / 2:.1f}" y="{h - 14}" text-anchor="middle">{pd.Timestamp(r["month"] + "-01"):%b %y}</text>' if i % 3 == (len(m) - 1) % 3 else "")
    monthly_card = (f'<div class="card excard"><div class="ch"><span class="ct">Monthly premium turnover, and where it came from</span><span class="mut">₹ CRORE · THE % IS THE SHARE ON EXPIRY DAY AND THE DAY BEFORE</span></div>'
                    f'<svg class="exsvg" viewBox="0 0 {w} {h}" role="img" aria-label="Monthly commodity option premium turnover split by expiry day, the day before and other days">{g2}</svg><div class="colegend">{legend}</div></div>')
    # cumulative by session number
    cum = C["cumulative"]; mxs = max((len(v) for v in cum.values()), default=1); mxv = max((max(v) for v in cum.values() if v), default=1); g3 = ""
    xs = lambda i: l + (w - l - 60) * i / max(1, mxs - 1); ys = lambda v: h - bot - (h - top - bot) * v / mxv
    for j in range(5):
        y = h - bot - (h - top - bot) * j / 4; g3 += f'<line class="exbargrid" x1="{l}" x2="{w - 8}" y1="{y:.1f}" y2="{y:.1f}"/><text x="{l - 5}" y="{y + 3:.1f}" text-anchor="end">{mxv * j / 4:,.0f}</text>'
    keys = list(cum); palette = ["var(--slate)", "var(--slate2)", "var(--vio)", "var(--blue)", "var(--teal)", "var(--lime)", "var(--pink)"]
    for n, k in enumerate(keys):
        v = cum[k]; cur = n == len(keys) - 1; col = "var(--am)" if cur else palette[n % len(palette)]
        pts = " ".join(f"{xs(i):.1f},{ys(x):.1f}" for i, x in enumerate(v))
        g3 += f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{2.6 if cur else 1.3}" opacity="{1 if cur else .75}"><title>{k}</title></polyline>'
        g3 += f'<text x="{xs(len(v) - 1) + 4:.1f}" y="{ys(v[-1]) + 3:.1f}" fill="{col}" font-size="9">{pd.Timestamp(k + "-01"):%b}</text>'
    g3 += "".join(f'<text x="{xs(i):.1f}" y="{h - 14}" text-anchor="middle">{i + 1}</text>' for i in range(0, mxs, max(1, mxs // 8))) + f'<text x="{w - 12}" y="{h - 2}" text-anchor="end">Session of the month</text>'
    cum_card = (f'<div class="card excard"><div class="ch"><span class="ct">Cumulative premium turnover within the month</span><span class="mut">₹ CRORE · THE CURRENT MONTH IS THE THICK AMBER LINE</span></div>'
                f'<svg class="exsvg" viewBox="0 0 {w} {h}" role="img" aria-label="Cumulative commodity option premium turnover by session of the month, for recent months">{g3}</svg></div>')
    rows = "".join(f'<tr><td class="l">{r.expiry:%d %b %Y}</td><td class="l">{esc(r.underlying)}</td><td>{r.con_p:,.0f}</td><td>{r.prem_p:,.1f}</td><td>{r.con_e:,.0f}</td><td>{r.prem_e:,.1f}</td></tr>' for r in events.tail(16).iloc[::-1].itertuples())
    ev = (table([("EXPIRY", "l"), ("COMMODITY", "l"), ("CONTRACTS · SESSION BEFORE", ""), ("PREMIUM ₹ CR · SESSION BEFORE", ""), ("CONTRACTS · EXPIRY DAY", ""), ("PREMIUM ₹ CR · EXPIRY DAY", "")], rows) if rows else "")
    by = C["by_underlying"]; lastm = sorted(by["month"].unique())[-3:]; pv = by[by["month"].isin(lastm)].pivot_table(index="underlying", columns="month", values="premium_cr", aggfunc="sum", fill_value=0)
    pv = pv[pv.sum(axis=1) > 0].sort_values(list(pv.columns)[-1], ascending=False).head(8)
    ub = table([("COMMODITY", "l")] + [(f"{pd.Timestamp(str(c) + '-01'):%b %y} ₹ CR", "") for c in pv.columns], [f'<tr><td class="l">{esc(u)}</td>' + "".join(f"<td>{v:,.1f}</td>" for v in r) + "</tr>" for u, r in pv.iterrows()]) if len(pv) else ""
    share_cards = ""
    if combined is not None and len(combined):
        last = combined.iloc[-1]
        share_cards = _share_card(combined, "share_commodity", "NSE COMMODITY OPTIONS · SHARE OF NSE + MCX", f"ROLLING 3 MONTHS · MCX DATA THROUGH {last['date']:%d %b %Y}", "var(--am)")
        C["commentary"] = list(C["commentary"]) + [f"Against MCX, NSE commodity options were {last['share_commodity']:.1f}% of NSE plus MCX option premium over the three months to {last['date']:%d %b} ({combined['share_commodity'].iloc[0]:.1f}% three months after MCX's history begins)."]
    comments = "".join(f"<li>{esc(x)}</li>" for x in C["commentary"])
    return (head + f'<div class="excomment"><h3>Commodity options</h3><ul>{comments}</ul></div>' + daily_card + f'<div class="cogrid">{monthly_card}{cum_card}{share_cards}</div>'
            + '<h3 class="fuh">Each expiry: the session before and the day itself</h3>' + ev + '<h3 class="fuh">Premium turnover by commodity, last three months</h3>' + ub
            + '<p class="desc">Premium turnover is NSE\'s transfer value less strike notional, from the exchange\'s commodity bhavcopy. Each commodity\'s expiry dates are read from the option series it lists; a session is "expiry day" when any commodity\'s options expire that day and "the day before" when one expires on the next session. Contract multipliers (100 barrels for crude oil, 1,250 mmBtu for natural gas, and so on) are not in the file and are inferred from each day\'s own rows.</p>')


def tab_nse(M):
    N = M.get("nse_tracker") or {}
    if not N.get("available"):
        return f'<div class="subl">NSE options premium turnover</div><div class="card rempty">{esc(N.get("status", "NSE options data is not available yet."))}</div>'
    a = tab_turnover_tracker(N["all"], "NSE", "Equity and commodity options premium turnover, ₹ crore", heading=False)
    e = tab_turnover_tracker(N["equity"], "NSE equity", "Index and single-stock options premium turnover, ₹ crore", heading=False)
    m = N["equity_monthly"].tail(18)
    split = table([("MONTH", "l"), ("INDEX OPTIONS ₹ CR / DAY", ""), ("STOCK OPTIONS ₹ CR / DAY", ""), ("INDEX SHARE", ""), ("INDEX CONTRACTS / DAY", ""), ("STOCK CONTRACTS / DAY", "")],
                  [f'<tr><td class="l">{pd.Timestamp(r.month + "-01"):%b %Y}</td><td>{r.idx:,.0f}</td><td>{r.stk:,.0f}</td><td>{r.idx_share:.0f}%</td><td>{r.idx_c / 1e5:,.1f} L</td><td>{r.stk_c / 1e5:,.1f} L</td></tr>' for r in m.iloc[::-1].itertuples()])
    equity = e + '<h3 class="fuh">Index and single-stock options by month, daily average</h3>' + split
    return ('<div class="nsegroup">' + _subtabs([("all", "ALL NSE OPTIONS"), ("equity", "EQUITY OPTIONS"), ("commodity", "COMMODITY OPTIONS")])
            + f'<div class="subview" data-sub="all">{a}<p class="desc">Equity options (index and single-stock) plus commodity options, on the sessions the equity market traded. Commodity options that trade on an equity holiday are left out here and shown under Commodity Options. Currency options are not included. {esc(N["status"])}.</p></div>'
            + f'<div class="subview" data-sub="equity" hidden>{equity}</div><div class="subview" data-sub="commodity" hidden>{_nse_commodity(N["commodity"], N.get("share"))}</div></div>')


def tab_exchange(M):
    bse = tab_turnover_tracker(M.get("exchange_tracker", {}), "BSE", "BSE options premium turnover, ₹ crore", heading=False)
    mcx = tab_turnover_tracker(M.get("mcx_tracker", {}), "MCX", "MCX options premium turnover, ₹ crore", heading=False)
    return ('<h2>Exchange Tracker</h2><div class="subl">Options premium traded each day on BSE, MCX and NSE</div>'
            '<div class="exswitch"><button class="exswitchbtn on" data-exchange="bse">BSE</button><button class="exswitchbtn" data-exchange="mcx">MCX</button><button class="exswitchbtn" data-exchange="nse">NSE</button></div>'
            f'<div class="exchangegroup" data-exchange-group="bse">{bse}</div><div class="exchangegroup" data-exchange-group="mcx" hidden>{mcx}</div>'
            f'<div class="exchangegroup" data-exchange-group="nse" hidden>{tab_nse(M)}</div>')


def _short_names(names):
    """'Gold', 'Gold Mini' -> 'Gold + Mini', so a day with several contracts stays readable in a small cell."""
    out = []
    for n in sorted(names):
        base = next((i for i, x in enumerate(out) if n.startswith(x[0] + " ")), None)
        if base is None: out.append([n, []])
        else: out[base][1].append(n[len(out[base][0]) + 1:])
    return [" + ".join([a] + b) for a, b in out]


def _commodity_kind(name):
    return "bullion" if name.startswith(("Gold", "Silver")) else "energy" if name.startswith(("Crude", "Natural")) else "metal"


def expiry_calendar(X):
    """The next MCX option expiries on a small calendar of trading weekdays, one row a week."""
    ev = {pd.Timestamp(d).normalize(): names for d, names in X.get("expiries") or []}
    if not ev: return ""
    ref = pd.Timestamp(X["calendar_from"]).normalize(); start = ref - pd.Timedelta(days=ref.dayofweek); last = max(ev); cols = 7 if any(d.dayofweek > 4 for d in ev) else 5; rows = ""; day = start
    while day <= last:
        for k in range(cols):
            d = day + pd.Timedelta(days=k); names = _short_names(ev.get(d, [])); cls = ("past " if d < ref else "") + ("now " if d == ref else "") + ("has" if names else "")
            label = f"{d:%-d %b}" if d == start or d.day == 1 or (k == 0 and d.day <= 7) else f"{d.day}"
            rows += (f'<div class="xcd {cls}"{f" title={chr(34)}{d:%a %d %b}: {esc(chr(44).join(ev[d]))}{chr(34)}" if names else ""}><span>{label}{" · today" if d == ref else ""}</span>' + "".join(f'<b class="{_commodity_kind(n)}">{esc(n)}</b>' for n in names) + '</div>')
        day += pd.Timedelta(days=7)
    head = "".join(f"<i>{n}</i>" for n in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[:cols])
    return (f'<div class="card excard xcal"><div class="ch"><span class="ct">Option expiries</span><span class="xkey"><b class="bullion">Bullion</b><b class="energy">Energy</b><b class="metal">Base metals</b></span></div>'
            f'<div class="xcg" style="grid-template-columns:repeat({cols},minmax(0,1fr))">{head}{rows}</div></div>')


def tab_mcx(M):
    return tab_turnover_tracker(M.get("mcx_tracker", {}), "MCX Exchange Tracker", "MCX options premium turnover, ₹ crore")


def guidance_library(analysis, source_url):
    rows = []
    for change in validated_changes(analysis, source_url):
        e = change["evidence"]
        pair = (f'{esc(change["old_guidance"])} → {esc(change["new_guidance"])}'
                if change["old_guidance"] and change["new_guidance"] else esc(change["magnitude"]))
        rows.append(f'<details class="guidancechange {esc(change["direction"])}"><summary>{esc(change["direction"].upper())} · {esc(change["topic"])} · {pair}</summary>'
                    f'<p>{esc(change["explicit_statement"])}</p><blockquote>{esc(e["quote"])}</blockquote>'
                    f'<p>{esc(e["speaker"])} · {esc(e["role"])} · {esc(e["location"])} · {esc(e["call_period"])}</p>'
                    f'<a href="{esc(e["source_url"])}" target="_blank" rel="noopener">Exchange transcript · {esc(e["filing_date"])} ↗</a></details>')
    return '<section><h4>MATERIAL GUIDANCE CHANGES</h4>' + ''.join(rows) + '</section>' if rows else ''


def _tab_call_library_legacy(M):
    calls = M.get("calls", {})
    labels = {"revenue_growth": "Revenue growth", "volume_growth": "Volume growth", "order_inflow": "Order inflow",
              "demand_outlook": "Demand outlook", "margin_outlook": "Margin outlook", "ebitda_margin": "EBITDA margin",
              "credit_growth": "Credit growth", "credit_deposit_ratio": "Credit–deposit ratio", "disbursements": "Disbursements",
              "nim_outlook": "NIM outlook", "asset_quality": "Asset quality", "credit_cost_outlook": "Credit-cost outlook"}
    available = [(s, c) for s, c in calls.items() if c.get("analysis")]
    missing = [(s, c) for s, c in calls.items() if c.get("transcript_status") == "missing"]
    available.sort(key=lambda x: x[1].get("filed_at", ""), reverse=True)
    missing.sort(key=lambda x: x[1].get("filed_at", ""), reverse=True)
    cards = []
    for symbol, call in available:
        analysis = call["analysis"]
        expanded_focus = analysis.get("analyst_focus_scope") in {"all_material_themes", "top_themes_by_question_count"}
        outlook = analysis.get("next_quarter_outlook", []) if expanded_focus else analysis.get("next_quarter_outlook", [])[:6]
        focus = analysis.get("analyst_focus", []) if expanded_focus else analysis.get("analyst_focus", [])[:3]
        cg = analysis.get("congratulations", {}); filed = pd.to_datetime(call.get("filed_at"), errors="coerce")
        forward_only = str(analysis.get("analysis_profile", "")).startswith("forward_")
        forward_actuals = analysis.get("analysis_profile") == "forward_plus_actuals_v1"
        filed_text = "–" if pd.isna(filed) else f"{filed:%d %b %Y}"
        sector = analysis.get("manufacturer") if analysis.get("company_type") == "manufacturer" else analysis.get("bank_lender") if analysis.get("company_type") == "bank_lender" else None
        takeaways = []
        if sector:
            priority = (["revenue_growth", "order_inflow", "demand_outlook", "margin_outlook", "ebitda_margin", "volume_growth"]
                        if analysis.get("company_type") == "manufacturer" else
                        ["credit_growth", "nim_outlook", "asset_quality", "credit_cost_outlook", "disbursements", "credit_deposit_ratio"])
            takeaways.extend((labels.get(k, k.replace("_", " ").title()), sector.get(k)) for k in priority if sector.get(k))
        else:
            takeaways.extend((x["metric"], x["value"]) for x in analysis.get("key_actuals", []))
        risks = analysis.get("key_risks", [])
        takeaway_rows = takeaways[:3] + ([('Risk / watchpoint', risks[0])] if risks else [])
        outlook_html = "".join(f'<li><b>{esc(x.get("topic", ""))}</b>{esc(x.get("summary", ""))}</li>' for x in outlook) or '<li class="mut">No explicit outlook stored.</li>'
        focus_html = "".join(f'<li><b>{esc(x.get("topic", ""))}</b>{esc(x.get("why_it_mattered", ""))}<span>{str(x["question_count"]) + "Q" if x.get("question_count") is not None else "not disclosed"}</span></li>' for x in focus) or '<li class="mut">No analyst themes stored.</li>'
        takeaway_html = "".join(f'<li><b>{esc(k)}</b>{esc(str(v))}</li>' for k, v in takeaway_rows) or '<li class="mut">No additional takeaways stored.</li>'
        score_html = ('' if forward_only else
                      f'<div class="callscore"><strong>{"not disclosed" if cg.get("index_pct") is None else format(float(cg["index_pct"]), ".0f") + "%"}</strong><span>CONGRATULATIONS<br>{cg.get("count") if cg.get("count") is not None else "not disclosed"}/{cg.get("analyst_turns") if cg.get("analyst_turns") is not None else "not disclosed"} TURNS</span></div>')
        final_section = (f'<section class="takeaways"><h4>{"QUICK ACTUALS &amp; FORWARD WATCHPOINTS" if forward_actuals else "FORWARD RISKS &amp; WATCHPOINTS"}</h4><ul>{takeaway_html if forward_actuals else ""}{"".join(f"<li>{esc(x)}</li>" for x in risks) or "<li class=\"mut\">No forward risk disclosed.</li>"}</ul></section>'
                         if forward_only else f'<section class="takeaways"><h4>IMPORTANT TAKEAWAYS</h4><ul>{takeaway_html}</ul></section>')
        cards.append(f'<article class="callcard"><div class="callcardhead"><div><h3>{stk(symbol, M)}</h3><div>{esc(analysis.get("call_period", "Latest call"))} · transcript {filed_text}</div></div>'
                     f'{score_html}</div>'
                     f'<div class="callcols"><section><h4>NEXT QUARTER OUTLOOK</h4><ol>{outlook_html}</ol></section><section><h4>TOP ANALYST CONCERNS</h4><ol class="concerns">{focus_html}</ol></section></div>'
                     f'{final_section}{guidance_library(analysis, call.get("source_url"))}<a class="callsource" href="{esc(call.get("source_url", "#"))}" target="_blank" rel="noopener">OPEN SOURCE ↗</a></article>')
    for symbol, call in missing:
        filed = pd.to_datetime(call.get("filed_at"), errors="coerce")
        filed_text = "–" if pd.isna(filed) else f"{filed:%d %b %Y}"
        cards.append(f'<article class="callcard"><div class="callcardhead"><div><h3>{stk(symbol, M)}</h3><div>exchange filing {filed_text}</div></div></div>'
                     f'<div class="callnone"><b>TRANSCRIPT MISSING</b><br>{esc(call.get("status_detail", "The exchange attachment did not contain an extractable transcript."))}</div>'
                     f'<a class="callsource" href="{esc(call.get("source_url", "#"))}" target="_blank" rel="noopener">OPEN EXCHANGE FILING ↗</a></article>')
    ranked = sorted(available + missing, key=lambda x: x[1].get("filed_at", ""), reverse=True)
    latest = ranked[0][1] if ranked else None
    latest_label = "–" if latest is None else f'{esc(latest.get("symbol", ""))} · {esc(latest.get("analysis", {}).get("call_period", ""))}'
    return (f'<h2>Conference Call Library</h2><div class="subl">{len(available)} STATIC TRANSCRIPT SUMMARIES · {len(missing)} MISSING TRANSCRIPT</div>'
            f'<div class="calllibmeta"><span>LATEST COVERED CALL</span><b>{latest_label}</b></div>'
            '<p class="desc">A compact index of the transcript research already stored in The Daily Tape. Outlook, analyst concerns and takeaways below are pulled directly from the existing summaries; no additional analysis is performed on this page.</p>'
            f'<div class="calllibrary">{"".join(cards)}</div>' if cards else '<div class="card rempty">No conference-call summaries are available yet.</div>')


def _compact_text(value, words=16):
    text = " ".join(str(value or "").split())
    clauses = [x.strip() for x in re.split(r"(?<=[.;])\s+", text) if x.strip()]
    chosen = next((x for x in clauses if re.search(r"\d|%|bps|crore|guidance|target", x, re.I)), clauses[0] if clauses else "")
    parts = chosen.split()
    return " ".join(parts[:words]) + ("…" if len(parts) > words else "")


def _call_chart(M, symbol):
    prices = M.get("C")
    if prices is None or symbol not in prices:
        return '<div class="callchartempty">Price history unavailable</div>'
    end = M.get("T", len(prices) - 1)
    close = prices[symbol].iloc[max(0, end - 251):end + 1]
    lines = [("price", close)] + [(f"ma{n}", close.rolling(n, min_periods=n).mean()) for n in (50, 100, 200)]
    valid = pd.concat([x for _, x in lines]).dropna()
    if valid.empty: return '<div class="callchartempty">Price history unavailable</div>'
    lo, hi = float(valid.min()), float(valid.max()); pad = (hi - lo) * .06 or max(abs(hi) * .02, 1); lo -= pad; hi += pad
    def path(values):
        xs = np.linspace(6, 394, len(values)); out, pen = [], False
        for x, value in zip(xs, values):
            if pd.isna(value): pen = False; continue
            y = 7 + (1 - (float(value) - lo) / (hi - lo)) * 118
            out.append(("L" if pen else "M") + f"{x:.1f},{y:.1f}"); pen = True
        return " ".join(out)
    paths = "".join(f'<path class="callchartline {name}" d="{path(values)}"/>' for name, values in lines)
    return f'<svg class="callchart" viewBox="0 0 400 136" role="img" aria-label="One-year price and moving averages for {esc(symbol)}">{paths}</svg><div class="callchartlegend"><i></i>PRICE <i class="m50"></i>50D <i class="m100"></i>100D <i class="m200"></i>200D</div>'


def _call_row(M, symbol, call, changes=None):
    analysis = call["analysis"]; filed = pd.to_datetime(call.get("filed_at"), errors="coerce")
    filed_text = "–" if pd.isna(filed) else f"{filed:%d %b %Y}"
    focus = analysis.get("analyst_focus", [])[:3]
    if changes is None:
        middle_title = "NEXT QUARTER OUTLOOK"
        middle = "".join(f'<li><b>{esc(x.get("topic", ""))}</b><span>{esc(_compact_text(x.get("summary")))}</span></li>' for x in analysis.get("next_quarter_outlook", [])[:3])
    else:
        middle_title = "GUIDANCE CHANGE"
        middle = "".join(f'<li class="shift {esc(x["direction"])}"><b>{esc(x["direction"].upper())} · {esc(x["topic"])}</b><span>{esc((str(x["old_guidance"]) + " → " + str(x["new_guidance"])) if x["old_guidance"] else x["magnitude"])}</span></li>' for x in changes[:3])
    middle = middle or '<li class="mut">No explicit statement stored.</li>'
    questions = "".join(f'<li><b>{esc(x.get("topic", ""))}</b><span>{str(x["question_count"]) + " questions" if x.get("question_count") is not None else "Analyst focus"}</span></li>' for x in focus) or '<li class="mut">No analyst themes stored.</li>'
    return (f'<article class="callrow"><div class="callrowhead"><div><h3>{stk(symbol, M)}</h3><span>{esc(analysis.get("call_period", "Latest call"))} · {filed_text}</span></div>'
            f'<a href="{esc(call.get("source_url", "#"))}" target="_blank" rel="noopener">SOURCE ↗</a></div><div class="callrowgrid">'
            f'<section class="callchartbox">{_call_chart(M, symbol)}</section><section><h4>{middle_title}</h4><ul>{middle}</ul></section>'
            f'<section><h4>ANALYST QUESTIONS</h4><ul>{questions}</ul></section></div></article>')


def tab_call_library(M):
    available = sorted(((s, c) for s, c in M.get("calls", {}).items() if c.get("analysis")), key=lambda x: x[1].get("filed_at", ""), reverse=True)
    rows = [_call_row(M, symbol, call) for symbol, call in available]
    latest = available[0] if available else None
    latest_label = "–" if latest is None else f'{esc(latest[0])} · {esc(latest[1]["analysis"].get("call_period", ""))}'
    return (f'<h2>Conference Call Library</h2><div class="subl">{len(available)} CONCISE TRANSCRIPT SUMMARIES</div>'
            f'<div class="calllibmeta"><span>LATEST COVERED CALL</span><b>{latest_label}</b></div>'
            '<p class="desc">One stock per row: one-year price and moving averages, three concise next-quarter points, and the three leading analyst-question themes.</p>'
            f'<div class="calllibrary">{"".join(rows)}</div>' if rows else '<div class="card rempty">No conference-call summaries are available yet.</div>')


# ------------------------------------------------------------------ assemble
def fl_detail(r, kind, unit):
    lvl = f'{r["bottom"]:,.0f} to {r["top"]:,.0f}' if kind == "rectangle" else f'{r["level"]:,.0f}'
    return (f'{r["status"]} · {"range" if kind == "rectangle" else "resistance" if kind == "ascending" else "support"} {lvl} · {r["touches_flat"]} touches on the flat side, {r["touches_line"]} on the other · '
            f'{r["height_pct"]:.0f}% tall · {r["days"]} {unit} · target {r["target"]:,.0f} ({(r["target"] / r["close"] - 1) * 100:+.0f}%)')


TAB_ICONS = dict(today="M4 11 12 4l8 7v9h-5v-6H9v6H4z", stocks="M4 20V10M10 20V4M16 20v-8M21 20H3", high52="M4 17l6-6 4 4 7-8M15 7h6v6", patterns="M3 18 9 8l5 6 7-10M3 21h18", cash="M12 4v10M8 10l4 4 4-4M4 20h16", exchange="M4 8h14l-3-3M20 16H6l3 3",
                 alt="M12 3v2M12 19v2M3 12h2M19 12h2M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z", catalysts="M5 6h14v14H5zM5 10h14M9 3v4M15 3v4", more="M5 12h.01M12 12h.01M19 12h.01")


def tab_icon(k):
    """The icon over a tab's name in the bottom bar on phones; hidden on wider screens."""
    return f'<svg class="tico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{3 if k == "more" else 1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{TAB_ICONS.get(k, TAB_ICONS["patterns"])}"/></svg>'


def tuck(html):
    """Fold each long explanation behind a small i beside its heading. Short lines, and anything that is not an explanation, stay as they are."""
    long = lambda t: len(re.sub(r"<[^>]+>", "", t)) >= 110
    fold = lambda head, text, cls="": f'<details class="why{cls}"><summary>{head}<i aria-hidden="true">i</i></summary><p class="desc">{text}</p></details>'
    P = r'<p class="desc">((?:(?!</p>).)*)</p>'
    html = re.sub(r'(<div class="subl">(?:(?!</div>).)*</div>|<h3 class="cashsub[^"]*">(?:(?!</h3>).)*</h3>)\s*' + P, lambda m: fold(m[1].replace("<div", "<span").replace("</div>", "</span>"), m[2]) if long(m[2]) else m[0], html, flags=re.S)
    html = re.sub(r'(<details class="why">(?:(?!</details>).)*</details>)|' + P, lambda m: m[1] or (fold("<span>About this</span>", m[2]) if long(m[2]) else m[0]), html, flags=re.S)
    html = re.sub(r'<div class="expnote"><b>Read with care\.</b>((?:(?!</div>).)*)</div>', lambda m: fold("<span>Read with care</span>", m[1].strip(), " care"), html, flags=re.S)
    D = r'<details class="why[^"]*">(?:(?!</details>).)*</details>'
    return re.sub(D + r'(?:\s*' + D + ')+', lambda m: f'<div class="whys">{m[0]}</div>', html, flags=re.S)


def lazy_panel(k, html):
    """A panel's HTML held as inert text (not parsed into the DOM) until its tab is first opened. `</script` and `<!--` would end or confuse a script element, so they are escaped here and
    the page undoes it when it fills the panel in."""
    return f'<script type="text/plain" id="lazy-{k}">{html.replace("</script", "<\\/script").replace("<!--", "<\\!--")}</script>'


def screen_flags(M):
    """{symbol: {"fl": [...], "pt": [...]}}: every screen and pattern that flags the stock today, for the stock page.
    fl items: g group, l label, t tone (up/down/near/mut), d detail, tab and sub (where to jump), tf (pattern timeframe). pt items are pattern geometry in daily-session coordinates."""
    out = {}
    add = lambda sym, **kw: out.setdefault(sym, {"fl": [], "pt": []})["fl"].append(kw)
    tone = {"BREAKOUT": "up", "BREAKDOWN": "down", "SETUP": "near", "AT TOP": "near", "AT BOTTOM": "near", "FORMING": "mut", "IN RANGE": "mut"}
    P = M.get("patterns") or {}
    for tf in ("daily", "weekly"):
        X = P.get(tf)
        if not X: continue
        for kind, title, _ in patterns_mod.KINDS:
            for r in X["found"][kind]:
                add(r["sym"], g="pattern", l=f'{title} · {tf.upper()}', t=tone.get(r["status"], "mut"), st=r["status"] + (" · HIGH DELIVERY" if r.get("confirmed") else ""), tab="patterns", sub=kind, tf=tf, d=fl_detail(r, kind, X["cfg"].unit), ev=r.get("event"))
                g = r["daily"]
                out[r["sym"]]["pt"].append(dict(tf=tf[0], k=kind, st=r["status"], lines=g["lines"], th=g["touches"], tg=g["target"], br=g["brk"], d=fl_detail(r, kind, X["cfg"].unit),
                                                 cf=bool(r.get("confirmed")), bx=None if pd.isna(r.get("brk_ratio", np.nan)) else round(float(r["brk_ratio"]), 1)))
    for r in [x for side in ("up", "down") for x in (M.get("technicals") or {}).get(side, [])]:
        up = r["side"] == "up"
        add(r["sym"], g="tech", l=f'SHORTLIST · {"BULLISH" if up else "BEARISH"}', t="up" if up else "down", tab="patterns", sub="shortlist", d=f'{SL_LABEL[(r["side"], r["kind"])]}, strength {r["score"]} of 100', ev="NEW" if r["ago"] == 0 else None)
    for c in (M.get("sector_clusters") or []):
        for m in c["members"]:
            others = ", ".join(x["sym"] for x in c["members"] if x["sym"] != m["sym"])
            add(m["sym"], g="sector", l=f'SECTOR CLUSTER · {c["group"].upper()}: {len(c["members"])} NEAR OR THROUGH A BREAKOUT', t="up" if m["state"] == "BROKE OUT" else "near", tab="patterns", sub="bases",
                d=f'with {others}. Delivery across the group: {c["tone"].lower()}' + ("" if c["avg5"] is None else f' ({c["avg5"]:.1f}× its average over five sessions)'), ev=None)
    sh = M.get("shorts")
    for key, v in ((sh or {}).get("screens") or {}).items():
        for r in v["rows"].itertuples():
            add(r.sym, g="short", l=f'SHORT IDEAS · {v["title"]}', t="down", tab="patterns", sub="shorts", sub2=key, d=(f'broke the 200-day average {int(r.days)} sessions ago on {r.brk_ratio:.1f}× delivery, fell {abs(r.depth):.0f}% under it, now {r.dist:+.1f}% from it' if key == "retest" else f'flagged {int(r.days)} session{"s" if r.days != 1 else ""}'), ev="NEW" if getattr(r, "new", False) else None)
    for df, lab, tn in ((M.get("cash_accumulation"), "CONFIRMED", "up"), (M.get("cash_tracking"), "TRACKING", "near")):
        for r in (df.itertuples() if df is not None and len(df) else []):
            add(r.sym, g="cash", l=f"ACCUMULATION · {lab}", t=tn, tab="cash", sub="", d=f"{int(r.days)} setup days · delivery {r.ratio:.2f}× its 20-day average", ev="NEW" if getattr(r, "new", False) else None)
    for r in (M["breakout_bases"].itertuples() if len(M.get("breakout_bases", [])) else []):
        add(r.sym, g="base", l=f"BREAKOUT BASE · {str(r.stage).upper()}", t="up" if str(r.stage) == "fresh" else "near", tab="patterns", sub="bases", d="")
    for r in (M["high52"].itertuples() if len(M.get("high52", [])) else []):
        add(r.sym, g="high", l="52-WEEK HIGH", t="up", tab="high52", sub="", d=f"{r.close_from_high:+.1f}% from the high" if pd.notna(r.close_from_high) else "")
    return out


def oi_series(ser):
    """Open interest per session, or an empty list for a stock that has none (most of them): the page treats a missing entry as no data."""
    vals = [None if pd.isna(x) else int(x) for x in ser]
    return vals if any(v is not None for v in vals) else []


def stocks_json(M):
    dates = [f"{d:%Y-%m-%d}" for d in M["dates"]]; out = {}; T = M["T"]
    ev = M["events"]; di = {d: i for i, d in enumerate(M["dates"])}
    upcoming = {}
    for r in M.get("results", []):
        if r["event_date"].normalize() < M["dates"][-1].normalize(): continue
        old = upcoming.get(r["symbol"])
        if old is None or r["event_date"] < old["event_date"]: upcoming[r["symbol"]] = r
    nz = lambda x, f=float: None if x is None or pd.isna(x) else f(x)
    def ohl(series, close):
        """Open, high or low as whole paise away from the close (the page adds the close back): about half the bytes of three more price series."""
        return [None if pd.isna(a) or pd.isna(c) else int(round((round(float(a), 2) - round(float(c), 2)) * 100)) for a, c in zip(series, close)]
    for s in M["syms"]:
        at = []
        for ma in M["active_ma"]:
            hit = next((x for x in M["at"][ma] if x["sym"] == s), None)
            if hit:
                at.append(dict(ma=ma, above=bool(hit["above"]), crossed=bool(hit["crossed"]),
                               new=bool(hit["new"]), dist=round(float(hit["dist"]), 2),
                               sigma=round(float(hit["sigma"]), 2)))
        rel = [[nz(M["relT"][name][s], lambda v: round(float(v), 2)), nz(M["relrank"][name][s], int)] for name, _ in metrics.HORIZONS]
        sm = dict(px=nz(M["ret1"][s].iloc[T] * 100, lambda v: round(float(v), 2)), ratio=nz(M["RAT"][s].iloc[T], lambda v: round(float(v), 2)),
                  dp=nz(M["dq_raw"][s].iloc[T] / M["tq_raw"][s].iloc[T] * 100, lambda v: round(float(v), 1)), bse=nz(M["bse_share"][s].iloc[T], lambda v: round(float(v), 0)),
                  oi=nz(M["oi"][s].iloc[T], int), doi=nz(M["doi"][s].iloc[T], int), dq=nz(M["DQ"][s].iloc[T], int), rel=rel)
        result = upcoming.get(s)
        call = M.get("calls", {}).get(s)
        if call and call.get("analysis"):
            changes = validated_changes(call["analysis"], call.get("source_url"))
            call = {**call, "analysis": {**call["analysis"], "material_guidance_changes": changes}, "outlook": outlook.classify(call["analysis"], changes)}
        closes = [nz(x, lambda v: round(float(v), 2)) for x in M["C"][s]]
        heavy = dict(c=closes, o=ohl(M["O"][s], M["C"][s]), h=ohl(M["H"][s], M["C"][s]), l=ohl(M["L"][s], M["C"][s]), dq=[nz(x, int) for x in M["DQ"][s]], oi=oi_series(M["OIadj"][s]))
        sm["last"] = next((v for v in reversed(closes) if v is not None), None)
        out[s] = dict(a=json.dumps(heavy, separators=(",", ":")),             # the price, delivery and open-interest arrays as one string: the page parses it only when the stock is opened
                      sm=sm,
                      result=None if result is None else dict(date=f'{result["event_date"]:%Y-%m-%d}', status=result["status"], purpose=result.get("purpose", ""),
                                                              period=result.get("period", ""), url=result.get("source_url") or ""), at=at, call=call,
                      ev=[[di[e["date"]], round(float(e["factor"]), 4), e["decision"]] for _, e in ev[ev["symbol"] == s].iterrows() if e["date"] in di and e["decision"] in ("auto", "accepted")])
    for sym, extra in screen_flags(M).items():
        if sym in out: out[sym]["fl"] = extra["fl"]; out[sym]["pt"] = extra["pt"]
    for sym, r in (M.get("readout") or {}).items():
        if sym in out: out[sym]["rd"] = r
    fq = M.get("fundq") or {}
    for sym, f in fq.items():
        if sym in out and sym != "_asof": out[sym]["fq"] = {**f, "asof": fq.get("_asof")}
    for r in M.get("breakout_bases", pd.DataFrame()).itertuples():
        if r.sym in out: out[r.sym]["bs"] = [r.stage, int(sum(bool(getattr(r, f)) for f in ("range_ok", "compression_ok", "trend_ok", "touches_ok", "delivery_ok")))]
    sig = M.get("base_signals", pd.DataFrame())
    order = ["range_ok", "compression_ok", "trend_ok", "touches_ok", "delivery_ok"]
    code = {"building": 0, "near": 1, "fresh": 2}
    r1 = lambda v: nz(v, lambda x: round(float(x), 2))
    fu = [[r.sym, int(r.t), code[r.stage], sum(1 << i for i, f in enumerate(order) if getattr(r, f)), r1(r.r5), r1(r.r10), r1(r.r20), r1(r.x5), r1(r.x10), r1(r.x20),
           r1(r.mdd20), None if r.fail20 is None or pd.isna(r.fail20) else int(bool(r.fail20)), r1(r.to_date), int(r.age)] for r in sig.itertuples()]
    ranked = list(M["screen"]["sym"]) if len(M["screen"]) else list(M["syms"]); start = set(M["memberships"].get("fo") or [])
    default = next((s for s in ranked if s in start), next((s for s in M["syms"] if s in start), ranked[0]))          # the first stock shown is one of the list the page starts on
    return dict(dates=dates, mas=metrics.MA_SET, nifty=[nz(x, lambda v: round(float(v), 2)) for x in M["nifty"]], hz=[[n, h] for n, h in metrics.HORIZONS], default=default, universes=M["memberships"], stocks=out, fu=fu, heat=M.get("heat"), power=M.get("power"), sectors=M.get("_sector_moves") or sector_moves(M))



def tab_followthrough(M):
    sig = M.get("base_signals", pd.DataFrame())
    span = f'{M["dates"][int(sig.t.min())]:%d %b %Y} to {M["dates"][-1]:%d %b %Y}' if len(sig) else "no history yet"
    return (f'<p class="desc">The Breakout Bases scan is replayed on every past session ({span}, <b>{len(sig):,} signals</b>). A signal is the first day a stock reaches a stage after at least 10 sessions out of it. '
            'Returns run from that day\'s close. "Vs Nifty" is the return minus the Nifty over the same days. "Broke support" means the low went under the base support within 20 sessions. '
            'The filter buttons above apply here too. Rows with fewer than 30 signals are greyed: treat them as anecdotes.</p>'
            '<div id="fu-summary"></div><h3 class="fuh">Recent signals</h3><div id="fu-list"></div>')


def tab_watchlist(M):
    return ('<p class="desc">Stocks you track, saved on this device. Press ☆ beside any stock on the Chart view, or add a ticker here. The list is saved in this browser only, so use Export and Import to move it between your phone and computer.</p>'
            '<div class="wlbar"><input id="wl-add" list="wl-syms" placeholder="Add ticker" autocomplete="off" autocapitalize="characters" spellcheck="false"><datalist id="wl-syms"></datalist>'
            '<button class="seg" id="wl-addbtn">ADD</button><button class="seg" id="wl-export">EXPORT</button><button class="seg" id="wl-import">IMPORT</button><span id="wl-msg" class="mut" aria-live="polite"></span></div>'
            '<div id="wl-body"></div>')


def universe_choices(M):
    """The stock lists offered beside the search on Stocks, F&O first because it is the one the page starts on. Lists the build could not load are left out."""
    choices = [("fo", "F&amp;O stocks"), ("top1000", "Top 1000"), ("nifty100", "Nifty 100"), ("nifty250", "Nifty 100 + Midcap 150"), ("nifty500", "Nifty 500"), ("smallcap250", "Nifty Smallcap 250")]
    return [(k, label) for k, label in choices if (M.get("memberships") or {}).get(k)]


def _stocks_chart(M):
    opts = "".join(f'<option value="{k}">{label} · {len(M["memberships"][k])}</option>' for k, label in universe_choices(M))
    return ('<div class="sx"><aside class="sl"><input id="q" placeholder="Search a stock (press /)" aria-label="Search a stock" autocomplete="off" autocapitalize="characters" spellcheck="false">'
            '<button type="button" class="seg" id="wlonly" aria-pressed="false" title="Show only my watchlist" aria-label="Show only my watchlist">★</button>'
            f'<select id="universe" aria-label="Which stocks to list" title="Which stocks the list shows. Search always looks through all of them">{opts}</select>'
            '<div id="list"></div></aside><div class="sr"><div id="sh"></div>'
            '<div class="rb"><span class="mut rlab">Range</span><button class="seg" data-r="504">2Y</button><button class="seg on" data-r="252">1Y</button><button class="seg" data-r="126">6M</button><button class="seg" data-r="63">3M</button>'
            '<button type="button" class="seg" id="cset" aria-expanded="false" aria-controls="csetp">Chart settings</button></div>'
            '<div class="rb cset" id="csetp" hidden><span class="csg"><span class="mut">Averages</span><button class="seg mab" data-ma="32">32</button><button class="seg mab on" data-ma="50">50</button><button class="seg mab" data-ma="100">100</button><button class="seg mab on" data-ma="200">200</button><button class="seg mab" data-ma="233">233</button><button class="seg mab" data-ma="377">377</button><button class="seg mab" data-ma="610">610</button></span>'
            '<label class="csg"><span class="mut">Highlight delivery above</span><select id="thr"><option value="1">1.0×</option><option value="1.25" selected>1.25×</option><option value="1.5">1.5×</option><option value="2">2.0×</option></select></label>'
            '<label class="csg"><span class="mut">Order of the search list</span><select id="sort"><option value="az">A to Z</option><option value="ratio">Delivery ÷ 20-day average</option><option value="px">Price move today</option><option value="rs">20-day relative strength</option></select></label></div>'
            '<div class="chartgrid"><div class="charts"><div id="chartbox" class="chartcard"><svg id="ch"></svg></div>'
            '<div class="chartcard"><svg id="rsch"></svg></div><div class="chartcard"><svg id="oich"></svg></div>'
            '<div id="ro"></div><div id="lg"></div><section id="peers" hidden></section><aside id="insights"></aside></div><div class="sidecol"><div id="screens-row" hidden></div><section id="fundq" hidden></section><div id="result-row" hidden></div><div id="outlook-row" hidden></div><div id="guidance-row" hidden></div></div></div><section id="callintel"></section></div></div>')


def tab_stocks(M):
    return ('<h2>Stocks</h2><div class="subl">Price, delivery, open interest and results, one stock at a time</div>' + _subtabs([("chart", "CHART"), ("watch", "WATCHLIST")]) + f'<div class="subview" data-sub="chart" id="sv-chart">{_stocks_chart(M)}</div>'
            f'<div class="subview" data-sub="watch" hidden>{tab_watchlist(M)}</div>')


def tab_upcoming_results(M):
    """Every result meeting NSE has announced for a stock in the universe, with filters applied in the browser."""
    today = M["dates"][-1].normalize()
    caps = M.get("market_cap_cr", {})
    top500 = set(sorted(caps, key=caps.get, reverse=True)[:500])
    fo = set(M["memberships"].get("fo", []))
    best = {}
    for r in M.get("results", []):
        if r["event_date"].normalize() < today or r["symbol"] not in M["syms"]: continue
        old = best.get(r["symbol"])
        if old is None or (r["event_date"], r["status"] != "DECLARED") < (old["event_date"], old["status"] != "DECLARED"): best[r["symbol"]] = r
    rows = []
    for r in sorted(best.values(), key=lambda r: (r["event_date"], r["symbol"])):
        s, cap = r["symbol"], caps.get(r["symbol"])
        bucket = "none" if cap is None else "under5" if cap < 5000 else "5to10" if cap < 10000 else "10to20" if cap <= 20000 else "over20"
        hit = any(x["hit"] for x in r["sessions"])
        filing = f'<a class="src" href="{esc(str(r["source_url"]))}" target="_blank" rel="noopener">NSE ↗</a>' if r.get("source_url") else ""
        status = "DECLARED" if r["status"] == "DECLARED" else ""
        rows.append(f'<tr data-sym="{esc(s)}" data-name="{esc(r.get("name", "").lower())}" data-date="{r["event_date"]:%Y-%m-%d}" data-fo="{int(s in fo)}" data-top500="{int(s in top500)}" data-cap="{bucket}">'
                    f'<td class="l">{stk(s, M).split(" <span class=\"resultmark")[0]}<div class="mut rname">{esc(r.get("name", ""))}</div></td>'
                    f'<td class="l">{r["event_date"]:%a %d %b}</td><td class="l rin"></td><td class="l">{esc(r.get("purpose", ""))}<div class="mut rname">{esc(r.get("period", ""))}</div></td>'
                    f'<td>{"–" if cap is None else f"{cap:,.0f}"}</td><td>{"F&amp;O" if s in fo else "–"}</td><td class="l mut">{esc(r.get("industry", "") if r.get("industry") not in ("-", None) else "")}</td>'
                    f'<td>{"<span class=\"rsig\">Pre-result activity</span>" if hit else "<span class=\"mut\">–</span>"}</td><td>{status or filing}</td></tr>')
    head = [("STOCK", "l"), ("DATE", "l"), ("IN", "l"), ("MEETING", "l"), ("MKT CAP ₹ CR", ""), ("F&amp;O", ""), ("SECTOR", "l"), ("PRE-RESULT", ""), ("NSE FILING", "")]
    chips = lambda grp, items: f'<div class="urgrp" data-grp="{grp}">' + "".join(f'<button type="button" class="urchip{" on" if i == 0 else ""}" data-v="{v}">{label}</button>' for i, (v, label) in enumerate(items)) + '</div>'
    return ('<h2>Upcoming Results</h2><div class="subl">Board meetings to consider financial results, from NSE announcements</div>'
            f'<p class="desc">Every result meeting announced to NSE for the {len(M["syms"]):,} stocks tracked here (<b>{len(rows):,} companies</b>), refreshed with each daily build. A rescheduled meeting replaces its earlier date. '
            'Dates are the board-meeting dates in the exchange filing; the result is usually out the same day. Market caps are NSE’s last half-yearly average, so treat them as a size band, not today’s value.</p>'
            '<div class="urbar">' + chips("set", [("all", "ALL"), ("top500", "TOP 500"), ("fo", "F&amp;O")])
            + chips("cap", [("any", "ANY CAP"), ("under5", "&lt; ₹5,000 CR"), ("5to10", "₹5,000–10,000 CR"), ("10to20", "₹10,000–20,000 CR"), ("over20", "&gt; ₹20,000 CR")])
            + chips("within", [("0", "ANY DATE"), ("1", "TODAY"), ("3", "3 DAYS"), ("7", "7 DAYS"), ("14", "14 DAYS")])
            + '<input id="ur-q" placeholder="Search ticker or company" autocomplete="off" spellcheck="false"><span id="ur-count" class="basecount" aria-live="polite"></span></div>'
            + (table(head, rows, "urtable") if rows else '<div class="card rempty">No upcoming result meetings are in the calendar yet. It fills automatically as companies announce board meetings.</div>'))


def _alt_tile(name, value, note, extra=""):
    return f'<div class="alttile"><div class="mut">{name}</div><b>{value}</b><div>{note}</div>{f"<div class=\"mut\">{extra}</div>" if extra else ""}</div>'


def _pts(a, b, good_up=True):
    """'22 points below last year', coloured by whether that is good news."""
    d = a - b; word = "level with" if abs(d) < 0.5 else f'{abs(d):.0f} point{"" if round(abs(d)) == 1 else "s"} {"above" if d > 0 else "below"}'
    return f'<span class="{"" if abs(d) < 0.5 else "pup" if (d > 0) == good_up else "pdn"}">{word}</span>'


def water_view(W):
    if not W: return '<div class="card rempty">No reservoir or drought data has been downloaded yet. It fills in on the next build.</div>'
    R, D, N = W.get("reservoirs"), W.get("drought"), W.get("nino"); tiles, out = [], ""
    if R:
        g = R["groups"][0]; low = min(R["groups"][1:], key=lambda x: x["now"] - x["avg"])
        tiles.append(_alt_tile("Reservoirs", f'{g["now"]:.0f}% full', f'{_pts(g["now"], g["last"])} last year', f'{_pts(g["now"], g["avg"])} the average · {R["asof"]}'))
        tiles.append(_alt_tile("Furthest below its average", esc(low["name"]), f'{low["now"]:.0f}% full, usually {low["avg"]:.0f}%', f'{low["n"]} reservoirs'))
    if D:
        wk = D["week"]; tiles.append(_alt_tile("India in drought", f'{D["now"]:.0f}% of area', f'{_pts(D["now"], D["last"], False)} last year' if D["last"] is not None else "", f'{pc(wk, 1).replace("%", "")} points in a week · severe on {D["severe"]:.0f}% · {D["asof"]}'))
        if D.get("forecast"): tiles.append(_alt_tile("Forecast, 30 days on", f'{D["forecast"]["india"][2]:.0f}% of area', f'{D["forecast"]["india"][0]:.0f}% in 7 days, {D["forecast"]["india"][1]:.0f}% in 15', f'IIT Gandhinagar, from {D["forecast"]["start"]}'))
    if N: tiles.append(_alt_tile("Pacific", esc(N["word"]), f'{pc(N["value"], 1).replace("%", "°C")} against normal', f'{N["month"]}' + (" · raises the risk of a weak monsoon" if N["warm"] else "")))
    out += f'<div class="alttiles">{"".join(tiles)}</div><div id="water-legend" class="ylegendrow"></div>'
    charts = ""
    if R: charts += '<div class="mchart"><div class="mtitle"><b>Reservoir storage</b><span class="mut">% of full, 31 hydropower reservoirs</span></div><div class="ycbox" id="wr-0"></div></div>'.replace("31", str(R["groups"][0]["n"]))
    if D: charts += '<div class="mchart"><div class="mtitle"><b>Area in drought</b><span class="mut">% of India, weekly</span></div><div class="ycbox" id="wd-0"></div></div>'
    out += f'<div class="mgrid c2">{charts}</div>'
    if R: out += '<h3 class="fuh">Reservoirs by region</h3><div class="mgrid c4 resgrid">' + "".join(f'<div class="mchart"><div class="mtitle"><b>{esc(g["name"])}</b><span class="mut">{g["now"]:.0f}% full · average {g["avg"]:.0f}%</span></div><div class="ycbox" id="wr-{i}"></div></div>' for i, g in enumerate(R["groups"]) if i) + '</div>'
    F = (D or {}).get("forecast")
    if F and F["regions"]:
        shade = lambda v: '<td class="mut">–</td>' if v is None else f'<td style="background:color-mix(in srgb,var(--org) {min(60, v * 0.6):.0f}%,transparent)">{v:.0f}%</td>'
        out += '<h3 class="fuh">Drought by region: now and forecast</h3>' + table([("REGION", "l"), ("NOW", ""), ("IN 7 DAYS", ""), ("IN 15 DAYS", ""), ("IN 30 DAYS", "")], [f'<tr><td class="l"><b>{esc(r["name"])}</b></td>{shade(r["now"])}{"".join(shade(v) for v in r["f"])}</tr>' for r in F["regions"]], "droughttab")
        rec = D.get("record")
        if rec:
            better = "better" if rec["miss"] < rec["naive"] else "no better"
            out += f'<p class="altnote"><b>Has the forecast worked?</b> Over its last {rec["n"]} forecasts, the 30-day figure for India missed by {rec["miss"]:.1f} points on average. Assuming no change would have missed by {rec["naive"]:.1f}, so it has been {better} than that. Read it as a direction, not a number.</p>'
    if R:
        rows = [f'<tr><td class="l"><b>{esc(r["name"])}</b></td><td class="l">{esc(r["state"])}</td><td><b>{r["now"]:.0f}%</b></td><td>{"–" if r["last"] is None else f"{r["last"]:.0f}%"}</td><td>{"–" if r["avg"] is None else f"{r["avg"]:.0f}%"}</td><td{heat(r["now"] - r["avg"], 60) if r["avg"] is not None else ""}>{"–" if r["avg"] is None else pc(r["now"] - r["avg"], 0).replace("%", "")}</td></tr>' for r in R["rows"]]
        out += _fold(f'EVERY RESERVOIR, EMPTIEST FIRST ({len(rows)})', table([("RESERVOIR", "l"), ("STATE", "l"), ("NOW", ""), ("LAST YEAR", ""), ("AVERAGE", ""), ("POINTS VS AVERAGE", "")], rows, "restab"))
    return out + _fold("WHERE THIS COMES FROM", '<ul><li><b>Reservoirs:</b> the Central Electricity Authority’s daily report on large hydropower reservoirs. Storage is the electricity the stored water could generate, as a share of full. The Central Water Commission’s weekly bulletin covers 178 reservoirs, but its site refuses automated requests, so it is not used here.</li>'
        '<li><b>Drought and its forecast:</b> India Drought Monitor, Water and Climate Lab, IIT Gandhinagar, using IMD, CWC, ISRO and NASA data. It is published for research, as is. Drought here includes the mildest class, abnormally dry.</li>'
        '<li><b>El Niño:</b> NOAA’s three-month index. El Niño years have more often had weak monsoons, but not always. Not investment advice.</li></ul>')


def air_view(A):
    if not A: return '<div class="card rempty">No airline data has been downloaded yet. It fills in on the next build.</div>'
    chips = "".join(f'<button type="button" class="fochip airbtn{" on" if i == 0 else ""}" data-air="{i}" aria-pressed="{"true" if i == 0 else "false"}">{esc(s["name"]).upper()}</button>' for i, s in enumerate(A["series"]))
    return (f'<div class="fobar"><div class="urgrp">{chips}</div><span class="mut" id="air-what"></span></div><div class="alttiles" id="air-tiles"></div>'
            '<div class="mgrid c2"><div class="mchart"><div class="mtitle"><b>Passengers a month</b><span class="mut">lakh</span></div><div class="ycbox" id="air-pax"></div></div>'
            '<div class="mchart"><div class="mtitle"><b>Growth on a year earlier</b><span class="mut">% change in passengers</span></div><div class="ycbox" id="air-yoy"></div></div></div>'
            + _fold("THE NUMBERS", '<div id="air-table"></div>')
            + _fold("WHERE THIS COMES FROM", '<ul><li>DGCA monthly statistics, scheduled flights. Domestic counts every airline; international counts Indian airlines only. The DGCA usually publishes a month around the middle of the next one, and airlines can report at different times.</li><li>Load factor is the share of seat-kilometres that were filled. Recent months can be revised. Not investment advice.</li></ul>'))


def tab_alt_data(M):
    head = ('<h2>Alternatives<span class="expbadge">Experimental</span></h2><div class="subl">Water, air travel, weather and power: signals from outside the exchanges</div>')
    temp = ('<p class="desc">A read on cooling and heating demand for consumer durables (ACs, coolers, fans, heaters, geysers) from how 25 large cities are running against their own history; six of them are charted below. '
            'Each city is compared with the same days of the last two years and with its 1991–2020 normal. North, East, West and South are simple averages of their cities, not weighted by population or sales.</p>'
            '<div class="expnote"><b>Read with care.</b> Values are ERA5 model grid-cell estimates from Open-Meteo, not weather-station readings, and can differ from IMD by a degree or so, especially on the coast. '
            'The latest data is about a week old. Temperature is one input to demand, not a sales forecast. The El Niño reading shows correlation only. Research tooling, not investment advice.</div>')
    temp += ('<div id="heat-root"></div>' if M.get("heat") else '<div class="card rempty">No temperature data has been downloaded yet. It fills in on the next build; the first run pulls 1991 onward for each city and takes several minutes.</div>')
    power = ('<p class="desc">Daily generation by company from the Central Electricity Authority’s Daily Generation Report (npp.gov.in), a read on power demand and on the listed generators. '
             'Each year is compared with the same dates a year earlier, smoothed with a 14 or 30-day trailing average.</p>'
             '<div class="expnote"><b>Read with care.</b> The report covers conventional stations only (coal, lignite, gas, hydro, nuclear and imports); <b>wind and solar are not in it</b>, so the total is not national supply. '
             'Files appear one to two days late. Plant-to-company matching is hand-maintained in <code>config/plant_owner.csv</code>: unmatched plants are left out of the company table, some matches are medium confidence, '
             'and a coal stock of 0 can mean "not reported". Not investment advice.</div>')
    power += ('<div id="power-root"></div>' + backtest_panels(M.get("backtest")) if M.get("power") else '<div class="card rempty">No power data has been downloaded yet. It fills in over the next few builds: each build loads as many days as its time budget allows, newest first.</div>')
    return (head + _subtabs([("water", "WATER & DROUGHT"), ("air", "AIRLINES"), ("temp", "TEMPERATURE"), ("power", "POWER")])
            + f'<div class="subview" data-sub="water">{water_view(M.get("water"))}</div><div class="subview" data-sub="air" hidden>{air_view(M.get("airlines"))}</div>'
            + f'<div class="subview" data-sub="temp" hidden>{temp}</div><div class="subview" data-sub="power" hidden>{power}</div>')


PRETTY = {"NTPC": "NTPC", "ADANIPOWER": "Adani Power", "ADANIGREEN": "Adani Green", "NHPC": "NHPC", "JSWENERGY": "JSW Energy"}
SIG_SHORT = {"GEN_YOY": "Generation vs last year", "GEN_MOM": "Generation momentum", "PX_YOY": "IEX price vs last year", "PX_MOM": "IEX price momentum", "BOTH": "Both rising"}


def _band_bars(bands, hi):
    """Four small bars (mean 20-day excess return in each signal band) around a zero line; hi is the largest absolute value across rows."""
    w, h, mid = 220, 44, 22
    out = f'<line x1="0" x2="{w}" y1="{mid}" y2="{mid}" stroke="var(--line2)"/>'
    for i, b in enumerate(bands):
        v = b["mean"]
        if v is None or b["n"] < 8: continue
        ht = max(1, abs(v) / hi * (mid - 2)); y = mid - ht if v >= 0 else mid
        out += f'<rect x="{i * 55 + 8}" y="{y:.1f}" width="39" height="{ht:.1f}" fill="{"var(--g)" if v >= 0 else "var(--r)"}"><title>{esc(b["label"])}: {v:+.1f}% over Nifty, {b["n"]} dates</title></rect>'
    return f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Average 20-day return by signal band">{out}</svg>'


def backtest_panels(bt):
    """Small panels summarising the locally run backtest (config/backtest_results.json). Sits under the Power generation view."""
    head = '<h3 class="fuh">DO THESE SIGNALS LEAD THE STOCKS? <span class="expbadge red">VERY EXPERIMENTAL</span></h3>'
    if not bt:
        return head + '<div class="card rempty">The backtest has not been run yet. Run <code>python backtest.py</code> on a machine with the power data.</div>'
    ys = bt["years"]
    yrow = "".join(f'<div class="btrow"><b>{y if y != "2026" else "2026 to date"}</b><span class="vd vd-works">{c["WORKS"]} works</span><span class="vd vd-some">{c["SOMETIMES WORKS"]} sometimes</span>'
                   f'<span class="vd vd-could">{c["COULD WORK"]} could</span><span class="vd vd-doesnt">{c["DOESN\'T WORK"]} no</span><span class="vd vd-inverse">{c["INVERSE"]} inverse</span></div>' for y, c in ys.items())
    p1 = (f'<div class="mchart"><div class="mtitle"><b>What works</b><span class="mut">{sum(c["tests"] for c in ys.values())} tests</span></div>{yrow}'
          f'<div class="msum">Nothing reads WORKS in any year. About {list(ys.values())[0]["chance"]} per year would by luck alone.</div></div>')
    if bt["held"]:
        items = "".join(f'<div class="btrow"><b>{esc(PRETTY.get(h["stock"], h["stock"]))}</b> · {esc(SIG_SHORT.get(h["signal"], h["signal"]))}<span class="mut"> positive in {", ".join(h["years"])}'
                        + (f'; backwards in {", ".join(h["against"])}' if h["against"] else "") + '</span></div>' for h in bt["held"])
    else:
        items = '<div class="mut">None.</div>'
    p2 = (f'<div class="mchart"><div class="mtitle"><b>Held in more than one year</b><span class="mut">the only ones worth a second look</span></div>{items}'
          '<div class="msum">Even these are weak: one test passing twice out of fifteen is roughly what chance gives.</div></div>')
    rows = "".join(f'<div class="btrow"><b>{esc(SIG_SHORT.get(k, k))}</b><span class="mut">{v["positive"]} worked · {v["flat"]} nothing · <span class="{"pdn" if v["inverse"] else ""}">{v["inverse"]} backwards</span></span></div>' for k, v in bt["by_signal"].items())
    p3 = (f'<div class="mchart"><div class="mtitle"><b>What doesn\'t</b><span class="mut">each signal, all stocks and years</span></div>{rows}'
          '<div class="msum">The price signals went backwards in 2026: power prices and generation rose while these stocks fell.</div></div>')
    thr = bt["thresholds"]; hi = max([abs(b["mean"]) for t in thr.values() for b in t["bands"] if b["mean"] is not None and b["n"] >= 8] or [1])
    lab = "".join(f'<span>{esc(b["label"])}</span>' for b in next(iter(thr.values()))["bands"]) if thr else ""
    rowt = "".join(f'<div class="btrow"><b>{esc(SIG_SHORT.get(k, k))}</b>{_band_bars(t["bands"], hi)}</div>' for k, t in thr.items())
    s = bt["strongest"][0] if bt["strongest"] else None
    verdict = ("<b>No clear threshold.</b> " if not bt["strong_enough"] else "<b>A possible threshold.</b> ")
    if s:
        verdict += (f'The biggest gap is {esc(SIG_SHORT.get(s["signal"], s["signal"]))} above {s["cut"]:+.1f} standard deviations: {s["above"]:+.1f}% against {s["below"]:+.1f}% for the rest, '
                    f'but the noise on that is about ±{s["se"]:.1f} points, so it is not reliable. The bars show no pattern that repeats across signals.')
    p4 = (f'<div class="mchart"><div class="mtitle"><b>Is there a threshold?</b><span class="mut">20-day return over Nifty by signal level</span></div>'
          f'<div class="btbands"><span></span><div class="btlab">{lab}</div></div>{rowt}<div class="msum">{verdict}</div></div>')
    note = (f'<div class="mut pnote">Run on a local machine on {esc(bt.get("generated", "?"))}, share prices to {esc(bt["asof"])}. Signals use only what was public: generation two days late, IEX price one day late. Each test looks at the stock\'s 20-day return over Nifty, on every fifth trading day, and is scored year by year. '
            'Bands are the signal measured in standard deviations from its own past year. NHPC is tested against all-India hydro generation, and Adani Green has only price tests because wind and solar are not in the CEA report. About a dozen independent observations per test per year, no costs, ownership hand-matched. A screen for ideas, not investment advice.</div>')
    return head + f'<div class="mgrid c4">{p1}{p2}{p3}{p4}</div>' + note


SHORT_COLORS = {"cash_selling": "var(--org)", "laggards": "var(--vio)", "breakdown": "var(--r)", "rejection": "var(--ac)", "buildup": "var(--blue)", "near_lows": "var(--teal)", "retest": "var(--pink)"}
SHORT_CHART_CAP = 1000              # every stock in a short-idea table has its chart


def earlier_touches(ch, pat, start):
    """Touches of a pattern that fall before the part of the chart that is drawn (older than `start`, or older than the bars the chart carries): how many, and the whole-history strip that shows them."""
    if not ch.get("full"): return 0, ""
    off = ch.get("off", 0); pts = [(i + off, p) for i, p in pat["touches"]]; first = off + start
    n_before = sum(1 for i, _ in pts if i < first)
    if not n_before: return 0, ""
    full = ch["full"]; N = len(full); vals = [v for v in full if v is not None] + [p for _, p in pts]
    lo, hi = min(vals), max(vals); w, h, l, r, t, b = 420, 78, 4, 44, 6, 14
    X = lambda i: l + (i + .5) * (w - l - r) / N; Y = lambda v: t + (1 - (v - lo) / ((hi - lo) or 1)) * (h - t - b)
    q = f'<rect x="{X(first):.1f}" y="{t}" width="{w - r - X(first):.1f}" height="{h - t - b}" fill="color-mix(in srgb,var(--am) 12%,transparent)"/>'
    q += f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(full) if v is not None)}" fill="none" stroke="var(--mut)" stroke-width="1.2"/>'
    for ln in pat["lines"]:
        if abs(ln["a"][1] - ln["b"][1]) < 1e-6 * abs(ln["a"][1]):
            q += f'<line x1="{l}" x2="{w - r}" y1="{Y(ln["a"][1]):.1f}" y2="{Y(ln["a"][1]):.1f}" stroke="{"var(--r)" if ln["role"] == "resistance" else "var(--g)"}" stroke-width="1.2" stroke-dasharray="4 3"/>'
    q += "".join(f'<circle cx="{X(i):.1f}" cy="{Y(p):.1f}" r="3" fill="none" stroke="var(--ink)" stroke-width="1.2"/>' for i, p in pts)
    q += (f'<text x="{l + 2}" y="{h - 3}" fill="var(--mut)" font-size="9" font-family="monospace">{esc(ch.get("full_first", ""))}</text>'
          f'<text x="{w - r}" y="{h - 3}" text-anchor="end" fill="var(--mut)" font-size="9" font-family="monospace">{esc(ch["dates"][-1])}</text>')
    return n_before, (f'<div class="ptfull mut">WHOLE HISTORY · the shaded part is the chart above · {len(pts)} touches in all, {n_before} before it</div>'
                      f'<svg class="shsvg" viewBox="0 0 {w} {h}" role="img" aria-label="The pattern against the whole price history">{q}</svg>')


def short_chart(sym, ch, keys, w=420, ph=170, dh=52, start=0, pattern=None):
    """Candlesticks with 50 and 100-day averages over delivered-share bars, as on the Stocks screen. The sessions among the latest few on which a screen in
    `keys` was true are shaded; support and resistance zones (delivery-weighted price congestion) are drawn as bands. `start` hides everything before that session;
    `pattern` ({lines, touches, target}, in the same session coordinates) draws a chart pattern's trendlines, touch points and measured-move target."""
    if start:
        full = len(ch["close"]); ch = {k: (v[start:] if isinstance(v, list) and len(v) == full else v) for k, v in ch.items()}
        ch["flags"] = {k: [i - start for i in v if i >= start] for k, v in ch.get("flags", {}).items()}
    o, hh, ll, c, dq = ch["open"], ch["high"], ch["low"], ch["close"], ch["dq"]; n = len(c)
    m200 = ch.get("ma200") if "retest" in keys else None
    m50, m100, avg, rat_src = ch["ma50"], ch["ma100"], ch["dqavg"], [(d / a if d and a else None) for d, a in zip(dq, ch["dqavg"])]
    vals = [v for v in hh + ll + c + ((m200 or [])) if v is not None]
    if n < 5 or not vals: return ""
    lo, hi = min(vals), max(vals); pad = (hi - lo) * .06 or 1; lo -= pad; hi += pad
    l, r, t, gap = 4, 44, 6, 12; plot_b = t + ph; dbase = plot_b + gap + dh; H = dbase + 16
    X = lambda i: l + (w - l - r) * (i + .5) / n; Y = lambda v: t + (1 - (v - lo) / (hi - lo)) * ph
    bw = max(1.6, (w - l - r) / n * .72); slot = (w - l - r) / n
    g = "".join(f'<line x1="{l}" x2="{w - r}" y1="{Y(lo + (hi - lo) * k / 3):.1f}" y2="{Y(lo + (hi - lo) * k / 3):.1f}" stroke="var(--line)"/><text x="{w - r + 4}" y="{Y(lo + (hi - lo) * k / 3) + 3:.1f}" fill="var(--mut)" font-size="9" font-family="monospace">{lo + (hi - lo) * k / 3:,.0f}</text>' for k in range(4))
    for kind, col in (("support", "var(--g)"), ("resistance", "var(--r)")):
        for z in ch["zones"].get(kind, []):
            zt, zb = min(Y(z["hi"]), plot_b), max(Y(z["lo"]), t)
            if z["lo"] > hi or z["hi"] < lo or zb <= zt: continue
            zt, zb = max(zt, t), min(zb, plot_b)
            g += (f'<rect x="{l}" y="{zt:.1f}" width="{w - l - r}" height="{max(1.5, zb - zt):.1f}" fill="{col}" opacity=".13"><title>{kind} zone {z["lo"]:,.2f} to {z["hi"]:,.2f}</title></rect>'
                  f'<line x1="{l}" x2="{w - r}" y1="{zt:.1f}" y2="{zt:.1f}" stroke="{col}" stroke-opacity=".55" stroke-dasharray="2 3"/><line x1="{l}" x2="{w - r}" y1="{zb:.1f}" y2="{zb:.1f}" stroke="{col}" stroke-opacity=".55" stroke-dasharray="2 3"/>')
    for k in keys:
        col = SHORT_COLORS.get(k, "var(--ink)")
        for i in ch["flags"].get(k, []):
            g += f'<rect x="{X(i) - slot / 2:.1f}" y="{t}" width="{slot:.1f}" height="{dbase - t:.1f}" fill="{col}" opacity=".24"><title>{esc(ch["dates"][i])} · {esc(k.replace("_", " "))}</title></rect>'
    line = lambda ser: " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(ser) if v is not None)
    g += f'<polyline points="{line(m100)}" fill="none" stroke="var(--blue)" stroke-width="1" stroke-dasharray="4 3"/><polyline points="{line(m50)}" fill="none" stroke="var(--am)" stroke-width="1.2" stroke-dasharray="4 3"/>'
    if m200: g += f'<polyline points="{line(m200)}" fill="none" stroke="var(--vio)" stroke-width="1.6"/><text x="{w - r - 3}" y="{Y(m200[-1]) - 4 if m200[-1] is not None else 0:.1f}" text-anchor="end" fill="var(--vio)" font-size="8" font-family="monospace">200DMA</text>' if m200[-1] is not None else ""
    for i in range(n):
        if None in (o[i], hh[i], ll[i], c[i]): continue
        col = "var(--g)" if c[i] >= o[i] else "var(--r)"; x = X(i)
        g += (f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(hh[i]):.1f}" y2="{Y(ll[i]):.1f}" stroke="{col}"/><rect x="{x - bw / 2:.1f}" y="{Y(max(o[i], c[i])):.1f}" width="{bw:.1f}" height="{max(1, abs(Y(o[i]) - Y(c[i]))):.1f}" fill="{col}"/>')
    if pattern:
        for ln in pattern["lines"]:
            (x0, y0), (x1, y1) = ln["a"], ln["b"]; x0 -= start; x1 -= start
            col = "var(--r)" if ln["role"] == "resistance" else "var(--g)"
            g += f'<line x1="{X(max(x0, 0)):.1f}" y1="{Y(y0 + (y1 - y0) * (max(x0, 0) - x0) / ((x1 - x0) or 1)):.1f}" x2="{X(x1):.1f}" y2="{Y(y1):.1f}" stroke="{col}" stroke-width="1.6"/>'
        g += "".join(f'<circle cx="{X(i - start):.1f}" cy="{Y(p):.1f}" r="2.6" fill="none" stroke="var(--ink)" stroke-width="1"/>' for i, p in pattern["touches"] if i >= start)
        if pattern.get("earlier"):
            for ln in pattern["lines"]:
                if abs(ln["a"][1] - ln["b"][1]) < 1e-6 * abs(ln["a"][1]) and lo < ln["a"][1] < hi:
                    col = "var(--r)" if ln["role"] == "resistance" else "var(--g)"; yy = Y(ln["a"][1]); xa = X(max(ln["a"][0] - start, 0))
                    g += (f'<line x1="{l}" x2="{xa:.1f}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1.4" stroke-dasharray="4 3" opacity=".85"/>'
                          f'<text x="{l + 3}" y="{yy - 4:.1f}" fill="var(--ink)" font-size="9" font-family="monospace">◄ {pattern["earlier"]} EARLIER TOUCH{"ES" if pattern["earlier"] > 1 else ""} · OFF THE LEFT OF THIS CHART</text>')
        tg = pattern.get("target")
        if tg is not None and lo < tg < hi:
            g += (f'<line x1="{l}" x2="{w - r}" y1="{Y(tg):.1f}" y2="{Y(tg):.1f}" stroke="var(--ac)" stroke-dasharray="5 3" stroke-width="1.2"/>'
                  f'<text x="{w - r - 3}" y="{Y(tg) - 3:.1f}" text-anchor="end" fill="var(--ac)" font-size="9" font-family="monospace">TARGET {tg:,.0f}</text>')
    # delivered shares: colour by the day's move, brighter when delivery is at least 1.25x its 20-session average
    dmax = max([v for v in dq + avg if v] or [1]) * 1.05
    g += f'<text x="{l + 3}" y="{plot_b + gap + 9}" fill="var(--mut)" font-size="8" font-family="monospace">Delivered shares, 20-day average dashed</text>'
    for i in range(n):
        if dq[i] is None: continue
        hot = (rat_src[i] or 0) >= 1.25; d = ch["dc"][i]
        col = ("var(--gry)" if hot else "color-mix(in srgb,var(--gry) 46%,transparent)") if d == 0 else ("var(--g)" if hot else "color-mix(in srgb,var(--g) 64%,transparent)") if d == 1 else ("var(--r)" if hot else "color-mix(in srgb,var(--r) 64%,transparent)")
        bh = dq[i] / dmax * (dh - 10)
        g += f'<rect x="{X(i) - bw / 2:.1f}" y="{dbase - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{col}"/>'
    ap = " ".join(f"{X(i):.1f},{dbase - v / dmax * (dh - 10):.1f}" for i, v in enumerate(avg) if v)
    if ap: g += f'<polyline points="{ap}" fill="none" stroke="var(--ink)" stroke-width="1.2" stroke-dasharray="4 3"/>'
    for k in keys:
        col = SHORT_COLORS.get(k, "var(--ink)")
        g += "".join(f'<circle cx="{X(i):.1f}" cy="{Y(hh[i]) - 4:.1f}" r="2.4" fill="{col}"/>' for i in ch["flags"].get(k, []) if hh[i] is not None)
    for q in (0, n // 3, 2 * n // 3, n - 1):
        g += f'<text x="{X(q):.1f}" y="{H - 3}" fill="var(--mut)" font-size="9" font-family="monospace" text-anchor="{"start" if q == 0 else "end" if q == n - 1 else "middle"}">{esc(ch["dates"][q][:6])}</text>'
    return f'<svg class="shsvg" viewBox="0 0 {w} {H}" role="img" aria-label="{esc(sym)} candlesticks with delivered shares, 50 and 100-day averages, support and resistance">{g}</svg>'


def _zone_text(ch):
    z = ch["zones"]; c = ch["close"][-1]; out = []
    for kind, lab in (("support", "Support"), ("resistance", "Resistance")):
        zs = z.get(kind, [])
        if zs:
            a = zs[0]; mid = (a["lo"] + a["hi"]) / 2
            out.append(f'<span class="{"pup" if kind == "support" else "pdn"}">{lab} {a["lo"]:,.0f}–{a["hi"]:,.0f}</span> <span class="mut">({(mid / c - 1) * 100:+.1f}%)</span>')
    return " · ".join(out)


def short_cards(syms, M, X, keys_for, cap=SHORT_CHART_CAP):
    """A grid of chart cards. keys_for(sym) names the screens to mark on that stock's chart."""
    cards = []
    for sym in syms[:cap]:
        ch = X["charts"].get(sym)
        if not ch: continue
        keys = keys_for(sym); c = ch["close"]; last = c[-1]
        px1 = (c[-1] / c[-2] - 1) * 100 if len(c) > 1 and c[-1] and c[-2] else None
        days = sum(len(ch["flags"].get(k, [])) for k in keys)
        marks = " ".join(f'<i class="shkey" style="background:{SHORT_COLORS[k]}"></i>{esc(k.replace("_", " ").title())}' for k in keys)
        cards.append(f'<div class="card shcard"><div class="shhead"><b>{stk(sym, M)}</b><span class="mut">{last:,.2f}</span><span class="{"pup" if (px1 or 0) >= 0 else "pdn"}">{pc(px1)}</span><span class="mut shdays">{days} flagged day{"s" if days != 1 else ""} in the last {shorts_mod.RECENT_DAYS}</span></div>'
                     f'<div class="shmarks">{marks}</div><div class="shzones">{_zone_text(ch)}</div>{short_chart(sym, ch, keys)}</div>')
    more = f'<p class="desc">Showing the first {cap} of {len(syms)}, in the same order as the table.</p>' if len(syms) > cap else ""
    return ('<div class="shlegend"><i class="shln a"></i>50-day <i class="shln b"></i>100-day <i class="shkey" style="background:var(--g);opacity:.45"></i>Support <i class="shkey" style="background:var(--r);opacity:.45"></i>Resistance <span class="mut">· shaded bars and dots mark only the last 10 sessions on which the rule was true</span></div>'
            f'<div class="shgrid">{"".join(cards)}</div>{more}')


def tab_shorts(M):
    X = M.get("shorts")
    head = '<h2>Short Ideas<span class="expbadge">Experimental</span></h2><div class="subl">F&amp;O stocks whose price action points to a potential short. The 200DMA retest also covers every liquid share</div>'
    if not X:
        return head + '<div class="card rempty">Short ideas need an F&amp;O universe and about 70 sessions of history.</div>'
    note = ('<p>These are screens, not recommendations. Each flags F&amp;O stocks whose price action looks weak by a stated rule; none says a stock will fall. '
            'The replay column applies the same rule to the sessions this desk holds and shows what the stock did against Nifty over the next 10 sessions: a few hundred sessions, overlapping windows, no costs, one market regime. '
            'Shorting in a rising market has unlimited loss, and F&amp;O stocks can gap against you on results or news. Not investment advice.</p>')
    base = X.get("baseline")
    base_txt = (f'For comparison, the average F&amp;O stock moved {base["avg"]:+.1f}% against Nifty over 10 sessions and underperformed {base["hit"]:.0f}% of the time.' if base else "")

    def replay_line(r):
        if not r or r["avg"] is None: return f'<span class="mut">Replay: only {r["n"] if r else 0} past flags, too few to read.</span>'
        edge = r["avg"] - (base["avg"] if base else 0)
        verdict = ("Weaker than the average F&amp;O stock, as a short needs." if edge <= -0.5 else "Stronger than the average F&amp;O stock: it has not worked as a short."
                   if edge >= 0.5 else "About the same as any F&amp;O stock: the replay shows no edge.")
        cls = "pdn" if edge <= -0.5 else "pup" if edge >= 0.5 else ""
        return (f'Replay: after {r["n"]} past flags the stock moved <b class="{cls}">{r["avg"]:+.1f}%</b> against Nifty over the next 10 sessions and underperformed <b>{r["hit"]:.0f}%</b> of the time. {verdict}')

    def rows_table(df):
        if not len(df): return '<div class="card rempty">No F&amp;O stock meets this rule today.</div>'
        rows = []
        for i, r in df.iterrows():
            new = '<span class="newcash">New today</span>' if r.new else ""
            rows.append(f'<tr class="{"cashnew" if r.new else ""}"><td class="mut">{i + 1}</td><td class="l">{stk(r.sym, M)} {new}</td><td><b>{int(r.days)}D</b></td><td>{r.close:,.2f}</td>'
                        f'<td{heat(r.px1d, 5)}>{pc(r.px1d)}</td><td{heat(r.px3d, 8)}>{pc(r.px3d)}</td><td{heat(r.rel20, 15)}>{pc(r.rel20)}</td><td{heat(r.rel63, 30)}>{pc(r.rel63)}</td>'
                        f'<td{heat(r.ma50, 15)}>{pc(r.ma50)}</td><td>{"–" if pd.isna(r.ratio) else f"{r.ratio:.2f}×"}</td><td{heat(-(r.oi3 if pd.notna(r.oi3) else 0), 15)}>{"–" if pd.isna(r.oi3) else pc(r.oi3)}</td></tr>')
        headr = [("#", "mut"), ("STOCK", "l"), ("DAYS FLAGGED", ""), ("CLOSE", ""), ("PX 1D", ""), ("PX 3D", ""), ("VS NIFTY 20D", ""), ("VS NIFTY 3M", ""), ("VS 50MA", ""), ("DELIVERY ÷ 20D", ""), ("SSF OI 3D", "")]
        return table(headr, rows, "cashwatch")

    def srow(v):
        r = v["replay"]; avg = "–" if r["avg"] is None else f'{r["avg"]:+.1f}%'; hit = "–" if r["hit"] is None else f'{r["hit"]:.0f}%'
        return f'<tr><td class="l">{esc(v["title"])}</td><td>{len(v["rows"])}</td><td{heat(-(r["avg"] or 0), 3)}>{avg}</td><td>{hit}</td><td>{r["n"]}</td></tr>'

    conf = X["confluence"]; titles = {k: t for k, t, _ in shorts_mod.SCREENS}
    crow = []
    for _, r in conf[conf["count"] >= 2].head(40).iterrows():
        crow.append(f'<tr><td class="l">{stk(r.sym, M)}</td><td><b>{int(r["count"])}</b></td><td class="l">{" · ".join(esc(titles[k].title()) for k in r.screens)}</td></tr>')
    overview = ('<p class="desc">Stocks flagged by more than one screen today. Agreement between screens that look at different things (selling, relative weakness, a broken level, open interest) is the closest this page gets to conviction.</p>'
                + (table([("STOCK", "l"), ("SCREENS", ""), ("WHICH", "l")], crow) if crow else '<div class="card rempty">No F&amp;O stock is flagged by two or more screens today.</div>')
                + (short_cards(list(conf[conf["count"] >= 2]["sym"]), M, X, lambda sym: list(conf.loc[conf.sym == sym, "screens"].iloc[0])) if len(conf[conf["count"] >= 2]) else "")
                + '<h3 class="fuh">How many each screen flags today</h3>'
                + table([("SCREEN", "l"), ("TODAY", ""), ("REPLAY: MOVE VS NIFTY, NEXT 10 SESSIONS", ""), ("REPLAY: UNDERPERFORMED", ""), ("PAST FLAGS", "")],
                        [srow(v) for v in X["screens"].values()]))
    subs = [("overview", "OVERVIEW")] + [(k, v["title"]) for k, v in X["screens"].items()]
    body = _subtabs(subs) + f'<div class="subview" data-sub="overview">{overview}</div>'
    def retest_view(v):
        df = v["rows"]
        rows = []
        for i, r in df.iterrows():
            tag = '<span class="newcash">New today</span>' if r.new else ""
            fo = ' <span class="fotag" title="Has single-stock futures">F&amp;O</span>' if r.fo else ""
            rows.append(f'<tr class="{"cashnew" if r.new else ""}" data-fo="{int(bool(r.fo))}"><td class="l">{stk(r.sym, M)}{fo} {tag}</td><td>{int(r.days)}</td><td>{r.brk_date:%d %b}</td><td{heat(r.brk_ratio - 1, 3)}>{r.brk_ratio:.1f}×</td>'
                        f'<td{heat(r.depth, 15)}>{pc(r.depth)}</td><td{heat(r.dist, 4)}>{pc(r.dist)}</td><td>{r.close:,.2f}</td><td{heat(r.px1d, 5)}>{pc(r.px1d)}</td><td>{"–" if pd.isna(r.ratio) else f"{r.ratio:.2f}×"}</td></tr>')
        tbl = table([("STOCK", "l"), ("SESSIONS SINCE BREAK", ""), ("BROKE ON", ""), ("DELIVERY ON BREAK", ""), ("LOWEST SINCE VS 200DMA", ""), ("NOW VS 200DMA", ""), ("CLOSE", ""), ("PX 1D", ""), ("DELIVERY ÷ 20D", "")], rows, "cashwatch retesttable") if rows else '<div class="card rempty">No stock is retesting a lost 200-day average today.</div>'
        cards = short_cards(list(df["sym"]), M, X, lambda sym: ["retest"]) if len(df) else ""
        cards = re.sub(r'<div class="shlegend">.*?</div>', '<div class="shlegend"><i class="shln" style="border-color:var(--vio)"></i>200-day average <i class="shln a"></i>50-day <i class="shln b"></i>100-day</div>', cards, count=1, flags=re.S)
        fo_of = dict(zip(df["sym"], df["fo"]))
        cards = re.sub(r'<div class="card shcard">(<div class="shhead"><b><a class="stk" data-s="([^"]+)")', lambda m: f'<div class="card shcard" data-fo="{int(bool(fo_of.get(m.group(2))))}">{m.group(1)}', cards)
        nfo = int(df["fo"].sum()) if len(df) else 0
        ctl = (f'<div class="fobar"><span class="mut">UNIVERSE</span><div class="urgrp"><button class="fochip fotoggle on" data-fo="all">ALL LIQUID SHARES · {len(df)}</button><button class="fochip fotoggle" data-fo="1">F&amp;O ONLY · {nfo}</button></div></div>')
        return ctl, tbl, cards

    for k, v in X["screens"].items():
        if k == "retest":
            ctl, tbl, cards = retest_view(v)
            rf = v.get("replay_fo")
            body += (f'<div class="subview fofilter" data-sub="retest" hidden><p class="desc">{esc(v["desc"])}</p>{ctl}<div class="msum">All liquid shares ({v["universe"]}): {replay_line(v["replay"])}<br>F&amp;O only ({v["fo_universe"]}): {replay_line(rf)} {base_txt}</div>'
                     f'{tbl}' + (f'<h3 class="fuh">CHARTS</h3>{cards}' if cards else "") + '</div>')
            continue
        body += (f'<div class="subview" data-sub="{k}" hidden><p class="desc">{esc(v["desc"])}</p><div class="msum">{replay_line(v["replay"])} {base_txt}</div>{rows_table(v["rows"])}'
                 + (f'<h3 class="fuh">CHARTS</h3>' + short_cards(list(v["rows"]["sym"]), M, X, lambda sym, k=k: [k]) if len(v["rows"]) else "") + '</div>')
    return head + f'<div class="hmeta">As of <b>{X["asof"]:%d %b %Y}</b> · {sum(len(v["rows"]) for v in X["screens"].values())} flags across {len(conf)} F&amp;O stocks</div>' + body + _fold("HOW TO READ THESE SCREENS", note)


def tab_credit(M):
    """The Credit Desk: the Banks and NBFC dashboards (credit.py), each in a sandboxed frame that is filled in the first time its subtab is opened."""
    import credit
    head = '<h2>Peer Radar</h2><div class="subl">SAME-SECTOR STOCKS SIDE BY SIDE · TRENDS ACROSS THE PACK · BANKS AND NBFCS FOR NOW</div>'
    docs = [(k, lbl, sub, credit.document(k)) for k, lbl, sub in credit.DASHBOARDS]
    live = [d for d in docs if d[3]]
    if not live: return head + '<div class="card rempty">The dashboards are not available in this build.</div>'
    note = ('<div class="expnote">These are static snapshots, written from each company\'s Q2 FY27 filings and calls. The daily build does not refresh them; replace the files in <code>config/dashboards/</code> to update. '
            'Views and valuation are interpretation, not fact, and not investment advice.</div>')
    body = _subtabs([(k, lbl) for k, lbl, _, _ in live]) + "".join(
        f'<div class="subview" data-sub="{k}"{"" if i == 0 else " hidden"}><iframe class="creditframe" data-key="{k}" title="{esc(sub)}" sandbox="allow-scripts"></iframe>'
        f'<script type="application/json" id="credit-doc-{k}">{json.dumps(doc).replace("</", "<\\/")}</script></div>' for i, (k, _, sub, doc) in enumerate(live))
    return head + note + body


PATTERN_RULES = {
    "ascending": ("Flat top, rising lows. A potential breakout on the upside.",
                  ["Resistance: three or more swing highs within 2% of each other (touched more than twice), at least 12 sessions apart.",
                   "Support: at least three swing lows, each lower than every swing low after it, so the lows keep rising by at least 3%; the trendline joins the first and last of them.",
                   "Converging: the gap between the flat top and the rising line starts 6% to 50% of the price tall and has shrunk to 80% or less of that now; the pattern is 35 to 270 sessions old.",
                   "Closes stay above the rising line (95% of sessions, 3% leeway) and nothing has pushed more than 3% through the top before the latest 10 sessions.",
                   "BREAKOUT: the first close 1% above the top came in the last 10 sessions and still holds. SETUP: close within 4% under the top. FORMING: within 10% under it.",
                   "Target: the top plus the pattern's widest height."]),
    "descending": ("Flat bottom, falling highs. A potential breakdown on the downside.",
                   ["Support: three or more swing lows within 2% of each other (touched more than twice), at least 12 sessions apart.",
                    "Resistance: at least three swing highs, each higher than every swing high after it, so the highs keep falling by at least 3%; the trendline joins the first and last of them.",
                    "Converging: the gap starts 6% to 50% of the price tall and has shrunk to 80% or less of that now; the pattern is 35 to 270 sessions old.",
                    "Closes stay below the falling line (95% of sessions, 3% leeway) and nothing has dropped more than 3% through the bottom before the latest 10 sessions.",
                    "BREAKDOWN: the first close 1% below the bottom came in the last 10 sessions and still holds. SETUP: close within 4% above the bottom. FORMING: within 10% above it.",
                    "Target: the bottom minus the pattern's widest height."]),
    "rectangle": ("A clean, defined range: flat top and flat bottom.",
                  ["Resistance and support must each be touched more than twice: three or more swing points within 2% of their level, at least 12 sessions apart, seven or more touches in all.",
                   "The range is 7% to 40% of the price and 35 to 270 sessions old; at least 90% of closes sit inside it (2% leeway), the average close has not drifted by more than half the range from start to now, and nothing has pushed more than 3% outside it before the latest 10 sessions.",
                   "BREAKOUT or BREAKDOWN: the first close 1% beyond a side came in the last 10 sessions and still holds. AT TOP or AT BOTTOM: within 4% of that side. IN RANGE: anywhere else inside.",
                   "Target: the break level plus (or minus) the range height."]),
}


def _embed(html):
    """A whole tab placed inside another: its own big heading goes, its subtitle and content stay."""
    return re.sub(r"<h2>.*?</h2>", "", html, count=1, flags=re.S)


def range_svg(r):
    """One range as a trade: the candles, the shaded range with its touches numbered, the entry at the boundary, the stop at the middle, the measured-move target, and the break."""
    ch = r["chart"]; o, h, l, c = ch["o"], ch["h"], ch["l"], ch["c"]; lo_i = ch["lo"]; n = len(c)
    w, hh, L_, R_, T_, B_ = 420, 236, 4, 78, 10, 20
    vals = [v for v in h + l if v is not None] + [r["top"], r["bottom"]]
    target_in = abs(r["target"] - r["level"]) <= (max(vals) - min(vals)) * 0.6
    if target_in: vals.append(r["target"])
    lo, hi = min(vals), max(vals); pad = (hi - lo) * .06 or 1; lo -= pad; hi += pad
    X = lambda i: L_ + (w - L_ - R_) * (i - lo_i + .5) / n; Y = lambda v: T_ + (1 - (v - lo) / (hi - lo)) * (hh - T_ - B_)
    bw = max(1.4, (w - L_ - R_) / n * .62)
    x0 = X(r["i0"]); x1 = w - R_
    g = f'<rect x="{x0:.1f}" y="{Y(r["top"]):.1f}" width="{x1 - x0:.1f}" height="{Y(r["bottom"]) - Y(r["top"]):.1f}" fill="color-mix(in srgb,var(--ink) 6%,transparent)"/>'
    for v, col, lab, dash in ((r["top"], "var(--r)", "TOP", ""), (r["bottom"], "var(--g)", "BOTTOM", ""), (r["mid"], "var(--mut)", "STOP" if True else "MID", "3 3")):
        g += f'<line x1="{x0:.1f}" x2="{x1:.1f}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{col}" stroke-width="{1.6 if not dash else 1}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>"
    for v, lab, col in ((r["level"], "ENTRY", "var(--ink)"), (r["mid"], "STOP", "var(--mut)")) + (((r["target"], "TARGET", "var(--ac)"),) if target_in else ()):
        g += f'<text x="{x1 + 4:.1f}" y="{Y(v) + 3:.1f}" fill="{col}" font-size="9" font-family="monospace">{lab} {v:,.0f}</text>'
    if target_in: g += f'<line x1="{x0:.1f}" x2="{x1:.1f}" y1="{Y(r["target"]):.1f}" y2="{Y(r["target"]):.1f}" stroke="var(--ac)" stroke-dasharray="5 3"/>'
    if r["break_idx"] is not None:
        bx = X(r["break_idx"]); g += f'<line x1="{bx:.1f}" x2="{bx:.1f}" y1="{T_}" y2="{hh - B_}" stroke="{"var(--g)" if r["side"] == 1 else "var(--r)"}" stroke-dasharray="3 3" opacity=".8"/>'
    for i in range(n):
        if None in (o[i], h[i], l[i], c[i]): continue
        col = "var(--g)" if c[i] >= o[i] else "var(--r)"; x = X(lo_i + i)
        g += f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(h[i]):.1f}" y2="{Y(l[i]):.1f}" stroke="{col}"/><rect x="{x - bw / 2:.1f}" y="{Y(max(o[i], c[i])):.1f}" width="{bw:.1f}" height="{max(1, abs(Y(o[i]) - Y(c[i]))):.1f}" fill="{col}"/>'
    for k, (i, p) in enumerate(sorted(r["tops"] + r["bottoms"])):
        g += f'<circle cx="{X(i):.1f}" cy="{Y(p):.1f}" r="3.4" fill="none" stroke="var(--ink)" stroke-width="1.2"/><text x="{X(i):.1f}" y="{Y(p) + (-6 if p >= r["mid"] else 12):.1f}" text-anchor="middle" fill="var(--ink)" font-size="8" font-family="monospace">{k + 1}</text>'
    g += f'<text x="{L_ + 2}" y="{hh - 5}" fill="var(--mut)" font-size="9" font-family="monospace">{esc(ch["dates"][0])}</text><text x="{w - R_}" y="{hh - 5}" text-anchor="end" fill="var(--mut)" font-size="9" font-family="monospace">{esc(ch["dates"][-1])}</text>'
    return f'<svg viewBox="0 0 {w} {hh}" class="patsvg" role="img" aria-label="{esc(r["sym"])} range">{g}</svg>'


def tab_ranges(M):
    """Range breakouts: the stricter rectangle, with its trade plan and a replay of every past break as a trade against the existing rectangle scan. Experimental."""
    X = M.get("ranges"); RP = M.get("range_replay")
    head = ('<p>A horizontal range whose breaking boundary has at least three touches (the other side two), spaced apart, each within 12% of the range height of the level, '
            'with the touches alternating between the two sides, the closes crossing the middle at least four times, and no earlier excursion through the boundary. Pure price action: no volume, no delivery. '
            'Each set-up is a trade: entry at the boundary, stop at the middle of the range, the measured-move target, and the prior trend, so a break is read as continuing that trend or reversing it. '
            'The replay below runs every past break as a trade and reports win rate, average win and loss in R (the distance to the stop) and expectancy, beside the same numbers for the old rectangle scan. '
            'The table is ordered by status, then by that replayed expectancy for breaks of the same timeframe and side (split by continuation or reversal of the prior trend where at least 30 trades were replayed), shown in the last column.</p>')

    def replay():
        if not RP: return '<div class="card rempty">The replay has not been run yet (python range_replay.py).</div>'
        G = RP["groups"]; rows = []
        fm = lambda v: "–" if v is None else f"{v:+.1f}R"
        def row(label, g, model_cls=""):
            t = g["variants"].get("mid_trail"); m = g["variants"].get("mid_target")
            if not t or not t.get("n"): return ""
            ce = "pup" if t["exp"] > 0.15 else "pdn" if t["exp"] < -0.15 else ""; me = "" if not m or not m.get("n") else ("pup" if m["exp"] > 0.15 else "pdn" if m["exp"] < -0.15 else "")
            mt = "<td colspan=\"2\"></td>" if not m or not m.get("n") else f'<td>{m["win"]:.0f}%</td><td class="{me}"><b>{m["exp"]:+.2f}R</b></td>'
            return (f'<tr class="{model_cls}"><td class="l">{label}</td><td>{t["n"]}</td><td>{t["win"]:.0f}%</td><td>{fm(t.get("avg_win"))}</td><td>{fm(t.get("avg_loss"))}</td><td class="{ce}"><b>{t["exp"]:+.2f}R</b></td><td>{t["p4"]:.0f}%</td>{mt}</tr>')
        for tf in ("daily", "weekly"):
            for side, word in (("up", "BREAKOUTS"), ("down", "BREAKDOWNS")):
                gn = G.get(f"{tf}|new|{side}")
                if not gn: continue
                rows.append(f'<tr class="grp"><td class="l" colspan="9"><b>{tf.upper()} {word}</b></td></tr>')
                rows.append(row("NEW RANGES", gn))
                for label in ("continuation", "reversal"):
                    gg = G.get(f"{tf}|new|{side}|{label}")
                    if gg and gg["variants"].get("mid_trail", {}).get("n", 0) >= 8: rows.append(row(f"&nbsp;&nbsp;↳ {label} of the prior trend", gg))
                go = G.get(f"{tf}|old|{side}")
                if go: rows.append(row("OLD RECTANGLE (existing tab)", go, "mut"))
        big = [g["variants"]["mid_trail"] for k, g in G.items() if k.count("|") == 2 and "|new|" in k and g["variants"]["mid_trail"].get("n", 0) >= 100]
        verdict = ""
        if big:
            tg = [(k, g["variants"]["mid_target"]) for k, g in G.items() if k.count("|") == 2 and "|new|" in k and g["variants"]["mid_target"].get("n", 0) >= 100]
            bk, bv = max(tg, key=lambda x: x[1]["exp"]) if tg else (None, None)
            best = "" if not bk else f' The best single combination is {bk.split("|")[0]} break{"outs" if bk.endswith("up") else "downs"} taken to the measured move: {bv["exp"]:+.2f}R on {bv["n"]} trades, modest and overlapping.'
            ex = [x["exp"] for x in big]; aw = max(x["avg_win"] or 0 for x in big); p4 = max(x["p4"] for x in big); wr = (min(x["win"] for x in big), max(x["win"] for x in big))
            verdict = (f'<p class="desc"><b>Read:</b> across the {RP["total"]:,} past breaks, the new ranges\' expectancy was between {min(ex):+.2f}R and {max(ex):+.2f}R per trade in every group of 100 or more, with win rates of {wr[0]:.0f}% to {wr[1]:.0f}%, '
                       f'an average win of at most {aw:.1f}R and at most {p4:.0f}% of trades reaching 4R with the trailing exit. That is not the asymmetry the approach relies on.' + best + '</p>')
        t = table([("", "l"), ("BREAKS", ""), ("WIN RATE · TRAIL", ""), ("AVG WIN", ""), ("AVG LOSS", ""), ("EXPECTANCY · TRAIL", ""), ("REACHED 4R", ""), ("WIN RATE · TARGET", ""), ("EXPECTANCY · TARGET", "")], [r for r in rows if r])
        tn = RP.get("trail", {})
        return (f'<div class="ptrt"><b>Replay · every past break as a trade</b>{verdict}{t}'
                f'<div class="mut">Entered at the next session\'s open with the stop at the middle of the range, in R (the distance from entry to the stop). Trail: leave on a close beyond the trailing {tn.get("daily", 20)}-session low or high '
                f'({tn.get("weekly", 8)} weeks on the weekly scan). Target: leave at the measured move. A stop at the far side of the range did no better. Replayed over {RP["sessions"]} sessions to {esc(RP["asof"])}; the same scan times and exits for both rules. '
                'Overlapping trades, one market regime, no costs: a sanity check, not a back-test. The old rectangle finds far fewer breaks, so its rows are noisier.</div></div>')

    if not X: return '<h2>Ranges</h2><div class="card rempty">No range scan is available in this build.</div>' + _fold("HOW RANGES ARE DEFINED AND HOW PAST BREAKS DID", head + replay())
    cls_ = {"BREAKOUT": "up", "BREAKDOWN": "down", "AT TOP": "near", "AT BOTTOM": "near"}
    arrow = {"up": "▲", "down": "▼", "flat": "▬", "none": "–"}

    def redge(r):
        e = r.get("edge")
        if e is None: return '<td class="mut" title="Fewer than 30 past breaks of this kind were replayed">–</td>'
        tip = f'{r["edge_n"]} past {r["tf"]} breaks {"up" if r["side"] > 0 else "down"} ({r["edge_basis"]}) taken as trades, stop at the middle, trailing exit: average R per trade' + ("" if r["status"] in ("BREAKOUT", "BREAKDOWN") else ". Not broken yet: the replay of the break it would make")
        attr = ' class="mut"' if r["status"] not in ("BREAKOUT", "BREAKDOWN") else heat(e * 10, 4)
        return f'<td{attr} title="{esc(tip)}"><b>{f"{e:+.2f}R".replace("-", MINUS)}</b> <span class="mut">{r["edge_n"]}</span></td>'

    def tf_block(tf, XX):
        rows, cards = [], []
        unit = XX["cfg"].unit
        for r in XX["found"]:
            fo = f' <span class="fotag">F&amp;O</span>' if r["fo"] else ""
            prior = f'{arrow[r["prior"]]} {r["prior_ret"]:+.0f}%' if r["prior"] != "none" else "–"
            cont = "" if r["cont"] is None else ' <span class="ptst up">CONTINUES</span>' if r["cont"] else ' <span class="ptst near">REVERSES</span>'
            ext = f'{r["ext_r"]:+.1f}R' if r["status"] in ("BREAKOUT", "BREAKDOWN") else f'{(r["close"] - r["level"]) / r["level"] * 100:+.1f}%'
            rows.append(f'<tr data-fo="{int(r["fo"])}" data-status="{r["status"]}"><td class="l">{stk(r["sym"], M)}{fo}</td><td class="l"><span class="ptst {cls_[r["status"]]}">{r["status"]}</span>{cont}</td><td>{prior}</td>'
                        f'<td>{r["bottom"]:,.0f} – {r["top"]:,.0f} <span class="mut">({r["height_pct"]:.0f}%)</span></td><td>{r["nt"]} / {r["nb"]}</td><td>{r["days"]}</td><td>{r["close"]:,.2f}</td><td>{ext}</td>'
                        f'<td>{r["level"]:,.0f}</td><td>{r["mid"]:,.0f}</td><td>{r["target"]:,.0f} <span class="mut">({(r["target"] / r["level"] - 1) * 100:+.0f}%)</span></td>{redge(r)}</tr>')
            if True:
                cards.append(f'<div class="card shcard" data-fo="{int(r["fo"])}" data-status="{r["status"]}"><div class="shhead"><b>{stk(r["sym"], M)}</b><span class="mut">{r["close"]:,.2f}</span>'
                             f'<span class="ptst {cls_[r["status"]]}">{r["status"]}</span>{cont}<span class="mut shdays">PRIOR {prior}</span></div>'
                             f'<div class="shzones">{r["nt"]} touches on top · {r["nb"]} at the bottom · {r["days"]} {unit} · {r["height_pct"]:.0f}% tall · {r["switches"]} side changes · {r["crossings"]} crossings of the middle · '
                             f'entry {r["level"]:,.0f}, stop {r["mid"]:,.0f}, target {r["target"]:,.0f}</div>{range_svg(r)}</div>')
        tbl = table([("STOCK", "l"), ("STATUS", "l"), ("PRIOR TREND", ""), ("RANGE", ""), ("TOUCHES TOP / BOTTOM", ""), (unit.upper(), ""), ("CLOSE", ""), ("VS ENTRY", ""), ("ENTRY", ""), ("STOP", ""), ("TARGET", ""), ("REPLAY · R PER TRADE", "")], rows, "cashwatch rangetable") if rows else \
            '<div class="card rempty">No stock has a well-defined range with a break or a setup at this timeframe today.</div>'
        return tbl + (f'<h3 class="fuh">CHARTS</h3><div class="shgrid">{"".join(cards)}</div>' if cards else "")

    tfs = [(tf, XX) for tf, XX in X.items()]
    tfbar = '<div class="ptfbar">' + "".join(f'<button class="ptfbtn{" on" if k == 0 else ""}" data-tf="{tf}">{tf.upper()}</button>' for k, (tf, _) in enumerate(tfs)) + "</div>"
    nfo = sum(1 for _, XX in tfs for r in XX["found"] if r["fo"]); ntot = sum(len(XX["found"]) for _, XX in tfs)
    fobar = (f'<div class="fobar"><span class="mut">SHOW</span><div class="urgrp"><button class="fochip fotoggle on" data-fo="all">ALL · {ntot}</button><button class="fochip fotoggle" data-fo="1">F&amp;O ONLY · {nfo}</button></div></div>')
    panes = "".join(f'<div class="ptview" data-tf="{tf}"{"" if k == 0 else " hidden"}>{tf_block(tf, XX)}</div>' for k, (tf, XX) in enumerate(tfs))
    meta = f'<div class="hmeta">As of <b>{tfs[0][1]["asof"]:%d %b %Y}</b> · ' + " · ".join(f'{tf}: {len(XX["found"])} set-ups among {XX["scanned"]} stocks' for tf, XX in tfs) + '</div>'
    return meta + tfbar + fobar + panes + _fold("HOW RANGES ARE DEFINED AND HOW PAST BREAKS DID", head + replay())


def _fold(summary, html):
    """Detail kept out of the way: one line that opens."""
    return f'<details class="ptrules"><summary>{summary}</summary>{html}</details>' if html else ""


SL_LABEL = {("up", "weekly"): "Broke out of a weekly triangle", ("up", "daily"): "Broke out of a daily triangle", ("up", "range"): "Broke out of a range", ("up", "close55"): "New 55-day closing high",
            ("down", "weekly"): "Broke down from a weekly triangle", ("down", "daily"): "Broke down from a daily triangle", ("down", "range"): "Broke down from a range",
            ("down", "rally"): "Rally in a weak stock"}


def tab_shortlist(M):
    """Bullish and bearish names whose strength and a fresh trigger agree (technicals.py), each with a small chart drawn in the browser, and the record of the rule."""
    X = M.get("technicals"); RP = M.get("technical_replay") or {}
    if not X: return '<div class="card rempty">The shortlist needs about a year of price history, so it is not available yet.</div>'
    G, base = RP.get("groups") or {}, RP.get("baseline") or {}

    def rec(key, cut="all", h="60"): return (((G.get(key) or {}).get(cut) or {}).get(h)) or {}

    def record(side, cut):
        """One plain line: what past names on this side did over about three months against the average liquid stock."""
        out = []
        for key, name in ((("up", "names like these"),) if side == "up" else (("rally", "rallies in weak stocks"), ("breakdown", "breakdowns"))):
            r = rec(key, cut)
            if r.get("n", 0) < 15: continue
            cls = "pup" if r["avg"] > 0 else "pdn"
            out.append(f'{name} <b class="{cls}">{pc(r["avg"], 1)}</b> <span class="mut">({r["n"]:,} cases)</span>')
        if not out: return '<span class="mut">Too few past cases to read.</span>' if G else ""
        s = f'Past record, ~3 months on, against the average stock: {" · ".join(out)}.'
        d = [rec("breakdown", cut, h) for h in ("20", "60")]
        return s + (' <b class="warn">Breakdowns here have tended to rebound first: read them as weak, not as shorts.</b>' if side == "down" and any(x.get("n", 0) >= 15 and x["avg"] > 0 for x in d) else "")

    def card(r):
        up = r["side"] == "up"; ago = "today" if r["ago"] == 0 else f'{r["ago"]} session{"" if r["ago"] == 1 else "s"} ago'
        return (f'<li class="slrow" data-s="{esc(r["sym"])}" data-fo="{int(r["fo"])}" data-lv="{r["level"]:.2f}" hidden><div class="sltxt"><div><b>{stk(r["sym"], M)}</b>{" <span class=\"fotag\">F&amp;O</span>" if r["fo"] else ""}</div>'
                f'<div class="slpx">{r["close"]:,.2f} <span class="{"pup" if (r["px1d"] or 0) >= 0 else "pdn"}">{pc(r["px1d"])}</span></div><div class="slwhy {"up" if up else "dn"}">{SL_LABEL[(r["side"], r["kind"])]}</div>'
                f'<div class="mut">{ago} · strength {r["score"]}</div></div><div class="slchart"></div></li>')

    def column(side, title):
        rows = X[side]; nfo = sum(r["fo"] for r in rows)
        body = f'<ol>{"".join(card(r) for r in rows)}</ol><p class="slnone mut" hidden>None today.</p><button type="button" class="slmore" hidden></button>'
        return (f'<section class="slcol {side}"><h3>{title} <span class="slcount" data-all="{len(rows)}" data-fo="{nfo}">{len(rows)}</span></h3>'
                f'<p class="slrec" data-rec="all">{record(side, "all")}</p><p class="slrec" data-rec="fo" hidden>{record(side, "fo")}</p>{body}</section>')

    def chips(side):
        W = [r for r in X["watch"] if r["side"] == side]
        shape = {"ascending": "triangle", "descending": "triangle", "rectangle": "range"}
        return " ".join(f'<span class="ptdchip" data-fo="{int(r["fo"])}">{stk(r["sym"], M)} <span class="mut">{r["tf"]} {shape[r["pattern"]]} · {r["level"]:,.0f} ({pc(r["gap"], 1)} away)</span></span>' for r in W[:12])

    wu, wd = chips("up"), chips("down")
    watch = ('<section class="slwatch"><h3>About to trigger</h3><p class="desc">Not broken yet: strong stocks just under resistance and weak stocks just over support.</p>'
             + (f'<div class="ptdchips"><b class="pup">STRONG</b> {wu}</div>' if wu else "") + (f'<div class="ptdchips"><b class="pdn">WEAK</b> {wd}</div>' if wd else "") + '</section>') if wu or wd else ""

    def cells(key, cut="all"):
        out = ""
        for h in ("20", "60"):
            r = rec(key, cut, h)
            out += (f'<td><b class="slv {"up" if r["avg"] > 0 else "dn"}">{pc(r["avg"], 1)}</b></td><td>{r["right"]:.0f}%</td><td class="mut">{r["n"]:,}</td>' if r.get("n", 0) >= 15 else '<td colspan="3" class="mut">too few</td>')
        return out

    how = ""
    if G and base:
        lines = [("Bullish list", "up", "all"), ("&nbsp;&nbsp;of which weekly triangles", "up_weekly", "all"), ("&nbsp;&nbsp;F&amp;O only", "up", "fo"), ("Bearish list", "bear", "all"), ("&nbsp;&nbsp;rallies in weak stocks", "rally", "all"), ("&nbsp;&nbsp;rallies, F&amp;O only", "rally", "fo"),
                 ("&nbsp;&nbsp;breakdowns", "breakdown", "all"), ("&nbsp;&nbsp;breakdowns, F&amp;O only", "breakdown", "fo"), ("Left out: 55-day closing lows in weak stocks", "lows", "all"), ("Old default: high-delivery breakouts, any stock", "old_up", "all"), ("Old default: high-delivery breakdowns, any stock", "old_down", "all")]
        halves = [("Bullish list", "up"), ("Bearish list", "bear")]
        half = "; ".join(f'{n.lower()} {pc(rec(k, "first")["avg"], 1)} then {pc(rec(k, "second")["avg"], 1)}' for n, k in halves if rec(k, "first").get("n") and rec(k, "second").get("n"))
        how = (table([("", "l"), ("~1 MONTH", ""), ("WENT THE LIST'S WAY", ""), ("CASES", ""), ("~3 MONTHS", ""), ("WENT THE LIST'S WAY", ""), ("CASES", "")],
                     [f'<tr><td class="l">{n}</td>{cells(k, c)}</tr>' for n, k, c in lines], "cashwatch sltable")
               + f'<p>Average move against the average liquid stock of the same day. For scale, {base["20"]["above"]:.0f}% of all stocks beat that average over a month and {base["60"]["above"]:.0f}% over three, because a few big winners lift it. '
                 f'The two halves of the history, over three months: {half}. Measured on {RP["sessions"]} sessions to {esc(RP["asof"])}, including shares since delisted, from the close after the trigger, without costs. '
                 'The rule was chosen on this same history, cases overlap, and it is one market period, so expect less in future. Not investment advice.</p>')
    rules = ('<ul><li><b>Strength</b> (0 to 100) ranks each liquid stock on its 12-month return against Nifty, leaving out the last month, and its distance from its 52-week high.</li>'
             f'<li><b>Bullish:</b> strength {technicals.STRONG} or more, with a first close above every close of the last {technicals.LOOK} sessions or a breakout from a triangle or range.</li>'
             f'<li><b>Bearish:</b> strength {technicals.WEAK} or less, with either a rally (the same upside breaks, which have tended to fade in weak stocks) or a breakdown from a triangle or range.</li>'
             f'<li>A trigger stays for {technicals.FRESH} sessions while the price holds beyond the level (dashed on the chart); rallies in weak stocks stay either way. Weekly triangles lead the bullish list and rallies lead the bearish one, then the strongest or weakest names.</li></ul>')
    nfo = sum(r["fo"] for s in ("up", "down") for r in X[s])
    bar = (f'<div class="fobar"><span class="mut">SHOW</span><div class="urgrp"><button type="button" class="fochip slfo on" data-fo="all">ALL · {len(X["up"]) + len(X["down"])}</button><button type="button" class="fochip slfo" data-fo="1">F&amp;O ONLY · {nfo}</button></div>'
           f'<span class="mut slscan">{X["scanned"]:,} liquid stocks ranked</span></div>')
    return f'<div class="slist">{bar}<div class="slgrid">{column("up", "Bullish")}{column("down", "Bearish")}</div>{watch}{_fold("HOW THE LIST WORKS AND HOW IT HAS DONE", rules + how)}</div>'


def tab_patterns(M):
    P = M.get("patterns") or {}
    head = '<h2>Technicals</h2>'
    note = ('<p>A rule-based reading of the chart, not a forecast. Patterns are found on adjusted prices for the top-1,000 shares that trade at least ₹2 crore a day; the lines are drawn through swing points by a fixed rule, so another analyst may draw them differently. '
            'On simulated random price paths these same rules still find a pattern in about four paths in ten, so a pattern on its own is weak evidence. Not investment advice.</p>')
    cls = {"BREAKOUT": "up", "BREAKDOWN": "down", "SETUP": "near", "AT TOP": "near", "AT BOTTOM": "near", "FORMING": "mut", "IN RANGE": "mut"}
    pretty = {k: t for k, t, _ in patterns_mod.KINDS}

    def ev_badge(r):
        e = r.get("event")
        return "" if not e else '<span class="newcash">New</span>' if e == "NEW" else f'<span class="newcash">Just broke {"out" if r["status"] == "BREAKOUT" else "down"}</span>'

    def dv_badge(r):
        x = r.get("brk_ratio")
        if r["status"] not in ("BREAKOUT", "BREAKDOWN") or x is None or pd.isna(x): return ""
        return (f'<span class="ptst up" title="Delivery on the break session against its own recent average">HIGH DELIVERY {x:.1f}×</span>' if r.get("confirmed")
                else f'<span class="ptst mut" title="Delivery on the break session against its own recent average">DELIVERY {x:.1f}×</span>')

    def group(r): return "BROKE" if r["status"] in ("BREAKOUT", "BREAKDOWN") else "FORMING" if r["status"] in ("FORMING", "IN RANGE") else "NEAR"

    def row_attrs(r): return f'data-status="{group(r)}" data-fo="{1 if r["fo"] else 0}" data-ev="{1 if r.get("event") else 0}" data-conf="{1 if r.get("confirmed") else 0}"'

    def edge_td(r):
        e = r.get("edge")
        if e is None: return '<td class="mut" title="Fewer than 30 past breaks of this kind were replayed, or the row is not at a trigger">–</td>'
        setup = r["status"] not in ("BREAKOUT", "BREAKDOWN")
        tip = f'Past {r["edge_basis"]} breaks of this pattern ({r["edge_n"]}): average move the break\'s way against Nifty after about a month, less the average stock' + (". This row has not broken yet: the edge of the break it would make" if setup else "")
        attr = ' class="mut"' if setup else heat(e, 4)
        return f'<td{attr} title="{esc(tip)}"><b>{pc(e, 1)}</b> <span class="mut">{r["edge_n"]}</span></td>'

    RP = M.get("pattern_replay")

    def replay_html(kind, tf):
        """What past fresh breaks of this pattern went on to do over about one, two and three months (config/pattern_replay.json, run locally): breaks with high delivery on the break session
        first, then all breaks, beside the average stock."""
        if not RP: return ""
        base = RP.get("baseline") or {}; blocks = []
        have = [str(x) for x in (RP.get("horizons") or [20])]
        horizons = [(h, w) for h, w in (("20", "~1 month"), ("40", "~2 months"), ("60", "~3 months")) if h in have]
        for status in (("BREAKOUT",) if kind == "ascending" else ("BREAKDOWN",) if kind == "descending" else ("BREAKOUT", "BREAKDOWN")):
            g = RP["groups"].get(f"{tf}|{kind}|{status}")
            if not g: continue
            word = "breakouts" if status == "BREAKOUT" else "breakdowns"; way = "up" if status == "BREAKOUT" else "down"; rows = []
            for h, label in horizons:
                x = g.get(h); bs = base.get(h)
                if not x: continue
                good = lambda edge: "pup" if (edge > 1 if status == "BREAKOUT" else edge < -1) else "pdn" if (edge < -1 if status == "BREAKOUT" else edge > 1) else ""
                if x["n_conf"] >= 15 and x["avg_conf"] is not None:
                    conf = (f'<td>{x["n_conf"]}</td><td class="{good(x["median_conf"] - (bs["median"] if bs else 0))}"><b>{x["avg_conf"]:+.1f}%</b></td><td class="{good(x["median_conf"] - (bs["median"] if bs else 0))}"><b>{x["median_conf"]:+.1f}%</b></td><td><b>{x["right_conf"]:.0f}%</b></td>')
                else:
                    conf = f'<td>{x["n_conf"]}</td><td colspan="3" class="mut l">too few with that much follow-up to read</td>'
                allb = f'<td class="mut">{x["n"]}</td><td class="mut">{x["avg"]:+.1f}%</td><td class="mut">{x["median"]:+.1f}%</td><td class="mut">{x["right"]:.0f}%</td>' if x["n"] and x["avg"] is not None else '<td colspan="4"></td>'
                avg = f'<td class="mut">{bs["avg"]:+.1f}%</td><td class="mut">{bs["median"]:+.1f}%</td><td class="mut">{bs["up"]:.0f}% up</td>' if bs else '<td colspan="3"></td>'
                rows.append(f'<tr><td class="l">{label}</td>{conf}{allb}{avg}</tr>')
            head_ = [("AFTER THE BREAK", "l"), ("HIGH-DELIVERY BREAKS", ""), ("AVERAGE MOVE VS NIFTY", ""), ("MEDIAN", ""), (f"WENT {way.upper()}", ""), ("ALL BREAKS", ""), ("AVERAGE", ""), ("MEDIAN", ""), (f"WENT {way.upper()}", ""),
                     ("AVERAGE STOCK: AVERAGE", ""), ("MEDIAN", ""), ("UP", "")]
            blocks.append(f'<div class="ptrt"><b>Replay · past {tf} {word} on high delivery</b>{table(head_, rows)}</div>')
        return ('<div class="msum ptreplay">' + "".join(blocks) + f'<div class="mut">High delivery means delivered shares on the break session at least 1.25× their own recent average. Replayed over {RP["sessions"]} sessions to {esc(RP["asof"])}. Each break is counted once, at the moment it would have been visible; '
                'later horizons count only breaks with that much history after them. The average stock is every liquid stock sampled the same way. Overlapping windows, one market regime, no costs: a sanity check, not a forecast.</div></div>') if blocks else ""

    def info(r, unit="sessions"):
        if r["kind"] == "rectangle":
            return (f'Range {r["bottom"]:,.0f} to {r["top"]:,.0f} ({r["height_pct"]:.0f}% tall) · {r["touches_flat"]} touches at the top, {r["touches_line"]} at the bottom · {r["days"]} {unit} · '
                    f'{r["position"]:.0f}% of the way up it · target {r["target"]:,.0f} ({(r["target"] / r["close"] - 1) * 100:+.0f}%) on a break {"up" if r["status"] in ("BREAKOUT", "AT TOP") else "down" if r["status"] in ("BREAKDOWN", "AT BOTTOM") else "either way"}')
        side = "Resistance" if r["kind"] == "ascending" else "Support"
        return (f'{side} {r["level"]:,.0f} ({r["touches_flat"]} touches) · {"rising lows" if r["kind"] == "ascending" else "falling highs"} ({r["touches_line"]} points) · {r["days"]} {unit} · '
                f'{r["height_pct"]:.0f}% tall · target {r["target"]:,.0f} ({(r["target"] / r["close"] - 1) * 100:+.0f}%)')

    def table_for(kind, rows, unit="sessions"):
        if not rows: return '<div class="card rempty">No stock matches these rules today.</div>'
        body = []
        for r in rows:
            lvl = f'{r["bottom"]:,.0f} – {r["top"]:,.0f}' if kind == "rectangle" else f'{r["level"]:,.1f}'
            if kind == "rectangle":                              # the nearer side of the range is the trigger
                dist = min(((r["close"] / r["top"] - 1) * 100, (r["close"] / r["bottom"] - 1) * 100), key=abs)
            else:
                dist = (r["close"] / r["level"] - 1) * 100
            body.append(f'<tr {row_attrs(r)}><td class="l">{stk(r["sym"], M)}{" <span class=\"mut\">F&amp;O</span>" if r["fo"] else ""}</td>'
                        f'<td class="l"><span class="ptst {cls.get(r["status"], "mut")}">{esc(r["status"])}</span> {ev_badge(r)}</td><td>{lvl}</td><td{heat(dist, 8)}>{pc(dist)}</td><td>{r["target"]:,.0f} <span class="mut">({pc((r["target"] / r["close"] - 1) * 100, 0)})</span></td>'
                        f'<td{heat(r["rs3m"], 30)}>{pc(r["rs3m"])}</td><td>{"–" if r["status"] not in ("BREAKOUT", "BREAKDOWN") or pd.isna(r.get("brk_ratio", np.nan)) else f"{r["brk_ratio"]:.2f}×"}</td>{edge_td(r)}</tr>')
        headr = [("STOCK", "l"), ("STATUS", "l"), ("LEVEL" if kind != "rectangle" else "BOTTOM – TOP", ""), ("CLOSE VS TRIGGER", ""), ("TARGET", ""), ("VS NIFTY 3M", ""), ("DELIVERY ON THE BREAK", ""), ("REPLAY EDGE · BREAKS", "")]
        return table(headr, body, "cashwatch ptable")

    def cards_for(kind, tf, rows, named=False):
        """One card per row of the table. The chart itself is drawn in the browser when the card scrolls into view, from the candles the page already holds."""
        out = []
        for r in rows:
            level = f'{r["bottom"]:,.0f} – {r["top"]:,.0f}' if kind == "rectangle" else f'{r["level"]:,.0f}'
            word = "Range" if kind == "rectangle" else "Resistance" if kind == "ascending" else "Support"
            n = r["touches_flat"] + (r["touches_line"] if kind == "rectangle" else 0)
            out.append(f'<div class="card ptc" data-s="{esc(r["sym"])}" data-k="{kind}" data-tf="{tf[0]}" {row_attrs(r)}><div class="ptch"><b>{stk(r["sym"], M)}</b><span class="mut">{r["close"]:,.2f}</span><span class="{"pup" if r["px1d"] >= 0 else "pdn"}">{pc(r["px1d"])}</span>'
                       f'<span class="ptcs">{ev_badge(r)}<span class="ptst {cls.get(r["status"], "mut")}">{esc(r["status"])}</span></span></div>{f"<div class=\"ptkind\">{pretty[kind].capitalize()} · {tf} chart</div>" if named else ""}<div class="ptcc"></div>'
                       f'<div class="ptci" title="{esc(info(r, P[tf]["cfg"].unit))}">{word} <b>{level}</b> · {n} touches · target <b>{r["target"]:,.0f}</b> ({(r["target"] / r["close"] - 1) * 100:+.0f}%)'.replace("(-", f"({MINUS}")
                       + (f' · <b class="pup">{r["brk_ratio"]:.1f}× delivery</b>' if r.get("confirmed") else "") + '</div></div>')
        legend = ('<div class="shlegend"><i class="shln" style="border-color:var(--r)"></i>Resistance <i class="shln" style="border-color:var(--g)"></i>Support <i class="shln" style="border-color:var(--ac);border-top-style:dashed"></i>Target '
                  f'<i class="shln a"></i>{"50-day" if tf == "daily" else "10-week"} average <span class="mut">· circles are the swing points; the bars below are delivered shares</span></div>')
        return "".join(out) if named else f'<div class="ptcgrid">{"".join(out)}</div>{legend}'

    TF = [("daily", "DAILY"), ("weekly", "WEEKLY")]

    def new_today():
        """(how many, html): every pattern that broke or first appeared at the latest session, from every kind and both timeframes, with its chart; then breaks of the last week and today's shortlist arrivals."""
        every = [(k, tf, r) for tf, _ in TF if P.get(tf) for k, _, _ in patterns_mod.KINDS for r in P[tf]["found"][k]]
        rank = {"BROKE": 0, "NEAR": 1, "FORMING": 2}
        new = sorted(((k, tf, r) for k, tf, r in every if r.get("event")), key=lambda x: (rank[group(x[2])], not x[2].get("confirmed"), -(x[2].get("conv") or 0), x[2]["sym"]))
        live = P.get("daily") or P.get("weekly"); compared = any(P[tf].get("compared") for tf, _ in TF if P.get(tf)); body = ""
        if new:
            n = {g: sum(group(r) == g for _, _, r in new) for g in rank}
            chips = "".join(f'<button type="button" class="ptchip{" on" if k == "ALL" else ""}" data-st="{k}">{lab} {c}</button>' for k, lab, c in (("ALL", "ALL", len(new)), ("BROKE", "JUST BROKE", n["BROKE"]), ("NEAR", "NEW, AT THE TRIGGER", n["NEAR"]), ("FORMING", "NEW, SETTING UP", n["FORMING"])) if c)
            body = (f'<div class="ptview"><div class="ptchips">{chips}<button type="button" class="ptchip" data-fo="1">F&amp;O ONLY</button></div><div data-view="charts"><div class="ptcgrid">{"".join(cards_for(k, tf, [r], named=True) for k, tf, r in new)}</div></div>'
                    '<p class="ptnone mut" hidden>No stock matches these filters today.</p></div>')
        elif live: body = f'<div class="card rempty">{"No pattern broke or first appeared" if compared else "There is no earlier session to compare with, so nothing can be marked new"} on {live["asof"]:%d %b}.</div>'
        chip = lambda sym, why: f'<span class="ptdchip">{stk(sym, M)} <span class="mut">{why}</span></span>'
        recent = sorted(((M["T"] - r["daily"]["brk"], k, tf, r) for k, tf, r in every if not r.get("event") and r["status"] in ("BREAKOUT", "BREAKDOWN") and (r.get("daily") or {}).get("brk") is not None and 1 <= M["T"] - r["daily"]["brk"] <= 5), key=lambda x: (x[0], x[3]["sym"]))
        for side, lab in (("BREAKOUT", "Broke out in the five sessions before"), ("BREAKDOWN", "Broke down in the five sessions before")):
            rows = [x for x in recent if x[3]["status"] == side]
            if rows: body += f'<div class="newrecent"><b>{lab}</b><div class="ptdchips">{" ".join(chip(r["sym"], f"{pretty[k].lower()}, {tf} · {ago} session{"" if ago == 1 else "s"} ago") for ago, k, tf, r in rows)}</div></div>'
        X = M.get("technicals") or {}; shown = {r["sym"] for _, _, r in new}
        for side, lab in (("up", "Also new on the bullish shortlist"), ("down", "Also new on the bearish shortlist")):
            rows = [r for r in X.get(side, []) if r["ago"] == 0 and r["sym"] not in shown]
            if rows: body += f'<div class="newrecent"><b>{lab}</b><div class="ptdchips">{" ".join(chip(r["sym"], SL_LABEL[(r["side"], r["kind"])].lower()) for r in rows)}</div></div>'
        intro = '<p class="desc">Everything that changed at the latest session: patterns that just broke, and patterns that were not there the session before. Breaks come first, then the ones on high delivery.</p>'
        return len(new), intro + body

    def pane(kind, tf, XX):
        rows = XX["found"][kind]; unit = XX["cfg"].unit
        n = {g: sum(1 for r in rows if group(r) == g) for g in ("BROKE", "NEAR", "FORMING")}; n_conf = sum(1 for r in rows if r.get("confirmed"))
        st = [("ALL", "ALL", len(rows)), ("BROKE", "BROKE OUT" if kind == "ascending" else "BROKE DOWN" if kind == "descending" else "BROKE", n["BROKE"]), ("CONF", "ON HIGH DELIVERY", n_conf), ("NEAR", "AT THE TRIGGER", n["NEAR"]), ("FORMING", "SETTING UP", n["FORMING"])]
        n_ev = sum(1 for r in rows if r.get("event"))
        chips = ('<div class="ptchips">' + "".join(f'<button type="button" class="ptchip{" on" if k == "ALL" else ""}" data-st="{k}">{lab} {c}</button>' for k, lab, c in st if c)
                 + (f'<button type="button" class="ptchip" data-ev="1">NEW TODAY {n_ev}</button>' if n_ev else "")
                 + '<button type="button" class="ptchip" data-fo="1">F&amp;O ONLY</button>'
                 '<span class="ptmode"><button type="button" class="ptchip on" data-mode="charts">CHARTS</button><button type="button" class="ptchip" data-mode="table">TABLE</button></span></div>') if rows else ""
        order = '<p>Breaks come first, then setups at the trigger, then the rest. Within each, by the replay edge: how far past breaks of the same kind moved their way against Nifty in about a month, less the average stock (at least 30 replayed; the small number is how many).</p>'
        return (f'{chips}' + (f'<div data-view="charts">{cards_for(kind, tf, rows)}</div><div data-view="table" hidden>{table_for(kind, rows, unit)}</div><p class="ptnone mut" hidden>No stock matches these filters today.</p>' if rows else table_for(kind, rows, unit))
                + _fold(f"HOW PAST {tf.upper()} BREAKS DID, AND THE ORDER", order + replay_html(kind, tf)))

    subs, views = [], ""
    for i, (kind, title, _) in enumerate(patterns_mod.KINDS if P else []):
        desc, rules = PATTERN_RULES[kind]
        have = [(tf, lbl) for tf, lbl in TF if P.get(tf)]
        weekly_note = (f'<li>Weekly candles: the same rules, counted in weeks. A swing point beats {patterns_mod.WEEKLY.k} weeks either side, a flat level\'s first and last touch are at least {patterns_mod.WEEKLY.gap} weeks apart, '
                       f'the pattern is {patterns_mod.WEEKLY.min_bars} to {patterns_mod.WEEKLY.max_bars} weeks old, and a break stays fresh for {patterns_mod.WEEKLY.recent} weeks. Every percentage in the rules is unchanged. The week in progress is the last candle.</li>')
        rule_html = _fold("HOW THIS PATTERN IS DEFINED", note + '<ul>' + "".join(f'<li>{esc(x)}</li>' for x in rules) + weekly_note + '</ul>')
        tfbar = '<div class="ptfbar">' + "".join(f'<button type="button" class="ptfbtn{" on" if j == 0 else ""}" data-tf="{tf}">{lbl}</button>' for j, (tf, lbl) in enumerate(have)) + '</div>'
        panes = "".join(f'<div class="ptview" data-tf="{tf}"{"" if j == 0 else " hidden"}>{pane(kind, tf, P[tf])}</div>' for j, (tf, _) in enumerate(have))
        views += f'<div class="subview" data-sub="{kind}"{"" if i == 0 else " hidden"}><p class="desc">{esc(desc)}</p>{tfbar}{panes}{rule_html}</div>'
        subs.append((kind, title))
    subs.append(("ranges", "RANGES")); first = not views
    views += f'<div class="subview" data-sub="ranges"{"" if first else " hidden"}>{_embed(tab_ranges(M))}</div>'
    gap = "" if P else '<div class="card rempty">Pattern scans need about 120 sessions of history, so the triangle and rectangle views are not available yet.</div>'
    live = P.get("daily") or P.get("weekly")
    meta = '<div class="subl">Breakouts, breakdowns and bases worth a look' + (f', as of {live["asof"]:%d %b %Y}' if live else "") + '</div>'
    n_new, new_html = new_today() if P else (0, gap)
    return (head + meta + _subtabs([("new", f"NEW TODAY&nbsp;{n_new}" if n_new else "NEW TODAY"), ("shortlist", "SHORTLIST"), ("patterns", "ALL PATTERNS"), ("bases", "BREAKOUT BASES"), ("shorts", "SHORT IDEAS")])
            + f'<div class="subview" data-sub="new">{new_html}</div><div class="subview" data-sub="shortlist" hidden>{tab_shortlist(M)}</div>'
              f'<div class="subview" data-sub="patterns" hidden>{gap}{_subtabs(subs)}{views}</div>'
              f'<div class="subview" data-sub="bases" hidden><div id="p-bases">{_embed(tab_breakout_bases(M))}</div></div>'
              f'<div class="subview" data-sub="shorts" hidden>{_embed(tab_shorts(M))}</div>')


def tab_calls(M):
    return tab_call_library(M)                                # Upcoming Results now lives under Catalysts


def render(M, asof_text):
    M["hist_label"] = f"{max(1, round(M['N'] / 252))}Y"
    sj = stocks_json(M); sj["today"] = today_data(M); sj["water"] = M.get("water"); sj["air"] = M.get("airlines")
    data = json.dumps(sj, separators=(",", ":"))
    choices = universe_choices(M)
    def views(fn):
        return "".join(f'<div class="uview" data-u="{k}"{("" if i == 0 else " hidden")}>{fn(M, allowed=M["memberships"][k])}</div>' for i, (k, _) in enumerate(choices))
    archived = ARCHIVED_TABS                                   # tabs kept in the code but not shown or built; see README to bring one back
    candidates = [("today", "TODAY", lambda: tab_today(M)), ("stocks", "STOCKS", lambda: tab_stocks(M)), ("high52", "52W HIGHS", lambda: tab_52w_highs(M)),
                  ("signals", "SIGNAL CONFLUENCE", lambda: views(tab_signal_confluence)), ("patterns", "TECHNICALS", lambda: tab_patterns(M)),
                  ("cash", "ACCUMULATION", lambda: tab_cash_accumulation(M)), ("calls", "CALL LIBRARY", lambda: tab_calls(M)),
                  ("exchange", "EXCHANGE TRACKER", lambda: tab_exchange(M)), ("credit", "PEER RADAR", lambda: tab_credit(M)),
                  ("alt", "ALTERNATIVES", lambda: tab_alt_data(M)), ("catalysts", "CATALYSTS", lambda: tab_catalysts(M)), ("timeline", "TIMELINE", lambda: tab_timeline(M))]
    M["_ntabs"] = len([c for c in candidates if c[0] not in archived])
    panels = [(k, lbl, build()) for k, lbl, build in candidates if k not in archived]
    nav = "".join(f'<button class="tab{" on" if i == 0 else ""}" data-t="{k}"{" title=\"Experimental\"" if k == "alt" else ""}>{tab_icon(k)}<span>{lbl.replace(" TRACKER", "<em> TRACKER</em>")}</span></button>' for i, (k, lbl, _) in enumerate(panels)) + f'<button type="button" id="moretabs" aria-expanded="false">{tab_icon("more")}<span>MORE</span></button>'
    LAZY_PANELS = ("patterns", "calls", "high52", "exchange", "timeline", "catalysts")          # held as inert text until their tab is first opened: most of the page's HTML, none of it in the DOM at start
    lazy = lazy_panel
    body = "".join(f'<section class="panel" id="p-{k}"{"" if i == 0 else " hidden"}{" data-lazy=\"1\"" if k in LAZY_PANELS and i else ""}>{lazy(k, tuck(h)) if k in LAZY_PANELS and i else tuck(h)}</section>' for i, (k, _, h) in enumerate(panels))
    head = (f'<header><div class="brand">THE DAILY TAPE</div><div class="headright"><div class="meta">{asof_text}</div>{keyboard.BUTTON}{theme.BUTTON}</div></header>{keyboard.DIALOG}')
    names = {k: lbl for k, lbl, _ in candidates}
    off = [names[k] for k in ("calls", "credit", "timeline", "signals") if k in archived and k in names]
    off_note = (f'<div class="offtabs"><b>SWITCHED-OFF TABS</b> {" · ".join(o.title() for o in off)}. These tabs can be enabled if needed.</div>' if off else "")
    foot = off_note + f'<footer>{M["N"]} sessions since {M["dates"][0]:%d %b %Y} · top 1,000 NSE shares · NSE and BSE delivery. Splits, bonuses and demergers are detected and adjusted automatically (prices, averages and delivered shares are all on today\'s share basis). Delivery % is shown for reference and never used to rank.</footer>'
    return (HTML.replace("%%THEME%%", theme.HEAD_JS).replace("%%CSS%%", theme.css() + CSS + keyboard.CSS).replace("%%HEAD%%", head).replace("%%NAV%%", nav).replace("%%BODY%%", body + foot)
            .replace("%%DATA%%", data.replace("</", "<\\/")).replace("%%JS%%", JS + keyboard.JS).replace("%%TITLE%%", f"The Daily Tape · {M['dates'][-1]:%d %b %Y}"))


HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0a0a0a"><script>%%THEME%%</script><title>%%TITLE%%</title><style>%%CSS%%</style></head><body>%%HEAD%%<nav class="tabs">%%NAV%%</nav><main>%%BODY%%</main>
<script id="data" type="application/json">%%DATA%%</script><script>%%JS%%</script></body></html>"""

CSS = r"""
:root{
--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--mono:var(--sans);box-sizing:border-box;
padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
*,*::before,*::after{box-sizing:inherit}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:13px;line-height:1.35}
header{display:flex;justify-content:space-between;gap:12px;align-items:center;padding:10px 18px 8px;border-bottom:1px solid var(--line)}
.brand{font-weight:800;letter-spacing:.11em;font-size:16px;white-space:nowrap}.headright{display:flex;align-items:center;gap:12px}.meta{font-family:var(--mono);font-size:10.5px;text-align:right}.mut{color:var(--mut)}
#universe{font:700 11px var(--sans);letter-spacing:.05em;background:var(--ink);color:var(--on);border:0;padding:7px 9px;max-width:220px}
.tabs{display:flex;gap:3px;padding:5px 14px;border-bottom:1px solid var(--line);overflow-x:auto;position:sticky;top:env(safe-area-inset-top,0px);background:var(--bg);z-index:5}
.tab{font:600 11px var(--sans);letter-spacing:.08em;color:var(--mut);background:none;border:0;padding:8px 12px;cursor:pointer;white-space:nowrap}
.tab.on{background:var(--ink);color:var(--on)}.tab:focus-visible,.seg:focus-visible,#mx:focus-visible{outline:2px solid var(--am);outline-offset:2px}
main{max-width:1500px;margin:0 auto;padding:4px 16px 40px}.offtabs{margin:28px 0 0;padding:10px 12px;border-top:1px solid var(--line);color:var(--mut);font-size:11.5px;letter-spacing:.02em}.offtabs b{color:var(--ink);font-size:10.5px;letter-spacing:.1em;margin-right:6px}
h2{font-size:23px;line-height:1.1;margin:20px 0 4px;font-weight:800;letter-spacing:-.01em}h2 .sub,.subl{font:600 11px var(--sans);letter-spacing:.1em;color:var(--mut);margin-left:8px}.subl{margin:0 0 8px}
.desc{color:var(--mut);font-size:13px;line-height:1.45;max-width:1100px;margin:4px 0 11px}.desc b{color:var(--ink)}
.card,.tw{background:var(--panel);border-top:3px solid var(--ink)}.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}.card .tw{border-top:0}
table{border-collapse:collapse;width:100%;font-family:var(--mono);font-size:12.5px}
th{font:600 10.5px var(--sans);letter-spacing:.08em;color:var(--mut);text-align:right;padding:11px 8px 8px;white-space:nowrap;border-bottom:2px solid var(--line)}
td{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line)}th.l,td.l{text-align:left}th.mut,td.mut{color:var(--mut)}
td.l a.stk,td.l span{font-weight:700;letter-spacing:.02em}.stk{cursor:pointer;color:var(--ink);text-decoration:none}.stk:hover{text-decoration:underline}
.warn{color:var(--am);font-size:12px}.bar{display:inline-block;height:12px;background:var(--ink);border-radius:3px;vertical-align:middle;margin-right:10px}.bv{display:inline-block;min-width:56px}
.pb{display:inline-block;min-width:44px;padding:6px 8px;border-radius:3px;color:var(--ink);background:var(--raise);text-align:center}
.rsig{display:inline-block;padding:5px 8px;background:var(--am);color:var(--on);font:700 11px var(--sans);letter-spacing:.06em}.rhit{background:color-mix(in srgb,var(--am) 20%,transparent);color:var(--ac)}.src{color:var(--ink)}.rempty{padding:22px;color:var(--mut)}
.resultmark{display:inline-grid!important;place-items:center;min-width:17px;height:17px;padding:0 4px;border-radius:9px;background:var(--am);color:var(--on)!important;font:800 9px var(--sans)!important;vertical-align:2px;cursor:help}
.setupstate{display:inline-block;padding:4px 7px;font:800 9px var(--sans);letter-spacing:.07em;white-space:nowrap}.setupstate.active{background:var(--g);color:var(--on)}.setupstate.cool{border:1px solid var(--am);color:var(--ac)}.cashwatch td b{color:var(--g)}
.cashsub{margin:18px 0 7px;font:800 11px var(--sans);letter-spacing:.1em}.cashsub.track{color:var(--ac);margin-top:26px}
.cashwatch tr.cashnew td{background:color-mix(in srgb,var(--am) 8%,transparent)}.cashwatch tr.cashnew td:first-child{box-shadow:inset 4px 0 var(--am)}.newcash{display:inline-block;margin-left:5px;padding:3px 5px;background:var(--am);color:var(--on);font:800 8px var(--sans);letter-spacing:.06em;vertical-align:1px}
.signalsub{margin:22px 0 3px;font:800 12px var(--sans);letter-spacing:.08em}.signals td{padding-top:7px;padding-bottom:7px}.signals td:nth-child(7),.signals td:nth-child(8){font-size:11px}
.h52tabs,.h52caps{display:flex;width:max-content;border:1px solid var(--line2);margin:13px 0 12px}.h52tab,.h52cap{border:0;background:var(--inset);color:var(--mut);padding:8px 17px;font:800 10px var(--sans);letter-spacing:.08em;cursor:pointer}.h52tab.on,.h52cap.on{background:var(--ink);color:var(--on)}.h52grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px}.h52card{min-width:0;background:var(--panel);border-top:3px solid var(--g);padding:10px}.h52card[hidden]{display:none}.h52head{display:flex;justify-content:space-between;gap:8px;align-items:center}.h52head h3{margin:0;font-size:16px}.h52head>b{font:700 10px var(--mono);white-space:nowrap}.h52svg{display:block;width:100%;height:auto;margin-top:5px;background:var(--inset)}.h52svg line{stroke:var(--line2)}.h52price,.h52ma{fill:none;stroke-linecap:round;stroke-linejoin:round}.h52price{stroke:var(--ink);stroke-width:2}.h52ma{stroke-width:1.2;opacity:.9}.h52ma.ma50{stroke:var(--am)}.h52ma.ma100{stroke:var(--vio)}.h52ma.ma200{stroke:var(--yel)}.h52bar{fill:var(--slate);opacity:.56}.h52bar.hot{fill:var(--blue);opacity:.95}.h52meta{display:grid;grid-template-columns:repeat(4,1fr);gap:5px;border-top:1px solid var(--line);padding-top:7px}.h52meta span{font:700 8px var(--sans);letter-spacing:.06em;color:var(--mut)}.h52meta b{display:block;color:var(--ink);font:700 10px var(--mono);margin-top:2px}.h52legend{margin-top:7px;color:var(--mut);font:8px var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.h52legend i{display:inline-block;width:13px;border-top:2px solid var(--ink);margin:0 3px 2px 5px}.h52legend i.m50{border-color:var(--am)}.h52legend i.m100{border-color:var(--vio)}.h52legend i.m200{border-color:var(--yel)}
.basefilters{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:13px 0 10px}.basefilter{display:flex;align-items:center;gap:7px;border:1px solid var(--line2);background:var(--inset);color:var(--mut);padding:8px 10px;font:800 9px var(--sans);letter-spacing:.07em;cursor:pointer}.basefilter i{width:8px;height:8px;border:1px solid var(--line2);background:transparent}.basefilter.on{color:var(--ink);border-color:var(--line2)}.basefilter.on i{background:var(--g);border-color:var(--g);box-shadow:0 0 0 2px color-mix(in srgb,var(--g) 14%,transparent)}.basefilter:focus-visible{outline:2px solid var(--am);outline-offset:2px}.basecount{margin-left:auto;color:var(--mut);font:700 10px var(--mono);white-space:nowrap}
.exheadline{display:flex;gap:28px;margin:12px 0 14px}.exheadline div{display:flex;flex-direction:column}.exheadline span{font:700 9px var(--sans);letter-spacing:.1em;color:var(--mut)}.exheadline b{font:700 17px var(--mono)}
.exstatus{display:inline-block;margin:0 0 9px;padding:5px 8px;border:1px solid var(--line2);color:var(--ink2);font:700 9px var(--mono);letter-spacing:.04em}
.exswitch{display:flex;width:max-content;border:1px solid var(--line2);margin:13px 0 12px}.exswitchbtn{border:0;background:var(--inset);color:var(--mut);padding:8px 20px;font:800 10px var(--sans);letter-spacing:.08em;cursor:pointer}.exswitchbtn.on{background:var(--ink);color:var(--on)}
.excard{padding:0;margin-bottom:12px;overflow:hidden}.excard .ch{display:flex;justify-content:flex-start;align-items:center;gap:18px;min-height:42px;padding:10px 12px 8px;background:var(--inset);border-bottom:1px solid var(--line);overflow:hidden}.excard .ch>*{white-space:nowrap}.excard .ct{flex:0 0 auto;font-size:13px;line-height:1;font-weight:800;letter-spacing:.035em}.excard .ch>span:last-child{min-width:0;overflow:hidden;text-overflow:ellipsis;font-size:10px}.exsvg{width:100%;height:auto;display:block;background:linear-gradient(180deg,var(--inset) 0%,var(--inset) 100%)}.exsvg text{fill:var(--mut);font:10px var(--mono)}.exsvg line{stroke:var(--line)}
.exarea{fill:url(#turnoverFill)}.exto{fill:none;stroke:var(--blue);stroke-width:2.7;filter:drop-shadow(0 0 3px color-mix(in srgb,var(--blue) 35%,transparent))}.expx{fill:none;stroke:var(--am);stroke-width:2.7;filter:drop-shadow(0 0 3px color-mix(in srgb,var(--am) 25%,transparent))}.exgridline{stroke:var(--line)!important;stroke-width:1}.exaxis{fill:var(--blue)!important}.exaxis.price{fill:var(--am)!important}.exkey{display:inline-block;width:17px;border-top:2px solid;margin:0 5px 2px 12px}.exkey.to{border-color:var(--blue)}.exkey.px{border-color:var(--am)}
.exlayout{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;align-items:stretch}.exlayout>*{min-width:0}.exlayout>.excard{height:100%;margin-bottom:0}.exranges{display:flex;gap:5px;padding:0 18px 10px;flex-wrap:wrap}.exrangesbelow{grid-column:1;padding:0;align-self:start}.exrbtn{border:1px solid var(--line);background:transparent;color:var(--mut);font:800 9px var(--sans);letter-spacing:.08em;padding:6px 10px;cursor:pointer}.exrbtn:hover{color:var(--ink);border-color:var(--mut)}.exrbtn.on{background:var(--am);border-color:var(--am);color:var(--on)}.exbar{fill:var(--blue);transition:opacity .12s}.exbar:hover,.exbar:focus{opacity:.72;stroke:var(--ink);stroke-width:1;outline:none}.exbar.month{fill:var(--blue)}.exbar.latest{fill:var(--am)}.exbargrid{stroke:var(--line)!important;stroke-width:1}.excompare{fill:var(--ink)!important;font-weight:800;letter-spacing:.04em}.excompare.up{fill:var(--g)!important}.excompare.down{fill:var(--r)!important}.monthtag{fill:var(--ink)!important;font-weight:700}.exbarhover{display:none;fill:var(--ink)!important;font-weight:800;paint-order:stroke;stroke:var(--inset);stroke-width:4px;stroke-linejoin:round;pointer-events:none}.exbaritem:hover .exbarhover,.exbaritem:focus-within .exbarhover{display:block}.excomment{margin:0 0 12px;padding:15px 16px;background:var(--inset);border-left:4px solid var(--am)}.excomment h3{margin:0 0 8px;font:800 10px var(--sans);letter-spacing:.11em}.excomment ul{margin:0 0 10px;padding-left:20px}.excomment li{margin:6px 0}.excomment a{font:700 9px var(--sans);letter-spacing:.08em;color:var(--am)}
@media(max-width:1100px){.exlayout{grid-template-columns:1fr 1fr}.subtabs{max-width:100%;overflow-x:auto}.exmain{grid-column:1/-1}}@media(max-width:700px){.exlayout{grid-template-columns:1fr}.exmain{grid-column:auto}.exheadline{gap:16px;flex-wrap:wrap}}
.segs{display:flex;gap:0;margin:0 0 16px;border:2px solid var(--ink);width:max-content;max-width:100%;overflow-x:auto}.seg{font:600 15px var(--sans);color:var(--ink);background:none;border:0;padding:12px 22px;cursor:pointer;white-space:nowrap}.seg.on{background:var(--ink);color:var(--on)}
.hz{display:grid;grid-template-columns:1fr 1fr;gap:20px}.ch{display:flex;justify-content:space-between;padding:20px 18px 6px}.ct{font-size:22px;font-weight:700}.g{color:var(--g)}.r{color:var(--r)}
table.rel td,table.rel th{padding:11px 12px}tr.newrow td.tk{box-shadow:inset 5px 0 var(--r)}span.strong.g a{color:var(--g)}span.strong.r a{color:var(--r)}
.atrow{display:flex;gap:26px;padding:22px 20px;border-bottom:1px solid var(--line)}.atn{min-width:96px}.big{font:700 44px var(--mono);line-height:1}.chips{display:flex;flex-wrap:wrap;gap:10px;align-content:flex-start}
.atrow.off .big{color:var(--mut)}.atrow.off .chips{align-self:center}
.chip{font:700 17px var(--mono);padding:9px 14px;background:var(--raise);border-radius:3px;border:2px solid transparent}.chip.u{color:var(--g)}.chip.d{color:var(--r)}.chip a{color:inherit;text-decoration:none}
.chip.cr{border-color:var(--r)}.chip.u.cr{border-color:var(--g)}.chip.nw a{text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:5px}
table.ca td.note{white-space:normal;min-width:340px;max-width:560px;color:var(--ink2);font-family:var(--sans);font-size:14px}tr.rv td{background:color-mix(in srgb,var(--am) 8%,transparent)}tr.rv td b{color:var(--am)}tr.ok td b{color:var(--g)}
#modal{position:fixed;inset:0;background:var(--shade);z-index:20;display:flex;align-items:center;justify-content:center;padding:14px}.mbox{background:var(--inset);border:1px solid var(--line2);width:min(1040px,100%);max-height:100%;overflow:auto;padding:16px 18px;position:relative}
#mx{position:absolute;right:10px;top:6px;font-size:30px;color:var(--mut);background:none;border:0;cursor:pointer}#mh{font:600 15px var(--mono);margin:0 40px 8px 0}#mh b{font-size:22px;font-family:var(--sans)}#mc{width:100%;height:auto;display:block}#ml{font:12px var(--mono);color:var(--mut);margin-top:8px;display:flex;flex-wrap:wrap;gap:4px 16px}
#ml i{display:inline-block;width:18px;border-top:2px solid;vertical-align:middle;margin-right:5px}
.sx{position:relative;margin-top:10px;padding-top:40px}.sl{position:absolute;right:0;top:0;z-index:4;display:flex;gap:6px;width:390px;padding:0}
#q{flex:1;min-width:0;font:600 12px var(--mono);background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:8px 9px;border-radius:3px}#q:focus{outline:2px solid var(--am)}
#sort,#thr{font:600 11px var(--sans);background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:6px 7px;border-radius:3px}#sort{width:175px}
#list{display:none;position:absolute;right:0;top:38px;width:390px;max-height:55vh;overflow:auto;background:var(--panel);border:1px solid var(--line2);box-shadow:0 12px 30px var(--shadow)}.sl:focus-within #list{display:block}.li{display:grid;grid-template-columns:1fr auto auto;gap:10px;padding:7px 10px;border-bottom:1px solid var(--line);cursor:pointer;font-family:var(--mono);font-size:12px;align-items:center}
.li:hover{background:var(--raise)}.li.on{background:var(--raise);box-shadow:inset 4px 0 var(--ink)}.li b{letter-spacing:.02em}.li span{min-width:52px;text-align:right}
.sr{min-width:0}#sh{background:var(--panel);border-top:3px solid var(--ink);padding:10px 13px 9px}.hd1{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 11px}.hd1 b{font-size:23px;letter-spacing:.01em}.hd1 .px{font:700 18px var(--mono)}
.chips2{display:flex;flex-wrap:wrap;gap:5px 17px;margin-top:7px;font:11px var(--mono)}.chips2 div span{display:block;color:var(--mut);font:600 9px var(--sans);letter-spacing:.08em;margin-bottom:1px}
.rsrow{display:flex;flex-wrap:wrap;gap:5px 14px;margin-top:7px;padding-top:7px;border-top:1px solid var(--line);font:11px var(--mono)}.rsrow span{color:var(--mut)}
.rb{display:flex;align-items:center;gap:7px;flex-wrap:wrap;padding:7px 0 6px;font:600 10px var(--sans);letter-spacing:.08em}.rb .seg{padding:5px 10px;font-size:11px;border:1px solid var(--line2)}
.rb .mab{padding:5px 8px}.rb .mab.on{background:var(--am);border-color:var(--am);color:var(--on)}.rb .mab:disabled{opacity:.28;cursor:not-allowed}.malabel{margin-left:12px}
#chartbox{padding-top:6px}.chartgrid{display:grid;grid-template-columns:minmax(0,2fr) minmax(250px,1fr);gap:10px}.charts{min-width:0}.chartcard{background:var(--panel);padding:3px 4px 1px;margin-bottom:8px}.chartcard svg{display:block;width:100%;touch-action:pan-y}
#insights{background:var(--panel);border-top:3px solid var(--ink);padding:12px;align-self:start}.ititle{font:800 12px var(--sans);letter-spacing:.1em;margin-bottom:9px}.resultbox{background:color-mix(in srgb,var(--am) 15%,transparent);border-left:3px solid var(--am);padding:10px;margin-bottom:12px}.resultbox b{display:block;color:var(--ac)}.ievent{padding:9px 6px;border-top:1px solid var(--line);font:11px var(--mono);white-space:nowrap}.ievent.cashbuy{background:color-mix(in srgb,var(--g) 13%,transparent);box-shadow:inset 3px 0 var(--g);color:var(--ink)}.ievent.cashsell{background:color-mix(in srgb,var(--r) 13%,transparent);box-shadow:inset 3px 0 var(--r);color:var(--ink)}.ievent .idate{display:inline-block;color:var(--mut);margin-right:7px;white-space:nowrap}.itag{display:inline-block;font:800 9px var(--sans);letter-spacing:.06em;padding:3px 5px;margin-right:6px;background:var(--raise)}.itag.del{color:var(--ink)}.itag.oi{color:var(--blue)}.itag.cash{background:var(--g);color:var(--on)}.itag.cashsell{background:var(--r);color:var(--on)}.inone{color:var(--mut);font-size:12px;line-height:1.5}
.mahere{margin-top:15px;padding-top:13px;border-top:2px solid var(--line2)}.mahit{margin-top:7px;padding:9px 10px;background:var(--raise);border-left:3px solid var(--am);font:11px var(--mono);line-height:1.5}.mahit b{font:800 12px var(--sans);color:var(--ac)}.mahit .cross{display:inline-block;margin-left:6px;padding:2px 5px;background:var(--g);color:var(--on);font:800 8px var(--sans);letter-spacing:.05em}.mahit .fresh{color:var(--g)}
.fochip{border:0;background:var(--inset);color:var(--mut);padding:8px 12px;font:800 10px var(--sans);letter-spacing:.06em;cursor:pointer}.fochip.on{background:var(--ink);color:var(--on)}.regime{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline;margin:0 0 18px;padding:10px 14px;border-left:3px solid var(--g);background:color-mix(in srgb,var(--g) 8%,transparent);font-size:12.5px}.regime b{font:800 10px var(--sans);letter-spacing:.1em}.regime.caution{border-color:var(--am);background:color-mix(in srgb,var(--am) 12%,transparent)}.regime.weak{border-color:var(--r);background:color-mix(in srgb,var(--r) 12%,transparent)}.regime small{flex-basis:100%;font:10px var(--mono)}.ptfull{font:800 9px var(--sans);letter-spacing:.08em;margin:8px 0 2px}.tlhero h1{font-size:clamp(32px,5.5vw,54px)}.tlactivity{display:block;width:100%;height:auto;background:var(--panel);padding:8px}.tlgone{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 24px;font-size:13px}@media (max-width:700px){.tlgone{grid-template-columns:1fr}}.tlgone li{padding:6px 0;border-bottom:1px solid var(--line)}.tlgone a{color:var(--r);cursor:pointer}.tlfilters{display:flex;flex-wrap:wrap;border:1px solid var(--line2)}.tlfilter{border:0;background:var(--inset);color:var(--mut);padding:8px 13px;font:800 10px var(--sans);letter-spacing:.07em;cursor:pointer}.tlfilter.on{background:var(--ink);color:var(--on)}.tlphase{margin:0 0 44px}.tlphase>header{display:grid;grid-template-columns:auto 1fr auto;gap:2px 18px;align-items:baseline;margin:0 0 22px;padding:0 0 14px;border-bottom:1px solid var(--line)}.tlphase h3{margin:0;font:800 20px var(--sans)}.tlphase header p{grid-column:2/4;margin:0;color:var(--ink2);font-size:13px;line-height:1.55;max-width:720px}.tlspan{font:800 10px var(--sans);letter-spacing:.14em;color:var(--ac)}.tlcount{font:800 9px var(--sans);letter-spacing:.1em}.tl{list-style:none;margin:0;padding:0;position:relative}.tl{display:grid;grid-template-columns:1fr 1fr}.tl::before{content:"";position:absolute;left:50%;top:0;bottom:0;width:2px;margin-left:-1px;background:var(--raise)}.tlnode{position:relative;grid-column:1;grid-row:span 2;padding:0 34px 26px 0;box-sizing:border-box}.tlnode:nth-child(even){grid-column:2;padding:0 0 26px 34px}.tllegend{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:8px;font-size:11px}.tllegend b{color:var(--ac)}.tldot{position:absolute;top:18px;right:-7px;width:14px;height:14px;border-radius:50%;background:var(--bg);border:3px solid var(--mut)}.tlnode:nth-child(even) .tldot{right:auto;left:-7px}.tlcard{background:var(--panel);padding:14px 16px;border-top:2px solid var(--line2)}.tlmeta{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:center;margin-bottom:6px}.tlmeta time{font:700 11px var(--mono);color:var(--mut)}.tlkind{font:800 9px var(--sans);letter-spacing:.1em;padding:2px 7px;border:1px solid currentColor}.tltab{font:700 10px var(--mono);color:var(--mut)}.tlcard h4{margin:0 0 6px;font:800 16px/1.3 var(--sans)}.tlwhat{margin:0 0 10px;font-size:13px;line-height:1.55;color:var(--ink2)}.tlwhy{border-left:2px solid var(--am);padding:2px 0 2px 11px;font-size:12.5px;line-height:1.55;color:var(--ink)}.tlwhy span{display:block;font:800 9px var(--sans);letter-spacing:.12em;color:var(--ac);margin-bottom:3px}.tlprs{display:flex;flex-wrap:wrap;gap:4px 8px;margin-top:10px}.tlpr{font:700 10px var(--mono);color:var(--mut);text-decoration:none}a.tlpr:hover{color:var(--ac)}.k-added .tlkind,.k-added .tldot{color:var(--g);border-color:var(--g)}.k-added .tlcard{border-top-color:var(--g)}.k-improved .tlkind,.k-improved .tldot{color:var(--ac);border-color:var(--am)}.k-improved .tlcard{border-top-color:var(--am)}.k-fixed .tlkind,.k-fixed .tldot{color:var(--blue);border-color:var(--blue)}.k-fixed .tlcard{border-top-color:var(--blue)}.k-removed .tlkind,.k-removed .tldot{color:var(--r);border-color:var(--r)}.k-removed .tlcard{border-top-color:var(--r);background:color-mix(in srgb,var(--r) 6%,transparent)}.k-infra .tlkind,.k-infra .tldot{color:var(--vio);border-color:var(--vio)}.k-infra .tlcard{border-top-color:var(--vio)}.tlnode.auto .tlcard{border-style:dashed;background:transparent}.tlnode.flash .tlcard{outline:2px solid var(--ac)}.tlnode[hidden]{display:none}@media (max-width:800px){.tl{display:block}.tl::before{left:7px}.tlnode,.tlnode:nth-child(even){padding:0 0 22px 30px}.tldot,.tlnode:nth-child(even) .tldot{left:0;right:auto}.tlphase>header{grid-template-columns:1fr}.tlphase header p{grid-column:1}}.tdclusters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}@media (max-width:900px){.tdclusters{grid-template-columns:1fr}}.tdclus{background:var(--panel);border-left:4px solid var(--am);padding:16px 18px}.tdclus.abovenormal{border-color:var(--g);background:linear-gradient(90deg,color-mix(in srgb,var(--g) 8%,transparent),var(--panel) 40%)}.tdclus.light{border-color:var(--mut)}.tdclh{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 14px;margin-bottom:10px}.tdclh h3{margin:0;flex:1 1 auto;font:800 20px var(--sans)}.tdclcount{font:800 10px var(--sans);letter-spacing:.1em;color:var(--ac)}.tdmems{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}@media (max-width:520px){.tdmems{grid-template-columns:repeat(2,minmax(0,1fr))}}.tdmem{display:flex;flex-direction:column;gap:4px;padding:8px;background:var(--raise);font-size:12px;min-width:0}.tdmem.up{background:color-mix(in srgb,var(--g) 8%,transparent)}.tdmore{grid-column:1/-1;flex-direction:row;flex-wrap:wrap;align-items:center;gap:4px 14px;font-size:11.5px;background:transparent;padding:4px 2px}.tdmore .tdlab{margin:0}.tdnm small{font:700 9px var(--mono);color:var(--mut)}.tdnm small.up{color:var(--g)}.tdnm small.hotd{color:var(--g)}.tdmh{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:2px 6px}.tdmh .ptst{font-size:8px;padding:1px 5px}.minichart{display:block;width:100%;height:auto;background:var(--inset)}.tdmd{text-align:right;font:700 11px var(--mono)}.tdmd small{font:600 9px var(--sans);color:var(--mut);letter-spacing:.05em}.tdmd.hotd{color:var(--g)}.tdcltone{margin:10px 0 0;font-size:12.5px;line-height:1.55;color:var(--ink2)}.tdclusters.compact{margin:0 0 14px}.copyblock{margin:0 0 22px}.copyblock .rpexit{display:flex;gap:40px;font:800 9px var(--sans);letter-spacing:.08em;margin:6px 0 2px}.ptrt tr.grp td{background:var(--raise);padding:6px 8px;font-size:10px;letter-spacing:.06em}.fobar{margin:0 0 6px}.copyblock .fuh{margin:0}.cogrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.cogrid>.excard{margin-bottom:12px;min-width:0}@media (max-width:900px){.cogrid{grid-template-columns:1fr}}.cogrid .excard .ch{flex-wrap:wrap;overflow:visible}.cogrid .excard .ch>*{white-space:normal}.colegend{display:flex;flex-wrap:wrap;gap:6px 18px;padding:6px 14px 10px;font:800 9px var(--sans);letter-spacing:.08em;color:var(--mut)}.cokey{display:inline-flex;align-items:center;white-space:nowrap;margin-right:18px}.cokey i{display:inline-block;width:10px;height:10px;margin-right:6px;font-style:normal}.nsegroup>.subtabs{margin:0 0 12px}.copytable{border-collapse:collapse;font:12px var(--mono);margin:8px 0 12px}.copytable th,.copytable td{padding:6px 14px;border:1px solid var(--line);text-align:right;white-space:nowrap;user-select:text}.copytable th{background:var(--raise);color:var(--mut);font:800 10px var(--sans);letter-spacing:.06em}.copytable td.l,.copytable th:first-child{text-align:left}.copytable tr[hidden]{display:none}.copymsg{font-size:11px}.fobar{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;margin:0 0 10px;font:800 10px var(--sans);letter-spacing:.08em}.fotag{display:inline-block;margin-left:6px;padding:1px 6px;border:1px solid var(--line2);font:800 8px var(--sans);letter-spacing:.08em;color:var(--mut)}.today{max-width:1180px;margin:0 auto}.tdhero{padding:44px 6px 34px;margin:0 0 8px;border-bottom:1px solid var(--line);background:radial-gradient(900px 260px at 0 0,color-mix(in srgb,var(--am) 14%,transparent),transparent 70%)}.tdkick{font:800 11px var(--sans);letter-spacing:.2em;color:var(--ac);margin-bottom:14px}.tdhero h1{margin:0 0 16px;font:800 clamp(34px,6vw,60px)/1.04 var(--sans);letter-spacing:-.02em}.tdlead{max-width:760px;margin:0 0 26px;font-size:clamp(15px,2vw,19px);line-height:1.55;color:var(--ink2)}.tdlead b{color:var(--ink)}.tdtiles{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:1px;background:var(--line);border:1px solid var(--line)}.tdtile{background:var(--bg);padding:16px 14px}.tdtile b{display:block;font:800 28px var(--mono);margin-bottom:4px}.tdtile span{font:800 9px var(--sans);letter-spacing:.1em;color:var(--mut)}@media (max-width:900px){.tdtiles{grid-template-columns:repeat(3,minmax(0,1fr))}}@media (max-width:520px){.tdtiles{grid-template-columns:repeat(2,minmax(0,1fr))}}.tdsec{padding:34px 6px 8px}.tdsech{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:6px 16px;margin-bottom:16px}.tdsech h2{margin:0;font:800 24px var(--sans);letter-spacing:-.01em}.tdlink{font:800 10px var(--sans);letter-spacing:.08em;color:var(--ac);cursor:pointer;text-decoration:none}.tdlink:hover{text-decoration:underline}.tdfocusgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}@media (max-width:1000px){.tdfocusgrid{grid-template-columns:1fr}}.tdfocus{background:var(--panel);border-top:3px solid var(--line2);padding:14px 14px 12px;min-width:0}.tdfocus.up{border-color:var(--g)}.tdfocus.down,.tdfocus.short{border-color:var(--r)}.tdfocus p{margin:10px 0 0;font-size:12.5px;line-height:1.55;color:var(--ink2)}.tdfh{display:flex;flex-direction:column;gap:4px;margin-bottom:8px}.tdfh h3{margin:0;font:800 20px var(--sans)}.tdtag{font:800 9px var(--sans);letter-spacing:.12em;color:var(--mut)}.tdfocus.up .tdtag{color:var(--g)}.tdfocus.down .tdtag,.tdfocus.short .tdtag{color:var(--r)}.tdchart svg{width:100%;height:auto;display:block}.tdfocus .shcard{background:none;padding:0;border:0}.tdfocus .shgrid{display:block;margin:0}.tdfocus .shsvg{width:100%}.tdactgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}@media (max-width:900px){.tdactgrid{grid-template-columns:1fr}}.tdact{display:block;background:var(--panel);padding:16px;text-decoration:none;color:var(--ink);cursor:pointer;border-left:3px solid var(--line2)}.tdact:hover{border-color:var(--am)}.tdlab{display:block;font:800 9px var(--sans);letter-spacing:.12em;color:var(--mut);margin-bottom:6px}.tdbig{display:block;font:800 26px var(--mono)}.tdmeta{font:800 12px var(--mono)}.tdspark{display:block;width:100%;height:46px;margin:10px 0 6px}.tdact p{margin:6px 0;font-size:12px;line-height:1.5;color:var(--ink2)}.tdcons{margin:14px 0 0;font-size:13px;line-height:1.6;color:var(--ink2);max-width:820px}.tdchips{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}@media (max-width:900px){.tdchips{grid-template-columns:repeat(2,minmax(0,1fr))}}.tdchip{background:var(--panel);padding:12px;display:flex;flex-direction:column;gap:4px;font-size:11px;border-top:2px solid var(--r)}.tdchip b{font-size:14px}.tdsmall{margin:14px 0 0;font-size:12px;line-height:2}.tdpill{display:inline-block;border:1px solid var(--line2);padding:2px 9px;margin:0 2px;font-size:11px}
.tdrest{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px}@media (max-width:800px){.tdrest{grid-template-columns:1fr}}.tdrest p{margin:4px 0 6px;line-height:2}.guidancerow{display:flex;flex-wrap:nowrap;gap:6px 12px;align-items:center;border-left:3px solid var(--g);background:color-mix(in srgb,var(--g) 16%,transparent);padding:8px 10px;margin-bottom:8px;font-size:12px;white-space:nowrap;overflow-x:auto}.guidancerow>*{flex:0 0 auto}.guidancerow.reduction,.guidancerow.downgrade{border-color:var(--r);background:color-mix(in srgb,var(--r) 16%,transparent)}.guidancerow button{margin-left:auto;cursor:pointer;white-space:nowrap}.guidancerow small{color:var(--mut)}#guidance-row[hidden]{display:none}.guidancechange{border-left:3px solid var(--g);padding:10px;margin:8px 0;background:var(--panel);overflow-wrap:anywhere}.guidancechange.reduction,.guidancechange.downgrade{border-color:var(--r)}.guidancechange summary{cursor:pointer}.guidancechange blockquote{margin:8px 0;white-space:pre-wrap}.guidancechange:focus,.guidancerow button:focus-visible{outline:2px solid var(--ac);outline-offset:3px}.outlookrow{display:flex;flex-wrap:nowrap;gap:6px 12px;align-items:center;border-left:3px solid var(--mut);background:var(--panel);padding:8px 10px;margin-bottom:8px;font-size:12px;white-space:nowrap;overflow-x:auto}.outlookrow>*{flex:0 0 auto}.outlookrow small{color:var(--mut)}.outlookrow button{margin-left:auto;cursor:pointer}#outlook-row[hidden]{display:none}.outlookrow.bullish{border-color:var(--g);background:color-mix(in srgb,var(--g) 24%,transparent)}.outlookrow.optimistic{border-color:var(--g);background:color-mix(in srgb,var(--g) 16%,transparent)}.outlookrow.positive{border-color:var(--g);background:color-mix(in srgb,var(--g) 10%,transparent)}.outlookrow.muted{border-color:var(--mut);background:color-mix(in srgb,var(--mut) 12%,transparent)}.outlookrow.cautious{border-color:var(--am);background:color-mix(in srgb,var(--am) 15%,transparent)}.outlookrow.bearish{border-color:var(--r);background:color-mix(in srgb,var(--r) 20%,transparent)}.olab{font:800 10px var(--sans);letter-spacing:.06em}.olab.bullish{color:var(--g)}.olab.optimistic{color:var(--g)}.olab.positive{color:var(--g)}.olab.muted{color:var(--mut)}.olab.cautious{color:var(--am)}.olab.bearish{color:var(--r)}#callintel{margin-top:10px}.tab.xred{color:var(--r);background:color-mix(in srgb,var(--r) 12%,transparent);box-shadow:inset 0 -2px color-mix(in srgb,var(--r) 65%,transparent)}.tab.xred.on{background:var(--r);color:var(--on);box-shadow:none}.expbadge.red{border-color:color-mix(in srgb,var(--r) 75%,transparent);background:color-mix(in srgb,var(--r) 16%,transparent);color:var(--r)}.expnote.red{border-left-color:var(--r);background:color-mix(in srgb,var(--r) 8%,transparent)}.btsum{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 8px}.vd{display:inline-block;padding:3px 8px;font:800 10px var(--sans);letter-spacing:.05em;border:1px solid currentColor;white-space:nowrap}.vd-works{color:var(--g);background:color-mix(in srgb,var(--g) 14%,transparent)}.vd-some{color:var(--lime);background:color-mix(in srgb,var(--lime) 10%,transparent)}.vd-could{color:var(--blue);background:color-mix(in srgb,var(--blue) 10%,transparent)}.vd-doesnt{color:var(--mut)}.vd-inverse{color:var(--r);background:color-mix(in srgb,var(--r) 12%,transparent)}.vd-nodata{color:var(--mut);border-style:dashed}.shgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:8px}@media (max-width:1000px){.shgrid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:640px){.shgrid{grid-template-columns:1fr}}.shcard{padding:8px 10px;margin:0;min-width:0}.shhead{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline;font-size:12px}.shhead .shdays{margin-left:auto;font-size:10px}.shmarks{font-size:10px;color:var(--mut);margin:2px 0 4px}.shkey{display:inline-block;width:9px;height:9px;margin:0 4px 0 8px;vertical-align:-1px}.shkey:first-child{margin-left:0}.shzones{font-size:10px;margin:0 0 4px}.shsvg{display:block;width:100%;height:auto}.shlegend{font-size:11px;margin:6px 0 8px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center}.shln{display:inline-block;width:16px;height:0;border-top:2px solid;margin-right:5px;vertical-align:middle}.shln.w{border-color:var(--ink)}.shln.a{border-color:var(--am);border-top-style:dashed}.shln.b{border-color:var(--blue);border-top-style:dashed}.creditframe{display:block;width:100%;height:760px;border:0;background:var(--bg)}.exwdwrap{width:50%;margin-top:26px}@media (max-width:900px){.exwdwrap{width:100%}}.exwd{margin:0}.exwd .ch{flex-wrap:wrap;overflow:visible}.exwdctl{display:flex;flex-wrap:wrap;gap:14px;align-items:center;font-size:11px;color:var(--mut)}.exsel{background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:6px 8px;font:600 12px var(--mono)}.exwd .msum{padding:4px 12px}.exwd svg{margin:0 6px}.exlayout+.excomment{margin-top:22px}.ptst{display:inline-block;padding:2px 8px;font:800 10px var(--sans);letter-spacing:.05em;border:1px solid currentColor;white-space:nowrap}.ptst.up{color:var(--g);background:color-mix(in srgb,var(--g) 14%,transparent)}.ptst.down{color:var(--r);background:color-mix(in srgb,var(--r) 12%,transparent)}.ptst.near{color:var(--ac);background:color-mix(in srgb,var(--ac) 10%,transparent)}.ptst.mut{color:var(--mut)}.ptfbar{display:flex;width:max-content;border:1px solid var(--line2);margin:10px 0 4px}.ptfbtn{border:0;background:var(--inset);color:var(--mut);padding:8px 20px;font:800 10px var(--sans);letter-spacing:.08em;cursor:pointer}.ptfbtn.on{background:var(--am);color:var(--on)}.ptchips{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 10px}.ptchip{border:1px solid var(--line2);background:var(--inset);color:var(--mut);padding:6px 11px;font:800 10px var(--sans);letter-spacing:.06em;cursor:pointer}.ptchip.on{background:var(--ink);color:var(--on)}.ptrules{margin:4px 0 6px;font-size:12px;color:var(--mut)}.ptrules summary{cursor:pointer;font:800 10px var(--sans);letter-spacing:.08em}.ptrules ul{margin:6px 0 0;padding-left:18px;line-height:1.5}.ptable tr[hidden],.shcard[hidden]{display:none}.ptpanels{margin-bottom:14px}.ptpanel{background:var(--raise);border-left:3px solid var(--am);padding:8px 9px 7px;margin:0 0 10px}.pthd{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px;font-size:11px;letter-spacing:.04em}.patsvg{display:block;width:100%;height:auto}.ptdv{margin:0 0 4px}.ptdet{font:10px var(--mono);color:var(--mut);line-height:1.5;margin-top:4px}.ptdigest{margin:0 0 12px;font-size:12px;line-height:1.7}.ptdchips{display:flex;flex-wrap:wrap;gap:6px 10px;margin-top:6px}.ptdchip{border:1px solid var(--line2);padding:2px 8px;font-size:11px}.ptwl{margin-top:8px;padding-top:6px;border-top:1px solid var(--line)}.ptreplay{padding:6px 0;line-height:1.6}.ptrt{margin:0 0 10px}.ptrt table{font-size:11px}.ptrt th,.ptrt td{padding:5px 7px}.screensrow{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin:0 0 10px;padding:8px 10px;background:var(--panel);border-left:3px solid var(--am)}
.rdbox{flex:1 1 100%;min-width:0;margin:0 0 4px;padding:2px 0 8px;border-bottom:1px solid var(--line)}.rdh{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px}.rdlab{font:800 9px var(--sans);letter-spacing:.12em;color:var(--mut)}
.rdscore{font:800 22px var(--mono)}.rdlean{font:800 11px var(--sans);letter-spacing:.08em}.rdbox.up .rdscore,.rdbox.up .rdlean,.rdbox li b.up,.tdrd b.up{color:var(--g)}.rdbox.dn .rdscore,.rdbox.dn .rdlean,.rdbox li b.dn,.tdrd b.dn{color:var(--r)}.rdbox.mix .rdscore,.rdbox.mix .rdlean{color:var(--am)}
.rdsplit{font:11px var(--mono)}.rdbox ul{list-style:none;margin:6px 0 4px;padding:0}.rdbox li{display:flex;gap:8px;align-items:baseline;font-size:12px;line-height:1.55;min-width:0;overflow-wrap:anywhere}.rdbox li b{flex:0 0 22px;font:700 11px var(--mono);text-align:right}
.rdoff{color:var(--mut)}.rdg{flex:0 0 96px;font:800 8.5px var(--sans);letter-spacing:.08em;color:var(--mut)}.rdbox small{display:block;font-size:10px}
.slgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px}.slcol h3,.slwatch h3{margin:0 0 4px;font:800 15px var(--sans)}.slcol.up h3{color:var(--g)}.slcol.down h3{color:var(--r)}.slcount{color:var(--mut);font:700 13px var(--mono);margin-left:4px}.slrec{margin:0 0 8px;font-size:12px;line-height:1.45;color:var(--ink2);min-height:35px}.slrec .warn{color:var(--ac);font-weight:600}
.slcol ol{margin:0;padding:0;list-style:none}.slrow{display:flex;gap:12px;align-items:center;padding:9px 0;border-top:1px solid var(--line)}.sltxt{flex:1;min-width:0;font-size:12px;line-height:1.5}.sltxt b{font-size:14px}.slpx{font-family:var(--mono);font-size:11px}.slwhy.up{color:var(--g)}.slwhy.dn{color:var(--r)}.slchart{flex:0 0 250px;max-width:52%}.slchart svg{display:block;width:100%;height:auto}
.sltable b.slv.up{color:var(--g)}.sltable b.slv.dn{color:var(--r)}.sltable{margin-top:12px}@media(max-width:800px){.sltable td.l{white-space:normal;min-width:120px;max-width:140px}.sltable th{white-space:normal}.sltable td,.sltable th{padding-left:5px;padding-right:5px}}
.tdintel h3{font:700 20px/1.35 var(--sans);margin:0 0 12px;max-width:900px}.instory p{margin:0 0 11px;font-size:15px;line-height:1.6;max-width:860px;color:var(--ink)}.tdintel h4{margin:26px 0 8px;font:700 14px var(--sans)}
.inrow{display:grid;grid-template-columns:92px 190px minmax(0,1fr) 220px;gap:4px 18px;padding:11px 0;border-top:1px solid var(--line);font-size:13px;line-height:1.5}.intag{font:800 10px/20px var(--sans);letter-spacing:.06em;color:var(--mut)}.intag.hurt,.intag.against{color:var(--r)}.intag.helped{color:var(--g)}.intag.mixed{color:var(--am)}.intag.new{color:var(--ac)}.intag.builds{color:var(--blue)}
.inname{font-weight:700}.inname small{display:block;font-weight:400;font-size:11.5px;color:var(--mut)}.intext{color:var(--ink2)}.inwas{margin:5px 0 0;color:var(--mut)}.inside{overflow-wrap:anywhere}.inside .stk,.inside>b{margin-right:8px;font-size:12px}.inside>b{color:var(--mut)}.insrc{font-size:11.5px;color:var(--mut)}.insrc a{color:var(--ink2);text-decoration-color:var(--line2);text-underline-offset:2px}.insrc a:hover{color:var(--ink)}.inname{color:var(--ink)}.intag.insym{font:600 12px/20px var(--sans);letter-spacing:0;color:var(--ink);overflow-wrap:anywhere}.tdintel .ptrules .inwas{margin:5px 0 0}.tdintel details .inrows{margin:6px 0 10px}
.tdintel .ptrules{margin:10px 0 0}.inpast{margin:8px 0 0}.inpast summary{font:600 12px/1.45 var(--sans)!important;letter-spacing:0!important;color:var(--ink)}@media(max-width:800px){.tdintel h3{font-size:18px}.inrow{grid-template-columns:auto minmax(0,1fr);gap:3px 10px}.intext,.inside{grid-column:1/-1}}
.slmore{background:none;border:0;border-top:1px solid var(--line);width:100%;text-align:left;cursor:pointer;font:800 10px var(--sans);letter-spacing:.08em;color:var(--ac);padding:11px 0}.slwatch{margin:22px 0 10px}.slwatch .ptdchips>b{font:800 10px var(--sans);letter-spacing:.08em;margin-right:4px}.slscan{letter-spacing:0;font:11px var(--mono)}.slist .ptrules{margin-top:18px}.ptrules p{max-width:1000px;line-height:1.55;margin:8px 0}@media(max-width:800px){.slgrid{grid-template-columns:minmax(0,1fr)}.slrec{min-height:0}}
.tdrdgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}.tdrd{background:var(--panel);padding:12px 14px;min-width:0}.tdrd ol{margin:0;padding:0;list-style:none}.tdrd li{padding:6px 0;border-top:1px solid var(--line);font-size:12px;line-height:1.45;min-width:0;overflow-wrap:anywhere}.tdrd li:first-child{border-top:0}.tdrd li b{font:700 12px var(--mono);margin-right:6px}button.tdrdmore{background:none;border:0;cursor:pointer;font:800 10px var(--sans);letter-spacing:.08em;color:var(--ac);padding:8px 0 0}.tdreadouts .fobar{margin:-4px 0 12px}.scrlab{font:800 10px var(--sans);letter-spacing:.1em}.scrchip{border:1px solid currentColor;background:transparent;font:11px var(--mono);padding:3px 9px;cursor:pointer;color:var(--ink)}.scrchip b{font-weight:800}.scrchip i{font-style:normal;opacity:.85}.scrchip small{opacity:.75}.scrchip.up{color:var(--g);background:color-mix(in srgb,var(--g) 10%,transparent)}.scrchip.down{color:var(--r);background:color-mix(in srgb,var(--r) 10%,transparent)}.scrchip.near{color:var(--ac);background:color-mix(in srgb,var(--ac) 8%,transparent)}.scrchip.mut{color:var(--mut)}.scrchip:hover{filter:brightness(1.25)}#screens-row[hidden]{display:none}.btrow{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;padding:5px 0;border-top:1px solid var(--line);font-size:11px}.btrow:first-of-type{border-top:0}.btrow b{min-width:86px}.btrow svg{margin-left:auto}.btbands{display:flex;justify-content:flex-end}.btlab{display:flex;width:220px;font:9px var(--mono);color:var(--mut)}.btlab span{width:55px;text-align:center}.mgrid.c4{grid-template-columns:repeat(2,minmax(0,1fr))}@media (max-width:700px){.mgrid.c4{grid-template-columns:1fr}}.mgrid{display:grid;gap:10px;margin-bottom:6px}.mgrid.c3{grid-template-columns:repeat(3,minmax(0,1fr))}.mchart{background:var(--panel);padding:9px 9px 7px;min-width:0;margin-bottom:6px}.mtitle{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:4px;font-size:12px;letter-spacing:.06em}.mtitle b{font:800 12px var(--sans)}.ycbox{position:relative;min-height:150px}.ycbox svg{display:block;width:100%;height:auto}.hctl .seg{font:800 10px var(--sans);letter-spacing:.06em;padding:7px 12px}.ytip{position:absolute;top:4px;background:var(--inset);border:1px solid var(--line2);padding:6px 8px;font:10px var(--mono);pointer-events:none;min-width:130px;z-index:2}.msum{font:11px var(--mono);line-height:1.6;color:var(--mut);margin-top:2px}.ylegendrow{display:inline-flex;flex-wrap:wrap;gap:8px;align-items:center;margin-left:6px;font-size:11px}@media (max-width:1000px){.mgrid.c3{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:640px){.mgrid.c3{grid-template-columns:1fr}}.mgrid.c2{grid-template-columns:repeat(2,minmax(0,1fr))}@media (max-width:640px){.mgrid.c2{grid-template-columns:1fr}}.mgrid.c21{grid-template-columns:2fr 1fr}@media (max-width:900px){.mgrid.c21{grid-template-columns:1fr}}.pco{cursor:pointer;color:var(--ink)}.pco:hover{text-decoration:underline}.pup{color:var(--g)}.pdn{color:var(--r)}.ppick{cursor:pointer;color:var(--ink)}.ppick:hover{text-decoration:underline}.pnote{margin:8px 0 0;font-size:11px;line-height:1.5}#pchart{position:relative;min-height:240px}#pchart svg{display:block;max-width:100%}.htipbox{position:absolute;top:8px;background:var(--inset);border:1px solid var(--line2);padding:7px 9px;font:11px var(--mono);pointer-events:none;min-width:150px;z-index:2}.expnote code{font:11px var(--mono);color:var(--ac)}.tab.exp{color:var(--am);background:color-mix(in srgb,var(--am) 10%,transparent);box-shadow:inset 0 -2px color-mix(in srgb,var(--am) 55%,transparent)}.tab.exp.on{background:var(--am);color:var(--on);box-shadow:none}.expbadge{display:inline-block;margin-left:12px;padding:3px 8px;border:1px solid color-mix(in srgb,var(--am) 60%,transparent);background:color-mix(in srgb,var(--am) 14%,transparent);color:var(--ac);font:800 9px var(--sans);letter-spacing:.12em;vertical-align:middle}#p-alt h2{margin-top:16px}.expnote{border-left:3px solid var(--am);background:color-mix(in srgb,var(--am) 8%,transparent);padding:9px 12px;margin:0 0 14px;font-size:12px;line-height:1.5;color:var(--ink2);max-width:1100px}.hmeta{margin:0 0 10px;color:var(--mut);font:11px var(--mono)}.hmeta b{color:var(--ink)}.hcards{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-bottom:6px}.hcard{background:var(--panel);border-top:3px solid var(--line2);padding:11px 12px;min-width:0}.hcard h4{margin:0 0 4px;font:800 11px var(--sans);letter-spacing:.1em;display:flex;justify-content:space-between}.hcard h4 small{color:var(--mut);font-weight:600;letter-spacing:.04em}.hbig{font:800 26px var(--mono);margin:2px 0}.hsub{color:var(--mut);font-size:11px;margin-bottom:8px;line-height:1.35}.hrow{display:flex;justify-content:space-between;gap:8px;padding:5px 0;border-top:1px solid var(--line);font:11px var(--mono)}.hrow span{color:var(--mut);font-family:var(--sans)}.hhot{color:var(--r)}.hcool{color:var(--blue)}.hflat{color:var(--mut)}.hctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px;font-size:11px}.hctl select{background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:7px 8px;font:600 12px var(--mono)}.hctl .seg.on{background:var(--ink);color:var(--on)}.hchartcard{padding:8px}#hchart{position:relative;min-height:240px}#hchart svg{display:block;max-width:100%}#htip{position:absolute;top:8px;background:var(--inset);border:1px solid var(--line2);padding:7px 9px;font:11px var(--mono);pointer-events:none;min-width:150px;z-index:2}#hlegend{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:6px 4px 2px;font-size:11px}.hleg{background:none;border:0;color:var(--ink);cursor:pointer;font:700 12px var(--mono);display:inline-flex;gap:6px;align-items:center;padding:2px 4px}.hleg i{display:inline-block;width:16px;height:3px}.hleg.off{opacity:.35;text-decoration:line-through}.hsumbox{background:var(--panel);border-left:3px solid var(--org);padding:10px 12px;margin-top:8px;font-size:12px;line-height:1.6}.hverdict{font:800 15px var(--sans);margin:4px 0 6px}.hgrid th,.hgrid td{padding:5px 4px;font-size:11px}.hgrid td.hc{text-align:center;min-width:34px;font:600 10px var(--mono)}.hgrid tr.hfirst td{border-top:2px solid var(--line2)}.hpick{cursor:pointer;color:var(--ink);text-decoration:none}.hpick:hover{text-decoration:underline}@media (max-width:900px){.hcards{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:480px){.hcards{grid-template-columns:1fr}}.resultrow{display:flex;flex-wrap:nowrap;gap:6px 12px;align-items:center;border-left:3px solid var(--am);background:color-mix(in srgb,var(--am) 14%,transparent);padding:8px 10px;margin-bottom:8px;font-size:12px;white-space:nowrap;overflow-x:auto}.resultrow>*{flex:0 0 auto}.resultrow.soon{background:color-mix(in srgb,var(--am) 26%,transparent)}.resultrow b{color:var(--ac)}.resultrow small{color:var(--mut)}.resultrow a{color:var(--ac);margin-left:auto}#result-row[hidden]{display:none}.urbar{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:0 0 12px}.urgrp{display:flex;border:1px solid var(--line2)}.urchip{border:0;background:var(--inset);color:var(--mut);padding:8px 12px;font:800 10px var(--sans);letter-spacing:.06em;cursor:pointer}.urchip.on{background:var(--ink);color:var(--on)}.urchip:focus-visible{outline:2px solid var(--am);outline-offset:2px}#ur-q{background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:8px 10px;font:600 12px var(--mono);min-width:200px}.rname{font:10px var(--sans);margin-top:2px;white-space:normal}.soonc{color:var(--ac);font-weight:700}.urtable tr[hidden]{display:none}.fuh{margin:22px 0 8px;font:800 10px var(--sans);letter-spacing:.1em;color:var(--mut)}#fu-summary tr.mut td{color:var(--mut)}.star{background:none;border:0;color:var(--mut);font-size:20px;line-height:1;cursor:pointer;padding:0 4px}.star.on,.wlmark{color:var(--ac);font-style:normal}.star:focus-visible,.wlx:focus-visible,#wlonly:focus-visible{outline:2px solid var(--am);outline-offset:2px}#wlonly{flex:0 0 auto;padding:6px 11px;font-size:14px;line-height:1}#wlonly.on{background:var(--ink);color:var(--on)}.wlbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 12px}.wlbar input{background:var(--inset);color:var(--ink);border:1px solid var(--line2);padding:8px 10px;font:600 12px var(--mono);text-transform:uppercase}.wlx{background:none;border:0;color:var(--mut);cursor:pointer;padding:4px 8px}.wlx:hover{color:var(--r)}.callhead{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;background:var(--panel);border-top:3px solid var(--ink);padding:12px 14px;margin-bottom:8px}.callhead h3{margin:0;font-size:16px;letter-spacing:.04em}.callhead a{color:var(--ac);font:11px var(--mono)}.callmeta{color:var(--mut);font:10px var(--mono);margin-top:3px}.callpanels{display:grid;grid-template-columns:1.15fr 1fr 1fr;gap:8px}.callsection{background:var(--panel);border-top:3px solid var(--line2);padding:12px;min-width:0}.callsection.outlookpanel{border-color:var(--g)}.callsection.focuspanel{border-color:var(--am)}.callsection.actualspanel{border-color:var(--blue)}.callsection h4{margin:0 0 9px;font:800 10px var(--sans);letter-spacing:.1em;color:var(--mut)}.outlook{padding:9px 10px;margin-bottom:7px;background:var(--raise);border-left:3px solid var(--mut);font-size:12px;line-height:1.45}.outlook.positive{border-color:var(--g)}.outlook.cautious,.outlook.negative{border-color:var(--r)}.outlook b{display:block;margin-bottom:2px}.evidence{display:block;color:var(--mut);font:10px var(--mono);margin-top:4px}.focus{display:grid;grid-template-columns:1fr auto;gap:9px;padding:7px 0;border-bottom:1px solid var(--line);font-size:12px}.focus small{display:block;color:var(--mut);margin-top:2px}.qcount{font:700 11px var(--mono);color:var(--ac)}.metricgrid{display:grid;grid-template-columns:1fr;gap:7px}.metric{background:var(--raise);padding:8px 9px;font-size:11px;line-height:1.4}.metric b{display:block;color:var(--mut);font:800 9px var(--sans);letter-spacing:.07em;margin-bottom:2px}.congrats{display:flex;gap:16px;align-items:baseline;padding:10px;background:color-mix(in srgb,var(--am) 10%,transparent);margin-top:12px}.congrats strong{font:700 24px var(--mono);color:var(--ac)}.congrats span{font-size:11px;color:var(--mut)}.callnone{background:var(--panel);border-top:3px solid var(--line2);padding:12px;color:var(--mut);font-size:12px}.sidecol{align-self:start;min-width:0;display:flex;flex-direction:column;gap:10px}.sidecol #insights{align-self:stretch}#fundq{background:var(--panel);border-top:3px solid var(--blue);padding:8px 8px 6px}.fqhead{display:flex;justify-content:space-between;gap:8px;align-items:baseline;margin-bottom:6px;font-size:10px;letter-spacing:1px}.fqhead b{font-weight:600}.fqhead span{color:var(--mut);letter-spacing:.3px;cursor:help}.fqgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}.fqc{background:var(--inset);padding:4px 5px 1px;min-width:0}.fqc svg{display:block;width:100%;height:auto;touch-action:manipulation}.fqt{display:flex;justify-content:space-between;gap:4px;font-size:9.5px;letter-spacing:.4px;line-height:1.35;min-height:13px}.fqt .fqn{color:var(--mut)}.fqt .fqv{text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fqt b{font-weight:600}.fqc .fb{transition:opacity .1s}.fqnone{color:var(--mut);font-size:10px;display:flex;align-items:center;min-height:70px;line-height:1.35}.fqnote{font-size:9.5px;color:var(--mut);margin-top:5px;line-height:1.35}.aicaveat{margin-top:8px;color:var(--mut);font-size:10px}
.calllibmeta{display:flex;flex-direction:column;margin:12px 0}.calllibmeta span{font:800 9px var(--sans);letter-spacing:.1em;color:var(--mut)}.calllibmeta b{font:700 15px var(--mono)}.calllibrary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.callcard{background:var(--panel);border-top:3px solid var(--ink);padding:13px;min-width:0}.callcardhead{display:flex;justify-content:space-between;gap:15px;align-items:flex-start;padding-bottom:11px;border-bottom:1px solid var(--line)}.callcardhead h3{margin:0 0 2px;font-size:18px}.callcardhead>div>div{color:var(--mut);font:10px var(--mono)}.callscore{display:flex;gap:7px;align-items:center;text-align:right}.callscore strong{font:800 23px var(--mono);color:var(--ac)}.callscore span{font:800 8px var(--sans);letter-spacing:.07em;color:var(--mut)}.callcols{display:grid;grid-template-columns:1fr 1fr;gap:12px}.callcard h4{margin:13px 0 5px;font:800 9px var(--sans);letter-spacing:.1em;color:var(--mut)}.callcard ol,.callcard ul{margin:0;padding-left:20px}.callcard li{position:relative;padding:6px 0 7px 2px;border-bottom:1px solid var(--line);font-size:11px;line-height:1.4}.callcard li b{display:block;font-size:11px;margin-bottom:1px}.callcard .concerns li{padding-right:28px}.callcard .concerns li span{position:absolute;right:0;top:7px;color:var(--ac);font:700 10px var(--mono)}.takeaways{border-top:2px solid var(--line2);margin-top:8px}.takeaways ul{display:grid;grid-template-columns:1fr 1fr;gap:0 12px;list-style:none;padding:0}.callsource{display:inline-block;margin-top:10px;color:var(--ac);font:800 9px var(--sans);letter-spacing:.08em}
.calllibrary{display:flex;flex-direction:column;gap:10px}.callrow{background:var(--panel);border-top:3px solid var(--ink);padding:10px 12px;min-width:0}.callrowhead{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding-bottom:7px}.callrowhead h3{display:inline;margin:0 9px 0 0;font-size:16px}.callrowhead span{color:var(--mut);font:9px var(--mono)}.callrowhead a{color:var(--ac);font:800 9px var(--sans)}.callrowgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0}.callrowgrid>section{min-width:0;padding:10px 13px;border-left:1px solid var(--line)}.callrowgrid>section:first-child{border-left:0;padding-left:0}.callrowgrid h4{margin:0 0 6px;font:800 9px var(--sans);letter-spacing:.1em;color:var(--mut)}.callrowgrid ul{list-style:none;margin:0;padding:0}.callrowgrid li{padding:5px 0;border-bottom:1px solid var(--line);font-size:10px;line-height:1.35}.callrowgrid li:last-child{border-bottom:0}.callrowgrid li b,.callrowgrid li span{display:block}.callrowgrid li span{color:var(--ink2);margin-top:1px}.callrowgrid .shift.upgrade,.callrowgrid .shift.increase,.callrowgrid .shift.improvement{border-left:3px solid var(--g);padding-left:7px}.callrowgrid .shift.reduction,.callrowgrid .shift.downgrade{border-left:3px solid var(--r);padding-left:7px}.callchart{display:block;width:100%;height:auto;background:var(--inset)}.callchartline{fill:none;stroke-linejoin:round;stroke-linecap:round}.callchartline.price{stroke:var(--ink);stroke-width:2}.callchartline.ma50{stroke:var(--am)}.callchartline.ma100{stroke:var(--vio)}.callchartline.ma200{stroke:var(--yel)}.callchartlegend{color:var(--mut);font:8px var(--mono);margin-top:4px}.callchartlegend i{display:inline-block;width:10px;border-top:2px solid var(--ink);margin:0 3px 2px 6px}.callchartlegend i:first-child{margin-left:0}.callchartlegend i.m50{border-color:var(--am)}.callchartlegend i.m100{border-color:var(--vio)}.callchartlegend i.m200{border-color:var(--yel)}.callchartempty{height:115px;display:grid;place-items:center;background:var(--inset);color:var(--mut);font:10px var(--mono)}
.basetabs,.subtabs{display:flex;width:max-content;max-width:100%;border:1px solid var(--line2);margin:13px 0 12px}.subtabs{margin-top:10px}.basetab,.subtab{border:0;background:var(--inset);color:var(--mut);padding:8px 16px;font:800 10px var(--sans);letter-spacing:.08em;cursor:pointer}.basetab.on,.subtab.on{background:var(--ink);color:var(--on)}.subtab:focus-visible{outline:2px solid var(--am);outline-offset:2px}.basegrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px}.basecard{min-width:0;background:var(--panel);border-top:3px solid var(--line2);padding:10px}.basehead{display:flex;justify-content:space-between;gap:8px;align-items:flex-start}.basehead h3{display:inline;margin:0 7px 0 0;font-size:16px}.basehead>b{font:700 9px var(--mono);color:var(--mut);white-space:nowrap;margin-top:3px}.basestage{display:inline-block;padding:3px 5px;font:800 8px var(--sans);letter-spacing:.06em;background:var(--raise)}.basestage.near{color:var(--ac)}.basestage.fresh{color:var(--g);background:color-mix(in srgb,var(--g) 13%,transparent)}.basestage.building{color:var(--blue)}.basechart{display:block;width:100%;height:auto;background:var(--inset);margin-top:7px}.basezone{fill:color-mix(in srgb,var(--blue) 7%,transparent)}.baseres{stroke:var(--am);stroke-dasharray:4 3}.basesup{stroke:var(--line2);stroke-dasharray:3 4}.basechartline{fill:none;stroke-width:1.15;opacity:.9}.basechartline.ma50{stroke:var(--blue)}.basechartline.ma100{stroke:var(--vio)}.basechartline.ma200{stroke:var(--yel)}.basevol{fill:var(--slate);opacity:.55}.basevol.hot{fill:var(--blue);opacity:.95}.baseaxis{stroke:var(--line2)}.basestats{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;border-top:1px solid var(--line);padding-top:8px}.basestats span{font:800 8px var(--sans);letter-spacing:.05em;color:var(--mut)}.basestats b{display:block;color:var(--ink);font:700 10px var(--mono);margin-top:2px}.baselegend{margin-top:7px;color:var(--mut);font:8px var(--mono);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.baselegend i{display:inline-block;width:12px;border-top:2px solid;margin:0 3px 2px 6px}.baselegend i:first-child{margin-left:0}.baselegend .candle{border-color:var(--ink)}.baselegend .m50{border-color:var(--blue)}.baselegend .m100{border-color:var(--vio)}.baselegend .m200{border-color:var(--yel)}
#ro{min-height:22px;font:11px var(--mono);color:var(--ink2);padding:5px 4px}
#lg{display:flex;flex-wrap:wrap;gap:6px 18px;font:12px var(--mono);color:var(--mut);padding:2px 4px 10px}#lg i{display:inline-block;width:14px;height:10px;margin-right:6px;vertical-align:-1px}#lg u{display:inline-block;width:18px;border-top:2px solid;margin-right:5px;vertical-align:middle}
footer{max-width:1280px;margin:0 auto;padding:0 22px 40px;color:var(--mut);font-size:13px}
@media (max-width:1000px){.h52grid,.basegrid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:900px){.sx{padding-top:76px}.sl{width:100%;flex-wrap:wrap}.sl #q{flex-basis:calc(100% - 52px)}#sort{width:100%}#list{top:38px;width:100%;max-height:230px}.chartgrid,.callpanels{grid-template-columns:1fr}.callrowgrid{grid-template-columns:1fr}.callrowgrid>section{border-left:0;border-top:1px solid var(--line);padding:10px 0}.callrowgrid>section:first-child{border-top:0}#insights{position:static;max-height:none}.hd1 b{font-size:21px}header{flex-direction:column;align-items:flex-start}.headright{align-items:flex-start;flex-direction:column}.meta{text-align:left}h2{font-size:21px}.hz{grid-template-columns:1fr}.atrow{flex-direction:column;gap:9px}main{padding:4px 9px 35px}}@media (max-width:620px){.h52grid,.basegrid{grid-template-columns:1fr}.h52meta{grid-template-columns:1fr 1fr}.h52caps,.basetabs{width:100%;flex-wrap:wrap}}
.tdhero{padding:26px 6px 18px;margin:0;border:0;background:none}.tdhero h1{font:800 clamp(24px,3.4vw,34px)/1.15 var(--sans);margin:0 0 8px;letter-spacing:-.015em}.tdlead{font-size:15px;max-width:860px;margin:0 0 18px}.tdhero .regime{margin:12px 0 0}
a.tdtile{color:inherit;text-decoration:none;cursor:pointer}a.tdtile:hover{background:var(--panel)}.tdtile{padding:13px 14px}.tdtile b{font-size:24px}.tdtile span{font-size:10px;letter-spacing:.06em}.tdvisit.first{border:0;background:none;padding:0;margin-top:12px;font-size:12px}
.tdjump{display:flex;gap:6px;overflow-x:auto;padding:10px 6px;margin:4px 0 0;position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line)}.tdjump a{flex:0 0 auto;padding:6px 11px;border:1px solid var(--line);border-radius:14px;font:600 12px var(--sans);color:var(--mut);text-decoration:none;cursor:pointer}.tdjump a:hover,.tdjump a:focus-visible{color:var(--ink);border-color:var(--line2)}
.tdsec{scroll-margin-top:48px;padding-top:30px}.tdsech{margin-bottom:12px;justify-content:flex-start}.tdsech h2{font-size:22px}.tdsech .mut{font-size:12.5px}.tdsech .tdlink{margin-left:auto}.today .tdlab{letter-spacing:.06em}.today .resultmark{background:none;border:1px solid color-mix(in srgb,var(--am) 50%,transparent);color:var(--am)!important;height:15px;font-size:8.5px!important}
.tdnone{margin:12px 0 0;font-size:12.5px}.offtabs,footer{max-width:1168px;margin-left:auto;margin-right:auto;padding-left:0;padding-right:0}footer{font-size:12px;padding-top:8px}
@media(min-width:901px){.tdfocusgrid.n1,.tdfocusgrid.n2,.tdactgrid.n1,.tdactgrid.n2{grid-template-columns:repeat(2,minmax(0,1fr))}}
#thbtn{font:700 12px var(--sans);color:var(--ink);background:var(--panel);border:1px solid var(--line2);border-radius:3px;padding:8px 12px;cursor:pointer}#thbtn:hover{background:var(--raise)}#thbtn:focus-visible{outline:2px solid var(--ac);outline-offset:1px}
#thbtn{display:grid;place-items:center;width:34px;height:34px;padding:0}#thbtn svg{width:17px;height:17px}:root[data-mode=light] .thsun,:root:not([data-mode=light]) .thmoon{display:none}@media(max-width:640px){header{flex-direction:row;flex-wrap:nowrap;align-items:center}.headright{flex-direction:row;align-items:center;width:auto;gap:10px}.brand{font-size:14px}}
.tab.on{background:var(--ac);color:var(--on)}#universe{background:var(--panel);color:var(--ink);border:1px solid var(--line2);border-radius:3px;padding:8px 9px}.offtabs,footer{max-width:none;padding-left:6px;padding-right:6px}main:has(#p-today:not([hidden]))>.offtabs,main:has(#p-today:not([hidden]))>footer{max-width:1180px}
.clrow{border-top:1px solid var(--line)}.clrow summary{display:grid;grid-template-columns:250px 150px 230px minmax(0,1fr) 16px;gap:4px 18px;align-items:baseline;padding:11px 0;font-size:13px;cursor:pointer;list-style:none}.clrow summary::-webkit-details-marker{display:none}.clrow summary::after{content:"+";color:var(--mut);font:600 15px var(--sans);text-align:right}.clrow[open] summary::after{content:"\2212"}.clrow summary:hover .clname{color:var(--ac)}.clname{font-weight:700}.cltone.abovenormal{color:var(--g)}.clnames{font-size:12px}.clrow .tdclh{display:none}.clrow .tdclus{border-left:0;padding:0 0 16px;background:none}
.fotag{font:700 9.5px var(--sans);color:var(--mut);border:1px solid var(--line2);border-radius:2px;padding:0 4px;margin-right:3px}
.sx{padding-top:52px}.sl{left:0;right:auto;width:560px;max-width:100%}#q{font:500 14px var(--sans);padding:10px 12px}#q:focus{outline-color:var(--ac)}#q::placeholder{color:var(--mut)}.rb .mab.on[data-ma="32"]{background:var(--blue);border-color:var(--blue);color:var(--on)}.rb .mab.on[data-ma="50"]{background:var(--am);border-color:var(--am);color:var(--on)}.rb .mab.on[data-ma="100"]{background:var(--vio);border-color:var(--vio);color:var(--on)}.rb .mab.on[data-ma="200"]{background:var(--yel);border-color:var(--yel);color:var(--on)}.rb .mab.on[data-ma="233"]{background:var(--teal);border-color:var(--teal);color:var(--on)}.rb .mab.on[data-ma="377"]{background:var(--pink);border-color:var(--pink);color:var(--on)}.rb .mab.on[data-ma="610"]{background:var(--mut);border-color:var(--mut);color:var(--on)}#list{left:0;right:auto;top:44px;width:100%}.chips2{gap:8px 26px;font:600 13px var(--sans);font-variant-numeric:tabular-nums;margin-top:10px}.chips2 div span{font-size:10px;letter-spacing:.04em;margin-bottom:2px}.rsrow{gap:6px 24px;font:12.5px var(--sans);font-variant-numeric:tabular-nums;margin-top:10px;padding-top:9px}.hd1 b{font-size:26px}
@media(max-width:900px){.sx{padding-top:92px}.sl{width:100%}.clrow summary{grid-template-columns:minmax(0,1fr) auto 14px}.cltone{grid-column:1/-1;grid-row:2}.clnames{grid-column:1/-1;grid-row:3}.clrow summary::after{grid-column:3;grid-row:1}}
.tabs{height:42px;box-sizing:border-box;align-items:center}.tdjump{top:calc(42px + env(safe-area-inset-top,0px));z-index:4;margin:0}.tdsec{scroll-margin-top:92px;padding-top:26px}
.sl{width:760px;align-items:center}#q,#universe,#sort,#wlonly{height:40px;box-sizing:border-box}#universe,#sort{font:600 12px var(--sans);letter-spacing:0;background:var(--inset);padding:0 9px;width:170px;max-width:none}#wlonly{width:40px;padding:0;margin:0}
.today,main:has(#p-today:not([hidden]))>.offtabs,main:has(#p-today:not([hidden]))>footer{max-width:1360px!important}.tdlead{max-width:1100px}.tdhero{padding:20px 6px 14px}.tdhero h1{font-size:28px}.tdlead{margin-bottom:12px}
.smseg{margin-left:auto}.smgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(186px,1fr));gap:3px}.smt{display:flex;justify-content:space-between;align-items:center;gap:8px;border:1px solid transparent;border-radius:2px;padding:8px 9px;color:var(--ink);font:600 11.5px var(--sans);cursor:pointer;text-align:left;min-width:0}.smt span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.smt b{font:700 11.5px var(--mono);white-space:nowrap}.smt:hover,.smt.on{border-color:var(--ink)}.smt:focus-visible{outline:2px solid var(--ac)}
.smgrid .small{grid-column:1/-1;background:none;border:0;color:var(--ac);font:800 10px var(--sans);letter-spacing:.08em;padding:9px 0;text-align:left;cursor:pointer}.smopen{padding:10px 12px;margin-top:6px;background:var(--panel);font-size:12.5px;line-height:2}.smst{display:inline-block;margin-left:14px;white-space:nowrap}
.clrows{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:36px;align-items:start}.clrow[open]{grid-column:1/-1}.clrow summary{grid-template-columns:minmax(0,1fr) auto 210px 16px;gap:2px 16px;padding:9px 0}.clnames{grid-column:1/4;grid-row:2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.clrow summary::after{grid-column:4;grid-row:1}
.ptch .resultmark{height:15px;font-size:8.5px!important}
@media(min-width:1100px){.instory{columns:2;column-gap:40px;max-width:none!important}.instory p{break-inside:avoid;max-width:none}}
.tdnum{display:flex;align-items:baseline;gap:10px}.tdact .tdbig{font-size:22px;margin:4px 0}.tdact{padding:12px 14px}.tdrd li{padding:5px 0}
.alttiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:4px 0 14px}.alttile{background:var(--panel);border-top:1px solid var(--line2);padding:10px 12px;font-size:12px;line-height:1.5;min-width:0}.alttile>b{display:block;font-size:19px;line-height:1.35}.altnote{max-width:900px;font-size:12.5px;line-height:1.55;margin:8px 0 14px}#water-legend{margin:0 0 8px}.restab td,#air-table td{color:var(--ink)}.ptkind{font-size:11.5px;color:var(--mut);margin-top:2px}.newrecent{margin:18px 0 4px}
@media(min-width:1100px){.mgrid.resgrid{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(max-width:700px){.alttiles{grid-template-columns:repeat(2,minmax(0,1fr))}.alttile>b{font-size:16px}}
.ptfbar{float:left;margin:0 14px 10px 0}.ptchips{margin:0 0 12px;align-items:center}.ptmode{margin-left:auto;display:flex;gap:6px}.ptcgrid{clear:both;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px}.ptview{clear:none}.ptview>[data-view]{clear:both}
.ptc{padding:10px 12px;margin:0;min-width:0}.ptch{display:flex;flex-wrap:wrap;row-gap:4px;align-items:center;gap:8px;font-size:12px;white-space:nowrap}.ptch>b{font-size:13.5px}.ptcs{margin-left:auto;display:flex;gap:5px;align-items:center}.ptcc{aspect-ratio:380/210;margin:6px 0 4px}.ptcc svg{display:block;width:100%;height:auto}.ptci{font-size:11.5px;color:var(--mut);line-height:1.45}.ptci b{color:var(--ink);font-weight:600}.ptci b.pup{color:var(--g)}
@media(max-width:900px){.clrows{grid-template-columns:minmax(0,1fr)}.clrow summary{grid-template-columns:minmax(0,1fr) auto 14px}.cltone{grid-column:1/3;grid-row:2}.clnames{grid-column:1/3;grid-row:3}.clrow summary::after{grid-column:3}.sl{width:100%}.sl #q{flex:1 1 calc(100% - 52px)}.sl #universe,.sl #sort{flex:1 1 0;width:auto;min-width:0}.smgrid{grid-template-columns:repeat(2,minmax(0,1fr))}.smseg{margin-left:0;flex-basis:100%}.tdsech{flex-wrap:wrap}.ptmode{margin-left:0}.sx{padding-top:96px}#list{top:92px}}
@media(max-width:700px){.ptfbar{float:none;width:max-content}.ptchips{flex-wrap:nowrap;overflow-x:auto}.ptchips>*{flex:0 0 auto}.ptmode{order:-1}}
/* House style: one typeface with figures that line up, one page width, one set of headings, tables, cards and controls. It comes last so every tab follows it. */
table,.mknum,.smt b,.tdbig,.hd1,.chips2,.tdrd li>b{font-variant-numeric:tabular-nums}svg text{font-family:var(--sans)}
main,.today{max-width:1400px!important}.today,main:has(#p-today:not([hidden]))>.offtabs,main:has(#p-today:not([hidden]))>footer{max-width:none!important}header,.tabs{padding-left:max(16px,calc(50% - 684px));padding-right:max(16px,calc(50% - 684px))}.tdhero,.tdjump{padding-left:0;padding-right:0}.offtabs,footer{padding-left:0;padding-right:0}
.panel>h2,.subview>h2,.tdhero h1{font:800 26px/1.15 var(--sans);letter-spacing:-.015em;margin:18px 0 4px}.tdsech h2{font-size:20px}.subl,h2 .sub{font:400 13px/1.45 var(--sans);letter-spacing:0;color:var(--mut);margin:0 0 10px}.hmeta,.meta{font:400 12px var(--sans);color:var(--mut)}.desc{max-width:980px;line-height:1.5}
h3.fuh,h3.cashsub,h3.cashsub.track,.excomment h3,.signalsub{font:700 16px/1.3 var(--sans);letter-spacing:0;color:var(--ink);margin:26px 0 8px}.excomment h3{margin:0 0 8px}.ititle,.fqhead b{font:700 13px var(--sans);letter-spacing:0}.ct{font:700 14px var(--sans);letter-spacing:0}
.tdsec{padding-left:0;padding-right:0}.card,.tw,#sh,#insights,#fundq,.callhead,.callsection,.callnone,.callcard,.callrow,.hcard,.basecard,.h52card,.tdfocus{border-top:1px solid var(--line2)}.tdfocus.up{border-top-color:var(--g)}.tdfocus.down,.tdfocus.short{border-top-color:var(--r)}.excomment,.expnote{border-left:3px solid var(--am);background:var(--panel)}.expnote{max-width:980px}
table{font-size:12.5px}th{font:600 10.5px var(--sans);letter-spacing:.05em;border-bottom:1px solid var(--line2)}td{padding:8px}td b a.stk,td>a.stk{font-weight:700}
.seg,.outlookrow button,.guidancerow button{font:600 11.5px var(--sans);letter-spacing:0;color:var(--ink);border:1px solid var(--line2);border-radius:3px;background:var(--panel);padding:7px 11px}.seg:hover{background:var(--raise)}.seg.on{background:var(--ink);color:var(--on)}
.subtab,.exswitchbtn,.ptfbtn,.fochip,.ptchip,.basetab,.h52tab,.exrbtn,.urchip{font:700 10.5px var(--sans);letter-spacing:.05em}.subtab,.exswitchbtn,.ptfbtn,.basetab,.h52tab{padding:9px 15px}.ptfbtn.on,.exrbtn.on{background:var(--ink);border-color:var(--ink);color:var(--on)}
.panel select,.panel input:not([type=checkbox]){font:500 12.5px var(--sans);letter-spacing:0;text-transform:none;background:var(--inset);color:var(--ink);border:1px solid var(--line2);border-radius:3px;padding:7px 9px}#q{font-size:14px!important;padding:10px 12px!important}
.exstatus{border:0;padding:0;font:400 12px var(--sans);letter-spacing:0;color:var(--mut)}
.mkstrip{display:grid;grid-template-columns:1.35fr 1fr 1fr 1fr;gap:1px;background:var(--line);border:1px solid var(--line);margin:12px 0 14px}.mkc{background:var(--panel);padding:12px 14px;min-width:0}.mkc.caution{box-shadow:inset 3px 0 var(--am)}.mkc.weak{box-shadow:inset 3px 0 var(--r)}.mklab{font-size:12px;color:var(--mut)}.mknum{display:flex;align-items:baseline;gap:8px;margin:3px 0 6px;font-size:12.5px}.mknum b{font-size:22px;font-weight:700;letter-spacing:-.01em}.mkline{display:block;width:100%;height:56px}.mkc small{display:block;font-size:11.5px;color:var(--mut);margin-top:6px}.mkc small.mkwarn{color:var(--am)}.mkc.weak small.mkwarn{color:var(--r)}.mkbar{display:flex;gap:2px;height:14px;margin:21px 0}.mkbar i{display:block;min-width:0}
.tdlead{margin:0 0 6px}.tdlead a{color:inherit;text-decoration:underline;text-decoration-color:var(--line2);text-underline-offset:3px}.tdlead a:hover{text-decoration-color:var(--ac)}
.tdchip{flex-direction:row;align-items:center;justify-content:space-between;gap:12px;border-top:1px solid var(--line2);padding:10px 12px}.tdchip>div{min-width:0}.tdchip>div>b{display:block;margin-bottom:2px}.pline{flex:0 0 auto;display:block}.tdrd li{display:flex;align-items:center;gap:4px}.tdrd .rdt{flex:1;min-width:0}
@media(max-width:1000px){.mkstrip{grid-template-columns:1fr 1fr}}@media(max-width:700px){.panel>h2,.subview>h2,.tdhero h1{font-size:22px}.mkc{padding:10px 11px}.mknum{flex-wrap:wrap;gap:2px 7px}.mknum b{font-size:19px}.mkline{height:44px}.tdchips{grid-template-columns:minmax(0,1fr)}}
/* Stocks: chart first, words in the side column. */
.chartgrid{align-items:start}.sidecol{min-width:0}.sidecol>*{margin-bottom:10px!important}.sidecol .screensrow{padding:12px}.sidecol .rdbox small{font-size:11px;line-height:1.4}.sidecol .rdbox li{display:grid;grid-template-columns:22px 92px minmax(0,1fr);gap:8px}.sidecol .scrchip{text-align:left;white-space:normal}
.guidancerow,.outlookrow{flex-wrap:wrap;white-space:normal;overflow:visible;line-height:1.45;padding:10px 12px}.guidancerow>*,.outlookrow>*{flex:0 1 auto;min-width:0}.guidancerow>b,.guidancerow>span{flex-basis:100%}.guidancerow button,.outlookrow button{margin-left:auto}
.charts #insights{margin-top:10px;columns:2;column-gap:24px}#insights>*{break-inside:avoid}#insights .ititle{break-after:avoid}.charts #insights .mahere{margin-top:0;border-top:0;padding-top:12px}
#peers{background:var(--panel);border-top:1px solid var(--line2);padding:12px 14px;margin-top:10px}.peerhd{display:flex;flex-wrap:wrap;gap:2px 10px;align-items:baseline;margin-bottom:6px;font-size:12px}.peerhd b{font-size:14px}.peerrow{display:block}.peerdot{cursor:pointer}.peerdot:hover circle:last-child{fill-opacity:1;stroke:var(--ink)}
/* Accumulation cards and record. */
.accbar{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;font-size:12px;margin:4px 0}.accbar .exswitch{display:inline-flex;margin:0}.ackey{display:inline-block;width:0;height:0;border:4px solid transparent;border-bottom:7px solid var(--ac);border-top:0;margin:0 5px 0 0}.ackey.avg{width:16px;border:0;border-top:2px dashed var(--blue);margin:0 5px 3px 10px}.acc .ptcs .newcash{margin:0}
.arec{background:var(--panel);border-top:1px solid var(--line2);max-width:980px}.arow{display:grid;grid-template-columns:150px repeat(3,minmax(0,1fr));gap:18px;padding:12px 14px;border-bottom:1px solid var(--line);align-items:center}.arow:last-child{border:0}.ahead{font-size:12px;color:var(--mut);padding:9px 14px}.aname small,.acell small{display:block;font-size:11.5px;color:var(--mut);margin-top:3px}.acell b{font-size:18px}.abar{display:block;position:relative;height:5px;background:var(--line);margin-top:5px}.abar i{display:block;height:100%;background:var(--slate2)}.abar:after{content:"";position:absolute;left:50%;top:-3px;width:1.5px;height:11px;background:var(--ink)}.arec+.desc{margin-top:8px}
/* MCX expiry calendar, beside the weekday chart. */
.exduo{display:grid;grid-template-columns:1fr 1fr;gap:10px;align-items:start;margin-top:26px}.exduo .exwdwrap{width:100%;margin:0}.exduo>*{min-width:0;margin:0}.xcg{display:grid;gap:4px;padding:10px 12px 12px}.xcg i{font:400 11px var(--sans);color:var(--mut);padding:0 6px}.xcd{background:var(--inset);min-height:46px;padding:5px 6px;min-width:0;font-size:11px}.xcd span{color:var(--mut)}.xcd.past{opacity:.45}.xcd.has{background:var(--raise)}.xcd.has span{color:var(--ink)}.xcd.now{box-shadow:inset 0 0 0 1.5px var(--ac)}.xcd b,.xkey b{display:block;font-weight:600;font-size:11px;line-height:1.3;margin-top:3px;padding-left:7px;border-left:3px solid var(--am);overflow-wrap:break-word}.xcal b.energy{border-color:var(--blue)}.xcal b.metal{border-color:var(--vio)}.xkey{display:flex;gap:12px}.xkey b{margin:0;font-weight:400;color:var(--mut)}
@media(max-width:900px){.exduo{grid-template-columns:1fr}}@media(max-width:700px){.arow{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px 10px}.aname{grid-column:1/-1}.ahead>div:first-child{display:none}.acell b{font-size:16px}.xcg{padding:8px;gap:3px}.xcd{padding:4px}.xcd b{font-size:10px;padding-left:5px}.xcal .ch{flex-wrap:wrap}}
/* Hover card. */
#hcard{position:fixed;z-index:60;width:274px;padding:11px 12px;background:var(--raise);border:1px solid var(--line2);box-shadow:0 10px 28px var(--shadow);pointer-events:none;font-size:12px}#hcard svg{display:block;margin:7px 0}.hct{display:flex;gap:9px;align-items:baseline}.hct>b{font-size:14.5px}.hct span:last-child{margin-left:auto;font-weight:600}.hcr{display:flex;flex-wrap:wrap;gap:3px 12px;color:var(--mut)}.hcr b:not(.g):not(.r){color:var(--ink)}.hcs{margin-top:6px;padding-top:6px;border-top:1px solid var(--line2)}
/* Chart words: large enough to read, and with an edge in the card's colour so a line behind them never strikes them out. */
.exsvg text{font:12px var(--sans)}.exsvg text,.shsvg text,.patsvg text{paint-order:stroke;stroke:var(--panel);stroke-width:3px;stroke-linejoin:round}.exsvg text{stroke:var(--inset)}.exnote{padding:9px 12px 0;font-size:12px;color:var(--mut);background:var(--inset)}.exnote b{font-weight:700}.exwd svg{margin:0}.exwdwrap+.why,.exduo+.why{margin-top:12px}
/* An explanation behind a small i. */
.why{margin:0 0 10px}.why>summary{display:inline-flex;align-items:center;gap:7px;cursor:pointer;list-style:none;color:var(--mut);font-size:12.5px}.why>summary::-webkit-details-marker{display:none}.why>summary>.subl,.why>summary>h3{margin-bottom:0!important}.why>summary>i{flex:0 0 auto;display:grid;place-items:center;width:16px;height:16px;border:1px solid var(--line2);border-radius:50%;font:700 10px/1 var(--sans);color:var(--mut)}.why>summary:hover>i,.why[open]>summary>i{border-color:var(--ac);color:var(--ac)}.why>summary:has(h3)>i{margin-top:26px}.why>.desc{margin:7px 0 4px;padding-left:12px;border-left:2px solid var(--line2)}.why.care>summary{color:var(--am)}.why.care>summary>i{border-color:var(--am);color:var(--am)}.why+.why{margin-top:-2px}
.tico,#moretabs{display:none}nav.tabs em{font-style:normal}
/* Chart settings on the Stocks tab. */
.rb{letter-spacing:0;font:500 12px var(--sans)}#cset{margin-left:8px}.cset{gap:10px 24px;padding:10px 12px;margin:0 0 8px;background:var(--panel);border:1px solid var(--line)}.cset[hidden]{display:none}.csg{display:flex;align-items:center;flex-wrap:wrap;gap:6px}.csg>.mut{margin-right:3px}.sl{width:min(560px,100%)}@media(min-width:901px){#sv-chart .sx{margin-top:0;padding-top:0!important}#sv-chart .sl{top:-52px;left:190px}}
/* Every tab opens the same way: title, one line, one row of buttons. */
.panel>h2{margin:18px 0 4px}.panel>h2+.subl,.panel>h2+.why{margin-bottom:10px}.panel>.subtabs,.btnrow .subtabs,.btnrow .h52tabs,.panel>.exswitch{margin:0}.panel>.subtabs,.panel>.exswitch,.btnrow{margin:0 0 14px}.btnrow{display:flex;flex-wrap:wrap;gap:8px 14px}.btnrow:has(.subtab.on[data-sub="copy"]) .h52tabs{display:none}.whys{display:flex;flex-wrap:wrap;gap:0 22px}.whys .why{margin:0 0 10px}.whys .why[open]{flex-basis:100%}
/* One quiet label; only something new is filled in. */
.resultmark,.today .resultmark,.ptch .resultmark,.setupstate,.setupstate.active,.setupstate.cool,.expbadge,.expbadge.red,.rsig,.fotag{display:inline-block!important;height:auto;min-width:0;margin:0 0 0 6px;padding:1px 6px;border:1px solid var(--line2);border-radius:3px;background:none;color:var(--mut)!important;font:500 10.5px/1.45 var(--sans)!important;letter-spacing:0;text-transform:none;vertical-align:1px;white-space:nowrap}.setupstate.active::before{content:"";display:inline-block;width:6px;height:6px;margin-right:5px;border-radius:50%;background:var(--g);vertical-align:1px}h2 .expbadge{vertical-align:5px}.newcash{padding:2px 6px;border-radius:3px;font:600 10.5px/1.45 var(--sans);letter-spacing:0}
.ptst,.ptst.up,.ptst.down,.ptst.near,.ptst.mut,.basestage,.basestage.fresh{padding:1px 6px;border:1px solid var(--line2);border-radius:3px;background:none;font:600 10.5px/1.45 var(--sans);letter-spacing:0}
.scrchip,.scrchip.up,.scrchip.down,.scrchip.near,.scrchip.mut{border:1px solid var(--line2);border-radius:3px;background:none;color:var(--ink);font:400 11.5px/1.45 var(--sans);text-align:left;padding:4px 9px}.scrchip b{font-weight:600}.scrchip::before{content:"";display:inline-block;width:6px;height:6px;margin-right:6px;border-radius:50%;background:var(--mut);vertical-align:1px}.scrchip.up::before{background:var(--g)}.scrchip.down::before{background:var(--r)}.scrchip.near::before{background:var(--am)}.scrchip:hover{filter:none;background:var(--raise)}
/* Sector map drawn to size. */
.smgrid{display:block;position:relative}.smt{position:absolute;box-sizing:border-box;flex-direction:column;align-items:flex-start;justify-content:space-between;gap:1px;padding:5px 7px;font:600 11.5px/1.18 var(--sans);overflow:hidden}.smt span{white-space:normal;overflow:visible;text-overflow:clip}.smends{display:flex;flex-wrap:wrap;gap:4px 24px;margin:8px 0 0;font-size:12.5px;color:var(--mut)}.smends b{font-weight:600}.smends .small{background:none;border:0;padding:6px 0;color:var(--ac);font:600 12px var(--sans);cursor:pointer}
.hph{display:none}
@media(max-width:700px){.hph{display:table}p.hph{display:block;font-size:12px;margin:6px 0 0}.hcards,.hdk{display:none!important}.hflip{width:100%;table-layout:fixed;font-size:12.5px;border-collapse:collapse;background:var(--panel)}.hflip th,.hflip td{padding:8px 3px;text-align:right;white-space:normal}.hflip th{font-size:10.5px;letter-spacing:0;text-transform:none}.hflip tr:last-child td:not(.l){font-size:11px}.hflip .l{width:27%;text-align:left;padding-left:9px;color:var(--mut)}.hflip td:last-child,.hflip th:last-child{padding-right:6px}.today .smseg{flex:0 0 auto}
.sl{width:100%;flex-wrap:nowrap}.sl #q{flex:1 1 auto;min-width:0}.sl #universe{flex:0 0 146px;width:146px;padding-left:8px;padding-right:2px;font-size:12px}.sx{padding-top:50px!important}.rlab{display:none}#cset{margin-left:auto}.cset .csg{width:100%}span.csg>.mut{flex-basis:100%}.csg .mab{min-height:34px}}
@media(max-width:700px){
.exmain .ch{flex-wrap:wrap;gap:8px 14px}.exmain .ch>span:last-child{flex:0 0 auto;font-size:11.5px}
body{padding-bottom:62px}nav.tabs em{display:none}nav.tabs{align-items:stretch;position:fixed;top:auto;bottom:0;left:0;right:0;z-index:40;height:auto;display:grid;grid-template-columns:repeat(20,1fr);gap:0;padding:4px 6px calc(4px + env(safe-area-inset-bottom,0px));border-top:1px solid var(--line2);border-bottom:0;background:var(--panel);overflow:visible}
nav.tabs .tab,#moretabs{grid-column:span 4;display:flex;flex-direction:column;align-items:center;gap:3px;padding:7px 0 5px;min-width:0;font:600 9.5px var(--sans);letter-spacing:.02em;color:var(--mut);background:none;border:0;cursor:pointer;border-radius:4px}.tico{display:block;width:21px;height:21px}nav.tabs .tab.on{background:none;color:var(--ac)}
nav.tabs .tab:nth-of-type(n+5){display:none}nav.tabs.open .tab:nth-of-type(n+5){display:flex;grid-column:span 5;order:-1;padding:11px 0;margin-bottom:4px;background:var(--raise);border-radius:0}nav.tabs:has(.tab.on:nth-of-type(n+5)) #moretabs,nav.tabs.open #moretabs{color:var(--ac)}
.today .tdjump{display:none}.today.folds .tdsec{padding:0;border-top:1px solid var(--line);scroll-margin-top:8px}.today.folds .tdsec:last-of-type{border-bottom:1px solid var(--line)}.today.folds .tdsech{margin:0;gap:0 12px}.today.folds .tdsech h2{flex:1 0 100%}.tdfold{display:flex;justify-content:space-between;align-items:center;width:100%;min-height:50px;padding:0;background:none;border:0;color:var(--ink);font:700 16.5px var(--sans);text-align:left;cursor:pointer}.tdfold:after{content:"";width:8px;height:8px;margin-right:5px;border:solid var(--mut);border-width:0 2px 2px 0;transform:rotate(45deg) translate(-2px,-2px)}.tdsec.open .tdfold:after{transform:rotate(-135deg) translate(-2px,-2px)}.today.folds .tdsec:not(.open)>*:not(.tdsech),.today.folds .tdsec:not(.open) .tdsech>*:not(h2){display:none!important}.today.folds .tdsec.open{padding-bottom:20px}.today.folds .tdsec.open .tdsech{margin-bottom:12px}
}
"""

JS = r"""
const D=JSON.parse(document.getElementById('data').textContent),ALL=Object.keys(D.stocks);
/* A stock's price, delivery and open-interest arrays arrive as one string (S.a) and are parsed only when the stock is first opened. Open, high and low are sent as paise from the close;
   the delivery ratio (delivered shares against the mean of the previous 20 sessions, at least 15 of them present) and each day's direction (up, down, or flat when the move is under half the
   prior 60-session standard deviation) are rebuilt here instead of being sent. Same rules as the build. */
function ensureStock(k){const S=D.stocks[k];if(!S||!S.a)return S;Object.assign(S,JSON.parse(S.a));delete S.a;const n=S.c.length,c=S.c,q=S.dq;
 const rat=new Array(n).fill(null),d=new Array(n).fill(null),ret=new Array(n).fill(null);
 for(let i=0;i<n;i++){if(q[i]!=null&&i>=15){let s=0,m=0;for(let j=Math.max(0,i-20);j<i;j++)if(q[j]!=null){s+=q[j];m++}if(m>=15&&s>0)rat[i]=q[i]/(s/m)}
  if(i>0&&c[i]!=null&&c[i-1]!=null)ret[i]=c[i]/c[i-1]-1}
 for(let i=1;i<n;i++){if(ret[i]==null)continue;let s=0,s2=0,m=0;for(let j=Math.max(1,i-60);j<i;j++)if(ret[j]!=null){s+=ret[j];s2+=ret[j]*ret[j];m++}
  let sd=null;if(m>=30){const v=(s2-s*s/m)/(m-1);sd=Math.sqrt(Math.max(0,v))}
  d[i]=sd!=null&&Math.abs(ret[i])<0.5*sd?0:Math.sign(ret[i])}
 S.rat=rat;S.d=d;if(S.o)for(const f of ['o','h','l'])S[f]=S[f].map((d,i)=>d==null||S.c[i]==null?null:Math.round(S.c[i]*100+d)/100);return S}
const COL={32:'var(--blue)',50:'var(--am)',100:'var(--vio)',200:'var(--yel)',233:'var(--teal)',377:'var(--pink)',610:'var(--mut)'};
const G='var(--g)',R='var(--r)',GL='color-mix(in srgb,var(--g) 64%,transparent)',RL='color-mix(in srgb,var(--r) 64%,transparent)',GR='var(--gry)',GRL='color-mix(in srgb,var(--gry) 46%,transparent)';
let cur=null,rng=252,thr=1.25,universe=document.getElementById('universe').value,SY=D.universes[universe]||ALL,selectedMas=new Set([50,200]);
try{const saved=JSON.parse(localStorage.getItem('desk-mas'));if(Array.isArray(saved))selectedMas=new Set(saved.map(Number))}catch(e){}
function tab(t){const b=document.querySelector('.tab[data-t="'+t+'"]');if(b)b.click()}
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{ensurePanel(b.dataset.t);document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x===b));document.querySelectorAll('.panel').forEach(p=>p.hidden=p.id!=='p-'+b.dataset.t);if(b.dataset.t==='stocks'){draw()}if(b.dataset.t==='alt'){drawAlt()}if(b.dataset.t==='credit'){loadCredit()}});
/* ---------- results calendar ---------- */
function istToday(){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata'}).format(new Date());return Date.UTC(+p.slice(0,4),+p.slice(5,7)-1,+p.slice(8,10))}
function daysTo(iso){return Math.round((Date.UTC(+iso.slice(0,4),+iso.slice(5,7)-1,+iso.slice(8,10))-istToday())/864e5)}
function inLabel(n){return n===0?'TODAY':n===1?'TOMORROW':'IN '+n+' DAYS'}
const PT_NAMES={ascending:'ASC TRIANGLE',descending:'DESC TRIANGLE',rectangle:'RECTANGLE'};
let WK=null;
function weekMap(){if(WK)return WK;const wk=[],first=[],last=[];let prev=null;
 D.dates.forEach((d,i)=>{const t=new Date(d+'T00:00:00Z'),f=new Date(t.getTime()+((5-t.getUTCDay()+7)%7)*864e5).toISOString().slice(0,10);if(f!==prev){first.push(i);last.push(i);prev=f}else last[last.length-1]=i;wk.push(first.length-1)});return WK={wk,first,last}}
function weeklyBars(S){if(S._w)return S._w;const m=weekMap(),n=m.first.length,o=[],h=[],l=[],c=[];
 for(let w=0;w<n;w++){let hi=null,lo=null;for(let i=m.first[w];i<=m.last[w];i++){if(S.h[i]!=null)hi=hi==null?S.h[i]:Math.max(hi,S.h[i]);if(S.l[i]!=null)lo=lo==null?S.l[i]:Math.min(lo,S.l[i])}
  o.push(S.o[m.first[w]]);c.push(S.c[m.last[w]]);h.push(hi);l.push(lo)}return S._w={o,h,l,c}}
/* One pattern drawn on its own small chart: the candles of the timeframe it was found on (weekly patterns get weekly candles), the two lines with the shape filled in, the touch points, where the break happened, and the target. */
const PTC=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;PTC.unobserve(e.target);const d=e.target.dataset,S=ensureStock(d.s),p=S&&(S.pt||[]).find(x=>x.k===d.k&&x.tf===d.tf);if(p)e.target.querySelector('.ptcc').innerHTML=patChart(S,p,true)}),{rootMargin:'400px'});
/* `small` is the version for grids: no words over the candles, a 50-day (10-week) average, and delivered shares underneath instead of the whole-history strip. */
function patChart(S,p,small){const wkly=p.tf==='w',B=wkly?weeklyBars(S):{o:S.o,h:S.h,l:S.l,c:S.c},m=wkly?weekMap():null,idx=i=>wkly?m.wk[i]:i,n=B.c.length;
 const lines=p.lines.map(l=>({a:[idx(l.a[0]),l.a[1]],b:[idx(l.b[0]),l.b[1]],role:l.role})),i0=Math.min(lines[0].a[0],lines[1].a[0]),span=n-1-i0,from=Math.max(0,i0-Math.max(5,Math.round(span*.22)));
 let lo=1e18,hi=-1e18;for(let i=from;i<n;i++){if(B.h[i]!=null)hi=Math.max(hi,B.h[i]);if(B.l[i]!=null)lo=Math.min(lo,B.l[i])}lines.forEach(l=>[l.a[1],l.b[1]].forEach(v=>{hi=Math.max(hi,v);lo=Math.min(lo,v)}));
 const ext=hi-lo;if(p.tg!=null&&p.tg>lo-ext*.4&&p.tg<hi+ext*.4){hi=Math.max(hi,p.tg);lo=Math.min(lo,p.tg)}const pad=(hi-lo)*.06;lo-=pad;hi+=pad;
 const DV=small?34:0,W=380,H=190+(small?20:0),L=4,Rr=46,T=8,Bt=18+DV,x=i=>L+(i-from+.5)*(W-L-Rr)/(n-from),y=v=>T+(1-(v-lo)/(hi-lo))*(H-T-Bt),bw=Math.max(1.6,(W-L-Rr)/(n-from)*.62);
 let g='';for(let k=0;k<=2;k++){const v=lo+(hi-lo)*k/2;g+=`<line x1="${L}" x2="${W-Rr}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${W-Rr+4}" y="${y(v)+3}" fill="var(--mut)" font-size="9" font-family="monospace">${v>=1000?v.toFixed(0):v.toFixed(1)}</text>`}
 const [u,d]=lines;g+=`<polygon points="${x(u.a[0])},${y(u.a[1])} ${x(u.b[0])},${y(u.b[1])} ${x(d.b[0])},${y(d.b[1])} ${x(d.a[0])},${y(d.a[1])}" fill="color-mix(in srgb,var(--ink) 7%,transparent)"/>`;
 if(p.br!=null){const bi=idx(p.br);g+=`<line x1="${x(bi)}" x2="${x(bi)}" y1="${T}" y2="${H-Bt}" stroke="${p.st==='BREAKDOWN'?R:G}" stroke-dasharray="3 3" opacity=".8"/><text x="${Math.min(x(bi)+4,W-Rr-70)}" y="${T+10}" fill="${p.st==='BREAKDOWN'?R:G}" font-size="9" font-family="monospace">${small?'':p.st+' '+(D.dates[p.br]||'').slice(5)}</text>`}
 for(let i=from;i<n;i++){const o=B.o[i],h=B.h[i],l=B.l[i],c=B.c[i];if(o==null||h==null||l==null||c==null)continue;const col=c>=o?G:R;g+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(h)}" y2="${y(l)}" stroke="${col}"/><rect x="${x(i)-bw/2}" y="${y(Math.max(o,c))}" width="${bw}" height="${Math.max(1,Math.abs(y(o)-y(c)))}" fill="${col}"/>`}
 if(small){const len=wkly?10:50,q=wkly?m.first.map((f,k)=>{let t=0;for(let i=f;i<=m.last[k];i++)t+=S.dq[i]||0;return t}):S.dq;let a='',mx=1;for(let i=from;i<n;i++){let t=0,k=0;for(let j=i-len+1;j<=i;j++)if(j>=0&&B.c[j]!=null){t+=B.c[j];k++}const v=t/k;if(k===len&&v>lo&&v<hi)a+=(a?' ':'')+x(i).toFixed(1)+','+y(v).toFixed(1);mx=Math.max(mx,q[i]||0)}
  if(a)g+=`<polyline points="${a}" fill="none" stroke="var(--am)" stroke-width="1.2" stroke-dasharray="4 3"/>`;
  for(let i=from;i<n;i++){const v=q[i];if(v){const h=v/mx*(DV-6);g+=`<rect x="${(x(i)-bw/2).toFixed(1)}" y="${(H-16-h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${B.c[i]>=B.o[i]?G:R}" opacity=".55"/>`}}}
 lines.forEach(l=>{g+=`<line x1="${x(l.a[0])}" y1="${y(l.a[1])}" x2="${x(l.b[0])}" y2="${y(l.b[1])}" stroke="${l.role==='resistance'?R:G}" stroke-width="2"/>`});
 p.th.forEach(([di,pr])=>{const i=idx(di);if(i>=from)g+=`<circle cx="${x(i)}" cy="${y(pr)}" r="3" fill="none" stroke="var(--ink)" stroke-width="1.2"/>`});
 if(p.tg!=null&&p.tg>lo&&p.tg<hi)g+=`<line x1="${L}" x2="${W-Rr}" y1="${y(p.tg)}" y2="${y(p.tg)}" stroke="var(--ac)" stroke-dasharray="5 3"/><text x="${small?L+2:W-Rr-3}" y="${y(p.tg)-4}" text-anchor="${small?'start':'end'}" fill="var(--ac)" font-size="9" font-family="monospace">TARGET ${p.tg.toFixed(0)}</text>`;
 const ds=wkly?D.dates[m.last[from]]:D.dates[from],de=D.dates[D.dates.length-1];
 g+=`<text x="${L+2}" y="${H-4}" fill="var(--mut)" font-size="9" font-family="monospace">${ds}</text><text x="${W-Rr}" y="${H-4}" text-anchor="end" fill="var(--mut)" font-size="9" font-family="monospace">${de}</text>`;
 const flats=lines.filter(l=>Math.abs(l.a[1]-l.b[1])<1e-6*Math.abs(l.a[1])),offs=p.th.map(([di,pr])=>[idx(di),pr]).filter(([i])=>i<from);
 if(!small&&offs.length&&flats.length){flats.forEach(l=>{const yy=y(l.a[1]);if(yy>T&&yy<H-Bt){g+=`<line x1="${L}" x2="${x(l.a[0])}" y1="${yy}" y2="${yy}" stroke="${l.role==='resistance'?R:G}" stroke-width="1.4" stroke-dasharray="4 3" opacity=".8"/><text x="${L+2}" y="${yy-4}" fill="var(--ink)" font-size="9" font-family="monospace">◄ ${offs.length} EARLIER TOUCH${offs.length>1?'ES':''} · OFF THE LEFT OF THIS CHART</text>`}})}
 const main=`<svg viewBox="0 0 ${W} ${H}" class="patsvg" role="img" aria-label="${PT_NAMES[p.k]} ${wkly?'weekly':'daily'}">${g}</svg>`;
 if(small||!offs.length)return main;
 /* the touches that fall before the chart: the same pattern against the whole history, so a level tested years ago is visible */
 const Hm=78,Tm=6,Bm=14,N=B.c.length;let l2=1e18,h2=-1e18;for(let i=0;i<N;i++){const v=B.c[i];if(v!=null){l2=Math.min(l2,v);h2=Math.max(h2,v)}}p.th.forEach(([di,pr])=>{l2=Math.min(l2,pr);h2=Math.max(h2,pr)});
 const x2=i=>L+(i+.5)*(W-L-Rr)/N,y2=v=>Tm+(1-(v-l2)/((h2-l2)||1))*(Hm-Tm-Bm);let q=`<rect x="${x2(from)}" y="${Tm}" width="${W-Rr-x2(from)}" height="${Hm-Tm-Bm}" fill="color-mix(in srgb,var(--am) 12%,transparent)"/>`;
 let pts='';for(let i=0;i<N;i++){const v=B.c[i];if(v!=null)pts+=(pts?' ':'')+x2(i).toFixed(1)+','+y2(v).toFixed(1)}q+=`<polyline points="${pts}" fill="none" stroke="var(--mut)" stroke-width="1.2"/>`;
 flats.forEach(l=>{q+=`<line x1="${L}" x2="${W-Rr}" y1="${y2(l.a[1])}" y2="${y2(l.a[1])}" stroke="${l.role==='resistance'?R:G}" stroke-width="1.2" stroke-dasharray="4 3"/>`});
 p.th.forEach(([di,pr])=>{q+=`<circle cx="${x2(idx(di))}" cy="${y2(pr)}" r="3" fill="none" stroke="var(--ink)" stroke-width="1.2"/>`});
 q+=`<text x="${L+2}" y="${Hm-3}" fill="var(--mut)" font-size="9" font-family="monospace">${wkly?D.dates[weekMap().last[0]]:D.dates[0]}</text><text x="${W-Rr}" y="${Hm-3}" text-anchor="end" fill="var(--mut)" font-size="9" font-family="monospace">${D.dates[D.dates.length-1]}</text>`;
 return main+`<div class="ptfull mut">WHOLE HISTORY · the shaded part is the chart above · ${p.th.length} touches in all, ${offs.length} before it</div><svg viewBox="0 0 ${W} ${Hm}" class="patsvg" role="img" aria-label="The pattern against the whole price history">${q}</svg>`}
function patternPanels(S){const a=S.pt||[];if(!a.length)return '';const tone={BREAKOUT:'up',BREAKDOWN:'down',SETUP:'near','AT TOP':'near','AT BOTTOM':'near'};
 return '<div class="ptpanels"><div class="ititle">Chart patterns</div>'+a.map(p=>`<div class="ptpanel"><div class="pthd"><b>${PT_NAMES[p.k]} · ${p.tf==='w'?'WEEKLY':'DAILY'}</b><span class="ptst ${tone[p.st]||'mut'}">${p.st}</span></div>${p.bx!=null&&(p.st==='BREAKOUT'||p.st==='BREAKDOWN')?`<div class="ptdv"><span class="ptst ${p.cf?'up':'mut'}">${p.cf?'HIGH DELIVERY':'DELIVERY'} ${p.bx}× ON THE BREAK</span></div>`:''}${patChart(S,p)}<div class="ptdet">${escH(p.d||'')}</div></div>`).join('')+'</div>'}
const RDG={pattern:'PATTERN',base:'BASE',delivery:'DELIVERY',oi:'OPEN INTEREST',short:'SHORT SCREENS',sector:'SECTOR'};
function rdBox(r){if(!r)return'';const sg=v=>v>0?'+'+v:v<0?'\u2212'+(-v):'0',cls=r.lean==='CONFLICTING'?'mix':r.score>0?'up':r.score<0?'dn':'';
 return`<div class="rdbox ${cls}"><div class="rdh"><span class="rdlab">STOCK READOUT</span><b class="rdscore">${sg(r.score)}</b><span class="rdlean">${escH(r.lean)}</span><span class="mut rdsplit">up ${sg(r.bull)} · down ${sg(r.bear)}</span></div>`+
 `<ul>${r.why.map(w=>`<li${w[3]?'':' class="rdoff"'}><b class="${w[3]?(w[0]>0?'up':w[0]<0?'dn':''):''}">${w[0]&&w[3]?sg(w[0]):'·'}</b><span class="rdg">${RDG[w[1]]||''}</span>${escH(w[2])}</li>`).join('')}</ul><details class="why"><summary><span>How it is added up</span><i aria-hidden="true">i</i></summary><p class="desc">A tally of what the page's screens say about this stock today. Each kind of evidence counts once (short screens up to two); greyed lines are listed but not added. Not a forecast.</p></details></div>`}
function screensRow(S){const row=document.getElementById('screens-row');row.hidden=true;row.innerHTML='';const f=S.fl||[];if(!f.length&&!S.rd)return;row.hidden=false;row.className='screensrow';
 row.innerHTML=rdBox(S.rd)+(f.length?'<span class="mut scrlab">FLAGGED IN</span>':'')+f.map(x=>`<button type="button" class="scrchip ${x.t}" data-goto-tab="${x.tab}" data-goto-sub="${x.sub||''}" data-goto-sub2="${x.sub2||''}" data-goto-tf="${x.tf||''}" title="${escH(x.d||'')} · open this screen"><b>${escH(x.l)}</b>${x.st?` <i>${escH(x.st)}</i>`:''}${x.d&&!x.st?` <small>${escH(x.d)}</small>`:''}</button>`).join('')}
/* the element holding a sub-tab bar's views: the bar may sit in a shared row of buttons */
function subRoot(bar){return (bar.closest('.btnrow')||bar).parentElement}
function gotoScreen(tab,sub,tf,sub2){const tb=document.querySelector('.tab[data-t="'+tab+'"]');if(!tb)return;tb.click();const p=document.getElementById('p-'+tab);let host=p;if(sub){const sb=p.querySelector('.subtab[data-sub="'+sub+'"]');if(sb){const up=sb.closest('.subview'),ub=up&&p.querySelector(':scope > .subtabs .subtab[data-sub="'+up.dataset.sub+'"]');if(ub)ub.click();sb.click();host=subRoot(sb.closest('.subtabs'))}}
 const cur=host.querySelector(':scope > .subview:not([hidden])');                       /* the visible screen of this tab, not a nested one */
 if(tf&&cur){const fb=cur.querySelector('.ptfbtn[data-tf="'+tf+'"]');if(fb)fb.click()}
 if(sub2&&cur){const sb2=cur.querySelector('.subtab[data-sub="'+sub2+'"]');if(sb2)sb2.click()}window.scrollTo(0,0)}
function resultRow(S){const row=document.getElementById('result-row'),r=S.result;row.hidden=true;row.innerHTML='';row.className='';if(!r)return;const n=daysTo(r.date);if(n<0)return;
 row.hidden=false;row.className='resultrow'+(n<=3?' soon':'');const d=new Date(r.date+'T00:00:00').toLocaleDateString('en-GB',{weekday:'short',day:'2-digit',month:'short'});
 row.innerHTML=`<b>RESULT ${inLabel(n)}</b><span>${escH(d)}${r.status==='DECLARED'?' · DECLARED':''}</span>${r.purpose?`<span>${escH(r.purpose)}</span>`:''}${r.period?`<small>${escH(r.period)}</small>`:''}${r.url?`<a href="${escH(r.url)}" target="_blank" rel="noopener">NSE filing ↗</a>`:''}`}
const OUTLOOK_NAMES={bullish:'BULLISH',optimistic:'OPTIMISTIC',positive:'POSITIVE',muted:'MUTED',cautious:'CAUTIOUS',bearish:'BEARISH'};
function outlookRow(S){const row=document.getElementById('outlook-row'),o=S.call&&S.call.outlook;row.hidden=true;row.innerHTML='';row.className='';if(!o)return;
 const c=o.counts,bits=[`${c.positive} positive`,`${c.neutral} neutral`,`${c.cautious} cautious`,`${c.negative} negative`].filter((t,i)=>[c.positive,c.neutral,c.cautious,c.negative][i]>0),
  g=o.guidance>0?'guidance raised':o.guidance<0?'guidance cut':'',period=(S.call.analysis&&S.call.analysis.call_period)||'';
 row.hidden=false;row.className='outlookrow '+o.label;
 row.innerHTML=`<b>OUTLOOK · ${OUTLOOK_NAMES[o.label]}</b><span>${escH(bits.join(' · '))} of ${o.n} near-term points</span>${g?`<span>${g}</span>`:''}${period?`<small>${escH(period)} call</small>`:''}<button type="button" title="Jump to the next-quarter outlook below the charts">View management's points</button>`;
 row.querySelector('button').onclick=()=>{const t=document.querySelector('#callintel .outlookpanel');if(t)t.scrollIntoView({block:'nearest',behavior:'smooth'})}}
let urState={set:'all',cap:'any',within:'0'};
function renderUpcoming(){const t=document.querySelector('.urtable');if(!t)return;const q=document.getElementById('ur-q').value.trim().toLowerCase();let shown=0;
 t.querySelectorAll('tbody tr').forEach(tr=>{const n=daysTo(tr.dataset.date),cell=tr.querySelector('.rin');cell.textContent=n<0?'PAST':inLabel(n);cell.classList.toggle('soonc',n>=0&&n<=3);
  const w=+urState.within,ok=n>=0&&(urState.set==='all'||(urState.set==='top500'&&tr.dataset.top500==='1')||(urState.set==='fo'&&tr.dataset.fo==='1'))&&(urState.cap==='any'||tr.dataset.cap===urState.cap)&&(!w||n<w)&&(!q||tr.dataset.sym.toLowerCase().includes(q)||tr.dataset.name.includes(q));
  tr.hidden=!ok;if(ok)shown++});document.getElementById('ur-count').textContent=shown+' SHOWN'}
/* ---------- alternative data (experimental): shared pieces ---------- */
const HEAT=D.heat,POWER=D.power,WATER=D.water,AIR=D.air,waterHidden=new Set();let airSel=0;let heatWin=14,heatMetric='mean',powerWin=14,powerCo=null;const heatHidden=new Set(),powerHidden=new Set();
const hT=(v,d=1)=>v==null?'–':(v>=0?'+':'−')+Math.abs(v).toFixed(d)+'°C',hCls=v=>v==null?'':v>.2?'hhot':v<-.2?'hcool':'hflat',hWord=v=>v==null?'–':v>.2?'HOTTER':v<-.2?'COOLER':'ABOUT THE SAME';
const pPct=v=>v==null?'–':(v>=0?'+':'−')+Math.abs(v).toFixed(1)+'%',pCls=v=>v==null?'':v>.5?'pup':v<-.5?'pdn':'hflat',pNum=(v,d=0)=>v==null?'–':Number(v).toLocaleString('en-IN',{minimumFractionDigits:d,maximumFractionDigits:d});
function hCell(v){if(v==null)return '<td class="hc mut">–</td>';const a=Math.min(1,Math.abs(v)/3)*.85;return `<td class="hc" style="background:${v>=0?`color-mix(in srgb,var(--hr) ${Math.round(a*100)}%,transparent)`:`color-mix(in srgb,var(--hb) ${Math.round(a*100)}%,transparent)`}" title="${hT(v,2)}">${v>=0?'+':'−'}${Math.abs(v).toFixed(1)}</td>`}
function hRolling(values,win){const out=new Array(values.length).fill(null);let sum=0,n=0;for(let i=0;i<values.length;i++){const v=values[i];if(v!=null){sum+=v;n++}if(i>=win){const o=values[i-win];if(o!=null){sum-=o;n--}}if(i>=win-1&&n===win)out[i]=sum/win}return out}
const H_MONTHS=[0,31,59,90,120,151,181,212,243,273,304,334],H_NAMES=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function hDate(i){let m=11;while(H_MONTHS[m]>i)m--;return (i-H_MONTHS[m]+1)+' '+H_NAMES[m]}
function hMatched(cur,other){let g=0,n=0,w=0,b=0;for(let i=0;i<cur.length;i++){if(cur[i]!=null&&other[i]!=null){g+=cur[i]-other[i];b+=other[i];n++;if(cur[i]>other[i])w++}}return n?{gap:g/n,warm:100*w/n,n,pct:b?g/b*100:null}:null}
const Y_COLS=['var(--org)','var(--slate2)','var(--slate)'],Y_W=[2.6,1.8,1.4];
/* One year-vs-year line chart: three years on a shared Jan-Dec axis, a trailing mean, hover values. o = {years, raw, win, hidden, h, small, zero, unit, tip(vals,i)} */
function yoyDraw(box,o){const ys=o.raw.map(a=>hRolling(a,o.win)),W=Math.max(220,Math.floor(box.clientWidth)),Ht=o.h,L=o.small?34:46,R=6,T=8,B=18;
 let lo=1e12,hi=-1e12;ys.forEach((a,k)=>{if(!o.hidden.has(k))a.forEach(v=>{if(v!=null){lo=Math.min(lo,v);hi=Math.max(hi,v)}})});if(lo>hi){lo=0;hi=1}const pad=(hi-lo)*.08||1;lo-=pad;hi+=pad;if(o.zero)lo=Math.max(0,lo);if(o.unit==='%')hi=Math.min(100,hi);
 const x=i=>L+i*(W-L-R)/364,y=v=>T+(1-(v-lo)/(hi-lo))*(Ht-T-B),fmt=v=>(hi-lo>20?v.toFixed(0):v.toFixed(1))+(o.unit||'');
 let g='';for(let k=0;k<=3;k++){const v=lo+(hi-lo)*k/3;g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${y(v)+3}" fill="var(--mut)" font-size="9" text-anchor="end" font-family="monospace">${fmt(v)}</text>`}
 H_MONTHS.forEach((m,i)=>{if(!o.small||i%2===0)g+=`<text x="${x(m)}" y="${Ht-6}" fill="var(--mut)" font-size="9" font-family="monospace">${H_NAMES[i]}</text>`});
 for(let k=2;k>=0;k--){if(o.hidden.has(k))continue;let d='',pen=false;ys[k].forEach((v,i)=>{if(v==null){pen=false;return}d+=(pen?'L':'M')+x(i).toFixed(1)+','+y(v).toFixed(1);pen=true});g+=`<path d="${d}" fill="none" stroke="${Y_COLS[k]}" stroke-width="${Y_W[k]}" stroke-linejoin="round"/>`}
 box.innerHTML=`<svg viewBox="0 0 ${W} ${Ht}" role="img" aria-label="${escH(o.label||'')} rolling ${o.win}-day, ${o.years.join(' versus ')}">${g}<line class="yx" y1="${T}" y2="${Ht-B}" stroke="var(--line2)" visibility="hidden"/><rect class="yhit" x="${L}" y="${T}" width="${W-L-R}" height="${Ht-T-B}" fill="transparent"/></svg><div class="ytip" hidden></div>`;
 const hit=box.querySelector('.yhit'),tip=box.querySelector('.ytip'),line=box.querySelector('.yx');
 const move=e=>{const r=hit.getBoundingClientRect(),i=Math.max(0,Math.min(364,Math.round((e.clientX-r.left)/r.width*364)));line.setAttribute('x1',x(i));line.setAttribute('x2',x(i));line.setAttribute('visibility','visible');tip.hidden=false;tip.style.left=Math.min(W-150,Math.max(0,x(i)+8))+'px';tip.innerHTML=`<b>${hDate(i)}</b>`+o.tip(ys.map(a=>a[i]),i)};
 hit.onmousemove=move;hit.onmouseleave=()=>{tip.hidden=true;line.setAttribute('visibility','hidden')};hit.ontouchmove=e=>move(e.touches[0])}
function yoyLegend(el,years,hidden,key,win){el.innerHTML=years.map((y,k)=>`<button type="button" class="hleg${hidden.has(k)?' off':''}" data-yl="${key}" data-k="${k}"><i style="background:${Y_COLS[k]}"></i>${y}</button>`).join('')+`<span class="mut">click a year to hide it · ${win}-day trailing mean · Feb 29 removed</span>`}
function winButtons(attr,cur){return [14,30].map(w=>`<button type="button" class="seg${w===cur?' on':''}" data-${attr}="${w}">${w}-DAY</button>`).join('')}
/* ---------- alternative data: temperature ---------- */
const HEAT_SIX=['Delhi','Mumbai','Bengaluru','Hyderabad','Chennai','Kolkata'];
function heatSix(){return HEAT_SIX.map(n=>HEAT.cities.find(c=>c.name===n)).filter(Boolean)}
/* On phones a region is a column and a measure is a row, so five regions fit without scrolling sideways. */
const hD=v=>v==null?'\u2013':hT(v).replace('°C','°');
function hFlip(regs,cells){const cols=regs.map(([n,r])=>[n,cells(r)]).filter(c=>c[1]);if(!cols.length)return '';return `<table class="hflip hph"><thead><tr><th class="l">°C</th>${cols.map(c=>`<th>${escH(c[0].replace('ALL ',''))}</th>`).join('')}</tr></thead><tbody>${cols[0][1].map((m,i)=>`<tr><td class="l">${m[0]}</td>${cols.map(c=>`<td class="${c[1][i][2]||''}">${c[1][i][1]}</td>`).join('')}</tr>`).join('')}</tbody></table>`}
function renderHeat(){const root=document.getElementById('heat-root');if(!root||!HEAT)return;
 const Y=HEAT.years,regs=[['ALL INDIA',HEAT.all],...['North','East','West','South'].filter(k=>HEAT.regions[k]).map(k=>[k.toUpperCase(),HEAT.regions[k]])];
 const cards=regs.map(([n,r])=>`<div class="hcard"><h4>${n}<small>${r.n} cities</small></h4><div class="hbig ${hCls(r.p1)}">${hT(r.p1)}</div><div class="hsub">${Y[0]} vs ${Y[1]}, same days so far · <b class="${hCls(r.p1)}">${hWord(r.p1)}</b></div><div class="hrow"><span>vs ${Y[2]}</span><b class="${hCls(r.p2)}">${hT(r.p2)}</b></div><div class="hrow"><span>Warmer days vs ${Y[1]}</span><b>${r.w1==null?'–':Math.round(r.w1)+'%'}</b></div><div class="hrow"><span>Year to date vs 1991–2020</span><b class="${hCls(r.ytd)}">${hT(r.ytd)}</b></div><div class="hrow"><span>Last 30 days vs normal</span><b class="${hCls(r.last30)}">${hT(r.last30)}</b></div></div>`).join('');
 const seasonTable=(key,title,summer)=>{const rows=regs.map(([n,r])=>{const s=r.seasons[key];if(!s)return '';const d=s.d_prev,read=summer?(d>.2?'HOTTER · cooling tailwind':d<-.2?'COOLER · cooling headwind':'ABOUT THE SAME'):(d<-.2?'COLDER · heating tailwind':d>.2?'WARMER · heating headwind':'ABOUT THE SAME');
   return `<tr><td class="l"><b>${n}</b></td><td>${s.label}${s.partial?` <span class="mut">(${s.days} days so far)</span>`:''}</td><td>${s.mean.toFixed(1)}°C</td><td class="${hCls(d)}">${hT(d)}</td><td class="${hCls(s.d_norm)}">${hT(s.d_norm)}</td><td class="${hCls(s.max_prev)}">${hT(s.max_prev)}</td>${summer?`<td>${s.hot.toFixed(1)} <span class="mut">(${s.hot_prev>=0?'+':'−'}${Math.abs(s.hot_prev).toFixed(1)})</span></td>`:''}<td class="l"><b class="${summer?hCls(d):hCls(-d)}">${read}</b></td></tr>`}).join('');
  const first=regs[0][1].seasons[key];return `<h3 class="fuh">${title}${first?` · ${first.label} vs ${first.prev_label}`:''}</h3><div class="card hdk"><div class="tw"><table><thead><tr><th class="l">REGION</th><th>SEASON</th><th>AVG TEMP</th><th>VS LAST SEASON</th><th>VS 1991–2020</th><th>AVG MAX VS LAST</th>${summer?'<th>DAYS ≥40°C PER CITY (VS LAST)</th>':''}<th class="l">TEMPERATURE READ</th></tr></thead><tbody>${rows}</tbody></table></div></div>`+hFlip(regs,r=>{const s=r.seasons[key];if(!s)return null;const d=s.d_prev,wd=d>.2?(summer?'Hotter':'Warmer'):d<-.2?(summer?'Cooler':'Colder'):'Same';return [['Average',s.mean.toFixed(1)+'°'],['Against last season',hD(d),hCls(d)],['Against 1991\u20132020',hD(s.d_norm),hCls(s.d_norm)],['Average high, against last',hD(s.max_prev),hCls(s.max_prev)],...(summer?[['Days at 40° or more',s.hot.toFixed(1)]]:[]),['Read',wd,summer?hCls(d):hCls(-d)]]})+(regs[0][1].seasons[key]&&regs[0][1].seasons[key].partial?`<p class="mut hph">${regs[0][1].seasons[key].days} days so far</p>`:'')};
 const grid='<div class="card"><div class="tw"><table class="hgrid"><thead><tr><th class="l">CITY</th>'+HEAT.months.map(m=>`<th>${H_NAMES[+m.slice(5)-1].toUpperCase()}<div class="mut">${m.slice(2,4)}</div></th>`).join('')+'</tr></thead><tbody>'+['North','East','West','South'].map(rg=>HEAT.cities.filter(c=>c.region===rg).map((c,i)=>`<tr${i===0?' class="hfirst"':''}><td class="l">${escH(c.name)} <span class="mut">${rg[0]}</span></td>${c.grid.map(hCell).join('')}</tr>`).join('')).join('')+'</tbody></table></div></div>';
 const oni=Object.entries(HEAT.oni),lastO=oni[oni.length-1],six=heatSix();
 root.innerHTML=`<div class="hmeta">Data through <b>${HEAT.asof}</b>${lastO?` · Niño 3.4 (ONI) <b>${lastO[1]>=0?'+':'−'}${Math.abs(lastO[1]).toFixed(2)}</b> for ${lastO[0]}${lastO[1]>=.5?' · El Niño conditions':lastO[1]<=-.5?' · La Niña conditions':''}`:''}</div><div class="hcards">${cards}</div>${hFlip(regs,r=>[[`Against ${Y[1]}, same days`,hD(r.p1),hCls(r.p1)],[`Against ${Y[2]}`,hD(r.p2),hCls(r.p2)],[`Days warmer than ${Y[1]}`,r.w1==null?'\u2013':Math.round(r.w1)+'%'],['Year to date, against normal',hD(r.ytd),hCls(r.ytd)],['Last 30 days, against normal',hD(r.last30),hCls(r.last30)]])}${seasonTable('summer','Cooling season, March–June',true)}${seasonTable('winter','Heating season, December–February',false)}
 <h3 class="fuh">Year against year, six large cities</h3><div class="hctl"><span class="mut">SMOOTHING</span><span id="hwin">${winButtons('hw',heatWin)}</span><span class="mut">METRIC</span><button type="button" class="seg" data-hm="mean">MEAN</button><button type="button" class="seg" data-hm="max">MAX</button><span id="hlegend" class="ylegendrow"></span></div>
 <div class="mgrid c3">${six.map((c,i)=>`<div class="mchart"><div class="mtitle"><b>${escH(c.name)}</b><span class="mut">${c.region}</span></div><div class="ycbox" id="hm${i}"></div><div class="msum" id="hs${i}"></div></div>`).join('')}</div>
 <h3 class="fuh">Monthly temperature against the 1991–2020 normal, °C, last 18 months</h3>${grid}`;
 drawHeat()}
function drawHeat(){const six=heatSix(),Y=HEAT&&HEAT.years;if(!HEAT||!six.length||!document.getElementById('hm0'))return;
 document.querySelectorAll('[data-hm]').forEach(b=>b.classList.toggle('on',b.dataset.hm===heatMetric));
 yoyLegend(document.getElementById('hlegend'),Y,heatHidden,'heat',heatWin);
 six.forEach((c,i)=>{const raw=Y.map(y=>c.years[y][heatMetric]),m1=hMatched(raw[0],raw[1]),m2=hMatched(raw[0],raw[2]),line=(m,y)=>m?`<span class="${hCls(m.gap)}">${hT(m.gap)}</span> vs ${y} · warmer on ${Math.round(m.warm)}% of days`:'';
  yoyDraw(document.getElementById('hm'+i),{years:Y,raw,win:heatWin,hidden:heatHidden,h:190,small:true,unit:'°',label:c.name,
   tip:vals=>vals.map((v,k)=>`<div style="color:${Y_COLS[k]}">${Y[k]}: ${v==null?'–':v.toFixed(1)+'°C'}</div>`).join('')+(vals[0]!=null&&vals[1]!=null?`<div class="mut">vs ${Y[1]} ${hT(vals[0]-vals[1])}</div>`:'')});
  document.getElementById('hs'+i).innerHTML=`<div>${line(m1,Y[1])}</div><div>${line(m2,Y[2])}</div>`})}
/* ---------- monthly and fiscal-quarter generation, with the period in progress estimated from the run-rate ---------- */
const FQ_NAMES=['Q1','Q2','Q3','Q4'];
function dim(y,m){return new Date(Date.UTC(y,m+1,0)).getUTCDate()}
function fq(y,m){return m>=3?{fy:y+1,q:Math.floor((m-3)/3)}:{fy:y,q:3}}
/* Per company: month and fiscal-quarter totals (MU) from the daily arrays. A month's total is its observed daily mean times its calendar days, so a missing day or Feb 29 cannot skew it.
   The period in progress gets generation so far plus an estimate: remaining days times the mean of the last `win` days. */
function coPeriods(co,win){const ys=POWER.years.slice().reverse(),cur=co.years[ys[ys.length-1]],L=cur.length;
 let run=null;{const v=[];for(let i=L-1;i>=0&&v.length<win;i--)if(cur[i]!=null)v.push(cur[i]);if(v.length)run=v.reduce((a,b)=>a+b,0)/v.length}
 const months=[];
 ys.forEach((y,yi)=>{const arr=co.years[y];for(let m=0;m<12;m++){const a=H_MONTHS[m],b=m<11?H_MONTHS[m+1]:365,end=yi===ys.length-1?Math.min(b,L):b;if(end<=a)continue;
  const seg=arr.slice(a,end).filter(v=>v!=null),el=end-a;if(seg.length<Math.max(1,Math.ceil(el*.5)))continue;
  const mean=seg.reduce((p,q)=>p+q,0)/seg.length,d=dim(y,m),partial=yi===ys.length-1&&end<b;
  months.push({y,m,label:H_NAMES[m]+' '+String(y).slice(2),total:partial?mean*el:mean*d,est:partial?(run==null?0:run*(d-el)):0,partial,d,el})}});
 months.forEach(x=>{const p=months.find(z=>z.y===x.y-1&&z.m===x.m);x.ly=p&&!p.partial?p.total:null});
 const groups={};months.forEach(x=>{const k=fq(x.y,x.m),key=k.fy*10+k.q;(groups[key]=groups[key]||{fy:k.fy,q:k.q,items:[]}).items.push(x)});
 const last=months[months.length-1],quarters=[];
 Object.values(groups).sort((a,b)=>a.fy*10+a.q-(b.fy*10+b.q)).forEach(g=>{let total=g.items.reduce((s,x)=>s+x.total,0),est=g.items.reduce((s,x)=>s+x.est,0),partial=g.items.some(x=>x.partial);
  if(g.items.length<3){ // only the quarter in progress may be short: its later months have not happened yet
   const lq=last&&fq(last.y,last.m);if(!lq||lq.fy!==g.fy||lq.q!==g.q)return;partial=true;
   for(let k=1;k<=3;k++){const m=(g.q===3?k-1:(3+g.q*3+k-1))%12,y=m>=3?g.fy-1:g.fy;if(!g.items.some(x=>x.m===m)&&run!=null)est+=run*dim(y,m)}}
  quarters.push({fy:g.fy,q:g.q,label:FQ_NAMES[g.q]+' FY'+String(g.fy).slice(2),total,est,partial})});
 quarters.forEach(x=>{const p=quarters.find(z=>z.fy===x.fy-1&&z.q===x.q);x.ly=p&&!p.partial?p.total+p.est:null});
 return {months,quarters,run}}
/* A bar chart: solid = generation (orange while the period is in progress), dashed = estimate on top, white tick = the same period a year earlier. */
function barDraw(box,items,o){const W=Math.max(220,Math.floor(box.clientWidth)),Ht=o.h,L=o.small?38:46,R=6,T=8,B=o.two?30:20,n=items.length;if(!n){box.innerHTML='';return}
 let hi=0;items.forEach(x=>{hi=Math.max(hi,x.total+x.est,x.ly||0)});hi*=1.12;const x0=i=>L+(i+.5)*(W-L-R)/n,bw=Math.max(3,(W-L-R)/n*.68),y=v=>T+(1-v/hi)*(Ht-T-B);
 let g='';for(let k=0;k<=3;k++){const v=hi*k/3;g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${y(v)+3}" fill="var(--mut)" font-size="9" text-anchor="end" font-family="monospace">${pNum(v)}</text>`}
 const step=o.two?1:(n>16?3:n>9?2:1);
 items.forEach((x,i)=>{const done=x.total,col=x.partial?'var(--org)':'var(--slate2)',pw=o.pair?bw/2:bw,cx=o.pair?x0(i)+bw/4:x0(i);
  if(o.pair&&x.ly!=null)g+=`<rect x="${(x0(i)-bw/2).toFixed(1)}" y="${y(x.ly).toFixed(1)}" width="${pw.toFixed(1)}" height="${Math.max(.5,y(0)-y(x.ly)).toFixed(1)}" fill="var(--slate)"/>`;
  g+=`<rect x="${(cx-pw/2).toFixed(1)}" y="${y(done).toFixed(1)}" width="${pw.toFixed(1)}" height="${Math.max(.5,y(0)-y(done)).toFixed(1)}" fill="${col}"/>`;
  if(x.est>0)g+=`<rect x="${(cx-pw/2).toFixed(1)}" y="${y(done+x.est).toFixed(1)}" width="${pw.toFixed(1)}" height="${Math.max(.5,y(done)-y(done+x.est)).toFixed(1)}" fill="color-mix(in srgb,var(--org) 22%,transparent)" stroke="var(--org)" stroke-dasharray="3 2"/>`;
  if(!o.pair&&x.ly!=null)g+=`<line x1="${(cx-bw/2-1).toFixed(1)}" x2="${(cx+bw/2+1).toFixed(1)}" y1="${y(x.ly).toFixed(1)}" y2="${y(x.ly).toFixed(1)}" stroke="var(--ink)" stroke-width="1.6"/>`;
  if(i%step===0||i===n-1){const [a,b]=o.two?x.label.split(' '):[x.label,''];g+=`<text x="${cx.toFixed(1)}" y="${Ht-(o.two?16:6)}" fill="var(--mut)" font-size="9" text-anchor="middle" font-family="monospace">${a}</text>${b?`<text x="${cx.toFixed(1)}" y="${Ht-5}" fill="var(--mut)" font-size="9" text-anchor="middle" font-family="monospace">${b}</text>`:''}`}
  g+=`<rect class="bh" data-i="${i}" x="${(cx-(W-L-R)/n/2).toFixed(1)}" y="${T}" width="${((W-L-R)/n).toFixed(1)}" height="${Ht-T-B}" fill="transparent"/>`});
 box.innerHTML=`<svg viewBox="0 0 ${W} ${Ht}" role="img" aria-label="${escH(o.label)}">${g}</svg><div class="ytip" hidden></div>`;
 const tip=box.querySelector('.ytip');box.querySelectorAll('.bh').forEach(r=>{r.onmousemove=e=>{const x=items[+r.dataset.i],rect=box.getBoundingClientRect();tip.hidden=false;tip.style.left=Math.min(W-170,Math.max(0,e.clientX-rect.left+8))+'px';
  tip.innerHTML=`<b>${x.label}</b><div>${x.partial?'so far ':''}${pNum(x.total)} MU</div>${x.est>0?`<div style="color:var(--org)">+ ${pNum(x.est)} MU estimated</div><div>= ${pNum(x.total+x.est)} MU</div>`:''}${x.ly!=null?`<div class="mut">last year ${pNum(x.ly)} MU (${pPct(((x.total+x.est)/x.ly-1)*100)})</div>`:''}`};r.onmouseleave=()=>{tip.hidden=true}})}
function drawCoBars(co){const P=coPeriods(co,powerWin),mon=P.months.slice(-6),q=P.quarters.slice(-12),run=P.run;
 barDraw(document.getElementById('pmon'),mon,{h:230,pair:true,label:co.name+' monthly generation'});barDraw(document.getElementById('pqtr'),q,{h:230,small:true,two:true,label:co.name+' quarterly generation'});
 const note=(x,days)=>{if(!x)return '';const ly=x.ly,tot=x.total+x.est;return `<div><b>${x.label}</b> · ${x.partial?`${pNum(x.total)} MU so far${days?` (${days})`:''} + <span class="pup">${pNum(x.est)} MU estimated</span> at the last ${powerWin}-day run-rate of ${pNum(P.run,1)} MU a day = <b>${pNum(tot)} MU</b>`:`<b>${pNum(tot)} MU</b>`}${ly!=null?` · last year ${pNum(ly)} MU (<span class="${pCls((tot/ly-1)*100)}">${pPct((tot/ly-1)*100)}</span>)`:''}</div>`};
 const cm=mon[mon.length-1],cq=q[q.length-1];
 document.getElementById('pmons').innerHTML=note(cm,cm&&cm.partial?`${cm.el} of ${cm.d} days`:'');document.getElementById('pqtrs').innerHTML=note(cq,'')}
/* ---------- alternative data: power generation (companies) ---------- */
function drawAlt(){const v=[...document.querySelectorAll('#p-alt > .subview')].find(x=>!x.hidden),k=v&&v.dataset.sub;if(k==='water'){if(WATER)drawWater()}else if(k==='air'){if(AIR)drawAir()}else if(k==='temp'){if(HEAT)drawHeat()}else if(POWER)drawPower()}
/* ---------- alternative data: reservoirs and drought ---------- */
function drawWater(){const R=WATER.reservoirs,D=WATER.drought,L=(R||D).labels,leg=document.getElementById('water-legend');if(!leg)return;
 yoyLegend(leg,L.map((x,k)=>k===2?'average of earlier years':x),waterHidden,'water',1);leg.querySelectorAll('.mut').forEach(x=>x.remove());
 const draw=(id,o,lab,name,h)=>{const box=document.getElementById(id);if(!box)return;yoyDraw(box,{years:lab,raw:o.years,win:1,hidden:waterHidden,h,small:h<200,zero:true,unit:'%',label:name,tip:vals=>vals.map((v,k)=>`<div style="color:${Y_COLS[k]}">${escH(lab[k])}: ${v==null?'–':v.toFixed(0)+'%'}</div>`).join('')})};
 if(R)R.groups.forEach((g,i)=>draw('wr-'+i,g,R.labels,g.name+' reservoir storage',i?150:220));if(D)draw('wd-0',D,D.labels,'Area of India in drought',220)}
/* ---------- alternative data: airlines ---------- */
function monthBars(box,rows,o){const W=Math.max(260,Math.floor(box.clientWidth)),H=220,L=38,R=6,T=10,B=22,vs=rows.map(o.v),ok=vs.filter(v=>v!=null);if(!ok.length){box.innerHTML='<div class="mut">Not reported.</div>';return}
 let lo=Math.min(0,...ok),hi=Math.max(0,...ok);const raw=(hi-lo)/4,p=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,2.5,5,10].map(m=>m*p).find(s=>s>=raw);lo=Math.floor(lo/st)*st;hi=Math.ceil(hi/st)*st;
 const y=v=>T+(hi-v)/(hi-lo)*(H-T-B),bw=(W-L-R)/rows.length,x=i=>L+i*bw,dp=st<1?1:0,num=v=>(v<0?'−':'')+Math.abs(v).toFixed(dp);let g='';
 for(let v=lo;v<=hi+st/1e3;v+=st)g+=`<line x1="${L}" x2="${W-R}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--${Math.abs(v)<st/1e3?'line2':'line'})"/><text x="${L-5}" y="${(y(v)+3.5).toFixed(1)}" fill="var(--mut)" font-size="10" text-anchor="end">${num(v)}${o.unit||''}</text>`;
 const every=W<420?6:3;rows.forEach((r,i)=>{const v=vs[i];if(v!=null)g+=`<rect class="mb" data-i="${i}" x="${(x(i)+1).toFixed(1)}" width="${Math.max(2,bw-2).toFixed(1)}" y="${Math.min(y(v),y(0)).toFixed(1)}" height="${Math.max(1,Math.abs(y(v)-y(0))).toFixed(1)}" rx="1.5" fill="${o.col(v,i)}"/>`;
  if((rows.length-1-i)%every===0){const e=rows.length-1===i;g+=`<text x="${(e?W-R:x(i)+bw/2).toFixed(1)}" y="${H-6}" fill="var(--mut)" font-size="10" text-anchor="${e?'end':'middle'}">${r.m.slice(0,3)} ${r.m.slice(-2)}</text>`}});
 box.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escH(o.label)}">${g}<rect class="yhit" x="${L}" y="${T}" width="${W-L-R}" height="${H-T-B}" fill="transparent"/></svg><div class="ytip" hidden></div>`;
 const hit=box.querySelector('.yhit'),tip=box.querySelector('.ytip'),bars=[...box.querySelectorAll('.mb')],off=()=>{tip.hidden=true;bars.forEach(b=>b.style.opacity='')};
 const move=e=>{const q=hit.getBoundingClientRect(),i=Math.max(0,Math.min(rows.length-1,Math.floor((e.clientX-q.left)/q.width*rows.length)));bars.forEach(b=>b.style.opacity=+b.dataset.i===i?'':'.45');tip.hidden=false;tip.style.left=Math.min(W-160,Math.max(0,x(i)+10))+'px';tip.innerHTML=airTip(rows[i])};
 hit.onmousemove=move;hit.onmouseleave=off;hit.ontouchmove=e=>move(e.touches[0]);hit.ontouchend=off}
const lakh=v=>(v/1e5).toFixed(1);
function airTip(r){return `<b>${r.m}</b><div>${lakh(r.pax)} lakh</div><div class="${pCls(r.yoy)}">${pPct(r.yoy)} on a year earlier</div><div class="mut">${r.load==null?'':r.load.toFixed(1)+'% of seats filled'}</div>`}
function drawAir(){const s=AIR.series[airSel]||AIR.series[0],r=s.months,z=r[r.length-1],box=document.getElementById('air-tiles');if(!box||!z)return;
 document.getElementById('air-what').textContent=s.what;const tile=(a,b,c,d)=>`<div class="alttile"><div class="mut">${a}</div><b>${b}</b><div>${c}</div>${d?`<div class="mut">${d}</div>`:''}</div>`,w=s.load_last==null||z.load==null?null:z.load-s.load_last;
 box.innerHTML=tile('Passengers, '+s.latest,lakh(z.pax)+' lakh',`<span class="${pCls(z.yoy)}">${pPct(z.yoy)}</span> on a year earlier`)+tile('Year so far',`<span class="${pCls(s.fy)}">${pPct(s.fy)}</span>`,s.fy_label+' on the same months last year')+tile('Seats filled',z.load==null?'–':z.load.toFixed(1)+'%',w==null?'':`<span class="${pCls(w)}">${w>=0?'+':'−'}${Math.abs(w).toFixed(1)} points</span> on a year earlier`)+(s.symbol&&D.stocks[s.symbol]?tile('Listed as',`<a class="stk" data-s="${s.symbol}">${s.symbol}</a>`,'Open the stock page'):'');
 monthBars(document.getElementById('air-pax'),r,{v:q=>q.pax/1e5,label:s.name+' passengers by month, lakh',col:(v,i)=>i===r.length-1?'var(--ac)':'color-mix(in srgb,var(--ac) 55%,transparent)'});
 monthBars(document.getElementById('air-yoy'),r,{v:q=>q.yoy,unit:'%',label:s.name+' passenger growth on a year earlier, %',col:v=>v>=0?'var(--g)':'var(--r)'});
 document.getElementById('air-table').innerHTML=`<div class="tw"><table><thead><tr><th class="l">MONTH</th><th>PASSENGERS, LAKH</th><th>ON A YEAR EARLIER</th><th>SEATS FILLED</th></tr></thead><tbody>${[...r].reverse().map(q=>`<tr><td class="l">${q.m}</td><td>${lakh(q.pax)}</td><td class="${pCls(q.yoy)}">${pPct(q.yoy)}</td><td>${q.load==null?'–':q.load.toFixed(1)+'%'}</td></tr>`).join('')}</tbody></table></div>`}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.airbtn');if(!b)return;airSel=+b.dataset.air;document.querySelectorAll('.airbtn').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b))});drawAir()});
function renderPower(){const root=document.getElementById('power-root');if(!root||!POWER)return;
 if(!powerCo||!POWER.companies.some(c=>c.name===powerCo))powerCo=(POWER.companies.find(c=>c.name==='NTPC')||POWER.companies[0]||{}).name;
 const owners=POWER.owners.map(o=>`<tr><td class="l"><a class="pco" data-co="${escH(o.owner)}"><b>${escH(o.owner)}</b></a>${o.symbol&&D.stocks[o.symbol]?` <a class="stk mut" data-s="${o.symbol}">${o.symbol===o.owner?'':o.symbol+' '}↗</a>`:''}</td><td>${pNum(o.mw)}</td><td>${pNum(o.mu,1)}</td><td class="${pCls(o.yoy)}">${pPct(o.yoy)}</td><td>${o.plf==null?'–':o.plf.toFixed(1)+'%'}</td><td>${o.coal==null?'–':o.coal.toFixed(1)}</td></tr>`).join('');
 const tbl=(head,rows)=>`<div class="card"><div class="tw"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div></div>`;
 root.innerHTML=`<div class="hmeta">Data through <b>${POWER.asof}</b> · ${POWER.n_days.toLocaleString()} days stored since ${POWER.first} · conventional generation only, wind and solar excluded</div>
 <div class="hctl"><span class="mut">SMOOTHING</span><span id="pwin">${winButtons('pw',powerWin)}</span><span id="plegend" class="ylegendrow"></span></div>
 <div class="mgrid c3">${['ALL','THERMAL','HYDRO'].filter(k=>POWER.series[k]).map(k=>`<div class="mchart"><div class="mtitle"><b>${escH(POWER.series[k].label)}</b><span class="mut">MU per day</span></div><div class="ycbox" id="pm-${k}"></div><div class="msum" id="ps-${k}"></div></div>`).join('')}</div>
 ${POWER.iex?`<h3 class="fuh">IEX day-ahead market: merchant power price</h3><div class="hmeta">Latest <b>${POWER.iex.latest.date}</b> · weighted price <b>₹${POWER.iex.latest.wmcp.toFixed(2)}</b> per kWh · simple average <b>₹${POWER.iex.latest.mcp.toFixed(2)}</b> · <b>${POWER.iex.latest.mcv.toFixed(0)}</b> MU cleared · IEX day-ahead market, all India</div>
 <div class="mgrid c2"><div class="mchart"><div class="mtitle"><b>Weighted price</b><span class="mut">₹ per kWh</span></div><div class="ycbox" id="pxp"></div><div class="msum" id="pxps"></div></div><div class="mchart"><div class="mtitle"><b>Cleared volume</b><span class="mut">MU per day</span></div><div class="ycbox" id="pxv"></div><div class="msum" id="pxvs"></div></div></div>`:''}
 <h3 class="fuh">By company</h3><div class="hctl"><label>Company <select id="pco">${POWER.companies.map(c=>`<option${c.name===powerCo?' selected':''}>${escH(c.name)}</option>`).join('')}</select></label><span id="pcosym"></span></div>
 <div class="mgrid c3"><div class="mchart"><div class="mtitle"><b id="pcotitle"></b><span class="mut">MU per day</span></div><div class="ycbox" id="pcob"></div><div class="msum" id="pcos"></div></div>
 <div class="mchart"><div class="mtitle"><b>Monthly generation</b><span class="mut">MU per month · last 6 months</span></div><div class="ycbox" id="pmon"></div><div class="msum" id="pmons"></div></div>
 <div class="mchart"><div class="mtitle"><b>Fiscal quarters</b><span class="mut">MU per quarter</span></div><div class="ycbox" id="pqtr"></div><div class="msum" id="pqtrs"></div></div></div>
 <div class="mut pnote">Orange: the month or quarter in progress. Solid is generation so far, dashed is the estimate (the remaining days at the average of the last 14 or 30 days, as chosen with the smoothing control). Grey bar (months) or white tick (quarters): the same period a year earlier. Quarters are Indian fiscal quarters (Q1 is April to June).</div>
 <h3 class="fuh">Companies, last 30 days</h3>${tbl('<th class="l">COMPANY</th><th>CAPACITY MW</th><th>MU PER DAY</th><th>VS SAME WEEKDAYS LAST YEAR</th><th>COAL PLF</th><th>COAL STOCK DAYS</th>',owners)}<div class="mut pnote">Click a company to chart it. Left out of this table, as shares of the last 30 days' generation: state-owned and imported (${POWER.coverage.state}%), plants not matched to a company (${POWER.coverage.other}%) and plants whose ownership needs checking (${POWER.coverage.review}%). Coal PLF and stock days cover coal and lignite stations only.</div>`;
 drawPower()}
function drawPower(){if(!POWER||!document.getElementById('pcob'))return;const Y=POWER.years;
 yoyLegend(document.getElementById('plegend'),Y,powerHidden,'power',powerWin);
 const note=(raw,label)=>{const m1=hMatched(raw[0],raw[1]),m2=hMatched(raw[0],raw[2]),line=(m,y)=>m&&m.pct!=null?`<span class="${pCls(m.pct)}">${pPct(m.pct)}</span> vs ${y} · higher on ${Math.round(m.warm)}% of days`:'';return `<div>${line(m1,Y[1])}</div><div>${line(m2,Y[2])}</div>`};
 const tip=vals=>vals.map((v,k)=>`<div style="color:${Y_COLS[k]}">${Y[k]}: ${v==null?'–':v.toFixed(1)+' MU'}</div>`).join('')+(vals[0]!=null&&vals[1]?`<div class="mut">vs ${Y[1]} ${pPct((vals[0]/vals[1]-1)*100)}</div>`:'');
 ['ALL','THERMAL','HYDRO'].filter(k=>POWER.series[k]).forEach(k=>{const raw=Y.map(y=>POWER.series[k].years[y]);yoyDraw(document.getElementById('pm-'+k),{years:Y,raw,win:powerWin,hidden:powerHidden,h:190,small:true,zero:true,label:POWER.series[k].label,tip});document.getElementById('ps-'+k).innerHTML=note(raw)});
 if(POWER.iex&&document.getElementById('pxp')){const X=POWER.iex,XY=X.years;[['pxp',X.price,'₹','/kWh',2],['pxv',X.volume,'',' MU',0]].forEach(([id,ser,pre,suf,dp])=>{const raw=XY.map(y=>ser[y]),m1=hMatched(raw[0],raw[1]),m2=hMatched(raw[0],raw[2]),line=(m,y)=>m&&m.pct!=null?`<span class="${pCls(m.pct)}">${pPct(m.pct)}</span> vs ${y} · higher on ${Math.round(m.warm)}% of days`:'';
 yoyDraw(document.getElementById(id),{years:XY,raw,win:powerWin,hidden:powerHidden,h:190,small:true,zero:true,label:id==='pxp'?'IEX weighted price':'IEX cleared volume',tip:vals=>vals.map((v,k)=>`<div style="color:${Y_COLS[k]}">${XY[k]}: ${v==null?'–':pre+v.toFixed(dp)+suf}</div>`).join('')});document.getElementById(id+'s').innerHTML=`<div>${line(m1,XY[1])}</div><div>${line(m2,XY[2])}</div>`})}
 const co=POWER.companies.find(c=>c.name===powerCo);if(!co)return;const raw=Y.map(y=>co.years[y]);
 document.getElementById('pcotitle').textContent=co.name;document.getElementById('pcosym').innerHTML=co.symbol&&D.stocks[co.symbol]?`<a class="stk" data-s="${co.symbol}">${co.symbol} stock chart ↗</a>`:'';
 yoyDraw(document.getElementById('pcob'),{years:Y,raw,win:powerWin,hidden:powerHidden,h:230,small:true,zero:true,label:co.name,tip});document.getElementById('pcos').innerHTML=note(raw);drawCoBars(co)}
document.addEventListener('click',e=>{const b=e.target,btn=b.closest&&b.closest('button, a');if(!btn)return;const d=btn.dataset;if(d.gotoTab){gotoScreen(d.gotoTab,d.gotoSub,d.gotoTf,d.gotoSub2);return}
 if(d.hw){heatWin=+d.hw;document.getElementById('hwin').innerHTML=winButtons('hw',heatWin);drawHeat()}
 else if(d.hm){heatMetric=d.hm;drawHeat()}
 else if(d.pw){powerWin=+d.pw;document.getElementById('pwin').innerHTML=winButtons('pw',powerWin);drawPower()}
 else if(d.yl){const set=d.yl==='heat'?heatHidden:d.yl==='water'?waterHidden:powerHidden,k=+d.k;set.has(k)?set.delete(k):set.add(k);drawAlt()}
 else if(d.co){e.preventDefault();powerCo=d.co;document.getElementById('pco').value=powerCo;drawPower();document.getElementById('pcob').scrollIntoView({block:'center',behavior:'smooth'})}});
document.addEventListener('change',e=>{if(e.target.id==='pco'){powerCo=e.target.value;drawPower()}});
window.addEventListener('resize',()=>{if(!document.getElementById('p-alt').hidden)drawAlt()});
/* ---------- sub-tabs inside a tab ---------- */
/* ---------- watchlist ---------- */
let WL=[],wlOnly=false;try{const s=JSON.parse(localStorage.getItem('desk-watchlist'));if(Array.isArray(s))WL=s.filter(x=>D.stocks[x])}catch(e){}
function saveWL(){try{localStorage.setItem('desk-watchlist',JSON.stringify(WL))}catch(e){}}
function inWL(s){return WL.includes(s)}
function toggleWL(s){if(!D.stocks[s])return;WL=inWL(s)?WL.filter(x=>x!==s):[...WL,s];saveWL();renderWatch();list();document.querySelectorAll('.star[data-s]').forEach(b=>{const on=inWL(b.dataset.s);b.classList.toggle('on',on);b.textContent=on?'★':'☆';b.setAttribute('aria-pressed',String(on));b.title=on?'Remove from watchlist':'Add to watchlist'})}
function wlDigest(){const els=['pt-wl','today-wl'].map(i=>document.getElementById(i)).filter(Boolean);if(!els.length)return;const rows=[];WL.forEach(s=>{const S=D.stocks[s];if(S&&S.fl)S.fl.filter(x=>x.ev).forEach(x=>rows.push([s,x]))});
 const html=rows.length?'<span class="mut">YOUR WATCHLIST</span> '+rows.map(([s,x])=>`<a class="stk" data-s="${s}">${s}</a> <span class="ptst near">${x.ev==='BROKE'?'JUST BROKE':'NEW'}</span> <span class="mut">${escH(x.l)}</span>`).join(' · '):(WL.length?'<span class="mut">Nothing new on your watchlist today.</span>':'<span class="mut">Star a stock to see its new flags here.</span>');els.forEach(el=>el.innerHTML=html)}
function renderWatch(){wlDigest();const el=document.getElementById('wl-body');if(!el)return;
 if(!WL.length){el.innerHTML='<div class="card rempty">Your watchlist is empty. Add a ticker above, or press ☆ next to any stock on the Stocks tab.</div>';return}
 const stageName={fresh:'FRESH BREAKOUT',near:'NEAR BREAKOUT',building:'BUILDING A BASE'};
 el.innerHTML='<div class="card"><div class="tw"><table><thead><tr><th class="l">STOCK</th><th>PRICE</th><th>1D</th><th>DELIVERY ÷ 20D</th><th>20D VS NIFTY</th><th>NEAR MA (±0.5σ)</th><th>RESULT</th><th>OUTLOOK</th><th>GUIDANCE</th><th>BASE</th><th></th></tr></thead><tbody>'+WL.map(s=>{
  const S=D.stocks[s],m=S.sm,last=m.last,g=((S.call&&S.call.analysis&&S.call.analysis.material_guidance_changes)||[])[0],rel=m.rel&&m.rel[1]?m.rel[1][0]:null;
  return `<tr><td class="l"><a class="stk" data-s="${escH(s)}">${escH(s)}</a></td><td>${last==null?'–':last.toFixed(2)}</td><td class="${cls(m.px)}">${pc(m.px)}</td><td>${m.ratio==null?'–':m.ratio.toFixed(2)+'×'}</td><td class="${cls(rel)}">${pc(rel)}</td><td>${S.at.length?S.at.map(a=>a.ma+'D').join(' · '):'–'}</td><td>${S.result?escH(resultLabel(S.result)):'–'}</td><td>${S.call&&S.call.outlook?`<span class="olab ${S.call.outlook.label}">${OUTLOOK_NAMES[S.call.outlook.label]}</span>`:'–'}</td><td>${g?`<span class="${g.direction==='upgrade'||g.direction==='increase'||g.direction==='improvement'?'g':'r'}">${escH(g.direction.toUpperCase())}</span>`:'–'}</td><td>${S.bs?escH(stageName[S.bs[0]]||S.bs[0])+' · '+S.bs[1]+'/5':'–'}</td><td><button type="button" class="wlx" data-rm="${escH(s)}" title="Remove" aria-label="Remove ${escH(s)}">✕</button></td></tr>`}).join('')+'</tbody></table></div></div>'}
function wlAdd(){const i=document.getElementById('wl-add'),msg=document.getElementById('wl-msg'),s=i.value.trim().toUpperCase();if(!s)return;
 if(!D.stocks[s]){msg.textContent=s+' is not in the tracked universe.';return}
 msg.textContent='';if(!inWL(s))toggleWL(s);i.value=''}
document.getElementById('wl-syms').innerHTML=ALL.slice().sort().map(s=>`<option value="${s}">`).join('');
document.getElementById('wl-addbtn').onclick=wlAdd;document.getElementById('wl-add').onkeydown=e=>{if(e.key==='Enter')wlAdd()};
document.getElementById('wl-export').onclick=()=>{prompt('Copy your watchlist:',WL.join(','))};
document.getElementById('wl-import').onclick=()=>{const t=prompt('Paste tickers separated by commas:');if(t==null)return;const add=t.toUpperCase().split(/[^A-Z0-9&_-]+/).filter(x=>x&&D.stocks[x]&&!inWL(x));WL=[...WL,...add];saveWL();renderWatch();list();document.getElementById('wl-msg').textContent=add.length+' added.'};
document.getElementById('wl-body').onclick=e=>{const b=e.target.closest('[data-rm]');if(b)toggleWL(b.dataset.rm)};
document.getElementById('wlonly').onclick=e=>{wlOnly=!wlOnly;e.currentTarget.classList.toggle('on',wlOnly);e.currentTarget.setAttribute('aria-pressed',String(wlOnly));list()};
document.addEventListener('click',e=>{const b=e.target.closest('.star[data-s]');if(b)toggleWL(b.dataset.s)});
/* ---------- base follow-through ---------- */
const FU_ORDER=['range','compression','trend','touches','delivery'],FU_STAGES=[['fresh','FRESH BREAKOUT',2],['near','NEAR BREAKOUT',1],['building','BUILDING A BASE',0]];
function fuRows(){const need=[...activeBaseFilters].map(f=>FU_ORDER.indexOf(f)).filter(i=>i>=0);return D.fu.filter(r=>need.every(i=>(r[3]>>i)&1))}
function fuMed(a){if(!a.length)return null;const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length%2?s[m]:(s[m-1]+s[m])/2}
function fuAvg(a){return a.length?a.reduce((x,y)=>x+y,0)/a.length:null}
function renderFollow(){const sum=document.getElementById('fu-summary'),lst=document.getElementById('fu-list');if(!sum)return;
 const rows=fuRows(),HZ=[['5D',4,7],['10D',5,8],['20D',6,9]],c=v=>v==null?'–':pc(v);
 sum.innerHTML='<div class="card"><div class="tw"><table><thead><tr><th class="l">STAGE</th><th>SIGNALS</th>'+HZ.map(h=>`<th>${h[0]} WIN %</th><th>${h[0]} AVG</th><th>${h[0]} MEDIAN</th><th>${h[0]} VS NIFTY</th>`).join('')+'<th>BROKE SUPPORT ≤20D</th><th>AVG WORST DIP</th></tr></thead><tbody>'+FU_STAGES.map(([k,label,code])=>{
  const r=rows.filter(x=>x[2]===code),cells=HZ.map(([,i,xi])=>{const v=r.map(x=>x[i]).filter(x=>x!=null),xv=r.map(x=>x[xi]).filter(x=>x!=null),av=fuAvg(v),md=fuMed(v),ax=fuAvg(xv);
   return `<td>${v.length?(100*v.filter(x=>x>0).length/v.length).toFixed(0)+'%':'–'}</td><td class="${cls(av)}">${c(av)}</td><td class="${cls(md)}">${c(md)}</td><td class="${cls(ax)}">${c(ax)}</td>`}).join(''),
   f=r.filter(x=>x[11]!=null),dd=fuAvg(r.map(x=>x[10]).filter(x=>x!=null));
  return `<tr class="${r.length<30?'mut':''}"><td class="l"><b>${label}</b></td><td>${r.length}</td>${cells}<td>${f.length?(100*f.filter(x=>x[11]===1).length/f.length).toFixed(0)+'% <span class="mut">of '+f.length+'</span>':'–'}</td><td class="${cls(dd)}">${c(dd)}</td></tr>`}).join('')+'</tbody></table></div></div>';
 const recent=rows.slice().sort((a,b)=>b[1]-a[1]||(b[2]-a[2])).slice(0,60),nm={2:'FRESH',1:'NEAR',0:'BUILDING'};
 lst.innerHTML=recent.length?'<div class="card"><div class="tw"><table><thead><tr><th class="l">STOCK</th><th>SIGNAL DATE</th><th>STAGE</th><th>FILTERS PASSED</th><th>5D</th><th>10D</th><th>20D</th><th>TO DATE</th><th>STATUS</th></tr></thead><tbody>'+recent.map(r=>{
  const q=[0,1,2,3,4].filter(i=>(r[3]>>i)&1).length,st=r[11]===1?'<span class="r">BROKE SUPPORT</span>':r[11]===0?'<span class="g">HELD</span>':`<span class="mut">OPEN · DAY ${r[13]}/20</span>`;
  return `<tr><td class="l"><a class="stk" data-s="${escH(r[0])}">${escH(r[0])}</a></td><td>${new Date(D.dates[r[1]]+'T00:00:00').toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'2-digit'})}</td><td>${nm[r[2]]}</td><td>${q}/5</td><td class="${cls(r[4])}">${c(r[4])}</td><td class="${cls(r[5])}">${c(r[5])}</td><td class="${cls(r[6])}">${c(r[6])}</td><td class="${cls(r[12])}">${c(r[12])}</td><td>${st}</td></tr>`}).join('')+'</tbody></table></div></div>':'<div class="card rempty">No past signals pass the selected filters.</div>'}
const baseFilterDefaults=['range','compression','trend','touches','delivery'];let activeBaseFilters=new Set(baseFilterDefaults);
try{const saved=JSON.parse(localStorage.getItem('desk-base-filters'));if(Array.isArray(saved))activeBaseFilters=new Set(saved)}catch(e){}
function applyBaseFilters(){const p=document.getElementById('p-bases');if(!p)return;document.querySelectorAll('.basefilter').forEach(b=>{const on=activeBaseFilters.has(b.dataset.baseFilter);b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))});let shown=0;p.querySelectorAll('.basecard').forEach(card=>{const visible=[...activeBaseFilters].every(f=>card.dataset[f]==='true');card.hidden=!visible;if(visible&&!card.closest('.basegroup').hidden)shown++});const count=p.querySelector('.basecount');if(count)count.textContent=`${shown} SHOWN`;renderFollow()}
document.querySelectorAll('.seg[data-r]').forEach(b=>b.onclick=()=>{rng=+b.dataset.r;document.querySelectorAll('.seg[data-r]').forEach(x=>x.classList.toggle('on',x===b));draw()});
function loadCredit(){document.querySelectorAll('#p-credit .subview:not([hidden]) iframe.creditframe').forEach(f=>{if(f.dataset.loaded)return;f.dataset.loaded='1';try{f.srcdoc=JSON.parse(document.getElementById('credit-doc-'+f.dataset.key).textContent)}catch(e){}})}
document.querySelectorAll('#p-credit .subtab').forEach(b=>b.addEventListener('click',loadCredit));
window.addEventListener('message',e=>{const d=e.data;if(!d||!d.creditFrame)return;const f=document.querySelector('iframe.creditframe[data-key="'+d.creditFrame+'"]');if(f&&e.source===f.contentWindow)f.style.height=Math.max(520,+d.height||0)+'px'});
document.querySelectorAll('.mab').forEach(b=>{const m=+b.dataset.ma;b.disabled=D.dates.length<m+1;b.classList.toggle('on',selectedMas.has(m)&&!b.disabled);b.title=b.disabled?`Needs ${m+1} sessions; currently ${D.dates.length}`:`Toggle ${m}-day moving average`;b.onclick=()=>{selectedMas.has(m)?selectedMas.delete(m):selectedMas.add(m);b.classList.toggle('on',selectedMas.has(m));try{localStorage.setItem('desk-mas',JSON.stringify([...selectedMas]))}catch(e){}draw()}});
document.getElementById('cset').onclick=e=>{const p=document.getElementById('csetp');p.hidden=!p.hidden;e.currentTarget.setAttribute('aria-expanded',String(!p.hidden));e.currentTarget.classList.toggle('on',!p.hidden)};
document.getElementById('thr').onchange=e=>{thr=+e.target.value;draw()};
document.getElementById('universe').onchange=e=>{universe=e.target.value;SY=D.universes[universe]||ALL;document.querySelectorAll('.uview').forEach(v=>v.hidden=v.dataset.u!==universe);if(!SY.includes(cur))cur=SY[0]||D.default;list();draw()};
function sma(a,n){const o=new Array(a.length).fill(null);let s=0,c=0;for(let i=0;i<a.length;i++){const v=a[i];if(v!=null){s+=v;c++}if(i>=n){const u=a[i-n];if(u!=null){s-=u;c--}}if(c===n&&i>=n-1)o[i]=s/n}return o}
function fmt(x){if(x==null)return'–';const a=Math.abs(x);return a>=1e7?(x/1e7).toFixed(2)+' cr':a>=1e5?(x/1e5).toFixed(1)+' L':Math.round(x).toLocaleString()}
function fL(x){return x==null?'–':(x>=0?'+':'−')+Math.abs(x/1e5).toLocaleString(undefined,{maximumFractionDigits:1,minimumFractionDigits:1})+' L'}
function pc(x,d=1){return x==null?'–':(x>=0?'+':'−')+Math.abs(x).toFixed(d)+'%'}
function cls(x){return x==null?'':x>=0?'g':'r'}
function resultLabel(r){if(!r)return'';const d=new Date(r.date+'T00:00:00');return 'Results '+d.toLocaleDateString('en-GB',{day:'numeric',month:'short'})}
function escH(x){return String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function guidanceEvidence(e){return `<blockquote>${escH(e.quote)}</blockquote><p>${escH(e.speaker)} · ${escH(e.role)} · ${escH(e.location)} · ${escH(e.call_period)}<br><a href="${escH(e.source_url)}" target="_blank" rel="noopener">Exchange transcript · ${escH(e.filing_date)} ↗</a></p>`}
function guidanceDetails(changes){return changes.length?`<section aria-label="Material Guidance Changes"><h3>MATERIAL GUIDANCE CHANGES</h3>${changes.map((g,i)=>{const pair=g.old_guidance&&g.new_guidance?`${escH(g.old_guidance)} → ${escH(g.new_guidance)}`:escH(g.magnitude);return `<details class="guidancechange ${escH(g.direction)}" id="guidance-${i}" tabindex="-1"><summary>${escH(g.direction.toUpperCase())} · ${escH(g.topic)} · ${pair}</summary><p>${escH(g.explicit_statement)}</p>${guidanceEvidence(g.evidence)}</details>`}).join('')}</section>`:''}
function guidanceRow(S){const row=document.getElementById('guidance-row'),changes=S.call?.analysis?.material_guidance_changes||[],g=changes[0];row.hidden=!g;row.innerHTML='';row.className='';if(!g)return;const pair=g.old_guidance&&g.new_guidance?`${escH(g.old_guidance)} → ${escH(g.new_guidance)}`:escH(g.magnitude);row.className='guidancerow '+g.direction;row.innerHTML=`<b>${escH(g.direction.toUpperCase())} · ${escH(g.topic)}</b><span>${pair}</span><small>${escH(g.evidence.call_period)} · ${escH(g.evidence.filing_date)}</small><button type="button" aria-controls="guidance-0">View contextual evidence</button>`;row.querySelector('button').onclick=()=>{const detail=document.getElementById('guidance-0');if(detail){detail.open=true;detail.scrollIntoView({block:'nearest',behavior:'smooth'});detail.focus()}}}
function fundPanel(S){const el=document.getElementById('fundq'),F=S.fq;if(!F){el.hidden=true;el.innerHTML='';return}el.hidden=false;const q=F.q,n=q.length,seq=n===8,ql=i=>q[i].replace(' FY',"'");
const cr=v=>{const a=Math.abs(v),s=v<0?'−':'';return a>=1e5?s+(a/1e5).toFixed(2)+'L':a>=1e4?s+(a/1e3).toFixed(1)+'k':s+Math.round(a).toLocaleString('en-IN')},ep=v=>(v<0?'−':'')+Math.abs(v).toFixed(2),pc1=v=>(v<0?'−':'')+Math.abs(v).toFixed(1)+'%';
const tk=v=>{const a=Math.abs(v),s=v<0?'−':'';return a>=1e5?s+(a/1e5).toFixed(1)+'L':a>=1e3?s+(a/1e3).toFixed(a>=1e4?0:1)+'k':s+(a<10&&a%1?a.toFixed(1):Math.round(a))};
const nice=(lo,hi)=>{const raw=((hi-lo)||Math.abs(hi)||1)/3,p=Math.pow(10,Math.floor(Math.log10(raw))),st=[1,2,2.5,5,10].map(x=>x*p).find(x=>x>=raw-1e-9),a=Math.floor(lo/st+1e-9)*st,b=Math.ceil(hi/st-1e-9)*st,t=[];for(let v=a;v<=b+st/2;v+=st)t.push(+v.toFixed(6));return t};
const yoy=(v,i)=>{if(!seq||i<4)return null;const a=v[i],b=v[i-4];return a==null||b==null||b<=0?null:(a/b-1)*100},yb=g=>g==null?'':` <b class="${g>=0?'g':'r'}">${g>=0?'+':'−'}${Math.abs(g).toFixed(0)}%</b>`;
const mg=F.e?F.e.map((e,i)=>F.r[i]>0?e/F.r[i]*100:null):null;
const chart=(v,m,pct)=>{const W=200,H=92,L=26,R=3,T=5,B=H-13,vv=v.filter(x=>x!=null),t=nice(Math.min(0,...vv),Math.max(0,...vv)),lo=t[0],hi=t[t.length-1],y=x=>T+(hi-x)/((hi-lo)||1)*(B-T),slot=(W-L-R)/n,bw=slot*.62,xs=i=>L+slot*(i+.5);let g='';
t.forEach(x=>{g+=`<line x1="${L}" x2="${W-R}" y1="${y(x).toFixed(1)}" y2="${y(x).toFixed(1)}" stroke="${x===0?'var(--line2)':'var(--line)'}" stroke-width="${x===0?1:.7}"/><text x="${L-3}" y="${(y(x)+2.6).toFixed(1)}" fill="var(--mut)" font-size="7.5" font-family="monospace" text-anchor="end">${pct?tk(x)+'%':tk(x)}</text>`});
v.forEach((x,i)=>{if(x==null)return;const y0=y(0),y1=y(x),neg=x<0;g+=`<rect class="fb" data-i="${i}" x="${(xs(i)-bw/2).toFixed(1)}" y="${Math.min(y0,y1).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(.8,Math.abs(y1-y0)).toFixed(1)}" fill="${neg?'var(--r)':'var(--blue)'}" opacity="${i===n-1?1:.55}"/>`});
if(m){const ok=m.filter(x=>x!=null);if(ok.length){let a=Math.min(...ok),b=Math.max(...ok),pd=(b-a)*.2||1;a-=pd;b+=pd;const ym=x=>T+(b-x)/(b-a)*(B-T),pts=[];m.forEach((x,i)=>{if(x!=null)pts.push(`${xs(i).toFixed(1)},${ym(x).toFixed(1)}`)});g+=`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--am)" stroke-width="1.2" pointer-events="none"/>`;m.forEach((x,i)=>{if(x!=null)g+=`<circle cx="${xs(i).toFixed(1)}" cy="${ym(x).toFixed(1)}" r="1.6" fill="var(--am)" pointer-events="none"/>`})}}
g+=`<text x="${xs(0).toFixed(1)}" y="${H-3}" fill="var(--mut)" font-size="7.5" font-family="monospace" text-anchor="middle">${ql(0)}</text><text x="${xs(n-1).toFixed(1)}" y="${H-3}" fill="var(--mut)" font-size="7.5" font-family="monospace" text-anchor="middle">${ql(n-1)}</text>`;
g+=`<line class="fx" x1="0" x2="0" y1="${T}" y2="${B}" stroke="var(--mut)" stroke-width=".6" stroke-dasharray="2 2" visibility="hidden" pointer-events="none"/>`;
for(let i=0;i<n;i++)g+=`<rect class="fh" data-i="${i}" x="${(L+slot*i).toFixed(1)}" y="0" width="${slot.toFixed(1)}" height="${H}" fill="transparent"/>`;
return `<svg viewBox="0 0 ${W} ${H}" role="img">${g}</svg>`};
const C=[['r',F.lend?'REVENUE':'REVENUE',F.r,cr],F.lend?['roe','ROE',F.roe,pc1]:['e','EBITDA',F.e,cr],['p','PAT',F.p,cr],['s','EPS ₹',F.s,ep]];
const label=(k,v,fmt,i)=>{const x=v[i];if(x==null)return `${ql(i)} –`;let s=`${ql(i)} <b>${fmt(x)}</b>`;if(k==='e'&&mg&&mg[i]!=null)s+=` <b style="color:var(--am)">${mg[i].toFixed(1)}%</b>`;else if(k!=='roe')s+=yb(yoy(v,i));return s};
const cards=C.map(([k,t,v,fmt])=>!v?`<div class="fqc fqnone">${k==='roe'?'ROE: no StockScans history for these quarters yet.':'EBITDA not reported.'}</div>`:`<div class="fqc" data-k="${k}"><div class="fqt"><span class="fqn">${t}${k==='e'?' <i style="font-style:normal;color:var(--am)">· margin</i>':''}</span><span class="fqv">${label(k,v,fmt,n-1)}</span></div>${chart(v,k==='e'?mg:null,k==='roe')}</div>`).join('');
const src=`${F.st?'Standalone':'Consolidated'} · ₹ crore (k = thousand crore, L = lakh crore), EPS in ₹ · StockScans${F.asof?', pulled '+F.asof:''}${F.lend?' · Revenue = interest income + other income. ROE is the trailing 12-month figure once each result was in.':' · Orange line = EBITDA margin.'}${seq?'':' · Some quarters missing.'} Hover or tap a bar for that quarter.`;
el.innerHTML=`<div class="fqhead"><b>Quarterly results, ${n} quarters</b><span title="${src}">${F.st?'standalone':'consolidated'} · ₹ cr ⓘ</span></div><div class="fqgrid">${cards}</div>${F.lend?'<div class="fqnote">Pre-provision operating profit not shown yet: StockScans does not split provisions out of expenses.</div>':''}`;
el.querySelectorAll('.fqc[data-k]').forEach(c=>{const [k,,v,fmt]=C.find(x=>x[0]===c.dataset.k),out=c.querySelector('.fqv'),dflt=out.innerHTML,bars=[...c.querySelectorAll('.fb')],fx=c.querySelector('.fx');const show=i=>{out.innerHTML=label(k,v,fmt,i);bars.forEach(b=>b.setAttribute('opacity',+b.dataset.i===i?1:.35));const h=c.querySelector(`.fh[data-i="${i}"]`),x=+h.getAttribute('x')+ +h.getAttribute('width')/2;fx.setAttribute('x1',x);fx.setAttribute('x2',x);fx.setAttribute('visibility','visible')};c.querySelectorAll('.fh').forEach(h=>{h.onmouseenter=h.onclick=()=>show(+h.dataset.i)});c.onmouseleave=()=>{out.innerHTML=dflt;bars.forEach(b=>b.setAttribute('opacity',+b.dataset.i===n-1?1:.55));fx.setAttribute('visibility','hidden')}})}
function callPanel(S){const el=document.getElementById('callintel'),c=S.call;if(c&&c.transcript_status==='missing'){el.innerHTML=`<div class="callnone"><b>Call intelligence: transcript missing</b><br>${escH(c.status_detail||'The exchange attachment did not contain an extractable transcript.')} <a href="${escH(c.source_url)}" target="_blank" rel="noopener">OPEN EXCHANGE FILING ↗</a></div>`;return}if(!c||!c.analysis){el.innerHTML='<div class="callnone">Call intelligence: no bundled transcript analysis for this stock yet.</div>';return}const a=c.analysis,o=a.next_quarter_outlook||[],f=['all_material_themes','top_themes_by_question_count'].includes(a.analyst_focus_scope)?(a.analyst_focus||[]):(a.analyst_focus||[]).slice(0,2),cg=a.congratulations||{},forwardOnly=a.analysis_profile==='forward_only_v1',sector=a.company_type==='manufacturer'?a.manufacturer:a.company_type==='bank_lender'?a.bank_lender:null;const labels={revenue_growth:'Revenue growth',volume_growth:'Volume growth',order_inflow:'Order inflow',demand_outlook:'Demand outlook',margin_outlook:'Margin outlook',ebitda_margin:'EBITDA margin',credit_growth:'Credit growth',credit_deposit_ratio:'Credit–deposit ratio',disbursements:'Disbursements',nim_outlook:'NIM outlook',asset_quality:'Asset quality',credit_cost_outlook:'Credit cost outlook'};const actuals=sector?Object.entries(sector).filter(([,v])=>v).map(([k,v])=>`<div class="metric"><b>${escH(labels[k]||k)}</b>${escH(v)}</div>`).join(''):(a.key_actuals||[]).map(x=>`<div class="metric"><b>${escH(x.metric)}</b>${escH(x.value)}</div>`).join('');const risks=(a.key_risks||[]).map(v=>`<div class="metric"><b>FORWARD RISK / WATCHPOINT</b>${escH(v)}</div>`).join('');const legacyCongrats=forwardOnly?'':`<div class="congrats"><strong>${cg.index_pct==null?'not disclosed':Number(cg.index_pct).toFixed(0)+'%'}</strong><div>CONGRATULATIONS INDEX<br><span>${cg.count??'not disclosed'} congratulatory turns / ${cg.analyst_turns??'not disclosed'} analyst turns</span></div></div>`;const lastPanel=forwardOnly?`<div class="callsection actualspanel"><h4>FORWARD RISKS &amp; WATCHPOINTS</h4><div class="metricgrid">${risks||'<div class="inone">No forward risk disclosed.</div>'}</div><div class="aicaveat">Static research from the linked transcript. Check the source before relying on a statement.</div></div>`:`<div class="callsection actualspanel"><h4>KEY ACTUALS &amp; GUIDANCE</h4><div class="metricgrid">${actuals||'<div class="inone">No disclosed actuals extracted.</div>'}${risks}</div><div class="aicaveat">Static research from the linked transcript. Check the source before relying on a statement.</div></div>`;el.innerHTML=`<div class="callhead"><div><h3>Call intelligence · ${escH(a.call_period||'LATEST CALL')}</h3><div class="callmeta">${escH(a.company_type.replace('_',' ').toUpperCase())} · filed ${escH((c.filed_at||'').slice(0,10))}</div></div><a href="${escH(c.source_url)}" target="_blank" rel="noopener">OPEN TRANSCRIPT ↗</a></div><div class="callpanels"><div class="callsection outlookpanel"><h4>NEXT QUARTER OUTLOOK</h4>${o.length?o.map(x=>`<div class="outlook ${escH(x.tone)}"><b>${escH(x.topic)}</b>${escH(x.summary)}<details class="evidence"><summary>Transcript evidence</summary>${escH(x.evidence)} · ${escH(x.speaker)} · ${escH(x.role)} · ${escH(x.location)}</details></div>`).join(''):'<div class="inone">No explicit next-quarter guidance found.</div>'}</div><div class="callsection focuspanel"><h4>WHAT ANALYSTS CARED ABOUT</h4>${f.length?f.map(x=>`<div class="focus"><div><b>${escH(x.topic)}</b><small>${escH(x.why_it_mattered)}</small></div></div>`).join(''):'<div class="inone">No analyst-question themes extracted.</div>'}${legacyCongrats}</div>${lastPanel}</div>${guidanceDetails(a.material_guidance_changes||[])}`}
const callPanelBase=callPanel;
callPanel=function(S){const plus=S.call?.analysis?.analysis_profile==='forward_plus_actuals_v1';if(!plus)return callPanelBase(S);const a=S.call.analysis,copy={...S,call:{...S.call,analysis:{...a,analysis_profile:'forward_only_v1'}}};callPanelBase(copy);const panel=document.querySelector('#callintel .actualspanel'),grid=panel?.querySelector('.metricgrid');if(panel&&grid){panel.querySelector('h4').textContent='QUICK ACTUALS & FORWARD WATCHPOINTS';grid.insertAdjacentHTML('afterbegin',(a.key_actuals||[]).map(x=>`<div class="metric"><b>${escH(x.metric)}</b>${escH(x.value)}</div>`).join(''))}}
/* ---------- ticker list ---------- */
/* rank of the open stock among the chosen list (all stocks when it is not on that list) */
/* Phones: the tabs are a bar at the bottom with the rest behind MORE, and Today is a list of sections that open on a tap. */
{const nav=document.querySelector('nav.tabs'),mb=document.getElementById('moretabs'),set=o=>{nav.classList.toggle('open',o);mb.setAttribute('aria-expanded',String(o))};mb.onclick=()=>set(!nav.classList.contains('open'));document.addEventListener('click',e=>{if(!e.target.closest('#moretabs'))set(false)});
 nav.addEventListener('click',e=>{if(e.target.closest('.tab')&&PHONE.matches)scrollTo(0,0)})}
const PHONE=matchMedia('(max-width:700px)');
function foldToday(){const t=document.querySelector('.today');if(!t)return;t.classList.toggle('folds',PHONE.matches);t.querySelectorAll('.tdsec').forEach(s=>{const h=s.querySelector('.tdsech h2');if(!h)return;let b=h.querySelector('.tdfold');if(PHONE.matches&&!b){b=document.createElement('button');b.type='button';b.className='tdfold';b.setAttribute('aria-expanded',String(s.classList.contains('open')));b.append(...h.childNodes);h.append(b);b.onclick=()=>openSec(s,!s.classList.contains('open'))}else if(!PHONE.matches&&b)b.replaceWith(...b.childNodes)})}
function openSec(s,o){s.classList.toggle('open',o);const b=s.querySelector('.tdfold');if(b)b.setAttribute('aria-expanded',String(o))}
document.addEventListener('click',e=>{const a=e.target.closest('a[data-jump]'),s=a&&document.getElementById(a.dataset.jump);if(s&&s.classList.contains('tdsec'))openSec(s,true)},true);
PHONE.addEventListener('change',foldToday);foldToday();
/* Point at (or tab to) a stock name anywhere: six months of price with the 50-day average, the latest move and the readout. Only where there is a real pointer. */
const HC=document.createElement('div');HC.id='hcard';HC.hidden=true;HC.setAttribute('role','tooltip');document.body.appendChild(HC);let hcT=null,hcA=null;
function hcHide(){clearTimeout(hcT);hcA=null;HC.hidden=true}
function hcShow(a){const s=a.dataset.s,S=ensureStock(s);if(!S||!a.isConnected)return;const n=S.c.length,v0=Math.max(0,n-126),c=S.c,ma=sma(c,50),W=248,H=76,last=S.sm.last;let lo=1e18,hi=-1e18;for(let i=v0;i<n;i++)if(c[i]!=null){lo=Math.min(lo,c[i]);hi=Math.max(hi,c[i])}if(hi<0)return;
 const x=i=>2+(i-v0)*(W-8)/Math.max(1,n-1-v0),y=v=>4+(hi-v)/((hi-lo)||1)*(H-8),path=a=>{let d='',pen=false;for(let i=v0;i<n;i++){if(a[i]==null||a[i]<lo||a[i]>hi){pen=false;continue}d+=(pen?'L':'M')+x(i).toFixed(1)+','+y(a[i]).toFixed(1);pen=true}return d},ago=k=>{const p=c[n-1-k];return p==null||last==null?null:(last/p-1)*100},r=S.rd,bit=(l,v)=>v==null?'':`<span>${l} <b class="${cls(v)}">${pc(v,1)}</b></span>`;
 HC.innerHTML=`<div class="hct"><b>${escH(s)}</b><span>${last==null?'\u2013':last.toFixed(2)}</span><span class="${cls(S.sm.px)}">${pc(S.sm.px,2)}</span></div><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><path d="${path(ma)}" fill="none" stroke="var(--am)" stroke-width="1.2" stroke-dasharray="4 3"/><path d="${path(c)}" fill="none" stroke="var(--ink)" stroke-width="1.6" stroke-linejoin="round"/></svg><div class="hcr">${bit('1 month',ago(20))}${bit('3 months',ago(63))}${S.sm.ratio==null?'':`<span>Delivery <b>${S.sm.ratio.toFixed(1)}\u00d7</b></span>`}</div><div class="hcs">${r?`Readout <b class="${r.score>0?'g':r.score<0?'r':''}">${r.score>0?'+':r.score<0?'\u2212':''}${Math.abs(r.score)}</b> ${escH(r.lean.toLowerCase())}`:'<span class="mut">No screen flags it today</span>'}</div>`;
 HC.hidden=false;const b=a.getBoundingClientRect(),h=HC.offsetHeight,wd=HC.offsetWidth;HC.style.left=Math.max(8,Math.min(innerWidth-wd-8,b.left))+'px';HC.style.top=(b.bottom+8+h>innerHeight&&b.top-h-8>0?b.top-h-8:b.bottom+8)+'px'}
if(matchMedia('(hover:hover) and (pointer:fine)').matches){const on=e=>{const a=e.target.closest&&e.target.closest('a.stk[data-s]');if(a===hcA)return;hcHide();if(a){hcA=a;hcT=setTimeout(()=>hcShow(a),220)}};document.addEventListener('mouseover',on);document.addEventListener('focusin',on);document.addEventListener('click',hcHide,true);addEventListener('scroll',hcHide,{passive:true,capture:true});document.addEventListener('keydown',e=>{if(e.key==='Escape')hcHide()})}
/* Recent activity goes under whichever column is shorter, so neither leaves a hole. Runs once the rest of the stock is on the page. */
function placeActivity(){const a=document.getElementById('insights'),side=document.querySelector('.sidecol'),main=document.querySelector('.charts');if(!a||!side||!main)return;const end=c=>Math.max(0,...[...c.children].filter(x=>x!==a&&x.offsetHeight).map(x=>x.getBoundingClientRect().bottom));const to=innerWidth<=900||end(side)<end(main)?side:main;if(a.parentElement!==to)to.appendChild(a)}
/* The open stock against its business group: every stock is a dot on one line per period, so its place in the group is seen at a glance. */
function peerStrip(S){const el=document.getElementById('peers'),g=(D.sectors||[]).find(r=>r[2].some(x=>x[0]===cur));el.hidden=!g;if(!g){el.innerHTML='';return}
 const W=Math.max(300,el.clientWidth-28),sm=W<520,L=sm?104:130,Rr=sm?52:64,H=30,names=['Today','5 days','1 month','3 months'];
 el.innerHTML=`<div class="peerhd"><b>Against its sector</b><span class="mut">${escH(g[0])} · ${g[2].length} stocks. Each dot is a stock, the tall line is the group average. Click a dot to open it</span></div>`+names.map((nm,p)=>{
  const v=g[2].filter(x=>x[p+1]!=null).sort((a,b)=>b[p+1]-a[p+1]),me=v.find(x=>x[0]===cur);if(!me||v.length<2)return'';const hi=Math.max(0,v[0][p+1]),lo=Math.min(0,v[v.length-1][p+1]),X=z=>L+8+(z-lo)/((hi-lo)||1)*(W-L-Rr-16),y=H/2;
  const dot=x=>{const on=x[0]===cur,cx=X(x[p+1]).toFixed(1);return `<a class="stk peerdot" data-s="${escH(x[0])}" aria-label="${escH(x[0])} ${pc(x[p+1],1)}"><circle cx="${cx}" cy="${y}" r="9" fill="transparent"/><circle cx="${cx}" cy="${y}" r="${on?6:3.8}" fill="${on?'var(--ac)':'var(--slate2)'}" fill-opacity="${on?1:.6}" stroke="var(--panel)" stroke-width="${on?2:1}"/></a>`};
  return `<svg class="peerrow" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="group" aria-label="${nm}: ${cur} ${pc(me[p+1],1)}, number ${v.indexOf(me)+1} of ${v.length}"><text x="0" y="${y+4}" font-size="12" fill="var(--mut)">${nm}</text><text x="${L-8}" y="${y+4}" text-anchor="end" font-size="12" font-weight="700" fill="${me[p+1]>=0?G:R}">${pc(me[p+1],1)}</text><line x1="${L}" x2="${W-Rr}" y1="${y}" y2="${y}" stroke="var(--line2)"/><line x1="${X(g[1][p]).toFixed(1)}" x2="${X(g[1][p]).toFixed(1)}" y1="4" y2="${H-4}" stroke="var(--mut)" stroke-width="1.5"/>${v.filter(x=>x!==me).map(dot).join('')}${dot(me)}<text x="${W}" y="${y+4}" text-anchor="end" font-size="12" fill="var(--ink)">${v.indexOf(me)+1} of ${v.length}</text></svg>`}).join('')}
/* Accumulation: six months of candles, the 50-day average, and delivered shares, with the signal days picked out in both. */
const ACC=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;ACC.unobserve(e.target);const S=ensureStock(e.target.dataset.s);if(S)e.target.querySelector('.ptcc').innerHTML=accChart(S,new Set(e.target.dataset.hits.split(',').map(Number)))}),{rootMargin:'400px'});
function accChart(S,hits){const n=S.c.length,v0=Math.max(0,n-126),W=380,H=210,L=4,Rr=44,top=8,pb=146,dt=156,db=192,xs=i=>L+3+(i-v0)*(W-L-Rr-6)/Math.max(1,n-1-v0),bw=Math.max(1.4,(W-L-Rr)/(n-v0)*.72),ma=sma(S.c,50);let lo=1e18,hi=-1e18,dm=0,q='';
 for(let i=v0;i<n;i++){for(const v of [S.h[i],S.l[i],S.c[i]])if(v!=null){lo=Math.min(lo,v);hi=Math.max(hi,v)}dm=Math.max(dm,S.dq[i]||0)}if(hi<=0)return'';const pad=(hi-lo)*.09||1;lo-=pad;hi+=pad*.4;const y=v=>top+(hi-v)/(hi-lo)*(pb-top);
 for(let j=0;j<3;j++){const v=lo+pad+(hi-lo-pad*1.4)*j/2;q+=`<line x1="${L}" x2="${W-Rr}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="var(--line)"/><text x="${W-Rr+5}" y="${(y(v)+3.5).toFixed(1)}" font-size="10" fill="var(--mut)">${v.toFixed(v>=1000?0:1)}</text>`}
 let d='',pen=false;for(let i=v0;i<n;i++){const x=xs(i).toFixed(1),h=hits.has(i);if(S.o[i]!=null&&S.h[i]!=null&&S.l[i]!=null&&S.c[i]!=null){const col=S.c[i]>=S.o[i]?G:R,a=y(Math.max(S.o[i],S.c[i])),b=y(Math.min(S.o[i],S.c[i]));q+=`<line x1="${x}" x2="${x}" y1="${y(S.h[i]).toFixed(1)}" y2="${y(S.l[i]).toFixed(1)}" stroke="${col}"/><rect x="${(xs(i)-bw/2).toFixed(1)}" y="${a.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1,b-a).toFixed(1)}" fill="${col}"/>`}
  if(h&&S.l[i]!=null){const t=y(S.l[i])+4;q+=`<path d="M${x},${t.toFixed(1)}l3.6,6h-7.2z" fill="var(--ac)"><title>Signal day ${D.dates[i]}</title></path>`}
  if(S.dq[i]!=null){const k=S.dq[i]/(dm||1)*(db-dt);q+=`<rect x="${(xs(i)-bw/2).toFixed(1)}" y="${(db-k).toFixed(1)}" width="${bw.toFixed(1)}" height="${k.toFixed(1)}" fill="${h?'var(--ac)':'var(--slate)'}" fill-opacity="${h?1:.55}"/>`}
  if(ma[i]!=null&&ma[i]>=lo&&ma[i]<=hi){d+=(pen?'L':'M')+x+','+y(ma[i]).toFixed(1);pen=true}else pen=false}
 return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Six months of price and delivered shares with the signal days marked">${q}<path d="${d}" fill="none" stroke="var(--blue)" stroke-width="1.2" stroke-dasharray="4 3"/><text x="${L}" y="${H-4}" font-size="10" fill="var(--mut)">${D.dates[v0]}</text><text x="${W-Rr}" y="${H-4}" text-anchor="end" font-size="10" fill="var(--mut)">${D.dates[n-1]}</text></svg>`}
function rankIn(k,r){if(r[0]==null)return '#–';const U=SY.includes(cur)?SY:ALL;let n=0,b=1;for(const s of U){const v=D.stocks[s]?.sm.rel[k][0];if(v!=null){n++;if(v>r[0])b++}}return `#${b}/${n}`}
function list(){const q=document.getElementById('q').value.trim().toUpperCase(),so=document.getElementById('sort').value;
 const key={az:s=>s,ratio:s=>-(D.stocks[s].sm.ratio??-1e9),px:s=>-(D.stocks[s].sm.px??-1e9),rs:s=>-(D.stocks[s].sm.rel[1][0]??-1e9)}[so];
 const a=(q||wlOnly?ALL:SY).filter(s=>(!q||s.includes(q))&&(!wlOnly||inWL(s))).sort((x,y)=>{const a=key(x),b=key(y);return a<b?-1:a>b?1:0});
 document.getElementById('list').innerHTML=a.map(s=>{const m=D.stocks[s].sm,r=D.stocks[s].result?`<span class="resultmark" title="Upcoming result">${resultLabel(D.stocks[s].result)}</span>`:'';return `<div class="li${s===cur?' on':''}" data-s="${s}" tabindex="-1"><b>${inWL(s)?'<i class="wlmark">★</i> ':''}${s} ${r}</b><span class="${cls(m.px)}">${pc(m.px)}</span><span class="mut">${m.ratio==null?'–':m.ratio.toFixed(1)+'×'}</span></div>`}).join('')||`<div class="li mut">${wlOnly&&!WL.length?'Watchlist is empty':'No match'}</div>`}
document.addEventListener('keydown',e=>{if(e.key!=='/'||e.ctrlKey||e.metaKey||e.altKey||/^(INPUT|SELECT|TEXTAREA)$/.test((e.target.tagName||'')))return;e.preventDefault();tab('stocks');document.querySelector('#p-stocks .subtab[data-sub="chart"]').click();const q=document.getElementById('q');q.focus();q.select()});
if(window.matchMedia&&matchMedia('(pointer: coarse)').matches)document.getElementById('q').placeholder='Search a stock';
document.getElementById('q').oninput=list;document.getElementById('sort').onchange=list;
document.getElementById('list').onclick=e=>{const li=e.target.closest('.li[data-s]');if(li)pick(li.dataset.s)};
function pick(s){cur=s;document.getElementById('q').value='';list();draw();if(document.activeElement)document.activeElement.blur();if(window.innerWidth<900)document.getElementById('sh').scrollIntoView({behavior:'smooth',block:'start'})}
document.addEventListener('click',e=>{const a=e.target.closest('a.stk[data-s]');if(a){e.preventDefault();tab('stocks');document.querySelector('#p-stocks .subtab[data-sub="chart"]').click();cur=a.dataset.s;list();draw();window.scrollTo(0,0)}});
/* ---------- chart ---------- */
function drawLegacy(){
 if(!cur||document.getElementById('p-stocks').hidden)return;
 const S=ensureStock(cur),n=S.c.length,v0=Math.max(0,n-rng),box=document.getElementById('chartbox'),W=Math.max(320,Math.min(1460,box.clientWidth-8)),sm=W<560,fs=sm?10:11,L=sm?46:58,Rr=8;
 const H=sm?[150,62,58,46,46]:[205,76,70,54,54],gap=sm?18:21,tops=[6];for(let k=1;k<5;k++)tops.push(tops[k-1]+H[k-1]+gap);const TH=tops[4]+H[4]+18;
 const xs=i=>L+(i-v0)*(W-L-Rr)/Math.max(1,n-1-v0),bw=Math.max(1.4,(W-L-Rr)/(n-v0)*.82);
 const y=(v,lo,hi,k)=>tops[k]+(1-(v-lo)/(hi-lo||1))*H[k];
 let g='';const lab=(t,k)=>`<text x="${L+4}" y="${tops[k]+11}" fill="var(--mut)" font-size="${fs}" font-family="monospace" letter-spacing="1">${t}</text>`;
 const grid=(lo,hi,k,f)=>{let o='';for(let j=0;j<=2;j++){const v=lo+(hi-lo)*j/2,yy=y(v,lo,hi,k);o+=`<line x1="${L}" x2="${W-Rr}" y1="${yy}" y2="${yy}" stroke="var(--line)"/><text x="${L-5}" y="${yy+3}" fill="var(--mut)" font-size="${fs}" text-anchor="end" font-family="monospace">${f(v)}</text>`}return o};
 const path=(a,k,lo,hi,col,sw,dash,base)=>{let d='',pen=false;for(let i=v0;i<n;i++){const v=a[i];if(v==null){pen=false;continue}d+=(pen?'L':'M')+xs(i).toFixed(1)+','+y(base?base(v):v,lo,hi,k).toFixed(1);pen=true}return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}"${dash?' stroke-dasharray="'+dash+'"':''} stroke-linejoin="round"/>`};
 /* 1 price + averages */
 const mas=D.mas.filter(m=>n>=m+1&&selectedMas.has(m)).map(m=>[m,sma(S.c,m)]);let lo=1e18,hi=-1e18;for(let i=v0;i<n;i++){const v=S.c[i];if(v!=null){lo=Math.min(lo,v);hi=Math.max(hi,v)}}
 const lo0=lo,hi0=hi;mas.forEach(([m,a])=>{for(let i=v0;i<n;i++){const v=a[i];if(v!=null&&v>lo0*.8&&v<hi0*1.25){lo=Math.min(lo,v);hi=Math.max(hi,v)}}});const pd=(hi-lo)*.05;lo-=pd;hi+=pd;
 g+=lab('Price and moving averages',0)+grid(lo,hi,0,v=>v.toFixed(v>=1000?0:1));
 mas.forEach(([m,a])=>g+=path(a,0,lo,hi,COL[m],m===200?1.9:1.3));g+=path(S.c,0,lo,hi,'var(--ink)',1.8);
 /* 2 delivery bars */
 const avg=new Array(n).fill(null);for(let i=20;i<n;i++){let s=0,c=0;for(let j=i-20;j<i;j++)if(S.dq[j]!=null){s+=S.dq[j];c++}if(c>=15)avg[i]=s/c}
 let mx=0;for(let i=v0;i<n;i++)mx=Math.max(mx,S.dq[i]||0,avg[i]||0);mx*=1.05;
 g+=lab(sm?'DELIVERED · DASHED = 20D AVG':'DELIVERED SHARES · DASHED = 20-DAY AVERAGE',1)+grid(0,mx,1,fmt);
 for(let i=v0;i<n;i++){const q=S.dq[i];if(q==null)continue;const hi_=(S.rat[i]??0)>=thr,d=S.d[i];const col=d===0?(hi_?GR:GRL):d===1?(hi_?G:GL):d===-1?(hi_?R:RL):GRL;const h=q/mx*H[1];g+=`<rect x="${(xs(i)-bw/2).toFixed(1)}" y="${(tops[1]+H[1]-h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${col}"/>`}
 g+=path(avg,1,0,mx,'var(--ink)',1.3,'4 3');
 /* 3 relative strength */
 const rsf=S.c.map((v,i)=>v!=null&&D.nifty[i]!=null?v/D.nifty[i]:null),rsm=sma(rsf,50);let b0=null;for(let i=v0;i<n;i++)if(rsf[i]!=null){b0=rsf[i];break}
 if(b0){const rb=v=>v/b0*100;let l3=1e18,h3=-1e18;for(let i=v0;i<n;i++){[rsf[i],rsm[i]].forEach(v=>{if(v!=null){l3=Math.min(l3,rb(v));h3=Math.max(h3,rb(v))}})}const p3=(h3-l3)*.08||1;l3-=p3;h3+=p3;
  g+=lab(sm?'RS VS NIFTY (START=100)':'RELATIVE STRENGTH VS NIFTY (START = 100) · ORANGE = 50-DAY AVERAGE OF RS',2)+grid(l3,h3,2,v=>v.toFixed(0));
  if(100>l3&&100<h3)g+=`<line x1="${L}" x2="${W-Rr}" y1="${y(100,l3,h3,2)}" y2="${y(100,l3,h3,2)}" stroke="var(--line2)" stroke-dasharray="3 3"/>`;
  g+=path(rsm,2,l3,h3,'var(--am)',1.3,null,rb)+path(rsf,2,l3,h3,'var(--ink)',1.7,null,rb)}
 /* 4 open interest level + 5 buildup bars */
 let l4=1e18,h4=-1e18;for(let i=v0;i<n;i++){const v=S.oi[i];if(v!=null){l4=Math.min(l4,v);h4=Math.max(h4,v)}}
 g+=lab(sm?'SSF OPEN INTEREST':'SSF OPEN INTEREST (SHARES, ALL EXPIRIES)',3);
 if(h4>0){const p4=(h4-l4)*.1||h4*.05;l4=Math.max(0,l4-p4);h4+=p4;g+=grid(l4,h4,3,fmt)+path(S.oi,3,l4,h4,'var(--blue)',1.7)}else g+=`<text x="${L+4}" y="${tops[3]+H[3]/2}" fill="var(--mut)" font-size="${fs}" font-family="monospace">not in F&amp;O for this period</text>`;
 g+=lab(sm?'ΔOI · BUILD-UP':'CHANGE IN OI, COLOURED BY BUILD-UP',4);let md=0;const dl=new Array(n).fill(null);for(let i=1;i<n;i++)if(S.oi[i]!=null&&S.oi[i-1]!=null){dl[i]=S.oi[i]-S.oi[i-1];if(i>=v0)md=Math.max(md,Math.abs(dl[i]))}
 const mid=tops[4]+H[4]/2;g+=`<line x1="${L}" x2="${W-Rr}" y1="${mid}" y2="${mid}" stroke="var(--line2)"/>`;
 if(md>0){g+=`<text x="${L-5}" y="${tops[4]+9}" fill="var(--mut)" font-size="${fs}" text-anchor="end" font-family="monospace">${fmt(md)}</text><text x="${L-5}" y="${tops[4]+H[4]}" fill="var(--mut)" font-size="${fs}" text-anchor="end" font-family="monospace">−${fmt(md)}</text>`;
  for(let i=v0;i<n;i++){const d=dl[i];if(d==null||!(S.c[i]!=null&&S.c[i-1]!=null))continue;const up=S.c[i]>=S.c[i-1],col=d>=0?(up?G:R):(up?GL:RL),h=Math.abs(d)/md*H[4]/2;g+=`<rect x="${(xs(i)-bw/2).toFixed(1)}" y="${(d>=0?mid-h:mid).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(h,.5).toFixed(1)}" fill="${col}"/>`}}
 /* corporate-action markers */
 S.ev.forEach(([i,f])=>{if(i<v0)return;const x=xs(i);g+=`<line x1="${x}" x2="${x}" y1="${tops[0]}" y2="${tops[4]+H[4]}" stroke="${G}" stroke-dasharray="4 3" opacity=".7"/><text x="${x+4}" y="${tops[0]+24}" fill="${G}" font-size="${fs}" font-family="monospace">adjusted ×${f}</text>`});
 [v0,Math.round((v0+n-1)/2),n-1].forEach(i=>g+=`<text x="${xs(i)}" y="${TH-6}" fill="var(--mut)" font-size="${fs}" text-anchor="${i===v0?'start':i===n-1?'end':'middle'}" font-family="monospace">${D.dates[i]}</text>`);
 g+=`<line id="xh" x1="0" x2="0" y1="${tops[0]}" y2="${tops[4]+H[4]}" stroke="var(--mut)" visibility="hidden"/>`;
 const svg=document.getElementById('ch');svg.setAttribute('viewBox',`0 0 ${W} ${TH}`);svg.setAttribute('width',W);svg.setAttribute('height',TH);svg.innerHTML=g;
 /* header */
 const m=S.sm,last=S.c[n-1],lastOI=S.oi[n-1],dOI=dl[n-1],up=S.c[n-1]>=S.c[n-2];
 const bu=dOI==null?'–':dOI>=0?(up?'Long Buildup':'Cash Selling'):(up?'Cash Buying':'Long Unwind'),buc=dOI==null?'':(up?'g':'r');
 const rs=D.hz.map((h,k)=>{const r=m.rel[k];return `<div><span>${h[0]}</span> <b class="${cls(r[0])}">${pc(r[0])}</b> <i class="mut" style="font-style:normal">${rankIn(k,r)}</i></div>`}).join('');
 document.getElementById('sh').innerHTML=`<div class="hd1"><b>${cur}</b><span class="px">${last==null?'–':last.toFixed(2)}</span><span class="${cls(m.px)}">${pc(m.px,2)}</span></div>
 <div class="chips2"><div><span>DELIVERED</span>${fmt(m.dq)}</div><div><span>÷ 20D AVG</span>${m.ratio==null?'–':m.ratio.toFixed(2)+'×'}</div><div><span>DELIV %</span>${m.dp==null?'–':m.dp.toFixed(1)}</div><div><span>BSE %</span>${m.bse==null?'–':m.bse.toFixed(0)}</div>
 <div><span>SSF OI</span>${fmt(lastOI)}</div><div><span>ΔOI 1D</span><b class="${cls(dOI)}">${fL(dOI)}</b></div><div><span>OI BUILD-UP</span><b class="${buc}">${bu}</b></div></div>
 <div class="rsrow">${rs}</div>`;
 /* legend + hover */
 document.getElementById('lg').innerHTML=mas.map(([m])=>`<span><u style="border-color:${COL[m]}"></u>${m}</span>`).join('')+`<span><u style="border-color:var(--ink)"></u>price</span><span><i style="background:${G}"></i>Long Buildup</span><span><i style="background:var(--blue)"></i>Cash Buying</span><span><i style="background:${R}"></i>Cash Selling</span><span><i style="background:var(--am)"></i>Long Unwind</span>`;
 const ro=document.getElementById('ro');ro.innerHTML='<span class="mut">Move over the chart for daily detail</span>';
 const mv=e=>{const r=svg.getBoundingClientRect(),x=(e.clientX-r.left)/r.width*W;let i=Math.round(v0+(x-L)*(n-1-v0)/(W-L-Rr));i=Math.max(v0,Math.min(n-1,i));const xh=document.getElementById('xh');xh.setAttribute('x1',xs(i));xh.setAttribute('x2',xs(i));xh.setAttribute('visibility','visible');
  const ch=S.c[i]!=null&&S.c[i-1]!=null?(S.c[i]/S.c[i-1]-1)*100:null;ro.innerHTML=`${D.dates[i]} · close ${S.c[i]??'–'} <span class="${cls(ch)}">${pc(ch,2)}</span> · delivered ${fmt(S.dq[i])} (${S.rat[i]==null?'–':S.rat[i].toFixed(2)+'× avg'}) · ΔOI ${fL(dl[i])}`};
 svg.onpointermove=mv;svg.onpointerdown=mv;svg.onpointerleave=()=>{document.getElementById('xh').setAttribute('visibility','hidden')};
}
function draw(){
 if(!cur||document.getElementById('p-stocks').hidden||document.getElementById('sv-chart').hidden)return;
 const S=ensureStock(cur),n=S.c.length,v0=Math.max(0,n-rng),box=document.getElementById('chartbox'),W=Math.max(320,box.clientWidth-8),sm=W<560,fs=sm?10:11,L=sm?46:58,Rr=8;
 const xs=i=>L+(i-v0)*(W-L-Rr)/Math.max(1,n-1-v0),bw=Math.max(1.4,(W-L-Rr)/(n-v0)*.82);
 const line=(a,y,col,sw=1.5,dash=null,map=v=>v)=>{let d='',pen=false;for(let i=v0;i<n;i++){const v=a[i];if(v==null){pen=false;continue}d+=(pen?'L':'M')+xs(i).toFixed(1)+','+y(map(v)).toFixed(1);pen=true}return `<path d="${d}" fill="none" stroke="${col}" stroke-width="${sw}"${dash?' stroke-dasharray="'+dash+'"':''} stroke-linejoin="round"/>`};
 const candles=(S,y)=>{let o='';for(let i=v0;i<n;i++){const O=S.o[i],Hh=S.h[i],Ll=S.l[i],C=S.c[i];if(O==null||Hh==null||Ll==null||C==null)continue;const col=C>=O?G:R,x=xs(i).toFixed(1),top=y(Math.max(O,C)),bot=y(Math.min(O,C));o+=`<line x1="${x}" x2="${x}" y1="${y(Hh).toFixed(1)}" y2="${y(Ll).toFixed(1)}" stroke="${col}"/><rect x="${(xs(i)-bw/2).toFixed(1)}" y="${top.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1,bot-top).toFixed(1)}" fill="${col}"/>`}return o};
  const frame=(lo,hi,H,title,format=v=>v.toFixed(0))=>{const y=v=>26+(1-(v-lo)/(hi-lo||1))*(H-36);let g=`<text x="${L}" y="14" fill="var(--mut)" font-size="${fs+1}">${title}</text>`;for(let j=0;j<=2;j++){const v=lo+(hi-lo)*j/2,yy=y(v);g+=`<line x1="${L}" x2="${W-Rr}" y1="${yy}" y2="${yy}" stroke="var(--line)"/><text x="${L-5}" y="${yy+3}" fill="var(--mut)" font-size="${fs}" text-anchor="end" font-family="monospace">${format(v)}</text>`}return [y,g]};
 const setsvg=(id,H,g)=>{const s=document.getElementById(id);s.setAttribute('viewBox',`0 0 ${W} ${H}`);s.setAttribute('width',W);s.setAttribute('height',H);s.innerHTML=g;return s};
 const mas=D.mas.filter(m=>n>=m+1&&selectedMas.has(m)).map(m=>[m,sma(S.c,m)]),PH=sm?166:206,DH=sm?80:94,gap=22,dateH=20,plotBottom=PH+gap+DH,MH=plotBottom+dateH;
 let lo=1e18,hi=-1e18;for(let i=v0;i<n;i++){for(const v of [S.c[i],S.h&&S.h[i],S.l&&S.l[i]])if(v!=null){lo=Math.min(lo,v);hi=Math.max(hi,v)}}const lo0=lo,hi0=hi;mas.forEach(([,a])=>{for(let i=v0;i<n;i++){const v=a[i];if(v!=null&&v>lo0*.8&&v<hi0*1.25){lo=Math.min(lo,v);hi=Math.max(hi,v)}}});let pad=(hi-lo)*.05||1;lo-=pad;hi+=pad;
 let [yp,g]=frame(lo,hi,PH,'Price and moving averages',v=>v.toFixed(v>=1000?0:1));mas.forEach(([m,a])=>g+=line(a,yp,COL[m],m===200?1.9:1.3));g+=S.o?candles(S,yp):line(S.c,yp,'var(--ink)',1.8);
 const avg=new Array(n).fill(null);for(let i=20;i<n;i++){let s=0,c=0;for(let j=i-20;j<i;j++)if(S.dq[j]!=null){s+=S.dq[j];c++}if(c>=15)avg[i]=s/c}let dmax=0;for(let i=v0;i<n;i++)dmax=Math.max(dmax,S.dq[i]||0,avg[i]||0);dmax*=1.05;
 const yd=v=>PH+gap+(1-v/(dmax||1))*(DH-12);g+=`<text x="${L}" y="${PH+gap+6}" fill="var(--mut)" font-size="${fs+1}">Delivered shares, with the 20-day average</text>`;for(let i=v0;i<n;i++){const q=S.dq[i];if(q==null)continue;const hot=(S.rat[i]??0)>=thr,d=S.d[i],col=d===0?(hot?GR:GRL):d===1?(hot?G:GL):(hot?R:RL),h=q/(dmax||1)*(DH-12);g+=`<rect x="${(xs(i)-bw/2).toFixed(1)}" y="${(plotBottom-h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" fill="${col}"/>`}g+=line(avg,yd,'var(--ink)',1.4,'4 3');
 S.ev.forEach(([i,f])=>{if(i<v0)return;const x=xs(i);g+=`<line x1="${x}" x2="${x}" y1="8" y2="${plotBottom}" stroke="${G}" stroke-dasharray="4 3" opacity=".7"/><text x="${x+4}" y="38" fill="${G}" font-size="${fs}" font-family="monospace">adjusted ×${f}</text>`});g+=`<line x1="${L}" x2="${W-Rr}" y1="${plotBottom}" y2="${plotBottom}" stroke="var(--line2)"/>`;const dateIdx=sm?[v0,Math.round((v0+n-1)/2),n-1]:[v0,Math.round(v0+(n-1-v0)*.25),Math.round((v0+n-1)/2),Math.round(v0+(n-1-v0)*.75),n-1];dateIdx.forEach(i=>g+=`<text x="${xs(i)}" y="${plotBottom+15}" fill="var(--mut)" font-size="${fs}" text-anchor="${i===v0?'start':i===n-1?'end':'middle'}" font-family="monospace">${D.dates[i]}</text>`);g+=`<line id="xh" x1="0" x2="0" y1="8" y2="${plotBottom}" stroke="var(--mut)" visibility="hidden"/>`;const main=setsvg('ch',MH,g);
 const RH=sm?92:110,rsf=S.c.map((v,i)=>v!=null&&D.nifty[i]!=null?v/D.nifty[i]:null),rsm=sma(rsf,50);let base=null;for(let i=v0;i<n;i++)if(rsf[i]!=null){base=rsf[i];break}let rg='';if(base){const rb=v=>v/base*100;let rlo=1e18,rhi=-1e18;for(let i=v0;i<n;i++)for(const v of [rsf[i],rsm[i]])if(v!=null){rlo=Math.min(rlo,rb(v));rhi=Math.max(rhi,rb(v))}const rp=(rhi-rlo)*.08||1;rlo-=rp;rhi+=rp;let yr;[yr,rg]=frame(rlo,rhi,RH,'Strength against Nifty, with its 50-day average',v=>v.toFixed(0));rg+=line(rsm,yr,'var(--am)',1.3,null,rb)+line(rsf,yr,'var(--ink)',1.7,null,rb)}setsvg('rsch',RH,rg);
 const OH=sm?96:116,dl=new Array(n).fill(null);let omax=0;for(let i=1;i<n;i++){if(S.oi[i]!=null&&S.oi[i-1]!=null)dl[i]=S.oi[i]-S.oi[i-1];if(i>=v0)omax=Math.max(omax,S.oi[i]||0)}let [yo,og]=frame(0,omax*1.05||1,OH,'Futures open interest, coloured by price and OI',fmt);if(omax){for(let i=v0;i<n;i++){const oi=S.oi[i];if(oi==null)continue;const up=i>0&&S.c[i]!=null&&S.c[i-1]!=null&&S.c[i]>=S.c[i-1],od=dl[i],col=od==null?'var(--line2)':od>=0?(up?G:R):(up?'var(--blue)':'var(--am)'),h=yo(0)-yo(oi);og+=`<rect x="${(xs(i)-bw/2).toFixed(1)}" y="${yo(oi).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(.5,h).toFixed(1)}" fill="${col}"/>`}}else og+=`<text x="${L+4}" y="${OH/2}" fill="var(--mut)" font-size="${fs}" font-family="monospace">not in F&amp;O for this period</text>`;setsvg('oich',OH,og);
 const m=S.sm,last=S.c[n-1],lastOI=S.oi[n-1],dOI=dl[n-1],dOIPct=dOI!=null&&S.oi[n-2]?dOI/S.oi[n-2]*100:null,up=S.c[n-1]>=S.c[n-2],bu=dOI==null?'–':dOI>=0?(up?'Long Buildup':'Cash Selling'):(up?'Cash Buying':'Long Unwind'),buc=dOI==null?'':bu==='Long Buildup'?'g':bu==='Cash Selling'?'r':'';
 const rs=D.hz.map((h,k)=>{const r=m.rel[k];return `<div><span>${h[0]}</span> <b class="${cls(r[0])}">${pc(r[0])}</b> <i class="mut" style="font-style:normal">${rankIn(k,r)}</i></div>`}).join(''),rbadge=S.result?`<span class="resultmark" title="Upcoming result">${resultLabel(S.result)}</span>`:'';
 peerStrip(S);screensRow(S);resultRow(S);outlookRow(S);document.getElementById('sh').innerHTML=`<div class="hd1"><b>${cur}</b><button type="button" class="star${inWL(cur)?' on':''}" data-s="${cur}" aria-pressed="${inWL(cur)}" title="${inWL(cur)?'Remove from watchlist':'Add to watchlist'}">${inWL(cur)?'★':'☆'}</button>${rbadge}<span class="px">${last==null?'–':last.toFixed(2)}</span><span class="${cls(m.px)}">${pc(m.px,2)}</span></div><div class="chips2"><div><span>DELIVERED</span>${fmt(m.dq)}</div><div><span>÷ 20D AVG</span>${m.ratio==null?'–':m.ratio.toFixed(2)+'×'}</div><div><span>DELIV %</span>${m.dp==null?'–':m.dp.toFixed(1)}</div><div><span>BSE %</span>${m.bse==null?'–':m.bse.toFixed(0)}</div><div><span>SSF OI</span>${fmt(lastOI)}</div><div><span>ΔOI 1D</span><b class="${cls(dOIPct)}">${pc(dOIPct)}</b></div><div><span>OI SIGNAL</span><b class="${buc}">${bu}</b></div></div><div class="rsrow">${rs}</div>`;
 const events=[];for(let i=Math.max(1,n-5);i<n;i++){const move=S.c[i]!=null&&S.c[i-1]!=null?(S.c[i]/S.c[i-1]-1)*100:null,op=dl[i]!=null&&S.oi[i-1]?dl[i]/S.oi[i-1]*100:null,aboveAvg=(S.rat[i]??0)>1,cashbuy=aboveAvg&&move>0&&op<0,cashsell=aboveAvg&&move<0&&op>0;if(cashbuy){events.push({i,kind:'cash',tone:'cashbuy',txt:`${S.rat[i].toFixed(2)}× delivery · ${pc(op)} OI`});continue}if(cashsell){events.push({i,kind:'cashsell',tone:'cashsell',txt:`${S.rat[i].toFixed(2)}× delivery · ${pc(op)} OI`});continue}if((S.rat[i]??0)>=1.5)events.push({i,kind:'del',txt:`${S.rat[i].toFixed(2)}× delivery · ${pc(move)}`});if(op!=null&&Math.abs(op)>=3){const pu=move>=0,label=dl[i]>=0?(pu?'Long Buildup':'Cash Selling'):(pu?'Cash Buying':'Long Unwind');events.push({i,kind:'oi',txt:`${label} · ${pc(op)} OI`})}}events.sort((a,b)=>b.i-a.i);let ih='<div class="ititle">Recent activity, 5 sessions</div>';if(S.result)ih+=`<div class="resultbox"><b>UPCOMING RESULT</b>${S.result.date} · ${S.result.status}</div>`;ih+=events.length?events.map(e=>`<div class="ievent${e.tone?' '+e.tone:''}"><span class="idate">${D.dates[e.i].slice(5)}</span><span class="itag ${e.kind}">${e.kind==='del'?'DELIVERY':e.kind==='cash'?'CASH BUYING':e.kind==='cashsell'?'CASH SELLING':'OI'}</span>${e.txt}</div>`).join(''):'<div class="inone">No above-average delivery cash-buying/cash-selling signal, delivery ≥1.5× average, or daily OI move ≥3% in the last 5 sessions.</div>';ih+='<div class="mahere"><div class="ititle">At a moving average</div>'+(S.at&&S.at.length?S.at.map(a=>`<div class="mahit"><b>${a.ma}-DAY MA</b>${a.crossed?'<span class="cross">CROSSED TODAY</span>':''}<br><span class="${a.new?'fresh':''}">${a.above?'above':'below'} by ${Math.abs(a.dist).toFixed(2)}% · ${Math.abs(a.dist/a.sigma).toFixed(2)}σ${a.new?' · new today':''}</span></div>`).join(''):'<div class="inone">Not currently within 0.5σ of an active moving average.</div>')+'</div>';document.getElementById('insights').innerHTML=patternPanels(S)+ih;requestAnimationFrame(placeActivity);
 callPanel(S);fundPanel(S);
 guidanceRow(S);
 document.getElementById('lg').innerHTML=mas.map(([m])=>`<span><u style="border-color:${COL[m]}"></u>${m}</span>`).join('')+`<span><u style="border-color:var(--ink)"></u>price / RS</span><span><i style="background:${G}"></i>Long Buildup</span><span><i style="background:var(--blue)"></i>Cash Buying</span><span><i style="background:${R}"></i>Cash Selling</span><span><i style="background:var(--am)"></i>Long Unwind</span>`;
 const ro=document.getElementById('ro');ro.innerHTML='<span class="mut">Move over the price chart for daily detail, or press ← → on it</span>';const mv=e=>{const r=main.getBoundingClientRect(),x=(e.clientX-r.left)/r.width*W;let i=Math.round(v0+(x-L)*(n-1-v0)/(W-L-Rr));i=Math.max(v0,Math.min(n-1,i));const xh=document.getElementById('xh');xh.setAttribute('x1',xs(i));xh.setAttribute('x2',xs(i));xh.setAttribute('visibility','visible');const ch=S.c[i]!=null&&S.c[i-1]!=null?(S.c[i]/S.c[i-1]-1)*100:null,op=dl[i]!=null&&S.oi[i-1]?dl[i]/S.oi[i-1]*100:null;ro.innerHTML=`${D.dates[i]} · close ${S.c[i]??'–'} <span class="${cls(ch)}">${pc(ch,2)}</span> · delivered ${fmt(S.dq[i])} (${S.rat[i]==null?'–':S.rat[i].toFixed(2)+'× avg'}) · OI ${fmt(S.oi[i])} · ΔOI ${pc(op)}`};main.onpointermove=mv;main.onpointerdown=mv;main.onpointerleave=()=>document.getElementById('xh').setAttribute('visibility','hidden');
}
let rz;window.addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(draw,120)});
const h0=location.hash.slice(1);cur=D.stocks[h0]?h0:D.default;/* Click handlers for everything inside `R` (the whole page at start, a panel when it is first opened). The heavy panels are held as inert text until their tab is first opened. */
function bindPanel(R){
R.querySelectorAll('.copytbl').forEach(b=>b.onclick=()=>{const v=b.closest('.copyblock'),t=v.querySelector('.copytable'),rows=[...t.querySelectorAll('tr')].filter(r=>!r.hidden).map(r=>[...r.children].map(c=>c.textContent.trim()).join('\t')).join('\n'),m=v.querySelector('.copymsg');const done=ok=>{m.textContent=ok?'Copied '+(t.querySelectorAll('tbody tr:not([hidden])').length)+' rows':'Could not copy: select the table and copy it by hand';setTimeout(()=>m.textContent='',3000)};if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(rows).then(()=>done(true),()=>done(false));else{const a=document.createElement('textarea');a.value=rows;document.body.appendChild(a);a.select();let ok=false;try{ok=document.execCommand('copy')}catch(e){}a.remove();done(ok)}});
R.querySelectorAll('.tlfilter').forEach(b=>b.onclick=()=>{const p=b.closest('.timeline'),k=b.dataset.k;p.querySelectorAll('.tlfilter').forEach(x=>x.classList.toggle('on',x===b));p.querySelectorAll('.tlnode').forEach(n=>n.hidden=k!=='all'&&n.dataset.k!==k);p.querySelectorAll('.tlphase').forEach(ph=>ph.hidden=![...ph.querySelectorAll('.tlnode')].some(n=>!n.hidden))});
R.querySelectorAll('.tlgone a[data-tl]').forEach(a=>a.onclick=()=>{const n=document.getElementById('tl-'+a.dataset.tl);if(n){document.querySelectorAll('.tlfilter')[0].click();n.scrollIntoView({behavior:'smooth',block:'center'});n.classList.add('flash');setTimeout(()=>n.classList.remove('flash'),1600)}});
R.querySelectorAll('.fotoggle').forEach(b=>b.onclick=()=>{const v=b.closest('.subview'),only=b.dataset.fo==='1';v.querySelectorAll('.fotoggle').forEach(x=>x.classList.toggle('on',x===b));v.querySelectorAll('[data-fo]:not(.fotoggle)').forEach(x=>x.hidden=only&&x.dataset.fo!=='1')});
R.querySelectorAll('.h52tab').forEach(b=>b.onclick=()=>{const p=b.closest('.panel');p.querySelectorAll('.h52tab').forEach(x=>x.classList.toggle('on',x===b));p.querySelectorAll('.h52group').forEach(x=>x.hidden=x.dataset.h52Group!==b.dataset.h52)});
R.querySelectorAll('.h52cap').forEach(b=>b.onclick=()=>{const g=b.closest('.h52group'),f=b.dataset.mcapFilter;g.querySelectorAll('.h52cap').forEach(x=>x.classList.toggle('on',x===b));g.querySelectorAll('.h52card').forEach(x=>x.hidden=f!=='all'&&x.dataset.mcap!==f)});
R.querySelectorAll('.basetab').forEach(b=>b.onclick=()=>{const p=b.closest('.panel');p.querySelectorAll('.basetab').forEach(x=>x.classList.toggle('on',x===b));p.querySelectorAll('.basegroup').forEach(x=>x.hidden=x.dataset.baseGroup!==b.dataset.base)});
R.querySelectorAll('.urchip').forEach(b=>b.onclick=()=>{const g=b.closest('.urgrp');g.querySelectorAll('.urchip').forEach(x=>x.classList.toggle('on',x===b));urState[g.dataset.grp]=b.dataset.v;renderUpcoming()});
{const q=R.querySelector('#ur-q');if(q)q.oninput=renderUpcoming}
R.querySelectorAll('.subtab').forEach(b=>b.onclick=()=>{const bar=b.closest('.subtabs'),root=subRoot(bar);bar.querySelectorAll('.subtab').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b))});root.querySelectorAll(':scope > .subview').forEach(v=>v.hidden=v.dataset.sub!==b.dataset.sub);
 if(b.dataset.sub==='chart')draw();else if(b.dataset.sub==='watch')renderWatch();else if(b.dataset.sub==='follow')renderFollow();else if(b.dataset.sub==='results')renderUpcoming();else if(b.dataset.sub==='temp'||b.dataset.sub==='power')drawAlt();const bc=root.querySelector('.basecount');if(bc)bc.hidden=b.dataset.sub==='follow'});
R.querySelectorAll('.basefilter').forEach(b=>b.onclick=()=>{const f=b.dataset.baseFilter;activeBaseFilters.has(f)?activeBaseFilters.delete(f):activeBaseFilters.add(f);try{localStorage.setItem('desk-base-filters',JSON.stringify([...activeBaseFilters]))}catch(e){}applyBaseFilters()});
R.querySelectorAll('.basetab').forEach(b=>{const old=b.onclick;b.onclick=()=>{old();applyBaseFilters()}});applyBaseFilters();
R.querySelectorAll('.exswitchbtn').forEach(b=>b.onclick=()=>{const p=b.closest('.panel');p.querySelectorAll('.exswitchbtn').forEach(x=>x.classList.toggle('on',x===b));p.querySelectorAll('.exchangegroup').forEach(x=>x.hidden=x.dataset.exchangeGroup!==b.dataset.exchange)});
R.querySelectorAll('.seg[data-h]').forEach(b=>b.onclick=()=>{const v=b.closest('.uview')||document;v.querySelectorAll('.seg[data-h]').forEach(x=>x.classList.toggle('on',x===b));v.querySelectorAll('.hz').forEach(h=>h.hidden=h.dataset.h!==b.dataset.h)});
R.querySelectorAll('.ptchip').forEach(b=>b.onclick=()=>{const v=b.closest('.ptview');
 if(b.dataset.mode){v.querySelectorAll('.ptchip[data-mode]').forEach(x=>x.classList.toggle('on',x===b));v.querySelectorAll('[data-view]').forEach(x=>x.hidden=x.dataset.view!==b.dataset.mode);return}
 if(b.dataset.fo||b.dataset.ev)b.classList.toggle('on');else v.querySelectorAll('.ptchip[data-st]').forEach(x=>x.classList.toggle('on',x===b));
 const st=v.querySelector('.ptchip[data-st].on').dataset.st,fo=!!v.querySelector('.ptchip[data-fo].on'),ev=!!v.querySelector('.ptchip[data-ev].on');let n=0;
 v.querySelectorAll('[data-status]').forEach(e=>{e.hidden=!((st==='ALL'||(st==='CONF'?e.dataset.conf==='1':e.dataset.status===st))&&(!fo||e.dataset.fo==='1')&&(!ev||e.dataset.ev==='1'));if(!e.hidden)n++});
 v.querySelector('.ptnone').hidden=n>0});
R.querySelectorAll('.ptc:not(.acc)').forEach(c=>PTC.observe(c));R.querySelectorAll('.acc').forEach(c=>ACC.observe(c));
R.querySelectorAll('.accmode').forEach(b=>b.onclick=()=>{const p=b.closest('.panel');p.querySelectorAll('.accmode').forEach(x=>x.classList.toggle('on',x===b));p.querySelectorAll('[data-accview]').forEach(x=>x.hidden=x.dataset.accview!==b.dataset.v)});
R.querySelectorAll('.ptfbtn').forEach(b=>b.onclick=()=>{const v=b.closest('.subview');v.querySelectorAll('.ptfbtn').forEach(x=>x.classList.toggle('on',x===b));v.querySelectorAll('.ptview').forEach(x=>x.hidden=x.dataset.tf!==b.dataset.tf)});
R.querySelectorAll('.exwd').forEach(c=>{const f=()=>{const d=c.querySelector('.wdsel').value,p=c.querySelector('.wdper').value;c.querySelectorAll('.wdview').forEach(v=>v.hidden=!(v.dataset.wd===d&&v.dataset.wp===p))};c.querySelector('.wdsel').onchange=f;c.querySelector('.wdper').onchange=f});
R.querySelectorAll('.exrbtn').forEach(b=>b.onclick=()=>{const v=b.closest('.exlayout');v.querySelectorAll('.exrbtn').forEach(x=>x.classList.toggle('on',x===b));v.querySelectorAll('.exrange').forEach(x=>x.hidden=x.dataset.xr!==b.dataset.xr)});
}
document.addEventListener('click',e=>{const a=e.target.closest('a[data-jump]');if(a){e.preventDefault();const t=document.getElementById(a.dataset.jump);if(t)t.scrollIntoView({behavior:'smooth',block:'start'})}});
document.addEventListener('click',e=>{const a=e.target.closest('a[data-go]');if(a){e.preventDefault();tab(a.dataset.go);window.scrollTo(0,0)}});
/* Sector map: one tile per group, sized by market value and coloured by its average move against the largest move on show; a click lists the group's stocks. */
let smP=0,smOpen=null,smAll=false,smW=0;
/* Rows of tiles, largest first: a row's height follows its total and a tile's width its share of the row, so area follows the value. The rows are split to keep tiles near two wide by one tall. minW and minH keep the smallest names readable. */
function smRows(v,W,H,minW,minH){const n=v.length,sum=v.reduce((a,b)=>a+b,0)||1,best=[[0,null]];
 const widths=(a,b)=>{const s=v.slice(a,b);let fix=s.map(()=>false),out=s;for(let k=0;k<8;k++){const free=s.reduce((t,x,i)=>t+(fix[i]?0:x),0)||1,room=W-minW*fix.filter(Boolean).length;out=s.map((x,i)=>fix[i]?minW:x/free*room);const next=out.map((x,i)=>fix[i]||x<minW);if(next.every((x,i)=>x===fix[i]))break;fix=next}return out};
 const row=(a,b)=>({a,b,h:Math.max(minH,v.slice(a,b).reduce((p,q)=>p+q,0)/sum*H),ws:widths(a,b)});
 for(let b=1;b<=n;b++){best[b]=[1e9,null];for(let a=b-1;a>=0&&(b-a)*minW<=W;a--){const r=row(a,b),c=best[a][0]+r.ws.reduce((t,x)=>t+Math.abs(Math.log(x/r.h/2)),0)+r.h/minH*.6;if(c<best[b][0])best[b]=[c,r]}}
 const out=[];for(let b=n;b>0;b=best[b][1].a)out.unshift(best[b][1]);return out}
function renderSectors(){const box=document.getElementById('td-sectors');if(!box||!D.sectors)return;const rows=D.sectors.filter(r=>r[1][smP]!=null).sort((a,b)=>b[1][smP]-a[1][smP]),mx=Math.max(...rows.map(r=>Math.abs(r[1][smP])),.5);
 const tint=v=>`color-mix(in srgb,var(${v>=0?'--hg':'--hr'}) ${Math.round(8+62*Math.min(1,Math.abs(v)/mx))}%,var(--panel))`;
 box.querySelectorAll('.smp').forEach(b=>b.classList.toggle('on',+b.dataset.p===smP));
 const grid=box.querySelector('.smgrid'),W=grid.clientWidth;if(!W)return;const phone=W<600,by=[...rows].sort((a,b)=>(b[3]||0)-(a[3]||0)||b[2].length-a[2].length),few=phone&&!smAll&&by.length>24,show=few?by.slice(0,24):by,caps=show.some(r=>r[3]>0),size=r=>caps?r[3]||0:r[2].length,cr=v=>v>=1e5?`\u20b9${(v/1e5).toFixed(1)} lakh crore`:`\u20b9${Math.round(v).toLocaleString('en-IN')} crore`;
 const lay=smRows(show.map(size),W,few?380:phone?640:270,phone?Math.floor(W/3)-1:106,phone?52:46);
 for(let go=0;go<9;go++){let y=0;grid.innerHTML=lay.map((R,k)=>{let x=0;const top=y;y+=R.h;return R.ws.map((w,q)=>{const r=show[R.a+q],l=x;x+=w;return `<button type="button" class="smt${smOpen===r[0]?' on':''}" data-row="${k}" data-g="${escH(r[0])}" aria-expanded="${smOpen===r[0]}" title="${escH(r[0])} \u00b7 ${r[2].length} stocks${r[3]?' \u00b7 '+cr(r[3]):''}" style="left:${l.toFixed(1)}px;top:${top.toFixed(1)}px;width:${(w-2).toFixed(1)}px;height:${(R.h-2).toFixed(1)}px;background:${tint(r[1][smP])}"><span>${escH(r[0])}</span><b>${pc(r[1][smP],1)}</b></button>`}).join('')}).join('');grid.style.height=y+'px';
  const tight=new Set([...grid.children].filter(t=>t.scrollHeight>t.clientHeight+1).map(t=>+t.dataset.row));if(!tight.size)break;tight.forEach(k=>lay[k].h+=7)}
 const name=r=>`${escH(r[0])} <b class="${cls(r[1][smP])}">${pc(r[1][smP],1)}</b>`;box.querySelector('.smends').innerHTML=`<span>Strongest: ${rows.slice(0,3).map(name).join(', ')}</span><span>Weakest: ${rows.slice(-3).reverse().map(name).join(', ')}</span>`+(few?`<button type="button" class="small">Show all ${rows.length} groups</button>`:'');
 const o=box.querySelector('.smopen'),g=rows.find(r=>r[0]===smOpen);o.hidden=!g;if(g)o.innerHTML=`<b>${escH(g[0])}</b> `+g[2].filter(x=>x[smP+1]!=null).sort((a,b)=>b[smP+1]-a[smP+1]).map(x=>`<span class="smst"><a class="stk" data-s="${escH(x[0])}">${escH(x[0])}</a> <span class="${cls(x[smP+1])}">${pc(x[smP+1],1)}</span></span>`).join('')}
{const g=document.querySelector('.smgrid');if(g)new ResizeObserver(()=>{if(g.clientWidth&&g.clientWidth!==smW){smW=g.clientWidth;renderSectors()}}).observe(g)}
document.addEventListener('click',e=>{const p=e.target.closest('.smp'),t=e.target.closest('.smt');if(e.target.closest('.smends .small')){smAll=true;renderSectors()}else if(p){smP=+p.dataset.p;renderSectors()}else if(t){smOpen=smOpen===t.dataset.g?null:t.dataset.g;renderSectors()}});
function rdApply(sec,expand){if(!sec)return;let fo=false;try{fo=localStorage.getItem('desk-rd-fo')==='1'}catch(e){}
 sec.querySelectorAll('.rdfo').forEach(b=>b.classList.toggle('on',(b.dataset.fo==='1')===fo));
 sec.querySelectorAll('.tdrd').forEach(box=>{const lis=[...box.querySelectorAll('li')],keep=lis.filter(li=>!fo||li.dataset.fo==='1'),open=expand&&expand===box?!box.dataset.open:!!box.dataset.open;
  if(expand===box){if(open)box.dataset.open='1';else delete box.dataset.open}
  lis.forEach(li=>li.hidden=true);keep.forEach((li,i)=>li.hidden=!open&&i>=8);
  const c=box.querySelector('.rdcount');if(c){const n=+(fo?c.dataset.fo:c.dataset.all);c.textContent=n;box.querySelector('.rdword').textContent=n===1?'STOCK':'STOCKS'}
  const none=box.querySelector('.rdnone');if(none)none.hidden=!(lis.length&&!keep.length);
  const m=box.querySelector('button.tdrdmore');if(m){m.hidden=keep.length<=8;m.textContent=open?'SHOW FEWER':'SHOW ALL '+keep.length}})}
document.addEventListener('click',e=>{const b=e.target.closest('.tdreadouts .rdfo');if(b){try{localStorage.setItem('desk-rd-fo',b.dataset.fo==='1'?'1':'0')}catch(x){}rdApply(b.closest('.tdreadouts'));return}
 const m=e.target.closest('.tdreadouts button.tdrdmore');if(m)rdApply(m.closest('.tdreadouts'),m.closest('.tdrd'))});
function renderToday(){renderSectors();rdApply(document.querySelector('.tdreadouts'));document.querySelectorAll('.tdfocus[data-s]').forEach(el=>{const S=ensureStock(el.dataset.s),p=(D.stocks[el.dataset.s].pt||[]).find(x=>x.k===el.dataset.k&&x.tf===el.dataset.tf&&x.st===el.dataset.st);if(S&&p)el.querySelector('.tdchart').innerHTML=patChart(S,p,true)})}
const SL_CAP=8;
function slChart(S,lv){const n=S.c.length,from=Math.max(0,n-90),W=250,H=92,L=2,Rr=2,T=4,Bt=4;let lo=1e18,hi=-1e18;const ma=[];
 for(let i=from;i<n;i++){if(S.h[i]!=null)hi=Math.max(hi,S.h[i]);if(S.l[i]!=null)lo=Math.min(lo,S.l[i]);let s=0,m=0;for(let j=Math.max(0,i-49);j<=i;j++)if(S.c[j]!=null){s+=S.c[j];m++}ma.push(m>=50?s/m:null)}
 if(hi<=lo)return'';const pad=(hi-lo)*.05;lo-=pad;hi+=pad;const st=(W-L-Rr)/(n-from),x=i=>L+(i-from+.5)*st,y=v=>T+(1-(v-lo)/(hi-lo))*(H-T-Bt),bw=Math.max(1,st*.62);let g='';
 if(lv>lo&&lv<hi)g+=`<line x1="${L}" x2="${W-Rr}" y1="${y(lv).toFixed(1)}" y2="${y(lv).toFixed(1)}" stroke="var(--ac)" stroke-dasharray="4 3"/>`;
 for(let i=from;i<n;i++){const o=S.o[i],h=S.h[i],l=S.l[i],c=S.c[i];if(o==null||h==null||l==null||c==null)continue;const col=c>=o?G:R;g+=`<line x1="${x(i).toFixed(1)}" x2="${x(i).toFixed(1)}" y1="${y(h).toFixed(1)}" y2="${y(l).toFixed(1)}" stroke="${col}" stroke-width=".8"/><rect x="${(x(i)-bw/2).toFixed(1)}" y="${y(Math.max(o,c)).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(.8,Math.abs(y(o)-y(c))).toFixed(1)}" fill="${col}"/>`}
 const pts=ma.map((v,k)=>v!=null&&v>lo&&v<hi?x(from+k).toFixed(1)+','+y(v).toFixed(1):null).filter(Boolean);if(pts.length>1)g+=`<polyline points="${pts.join(' ')}" fill="none" stroke="var(--am)" stroke-width="1.1"/>`;
 return`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Last ${n-from} sessions, the 50-day average and the trigger level">${g}</svg>`}
function slApply(expand){const root=document.querySelector('.slist');if(!root)return;let fo=false;try{fo=localStorage.getItem('desk-sl-fo')==='1'}catch(e){}
 root.querySelectorAll('.slfo').forEach(b=>b.classList.toggle('on',(b.dataset.fo==='1')===fo));root.querySelectorAll('.slrec').forEach(e=>e.hidden=(e.dataset.rec==='fo')!==fo);
 root.querySelectorAll('.ptdchip').forEach(e=>e.hidden=fo&&e.dataset.fo!=='1');root.querySelectorAll('.slwatch .ptdchips').forEach(e=>e.hidden=!e.querySelector('.ptdchip:not([hidden])'));{const w=root.querySelector('.slwatch');if(w)w.hidden=!w.querySelector('.ptdchips:not([hidden])')}
 root.querySelectorAll('.slcol').forEach(box=>{if(expand===box){if(box.dataset.open)delete box.dataset.open;else box.dataset.open='1'}const open=!!box.dataset.open,rows=[...box.querySelectorAll('.slrow')],keep=rows.filter(r=>!fo||r.dataset.fo==='1');
  rows.forEach(r=>r.hidden=true);keep.forEach((r,i)=>{r.hidden=!open&&i>=SL_CAP;const c=r.querySelector('.slchart');if(!r.hidden&&!c.firstChild){const S=ensureStock(r.dataset.s);if(S&&S.c)c.innerHTML=slChart(S,+r.dataset.lv)}});
  box.querySelector('.slcount').textContent=keep.length;box.querySelector('.slnone').hidden=keep.length>0;const m=box.querySelector('.slmore');m.hidden=keep.length<=SL_CAP;m.textContent=open?'SHOW FEWER':'SHOW ALL '+keep.length})}
document.addEventListener('click',e=>{const b=e.target.closest('.slfo');if(b){try{localStorage.setItem('desk-sl-fo',b.dataset.fo==='1'?'1':'0')}catch(x){}slApply();return}const m=e.target.closest('.slmore');if(m)slApply(m.closest('.slcol'))});
const LAZY_INIT={calls:()=>renderUpcoming(),patterns:()=>{slApply();applyBaseFilters()}};
function ensurePanel(k){const p=document.getElementById('p-'+k);if(!p||!p.dataset.lazy)return;const t=document.getElementById('lazy-'+k);
 p.innerHTML=t.textContent.replace(/<\\\/script/g,'</script').replace(/<\\!--/g,'<!--');delete p.dataset.lazy;bindPanel(p);if(LAZY_INIT[k])LAZY_INIT[k]()}
bindPanel(document);renderWatch();renderHeat();renderPower();list();draw();renderToday();
/* Dark or light: the choice lives in this browser; <head> applies it before the first paint, this runs the switch and keeps the embedded pages in step. */
const TH=document.documentElement;
function thFrame(f){try{const d=f.contentDocument.documentElement,c=getComputedStyle(TH);[['bg','bg'],['fg','ink'],['mut','mut'],['line','line'],['card','panel']].forEach(([a,b])=>d.style.setProperty('--'+a,c.getPropertyValue('--'+b)));d.style.colorScheme=TH.dataset.mode}catch(e){}}
function thApply(){const b=document.getElementById('thbtn'),to=TH.dataset.mode==='light'?'Dark':'Light';if(b){b.setAttribute('aria-label','Switch to '+to.toLowerCase()+' mode');b.title=b.getAttribute('aria-label')}
 const t=document.querySelector('meta[name=theme-color]');if(t)t.content=getComputedStyle(TH).getPropertyValue('--bg').trim();document.querySelectorAll('iframe').forEach(thFrame)}
document.addEventListener('load',e=>{if(e.target.tagName==='IFRAME')thFrame(e.target)},true);
document.addEventListener('click',e=>{if(!e.target.closest('#thbtn'))return;TH.dataset.mode=TH.dataset.mode==='light'?'dark':'light';try{localStorage.setItem('desk-mode',TH.dataset.mode)}catch(x){}thApply()});thApply();
/* The page always opens on Today, at the top. An old link that names a stock (#CUB) only picks that stock for the Stocks tab. */
try{history.scrollRestoration='manual';if(location.hash)history.replaceState(null,'',location.pathname+location.search)}catch(e){}window.scrollTo(0,0);
"""
