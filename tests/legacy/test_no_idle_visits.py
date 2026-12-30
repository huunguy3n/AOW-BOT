"""26/12 (chu du an): khong co viec thi khong ghe; tat game cho toi luot ke. Mo lien minh duoc di ngay chien tranh."""
import time
import types

from bot import runner, scheduler
from bot import war_recall as R
from bot.memory import Memory

NOW = 1_797_000_000.0
CFG = {"schedule": {"mode": "smart", "gather_retry_min": 0, "max_gap_min": 360}, "warday": {"enabled": False}}


def mem_with(tmp_path, runs, facts=None):
    m = Memory(str(tmp_path / "m.db"))
    for visit, (ago, steps) in enumerate(runs, 1):       # moi nhat truoc
        m._exec("INSERT INTO visits(id, inst, started, ended) VALUES (?,1,?,?)", (visit, NOW - ago, NOW - ago))
        for step, ret in steps.items():
            m._exec("INSERT INTO runs(visit, inst, step, started, ret) VALUES (?,1,?,?,?)", (visit, step, NOW - ago, str(ret)))
    for k, v in (facts or {}).items():
        m.set_fact(1, k, v)
    return m


def test_empty_visits_double_the_gap(tmp_path):
    empty = {"gather": 0, "reddots": 3, "observe": 1}
    m = mem_with(tmp_path, [(60, empty), (900, empty), (2000, {"gather": 2})])
    assert scheduler.visit_gap_s(m, 1, scheduler.sched_cfg(CFG)) == 2400
    (tmp_path / "b").mkdir()
    m = mem_with(tmp_path / "b", [(60, {"gather": 1}), (900, empty)])
    assert scheduler.visit_gap_s(m, 1, scheduler.sched_cfg(CFG)) == 600


def test_urgent_shield_is_not_delayed_by_empty_visits(tmp_path, monkeypatch):
    m = mem_with(tmp_path, [(700 * k, {"gather": 0}) for k in range(1, 6)])
    monkeypatch.setattr(scheduler, "plan_shield", lambda *a: scheduler.Plan(True, NOW - 5, "khien"))
    assert scheduler.decide_one(m, 1, ["shield"], {"shield": True}, CFG, NOW).at <= NOW
    monkeypatch.setattr(scheduler, "plan_gather", lambda *a: scheduler.Plan(True, NOW - 5, "1 doi ranh"))
    assert scheduler.decide_one(m, 1, ["gather"], {"gather": True}, CFG, NOW).at > NOW


def test_gather_idle_legion_backs_off_and_respects_reserve(tmp_path):
    m = mem_with(tmp_path, [(900, {"gather": 0}), (2000, {"gather": 0})],
                 {"march_total": 2, "march_used": 1, "observed_at": NOW - 900, "world_open": True})
    sc = scheduler.sched_cfg(CFG)
    p = scheduler.plan_gather(m, 1, sc, NOW, CFG)
    assert not p.ready and p.at > NOW
    m.set_fact(1, "rebels_reserve", 1)
    assert "doi ranh" not in scheduler.plan_gather(m, 1, sc, NOW, CFG).why


def test_unknown_queues_do_not_wake_the_machine(tmp_path):
    m = mem_with(tmp_path, [(20000, {"research": 0})], {"hq_level": 12})
    p = scheduler.plan_research(m, 1, scheduler.sched_cfg(CFG), NOW)
    assert p.at is None and not p.confident               # chi chay kem


# ---------- 29/12 (chu du an): tai khoan chinh di truoc ----------
def test_main_account_goes_first_except_uncovered_farm():
    V = scheduler.Visit
    due = [V(7, 10), V(5, 20), V(1, 30)]
    assert scheduler.pick_due(due, {}, set(), str, [1]).idx == 1
    assert scheduler.pick_due(due, {}, {7}, str, [1]).idx == 1
    assert scheduler.pick_due(due, {}, set(), str, [1], {5}).idx == 5
    assert scheduler.pick_due(due[:2], {}, set(), str, [1]).idx == 7


def _returned(tmp_path, back_ago):
    m = mem_with(tmp_path, [(3000 + 900 * k, {"gather": 0}) for k in range(4)],
                 {"march_total": 5, "march_used": 5, "observed_at": NOW - 2900, "world_open": True})
    m._exec("INSERT INTO timers(inst, key, due_at, src, conf, updated) VALUES (1,'march:0',?,'ocr',0.7,?)", (NOW - back_ago, NOW - 2900))
    return m


def test_main_account_sends_returned_legion_at_once(tmp_path):
    m, main, on = _returned(tmp_path, 100), {**CFG, "main_accounts": [1]}, {"gather": True}
    v = scheduler.decide_one(m, 1, ["gather"], on, main, NOW)
    assert v.at <= NOW and "gather" in v.steps and "doi ve" in v.why
    assert scheduler.decide_one(m, 1, ["gather"], on, CFG, NOW).at > NOW            # farm: van gian


def test_main_account_does_not_loop_on_old_return(tmp_path):
    m = _returned(tmp_path, 3100)                   # doi ve TRUOC lan ghe gan nhat ma lan do gui 0 doi -> van gian
    assert scheduler.decide_one(m, 1, ["gather"], {"gather": True}, {**CFG, "main_accounts": [1]}, NOW).at > NOW


def test_intel_refresh_is_a_schedule(tmp_path):
    m = mem_with(tmp_path, [(3000, {"intel": 2})], {"intel_empty_until": NOW + 500})
    assert scheduler.plan_intel(m, 1, NOW).at == NOW + 500
    assert scheduler.plan_intel(m, 1, NOW + 600).ready
    m.set_fact(1, "intel_empty_until", NOW - 5000)
    assert scheduler.plan_intel(m, 1, NOW) is None        # da ghe sau moc


def test_close_games_only_when_nobody_needs_the_machine():
    r = runner.Runner.__new__(runner.Runner)
    shut = []
    dev = lambda n: types.SimpleNamespace(force_stop=lambda pkg: shut.append((n, pkg)))   # noqa: E731
    r.store = types.SimpleNamespace(cfg_for=lambda b, i=None: {"schedule": {"idle_close_min": 3}})
    r.base_cfg, r.queue, r._busy, r._left_open = {}, [], {}, {0: (dev(0), "g"), 1: (dev(1), "g")}
    v = lambda i, at: scheduler.Visit(i, at)              # noqa: E731
    r._close_idle_games([v(3, NOW + 60), v(4, NOW + 100)], NOW)
    assert shut == []
    r._close_idle_games([v(3, NOW + 60), v(4, NOW + 900)], NOW)
    assert shut == [(1, "g")]
    r._close_idle_games([v(3, NOW + 900)], NOW)
    r._close_idle_games([v(3, NOW + 900)], NOW)
    assert shut == [(1, "g"), (0, "g")]                   # moi luot ghe chi tat 1 lan


def test_ally_mine_march_is_not_recalled():
    st = {"dispatches": [{"type": "ally", "level": None, "travel": 300, "t": NOW - 4000, "tab": "2"}], "marches": []}
    rows = [{"state": "gathering", "remaining": 9000}]
    assert R.ally_rows(rows, st, NOW) == {0}
    st["dispatches"][0]["type"] = "metal"
    assert R.ally_rows(rows, st, NOW) == set()
    assert not R.late_marches([{"type": "ally", "state": "gathering", "return_at": NOW + 9000}], NOW, NOW + 60)


def test_ally_mine_goes_out_on_war_day(monkeypatch):
    from bot.modules import alliance, gather
    sent, ctx = [], types.SimpleNamespace(cfg={"gather": {}}, march_full=lambda: False, march_free=lambda: 1,
                                          tap_tpl=lambda *a, **k: True, wait_for=lambda *a, **k: True,
                                          find=lambda *a, **k: None, shot=lambda: None, ensure_city=lambda: None,
                                          march_sent=lambda: None)
    monkeypatch.setattr(alliance, "mine_hq_ok", lambda c: True)
    monkeypatch.setattr(gather, "war_blocked", lambda c: True)
    monkeypatch.setattr(gather, "pick_legion", lambda c, g: 2)
    monkeypatch.setattr(gather, "read_travel", lambda i, g: 300)
    monkeypatch.setattr(gather, "record_dispatch", lambda c, d: sent.append(d))
    assert alliance.ally_mine(ctx) == 1 and sent[0]["type"] == "ally" and sent[0]["t"] <= time.time()


def test_shield_clock_votes_two_equal_reads(monkeypatch):
    """26/12: dong ho khien #11 doc rong -> bot cu ghe lai bat khien. 2 cach doc phai trung nhau."""
    import numpy as np

    from bot.modules import observe
    img = np.zeros((960, 540, 3), np.uint8)
    reads = iter(["11:47:49", "", "11:47:49"])
    monkeypatch.setattr(observe.ocr, "text", lambda *a, **k: next(reads))
    assert observe.read_shield_left(img) == 11 * 3600 + 47 * 60 + 49
    reads = iter(["11:47:49", "11:41:49", "", "", ""])
    assert observe.read_shield_left(img) is None


def test_use_button_is_not_result_close_button():
    """26/12: nut "Dung" (khop 0,87) khong duoc coi la nut "Dong" cua man ket qua tran."""
    import numpy as np

    from bot.vision import Vision
    v = Vision("templates")
    v.best = lambda img, name, roi=None: (469, 423, 0.87)
    v._eyes = lambda *a: None
    img = np.zeros((960, 540, 3), np.uint8)
    assert v.find(img, "campaign/btn_done") is None
    assert v.find(img, "common/btn_back") is not None
