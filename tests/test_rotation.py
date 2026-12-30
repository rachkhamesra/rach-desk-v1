"""The SECTORS tab. The browser engine (assets/sector_engine.js) and rotation.py are written separately; here they must agree on made-up prices with gaps, a new listing and a suspended stock."""
import json, os, shutil, subprocess, sys
import numpy as np, pandas as pd, pytest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import rotation, sectors, sectors_tab

N, GROUPS = 320, 9


def sample(seed=3, n=N):
    rng = np.random.default_rng(seed); dates = pd.bdate_range("2024-01-01", periods=n); C, g = {}, {}
    for k in range(GROUPS):
        drift = rng.normal(0, .012, n)
        for j in range(3 if k == 8 else 5): C[f"S{k}{j}"] = 100 * np.exp(np.cumsum(drift + rng.normal(0, .015, n))); g[f"S{k}{j}"] = f"Group {k}"
    C = pd.DataFrame(C, index=dates).round(2)
    C.iloc[:150, 0] = np.nan                                # listed later
    C.iloc[200:230, 7] = C.iloc[199, 7]                     # suspended: the last price is carried
    DQ = pd.DataFrame(rng.lognormal(10, .5, C.shape).round(), index=dates, columns=C.columns).where(C.notna()); DQ.iloc[200:230, 7] = np.nan
    return dict(C=C, H=C * 1.01, L=C * .99, DQ=DQ, nifty=(1000 * np.exp(np.cumsum(rng.normal(0, .008, n)))).round(2)), g


def engine(M, g, tmp_path, **kw):
    f = lambda d, s: [None if x != x else round(float(x), 4) for x in d[s]]
    st = {s: dict(c=f(M["C"], s), h=f(M["H"], s), l=f(M["L"], s), dq=f(M["DQ"], s), oi=[]) for s in g}
    a, b = tmp_path / "in.json", tmp_path / "out.json"; a.write_text(json.dumps(dict(stocks=st, groups=g, nifty=list(map(float, M["nifty"])), **kw)))
    subprocess.run(["node", os.path.join(HERE, "run_engine.js"), str(a), str(b)], check=True, capture_output=True); return json.loads(b.read_text())


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node runs the page's engine")
frame = lambda O, k: pd.DataFrame({s: pd.Series(v[k], dtype=float) for s, v in O["secs"].items()})


@needs_node
def test_engine_agrees_with_python(tmp_path, monkeypatch):
    M, g = sample(); monkeypatch.setattr(sectors, "load", lambda: g); O = engine(M, g, tmp_path)
    M["RAT"] = M["DQ"] / pd.DataFrame({s: [np.nan if t < 20 else np.nanmean(M["DQ"][s].to_numpy()[t - 20:t]) if np.isfinite(M["DQ"][s].to_numpy()[t - 20:t]).any() else np.nan for t in range(N)] for s in g}, index=M["C"].index)
    P = rotation.panel(M)
    for k, p in dict(ix=P["ix"], rp=P["rp"], rs=P["rs"], rm=P["rm"], rk=P["rank"], b50=P["b50"], ex5=P["ex"][5], ex120=P["ex"][120]).items():
        a = frame(O, k); b = p.reset_index(drop=True)[a.columns]
        assert (a.isna() == b.isna()).all().all(), k
        assert np.nanmax(np.abs((a - b).to_numpy())) < 1e-6, k
    assert frame(O, "rk")["Group 8"].isna().all()          # three stocks: below the minimum, so never ranked
    assert {k: [x["sector"] for x in v] for k, v in rotation.summary(M, P).items()} == O["lead"]


@needs_node
def test_nothing_looks_ahead(tmp_path):
    """Cutting the history short must not change any earlier figure."""
    M, g = sample(); whole = engine(M, g, tmp_path); cut = {k: (v.iloc[:260] if hasattr(v, "iloc") else v[:260]) for k, v in M.items()}; part = engine(cut, g, tmp_path)
    for k in ("ix", "rs", "rm", "rk", "b50", "dm", "dz", "hi", "bo", "bd", "disp", "ex20"):
        a, b = frame(whole, k).iloc[:260], frame(part, k); assert np.allclose(a, b, equal_nan=True), k


@needs_node
def test_cap_weights_use_only_figures_already_published(tmp_path):
    M, g = sample(); sh = {s: [None, 1.0 + i % 3] for i, s in enumerate(g)}; cw = frame(engine(M, g, tmp_path, eff=[0, 200], sh=sh), "cw")["Group 1"]
    assert cw.iloc[:199].isna().all() and cw.iloc[201:].notna().all()
    s = [x for x in g if g[x] == "Group 1"]; w = pd.Series({x: sh[x][1] for x in s}) * M["C"][s].iloc[250]; r = M["C"][s].iloc[251] / M["C"][s].iloc[250] - 1; live = M["C"][s].iloc[251].notna()
    assert cw[251] / cw[250] - 1 == pytest.approx((w * r)[live].sum() / w[live].sum(), abs=1e-6)


@needs_node
def test_repeats_inside_twenty_sessions_are_not_new_cases(tmp_path):
    M, g = sample(); rec = engine(M, g, tmp_path, record=True)["rec"]; assert sum(r["n"] for r in rec.values()) > 0
    for r in rec.values():
        by = {}
        for s, t, *_ in r["starts"]: by.setdefault(s, []).append(t)
        for t in by.values(): assert all(b - a >= 20 for a, b in zip(sorted(t), sorted(t)[1:]))


def test_index_file_must_be_for_the_day_asked():
    text = "Index Name,Index Date,Closing Index Value\nNifty 50,29-12-2026,26000.5\nNifty 500,29-12-2026,-\n"
    v = rotation.parse_index_file(text, pd.Timestamp("2026-12-29")); assert v[0] == 26000.5 and pd.isna(v[2]) and pd.isna(v[1])
    assert rotation.parse_index_file(text, pd.Timestamp("2026-12-28")) is None


def test_index_levels_are_fetched_only_when_missing(tmp_path):
    asked = []; day = pd.Timestamp("2027-01-04"); seed = pd.read_csv(rotation.SEED, parse_dates=["date"])["date"].iloc[-1]
    class R: status_code = 200; text = "Index Name,Index Date,Closing Index Value\nNifty 50,04-01-2027,27000\n"
    get = lambda u: asked.append(u) or R; x = rotation.load_indices(str(tmp_path), [seed, day], get=get)
    assert len(asked) == 1 and x["Nifty 50"].iloc[1] == 27000 and pd.isna(x["Nifty 500"].iloc[1])
    rotation.load_indices(str(tmp_path), [seed, day], get=get); assert len(asked) == 1


def test_market_value_file_period():
    a, b = rotation.caps_period("https://x/Average_MCAP_July2026ToDecember2026_1.xlsx"); assert (a, b) == (pd.Timestamp("2026-07-01"), pd.Timestamp("2026-12-31"))
    assert rotation.caps_period("https://x/other.xlsx") is None
    c = rotation.load_caps(None, {"RELIANCE": 1.0}, "x/Average_MCAP_July2026ToDecember2026_1.xlsx"); assert c["effective"].max() == pd.Timestamp("2027-01-01")


def test_missing_data_leaves_a_clear_message():
    assert "could not be prepared" in sectors_tab.tab({}, lambda v: "") and sectors_tab.today({}) == "" and sectors_tab.data_script({}) == ""


@needs_node
def test_pair_gap_closes_only_when_the_ratio_returns():
    """One gap that snaps back, one step that never does (its Z-score still falls as the average catches up), and the same answers with the legs swapped or the future cut off."""
    code = """const E=require(process.argv[1]),N=400,mk=f=>{const c=Array.from({length:N},(_,t)=>f(t));return {c,ret:c.map((v,i)=>i?v/c[i-1]-1:NaN)}},w=t=>1+.01*Math.sin(t*1.7);
    const back=mk(t=>100*w(t)*(t>=200&&t<210?.8:1)),step=mk(t=>100*w(t)*(t>=200?.8:1)),flat=mk(t=>100+t%2*.1),g=(a,b,T)=>{const G=E.gaps(E.pair(a,b,N),T);return {n:G.n,closed:G.closed,state:G.state,days:G.past.map(x=>x.days),s:G.now&&G.now.s}};
    console.log(JSON.stringify({back:g(back,flat,399),swap:g(flat,back,399),open:g(back,flat,205),step:g(step,flat,399),stepEarly:g(step,flat,202),caught:g(step,flat,250),before:g(step,flat,199)}))"""
    # session 210 is back at 100 but on the low side of the ripple, just under the old average; 211 is the first above it
    r = json.loads(subprocess.run(["node", "-e", code, os.path.join(os.path.dirname(HERE), "assets", "sector_engine.js")], check=True, capture_output=True, text=True).stdout)
    assert (r["back"]["n"], r["back"]["closed"], r["back"]["days"][0]) == (1, 1, 11) and r["swap"] == r["back"]
    assert r["open"]["n"] == 0 and r["open"]["s"] == -1 and r["before"]["state"] == "none"
    assert (r["step"]["n"], r["step"]["closed"]) == (1, 0) and r["stepEarly"]["state"] == "diverging" and r["caught"]["state"] == "caught"


def test_results_dates_become_sessions(tmp_path, monkeypatch):
    """A weekend meeting counts as the next session, a moved meeting only on its new date, and one still to come not at all."""
    f = tmp_path / "seed.csv"; f.write_text("symbol,meeting_date,announced_at\nAAA,2026-01-10,2026-01-01\nOLD,2026-01-13,2026-01-02\nZZZ,2026-01-13,2026-01-02\n"); monkeypatch.setattr(rotation, "RESULTS", str(f))
    ts = pd.Timestamp; cal = pd.DataFrame(dict(symbol=["BBB", "BBB", "AAA"], meeting_date=[ts("2026-01-14"), ts("2026-01-16"), ts("2026-04-20")], announced_at=[ts("2026-01-05"), ts("2026-01-09"), ts("2026-01-11")]))
    d = pd.bdate_range("2026-01-01", "2026-01-30"); r = rotation.results_sessions(d, ["AAA", "BBB", "NEW"], cal, {"OLD": "NEW"})
    assert {s: [str(d[i].date()) for i in v] for s, v in r.items()} == {"AAA": ["2026-01-12"], "BBB": ["2026-01-16"], "NEW": ["2026-01-13"]}
