"""16/12 (chu du an: "ghe lien tuc trong khi khong co viec"): 3 ly do ghe vo ich trong lich."""
import pytest

from aowbot.domain import hqplan as dom
from bot import scheduler
from bot.memory import Memory

NOW = 1_800_000_000.0


@pytest.fixture
def mem(tmp_path):
    return Memory(str(tmp_path / "m.db"))


def test_stale_research_timer_ignored(mem):
    mem.set_fact(0, "hq_level", 20)
    mem.set_timer(0, "research", NOW - 86400 * 10)               # moc cu 10 ngay
    mem.log_run(1, 0, "research", NOW - 600, 30, "ok", ret=0)   # da chay sau moc, khong lam duoc gi
    p = scheduler.plan_research(mem, 0, scheduler.sched_cfg({}), NOW)
    assert "nghien cuu xong" not in p.why and not p.ready


def test_fresh_research_timer_kept(mem):
    mem.set_fact(0, "hq_level", 20)
    mem.set_timer(0, "research", NOW - 60)
    mem.log_run(1, 0, "research", NOW - 3600, 30, "ok", ret=1)
    p = scheduler.plan_research(mem, 0, scheduler.sched_cfg({}), NOW)
    assert "nghien cuu xong" in p.why and p.ready


def test_rebels_backoff_after_empty_visits(mem):
    for v in range(3):
        mem.log_run(v, 0, "rebels", NOW - 3600 + v * 600, 30, "ok", ret=0)
    cfg = {"rebels": {"daily_target": 10, "every_min": 60}}
    p = scheduler.plan_rebels(mem, 0, scheduler.sched_cfg(cfg), NOW, cfg)
    assert p.at == NOW - 3600 + 1200 + 240 * 60 and "3 lan khong danh duoc" in p.why


def test_zero_streak_stops_at_work():
    assert scheduler.zero_streak([(0,), (None,), (1,), (0,)]) == 2


def test_build_waits_for_hq_resources(mem):
    mem.set_fact(0, "builders_busy", 0)
    plan = dom.record(None, "blocked", NOW - 600, need={"food": 500000})
    mem.set_fact(0, "hq_plan", plan.to_json())
    mem.set_fact(0, "resources", {"food": 100000})
    p = scheduler.plan_build(mem, 0, scheduler.sched_cfg({}), NOW, "upgrade")
    assert not p.ready and "cho du tai nguyen" in p.why
    mem.set_fact(0, "resources", {"food": 900000})               # du -> lich cu (tho ranh)
    assert "cho du tai nguyen" not in scheduler.plan_build(mem, 0, scheduler.sched_cfg({}), NOW, "upgrade").why


# ---------- 18/12: #1 ho khien 23 h du Hiep uoc mien phi da hoi ----------
H = 3600


def _shield(mem, now):
    return scheduler.plan_step(mem, 0, "shield", scheduler.sched_cfg({}), now, {}, {"warday": {"mode": "off"}})


def test_shield_planned_when_treaty_recharged(mem):
    mem.set_fact(0, "peace_at", NOW)
    mem.log_run(1, 0, "shield", NOW + 21 * H, 5, "ok", ret=0)      # kiem som: con hoi chieu
    p = _shield(mem, NOW + 22 * H)
    assert not p.ready and p.at == NOW + 23 * H                    # 1 h chuan bi + 8 h bao ho + 14 h hoi
    assert _shield(mem, NOW + 23 * H).ready


def test_shield_user_activated_waits_then_rechecks(mem):
    """Nguoi choi tu bat: cho het khien, roi kiem moi 3 gio, khong qua moc het khien + 14 gio."""
    until = NOW + 40 * H
    mem.set_fact(0, "peace_at", NOW)
    mem.set_fact(0, "shield_until", until)
    mem.log_run(1, 0, "shield", NOW + 34 * H, 5, "ok", ret=0)
    assert _shield(mem, NOW + 35 * H).at == until
    mem.log_run(2, 0, "shield", until + 60, 5, "ok", ret=0)
    assert _shield(mem, until + 120).at == until + 60 + 3 * H
    mem.log_run(3, 0, "shield", until + 13 * H, 5, "ok", ret=0)
    assert _shield(mem, until + 13 * H + 60).at == until + 14 * H


def test_shield_unknown_stays_tagalong(mem):
    assert _shield(mem, NOW) is None
    for v in range(4):
        mem.log_run(v, 0, "shield", NOW - (5 - v) * H, 5, "ok", ret=0)
    assert not scheduler.extra_due(mem, 0, "shield", scheduler.sched_cfg({}), NOW + 0.5 * H)
    assert scheduler.extra_due(mem, 0, "shield", scheduler.sched_cfg({}), NOW + 1.1 * H)   # 3 h, khong gian x4


def test_rebels_main_rides_along_visits(mem):
    for v in range(3):
        mem.log_run(v, 0, "rebels", NOW - 3 * H + v * 600, 30, "ok", ret=0)
    rc = {"daily_target": 10, "every_min": 60}
    farm = scheduler.plan_rebels(mem, 0, scheduler.sched_cfg({}), NOW, {"rebels": rc})
    main = scheduler.plan_rebels(mem, 0, scheduler.sched_cfg({}), NOW, {"rebels": {**rc, "legion_levels": {"1": 30}}})
    assert farm.confident and not main.confident and farm.at == main.at and not main.ready
