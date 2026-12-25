"""25/12: bot nhanh hon + farm khong ket: So Cong Nghe, mo dung loai dang thieu, agent khong lam lai / quan sat lai."""
import types

import cv2
import numpy as np
import pytest

from aowbot.application import execute
from aowbot.application.execute import ActionResult, SessionDeps, Status, run_session
from aowbot.domain.actions import ActionName
from aowbot.infrastructure.legacy.actions import LegacyActionRunner
from bot import build, deadspots, gather_rules
from bot.modules import research


class Mem:
    def __init__(self, **f):
        self.f = f

    def fact(self, _i, k):
        return self.f.get(k)

    def set_fact(self, _i, k, v):
        self.f[k] = v


def _panel(jump=True):
    img = np.zeros((960, 540, 3), np.uint8)
    if jump:
        cv2.rectangle(img, (385, 532), (471, 563), (30, 30, 200), -1)
    return img


def test_needed_types_shortest_first_and_rotates():
    need, have = {"food": 820000, "metal": 1000000, "gold": 5}, {"food": 410000, "metal": 100000, "gold": 1}
    assert gather_rules.needed_types(need, have) == ["metal", "food"]
    assert gather_rules.needed_types(need, have, {"metal": 1}) == ["food", "metal"]
    assert gather_rules.needed_types({"oil": 990000}, {"oil": 24600}) == ["oil"]
    assert gather_rules.needed_types({"oil": 10}, {"oil": 24600}) == [] == gather_rules.needed_types(None, None)


def test_lab_jump_position():
    x, y = research.lab_jump_xy(_panel(), 491)
    assert abs(x - 428) <= 2 and abs(y - 547) <= 2
    assert research.lab_capped(_panel(), 491) and not research.lab_capped(_panel(False), 491)
    assert research.classify_building("So Cong Nghe") == "lab"


def test_exhausted_until_level_changes():
    e = {"at": 1000, "sig": [13, None]}
    assert research.exhausted_now(e, [13, None], 1500, 3600)
    assert not research.exhausted_now(e, [14, None], 1500, 3600)
    assert not research.exhausted_now(e, [13, None], 9000, 3600) and not research.exhausted_now(None, None, 0, 1)


def _lab_ctx(monkeypatch, rec, **facts):
    ctx = types.SimpleNamespace(cfg={"research": {}, "modules": {}}, mem=Mem(**facts), v=None, shot=lambda: None,
                                dev=types.SimpleNamespace(idx=3), ensure_city=lambda: None)
    calls = []
    monkeypatch.setattr(build, "finished", lambda c: False)
    monkeypatch.setattr(research, "busy", lambda v, i: None)
    monkeypatch.setattr(research, "open_research", lambda c: calls.append(1) or True)
    monkeypatch.setattr(research, "recommended", lambda c: calls.append(c.lab_go) or rec)
    return ctx, calls


def test_lab_first(monkeypatch):
    ctx, calls = _lab_ctx(monkeypatch, "lab_upgrade")
    assert research.lab_first(ctx) is None and calls == []          # chua can
    ctx, calls = _lab_ctx(monkeypatch, "lab_upgrade", research_lab_wanted={"at": 1, "retry": 0})
    assert research.lab_first(ctx) == "lab_upgrade" and calls == [1, True] and ctx.lab_go is False
    assert ctx.mem.f["research_lab_wanted"] is None and ctx.mem.f["research_lab_building"]
    ctx, calls = _lab_ctx(monkeypatch, "lab_blocked", research_lab_wanted={"at": 1, "retry": 0})
    assert research.lab_first(ctx) == "lab_blocked"
    assert research.lab_first(ctx) is None and calls == [1, True]   # hen lai, khong mo lien tuc


def test_level_13_not_read_as_1():
    x, y, w, h = build.LEVEL_ROI
    img = np.zeros((960, 540, 3), np.uint8)
    cv2.rectangle(img, (x + 120, y + 6), (x + 123, y + 20), (255,) * 3, -1)       # so 1
    for a, b in ((6, 9), (12, 14), (17, 20)):                                     # so 3 vo 3 manh
        cv2.rectangle(img, (x + 127, y + a), (x + 135, y + b), (255,) * 3, -1)
    assert len(build.level_glyphs(img)) == 2


def test_agent_skips_step_already_run(monkeypatch):
    ctx = types.SimpleNamespace(cfg={"modules": {}}, visit_done={"research": 0, "upgrade": 0}, mem=None)
    r = LegacyActionRunner(ctx)
    for a in (ActionName.LEGACY_RESEARCH, ActionName.LEGACY_BUILD):
        assert r.run(a).status is Status.FAILED


def test_no_reobserve_after_failed_action(monkeypatch):
    ds = iter([ActionName.LEGACY_BUILD, ActionName.DISPATCH_GATHER, None])
    monkeypatch.setattr(execute, "decide", lambda *a: types.SimpleNamespace(action=next(ds), next_eval_at=0.0))
    ran = []

    class R:
        def run(self, a):
            ran.append(a)
            return ActionResult(Status.FAILED if a is ActionName.LEGACY_BUILD else Status.OK, "")
    log = types.SimpleNamespace(log_decision=lambda d, dry_run: 1, set_outcome=lambda i, o: None)
    run_session(None, SessionDeps(lambda: None, R(), log, None))
    assert ran == [ActionName.LEGACY_BUILD, ActionName.DISPATCH_GATHER, ActionName.OBSERVE_MARCHES]


def test_icon_memory_ignores_moving_background():
    ctx = types.SimpleNamespace(cfg={}, mem=Mem(), dev=types.SimpleNamespace(idx=3))
    s = deadspots.Spots(ctx, "reddots", half=16, off=(-18, 18))
    rng = np.random.default_rng(1)
    icon = cv2.resize(rng.integers(0, 255, (6, 6, 3), np.uint8), (40, 40))

    def shot():
        img = rng.integers(0, 255, (960, 540, 3), np.uint8)
        img[170:210, 488:528] = icon
        return img
    s.note(shot(), 526, 172, False)
    assert not s.dead(shot(), 526, 172)
    s.note(shot(), 526, 172, False)
    assert s.dead(shot(), 526, 172)


def test_jump_building_under_green_arrow():
    """25/12 #4: 'Nhay' ve thanh pho, mui ten xanh tren noc So Cong Nghe -> cham than nha; khong mui ten -> None."""
    import os

    import cv2
    import numpy as np
    import pytest

    from bot.modules import research
    assert research.jump_building(np.zeros((960, 540, 3), "uint8")) is None
    p = "tests/fixtures/research/lab_jump_after.png"
    if not os.path.exists(p):
        pytest.skip("khong co anh fixture")
    x, y = research.jump_building(cv2.imread(p))
    assert 245 <= x <= 295 and 465 <= y <= 505


def test_wait_screen_waits_for_slow_upgrade_screen(monkeypatch):
    """25/12 #0 06:06: man nang cap hien tre 2-3 s, thanh pho dung yen -> van phai cho toi khi thay nut."""
    from bot import build

    now = [0.0]
    monkeypatch.setattr(build.time, "time", lambda: now[0])
    monkeypatch.setattr(build.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))

    class V:
        def find(self, img, name, **k):
            return (400, 500, 0.9) if img == "screen" and name == "build/btn_upgrade" else None

    class C:
        v, taps = V(), []

        def shot(self):
            return "screen" if now[0] >= 2.0 else "city"

        def settle(self, max_s=3.0):
            return self.shot()

    assert build.wait_screen(C(), True) == "screen"


def test_keep_weak_writes_one_image(tmp_path, monkeypatch):
    import numpy as np

    from bot.modules import rebels
    monkeypatch.setattr(rebels, "WEAK_DIR", tmp_path / "w")
    rebels.keep_weak(np.zeros((10, 10, 3), "uint8"), 25)
    assert len(list((tmp_path / "w").glob("*.png"))) == 1


def test_lab_state_goes_before_main_building():
    from bot import hqplan
    w = {"at": 1, "retry": 0}
    assert hqplan.lab_state(None, {}, 100) is None and hqplan.lab_state(w, {}, 100) == "ready"
    assert hqplan.lab_state(w, {}, 100, wait_until=200) is None
    n = {**w, "need": {"food": 1100000}, "need_at": 100, "since": 100, "retry": 1900}
    assert hqplan.lab_state(n, {"food": 838000}, 200) == "wait"
    assert hqplan.lab_state(n, {"food": 1200000}, 200) is None                       # vua thu xong, doi 30 phut
    assert hqplan.lab_state(n, {"food": 1200000}, 2000, wait_until=9e9) == "ready"   # du -> nang ngay
    assert hqplan.lab_state({**n, "need_at": 90000}, {"food": 1}, 100 + 25 * 3600) is None      # giu qua lau -> tra nha chinh


def test_lab_blocked_remembers_need_and_holds(monkeypatch):
    from bot import hqplan
    ctx, _ = _lab_ctx(monkeypatch, "lab_blocked", research_lab_wanted={"at": 1, "retry": 0}, resources={"food": 5, "oil": 9})
    monkeypatch.setattr(research, "recommended", lambda c: setattr(c, "last_need", {"food": 1100000}) or "lab_blocked")
    assert research.lab_first(ctx) == "lab_blocked" and hqplan.lab_need(ctx) == {"food": 1100000}
    assert "So Cong Nghe" in hqplan.holding(ctx) and research.lab_first(ctx) is None
    from bot.modules import gather
    assert gather.needed(ctx, {}) == ["food"]
    ctx.cfg["modules"]["research"] = False
    assert hqplan.holding(ctx) is None


def test_ready_lab_runs_while_main_building_waits(monkeypatch):
    from bot import hqplan
    from bot.modules import upgrade
    plan = {"status": "wait_resources", "at": hqplan.time.time(), "wake_at": 0, "need": {"food": 5700000}}
    ctx, _ = _lab_ctx(monkeypatch, "x", research_lab_wanted={"at": 1, "retry": 0}, resources={"food": 5}, hq_plan=plan)
    monkeypatch.setattr(upgrade, "builder_idle", lambda c: (True, ""))
    monkeypatch.setattr(research, "lab_first", lambda c: "lab_upgrade")
    assert hqplan.holding(ctx) and upgrade.run(ctx) == 1 and hqplan.load(ctx).need == {"food": 5700000}
    monkeypatch.setattr(research, "lab_first", lambda c: "lab_none")
    monkeypatch.setattr(upgrade, "wrench_upgrades", lambda *a, **k: 1 / 0)
    assert upgrade.run(ctx) == 0                       # So hong -> van giu tai nguyen cho nha chinh


def test_android_toast_hides_upgrade_button():
    img = np.zeros((960, 540, 3), np.uint8)
    assert not build.toast_over(img)
    cv2.rectangle(img, (110, 850), (426, 923), (235, 235, 235), -1)
    cv2.putText(img, "Superuser granted to Shell", (145, 893), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (30, 30, 30), 1)
    assert build.toast_over(img)
    img[850:924, 110:427] = (150, 160, 20)          # nut xanh ngoc cua game
    assert not build.toast_over(img)


@pytest.mark.parametrize("reads, used, ok", [
    ([6, None, None, None], 3, True),       # that 25/12 14:18: uong 3 binh, khong doc lai duoc so -> 36, van danh
    ([6, 36], 3, True),
    ([6, None, None, None], 1, False),      # chi con 1 binh -> 16
    ([12, 12], 3, True),                    # that 25/12 19:47: man van hien so cu 12, that la 42
    ([6], 0, False),
    ([42], 0, True)])
def test_potions_then_rally_not_two_hour_wait(monkeypatch, reads, used, ok):
    from bot.modules import rebels
    seq, facts = list(reads), {}
    monkeypatch.setattr(rebels.squad, "stamina", lambda img: seq.pop(0) if seq else None)
    monkeypatch.setattr(rebels, "stamina_refill", lambda ctx, rc: used)
    monkeypatch.setattr(rebels.time, "sleep", lambda s: None)
    ctx = types.SimpleNamespace(tap=lambda *a, **k: None, shot=lambda: None, dev=types.SimpleNamespace(idx=1),
                                mem=types.SimpleNamespace(set_fact=lambda i, k, v: facts.update({k: v})))
    assert rebels.stamina_ok(ctx, {}, 30) is ok
    assert ("rebels_stamina" in facts) is (not ok)


def _terrain(seed):
    rng = np.random.default_rng(seed)
    return cv2.resize(rng.integers(40, 200, (60, 34, 3), np.uint8), (540, 960), interpolation=cv2.INTER_CUBIC)


@pytest.mark.parametrize("moved, arrived, found", [(False, False, False), (True, False, True), (False, True, True)])
def test_search_without_camera_move_means_no_target(monkeypatch, moved, arrived, found):
    """25/12 #1 Lv.30: bam Tim kiem ma ban do dung nguyen o can cu -> khong cham dat trong, thu cap thap hon ngay."""
    from bot.modules import gather, rebels
    home = _terrain(1)
    after = _terrain(2) if moved else np.roll(home, 12, axis=1)
    monkeypatch.setattr(gather, "select_tab", lambda *a, **k: True)
    monkeypatch.setattr(gather, "type_level", lambda *a: True)
    monkeypatch.setattr(gather, "wait_search", lambda ctx, frames=None: after)
    monkeypatch.setattr(rebels.mapwait, "arrival", lambda img, v: (270, 420) if arrived else None)
    monkeypatch.setattr(rebels, "_save_miss", lambda *a: None)
    ctx = types.SimpleNamespace(cfg={"rebels": {}, "gather": {}}, W=540, v=None, shot=lambda: home, find=lambda *a, **k: None,
                                tap_tpl=lambda *a, **k: True, wait_for=lambda *a, **k: True, back_out=lambda *a: None)
    assert bool(rebels.search_target(ctx, 30)) is found


def test_legion_back_home_is_not_remembered_busy():
    """25/12 19:09 #1: 5 quan doan deu bi nho 'ban' ma ban do ghi 4/5 -> bo tri nho, Lv.30 / Lv.25 lai duoc thu."""
    from bot.modules import rebels
    now = 1_000_000
    rc = {"levels": [30, 25], "legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}}
    rec = {"busy": {k: now - 500 for k in "12345"}, "weak": {}}
    assert rebels.ladder_levels(rc, rec, now=now) == []
    assert not rebels.drop_stale_busy(rec, (5, 5), 60, now) and not rebels.drop_stale_busy(rec, None, 60, now)
    assert rebels.drop_stale_busy(rec, (4, 5), 60, now)
    assert rebels.ladder_levels(rc, rec, now=now) == [30, 25]
    rec["busy"] = {k: now for k in "2345"}                      # nhin lai: 4 doi di that, doi 1 o nha -> khop, giu
    assert not rebels.drop_stale_busy(rec, (4, 5), 60, now)


@pytest.mark.parametrize("seen, used", [
    ([True, False, False, True, True], 3),          # thong bao che nut 2 khung -> van dung tiep
    ([True, False, False, False, False], 1),        # het binh that
    ([False] * 4, 0)])
def test_refill_waits_out_the_toast(monkeypatch, seen, used):
    from bot.modules import notify, rebels
    seq = list(seen)
    monkeypatch.setattr(notify, "use_potion10", lambda ctx: seq.pop(0) if seq else False)
    monkeypatch.setattr(rebels.time, "sleep", lambda s: None)
    ctx = types.SimpleNamespace(cfg={}, dismiss_reward=lambda: 0, find=lambda *a, **k: None)
    assert rebels.stamina_refill(ctx, {"max_potions": 3}) == used
