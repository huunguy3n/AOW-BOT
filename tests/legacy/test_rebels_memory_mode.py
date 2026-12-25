"""Chu du an 2026-11-29: #1 co legion_levels -> tri nho quyet dinh cap Co giap; nha chinh 30 -> khong mo rong lanh tho."""
import time

import pytest

from bot.modules import expand, rebels

LL = {"rebels": {"levels": [35, 30, 25, 20, 15, 10, 5, 1], "legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}}}


@pytest.fixture(autouse=True)
def _old_recommend_path(monkeypatch):
    """25/12: may co legion_levels nay tu xep quan (bot/squad.py, test_squad.py); o day kiem duong cu rebels.squad false."""
    monkeypatch.setattr(rebels, "use_squad", lambda rc: False)


def test_ladder_ignores_old_prediction_fails_with_legion_levels():
    now = time.time()
    rec = {"best": 20, "fail": {"30": now - 600, "25": now - 600}}
    old = {**LL["rebels"], "pick_tab": True}       # luat cu (chon tab theo legion_levels)
    assert rebels.ladder_levels(old, rec, 12, 4, now) == [30, 25, 20, 15]
    # 16/12 mac dinh: khong chon tab -> cap vua khong du luc chien (fail) bi bo, xuong cap thap hon
    assert rebels.ladder_levels({**LL["rebels"], "pick_tab": False}, rec, 12, 4, now) == [20, 15, 10, 5]
    # 18/12: pick_tab null + co bang -> luat chon tab
    assert rebels.ladder_levels(LL["rebels"], rec, 12, 4, now) == [30, 25, 20, 15]


def test_ladder_without_legion_levels_still_skips_fails():
    now = time.time()
    rc = {"levels": [35, 30, 25, 20]}
    assert rebels.ladder_levels(rc, {"fail": {"30": now - 600}}, 12, 4, now) == [35, 25, 20]


def test_target_ok_memory_mode():
    now = time.time()
    rec = {"best": 20, "fail": {"25": now - 60}, "lvmax": 30}
    assert rebels.target_ok(rec, 25, 12, now) and rebels.target_ok(rec, 30, 12, now)
    assert not rebels.target_ok(rec, 35, 12, now)
    assert "legion_levels" in rebels.target_why(rec, 35, 12, now=now)


def test_target_ok_legacy_unchanged():
    now = time.time()
    assert not rebels.target_ok({"best": 20, "fail": {}}, 25, 12, now)       # > best + 1
    assert not rebels.target_ok({"best": 0, "fail": {"10": now}}, 10, 12, now)


def test_legions_for_weakest_enough():
    assert rebels.legions_for(LL["rebels"], 30) == ["1"]
    assert rebels.legions_for(LL["rebels"], 25)[0] == "2"


def test_expand_hq_done():
    assert expand.hq_done(30, 30) and expand.hq_done("30", 30)
    assert not expand.hq_done(29, 30) and not expand.hq_done(None, 30)


def test_busy_legion_tries_next(monkeypatch):
    """Thu that #1 29/11: quan doan 2 dang thu thap -> Xuat chinh khong roi man -> thu quan doan khac."""
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    taps, seen = [], {"n": 0}
    rc = {"legion_levels": {"1": 30, "2": 25, "3": 25}, "recommend": False, "pick_tab": True}

    def wait_for(name, timeout=0):
        if name == "rebels/legion_title":
            seen["n"] += 1
            return seen["n"] in (1, 2)          # mo man (1), sau Xuat chinh quan doan 2 van o man (2), roi di (3)
        return False
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: taps.append(n) or True, wait_for=wait_for,
                          find=lambda n, **k: n == "common/btn_to_city", shot=lambda: None,
                          tap=lambda x, y, wait=0: taps.append((x, y)),
                          save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                          march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rec = {"lvmax": 30}
    assert rebels.launch_rally(ctx, rc, rec, 25) == 1
    assert taps.count("rebels/btn_march_out") == 2 and rec["legion"] == "3"


def test_all_legions_busy_returns_zero(monkeypatch):
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rc = {"legion_levels": {"1": 30, "2": 25}, "recommend": False}
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: True, wait_for=lambda n, timeout=0: n == "rebels/legion_title",
                          find=lambda *a, **k: None, shot=lambda: None, tap=lambda *a, **k: None, save_debug=lambda *a: None,
                          back_out=lambda n=1: None, ensure_world=lambda: None, march_sent=lambda: None,
                          mem=None, dev=SimpleNamespace(idx=1), cfg={})
    assert rebels.launch_rally(ctx, rc, {"lvmax": 30}, 25) == 0


def test_march_out_stamina_uses_potion_then_sends(monkeypatch):
    from types import SimpleNamespace

    from bot.modules import notify
    st = {"panel": [True, False], "used": 0}

    def find(n, **k):
        if n == "intel/potion_title":
            return st["panel"].pop(0) if st["panel"] else False
        return n == "common/btn_to_city"
    monkeypatch.setattr(notify, "use_potion10", lambda ctx: st.__setitem__("used", st["used"] + 1) or st["used"] <= 1)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    ctx = SimpleNamespace(cfg={}, tap_tpl=lambda n, **k: True, find=find, dismiss_reward=lambda: None, shot=lambda: None,
                          tap_first=lambda *a, **k: None, POPUP_CLOSERS=[], wait_for=lambda n, timeout=0: False)
    assert rebels.march_out(ctx, {}, 25) == "sent" and st["used"] >= 1


def test_march_out_no_potion_gives_stamina():
    from types import SimpleNamespace
    ctx = SimpleNamespace(cfg={}, shot=lambda: None, tap_tpl=lambda n, **k: True, find=lambda n, **k: n == "intel/potion_title",
                          dismiss_reward=lambda: None, tap_first=lambda *a, **k: None, POPUP_CLOSERS=[],
                          wait_for=lambda n, timeout=0: False)
    assert rebels.march_out(ctx, {"use_potions": False}, 25) == "stamina"


def test_weak_dialog_text_ocr_variants():
    t = "lyc chien kheng du, hay tang cap tudng va ky nang mue6n mien cueng khieu chien khong?"
    assert rebels.weak_dialog_text(t)
    assert not rebels.weak_dialog_text("Khieu chien")
    assert not rebels.weak_dialog_text("Thuoc The Luc")


def test_all_legions_weak_tries_lower_level(monkeypatch):
    monkeypatch.setattr(rebels, "pred_win", lambda img: True)      # 08/12: du bao thang -> moi toi buoc Xuat chinh
    from types import SimpleNamespace
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: True)
    rc = {"legion_levels": {"1": 30, "2": 25}, "recommend": False}
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: True, wait_for=lambda n, timeout=0: n == "rebels/legion_title",
                          find=lambda *a, **k: None, shot=lambda: None, tap=lambda *a, **k: None,
                          save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                          march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})
    assert rebels.launch_rally(ctx, rc, {"lvmax": 30}, 25) == -1


def _plain_ctx(taps):
    from types import SimpleNamespace
    return SimpleNamespace(tap_tpl=lambda n, **k: taps.append(n) or True, wait_for=lambda n, timeout=0: n == "rebels/legion_title" and not taps.count("rebels/btn_march_out"),
                           find=lambda n, **k: n == "common/btn_to_city", shot=lambda: None,
                           tap=lambda x, y, wait=0: taps.append((x, y)),
                           save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                           march_sent=lambda: None, mem=None, dev=SimpleNamespace(idx=1), cfg={})


def test_plain_rally_no_tab_no_recommend(monkeypatch):
    """16/12 (chu du an): tap ket khong chon tab, khong bam de xuat - Xuat chinh ngay."""
    taps = []
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    assert rebels.launch_rally(_plain_ctx(taps), {}, {}, 25) == 1          # farm: khong legion_levels
    assert "gather/btn_recommended" not in taps and "play/btn_arena_recommend" not in taps
    assert not any(isinstance(t, tuple) for t in taps)


def test_plain_rally_main_recommends_no_tab(monkeypatch):
    """18/12 (chu du an): #1 (co legion_levels) bam lai 'Doi hinh de xuat' truoc Xuat chinh, van khong chon tab."""
    taps = []
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rc = {"legion_levels": {"1": 30, "2": 25}, "pick_tab": False}
    assert rebels.launch_rally(_plain_ctx(taps), rc, {}, 25) == 1
    i_rec = taps.index("play/btn_arena_recommend")
    assert i_rec < taps.index("rebels/btn_march_out")
    assert not any(isinstance(t, tuple) for t in taps)                     # khong cham tab


def test_plain_recommend_switch():
    assert rebels.plain_recommend({"legion_levels": {"1": 30}})
    assert not rebels.plain_recommend({})
    assert not rebels.plain_recommend({"legion_levels": {"1": 30}, "plain_recommend": False})
    assert rebels.plain_recommend({"plain_recommend": True})


def test_plain_rally_weak_lowers_level(monkeypatch):
    """Game bao khong du luc chien -> Huy, nho cap nay -> -1 (thang cap thu cap thap hon)."""
    taps = []
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: True)
    rec = {}
    assert rebels.launch_rally(_plain_ctx(taps), {}, rec, 30) == -1
    assert "30" in rec["fail"] and rebels.WEAK_CANCEL in taps


def test_pick_tab_auto_only_with_table():
    assert rebels.pick_tab({"legion_levels": {"1": 30}, "pick_tab": None}) and not rebels.pick_tab({"pick_tab": None})
    assert not rebels.pick_tab({"legion_levels": {"1": 30}, "pick_tab": False}) and rebels.pick_tab({"pick_tab": True})


def test_weak_level_back_after_one_hour():
    """18/12: #1 khoa cap 12 gio -> het cap de thu ca ngay; chon tab -> thu lai sau table_retry_min."""
    now = time.time()
    rc = {"levels": [30, 25], "legion_levels": {"1": 30, "2": 25}}
    rec = {"weak": {"1:30": now - 1800, "1:25": now - 1800, "2:25": now - 1800}, "fail": {"30": now - 60}}
    assert rebels.ladder_levels(rc, rec, 12, 4, now) == []
    assert rebels.ladder_levels(rc, rec, 12, 4, now + 1900) == [30, 25]


def test_legion1_away_falls_to_lower_level(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(rebels, "legion_power", lambda img: 69)            # tab trong / dang di
    rc = {"legion_levels": {"1": 30, "2": 25}}
    ctx = SimpleNamespace(tap_tpl=lambda n, **k: True, wait_for=lambda n, timeout=0: n == "rebels/legion_title",
                          find=lambda *a, **k: None, shot=lambda: None, tap=lambda *a, **k: None,
                          save_debug=lambda *a: None, back_out=lambda n=1: None, ensure_world=lambda: None,
                          mem=None, dev=SimpleNamespace(idx=1), cfg={})
    assert rebels.launch_rally(ctx, rc, {}, 30) == -1                      # con quan doan 2 cho Lv.25
    assert rebels.launch_rally(ctx, rc, {}, 25) == 0                       # het that


def test_label_tap_prefers_label_near_center():
    assert rebels.label_tap([(300, 480, 0.8), (460, 283, 0.9)], (270, 452)) == (300, 440)
    assert rebels.label_tap([(460, 283, 0.9)], (270, 452)) is None and rebels.label_tap([], (270, 452)) is None


def _hunt_ctx(world, calls):
    from types import SimpleNamespace
    return SimpleNamespace(cfg={}, v=SimpleNamespace(find_all=lambda *a, **k: []), shot=lambda: None,
                           find=lambda n, **k: world["on"], dev=SimpleNamespace(idx=1),
                           ensure_world=lambda: (calls.append("world"), world.update(on=True)))


def test_hunt_retries_search_after_empty_land(monkeypatch):
    from bot.modules import gather
    calls, world, res = [], {"on": True}, [-3, 1]
    monkeypatch.setattr(gather, "nudge_map", lambda ctx: calls.append("nudge"))
    monkeypatch.setattr(rebels, "_save_miss", lambda *a: None)
    monkeypatch.setattr(rebels, "search_target", lambda ctx, lv: calls.append("search") or (270, 452))
    monkeypatch.setattr(rebels, "try_target", lambda *a, **k: calls.append("tap") or res.pop(0))
    assert rebels.hunt_level(_hunt_ctx(world, calls), {"target_wait_s": 0}, {}, 30) == (1, (270, 452))
    assert calls == ["search", "tap", "world", "search", "nudge", "tap"]


def test_hunt_never_taps_outside_world(monkeypatch):
    """07:33 18/12: menu dong xong bot o THANH PHO ma van cham 4 lan."""
    from bot.modules import gather
    calls, world = [], {"on": True}
    monkeypatch.setattr(gather, "nudge_map", lambda ctx: None)
    monkeypatch.setattr(rebels, "_save_miss", lambda *a: None)
    monkeypatch.setattr(rebels, "search_target", lambda ctx, lv: (270, 452))
    monkeypatch.setattr(rebels, "try_target", lambda *a, **k: calls.append("tap") or world.update(on=False) or -2)
    assert rebels.hunt_level(_hunt_ctx(world, calls), {"miss_retries": 1, "target_wait_s": 0}, {}, 30)[0] == -2
    assert calls == ["tap", "world", "tap", "world"]


def test_wait_target_until_label_shows(monkeypatch):
    """18/12 21:43: ban do chua bay toi -> cho nhan Co giap roi moi cham."""
    from types import SimpleNamespace
    seen = [[], [(460, 283, 0.9)], [(315, 493, 0.9)]]
    monkeypatch.setattr(rebels.time, "sleep", lambda s: None)
    ctx = SimpleNamespace(shot=lambda: "img", v=SimpleNamespace(find_all=lambda *a, **k: seen.pop(0)))
    assert rebels.wait_target(ctx, (270, 452), 5) == ("img", (315, 453)) and not seen


def test_march_out_user_already_sent(monkeypatch):
    """19/12 00:04 #1: nut Xuat chinh khong con vi chu du an vua bam tay -> thay 'Dang tap ket' = da di."""
    from types import SimpleNamespace
    ctx = SimpleNamespace(cfg={}, shot=lambda: None, tap_tpl=lambda n, **k: False,
                          find=lambda n, **k: n == "common/btn_to_city")
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    assert rebels.march_out(ctx, {}, 25) == "sent"
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: False)
    assert rebels.march_out(ctx, {}, 25) == "none"


def test_legion1_tab_tapped_and_weaker_recommend_undone(monkeypatch):
    """19/12: vua mo man khong tab nao sang -> cham ca tab quan doan 1; de xuat yeu hon -> lay lai doi da luu."""
    powers, taps = [220_000_000, 91_000_000], []
    monkeypatch.setattr(rebels, "legion_power", lambda img: powers.pop(0))
    monkeypatch.setattr(rebels, "recommend", lambda ctx: taps.append("rec"))
    monkeypatch.setattr(rebels, "rally_started", lambda ctx: True)
    monkeypatch.setattr(rebels, "weak_dialog", lambda img: False)
    rc = {"legion_levels": {"1": 30, "2": 25}}
    assert rebels.launch_rally(_plain_ctx(taps), rc, {}, 30) == 1
    x1 = rebels.LEGION_TABS["1"]
    order = [t if isinstance(t, str) else t[0] for t in taps]
    assert order[-4:] == [x1, "rec", x1, "rebels/btn_march_out"]
