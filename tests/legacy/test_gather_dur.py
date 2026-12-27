from aowbot.domain import marches
from bot import gather_dur as G


def row(done, dep=1000, tr=100, tab=2):
    return {"state": "gathering", "gather_done": done, "depart_at": dep, "travel": tr, "type": "alloy", "level": 7, "tab": tab, "link": "sure"}


def test_sample_secs():
    assert G.sample_secs(row(1100 + 3600)) == 3600
    assert G.sample_secs(row(1100 + 5)) is None
    assert G.sample_secs({**row(5000), "state": "marching"}) is None
    assert G.sample_secs({**row(5000), "link": "guess"}) is None             # khong chac la lan gui nao -> khong hoc


def test_pick_prefers_tab_then_level_then_type():
    rows = [("alloy", 7, "2", 3000), ("alloy", 7, "2", 3200), ("alloy", 7, "3", 5000), ("alloy", 7, "3", 5200),
            ("alloy", 6, "2", 100000)]
    assert G.pick_secs(rows, "alloy", 7, 2)[0] == 3100 and G.pick_secs(rows, "alloy", 7, 2)[2] == "tab"
    assert G.pick_secs(rows, "alloy", 7, 4)[2] == "cap"
    assert G.pick_secs(rows, "alloy", 8, 4)[2] == "loai"
    assert G.pick_secs(rows, "metal", 7, 2) is None
    assert G.pick_secs([("alloy", 7, "2", 3000)], "alloy", 7, 2) is None     # 1 mau < MIN_SAMPLES


def test_tab_key():
    assert [G.tab_key(x) for x in (None, "keep", "recommended", 3)] == ["cur", "cur", "rec", "3"]


def test_marching_with_prediction_schedules_return_not_arrive():
    ts = marches.timers_from_rows([{"state": "marching", "arrive_at": 1000.0, "travel": 100.0, "pred_done": 4600.0}])
    assert [(t.kind, t.due_at) for t in ts] == [("march", 4700.0)]
    ts = marches.timers_from_rows([{"state": "marching", "arrive_at": 1000.0, "travel": 100.0}])
    assert ts[0].kind == "arrive"


def test_record_and_predict_roundtrip(tmp_path):
    from bot.memory import Memory
    m = Memory(str(tmp_path / "m.db"))
    for k in range(3):
        G.record(m, 1, [row(1100 + 3600 + k * 60, dep=1000 + k)], now=1e9)
    p = G.predict(m, 1, "alloy", 7, 2, now=1e9 + 10)
    assert p and p[1] == 3 and p[2] == "tab"


# --- 26/12: gio ve = gui + 2 x di + tru luong / toc do ---
CAPS = {"metal": [40000, 80000, 160000, 320000], "food": [40000, 80000, 160000, 320000]}


def mem_with(tmp_path, coefs, tab=1):
    from bot.memory import Memory
    m = Memory(str(tmp_path / "m.db"))
    for k, c in enumerate(coefs):
        secs = 160000 / 45.12 / c
        G.record(m, 1, [{"state": "gathering", "gather_done": 1100 + k + secs, "depart_at": 1000 + k, "travel": 100,
                         "type": "metal", "level": 3, "tab": tab, "link": "sure", "heroes": "a+b+c"}], now=1e9)
    return m


def test_rate_carries_over_to_other_level_and_food(tmp_path):
    m = mem_with(tmp_path, [1.063, 1.063])
    secs, basis, conf = G.rate_predict(m, 1, "food", 4, 1, CAPS, now=1e9 + 5)
    assert abs(secs - 320000 / 45.12 / 1.063) < 5 and basis == "tab" and conf >= marches.CONFIDENT
    assert G.rate_predict(m, 1, "food", 4, 9, CAPS, heroes="a+b+c", now=1e9 + 5)[1] == "tuong"


def test_single_odd_sample_does_not_move_rate_but_repeated_one_does():
    from aowbot.domain.gathertime import settled
    assert settled([1.0, 1.0, 0.8]) == 1.0
    assert settled([1.0, 1.0, 0.969, 0.969]) == 0.969
    assert settled([1.0]) is None


def test_unknown_account_uses_base_rate_with_low_confidence(tmp_path):
    secs, basis, conf = G.rate_predict(mem_with(tmp_path, []), 1, "metal", 3, 1, CAPS, now=1e9)
    assert round(secs) == 3546 and basis == "goc" and conf < marches.CONFIDENT


def test_link_uses_known_rate_when_several_legions_are_out(tmp_path):
    """#1: 2 doi cung o ngoai, doi gui truoc xong SAU (mo cap cao hon) - gan theo thu tu se nham."""
    m, now = mem_with(tmp_path, [1.0, 1.0]), 20000.0
    big = {"t": now - 3000, "travel": 100, "type": "metal", "level": 4, "tab": 1}
    small = {"t": now - 2000, "travel": 100, "type": "metal", "level": 3, "tab": 2}
    rows = [{"state": "gathering", "gather_done": small["t"] + 100 + 3546}, {"state": "gathering", "gather_done": big["t"] + 100 + 7092}]
    got = marches.link_dispatches(rows, [big, small], [], now, G.fitter(m, 1, CAPS, 1e9 + 5))
    assert got == [(small, True), (big, True)]


def test_marching_row_gets_confident_return_time(tmp_path):
    m = mem_with(tmp_path, [1.0, 1.0])
    r = {"state": "marching", "arrive_at": 5000.0, "travel": 100, "type": "metal", "level": 3, "tab": 1}
    G.record(m, 2, [], now=1e9)
    import time
    m._exec("UPDATE gather_secs SET at=?", (time.time(),))
    G.annotate(m, 1, [r], CAPS)
    t = marches.timers_from_rows([r])[0]
    assert t.kind == "march" and abs(t.due_at - (5000 + 3546 + 100 + 60)) < 3 and t.confidence >= marches.CONFIDENT
