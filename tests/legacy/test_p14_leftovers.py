"""P14: loi ton dong chan 4 tai khoan moi (#7-#10) qua tan thu / toi nha chinh 8 (log that 08/12)."""
import time
import types
from typing import ClassVar

import numpy as np
import pytest
import test_p13g_stuck_screen as h

from bot import build, hqlevel, ocr, runner, scheduler, screens
from bot.ctx import Ctx
from bot.memory import Memory
from bot.modules import quests, tutorial


class Store:
    def __init__(self, **inst):
        self.d = dict(inst)

    def inst(self, idx):
        return dict(self.d)

    def update(self, idx, **kw):
        self.d.update(kw)


def ctx_of(tmp_path, **inst):
    return types.SimpleNamespace(dev=types.SimpleNamespace(idx=8), store=Store(**inst),
                                 mem=Memory(str(tmp_path / "m.db")), cfg={}, v=None, ensure_city=lambda: None,
                                 shot=lambda: None)


# ---------- 1. luot lich khong xep tutorial van chay tan thu dau luot (#10) ----------
def visit(monkeypatch, tmp_path, *, modules, mode="smart"):
    h._World.home, h._World.restart_fixes = True, True
    orig = runner.Runner.run_account
    monkeypatch.setattr(runner.Runner, "run_account",
                        lambda self, idx, **kw: orig(self, idx, modules=modules, why="lich", mode=mode))
    monkeypatch.setattr(runner.Runner, "_timed_claim", lambda self, *a: 0)
    ran, _ = h._visit(monkeypatch, tmp_path, ["warday", "tutorial", "rewards"])
    return ran


@pytest.mark.parametrize("modules,mode", [(set(), "smart"), ({"rewards"}, "smart"), ({"rewards"}, "timed")])
def test_tutorial_runs_first_even_when_visit_did_not_schedule_it(monkeypatch, tmp_path, modules, mode):
    ran = visit(monkeypatch, tmp_path, modules=modules, mode=mode)
    assert ran[0] == "tutorial" and ran[-1] == "observe"


def test_grown_farm_without_tutorial_done_is_not_forced(monkeypatch, tmp_path):
    Memory(str(tmp_path / "run.db")).set_fact(0, "hq_level", 11)
    assert "tutorial" not in visit(monkeypatch, tmp_path, modules={"rewards"})


# ---------- 2. tran 15 buoc khong ap cho tan thu ----------
@pytest.mark.parametrize("hq,done,cap", [(None, None, 600), (5, None, 600), (11, None, 15), (11, 1.0, 15)])
def test_follow_hook_cap(monkeypatch, tmp_path, hq, done, cap):
    got = []
    monkeypatch.setattr(tutorial, "guide_visible", lambda *a, **k: "mui ten V")
    monkeypatch.setattr(tutorial, "follow", lambda c, max_steps=40, no_battle=False: got.append(max_steps) or "idle")
    monkeypatch.setattr(quests, "_battle_blocked", lambda c: False)
    runner.Runner._follow_guide(ctx_of(tmp_path, hq_level=hq, tutorial_done=done))
    assert got == [cap]


# ---------- 3. thua lien khong treo tan thu 6 gio ----------
def test_newbie_is_not_parked_after_loss(monkeypatch, tmp_path):
    monkeypatch.setattr(tutorial, "_power", lambda c: 1431)
    c = ctx_of(tmp_path)
    tutorial._block_weak(c)
    assert not c.store.d.get("tutorial_wait_until") and not c.store.d.get("tutorial_need_power")
    assert tutorial.weak_wait(c) is True                    # cung luot ghe: khong danh tiep
    later = ctx_of(tmp_path)
    later.store = c.store
    assert tutorial.weak_wait(later) is False               # lan ghe sau: thu lai


def test_newbie_old_park_from_live_state_is_cleared(monkeypatch, tmp_path):
    c = ctx_of(tmp_path, tutorial_need_power=1503, tutorial_wait_until=time.time() + 6 * 3600)
    assert tutorial.weak_wait(c) is False
    assert c.store.d["tutorial_wait_until"] is None and c.store.d["tutorial_need_power"] is None


def test_grown_account_still_waits(monkeypatch, tmp_path):
    monkeypatch.setattr(tutorial, "_power", lambda c: 1000)
    c = ctx_of(tmp_path, hq_level=11)
    tutorial._block_weak(c)
    assert c.store.d["tutorial_wait_until"] > time.time() + 3600


def test_scheduler_still_visits_parked_newbie(tmp_path):
    m = Memory(str(tmp_path / "s.db"))
    m.set_fact(8, "tutorial_wait_until", time.time() + 6 * 3600)
    sc = scheduler.sched_cfg({})
    assert scheduler.plan_step(m, 8, "tutorial", sc, time.time(), {"tutorial": True}) is not None
    m.set_fact(8, "hq_level", 11)
    assert scheduler.plan_step(m, 8, "tutorial", sc, time.time(), {"tutorial": True}) is None


# ---------- 4. man la co huong dan sau khi doi tai khoan ----------
class NavCtx(Ctx):
    learner = None

    def __init__(self, after_swap=True):
        self.dev, self.v, self.cfg = types.SimpleNamespace(idx=10), None, {}
        self.nav, self.after_swap, self.city = [], after_swap, False
        self.step_limit = None

    def shot(self):
        return np.zeros((960, 540, 3), np.uint8)

    def safe_back(self):
        pass


def nav_setup(monkeypatch, guide):
    followed = []
    monkeypatch.setattr(screens, "nav_action", lambda img, v, target: (
        ("city", "done", None) if followed else ("unknown", "back", None)))
    monkeypatch.setattr(screens, "save_unknown", lambda *a: None)
    monkeypatch.setattr(screens, "last_detail", lambda: None)
    monkeypatch.setattr(screens, "same", lambda a, b: False)
    monkeypatch.setattr(tutorial, "guide_visible", lambda *a, **k: guide)
    monkeypatch.setattr(tutorial, "follow", lambda c, **k: followed.append(k) or "idle")
    monkeypatch.setattr(quests, "_battle_blocked", lambda c: False)
    return followed


def test_goto_follows_guide_instead_of_failing(monkeypatch):
    followed = nav_setup(monkeypatch, "mui ten V")
    assert NavCtx().goto("city") is True and len(followed) == 1


@pytest.mark.parametrize("guide,after_swap", [(None, True), ("mui ten V", False)])
def test_goto_unknown_without_guide_keeps_old_failure(monkeypatch, guide, after_swap):
    followed = nav_setup(monkeypatch, guide)
    monkeypatch.setattr(tutorial, "follow_everywhere", lambda ctx: False)   # 10/12: mac dinh moi — day la che do cu (P14)
    assert NavCtx(after_swap).goto("city", rounds=3) is False and not followed


# ---------- 5. root / may dung chung / trang thai sot lai ----------
def test_leftover_status_is_cleared(monkeypatch):
    class S:
        d: ClassVar[dict] = {"5": {"status": "stopped", "last_error": runner.LEFTOVER_ERR}, "7": {"status": "running"},
                             "2": {"status": "stopped"}}

        def snapshot(self):
            return {"instances": {k: dict(v) for k, v in self.d.items()}}

        def update(self, idx, **kw):
            self.d[str(idx)].update(kw)

        def runner(self, **kw):
            pass

        def cfg_for(self, base, idx=None):
            return base

    monkeypatch.setattr(runner, "Memory", lambda: None)
    monkeypatch.setattr(runner.ocr, "init", lambda *a: None)
    monkeypatch.setattr(runner, "instance_names", lambda ld: {})
    runner.Runner({"ldplayer": {"ldconsole": "x"}, "instances": []}, S(), None)
    assert S.d["5"] == {"status": "idle", "last_error": None, "step": None}
    assert S.d["7"]["status"] == "idle" and S.d["2"]["status"] == "idle"    # P15: "stopped" sot lai cung dat lai


def test_start_does_not_power_off_shared_hosts(monkeypatch):
    cfg = {"accounts": {"hosts": [0, 1], "members": {i: f"acc{i:02d}" for i in range(11)}}}
    quit_ = []
    r = runner.Runner.__new__(runner.Runner)
    r.base_cfg, r.thread = cfg, None
    r.store = types.SimpleNamespace(cfg_for=lambda base, idx=None: cfg, runner=lambda **k: None)
    r.mem = types.SimpleNamespace(close_open_visits=lambda: 3, open_insts=[7, 10, 3])
    r.ld = types.SimpleNamespace(running=lambda: [0, 1], quit=quit_.append)
    r._stop = types.SimpleNamespace(clear=lambda: None)
    monkeypatch.setattr(runner.threading, "Thread", lambda **k: types.SimpleNamespace(start=lambda: None))
    r.start()
    assert quit_ == []


class Dev:
    def __init__(self):
        self.reconnects = 0

    def reconnect(self):
        self.reconnects += 1


@pytest.mark.parametrize("answers,want", [(["", "", "uid=0(root)"], True), ([""] * 5, False)])
def test_root_check_retries_before_giving_up(monkeypatch, answers, want):
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    it, dev = iter(answers), Dev()
    host = types.SimpleNamespace(su=lambda cmd: next(it))
    assert runner.Runner._has_root(host, dev) is want and dev.reconnects == len(answers) - 1


@pytest.mark.parametrize("root_state,quits", [("set", 0), ("running", 1)])
def test_just_enabled_root_waits_instead_of_rebooting(monkeypatch, tmp_path, root_state, quits):
    """ADB chua tra loi o lan cho dau: vua bat root -> ket noi lai, cho them; truong hop khac giu cach cu."""
    h._World.home, h._World.restart_fixes = True, True
    answers, calls = [False, True], []

    class D(h._Dev):
        def wait_ready(self, t):
            return answers.pop(0)

        def reconnect(self):
            calls.append("reconnect")

    class LD(h._LD):
        def ensure_root(self, i):
            return root_state

        def quit(self, i):
            calls.append("quit")

    monkeypatch.setattr(h, "_Dev", D)
    monkeypatch.setattr(h, "_LD", LD)
    monkeypatch.setattr(runner.Runner, "_load_account", lambda self, *a: False)
    orig = runner.Runner.run_account

    def run(self, idx, **kw):
        self.base_cfg["accounts"] = {"hosts": [0], "members": {0: "acc00"}}
        return orig(self, idx, **kw)

    monkeypatch.setattr(runner.Runner, "run_account", run)
    ran, _ = h._visit(monkeypatch, tmp_path, ["rewards"])
    assert ran and calls.count("quit") == quits and calls.count("reconnect") == (1 - quits)


# ---------- 6. OCR cap nha chinh ----------
@pytest.mark.parametrize("prev,reads", [
    (11, [(411, True)]), (11, [(2411, True), (2411, True)]), (10, [(1, True)]), (10, [(1, True), (1, True)]),
    (9, [(1, True), (1, True), (1, True)]), (11, [(21, True), (21, True)]), (None, [(411, True)]),
])
def test_implausible_hq_read_keeps_last_good_level(tmp_path, prev, reads):
    c = ctx_of(tmp_path, **({"hq_level": prev} if prev else {}))
    assert hqlevel.record(c, reads, "test") is None
    assert hqlevel.stored(c) == prev


def test_collapse_needs_a_second_occasion(tmp_path):
    c = ctx_of(tmp_path, hq_level=10)
    assert hqlevel.record(c, [(1, True), (1, True)], "dot 1") is None
    assert hqlevel.record(c, [(1, True), (1, True)], "dot 2") == 1      # doc lai xac nhan -> nhan


def test_normal_reads_still_recorded(tmp_path):
    c = ctx_of(tmp_path, hq_level=7)
    assert hqlevel.record(c, [(8, True)], "test") == 8
    assert hqlevel.record(c, [(411, True), (8, True)], "test") == 8


@pytest.mark.parametrize("text,want", [("11", 11), ("411", None), ("2411", None)])
def test_screen_level_rejects_out_of_range(monkeypatch, text, want):
    monkeypatch.setattr(ocr, "text", lambda *a, **k: text)
    assert build.screen_level(None) == want


@pytest.mark.parametrize("lv", [411, 25, 19, None])       # 19 = +12 cap tu 1 lan doc: cung vo ly
def test_rejected_read_never_counts_as_hq_cap(tmp_path, lv):
    c = ctx_of(tmp_path, hq_level=7)
    c.v = types.SimpleNamespace(find=lambda *a, **k: (1, 1, 1.0))
    c.cfg = {"build": {"hq_max_level": 19}}
    assert build.hq_capped(c, None, lv) is False
