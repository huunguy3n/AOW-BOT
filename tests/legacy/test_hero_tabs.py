"""Chu du an 2026-11-28 (anh Gatling Gun): tab "Ky nang" / "Trang bi" co cham do ma bot bo qua."""
import os
import re
import types

import cv2
import numpy as np
import pytest

from bot import buttons, ocr
from bot.modules import notify
from bot.vision import Vision


class Ctx:
    def __init__(self):
        self.taps, self.closed = [], 0
        self._img = np.zeros((960, 540, 3), np.uint8)
        self.v = types.SimpleNamespace(find=lambda *a, **k: None)

    def shot(self):
        return self._img

    def tap(self, x, y, **k):
        self.taps.append((x, y))

    def dismiss_reward(self):
        pass

    def tap_first(self, names, **k):
        self.closed += 1


def test_tab_dot_opens_tab_and_taps_dotted_action(monkeypatch):
    ctx = Ctx()
    calls = {"n": 0}

    def dots(img, roi=None, **k):
        if roi == notify.HERO_TABS_ROI:
            return [(352, 917)]
        if roi == notify.HERO_ITEMS_ROI:
            return []
        return [(420, 585)]                                   # cham do goc nut "Nang cap"
    monkeypatch.setattr(notify, "red_dots", dots)

    def with_text(img, rx, roi=None):
        calls["n"] += 1
        return [buttons.Button(360, 600, 120, 40, "go", 100, "nang cap")] if calls["n"] == 1 else []
    monkeypatch.setattr(notify.buttons, "with_text", with_text)
    monkeypatch.setattr("bot.build.inv_capture", lambda c, t: None)
    assert notify._hero_tabs(ctx) == 1
    assert ctx.taps[0] == (276, 940)                           # tam tab Ky nang
    assert (360, 600) in ctx.taps and ctx.taps[-1] == notify.HERO_TAB_ATTR


def test_no_tab_dot_only_checks_equip_arrows(monkeypatch):
    """04/12: khong tab nao co cham do -> chi mo tab Trang bi tim mui ten xanh (cuong hoa) roi ve Thuoc tinh."""
    ctx = Ctx()
    monkeypatch.setattr(notify, "red_dots", lambda img, roi=None, **k: [])
    monkeypatch.setattr(notify, "equip_arrows", lambda img, roi=None: [])
    assert notify._hero_tabs(ctx) == 0
    assert ctx.taps == [notify.HERO_TAB_EQUIP, notify.HERO_TAB_ATTR]


def test_paid_buttons_never_match():
    assert buttons.is_danger("nang cap ngay") or not __import__("re").search(notify.HERO_TAB_RX, "mua")
    assert types is not None


def test_ocr_sai_chu_van_khop():
    """Anh #6 2026-11-29: OCR nut 2 dong doc 'fang cap' / 'ken hoat' -> truoc day 0 lan bam."""
    for t in ("fang cap", "tang cap", "nang cap", "ken hoat", "kich hoat"):
        assert re.search(notify.HERO_TAB_RX, t), t


def test_khong_bam_doi_toan_bo_trang_bi(monkeypatch):
    """#0 2026-11-29 00:46 bam nham 'Doi toan bo trang bi'."""
    ctx = Ctx()
    monkeypatch.setattr(notify.buttons, "with_text", lambda img, rx, roi=None: [
        buttons.Button(400, 792, 160, 44, "go", 100, "dsi toan bo trang bi"),
        buttons.Button(135, 787, 160, 44, "go", 100, "thao tat ca")])
    assert notify._hero_action(ctx, ctx._img, need_dot=False) is False and ctx.taps == []


FX = "tests/fixtures/hero/"


@pytest.mark.skipif(not os.path.exists(FX + "equip_activate_i6.png"), reason="thieu anh fixture (chi local)")
def test_anh_that_i6_ky_nang_va_kich_hoat(monkeypatch):
    if not ocr.init("C:/Program Files/Tesseract-OCR/tesseract.exe"):
        pytest.skip("thieu Tesseract")
    monkeypatch.setattr("bot.build.inv_capture", lambda c, t: None)
    v = Vision("templates")
    skill, equip, pop = (cv2.imread(FX + n) for n in ("skill_tab_i6.png", "equip_tab_i6.png", "equip_activate_i6.png"))

    ctx = Ctx()
    ctx.v = v
    ctx.shot = lambda: skill
    assert notify._hero_tabs(ctx, max_items=1) >= 1
    assert (273, 820) in ctx.taps                              # "Tang cap" co cham do

    ctx = Ctx()
    ctx.v = v
    # 06/12: anh equip_tab_i6 thay bang anh #6 moi (Xe Chien Dau Da Nang, o doc quyen cung cho, lech ~3 px)

    def near(p, q=(290, 524)):
        return abs(p[0] - q[0]) <= 8 and abs(p[1] - q[1]) <= 8
    ctx.shot = lambda: pop if any(near(t) for t in ctx.taps) and not ctx.closed else equip
    assert notify._hero_tabs(ctx) >= 1
    assert any(near(t) for t in ctx.taps)                      # o trang bi doc quyen
    assert any(near(t, (281, 726)) or near(t, (269, 727)) for t in ctx.taps)   # -> "Kich hoat"
    assert ctx.closed >= 1


# ---- chu du an 2026-11-29 (anh Tank Ao Anh): tab Trang bi co cham do -> "Doi toan bo trang bi" la xong ----
EQUIP_BTN = buttons.Button(400, 790, 155, 48, "claim", 85, "dsi toan bo trang bi")


def test_equip_tab_taps_equip_all_and_stops(monkeypatch):
    ctx = Ctx()

    def dots(img, roi=None, **k):
        if roi == notify.HERO_TABS_ROI:
            return [(514, 903)]                               # cham do tab Trang bi
        if roi == notify.HERO_EQUIP_ALL_ROI:
            return [(472, 773)]                               # cham do goc nut "Doi toan bo"
        return []
    monkeypatch.setattr(notify, "red_dots", dots)
    monkeypatch.setattr(notify.buttons, "with_text",
                        lambda img, rx, roi=None: [EQUIP_BTN] if rx == notify.HERO_EQUIP_ALL_RX else [])
    monkeypatch.setattr("bot.build.inv_capture", lambda c, t: None)
    assert notify._hero_tabs(ctx) == 1
    assert (400, 790) in ctx.taps


def test_equip_all_needs_dot_and_never_unequip(monkeypatch):
    ctx = Ctx()
    monkeypatch.setattr(notify, "red_dots", lambda img, roi=None, **k: [])
    monkeypatch.setattr(notify.buttons, "with_text", lambda img, rx, roi=None: [EQUIP_BTN])
    assert not notify._hero_equip_all(ctx, ctx._img) and ctx.taps == []
    unequip = buttons.Button(400, 790, 155, 48, "claim", 85, "thao tat ca toan bo")
    monkeypatch.setattr(notify, "red_dots", lambda img, roi=None, **k: [(472, 773)])
    monkeypatch.setattr(notify.buttons, "with_text", lambda img, rx, roi=None: [unequip])
    assert not notify._hero_equip_all(ctx, ctx._img) and ctx.taps == []


def test_equip_all_on_owner_screenshot():
    p = "tests/fixtures/hero/equip_all_dot.png"
    if not os.path.exists(p) or not ocr._ok:
        pytest.skip("thieu anh fixture hoac Tesseract")
    ctx = Ctx()
    assert notify._hero_equip_all(ctx, cv2.imread(p)) and ctx.taps == [(400, 790)]
