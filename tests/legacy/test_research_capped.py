"""Chu du an 2026-11-29: node "Khuyen khich" (San luong vang I) can "So Cong Nghe Cap 8" (X do + nut do "Nhay") -> bot
bam "Nghien cuu", nut van con -> coi la thieu tai nguyen -> nghi 1-6 h. Dung: lui ve node cu, het thi doi tab."""
import os
import types

import cv2
import numpy as np
import pytest

from bot.modules import research as R
from bot.vision import Vision

FX = "tests/fixtures/research/node_capped_lab.png"


@pytest.mark.skipif(not os.path.exists(FX), reason="thieu anh fixture (chi local)")
def test_lab_capped_real_screen():
    img = cv2.imread(FX)
    assert R.lab_capped(img, 491)
    clean = img.copy()
    clean[530:620, 330:540] = (40, 40, 40)                  # bo dong dieu kien do
    assert not R.lab_capped(clean, 491)


def test_lab_capped_ignores_hollow_box_and_small_x():
    img = np.full((960, 540, 3), 40, np.uint8)
    cv2.rectangle(img, (410, 540), (520, 590), (0, 0, 220), 2)       # khung khoanh rong
    cv2.line(img, (380, 560), (395, 575), (0, 0, 220), 3)            # dau X nho
    assert not R.lab_capped(img, 491)
    cv2.rectangle(img, (430, 550), (515, 580), (40, 40, 180), -1)    # nut do dac "Nhay"
    assert R.lab_capped(img, 491)


def test_node_capped_does_not_tap(monkeypatch):
    taps = []
    ctx = types.SimpleNamespace(settle=lambda: "img", v=types.SimpleNamespace(find=lambda *a, **k: None),
                                tap=lambda *a, **k: taps.append(a))
    monkeypatch.setattr("bot.tplneed.has", lambda *a, **k: False)
    monkeypatch.setattr(R, "start_buttons", lambda ctx, img: [(389, 491, "tpl")])
    monkeypatch.setattr(R, "lab_capped", lambda img, y: True)
    assert R.node(ctx) == "capped" and taps == []


def test_capped_node_skipped_long_and_not_counted(monkeypatch):
    """Cay Phat trien: vang 0/3 (cham moc) -> bo; cac node cu 2/3, 1/3 van duoc thu."""
    tried, res = [], iter(["capped", "capped", "capped", "started"])
    mem = types.SimpleNamespace(fact=lambda i, k: None, set_fact=lambda i, k, v: None)
    ctx = types.SimpleNamespace(mem=mem, dev=types.SimpleNamespace(idx=6, swipe=lambda *a: None),
                                shot=lambda: None, tap=lambda *a, **k: None, back_out=lambda n=1: None)
    cands = [(300, 220, 2, 3), (180, 480, 2, 3), (300, 480, 1, 3), (420, 480, 1, 3), (300, 750, 0, 3)]
    monkeypatch.setattr(R, "on_tree", lambda ctx: True)
    monkeypatch.setattr(R, "badges", lambda img: cands)
    monkeypatch.setattr(R, "node", lambda ctx: (tried.append(1), next(res))[1])
    monkeypatch.setattr(R, "clear_nores", lambda ctx: None)
    monkeypatch.setattr(R, "close_node", lambda ctx: True)
    assert R.pick_and_start(ctx, {"branch_order": [0], "max_nodes_per_run": 3}) == 1
    assert len(tried) == 4                      # 3 node cham moc khong tinh vao tran 3 lan thu


def test_capped_branch_moves_to_next_tab(monkeypatch):
    """Chu du an 2026-11-30: Phat trien cham moc -> sang Dao tao, khong cuon het nhanh Phat trien."""
    taps, swipes, res = [], [], iter(["capped", "capped", "started"])
    mem = types.SimpleNamespace(fact=lambda i, k: None, set_fact=lambda i, k, v: None)
    ctx = types.SimpleNamespace(mem=mem, dev=types.SimpleNamespace(idx=2, swipe=lambda *a: swipes.append(a)),
                                shot=lambda: None, tap=lambda x, y, **k: taps.append((x, y)))
    monkeypatch.setattr(R, "on_tree", lambda ctx: True)
    monkeypatch.setattr(R, "badges", lambda img: [(200, 500, 1, 3), (340, 500, 1, 3), (470, 500, 1, 3)])
    monkeypatch.setattr(R, "node", lambda ctx: next(res))
    monkeypatch.setattr(R, "clear_nores", lambda ctx: None)
    monkeypatch.setattr(R, "close_node", lambda ctx: True)
    assert R.pick_and_start(ctx, {"branch_order": [0, 1], "capped_per_branch": 2}) == 1
    assert (270, 82) in taps and not swipes     # da bam tab Dao tao


@pytest.mark.skipif(not os.path.exists(FX), reason="thieu anh fixture (chi local)")
def test_close_node_taps_x_not_dimmed_back_arrow():
    """Anh that: bang node dang mo, btn_back van khop mui ten mo -> phai bam nut X cua bang."""
    v = Vision("templates")
    panel = cv2.imread(FX)
    assert v.find(panel, "common/btn_back")     # nguyen nhan loi: mui ten mo van khop
    shots, tapped = [panel, cv2.imread("tests/fixtures/research/tree_dev_capped.png")], []

    def tap_first(names, img=None, **k):
        for n in names:
            if v.find(img, n):
                tapped.append(n)
                return n

    ctx = types.SimpleNamespace(v=v, shot=lambda: shots.pop(0), tap_first=tap_first)
    assert R.close_node(ctx)
    assert tapped == ["common/btn_close"]
