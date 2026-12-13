"""P15: lap vo ich tan thu (#7), ket o do (#8), goto ket o bang, tran gio giu may, don "stopped" (log that 08/12)."""
import time
import types
from typing import ClassVar

import numpy as np
import pytest
import test_p13g_stuck_screen as h

from bot import runner, scheduler, screens, tapguard
from bot.ctx import Ctx
from bot.memory import Memory
from bot.modules import quests, tutorial

PANEL = np.full((960, 540, 3), 40, np.uint8)
CITY = np.full((960, 540, 3), 140, np.uint8)

# chu ky that cua #7: 3 lan cho, cham 2 cho tren thanh nhiem vu, dong bang Chuong (X)
CYCLE_7 = [("wait", 0, 0, "cho", CITY)] * 3 + [
    ("tap", 150, 818, "dung yen -> cham thanh nhiem vu", CITY),
    ("tap", 30, 818, "dung yen -> cham thanh nhiem vu", CITY),
    ("tap", 489, 188, "dong popup (X)", PANEL)]


def feed(guard, seq):
    """-> so thu tu hanh dong dau tien bi ket luan lap | None."""
    return next((i for i, a in enumerate(seq) if guard.add(*a)), None)


# ---------- 1. phat hien lap ----------
def test_chapter_panel_cycle_is_detected():
    at = feed(tutorial.LoopGuard(), CYCLE_7 * 10)
    assert at is not None and at < len(CYCLE_7) * 5


def test_each_go_row_gets_its_three_tries_first():
    seq = []
    for y in (350, 429, 508):               # go_tries: 3 lan moi dong
        seq += [("tap", 445, y, f"bang chuong -> Den (dong y={y})", PANEL), *CYCLE_7[:5]] * 3
    assert feed(tutorial.LoopGuard(), seq) is None


def test_screen_change_is_progress():
    guard = tutorial.LoopGuard()
    seq = [("tap", 270, 700, "tuong -> tang cap", np.full((960, 540, 3), (k * 40) % 250, np.uint8)) for k in range(40)]
    assert feed(guard, seq) is None


@pytest.mark.parametrize("act,why", [("wait", "cho"), ("tap", tutorial.DIALOG_WHY)])
def test_waiting_and_dialogs_are_never_a_loop(act, why):
    assert feed(tutorial.LoopGuard(), [(act, 270, 560, why, CITY)] * 60) is None


def test_short_repeat_is_not_a_loop():
    assert feed(tutorial.LoopGuard(), [("tap", 270, 700, "tuong -> tang cap", CITY)] * 5) is None


class RunCtx:
    def __init__(self, tmp_path=None):
        self.dev = types.SimpleNamespace(idx=7)
        self.cfg, self.v, self.store, self.mem = {}, Eyes(), None, None
        self.taps, self.cities = [], 0

    def shot(self):
        return CITY

    def tap(self, x, y, **kw):
        self.taps.append((x, y))

    def ensure_city(self):
        self.cities += 1

    def safe_back(self):
        pass


def script(monkeypatch, seq):
    n = []

    def decide(v, img, idle=0, state=None):
        n.append(1)
        act, x, y, why, _ = seq[(len(n) - 1) % len(seq)]
        return act, x, y, why

    monkeypatch.setattr(tutorial, "decide", decide)
    monkeypatch.setattr(tutorial, "no_follow_screen", lambda v, img: None)
    monkeypatch.setattr(tutorial.time, "sleep", lambda s: None)
    monkeypatch.setattr(tutorial, "finish", lambda *a: pytest.fail("khong duoc coi la het tan thu"))
    return n


@pytest.mark.parametrize("follow,want", [(False, False), (True, "stuck")])
def test_run_stops_loop_and_stays_off_for_the_visit(monkeypatch, follow, want):
    cycle = [CYCLE_7[0], ("tap", 489, 188, "dong popup (X)", CITY), ("tap", 100, 300, "mo khoa lanh tho", CITY)]
    calls = script(monkeypatch, cycle)
    ctx = RunCtx()
    assert tutorial.run(ctx, follow=follow) == want
    assert ctx.tutorial_loop_stuck and len(calls) < 40 and ctx.cities == 1
    before = len(calls)
    assert tutorial.follow(ctx) == "stuck" and tutorial.run(ctx) is False and len(calls) == before
    assert not getattr(RunCtx(), "tutorial_loop_stuck", False)          # luot ghe sau: Ctx moi


# ---------- 2. muc tieu da danh sach den ----------
def test_blacklisted_red_tile_stops_following_at_once(monkeypatch):
    calls = script(monkeypatch, [("tap", 275, 464, "o do duoi chan muc tieu", CITY)])
    ctx = RunCtx()
    tapguard.of(ctx).ban("guide", 278, 444, "phien quan tren o do -> lose")
    assert tutorial.follow(ctx) == "stuck"
    assert ctx.taps == [] and len(calls) == 1 and ctx.tutorial_loop_stuck


def test_follow_hook_does_nothing_once_stopped(monkeypatch):
    monkeypatch.setattr(tutorial, "guide_visible", lambda *a, **k: pytest.fail("khong duoc kiem huong dan"))
    runner.Runner._follow_guide(types.SimpleNamespace(tutorial_loop_stuck=True))


# ---------- 3. goto ket o bang thua ----------
class PanelCtx(Ctx):
    learner = None

    def __init__(self, newbie=True):
        self.dev, self.v, self.cfg = types.SimpleNamespace(idx=8), None, {}
        self.nav, self.after_swap, self.taps, self.backs = [], newbie, [], 0
        self.tap_guard = tapguard.TapGuard()

    def shot(self):
        return PANEL

    def tap(self, x, y, **kw):
        self.taps.append((x, y))

    def safe_back(self):
        self.backs += 1


def locked_panel(monkeypatch, ctx):
    """Man thua: X / Back / cham ngoai deu khong an, chi cu cham theo mui ten (269,641) moi dong."""
    monkeypatch.setattr(screens, "nav_action", lambda img, v, target: (
        ("city", "done", None) if (269, 641) in ctx.taps else ("panel", "tap", (153, 911))))
    monkeypatch.setattr(screens, "last_detail", lambda: ("campaign/btn_done_lose", (153, 911, 1.0)))
    monkeypatch.setattr(screens, "same", lambda a, b: True)
    monkeypatch.setattr(tutorial, "unfinished", lambda c: False)


def test_goto_leaves_locked_panel_through_the_guide(monkeypatch):
    ctx = PanelCtx()
    locked_panel(monkeypatch, ctx)
    monkeypatch.setattr(tutorial, "stuck_tap", lambda v, img, blocked=None: (269, 641, "mui ten V"))
    assert ctx.goto("city") is True and ctx.taps[-1] == (269, 641)


@pytest.mark.parametrize("newbie,hit", [(True, None), (False, (269, 641, "mui ten V"))])
def test_goto_without_guide_keeps_safe_closes_only(monkeypatch, newbie, hit):
    ctx = PanelCtx(newbie)
    locked_panel(monkeypatch, ctx)
    monkeypatch.setattr(tutorial, "follow_everywhere", lambda ctx: False)   # 10/12: mac dinh moi — day la che do cu (P15)
    monkeypatch.setattr(tutorial, "stuck_tap", lambda v, img, blocked=None: hit)
    assert ctx.goto("city") is False
    assert set(ctx.taps) <= {(153, 911), (12, 480)}


class Eyes:
    def __init__(self, *names):
        self.names = names

    def find(self, img, name, th=None, roi=None):
        return (503, 892, 1.0) if name in self.names else None


def stuck_setup(monkeypatch, arrow=None, secretary=False, forbidden=None):
    monkeypatch.setattr(tutorial.map_menu, "classify", lambda img, v: None)
    monkeypatch.setattr(tutorial.unlock_popup, "find", lambda img, v: None)
    monkeypatch.setattr(tutorial, "no_follow_screen", lambda v, img: None)
    monkeypatch.setattr(tutorial, "secretary_dialog", lambda img: secretary)
    monkeypatch.setattr(tutorial, "find_arrow", lambda v, img: arrow)
    monkeypatch.setattr(tutorial, "arrow_forbidden", lambda v, img, x, y: forbidden)


ARROW = (269, 641, "mui ten V")


@pytest.mark.parametrize("kw,names,want", [
    ({}, ("tutorial/dialog_next",), (270, 560, tutorial.DIALOG_WHY)),
    ({"secretary": True}, (), (270, 560, tutorial.DIALOG_WHY)),
    ({"arrow": ARROW}, (), ARROW),
    ({"arrow": ARROW, "forbidden": "icon kim cuong tren nut"}, (), None),
    ({"arrow": ARROW}, ("common/btn_cancel_exit",), None),
    ({}, (), None),
])
def test_stuck_tap_only_dialog_or_safe_arrow(monkeypatch, kw, names, want):
    stuck_setup(monkeypatch, **kw)
    assert tutorial.stuck_tap(Eyes(*names), PANEL) == want


def test_stuck_tap_skips_blacklisted_arrow(monkeypatch):
    stuck_setup(monkeypatch, arrow=ARROW)
    assert tutorial.stuck_tap(Eyes(), PANEL, lambda x, y: True) is None


# ---------- 4. tran gio luot ghe + thu tu ghe ----------
@pytest.mark.parametrize("done,hq,limited", [(None, None, True), (None, 2, True), (None, 11, False), (True, 3, False)])
def test_newbie_deadline(done, hq, limited):
    got = runner.newbie_deadline(1000.0, done, hq)
    assert got == (1000.0 + runner.NEWBIE_VISIT_MAX_MIN * 60 if limited else None)


def test_visit_over():
    assert tutorial.visit_over(types.SimpleNamespace()) is False
    ctx = types.SimpleNamespace(visit_deadline=100.0)
    assert tutorial.visit_over(ctx, now=99) is False and tutorial.visit_over(ctx, now=100) is True
    assert tutorial.follow_off(types.SimpleNamespace(visit_deadline=time.time() - 1))


def test_long_tutorial_loop_respects_deadline(monkeypatch):
    ctx = RunCtx()
    calls = script(monkeypatch, [CYCLE_7[0]])
    ctx.visit_deadline = time.time() + 3600
    monkeypatch.setattr(tutorial, "visit_over", lambda c, now=None: len(calls) >= 5)
    assert tutorial.run(ctx) is False and len(calls) == 5


def test_visit_cut_keeps_shield_and_observe():
    rest = [(n, None) for n in ("upgrade", "shield", "quests", "observe")]
    assert [n for n, _ in runner.visit_cut(rest)] == ["shield", "observe"]


def newbie_visit(monkeypatch, tmp_path, minutes, hq=None):
    h._World.home, h._World.restart_fixes = True, True
    if hq:
        Memory(str(tmp_path / "run.db")).set_fact(0, "hq_level", hq)
    monkeypatch.setattr(runner, "NEWBIE_VISIT_MAX_MIN", minutes)
    monkeypatch.setattr(runner.Runner, "_timed_claim", lambda self, *a: 0)
    return h._visit(monkeypatch, tmp_path, ["tutorial", "upgrade", "construct"])


def test_newbie_visit_over_time_ends_cleanly(monkeypatch, tmp_path):
    ran, store = newbie_visit(monkeypatch, tmp_path, 0)
    assert ran == ["observe"]
    assert store.d["status"] == "idle" and store.d["last_run"]
    assert Memory(str(tmp_path / "run.db")).query("SELECT result FROM visits")[-1][0] == "ok"


@pytest.mark.parametrize("minutes,hq", [(22, None), (0, 11)])
def test_visit_in_time_or_grown_runs_all_steps(monkeypatch, tmp_path, minutes, hq):
    ran, _ = newbie_visit(monkeypatch, tmp_path, minutes, hq)
    assert {"upgrade", "construct", "observe"} <= set(ran)


def V(idx, at):
    return scheduler.Visit(idx, at)


@pytest.mark.parametrize("ends,new,want", [
    ({7: 500, 9: 100, 5: 300}, {7, 9}, 9),     # #7 vua ghe, #9 cho lau nhat
    ({7: 50, 9: 100, 5: 300}, {7, 9}, 7),      # dau hang cung la nguoi cho lau nhat
    ({7: 500, 9: 100, 5: 300}, set(), 7),      # tai khoan da lon: giu thu tu han
])
def test_pick_due(ends, new, want):
    due = [V(7, 10), V(5, 20), V(9, 30)]
    assert scheduler.pick_due(due, ends, new, lambda i: i % 2).idx == want


def test_pick_due_stays_on_the_same_host():
    due = [V(7, 10), V(10, 20)]
    assert scheduler.pick_due(due, {7: 500, 10: 1}, {7, 10}, lambda i: i % 2).idx == 7


# ---------- 5. "stopped" sot lai ----------
def test_stopped_status_is_cleared_on_start(monkeypatch):
    class S:
        d: ClassVar[dict] = {"1": {"status": "stopped", "step": "gather", "last_error": "x"},
                             "3": {"status": "error", "last_error": "ADB"}}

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
    assert S.d["1"] == {"status": "idle", "step": None, "last_error": None}
    assert S.d["3"] == {"status": "error", "last_error": "ADB"}


def test_quests_follow_returns_at_once_after_stop():
    """Buoc quests goi follow sau 'Den': da dung thi tra ngay, khong chup / cham them."""
    assert quests.tutorial.follow(types.SimpleNamespace(tutorial_loop_stuck=True)) == "stuck"
