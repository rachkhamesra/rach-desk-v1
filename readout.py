"""One readout per stock: what every screen on the page says about it, added up into a single number with the reasons.

Points, each group counted once (the strongest reading in it), so one kind of evidence cannot outvote the rest:
  pattern        a breakout +2 on high delivery (+1 without), a breakdown -2 / -1; a setup at the trigger +1 or -1 by the way it points
  base           a fresh or near Breakout Base +1
  delivery       cash accumulation, confirmed or tracking, is listed but not scored: past listings trailed the average F&O stock over the next week, month and three months
  open interest  F&O only, over five sessions: open interest up 5% or more with price up 2% or more (long build-up) +1, with price down 2% or more (short build-up) -1;
                 falling open interest is listed (short covering, long unwinding) but not scored, since it is positions closing rather than being opened
  short screens  -1 for each short-idea screen that flags the stock, at most -2
  sector         part of a sector cluster near a breakout together +1
The total is a tally of what the screens see, not a forecast or a probability. The replays on the Technical Patterns tab say how far the pattern part has carried in the past.
"""
import numpy as np
import pandas as pd

import patterns as P

OI_MOVE, PX_MOVE, LOOK = 5.0, 2.0, 5          # open interest change %, price change %, over this many sessions
GROUPS = ("pattern", "base", "delivery", "oi", "short", "sector")


def lean(score, bull, bear):
    if bull >= 2 and bear <= -2: return "CONFLICTING"
    if score >= 3: return "LEANS UP"
    if score <= -3: return "LEANS DOWN"
    if score >= 1: return "TILTS UP"
    if score <= -1: return "TILTS DOWN"
    return "NEUTRAL"


def _pattern_points(r, kind, bias):
    st = r["status"]
    if st == "BREAKOUT": return 2 if r.get("confirmed") else 1
    if st == "BREAKDOWN": return -2 if r.get("confirmed") else -1
    if st == "AT TOP": return 1
    if st == "AT BOTTOM": return -1
    if st == "SETUP": return 1 if bias == "bullish" else -1 if bias == "bearish" else 0
    return 0


def build(M):
    """{sym: dict(score, bull, bear, lean, why=[[points, group, text, counted], ...])} for every stock at least one screen has something to say about."""
    rows = {}

    def add(sym, group, pts, text):
        rows.setdefault(sym, {}).setdefault(group, []).append((pts, text))

    titles = {k: (t, b) for k, t, b in P.KINDS}
    for tf in ("daily", "weekly"):
        X = (M.get("patterns") or {}).get(tf)
        if not X: continue
        for kind, (title, bias) in titles.items():
            for r in X["found"][kind]:
                pts = _pattern_points(r, kind, bias)
                if not pts: continue
                st = r["status"].lower() + (" on high delivery" if r.get("confirmed") and r["status"] in ("BREAKOUT", "BREAKDOWN") else "")
                add(r["sym"], "pattern", pts, f"{tf} {title.lower()}: {st}")
    bases = M.get("breakout_bases")
    if bases is not None and len(bases):
        for r in bases.itertuples():
            if str(r.stage) in ("fresh", "near"): add(r.sym, "base", 1, f"breakout base, {r.stage}")
    for df, pts, lab in ((M.get("cash_accumulation"), 0, "confirmed"), (M.get("cash_tracking"), 0, "tracking")):
        if df is not None and len(df):
            for r in df.itertuples(): add(r.sym, "delivery", pts, f"cash accumulation {lab}: {int(r.days)} setup days, delivery {r.ratio:.1f}× its 20-day average")
    sh = M.get("shorts") or {}
    for key, v in (sh.get("screens") or {}).items():
        for r in v["rows"].itertuples(): add(r.sym, "short", -1, f"short idea: {v['title'].lower()}")
    for c in (M.get("sector_clusters") or []):
        for m in c["members"]: add(m["sym"], "sector", 1, f"sector cluster: {c['group']}, {len(c['members'])} stocks near a breakout together")
    oi, C, T = M.get("OIadj"), M.get("C"), M.get("T", -1)
    if oi is not None and C is not None and len(C) > LOOK:
        t = T if T >= 0 else len(C) - 1
        for s in (M.get("memberships") or {}).get("fo", []):
            if s not in oi or s not in C: continue
            o0, o1, p0, p1 = oi[s].iloc[t - LOOK], oi[s].iloc[t], C[s].iloc[t - LOOK], C[s].iloc[t]
            if not all(np.isfinite([o0, o1, p0, p1])) or o0 <= 0 or p0 <= 0: continue
            do, dp = (o1 / o0 - 1) * 100, (p1 / p0 - 1) * 100
            if abs(do) < OI_MOVE or abs(dp) < PX_MOVE: continue
            name, pts = (("long build-up", 1) if dp > 0 else ("short build-up", -1)) if do > 0 else (("short covering", 0) if dp > 0 else ("long unwinding", 0))
            add(s, "oi", pts, f"{name}: open interest {do:+.0f}%, price {dp:+.1f}% over {LOOK} sessions")
    out = {}
    for sym, g in rows.items():
        why, bull, bear = [], 0, 0
        for group in GROUPS:
            items = g.get(group)
            if not items: continue
            pos = max([p for p, _ in items if p > 0], default=0)
            neg = max(-2, sum(p for p, _ in items)) if group == "short" else min([p for p, _ in items if p < 0], default=0)
            bull += pos; bear += neg                       # a stock with a pattern each way keeps both
            left = {1: pos, -1: neg}                       # mark the items that make up the group's points; the rest are listed greyed out
            for p, text in sorted(items, key=lambda x: -abs(x[0])):
                sg = (p > 0) - (p < 0); use = bool(sg) and left[sg] != 0 and abs(p) <= abs(left[sg])
                if use: left[sg] -= p
                why.append([p, group, text, int(use)])
        score = bull + bear
        out[sym] = dict(score=int(score), bull=int(bull), bear=int(bear), lean=lean(score, bull, bear), why=why)
    return out


def top(R, n=None, fo=None, beyond=2):
    """Readouts scoring above +beyond and below -beyond, strongest first, ties broken by how many kinds of evidence agree: (ups, downs) as lists of (sym, readout).
    A stock whose screens point both ways is kept if its total clears the bar; its lean says CONFLICTING. n caps each list (None for all)."""
    items = [(s, r) for s, r in (R or {}).items() if fo is None or s in fo]
    agree = lambda r, sign: len({w[1] for w in r["why"] if w[0] * sign > 0 and w[3]})
    ups = sorted([x for x in items if x[1]["score"] > beyond], key=lambda x: (-x[1]["score"], -agree(x[1], 1), x[0]))
    downs = sorted([x for x in items if x[1]["score"] < -beyond], key=lambda x: (x[1]["score"], -agree(x[1], -1), x[0]))
    return (ups, downs) if n is None else (ups[:n], downs[:n])
