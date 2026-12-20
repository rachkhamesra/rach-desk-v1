"""Quarterly results (revenue, EBITDA, PAT, EPS) for the F&O stocks and every company above Rs 25,000 crore, read from config/fundamentals_q.txt.

The file is pulled by hand from StockScans for now; see its header for the format. Each stock gets the last eight
quarters, oldest first, for the four bar charts under its price charts.
"""
import os
import re

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "fundamentals_q.txt")
LENDERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "fundamentals_lenders.txt")


def _quarters_ending(last, n=8):
    """['Q3 FY25', ..., 'Q2 FY27'] for n consecutive quarters ending at `last` ('Q2 FY27')."""
    m = re.fullmatch(r"Q([1-4]) FY(\d\d)", last.strip())
    if not m: raise ValueError(f"bad quarter {last!r}")
    k = int(m.group(2)) * 4 + int(m.group(1)) - 1
    return [f"Q{j % 4 + 1} FY{j // 4:02d}" for j in range(k - n + 1, k + 1)]


def _nums(field, n):
    if field.strip() == "": return None
    v = [float(x) for x in field.split(",")]
    if len(v) != n: raise ValueError(f"expected {n} values, got {len(v)}")
    return [int(round(x)) if abs(x) >= 100 else round(x, 2) for x in v]


def _opt(field, n):
    """Like _nums, but blanks inside the list stay None (ROE the source does not have)."""
    v = field.split(",")
    if len(v) != n: raise ValueError(f"expected {n} values, got {len(v)}")
    return [None if x.strip() == "" else round(float(x), 2) for x in v]


def load(path=PATH, lenders=LENDERS):
    """{symbol: dict(q=[quarter labels], r=revenue, e=EBITDA or None for lenders, p=PAT, s=EPS, st=standalone?)} plus '_asof'.

    Banks, NBFCs and insurers (no EBITDA) also get lend=True, r = revenue + other income, and roe (a list, None where missing)."""
    out, asof = {}, None
    if not os.path.exists(path): return out
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("#"):
            m = re.search(r"pulled (\d{4}-\d{2}-\d{2})", line)
            if m: asof = m.group(1)
            continue
        if not line.strip(): continue
        f = line.split("|")
        sym, per = f[0].strip(), f[1].strip()
        q = [p.strip() for p in per.split(";")] if ";" in per else _quarters_ending(per)
        n = len(q)
        try:
            r, e, p, s = (_nums(f[i], n) for i in (2, 3, 4, 5))
        except ValueError as ex:
            print(f"fundamentals: skipped {sym}: {ex}"); continue
        if r is None or p is None or s is None: continue
        out[sym] = dict(q=q, r=r, e=e, p=p, s=s, st=len(f) > 6 and f[6].strip() == "S")
    if lenders and os.path.exists(lenders):
        for line in open(lenders, encoding="utf-8"):
            if line.startswith("#") or not line.strip(): continue
            g = line.rstrip("\n").split("|")
            d = out.get(g[0].strip())
            if d is None or d["e"] is not None: continue
            n = len(d["q"])
            try:
                oi = _nums(g[1], n); roe = _opt(g[2], n) if len(g) > 2 and g[2].strip() else None
            except ValueError as ex:
                print(f"fundamentals: lender extras skipped for {g[0]}: {ex}"); continue
            d["lend"] = True
            if oi: d["r"] = [a + b for a, b in zip(d["r"], oi)]
            d["roe"] = roe if roe and any(x is not None for x in roe) else None
    if out and asof: out["_asof"] = asof
    return out
