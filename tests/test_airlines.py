import io, json
import openpyxl
import airlines, webpage


def book(rows):
    b = openpyxl.Workbook(); s = b.active
    for r in rows: s.append(r)
    f = io.BytesIO(); b.save(f); return f.getvalue()


def test_a_year_file_reads_the_scheduled_table_only_and_skips_blank_months():
    row = lambda m, pax: [m, 1, 1, 1, pax, 1, 1, 84.54]
    got = airlines.parse_year(book([[2026], ["MONTH"], row("JAN", 100), row("JUNE", 200), row("NOV*", 300), ["DEC"], row("TOTAL", 600), row("JAN", 5)]))
    assert got == {1: (100, 84.5), 6: (200, 84.5), 11: (300, 84.5)}


def test_links_and_year_pages_are_found():
    assert airlines.year_pages('<a data-url=\\"monthlyStatistics/259/9644/html\\">Air Transport Statistics for 2026') == {2026: "9644"}
    t = json.dumps(dict(contentText='<tr><td>1</td><td><font>Total Domestic</font></td><td><a data-url="jsp/dgca/a/b 26.pdf">x</a></td><td><a data-url="jsp/dgca/a/b 26.xlsx">x</a></td></tr>'))
    assert airlines.file_links(t) == {"total domestic": "a/b 26.xlsx"}


def series(n26):
    s = {f"2025-{m:02d}": [100, 80.0] for m in range(1, 13)}; s.update({f"2026-{m:02d}": [110, 82.0] for m in range(1, n26 + 1)}); return s


def test_growth_compares_the_same_months_and_the_fiscal_year_starts_in_april():
    A = airlines.build(dict(domestic=series(11), spicejet=series(10)))["series"]
    assert A[0]["months"][-1]["yoy"] == 10.0 and A[0]["fy"] == 10.0 and A[0]["fy_label"] == "Apr–Nov 2026" and A[1]["latest"] == "Oct 2026" and A[0]["months"][0]["yoy"] is None
    h = webpage.air_view(dict(series=A)); assert "SPICEJET" in h and "No airline" in webpage.air_view(None)


def test_a_failed_download_keeps_the_stored_numbers_and_a_good_one_is_asked_for_once_a_day(tmp_path, monkeypatch):
    p = tmp_path / "seed.json"; p.write_text(json.dumps(dict(domestic=series(10)))); monkeypatch.setattr(airlines, "SEED", str(p)); calls = []
    def bad(years, log): raise OSError("down")
    assert len(airlines.refresh(str(tmp_path), "2026-12-29", fetch=bad, log=lambda *_: None)["domestic"]) == 22
    def good(years, log): calls.append(years); return dict(domestic={"2026-11": [120, 85.0]})
    for _ in range(2): d = airlines.refresh(str(tmp_path), "2026-12-29", fetch=good, log=lambda *_: None)
    assert d["domestic"]["2026-11"] == [120, 85.0] and calls == [[2025, 2026]]
