"""Alternative data: reservoir storage, the area of India in drought, and what the next month looks like.

Reservoirs: CEA's Daily Generation Report, sub-report 6 (npp.gov.in): 31 hydropower reservoirs, each with the energy its water could generate now and when full. Storage here is that energy as a
share of full, so a high dam counts for more than a low one holding the same water. It is not the Central Water Commission's weekly bulletin of 178 reservoirs, whose site refuses automated requests.

Drought: the India Drought Monitor of IIT Gandhinagar (indiadroughtmonitor.in): the weekly share of India's area in drought, and its forecast for 7, 15 and 30 days ahead.
El Nino: NOAA's three-month index, already kept by heat.py.
"""
import datetime as dt
import io, json, os, re

import numpy as np
import pandas as pd
import requests

import heat

SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "reservoirs_seed.csv")      # weekly history from December 2018, then the days each build adds
FORECAST_SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "drought_forecasts.json")
URL = "https://npp.gov.in/public-reports/cea/daily/dgr/{d:%d-%m-%Y}/dgr6-{d:%Y-%m-%d}.xls"
IDM = "https://indiadroughtmonitor.in/data/"
UA = {"User-Agent": "Mozilla/5.0"}
FOLDER = os.path.join("power", "water")      # inside a folder the build already caches (see daily.yml: its list must not change)
LOOK_BACK = 10                  # days asked for again while they are missing: reports appear a day or two late
MIN_ROWS = 28                   # a report with fewer usable reservoirs than this is not stored
SPIKE = 0.2                     # a single reading this far (as a share of full) from its neighbours is dropped
MAX_HOLD = 21                   # days a missing reservoir keeps its last reading
REGIONS = [("North", ("Himachal", "Punjab", "Rajasthan", "Uttarakhand", "Uttar Pradesh")), ("West & Central", ("Gujarat", "Madhya", "Maharashtra")),
           ("South", ("Andhra", "Karnataka", "Kerala", "Tamil Nadu", "Telangana")), ("East", ("Odisha", "Manipur"))]
NICE = {"R.P. SAGAR": "Rana Pratap Sagar", "SABRIGRI": "Sabarigiri", "KUNDAH GROUP": "Kundah group", "ALMATTI": "Almatti", "PONG": "Pong"}


def region_of(state): return next((r for r, keys in REGIONS if any(state.startswith(k) for k in keys)), None)


def nice(name): return NICE.get(name, name.title())


# ------------------------------------------------------------------ reservoirs
def parse_report(content, day):
    """[(reservoir, state, MU when full, MU now)] from one report. Columns are found by their headings, because their positions have moved twice. Raises ValueError on a file that is not this report."""
    import xlrd
    try: s = xlrd.open_workbook(file_contents=content, logfile=io.StringIO()).sheet_by_index(0)
    except xlrd.XLRDError as e: raise ValueError(f"not an Excel report ({e})")
    rows = [s.row_values(i) for i in range(s.nrows)]
    if f"{day:%d-%b-%Y}".lower() not in " ".join(str(c) for r in rows[:4] for c in r).lower(): raise ValueError("the report is for another date")
    at = next((i for i, r in enumerate(rows) if any("Energy Content At FRL" in str(c) for c in r)), None)
    if at is None: raise ValueError("no energy columns")
    col = lambda text: next(j for j, c in enumerate(rows[at]) if text in str(c))
    f, n, st, lv, ly = (col(t) for t in ("Energy Content At FRL", "Energy Content At Present", "State", "Present Reservoir Level", "Same Day Last Year")); out, copied = [], 0
    for r in rows[at + 1:]:
        name = re.sub(r"\s+", " ", str(r[0])).strip()
        if not isinstance(r[f], float) or not isinstance(r[n], float) or r[f] <= 0 or not region_of(str(r[st]).strip()): continue
        if isinstance(r[lv], float) and r[lv] > 0 and r[lv] == r[ly]: copied += 1; continue          # last year's level repeated as today's: a placeholder, so the last real reading is kept
        if 0 <= r[n] <= r[f] * 1.1: out.append((name, str(r[st]).strip(), r[f], min(r[n], r[f])))
    if len(out) + copied < MIN_ROWS or len(out) < MIN_ROWS / 2: raise ValueError(f"only {len(out)} usable reservoirs")
    return out


def fetch_day(day, session=None):
    """The rows of one day, or None when that day is not published."""
    r = (session or requests).get(URL.format(d=day), headers=UA, timeout=25)
    if r.status_code == 404: return None
    r.raise_for_status()
    return parse_report(r.content, day)


def read_store(path):
    return pd.read_csv(path, dtype={"date": str}) if os.path.exists(path) else pd.DataFrame(columns=["date", "name", "state", "full", "now"])


def refresh_reservoirs(root, today, fetch=fetch_day, log=print):
    path = os.path.join(root, FOLDER, "reservoirs.csv"); os.makedirs(os.path.dirname(path), exist_ok=True)
    have = pd.concat([read_store(SEED), read_store(path)], ignore_index=True).drop_duplicates(["date", "name"], keep="last")
    dates, new, fails = set(have["date"]), [], 0; today = pd.Timestamp(today).date()
    for k in range(LOOK_BACK):
        d = today - dt.timedelta(days=k)
        if d.isoformat() in dates or fails >= 2: continue
        try: rows = fetch(d)
        except (requests.RequestException, ValueError) as e:
            log(f"water: {d} skipped ({type(e).__name__}: {e})"); fails += isinstance(e, requests.RequestException); continue
        if rows: new += [dict(date=d.isoformat(), name=a, state=b, full=c, now=x) for a, b, c, x in rows]
    if new: have = pd.concat([have, pd.DataFrame(new)], ignore_index=True)
    have = have.astype({"full": float, "now": float})                              # joining an empty store leaves the numbers as objects
    seed = set(read_store(SEED)["date"]); have[~have["date"].isin(seed)].to_csv(path, index=False)
    return have.sort_values(["date", "name"]).reset_index(drop=True)


def storage(df):
    """(MU now by date and reservoir, MU when full by reservoir). A reading of nothing straight after a well-filled one is a gap in the report, not an empty dam; gaps keep the last reading for up to three weeks."""
    now = df.pivot_table(index="date", columns="name", values="now", aggfunc="last"); now.index = pd.to_datetime(now.index); now = now.sort_index()
    full = df.sort_values("date").groupby("name")["full"].last()
    before = now.ffill().shift(1); now = now.mask((now == 0) & (before > full * 0.1))
    mid = now.ffill().rolling(5, center=True, min_periods=3).median(); spike = (now - mid).abs() > full * SPIKE                # one reading far from the two on either side is a typo; a monsoon rise keeps going and is untouched
    spike.iloc[-2:] = False; step = (now.iloc[-1] - now.iloc[:-1].ffill().iloc[-1]).abs() > full * 0.35 if len(now) > 1 else None      # the newest cannot be checked against what follows, so only a very large jump is held back
    if step is not None: spike.iloc[-1] = step
    now = now.mask(spike)
    seen = pd.DataFrame(np.where(now.notna(), now.index.values[:, None], np.datetime64("NaT")), now.index, now.columns).ffill()
    return now.ffill().where((now.index.values[:, None] - seen) <= pd.Timedelta(days=MAX_HOLD)), full


def pct_full(now, full, names):
    n = now[names]; return (n.sum(axis=1) / n.notna().mul(full[names], axis=1).sum(axis=1) * 100).dropna()


# ------------------------------------------------------------------ year against year
def calendar_years(s, last_year, avg_from):
    """Three 365-day arrays for the shared year chart: the latest year, the year before, and the average of the full years from avg_from up to that one. Weekly points are joined by straight lines, never across more than 70 days."""
    s = s[~s.index.duplicated(keep="last")].sort_index(); days = pd.date_range(s.index[0], s.index[-1]); d = s.reindex(days).interpolate(limit_area="inside")
    pos = pd.Series(np.arange(len(days), dtype=float), days).where(s.reindex(days).notna()); wide = (pos.bfill() - pos.ffill()) > 70
    d = heat.drop_feb29(d.mask(wide).to_frame("v"))["v"]
    grid = lambda y: d[d.index.year == y].groupby(heat.doy365(d[d.index.year == y].index)).last()
    first = int(heat.doy365(pd.DatetimeIndex(["2001-01-01"]))[0])
    arr = {y: grid(y).reindex(range(first, first + 365)).to_numpy(float) for y in range(avg_from, last_year + 1)}
    past = np.array([arr[y] for y in range(avg_from, last_year)]); n = np.isfinite(past).sum(axis=0)
    mean = np.where(n >= min(3, len(past)), np.nansum(past, axis=0) / np.maximum(n, 1), np.nan)
    out = lambda a: [None if not np.isfinite(v) else round(float(v), 1) for v in a]
    return [out(arr[last_year]), out(arr[last_year - 1]), out(mean)]


def latest(arrays):
    """(now, a year ago, average) on the last day the latest year has."""
    i = max(k for k, v in enumerate(arrays[0]) if v is not None); return dict(now=arrays[0][i], last=arrays[1][i], avg=arrays[2][i])


def reservoir_block(df):
    now, full = storage(df)
    if not len(now) or now.index[-1].year - now.index[0].year < 2: return None
    y, y0 = int(now.index[-1].year), int(now.index[0].year) + (now.index[0].dayofyear > 31); state = df.groupby("name")["state"].last(); names = list(full.index); groups = []
    for label, pick in [("All 31 reservoirs" if len(names) == 31 else f"All {len(names)} reservoirs", names)] + [(r, [n for n in names if region_of(state[n]) == r]) for r, _ in REGIONS]:
        a = calendar_years(pct_full(now, full, pick), y, y0); groups.append(dict(name=label, n=len(pick), years=a, **latest(a)))
    rows = []
    for n in names:
        a = calendar_years((now[n] / full[n] * 100).dropna(), y, y0); rows.append(dict(name=nice(n), state=state[n].replace("Madhya", "Madhya Pradesh").replace("Himachal", "Himachal Pradesh").replace("Andhra", "Andhra Pradesh"), region=region_of(state[n]), **latest(a)))
    return dict(asof=f"{now.index[-1]:%d %b %Y}", labels=[str(y), str(y - 1), f"{y0}–{str(y - 1)[2:]} average"], groups=groups, rows=sorted(rows, key=lambda r: r["now"]))


# ------------------------------------------------------------------ drought
def parse_area(text):
    """Weekly share of India's area in drought (D0 or worse) and in severe drought (D2 or worse), by week-ending date."""
    out = {}
    for line in text.splitlines():
        p = line.split()
        if len(p) != 9: continue
        try: v = [float(x) for x in p]; day = pd.Timestamp(int(v[0]), int(v[1]), int(v[2]))
        except ValueError: continue
        if abs(v[3] + v[4] - 100) < 0.5 and v[4] >= v[6]: out[day] = (v[4], v[6])
    return pd.DataFrame.from_dict(out, orient="index", columns=["d0", "d2"]).sort_index()


def parse_forecast(text):
    """dict(start, india=[7, 15, 30 days], regions=[(name, [..])]) from the monitor's forecast note, or None if it is worded differently."""
    m = re.search(r"initialized (\d{4}-\d\d-\d\d)", text); n = re.search(r"cover about ([\d.]+)% of India at 7 days, ([\d.]+)% at 15 days and ([\d.]+)% at 30 days", text)
    if not m or not n: return None
    regs = [(a.strip(), [float(b), float(c), float(d)]) for a, b, c, d in re.findall(r"^- ([A-Za-z ]+): ([\d.]+)% / ([\d.]+)% / ([\d.]+)%", text, re.M)]
    return dict(start=m[1], india=[float(x) for x in n.groups()], regions=regs)


def parse_regions(text):
    """Share of each region in drought now, from the weekly national summary."""
    return {a: float(b) for a, b in re.findall(r"^- ([A-Za-z ]+):.*?About ([\d.]+)% of the area is in drought", text, re.M)}


def score(forecasts, area, days=30, slack=4):
    """How the monitor's past 30-day forecasts did: average actual less forecast, average size of the miss, and the same for simply assuming no change. None with under 10 to judge."""
    e, naive = [], []
    for f in forecasts:
        start = pd.Timestamp(f["start"]); gap = abs(area.index - (start + pd.Timedelta(days=days))); base = area.index[abs(area.index - start) <= pd.Timedelta(days=slack)]
        if not len(area) or gap.min() > pd.Timedelta(days=slack) or not len(base): continue
        actual = area["d0"].iloc[int(gap.argmin())]; e.append(actual - f["india"][2]); naive.append(actual - area["d0"][base[0]])
    if len(e) < 10: return None
    return dict(n=len(e), bias=round(float(np.mean(e)), 1), miss=round(float(np.mean(np.abs(e))), 1), naive=round(float(np.mean(np.abs(naive))), 1))


def _get(root, name, url, today, log):
    """A small text file, asked for once a day; the stored copy when the site cannot be reached."""
    path = os.path.join(root, FOLDER, name); stamp = path + ".day"; os.makedirs(os.path.dirname(path), exist_ok=True); day = f"{pd.Timestamp(today):%Y-%m-%d}"
    if os.path.exists(path) and os.path.exists(stamp) and open(stamp).read() == day: return open(path, encoding="utf-8").read()
    try:
        r = requests.get(url, headers=UA, timeout=25); r.raise_for_status(); r.encoding = "utf-8"
        open(path, "w", encoding="utf-8").write(r.text); open(stamp, "w").write(day); return r.text
    except requests.RequestException as e:
        log(f"water: {name} not refreshed ({type(e).__name__})"); return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def drought_block(area, forecasts, regions):
    if len(area) < 60: return None
    y, y0 = int(area.index[-1].year), int(area.index[0].year) + (area.index[0].dayofyear > 31); a = calendar_years(area["d0"], y, y0); last = area.iloc[-1]
    f = forecasts[-1] if forecasts and abs(pd.Timestamp(forecasts[-1]["start"]) - area.index[-1]) <= pd.Timedelta(days=14) else None
    return dict(asof=f"{area.index[-1]:%d %b %Y}", labels=[str(y), str(y - 1), f"{y0}–{str(y - 1)[2:]} average"], years=a, **latest(a), severe=round(float(last["d2"]), 1), week=round(float(last["d0"] - area["d0"].iloc[-2]), 1),
                forecast=f and dict(india=f["india"], start=f"{pd.Timestamp(f['start']):%d %b}", regions=[dict(name=n, now=regions.get(n), f=v) for n, v in f["regions"]]), record=score(forecasts, area))


def load_drought(root, today, log=print):
    area = parse_area(_get(root, "area.txt", IDM + "India_Drought_Area_Timeseries.txt", today, log))
    try:
        with open(FORECAST_SEED) as f: kept = {x["start"]: x for x in json.load(f)}
    except (OSError, ValueError): kept = {}
    path = os.path.join(root, FOLDER, "forecasts.json")
    try:
        with open(path) as f: kept.update({x["start"]: x for x in json.load(f)})
    except (OSError, ValueError): pass
    regions = {}
    if len(area):
        day = f"{area.index[-1]:%Y-%m-%d}"; got = parse_forecast(_get(root, "forecast.txt", IDM + f"forecast_summaries/drought_{day}.txt", today, log)); regions = parse_regions(_get(root, "summary.txt", IDM + f"summaries/summary_{day}.txt", today, log))
        if got: kept[got["start"]] = got
        with open(path, "w") as f: json.dump(sorted(kept.values(), key=lambda x: x["start"]), f)
    return drought_block(area, sorted(kept.values(), key=lambda x: x["start"]), regions)


def el_nino(oni):
    """The latest three-month reading in words."""
    if not oni: return None
    k = max(oni); v = oni[k]; size = abs(v); word = "Neutral" if size < 0.5 else ("Very strong" if size >= 2 else "Strong" if size >= 1.5 else "Moderate" if size >= 1 else "Weak") + (" El Niño" if v > 0 else " La Niña")
    return dict(value=round(v, 1), word=word, month=f"{pd.Timestamp(k + '-01') - pd.DateOffset(months=1):%b} to {pd.Timestamp(k + '-01') + pd.DateOffset(months=1):%b %Y}", warm=v >= 0.5)


def load_and_build(root, today, log=print):
    out = {}
    for key, job in (("reservoirs", lambda: reservoir_block(refresh_reservoirs(root, today, log=log))), ("drought", lambda: load_drought(root, today, log)), ("nino", lambda: el_nino(heat.fetch_oni(root, today, log=log)))):
        try: out[key] = job()
        except Exception as e: out[key] = None; log(f"water: {key} skipped ({type(e).__name__}: {e})")
    return out if out.get("reservoirs") or out.get("drought") else None
