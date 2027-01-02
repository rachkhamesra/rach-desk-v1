# Adding a month to the Monthly tab

`data.json` holds what each company filed. The daily build cannot reach the filings, so a person (or the nightly task) adds them here.

1. Find the filing: StockScans `getAnnouncements` for the company, first days of the month (Angel One, IEX, JSW Steel, GMR Airports, Bajaj Finserv, Fino and Shyam Metalics file later, up to about the 16th).
2. In the company's `metrics`, add the month to `months` as `[value, year-ago value or null, growth % or null]`. Use the units already there. If the filing gives only a growth rate, leave the year-ago value null. A figure that was worked out gets a fourth item `"w"`; one taken from the next month's filing gets `"n"`.
3. Add `[filing date, link]` under that month in `filings`.
4. If management said something that explains the numbers, add one or two sentences to the top of `say` as `[month, exact words, link]`, at most 420 characters. Word for word, never a paraphrase. Skip slogans.
5. Never fill a gap with a guess or a zero: leave the month out.
6. When a quarter is reported, add revenue to the company's `rev`. For Angel One also add orders, average book, revenue and EBITDA to `angel`, then the next quarter's estimate appears once its first month is in.
7. Set `asof`, run `python3 -m pytest -q tests/test_monthly.py`.

Cautions: check each new figure against the previous month column if the filing has one, and the year-ago figure against what the file already holds. Shyam's metallics and flat steel, and JSW's quarter-end months, are sums described in those companies' `notes`.
