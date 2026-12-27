"""Chu du an 16/12: bang Tinh bao hien "Lam moi lan sau" -> lam het ghim thi khong mo lai toi gio do."""
from types import SimpleNamespace

import pytest
from test_intel_separate_limits import Ctx, Mem, run  # noqa: F401

from bot import intel_watch
from bot.modules import notify


class _Mem:
    def __init__(self):
        self.f = {}

    def fact(self, idx, k, d=None):
        return self.f.get((idx, k), d)

    def set_fact(self, idx, k, v):
        self.f[(idx, k)] = v


def test_mark_empty_waits_for_refresh():
    m = _Mem()
    ctx = SimpleNamespace(mem=m, dev=SimpleNamespace(idx=3))
    assert intel_watch.mark_empty(ctx, now=100) is None          # chua doc duoc gio lam moi -> khong cho
    m.set_fact(3, "intel_next_refresh", 5000)
    t = intel_watch.mark_empty(ctx, now=100)
    assert t and intel_watch.empty_until(m, 3, 200) == t
    assert intel_watch.empty_until(m, 3, t + 1) is None          # qua gio lam moi -> mo lai


def test_refresh_in_past_is_ignored():
    m = _Mem()
    m.set_fact(1, "intel_next_refresh", 50)
    assert intel_watch.mark_empty(SimpleNamespace(mem=m, dev=SimpleNamespace(idx=1)), now=100) is None


# ---- 27/12: #1 con ca dong ghim vang / tim luc 22:29 du 15:03 da "het ghim" - game sinh ghim luc 19h va 03h VN
D0 = 1_798_329_600 // 86400 * 86400


def _ctx(m):
    return SimpleNamespace(mem=m, dev=SimpleNamespace(idx=1), cfg={})


def test_lock_ends_at_mid_period_spawn():
    m = _Mem()
    now = D0 + 8 * 3600 + 180                       # 15:03 VN, dong ho tren bang: lam moi 23:00 VN
    m.set_fact(1, "intel_next_refresh", D0 + 16 * 3600)
    assert intel_watch.mark_empty(_ctx(m), now=now) == D0 + 12 * 3600 + 300          # 19:05 VN, khong phai 23:00
    now = D0 + 12 * 3600 + 900                      # 19:15 da lam dot 19h -> cho 23:00
    assert intel_watch.mark_empty(_ctx(m), now=now) == D0 + 16 * 3600 + 30
    now = D0 + 16 * 3600 + 900                      # 23:15 -> 03:05
    m.set_fact(1, "intel_next_refresh", D0 + 24 * 3600)
    assert intel_watch.mark_empty(_ctx(m), now=now) == D0 + 20 * 3600 + 300
    assert intel_watch.next_spawn(D0 + 21 * 3600) == D0 + 36 * 3600 + 300            # qua ngay


def test_recheck_when_already_visiting():
    from bot import scheduler
    m = _Mem()
    now = D0 + 8 * 3600
    m.set_fact(1, "intel_next_refresh", D0 + 16 * 3600)
    t = intel_watch.mark_empty(_ctx(m), now=now)
    assert intel_watch.empty_until(m, 1, now + 1800, 3600) == t                      # vua nhin 30 phut -> bo qua
    assert intel_watch.empty_until(m, 1, now + 3700, 3600) is None                   # qua 1 gio -> nhin lai
    m.query = lambda *a: []
    assert scheduler.plan_intel(m, 1, now + 1800).confident
    p = scheduler.plan_intel(m, 1, now + 3700)
    assert not p.confident and not p.ready and p.at == t                             # chay kem, khong keo may som hon


def test_pending_mission_is_looked_at_every_visit():
    """27/12: quan dang toi ghim -> luot sau phai mo lai de nhan qua (co the moc them ghim), khong cho 60 phut / moc."""
    m = _Mem()
    now = D0 + 8 * 3600
    m.set_fact(1, "intel_next_refresh", D0 + 16 * 3600)
    assert intel_watch.mark_empty(_ctx(m), now=now, pending=True) == D0 + 12 * 3600 + 300
    assert intel_watch.empty_until(m, 1, now + 60, 3600) is None


@pytest.mark.parametrize("faded", [True, False])
def test_faded_pin_does_not_lock(run, monkeypatch, faded):  # noqa: F811
    m = Mem(intel_next_refresh=1_800_000_000 + 8 * 3600)
    monkeypatch.setattr(notify.IR, "faded_pin", lambda *a: faded)       # ghim mo = quan dang toi, chua nhan qua
    run(Ctx({(100, 200): "skull-gold"}, mem=m), lambda *_: "skipped")
    assert (m.fact(0, "intel_checked_at") == 0) is faded
