"""Hut tai nguyen farm (chu du an 03/12/2026): ham thuan + chan khien trong cua so + man "Tai nguyen" kieu moi."""
import os
import time
import types

import cv2
import pytest

from bot import ocr
from bot import resources as R
from bot.modules import defense, warday
from bot.modules import siphon as S
from bot.vision import Vision

V = Vision("templates", 0.82)
NEW_RES = "tests/fixtures/siphon/res_screen_tai_nguyen.png"


class Mem:
    def __init__(self, facts=None):
        self.f = dict(facts or {})

    def fact(self, idx, key, default=None):
        return self.f.get((idx, key), default)

    def set_fact(self, idx, key, value):
        self.f[(idx, key)] = value


def test_is_farm_never_main():
    # 05/12: khong con tuy chon 'farm' theo may - moi may tru tai khoan chinh
    assert S.is_farm({}, 2)
    assert not S.is_farm({}, 1)                                   # #1 = tai khoan chinh
    assert not S.is_farm({"siphon": {"main_idx": 3}}, 3)


def test_blocked_reason():
    cfg = {}
    assert S.blocked_reason(cfg, 2, False, "off") is None
    assert S.blocked_reason(cfg, 2, False, None) is None
    assert S.blocked_reason(cfg, 2, True, "off") == S.WARDAY
    assert S.blocked_reason(cfg, 2, False, "on") == S.SHIELDED
    assert S.blocked_reason(cfg, 1, False, "off") == S.NOT_FARM


class Store:
    def __init__(self):
        self.d = {}

    def inst(self, idx):
        return self.d.setdefault(idx, {})

    def update(self, idx, **kw):
        self.inst(idx).update(kw)


def test_global_button_start_stop_phases():
    st = Store()
    assert S.start(st, {}, [1, 2, 3]) == [2, 3]                  # tai khoan chinh bi bo
    assert S.phase(st, 2) == S.GO and S.phase(st, 1) is None
    S.set_phase(st, 3, S.OUT)
    assert S.start(st, {}, [3]) == []                            # dang hut thi khong dat lai
    assert S.stop(st, [1, 2, 3]) == [3]                          # go chua gui -> bo, out -> back
    assert S.phase(st, 2) is None and S.phase(st, 3) == S.BACK


def test_paused_only_out_and_not_war(monkeypatch):
    st = Store()
    S.set_phase(st, 2, S.OUT)
    S.set_phase(st, 3, S.BACK)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    assert S.paused(st, None, {}, 2) and not S.paused(st, None, {}, 3) and not S.paused(st, None, {}, 4)
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())   # ngay chien tranh: ghe lai, thu quan, giu khien
    assert not S.paused(st, None, {}, 2)


def test_suppress_shield_by_phase(monkeypatch):
    st = Store()
    S.set_phase(st, 2, S.OUT)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    ctx = types.SimpleNamespace(mem=None, store=st, dev=types.SimpleNamespace(idx=2), cfg={})
    assert S.suppress_shield(ctx)
    S.set_phase(st, 2, S.BACK)
    assert not S.suppress_shield(ctx)


def test_maybe_recall_back_and_war(monkeypatch):
    st, calls = Store(), []
    monkeypatch.setattr(S, "recall", lambda ctx: calls.append(1) or 3)
    monkeypatch.setattr(S, "in_game", lambda ctx: True)
    ctx = types.SimpleNamespace(mem=Mem(), store=st, dev=types.SimpleNamespace(idx=2), cfg={},
                                ensure_city=lambda: None)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    S.set_phase(st, 2, S.OUT)
    assert S.maybe_recall(ctx) == 0 and S.phase(st, 2) == S.OUT   # dang hut: khong thu
    S.set_phase(st, 2, S.BACK)
    assert S.maybe_recall(ctx) == 3 and S.phase(st, 2) is None
    S.set_phase(st, 2, S.OUT)
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())
    assert S.maybe_recall(ctx) == 3 and S.phase(st, 2) is None


def test_parse_count():
    assert S.parse_count("3  /445") == (3, 445)
    assert S.parse_count("1,200/1,200") == (1200, 1200)
    assert S.parse_count("abc") is None


def test_camp_targets_first_is_offset_and_unique():
    t = S.camp_targets((213, 330), [0, -10], 8)
    assert t[0] == (213, 320)
    assert len(t) == 8 and len(set(t)) == 8
    assert all(max(abs(x - 213), abs(y - 320)) <= 1 for x, y in t)
    assert (213, 330) not in S.camp_targets((213, 330), [0, -1], 9)   # khong bao gio la o can cu


def test_solve_pan_roundtrip():
    jac = [[0.02, -0.015], [0.018, 0.021]]            # o doi / px (ban do cheo)
    px = S.solve_pan(jac, (0, -10))
    dx = jac[0][0] * px[0] + jac[0][1] * px[1]
    dy = jac[1][0] * px[0] + jac[1][1] * px[1]
    assert abs(dx) < 1e-9 and abs(dy + 10) < 1e-9
    assert S.solve_pan([[0, 0], [0, 0]], (1, 1)) is None


def test_plausible_jac():
    assert S.plausible_jac([[-0.01875, 0.0], [0.0, 0.01875]])
    assert not S.plausible_jac([[-0.01875, 0.0], [3.125, -3.1125]])     # live #2 03/12: doc nham nhan trai
    assert not S.plausible_jac([[0, 0], [0, 0]])


def _ctx(mem, idx=2, cfg=None):
    return types.SimpleNamespace(mem=mem, dev=types.SimpleNamespace(idx=idx), cfg=cfg or {})


def test_active_and_suppress(monkeypatch):
    now = time.time()
    mem = Mem({(2, S.WINDOW_KEY): now + 600})
    assert S.active(mem, 2, now) and not S.active(mem, 3, now)
    assert not S.active(Mem({(2, S.WINDOW_KEY): now - 1}), 2, now)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    assert S.suppress_shield(_ctx(mem), now)
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())   # ngay chien tranh: khien van uu tien
    assert not S.suppress_shield(_ctx(mem), now)


def test_defense_skips_shield_in_window(monkeypatch):
    calls = []
    monkeypatch.setattr(S, "suppress_shield", lambda ctx, now=None: True)
    monkeypatch.setattr(defense, "attack_shield", lambda ctx: calls.append("shield") or "shielded")
    from bot.modules import warday
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)   # khong phu thuoc hom nay co phai thu 7
    ctx = _ctx(Mem())
    ctx.cfg = {"defense": {}}
    assert defense.run(ctx, detected=True) == "siphon" and not calls
    assert defense.run(ctx, force=True) != "siphon"        # bam tay "Bat khien" tren web van bat


@pytest.mark.skipif(not os.path.exists(NEW_RES), reason="anh fixture chi co local")
def test_new_resource_screen_title_and_rows():
    img = cv2.imread(NEW_RES)
    got = R.find_title(img, V)
    assert got and got[1] == R.STORAGE_ROI2
    rows = R.find_list(img, V)
    assert rows == sorted(rows, key=lambda p: p[1]) and len(rows) == 2     # 10K x9, 30K x11; hang kim cuong bo
    assert all(not R.forbidden(img, V, *p) for p in rows)
    assert R.forbidden(img, V, 463, 420)                                    # nut teal 25 kim cuong


def test_items_row_never_shop():
    rows = [(453, "Thu thap tai nguyen"), (527, "Gui Quan doi de tim kiem Thuc pham"),
            (600, "Ding dao cu(Ton kho:1.1M)"), (673, "Mua 6 Tiem")]
    assert S.items_row(rows) == 600
    assert S.items_row([(673, "Mua o Tiem dao cu")]) is None
    assert S.items_row([(453, "Thu thap tai nguyen")]) is None


PANELS = {"tests/fixtures/siphon/food_panel.png": 600, "tests/fixtures/siphon/food_panel5.png": 637}


@pytest.mark.parametrize("path,want", PANELS.items())
def test_food_panel_picks_items_row(path, want):
    if not os.path.exists(path):
        pytest.skip("anh fixture chi co local")
    if not ocr.init("C:/Program Files/Tesseract-OCR/tesseract.exe"):
        pytest.skip("thieu Tesseract")
    img = cv2.imread(path)
    dx, dy, w, h = S.PANEL_TEXT
    ys = S.go_buttons(img)
    texts = [(r, ocr.text(img, (dx, r + dy, w, h), scale=2, psm=6)) for r in ys]
    y = S.items_row(texts)
    assert y is not None and abs(y - want) <= 6, (ys, texts)


def test_recall_due():
    assert S.recall_due(1, False, None)            # het cua so hut
    assert S.recall_due(1, True, "on")             # can cu co khien (live #2 03/12: khien bat, quan van o ngoai)
    assert not S.recall_due(1, True, "off")        # cua so con mo, chua khien -> de quan cho #1 danh
    assert not S.recall_due(0, False, "on")


def test_garrison_rows():
    labels = [(187, "Dang d\ufffdn tra -"), (230, "*% Dang thu thap"), (273, "Dang tr\ufffd va :")]
    assert S.garrison_rows(labels) == [187]


GARRISON = "tests/fixtures/siphon/world_garrison.png"


@pytest.mark.skipif(not os.path.exists(GARRISON), reason="anh fixture chi co local")
def test_garrison_row_on_real_frame():
    if not ocr.init("C:/Program Files/Tesseract-OCR/tesseract.exe"):
        pytest.skip("thieu Tesseract")
    img = cv2.imread(GARRISON)
    dx, dy, w, h = S.MARCH_LABEL
    ys = [S.MARCH_ROW_Y0 + k * S.MARCH_ROW_DY for k in range(S.MARCH_ROWS)]
    assert S.garrison_rows([(y, ocr.text(img, (dx, y + dy, w, h), scale=3, psm=7)) for y in ys]) == [187]


def test_default_offset_is_up_on_screen():
    # live #2 03/12: Y-10 nam DUOI can cu tren man; "len 10 o" = Y+10
    assert S.DEFAULTS["offset"] == [0, 10]
    assert S.camp_targets((218, 336), S.DEFAULTS["offset"], 1) == [(218, 346)]


class _RStore(Store):
    def cfg_for(self, base, idx=None):
        return {"schedule": {}, "modules": {}}


def test_runner_skips_out_and_queues_selected(monkeypatch):
    from bot import runner as R
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    st = _RStore()
    r = types.SimpleNamespace(base_cfg={"instances": {0: {}, 1: {}, 2: {}, 3: {}}}, store=st, mem=None, queued=[])
    r._main_off = lambda i: R.Runner._main_off(r, i)
    r._release_main = lambda: None
    assert R.Runner._auto_ids(r) == [0, 1, 2, 3]
    S.set_phase(st, 2, S.OUT)
    # may dang hut tam dung vong lap; 14/12: tai khoan chinh #1 cung bo (chu du an tu dang nhap bang dien thoai)
    assert R.Runner._auto_ids(r) == [0, 3]
    r.run_many = lambda ids: r.queued.extend(ids)
    assert R.Runner.siphon_start(r, [1, 3]) == [3] and r.queued == [3]
    assert R.Runner.siphon_stop(r) == [2] and S.phase(st, 2) == S.BACK and S.phase(st, 3) is None


def test_game_not_open_keeps_phase_and_retries(monkeypatch):
    # 05/12 live #0 #2: game khong mo (man hinh chinh LDPlayer) -> truoc day het trang thai, nut 6 -> 4 may
    st = Store()
    monkeypatch.setattr(S, "in_game", lambda ctx: False)
    ctx = types.SimpleNamespace(mem=Mem(), store=st, dev=types.SimpleNamespace(idx=2), cfg={})
    S.set_phase(st, 2, S.GO)
    for k in range(S.GO_TRIES - 1):
        assert S.run(ctx)["result"] == S.ERROR and S.phase(st, 2) == S.GO
    S.run(ctx)
    assert S.phase(st, 2) is None                                # het so lan thu -> bo (web bao loi)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    S.set_phase(st, 2, S.BACK)
    assert S.maybe_recall(types.SimpleNamespace(mem=Mem(), store=st, dev=types.SimpleNamespace(idx=2), cfg={})) == 0
    assert S.phase(st, 2) == S.BACK                              # thu quan: game khong vao duoc -> giu back


def test_runner_visits_pending_siphon_first():
    from bot import runner as R
    st = _RStore()
    S.set_phase(st, 2, S.GO)
    S.set_phase(st, 3, S.BACK)
    S.set_phase(st, 4, S.OUT)
    r = types.SimpleNamespace(base_cfg={"instances": {0: {}, 2: {}, 3: {}, 4: {}}}, store=st, _busy={3: 1}, queue=[])
    assert R.Runner._siphon_due(r) == [2]                       # 3 dang ban, 4 dang hut (cho bam thu quan)


def test_camp_plan_several_directions():
    # 05/12 live #3: Y+10 nam tren song -> thu huong phai / trai / duoi
    p = S.camp_plan((216, 336), [[0, 10], [10, 0], [-10, 0], [0, -10]], 36)
    assert p[0] == (0, (216, 346)) and len(p) == 36
    assert {k for k, _ in p} == {0, 1, 2, 3}
    assert (1, (226, 336)) in p and (216, 336) not in [t for _, t in p]


def test_config_has_offsets():
    import yaml
    with open("config.yaml", encoding="utf-8") as f:
        c = yaml.safe_load(f)["siphon"]
    assert c["offsets"][0] == c["offset"] and c["max_tiles"] >= 18 and "farm" not in c


def test_need_back_never_on_bare_map():
    """05/12: ban do tran khong menu -> KHONG Back (Back = "Roi tro choi?")."""
    from bot.modules import siphon
    assert siphon.need_back(menu_open=True, at_home=True) is True
    assert siphon.need_back(menu_open=False, at_home=True) is False
    assert siphon.need_back(menu_open=False, at_home=False) is True


def test_close_skips_back_when_menu_gone(monkeypatch):
    from bot.modules import siphon
    calls = []

    class _V:
        def find(self, img, name):
            return None

    class _Dev:
        def back(self):
            calls.append("back")

        def tap(self, x, y):
            calls.append("tap")

    class _C:
        v, dev = _V(), _Dev()

        def shot(self):
            return "img"

        def is_home(self, img=None):
            return True

    monkeypatch.setattr(siphon.map_menu, "find_buttons", lambda img, v, *a: {})
    assert siphon._close(_C()) is False and calls == []
    monkeypatch.setattr(siphon.map_menu, "find_buttons", lambda img, v, *a: {"menu_occupy": (380, 465)})
    monkeypatch.setattr(siphon.time, "sleep", lambda s: None)
    assert siphon._close(_C()) is True and calls == ["back"]


def test_near_and_clamp_pan():
    """05/12 #2: OCR doc Y 336 thanh ~3400 -> khong tin, moi vong keo toi da max_drag_px."""
    from bot.modules import siphon
    assert siphon.near((218, 346), (218, 336), 40)
    assert not siphon.near((218, 3400), (218, 336), 40)
    assert not siphon.near(None, (1, 1), 40)
    assert siphon.near((5, 5), None, 40)
    px = siphon.clamp_pan((-100.0, 160000.0), 640)
    assert abs(px[1] - 640) < 1e-6 and abs(px[0]) < 1
    assert siphon.clamp_pan((10, -20), 640) == (10, -20)


def _run_ctx(st):
    return types.SimpleNamespace(mem=Mem(), store=st, dev=types.SimpleNamespace(idx=2),
                                 cfg={"siphon": {"use_bag": False, "spend_gems": False}}, ensure_city=lambda: None,
                                 march_full=lambda: False)


@pytest.mark.parametrize("legions,shield", [(2, "on"), (0, "off"), (3, "off")])
def test_run_shielded_or_zero_still_out(monkeypatch, legions, shield):
    """07/12: can cu co khien van hut; gui 0 quan doan van giu 'out' -> bot khong tu bat khien."""
    st = Store()
    monkeypatch.setattr(S, "in_game", lambda ctx: True)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    monkeypatch.setattr(warday, "screen_shield", lambda ctx: (shield, None))
    monkeypatch.setattr(S, "read_base", lambda ctx: (214, 336))
    monkeypatch.setattr(S, "send_out", lambda ctx, base: legions)
    S.set_phase(st, 2, S.GO)
    r = S.run(_run_ctx(st))
    assert r["legions"] == legions and S.phase(st, 2) == S.OUT


def test_send_out_gathers_all_legions(monkeypatch):
    from bot.modules import gather
    seen = {}

    def fake_run(ctx):
        seen["no_reserve"] = ctx.no_reserve
        return 3

    monkeypatch.setattr(gather, "run", fake_run)
    monkeypatch.setattr(S, "camp", lambda ctx, base: pytest.fail("da gui thu thap - khong cam trai"))
    ctx = _run_ctx(Store())
    assert S.send_out(ctx, (1, 1)) == 3 and seen["no_reserve"] is True and ctx.no_reserve is False


def test_send_out_no_camp_by_default(monkeypatch):
    """11/12: gui thu thap duoc 0 quan doan thi thoi, KHONG cam trai du phong (camp_fallback mac dinh tat)."""
    from bot.modules import gather
    monkeypatch.setattr(gather, "run", lambda ctx: 0)
    monkeypatch.setattr(S, "camp", lambda ctx, base: 1)
    assert S.send_out(_run_ctx(Store()), (1, 1)) == 0


def test_send_out_camp_fallback_opt_in(monkeypatch):
    from bot.modules import gather
    monkeypatch.setattr(gather, "run", lambda ctx: 0)
    monkeypatch.setattr(S, "camp", lambda ctx, base: 1)
    ctx = _run_ctx(Store())
    ctx.cfg = {**getattr(ctx, "cfg", {}), "siphon": {"mode": "gather", "camp_fallback": True}}
    assert S.send_out(ctx, (1, 1)) == 1


def test_no_reserve_flag_zero_reserve():
    from bot.modules import gather
    ctx = types.SimpleNamespace(no_reserve=True, cfg={}, mem=Mem(), dev=types.SimpleNamespace(idx=2))
    assert gather.rebels_reserve(ctx) == 0


def test_resend_due_after_interval(monkeypatch):
    """07/12 ("Yes, revisit"): may out duoc ghe lai moi resend_min phut de gui lai quan thu thap da ve."""
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    st, now = Store(), 10_000.0
    S.set_phase(st, 2, S.OUT)
    st.update(2, **{S.SENT_KEY: now - 30 * 60})
    assert not S.resend_due(st, None, {}, 2, now)                # moi gui 30 phut
    st.update(2, **{S.SENT_KEY: now - 61 * 60})
    assert S.resend_due(st, None, {}, 2, now)
    assert not S.resend_due(st, None, {"siphon": {"resend_min": 0}}, 2, now)   # tat
    S.set_phase(st, 2, S.GO)
    assert not S.resend_due(st, None, {}, 2, now)                # chi may out
    S.set_phase(st, 2, S.OUT)
    st.update(2, **{S.SENT_KEY: 0})
    monkeypatch.setattr(warday, "window", lambda *a, **k: (0, 1))
    assert not S.resend_due(st, None, {}, 2, now)                # ngay chien tranh: maybe_recall lo


def test_runner_queues_out_for_resend(monkeypatch):
    from bot import runner as R
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    st = _RStore()
    S.set_phase(st, 4, S.OUT)
    st.update(4, **{S.SENT_KEY: time.time() - 2 * 3600})
    r = types.SimpleNamespace(base_cfg={"instances": {0: {}, 4: {}}}, store=st, _busy={}, queue=[])
    assert R.Runner._siphon_due(r) == [4]
    assert R.Runner._siphon_due(r) == []                         # da danh dau lan ghe -> khong xep lai lien tuc


def test_resend_keeps_out_and_sends(monkeypatch):
    from bot.modules import gather
    monkeypatch.setattr(S, "in_game", lambda ctx: True)
    monkeypatch.setattr(gather, "run", lambda ctx: 2)
    st = Store()
    S.set_phase(st, 2, S.OUT)
    ctx = _run_ctx(st)
    assert S.resend(ctx) == 2 and S.phase(st, 2) == S.OUT
    assert st.inst(2)["siphon_last"]["resend_n"] == 2 and ctx.no_reserve is False
    ctx.march_full = lambda: True
    assert S.resend(ctx) == 0 and S.phase(st, 2) == S.OUT       # hanh quan day -> khong gui


def test_gather_mode_never_reads_base(monkeypatch):
    """20/12: chi gui thu thap -> khong cham o dat doc toa do (menu "Chiem linh"); chua biet toa do van gui quan."""
    from bot.modules import gather
    assert not S.needs_base({}) and S.needs_base({"siphon": {"mode": "camp"}})
    assert S.needs_base({"siphon": {"camp_fallback": True}})
    monkeypatch.setattr(S, "in_game", lambda ctx: True)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    monkeypatch.setattr(warday, "screen_shield", lambda ctx: ("off", None))
    monkeypatch.setattr(S, "read_base", lambda ctx: pytest.fail("khong duoc cham ban do"))
    monkeypatch.setattr(gather, "run", lambda ctx: 2)
    st = Store()
    S.set_phase(st, 2, S.GO)
    r = S.run(_run_ctx(st))
    assert r["result"] == S.OK and r["legions"] == 2 and r["base"] is None and S.phase(st, 2) == S.OUT
