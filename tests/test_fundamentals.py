import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fundamentals as F


def test_quarters_count_back_across_fiscal_years():
    assert F._quarters_ending("Q2 FY27") == ["Q3 FY25", "Q4 FY25", "Q1 FY26", "Q2 FY26", "Q3 FY26", "Q4 FY26", "Q1 FY27", "Q2 FY27"]
    assert F._quarters_ending("Q1 FY26", 2) == ["Q4 FY25", "Q1 FY26"]


def test_loads_lenders_gaps_and_standalone(tmp_path):
    p = tmp_path / "f.txt"
    p.write_text("# pulled 2026-12-18.\n"
                 "AAA|Q2 FY27|1,2,3,4,5,6,7,8|1,1,1,1,1,1,1,-1|1,1,1,1,1,1,1,1|0.5,0.5,0.5,0.5,0.5,0.5,0.5,0.5\n"
                 "BNK|Q2 FY27|10,20,30,40,50,60,70,80||1,2,3,4,5,6,7,8|1,1,1,1,1,1,1,1|S\n"
                 "GAP|Q1 FY27;Q2 FY27|5,6|1,2|1,1|0.1,0.2\n"
                 "BAD|Q2 FY27|1,2|1,2|1,2|1,2\n")
    d = F.load(str(p))
    assert d["_asof"] == "2026-12-18"
    assert d["AAA"]["e"][-1] == -1 and d["AAA"]["st"] is False and len(d["AAA"]["q"]) == 8
    assert d["BNK"]["e"] is None and d["BNK"]["st"] is True
    assert d["GAP"]["q"] == ["Q1 FY27", "Q2 FY27"]
    assert "BAD" not in d


def test_shipped_file_covers_every_line_with_eight_quarters():
    d = F.load()
    rows = {k: v for k, v in d.items() if k != "_asof"}
    assert len(rows) >= 200
    for sym, v in rows.items():
        n = len(v["q"])
        assert all(len(v[k]) == n for k in ("r", "p", "s")), sym
        assert v["e"] is None or len(v["e"]) == n, sym
