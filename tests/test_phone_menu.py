import re

import webpage


def test_every_row_of_the_phone_menu_is_full():
    for n in range(6, 16):
        spans = [int(re.search(r"--span:(\d+)", webpage.more_span(i, n))[1]) for i in range(5, n)]; row = 0
        for s in spans:
            row = (row + s) % 24 if row + s <= 24 else -999
        assert row == 0, (n, spans)
        assert all(webpage.more_span(i, n) == "" for i in range(5))
