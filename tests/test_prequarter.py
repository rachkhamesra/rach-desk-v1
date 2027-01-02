import copy, json

import pytest

import prequarter


@pytest.fixture(scope="module")
def raw():
    with open(prequarter.PATH, encoding="utf-8") as f: return json.load(f)


def co(d, s): return next(c for c in d["companies"] if c["sym"] == s)


def test_the_data_file_is_sound(raw):
    assert prequarter.problems(raw) == [] and len(raw["companies"]) == 30 and {c["group"] for c in raw["companies"]} == set(prequarter.GROUPS)


def test_faults_are_caught(raw):
    d = copy.deepcopy(raw); k = co(d, "KOTAKBANK")
    k["metrics"][0]["q"]["Q2FY27"][2] += 3; k["metrics"][1]["q"]["Q3FY27"] = [1, None, None]; k["say"].append(["Q2FY27", "x" * 500, "https://example.com/other.pdf"]); co(d, "MARICO")["lines"][0][1]["Q2FY27"] = ["fast", 9]
    bad = " ".join(prequarter.problems(d))
    for w in ("growth does not match", "no filing behind it", "quote over", "not linked", "bad words or step"): assert w in bad


def test_growth_without_the_swap_window_is_lower_than_the_headline(raw):
    n = 0
    for c in raw["companies"]:
        for q, a in c["adj"].items():
            for k, (g, how) in a.items():
                n += 1; assert g < next(m for m in c["metrics"] if m["k"] == k)["q"][q][2] and how in ("", "w")
    assert n == 11


def test_a_year_ago_figure_matches_what_was_filed_a_year_before(raw):
    n = 0
    for c in raw["companies"]:
        for m in c["metrics"]:
            a, b = m["q"].get("Q3FY26"), m["q"].get("Q3FY27")
            if a and b and b[1] is not None: n += 1; assert b[1] == pytest.approx(a[0], rel=.005), (c["sym"], m["k"])
    assert n >= 12


def test_quarters_sort_by_time():
    assert sorted(["Q1FY27", "Q3FY26", "Q3FY27", "Q4FY26"], key=prequarter.order) == ["Q3FY26", "Q4FY26", "Q1FY27", "Q3FY27"]


def test_the_view_holds_its_data_and_survives_having_none():
    M = {"prequarter": prequarter.load()}
    assert 'data-sub="mu-pre"' in prequarter.view(M) and "prequarter-data" in prequarter.data_script(M) and "No pre-quarter updates" in prequarter.view({}) and prequarter.data_script({}) == ""
