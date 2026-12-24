"""Chu du an 19/12: nha chinh farm da toi gioi han (19) -> DUNG xay han, ke ca cong trinh phu; va cap nha chinh doc thieu
chu so (25 -> 2) khong duoc luu."""
import os
import types

import cv2
import numpy as np
import pytest

from bot import build, hqlevel, ocr, scheduler
from bot.memory import Memory
from bot.modules import construct, mainquest, observe, upgrade
from bot.runner import Runner

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures", "build_level")
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def cfg(cap=19):
    return {"build": {"hq_max_level": cap, "max_builders": 1}, "modules": {"upgrade": True}}


def ctx_of(tmp_path, hq, cap=19):
    m = Memory(str(tmp_path / "m.db"))
    if hq is not None:
        m.set_fact(2, "hq_level", hq)
    c = types.SimpleNamespace(mem=m, store=None, dev=types.SimpleNamespace(idx=2), cfg=cfg(cap), taps=[], _img=None)
    c.settle = c.shot = lambda *a, **k: np.zeros((960, 540, 3), np.uint8)
    c.ensure_city = c.skip_dialogs = lambda *a, **k: 0
    c.back_out = lambda *a, **k: 0
    c.tap = lambda *a, **k: c.taps.append(a)
    c.tap_tpl = lambda *a, **k: c.taps.append(a)
    return c


@pytest.mark.parametrize("hq,cap,done", [(19, 19, True), (25, 19, True), (18, 19, False), (None, 19, False),
                                         (30, 30, False)])     # tai khoan chinh 30: cong trinh phu van nang
def test_cap_done(hq, cap, done):
    assert build.cap_done(cfg(cap), hq) is done


@pytest.mark.parametrize("seen", ["build/btn_upgrade_icon", "build/btn_upgrade", "build/btn_jump"])
def test_no_upgrade_of_side_building_at_cap(tmp_path, monkeypatch, seen):
    c = ctx_of(tmp_path, 19)
    c.find = lambda n, **k: (300, 500, 1.0) if n == seen else None
    c.v = types.SimpleNamespace(find=lambda img, n, **k: (300, 500, 1.0) if n == seen else None, has=lambda *a: False)
    monkeypatch.setattr(build, "screen_level", lambda img: 12)
    monkeypatch.setattr(build.novice_popup, "confirm", lambda *a, **k: None)
    assert build.upgrade_here(c) == "hq_cap"
    assert c.taps == []


def test_steps_do_nothing_at_cap(tmp_path, monkeypatch):
    c = ctx_of(tmp_path, 25)
    monkeypatch.setattr(upgrade, "wrench_upgrades", lambda *a, **k: pytest.fail("khong duoc bam bong bong co le"))
    monkeypatch.setattr(construct, "roads", lambda *a: pytest.fail("khong duoc xay duong"))
    assert upgrade.run(c) == 0 and construct.run(c) == 0
    assert Runner._fill_builders(types.SimpleNamespace(), c, c.cfg, {"upgrade": True}, None, 9e12, "train", 1) == []


def test_main_quest_build_skipped_at_cap(tmp_path, monkeypatch):
    c = ctx_of(tmp_path, 19)
    c.v = types.SimpleNamespace(find=lambda *a, **k: (1, 1, 1.0))
    monkeypatch.setattr(mainquest, "read_banner", lambda *a, **k: "Tang cap 3 Xuong Thuc Pham len cap 12")
    monkeypatch.setattr(mainquest, "step", lambda *a: pytest.fail("khong duoc lam nhiem vu xay"))
    assert mainquest.run(c) == 0


def test_schedule_not_pulled_by_idle_builder_at_cap(tmp_path):
    m = Memory(str(tmp_path / "m.db"))
    m.set_fact(2, "builders_busy", 0)
    for hq, pulled in ((18, True), (19, False)):
        m.set_fact(2, "hq_level", hq)
        plans = [scheduler.plan_step(m, 2, s, scheduler.sched_cfg({}), 1e9, {}, cfg())
                 for s in ("upgrade", "construct", "mainquest", "quests")]
        assert all((p is not None) is pulled for p in plans)
        order = ["warday", "upgrade", "construct", "mainquest"]
        got = scheduler.with_build_steps(m, 2, ["warday"], order, order, cfg(), 1e9)
        assert (got != ["warday"]) is pulled


def test_hq_rechecked_once(tmp_path, monkeypatch):
    c = ctx_of(tmp_path, 2)
    calls = []

    def read(ctx, every_h):
        calls.append(every_h)
        ctx.mem.set_fact(2, "hq_level", 25)
        return 25
    monkeypatch.setattr(observe, "read_hq", read)
    hqlevel.check_hq_once(c)
    hqlevel.check_hq_once(c)
    assert calls == [0] and build.finished(c)


@pytest.mark.skipif(not os.path.isdir(FIX) or not os.path.exists(TESS), reason="anh / tesseract chi co local")
@pytest.mark.parametrize("lv", [7, 10, 25])
def test_level_read_on_real_screens(lv):
    ocr.init(TESS)
    assert build.screen_level(cv2.imread(os.path.join(FIX, f"lv{lv}.png"))) == lv


def test_lost_digit_is_not_trusted(monkeypatch):
    monkeypatch.setattr(build, "level_glyphs", lambda img: [(100, 5, 8, 14), (110, 5, 8, 14)])
    monkeypatch.setattr(ocr, "text", lambda *a, **k: "2")
    assert build.screen_level(None) is None
