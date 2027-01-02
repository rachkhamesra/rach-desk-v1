# Adding a month to the Monthly tab

`data.json` holds what each company filed. The daily build cannot reach the filings, so a person (or the nightly task) adds them here.

1. Find the filing: StockScans `getAnnouncements` for the company, first days of the month (Angel One, IEX, JSW Steel, GMR Airports, Bajaj Finserv, Fino and Shyam Metalics file later, up to about the 16th).
2. In the company's `metrics`, add the month to `months` as `[value, year-ago value or null, growth % or null]`. Use the units already there. If the filing gives only a growth rate, leave the year-ago value null. A figure that was worked out gets a fourth item `"w"`; one taken from the next month's filing gets `"n"`.
3. Add `[filing date, link]` under that month in `filings`.
4. If management said something that explains the numbers, add one or two sentences to the top of `say` as `[month, exact words, link]`, at most 420 characters. Word for word, never a paraphrase. Skip slogans.
5. Never fill a gap with a guess or a zero: leave the month out.
6. Revenue is estimated only for Angel One and IEX, which earn a fee on each order or unit; do not add `rev` to any other company. When a quarter is reported, add IEX's revenue to its `rev`. For Angel One add orders, average book, revenue and EBITDA to `angel`, then the next quarter's estimate appears once its first month is in.
7. Set `asof`, run `python3 -m pytest -q tests/test_monthly.py`.

Cautions: check each new figure against the previous month column if the filing has one, and the year-ago figure against what the file already holds. Shyam's metallics and flat steel, and JSW's quarter-end months, are sums described in those companies' `notes`.

# Adding a quarter to the PRE-QUARTER view

`prequarter.json` holds what banks, lenders, jewellers, retailers and staples companies file in about the first ten days of January, April, July and October. Filings are usually titled "Provisional business figures", "Business update", "Quarterly update", "Company update" or only "Intimation under SEBI (LODR) Regulations".

1. Figures go in the company's `metrics` under `q` as `[value, year-ago value or null, growth % or null]`, in ₹ crore (HDFC Bank files in ₹ billion, Jubilant in ₹ million). Flags: `"w"` worked out, `"n"` from a later filing, `"o"` the company said "more than". Metrics marked `growth` hold a growth rate as the value.
2. Growth given in words stays in words: `lines` holds `[exact words, step]`. Steps: -1 falling, 0 flat, 1 low single digits, 2 mid single, 3 high single or near ten, 4 double digits, 5 teens, 6 twenties or more, null when the words give no rate.
3. `adj` holds loan (`adv`) and deposit (`dep`) growth without one-off money, when the bank gives it (`""`) or the amounts to work it out (`"w"`).
4. Add the filing to `filings` and one or two exact sentences to the top of `say`.
5. Check the filing's year-ago column against what the file already holds, then run `python3 -m pytest -q tests/test_prequarter.py`.
