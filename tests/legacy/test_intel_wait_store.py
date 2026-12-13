from bot.modules import notify as N


def test_store_rows_pointless_when_all_long():
    now = 1000.0
    ms = [{"state": "gathering", "return_at": now + 4000}, {"state": "marching", "arrive_at": now + 60},
          {"state": "gathering", "gather_done": now + 9000}]
    rows = N.rows_from_store(ms, now)
    assert N.wait_pointless(rows, 600)


def test_store_rows_wait_when_one_returns_soon():
    now = 1000.0
    rows = N.rows_from_store([{"state": "gathering", "return_at": now + 300}], now)
    assert not N.wait_pointless(rows, 600)


def test_unreadable_and_unknown_rows():
    assert N.rows_unreadable([{"state": "unknown", "remaining": None}])
    assert N.rows_unreadable([])
    assert not N.rows_unreadable([{"state": "gathering", "remaining": 50}])
    assert N.rows_from_store([{"state": "weird"}], 0) == []
