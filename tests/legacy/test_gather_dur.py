import tempfile, os
from bot import gather_dur as G
from bot.modules import gather
from aowbot.domain import marches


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


def test_short_load():
    assert gather.short_load(100, 200) and not gather.short_load(300, 200)
    assert not gather.short_load(None, 200) and not gather.short_load(100, None)


def test_record_and_predict_roundtrip(tmp_path):
    from bot.memory import Memory
    m = Memory(str(tmp_path / "m.db"))
    for k in range(3):
        G.record(m, 1, [row(1100 + 3600 + k * 60, dep=1000 + k)], now=1e9)
    p = G.predict(m, 1, "alloy", 7, 2, now=1e9 + 10)
    assert p and p[1] == 3 and p[2] == "tab"
