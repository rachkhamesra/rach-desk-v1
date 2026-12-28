import numpy as np
import pandas as pd

import metrics
import webpage


def test_a_listing_is_the_day_an_episode_reaches_two_signal_days():
    f = [1, 0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1]
    assert metrics.list_entries(f) == [2, 12]                       # a pause of up to two sessions keeps the episode; the lone signal on day 7 never lists
    for i in range(1, len(f) + 1):                                  # the same rule the live table uses
        assert metrics.appeared_today(f[:i], min_days=2) == (i - 1 in metrics.list_entries(f))


def test_record_is_measured_against_the_average_stock_and_skips_recent_listings():
    n = 100; C = pd.DataFrame({"A": 100 * 1.01 ** np.arange(n), "B": np.full(n, 50.0)})
    flags = pd.DataFrame(False, index=C.index, columns=C.columns); flags.loc[[10, 11, 97, 98], "A"] = True
    total, each = metrics.signal_record(flags, C, ["A", "B", "GONE"])
    want = ((1.01 ** 20 - 1) * 100) / 2                              # A's move less the mean of A and B
    assert total[20]["n"] == 1 and abs(total[20]["avg"] - want) < 1e-9 and total[20]["beat"] == 100
    assert each["A"][0] == 1 and "B" not in each


def test_record_cells_hide_small_samples():
    big = dict(n=40, avg=-1.2, median=-2.0, beat=44.0)
    html = webpage.cash_record_html({"cash_record": {"confirmed": {5: big, 20: big | {"n": 5}, 63: None}}})
    assert "44% beat the average" in html and html.count("Too few yet") == 2
    assert webpage.cash_record_html({}) == ""
