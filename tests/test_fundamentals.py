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


def test_lenders_get_total_income_and_roe(tmp_path):
    q = tmp_path / "q.txt"; l = tmp_path / "l.txt"
    q.write_text("BNK|Q1 FY27;Q2 FY27|100,200||10,20|1,2\nCO|Q1 FY27;Q2 FY27|5,6|1,2|1,1|0.1,0.2\n")
    l.write_text("# x\nBNK|10,20|,12.5\nCO|1,1|9,9\n")
    d = F.load(str(q), str(l))
    assert d["BNK"]["lend"] is True and d["BNK"]["r"] == [110, 220] and d["BNK"]["roe"] == [None, 12.5]
    assert "lend" not in d["CO"] and d["CO"]["r"] == [5, 6]          # a company that reports EBITDA is left alone


def test_shipped_lender_file_matches_the_no_ebitda_stocks():
    d = F.load()
    no_e = {k for k, v in d.items() if k != "_asof" and v["e"] is None}
    assert {k for k, v in d.items() if k != "_asof" and v.get("lend")} == no_e


def test_shipped_files_list_each_stock_once():
    for p in (F.PATH, F.LENDERS):
        syms = [l.split("|")[0] for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")]
        assert len(syms) == len(set(syms)), p
