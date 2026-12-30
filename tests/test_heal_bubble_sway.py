"""Bong bong chua tri DUNG DUA qua lai (chu du an 03/12): mau thang + nguong 0,8 truot tren #1 nhieu ngay
(diem 0,56-0,77) -> mau trung vi nhieu khung (build/heal_bubble@median) + xoay nhieu goc."""
import os
import sys

import cv2
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from bot.modules import heal  # noqa: E402
from bot.vision import Vision  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "heal")
V = Vision(os.path.join(ROOT, "templates"))


def _img(name):
    p = os.path.join(FIX, name)
    if not os.path.exists(p):
        pytest.skip("thieu fixture " + name)
    return cv2.imread(p)


@pytest.mark.parametrize("name, xy", [
    ("sway_i1.png", (159, 516)), ("sway_i1b.png", (158, 257)), ("sway_i1c.png", (164, 515)),
    ("upright_i3.png", (120, 415)),
])
def test_bubble_found_on_swaying_frames(name, xy):
    b = heal.find_bubble(V, _img(name))
    assert b, heal.bubble_score(V, _img(name))
    assert abs(b[0] - xy[0]) <= 8 and abs(b[1] - xy[1]) <= 8


def test_no_bubble_on_blank_city():
    img = np.full((960, 540, 3), 90, np.uint8)
    assert heal.find_bubble(V, img) is None


def test_rotated_templates_cover_sway():
    t = V.load(heal.BUBBLE_TPL)
    assert t is not None
    assert len(heal._rotated(t)) == len(heal.BUBBLE_ANGLES)
    assert min(heal.BUBBLE_ANGLES) <= -16 and max(heal.BUBBLE_ANGLES) >= 16


def test_live_retries_frames(monkeypatch):
    blank = np.full((960, 540, 3), 90, np.uint8)
    good = _img("upright_i3.png")

    class C:
        v = V
        shots = [blank, good]  # noqa: RUF012

        def shot(self):
            return self.shots.pop(0)

    monkeypatch.setattr(heal.time, "sleep", lambda s: None)
    assert heal.find_bubble_live(C(), blank)
