"""The EXHAUSTION view under Technicals. All calculations run in the browser (assets/exhaustion_engine.js), so any past session and any setting can be replayed from the daily history the page already
holds. This file adds the three things that history lacks (traded volume, the futures premium and expiry sessions) and the empty shell the script fills."""
import json, os
import numpy as np, pandas as pd
import rotation, sectors

HERE = os.path.dirname(os.path.abspath(__file__))
_read = lambda n: open(os.path.join(HERE, "assets", n), encoding="utf-8").read()
CSS = _read("exhaustion.css")
JS = "\n" + _read("exhaustion_engine.js").split("if(typeof module")[0] + "\n" + _read("exhaustion_ui.js")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
EXPIRY_FALL = 0.035


def pack_share(dq, tq):
    """Delivered shares per thousand traded, two base-36 characters a session ('--' when not known). The page gets volume back as delivered / share, so a share under 1 in 1,000 is left out."""
    s = (dq / tq * 1000).to_numpy(float); ok = np.isfinite(s) & (s >= 1) & (s <= 1000.5)
    return "".join(DIGITS[int(round(v)) // 36] + DIGITS[int(round(v)) % 36] if k else "--" for v, k in zip(s, ok))


def expiry_sessions(oi):
    """Sessions on which a futures series expired: the median F&O stock's open interest falls by more than 3.5% as the expiring contracts drop out. Read from that session's own figures."""
    if oi is None or not oi.shape[1]: return []
    fall = (oi / oi.shift(1) - 1).median(axis=1)
    return [int(i) for i in np.flatnonzero((fall < -EXPIRY_FALL).to_numpy())]


def oi_median(oi):
    """The median F&O stock's daily change in open interest. Taken off every stock's own change, it removes the monthly expiry cycle."""
    if oi is None or not oi.shape[1]: return []
    return [None if pd.isna(v) else round(float(v), 5) for v in (oi / oi.shift(1) - 1).replace([np.inf, -np.inf], np.nan).median(axis=1)]


def payload(M):
    """vol: packed delivery share; prem: futures price over cash in basis points, less that day's F&O median (which takes out interest and time to expiry); exp: expiry sessions; oim: the median F&O stock's daily change in open interest."""
    fo = [s for s in M["memberships"].get("fo", []) if s in M["C"].columns]; syms = [s for s in M["memberships"].get("top1000", M["syms"]) if s in M["C"].columns]
    syms = list(dict.fromkeys(syms + fo)); out = dict(vol={}, prem={}, exp=[], groups={}, res={}, cap={})
    if M.get("TQ") is not None: out["vol"] = {s: pack_share(M["DQ"][s], M["TQ"][s]) for s in syms}
    fut = M.get("fut")
    if fut is not None:
        cols = [s for s in fo if s in fut.columns]; p = (fut[cols] / M["close_raw"][cols] - 1) * 1e4; p = p.where(p.abs() < 1000); p = p.sub(p.median(axis=1), axis=0)
        out["prem"] = {s: json.dumps([None if pd.isna(v) else int(round(v)) for v in p[s]], separators=(",", ":")) for s in cols}
    oi = M["OIadj"][[s for s in fo if s in M["OIadj"].columns]]; out["exp"] = expiry_sessions(oi); out["oim"] = oi_median(oi)
    out["groups"] = {s: g for s, g in sectors.load().items() if s in M["C"].columns}
    out["res"] = rotation.results_sessions(M["dates"], out["groups"], M.get("results_calendar"), M.get("aliases"))
    out["cap"] = {s: int(round(v)) for s, v in (M.get("market_cap_cr") or {}).items() if s in M["C"].columns and pd.notna(v)}
    return out


def data_script(M):
    d = M.get("exhaustion")
    return "" if not d else '<script id="ex-data" type="application/json">' + json.dumps(d, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def tab(M):
    if not M.get("exhaustion"): return '<div class="card rempty">The exhaustion scanner could not be built in this run. The build log has the reason.</div>'
    return '<div id="exh"><p class="mut">Reading three years of prices…</p></div>'
