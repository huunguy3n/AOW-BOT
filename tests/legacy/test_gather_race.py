"""31/12: dua thu thap thu 2 tuan SVS - quan doan roi mo trong 0h - 0h20 UTC, doi may bay vang truoc luot gui canh gio, xin buff truoc khi quan ve."""
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot import gather_race as G
from bot import planes as P

T0 = 1_799_020_800.0


class Mem:
    def __init__(self, **f):
        self.f = f

    def fact(self, i, k, d=None):
        return self.f.get(k, d)

    def set_fact(self, i, k, v):
        self.f[k] = v

    def query(self, *a):
        return []


def cfg(**race):
    return {"gather_race": {"every": "weekly", **race}, "main_accounts": [1], "schedule": {"parallel": 1}, "chat": {"hello": True},
            "gather": {"mine_caps": {"metal": [40000, 80000, 160000, 320000, 560000, 800000, 1040000, 1320000],
                                     "alloy": [None, None, 10000, 20000, 35000, 50000, 65000, 82500]}}}


def ctx(idx=1, mem=None, **race):
    return types.SimpleNamespace(mem=mem or Mem(), cfg=cfg(**race), dev=types.SimpleNamespace(idx=idx),
                                 store=types.SimpleNamespace(inst=lambda i: {"marches": []}), step_limit=None)


@pytest.fixture(autouse=True)
def fixed_trip(monkeypatch):
    secs = {"metal": 12_500, "alloy": 16_000}
    monkeypatch.setattr(G, "_trip", lambda c, t, lv, *a: G.D.Trip(secs[t] * lv / 8, 300))
    monkeypatch.setattr(G.scheduler, "war_days", lambda *a: [T0 + 5 * 86400])


ORDER = [("alloy", 8), ("metal", 8), ("metal", 1)]


def test_legions_are_timed_to_leave_the_mine_after_midnight():
    c = ctx()
    assert G.arrange(c, ORDER, lambda *k: True, T0 - 12_500) == [("metal", 8)]          # dao xong 0h + 5 phut
    assert G.arrange(c, ORDER, lambda *k: True, T0 - 16_000)[0] == ("alloy", 8)
    c = ctx()
    assert G.arrange(c, ORDER, lambda *k: True, T0 - 13_500) == [] and c._race["hold"] == T0 + 360 - 12_800


def test_alliance_mine_waits_only_for_mains():
    c = ctx()
    G_time, G.time = G.time, Clock(T0 - 3600)
    try:
        assert G.keep_free(c) and not G.keep_free(ctx(idx=2))
    finally:
        G.time = G_time


def test_new_plane_adds_margin_until_measured_again():
    m = Mem(**{P.CHANGED: {"at": 5, "same": ["2"]}})
    assert P.unsure(m, 1, "1") and not P.unsure(m, 1, "2") and not P.unsure(Mem(), 1, "1")
    m.query = lambda *a: [(2,)]
    assert not P.unsure(m, 1, "1")


def test_race_day_orders_by_points_and_normal_days_are_untouched():
    c = ctx(every="svs")
    assert G.arrange(c, ORDER, lambda *k: True, T0 + 5)[0] == ("metal", 8)
    assert G.arrange(c, ORDER, lambda *k: True, T0 + 2 * 86400) == ORDER
    assert G.arrange(ctx(enabled=False), ORDER, lambda *k: True, T0 + 5) == ORDER


def test_siphon_is_never_touched():
    c = ctx()
    c.no_reserve = True
    assert G.arrange(c, ORDER, lambda *k: True, T0 - 13_500) == ORDER


def test_hold_is_booked_and_planes_get_time_before_it():
    c, at = ctx(), T0 + 360 - 12_800
    G.arrange(c, ORDER, lambda *k: True, T0 - 13_500)
    G.after_run(c, True)
    assert c.mem.f[G.HOLD] == at and c._race is None
    assert G.holding(c.mem, 1, c.cfg, T0 - 13_500) == at - 150 - 15 * 60      # chua doi may bay -> vao som hon
    c.mem.f[P.STATE] = {"t0": T0, "bad": 0, "at": 0}
    assert G.holding(c.mem, 1, c.cfg, T0 - 13_500) == at - 150


def test_main_visit_times_and_farms_wait():
    m, k = Mem(), cfg()
    assert G.visit_at(m, 1, k, T0 - 3600) == T0 - 900 and G.visit_at(m, 2, k, T0 - 3600) is None
    assert G.waiting_mains(m, [1, 2], lambda i: k, T0 - 2500) == set()
    assert G.waiting_mains(m, [1, 2], lambda i: k, T0 - 2300) == {1}
    m.f[G.DONE] = T0
    assert G.waiting_mains(m, [1, 2], lambda i: k, T0 + 60) == set()


def test_runner_keeps_one_machine_free_for_the_main_account(monkeypatch):
    from types import SimpleNamespace as NS

    from bot.runner import Runner
    monkeypatch.setattr(G, "waiting_mains", lambda *a: {1})
    r = NS(store=NS(cfg_for=lambda *a: {}), base_cfg={}, mem=None, _auto_ids=lambda: [1, 2, 3], _busy={3: 1}, _parallel=lambda: 2)
    farm, main = NS(idx=2), NS(idx=1)
    assert Runner._keep_for_mains(r, [farm], T0) == [] and Runner._keep_for_mains(r, [farm, main], T0) == [main]
    r._busy = {}
    assert Runner._keep_for_mains(r, [farm], T0) == [farm]             # con may thu 2 trong cho tai khoan chinh
    r._busy = {1: 1}
    assert Runner._keep_for_mains(r, [farm], T0) == [farm]             # tai khoan chinh da vao game


def test_empty_visits_do_not_delay_the_race_visit(monkeypatch):
    """01/01: giu nhip gian 60 phut sau cac luot rong -> #1 vao 07:05, xin buff muon."""
    import time

    from bot import scheduler as S
    from bot.memory import Memory
    m, now = Memory(":memory:"), time.time()
    monkeypatch.setattr(S, "last_visit_end", lambda *a: now - 1800)
    monkeypatch.setattr(S, "visit_gap_s", lambda *a: 3600)
    monkeypatch.setattr(S, "plan_step", lambda *a: None)
    monkeypatch.setattr(G, "visit_at", lambda *a: now - 5)
    v = S.decide_one(m, 1, ["gather"], {"gather": True}, cfg(), now)
    assert v.at <= now and S.RACE in v.why


def test_farm_never_holds_a_machine_around_the_start(monkeypatch):
    c = ctx(idx=2)
    live(c, monkeypatch, Clock(T0 - 200), [], lambda x: [])
    monkeypatch.setattr(G, "session", lambda *a: 1 / 0)
    assert G.guard(c) is False


def test_buff_is_asked_once_before_the_first_return():
    m, k = Mem(**{G.DONE: T0}), cfg()
    back = T0 + 13_000
    assert G.ask_at(m, 1, k, T0 + 600, back) == back - 180 - 150
    assert G.ask_at(m, 2, k, T0 + 600, back) is None
    assert G.ask_at(m, 1, {**k, "chat": {"hello": False}}, T0 + 600, back) is None
    m.f[G.ASKED] = T0
    assert G.ask_at(m, 1, k, T0 + 600, back) is None


class Clock:
    """Dong ho gia: sleep day gio di."""
    def __init__(self, now):
        self.now = now

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def strftime(self, *a):
        return "--:--"

    localtime = staticmethod(lambda *a: None)


def live(c, monkeypatch, clk, log, rows):
    monkeypatch.setattr(G, "time", clk)
    c.ensure_world = c.ensure_city = lambda: None
    c.wd_reset = lambda *a: None
    c.shot = lambda: None
    c.find = lambda *a, **k: True
    monkeypatch.setattr(G, "rows_of", rows)
    monkeypatch.setattr(G, "stock", lambda *a: None)
    from bot.modules import gather
    monkeypatch.setattr(gather, "run", lambda x: log.append(("send", clk.now - T0)) or 5)


def test_planes_are_changed_before_the_timed_send(monkeypatch):
    at = T0 - 12_440
    clk, log = Clock(at - 900), []
    c = ctx(mem=Mem(**{G.HOLD: at}))
    live(c, monkeypatch, clk, log, lambda x: [])
    monkeypatch.setattr(G.planes, "visit", lambda *a: log.append(("planes", clk.now - at)) or clk.sleep(240))
    assert G.visit_start(c) == 5
    assert log[0] == ("planes", -900) and log[1][0] == "send" and 0 <= log[1][1] + 12_440 < 2


def test_session_asks_buff_then_resends(monkeypatch):
    clk, log = Clock(T0 - 280), []
    leave, home = T0 + 300, T0 + 600
    c = ctx()

    def rows(x):
        now = clk.now
        if any(k == "send" and t >= 600 for k, t, *_ in log):
            return [G.D.Row("gathering", 12_000, 300)]
        if now < leave:
            return [G.D.Row("gathering", leave - now, 300)]
        return [G.D.Row("returning", home - now, 300)] if now < home else []
    live(c, monkeypatch, clk, log, rows)
    monkeypatch.setattr(G, "where", lambda x: (32, (468, 476)))
    monkeypatch.setattr(G, "ask", lambda x, arrive, base: log.append(("ask", clk.now - T0, arrive - T0)) or clk.sleep(13)
                        or sum(k[0] == "ask" for k in log) == 2)       # lan dau hong -> thu lai ngay
    assert G.session(c, T0) == 1
    asks = [x for x in log if x[0] == "ask"]
    assert len(asks) == 2 and asks[1][1] < 440 and 420 <= asks[0][1] < 425 and asks[0][2] == 600
    assert any(k == "send" and 600 <= t < 620 for k, t, *_ in log) and c.mem.f[G.DONE] == T0 == c.mem.f[G.ASKED]


def test_plane_names_and_buttons():
    assert P.is_want("may bay van tai hac.", "van tai") and P.is_want("may bay van tal hae", "van tai")
    assert not P.is_want("may bay chien dau hac ung", "van tai") and not P.is_want("", "van tai")
    assert [P.button_kind(t) for t in ("da chon", "chon", "cai tao may bay chien dau", "d1250000", "cai tao may 2500", "mo khoa", "")] == \
        ["on", "choose", "choose", "no", "no", "no", "no"]


def test_plane_on_the_legion_screen_is_told_by_colour():
    img = np.full((960, 540, 3), (120, 90, 80), np.uint8)
    assert P.on_legion(img) == "other"
    plus = img.copy()
    plus[170:200, 90:110] = (60, 230, 60)
    assert P.on_legion(plus) == "none"
    img[180:230, 60:150] = (70, 150, 170)                # than may bay vang
    assert P.on_legion(img) == "want"
    m = Mem(**{P.SEEN: {"1": ["other", 100], "2": ["want", 100], "3": ["none", 100]}})
    assert P.legions(m, 1, 200, "other") == ["1"] and P.legions(m, 1, 200, "want", "none") == ["2", "3"]


def test_planes_due():
    c, now = {"planes": True, "planes_want": "van tai", "planes_min": 15}, T0 - 7200
    m = Mem()
    assert P.due(m, 1, c, T0, now, 3) is None and P.due(m, 1, c, T0, now, 0) == "prepare"
    m.f[G.HOLD] = now + 600                              # sap toi gio gui canh gio: doi ca khi con quan o ngoai
    assert P.due(m, 1, c, T0, now, 3) == "prepare" and P.due(m, 1, c, T0, now - 600, 3) is None
    m.f[P.LOCKED], m.f["hq_level"] = {"hq": 11}, 11          # farm chua mo khoa may bay vang -> khong mat 3 phut tim
    assert P.due(m, 1, c, T0, now, 0) is None
    m.f["hq_level"] = 12
    assert P.due(m, 1, c, T0, now, 0) == "prepare"
    m.f[P.STATE] = {"t0": T0, "bad": 0, "at": now - 9999}
    assert P.due(m, 1, c, T0, now, 0) is None and P.due(m, 1, c, None, now, 0) is None
    m.f[P.OLD] = {"a0": "may bay chien dau hac ung"}
    assert P.due(m, 1, c, None, now, 3) == "restore"


IMG = Path("logs/inv/maxxx/m0.png")


@pytest.mark.skipif(not (IMG.exists() and Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").exists()), reason="thieu anh / Tesseract")
def test_reads_real_screens():
    from bot import ocr
    ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    remodel, base = cv2.imread(str(IMG)), cv2.imread("logs/inv/maxxx/m1.png")
    assert P.is_remodel(remodel) and not P.is_base(remodel) and P.is_base(base) and not P.is_remodel(base)
    assert P.is_want(P.model_name(remodel), "hac ung") and P.button_kind(P._read(remodel, P.BTN)) == "on"
    assert P.is_want(P._read(base, P.NAME), "hac ung") and not P.is_want(P._read(base, P.NAME), "van tai")


def test_rehearsal_race_and_its_retry():
    now = G.calendar.timegm((2027, 1, 1, 0, 0, 0))
    c = cfg(every="svs", test_at=["2027-01-01 00:00", "2027-01-01 12:00"])
    m = Mem()
    assert G.race(m, 1, c, now - 9 * 3600) == now and G.day(m, 1, c, now + 60) == now
    retry = now + 12 * 3600
    assert G.race(m, 1, c, now + 1800) is None                     # lan 1 con dang chay do
    later = now + 3600
    assert G.race(m, 1, c, later) == retry and G.day(m, 1, c, later) is None and G.day(m, 1, c, retry + 60) == retry
    m.f[G.RESULT] = {"t0": now, "on_time": 4, "legions": 5, "asked": True}
    assert G.race(m, 1, c, later) is None and G.day(m, 1, c, later) == now
    m.f[G.RESULT] = {"t0": now, "on_time": 3, "legions": 5, "asked": True}
    assert G.race(m, 1, c, later) == retry
    assert G.race(m, 1, cfg(every="svs"), now - 3600) is None      # khong dat gio gia lap -> khong dua


def test_slow_input_clear_is_not_a_failed_send(monkeypatch):
    """01/01 #1: cau da gui ma o nhap xoa cham -> khong duoc bao hong (thu lai = xin buff 2 lan)."""
    from bot.modules import chat
    left = {"n": 3}

    def box(img, btn):
        left["n"] -= 1
        return "xin buff" if left["n"] > 0 else ""
    monkeypatch.setattr(chat, "time", types.SimpleNamespace(sleep=lambda s: None))
    monkeypatch.setattr(chat, "send_button", lambda i: types.SimpleNamespace(x=480, y=920, w=70))
    monkeypatch.setattr(chat, "input_bar", lambda i: False)
    monkeypatch.setattr(chat, "typed", box)
    monkeypatch.setattr(chat, "matches", lambda got, text: got == text)
    c = types.SimpleNamespace(shot=lambda: None, tap=lambda *a, **k: None, save_debug=lambda *a: None,
                              cfg={"ldplayer": {"ldconsole": ""}}, dev=types.SimpleNamespace(type_text=lambda *a: None))
    assert chat.send(c, "xin buff") == (True, "")
    left["n"] = 99
    assert chat.send(c, "xin buff")[0] is False
