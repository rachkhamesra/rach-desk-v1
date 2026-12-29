"""Alternative data: air passengers by month, from the DGCA's monthly statistics (dgca.gov.in): one Excel file a year for the whole market and for each airline.

The current and the previous year are read again on every refresh, because the regulator revises them. Growth is on the same month a year earlier.
"""
import io, json, os, re
from urllib.parse import quote

import pandas as pd
import requests

SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "airlines_seed.json")
SCAN = "https://www.dgca.gov.in/digigov-portal/scan?"
FILES = "https://public-prd-dgca.s3.ap-south-1.amazonaws.com/"        # where the DGCA's own page loads its files from
UA = {"User-Agent": "Mozilla/5.0"}
SERIES = [("domestic", "Domestic", "All airlines, flights within India", r"total domestic", None), ("international", "International", "Indian airlines' flights abroad", r"total international", None),
          ("indigo", "IndiGo", "IndiGo, flights within India", r"indigo", "INDIGO"), ("spicejet", "SpiceJet", "SpiceJet, flights within India", r"spicejet", "SPICEJET")]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
SHOW = 36


def parse_year(content):
    """{month 1-12: (passengers, load factor %)} from the first table of a yearly file, which is scheduled traffic. Months not yet reported are left out."""
    import openpyxl
    out = {}
    for r in openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True).worksheets[0].iter_rows(values_only=True):
        c = str(r[0] or "").strip().upper()
        if c.startswith("TOTAL"): break
        if c[:3] not in MONTHS or len(r) < 8 or c.startswith("MONTH"): continue
        try: pax, seats = float(r[4]), float(r[7])
        except (TypeError, ValueError): continue
        if pax > 0: out[MONTHS.index(c[:3]) + 1] = (int(pax), round(seats, 1))
    return out


def _content(content_id, service, session):
    r = session.post(SCAN, data=dict(baseLocale="", screenId="10000001", classification="", actionVal="viewStaticData", requestType="ApplicationRH", attachId="", langType="1", ruleBookId="259", contentId=str(content_id), serviceName=service, attr=""), headers=UA, timeout=30)
    r.raise_for_status(); return r.text


def year_pages(text): return {int(y): i for i, y in re.findall(r'monthlyStatistics/259/(\d+)/html\\?">\s*Air Transport Statistics for (\d{4})', text)}


def file_links(text):
    """{lower-case row name: file path} from one year's page."""
    out = {}
    for row in re.findall(r"<tr>(.*?)</tr>", json.loads(text)["contentText"], re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S); link = re.search(r'data-url="([^"]+\.xlsx?)"', row)
        if len(cells) > 1 and link: out[re.sub(r"<[^>]+>|&nbsp;", " ", cells[1]).strip().lower()] = link[1].replace("jsp/dgca/", "")
    return out


def download(years, log=print):
    """{series: {'YYYY-MM': [passengers, load factor]}} for the given years; a file that cannot be read is skipped and logged."""
    s, out = requests.Session(), {}; pages = year_pages(_content(4184, "getParentData", s))
    for y in years:
        if y not in pages: continue
        links = file_links(_content(pages[y], "fetchRulebookContentDtlsList", s))
        for key, _, _, pattern, _ in SERIES:
            path = next((p for n, p in links.items() if re.fullmatch(pattern, n)), None)
            if not path: log(f"airlines: no {key} file for {y}"); continue
            try:
                r = s.get(FILES + quote(path), headers=UA, timeout=30); r.raise_for_status()
                for m, v in parse_year(r.content).items(): out.setdefault(key, {})[f"{y}-{m:02d}"] = list(v)
            except Exception as e: log(f"airlines: {key} {y} skipped ({type(e).__name__})")
    return out


def _json(path):
    try:
        with open(path) as f: return json.load(f)
    except (OSError, ValueError): return {}


def refresh(root, today, fetch=download, log=print):
    path = os.path.join(root, "power", "airlines.json"); os.makedirs(os.path.dirname(path), exist_ok=True)          # data/power is already cached by the build
    today = pd.Timestamp(today); store = _json(path); data = {k: dict(v) for k, v in _json(SEED).items()}
    for k, v in store.get("data", {}).items(): data.setdefault(k, {}).update(v)
    if store.get("asked") != f"{today:%Y-%m-%d}":
        try:
            for k, v in fetch([today.year - 1, today.year], log).items(): data.setdefault(k, {}).update(v)
            with open(path, "w") as f: json.dump(dict(asked=f"{today:%Y-%m-%d}", data=data), f)
        except Exception as e: log(f"airlines: not refreshed ({type(e).__name__}: {e}); using what is stored")
    return data


def growth(series, month, months=1):
    """% change in passengers over the last `months` months to `month` on the same months a year earlier, or None if any is missing."""
    end = pd.Period(month, "M"); now, then = ([series.get(str(end - k - back)) for k in range(months)] for back in (0, 12))
    if any(v is None for v in now + then): return None
    return round((sum(v[0] for v in now) / sum(v[0] for v in then) - 1) * 100, 1)


def build(data):
    if not data.get("domestic"): return None
    out = []
    for key, name, what, _, symbol in SERIES:
        s = data.get(key) or {}
        if not s: continue
        last = max(s); end = pd.Period(last, "M"); fy = (end.month - 4) % 12 + 1; months = [str(end - k) for k in range(SHOW - 1, -1, -1)]
        out.append(dict(key=key, name=name, what=what, symbol=symbol, latest=end.strftime("%b %Y"), fy=growth(s, last, fy), fy_label=f"Apr–{end.strftime('%b %Y')}" if fy > 1 else end.strftime("%b %Y"), load_last=(s.get(str(end - 12)) or [None, None])[1],
                        months=[dict(m=pd.Period(m, "M").strftime("%b %Y"), pax=s[m][0], load=s[m][1], yoy=growth(s, m)) for m in months if m in s]))
    return dict(series=out)


def load_and_build(root, today, log=print): return build(refresh(root, today, log=log))
