"""C4 (docs/strategy/ml-chinh-xac.md): tu sua sai trong buoc - cho them, roi cham diem goi y C3."""
import time
import types

import numpy as np

from bot import buttons, learn, screens
from bot.ctx import Ctx
from bot.memory import Memory

GOOD = {"stable": 1.0}


def test_correct_plan_only_for_verified_and_real_shift():
    assert learn.correct_plan(GOOD, 120, 100, 0.9, 100, 100) == ["wait", "snap"]
    assert learn.correct_plan(None, 120, 100, 0.9, 100, 100) == []                  # khong co mau muc tieu
    assert learn.correct_plan({"stable": 0.9}, 120, 100, 0.9, 100, 100) == []       # chua dat tu kiem
    assert learn.correct_plan(GOOD, 104, 100, 0.9, 100, 100) == []                  # lech <= 6 px: da dung cho
    assert learn.correct_plan(GOOD, 160, 100, 0.9, 100, 100) == []                  # ngoai ban kinh
    assert learn.correct_plan(GOOD, 120, 100, 0.6, 100, 100) == []                  # khop yeu
    assert learn.correct_plan(GOOD, None, None, None, 100, 100) == []


class _L:
    def __init__(self, stable=1.0):
        self.t = {"btn/x": {"stable": stable}}

    def targets(self):
        return self.t


def _ctx(monkeypatch, outcomes, learner=None, danger=False, blocked=False):
    """Ctx toi gian: moi lan shot() dong lan cham dang cho voi ket qua lan luot trong `outcomes`."""
    c = Ctx.__new__(Ctx)
    c.cfg = {"learn": {"correct_wait_s": 0}}
    c.dev = types.SimpleNamespace(idx=0, taps=[], tap=None)
    c.dev.tap = lambda x, y: c.dev.taps.append((x, y))
    c._exp, c._c4_used, c.step, c.wait_scale = [], 0, "s", 1.0
    c.v = None
    seq = iter(outcomes)
    frames = {"n": 0}

    def shot():
        frames["n"] += 1
        if c._pend is not None:
            c._pend["outcome"] = next(seq)
            c._exp.append(c._pend)
            c._pend = None
        return np.zeros((960, 540, 3), np.uint8)
    c.shot = shot
    c._tapped = lambda x, y: None
    c._after_tap = lambda w: None
    c.blocked_tap = lambda x, y, img=None: blocked
    monkeypatch.setattr(Ctx, "learner", property(lambda self: learner or _L()))

    def begin(kind, x, y, tpl=None, score=None):
        c._pend = {"kind": kind, "x": x, "y": y, "tpl": tpl, "_before": np.ones((960, 540, 3), np.uint8)}
    c._exp_begin = begin
    monkeypatch.setattr(buttons, "is_danger", lambda t: danger)
    monkeypatch.setattr(screens, "same", lambda a, b: True)          # cho them: man van y nguyen
    return c


def _pend(c):
    c._pend = {"kind": "tpl", "x": 100, "y": 100, "tpl": "btn/x", "sx": 120, "sy": 104, "sconf": 0.9,
               "_before": np.ones((960, 540, 3), np.uint8)}


def test_self_correct_taps_suggested_point_after_wait(monkeypatch):
    c = _ctx(monkeypatch, ["none", "changed"])
    _pend(c)
    c._self_correct()
    assert c.dev.taps == [(120, 104)]                    # chi cham diem goi y, khong cham lai diem cu
    assert c._c4_used == 2 and c._exp[-1]["kind"] == "c4" and c._exp[-1]["outcome"] == "changed"


def test_self_correct_skips_when_tap_worked_or_unsafe(monkeypatch):
    c = _ctx(monkeypatch, ["changed"])
    _pend(c)
    c._self_correct()
    assert c.dev.taps == []                              # cham dau da an
    c = _ctx(monkeypatch, ["none"], danger=True)
    _pend(c)
    c._self_correct()
    assert c.dev.taps == []                              # nut nguy hiem: khong tu sua
    c = _ctx(monkeypatch, ["none"], blocked=True)
    _pend(c)
    c._self_correct()
    assert c.dev.taps == []                              # chot an toan chan diem goi y
    c = _ctx(monkeypatch, ["none"], learner=_L(stable=0.5))
    _pend(c)
    c._self_correct()
    assert c.dev.taps == []                              # mau chua dat tu kiem


def test_self_correct_budget_per_step(monkeypatch):
    c = _ctx(monkeypatch, ["none", "none", "none", "none"])
    c._c4_used = 2
    _pend(c)
    c._self_correct()                                    # con 1 lan: chi kip 'wait', khong cham
    assert c.dev.taps == [] and c._c4_used == 3
    c.goal_take = Ctx.goal_take.__get__(c)
    c._goals, c.step_taps = {}, 0
    c.goal_take()
    assert c._c4_used == 0                               # buoc moi: tinh lai tu dau


def test_correct_report(tmp_path):
    m = Memory(str(tmp_path / "m.db"))
    now = time.time()
    m.log_exp([{"inst": 0, "at": now, "kind": "c4", "tpl": "btn/x", "outcome": "changed"},
               {"inst": 0, "at": now, "kind": "c4", "tpl": "btn/x", "outcome": "none"},
               {"inst": 0, "at": now, "kind": "c4wait", "tpl": "btn/x", "outcome": "changed"}])
    r = learn.correct_report(m, 1, now + 1)
    assert r == {"keys": [{"who": "btn/x", "n": 2, "ok": 1}], "wait_ok": 1}
