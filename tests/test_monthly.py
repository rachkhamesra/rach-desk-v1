import copy, json

import pytest

import monthly


@pytest.fixture(scope="module")
def raw():
    with open(monthly.PATH, encoding="utf-8") as f: return json.load(f)


def test_the_data_file_is_sound(raw):
    assert monthly.problems(raw) == [] and len(raw["companies"]) == 23


def test_a_wrong_growth_a_missing_filing_and_a_long_quote_are_caught(raw):
    d = copy.deepcopy(raw); c = next(x for x in d["companies"] if x["sym"] == "TVSMOTOR")
    c["metrics"][0]["months"]["2026-12"][2] += 5; c["metrics"][1]["months"]["2027-01"] = [1, None, None]; c["say"].append(["2026-12", "x" * 500, c["filings"]["2026-12"][0][1]])
    bad = " ".join(monthly.problems(d)); assert "growth does not match" in bad and "no filing behind it" in bad and "quote over" in bad


def test_quarters_follow_the_indian_year():
    assert monthly.quarter("2026-12") == "Q3FY27" and monthly.quarter("2026-03") == "Q4FY26" and monthly.quarter("2026-04") == "Q1FY27"
    assert monthly.quarter_months("Q3FY27") == ["2026-10", "2026-11", "2026-12"] and monthly.quarter_months("Q4FY26") == ["2026-01", "2026-02", "2026-03"]
    assert monthly.shift("Q1FY27", -1) == "Q4FY26" and monthly.shift("Q4FY26", 1) == "Q1FY27"


def test_angel_months_add_up_to_its_reported_quarters(raw):
    s = {m["k"]: m["months"] for m in next(c for c in raw["companies"] if c["sym"] == "ANGELONE")["metrics"]}; A = raw["angel"]; n = 0
    for q, o in zip(A["quarters"], A["orders"]):
        t = monthly.quarter_total(s["orders"], q)
        if t: n += 1; assert t == pytest.approx(o, abs=.05)
    assert n >= 7


def test_a_missing_month_is_assumed_to_grow_like_the_filed_ones_and_is_named():
    s = {"2025-12": [100, None, None], "2026-10": [110, 100, 10.0], "2026-11": [110, 100, 10.0]}
    total, assumed = monthly.projected(s, "Q3FY27"); assert total == pytest.approx(330) and assumed == ["2026-12"]


def test_a_company_whose_volumes_do_not_explain_revenue_gets_no_estimate():
    d = {c["sym"]: c for c in monthly.load()["companies"]}
    assert d["TVSMOTOR"]["est"]["ok"] and d["TVSMOTOR"]["est"]["est"] > 0
    for k in ("M&M", "NMDC", "COALINDIA"): assert not d[k]["est"]["ok"] and "est" not in d[k]["est"] and d[k]["est"]["why"]
    assert "est" not in d["TMPV"]                                # most of its revenue is Jaguar Land Rover


def test_angels_past_estimates_use_only_earlier_quarters(raw):
    c = next(x for x in raw["companies"] if x["sym"] == "ANGELONE"); a = monthly.angel_estimate(c, raw["angel"], "Q3FY27")
    later = copy.deepcopy(raw["angel"]); later["rev"][-1] *= 3; later["ebitda"][-1] *= 2; b = monthly.angel_estimate(c, later, "Q3FY27")
    assert [t["rev"] for t in a["tests"]] == [t["rev"] for t in b["tests"]] and [t["margin"] for t in a["tests"]] == [t["margin"] for t in b["tests"]]
    assert a["est"]["mlo"] < a["est"]["margin"] < a["est"]["mhi"]


def test_the_tab_holds_its_data_and_survives_having_none():
    M = {"monthly": monthly.load()}; import webpage
    assert "Monthly updates" in monthly.tab(M, webpage._subtabs) and "</script>" in monthly.data_script(M) and "No monthly updates" in monthly.tab({}, webpage._subtabs) and monthly.data_script({}) == ""
