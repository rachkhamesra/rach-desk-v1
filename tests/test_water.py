import datetime as dt
import numpy as np, pandas as pd, pytest
import water, webpage

NAMES = [("BHAKRA", "Himachal "), ("SRISAILAM", "Andhra "), ("KOYNA", "Maharashtra"), ("HIRAKUD", "Odisha")]


def store(tmp_path, monkeypatch):
    days = pd.date_range("2023-01-01", "2026-12-20", freq="7D")
    df = pd.DataFrame([dict(date=f"{d:%Y-%m-%d}", name=n, state=s.strip(), full=1000.0, now=400.0 if d.year < 2026 else 200.0) for d in days for n, s in NAMES])
    p = tmp_path / "seed.csv"; df.to_csv(p, index=False); monkeypatch.setattr(water, "SEED", str(p)); return df


def test_the_first_build_with_an_empty_cache_adds_todays_report_to_the_history(tmp_path, monkeypatch):
    store(tmp_path, monkeypatch); asked = []
    def fetch(d): asked.append(d); return [(n, s.strip(), 1000.0, 250.0) for n, s in NAMES] if d == dt.date(2026, 12, 27) else None
    df = water.refresh_reservoirs(str(tmp_path), "2026-12-29", fetch=fetch, log=lambda *_: None)
    B = water.reservoir_block(df); g = B["groups"][0]
    assert B["asof"] == "27 Dec 2026" and (g["now"], g["last"], g["avg"]) == (25.0, 40.0, 40.0) and len(asked) == 9          # the 20th is already held
    n = len(asked); water.refresh_reservoirs(str(tmp_path), "2026-12-29", fetch=fetch, log=lambda *_: None); assert dt.date(2026, 12, 27) not in asked[n:]


def test_a_zero_after_a_full_reading_is_a_gap_and_a_long_gap_is_not_filled():
    d = [dict(date=x, name="A", state="Odisha", full=100.0, now=v) for x, v in (("2026-01-01", 80.0), ("2026-01-08", 0.0), ("2026-03-01", np.nan))] + [dict(date="2026-03-01", name="B", state="Odisha", full=100.0, now=50.0)]
    now, _ = water.storage(pd.DataFrame(d)); assert now["A"].iloc[1] == 80 and np.isnan(now["A"].iloc[2])


def test_a_file_that_is_not_the_report_is_refused():
    with pytest.raises(ValueError): water.parse_report(b"<html>404</html>", dt.date(2026, 12, 27))


AREA = "2026 12 16 54.372 45.628 23.622 9.0549 2.311 0.48902\n2026 12 23 52.663 47.337 24.782 9.5344 2.3113 0.46786\nbad line\n2026 12 30 10 10 1 1 1 1"
NOTE = "# Drought (CDI) forecast outlook initialized 2026-12-23\n\nForecast drought (D0–D4) is expected to cover about 47% of India at 7 days, 45% at 15 days and 37% at 30 days.\n\n- North: 27% / 29% / 25%\n- West: 87% / 84% / 70%\n"


def test_drought_files_are_read_and_a_reworded_note_gives_nothing():
    a = water.parse_area(AREA); assert len(a) == 2 and tuple(a.iloc[-1]) == (47.337, 9.5344)
    f = water.parse_forecast(NOTE); assert f["india"] == [47, 45, 37] and f["regions"][1] == ("West", [87.0, 84.0, 70.0]) and water.parse_forecast("something else") is None
    assert water.parse_regions("- West: Extensive drought. About 84% of the area is in drought (D0–D4).") == {"West": 84.0}


def test_the_forecast_is_scored_against_assuming_no_change():
    idx = pd.date_range("2025-01-01", periods=60, freq="7D"); area = pd.DataFrame({"d0": np.arange(60.0), "d2": 0.0}, index=idx)
    F = [dict(start=f"{d:%Y-%m-%d}", india=[0, 0, float(i + 4)]) for i, d in enumerate(idx[:20])]; r = water.score(F, area)
    assert r["n"] == 20 and r["miss"] < 1 and r["naive"] >= 4 and water.score(F[:5], area) is None


def test_el_nino_words():
    assert water.el_nino({"2026-10": 2.73})["word"] == "Very strong El Niño" and water.el_nino({"2026-10": -0.7})["word"] == "Weak La Niña" and water.el_nino({"2026-10": 0.2})["word"] == "Neutral" and water.el_nino({}) is None


def test_the_view_says_when_the_forecast_has_not_beaten_no_change():
    y = [50.0] * 365; g = dict(name="All 31 reservoirs", n=31, years=[y, y, y], now=50, last=70, avg=60)
    W = dict(reservoirs=dict(asof="27 Dec 2026", labels=["2026", "2025", "avg"], groups=[g, dict(g, name="South")], rows=[dict(name="X", state="Y", region="South", now=7, last=None, avg=60)]), nino=None,
             drought=dict(asof="23 Dec 2026", labels=["2026", "2025", "avg"], years=[y, y, y], now=47, last=30, avg=30, severe=9.5, week=1.7, forecast=dict(india=[47, 45, 37], start="23 Dec", regions=[dict(name="West", now=84, f=[87, 84, 70])]), record=dict(n=27, bias=-.7, miss=5.9, naive=5.0)))
    h = webpage.water_view(W); assert "no better than that" in h and "20 points below" in h and "84%" in h and "No reservoir" in webpage.water_view(None)
    W["drought"]["record"]["naive"] = 8.0; assert "been better than that" in webpage.water_view(W)


def test_last_years_level_repeated_as_todays_is_not_taken_as_a_reading(monkeypatch):
    import xlrd
    head = ["Reservoir", "State", "Full Reservoir Level", "", "Present Reservoir Level", "", "Reservoir Level On The Same Day Last Year", "Energy Content At FRL", "Energy Content At Present Level"]
    rows = [["Report For- 27-Dec-2026"] + [""] * 8, head] + [[f"D{i}", "Odisha", 100.0, "", 50.0 + i, "", 50.0 + (i if i < 3 else -1), 200.0, 90.0] for i in range(30)]
    sheet = type("S", (), dict(nrows=len(rows), row_values=lambda self, i: rows[i]))(); monkeypatch.setattr(xlrd, "open_workbook", lambda **k: type("B", (), dict(sheet_by_index=lambda self, i: sheet))())
    got = water.parse_report(b"", dt.date(2026, 12, 27)); assert len(got) == 27 and got[0][0] == "D3"
    with pytest.raises(ValueError): water.parse_report(b"", dt.date(2026, 12, 28))


def test_a_lone_spike_is_dropped_but_a_monsoon_rise_is_kept():
    f = lambda vals: water.storage(pd.DataFrame([dict(date=f"{d:%Y-%m-%d}", name="A", state="Odisha", full=100.0, now=float(v)) for d, v in zip(pd.date_range("2026-06-07", periods=len(vals), freq="7D"), vals)]))[0]["A"].tolist()
    assert f([20, 21, 90, 22, 23, 24]) == [20, 21, 21, 22, 23, 24] and f([10, 15, 45, 75, 95, 96]) == [10, 15, 45, 75, 95, 96] and f([20, 21, 22, 90])[-1] == 22
