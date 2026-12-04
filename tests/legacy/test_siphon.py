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
    assert not S.is_farm({}, 2)
    assert S.is_farm({"siphon": {"farm": True}}, 2)
    assert not S.is_farm({"siphon": {"farm": True}}, 1)          # #1 = tai khoan chinh
    assert not S.is_farm({"siphon": {"farm": True, "main_idx": 3}}, 3)


def test_blocked_reason():
    cfg = {"siphon": {"farm": True}}
    assert S.blocked_reason(cfg, 2, False, "off") is None
    assert S.blocked_reason(cfg, 2, False, None) is None
    assert S.blocked_reason(cfg, 2, True, "off") == S.WARDAY
    assert S.blocked_reason(cfg, 2, False, "on") == S.SHIELDED
    assert S.blocked_reason({}, 2, False, "off") == S.NOT_FARM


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
