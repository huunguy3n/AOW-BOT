"""Chu du an 02/12: cong trinh chiem dung 2x2 o (cho trong tinh theo kich thuoc co dinh); o dat DO cung phai nhan ra
de keo sang cho khac; quet vien thanh pho 2 vong (phien quan o goc tuong ngoai vong 1)."""
import os

import cv2
import numpy as np
import pytest

from bot import build
from bot.modules import construct, expand

FX = "tests/fixtures/construct"


def _img(name):
    p = os.path.join(FX, name)
    if not os.path.exists(p):
        pytest.skip("anh fixture chi co local")
    return cv2.imread(p)


@pytest.mark.parametrize("name,kind", [("red_arrows_i2.png", "bad"), ("red_edge_i5.png", "bad"),
                                       ("green_owner_i2.png", "ok")])
def test_footprint_seen(name, kind):
    fp = construct.footprint(_img(name))
    assert fp and fp[0] == kind
    if kind == "bad":                         # khung o do = 2x2 co dinh quanh tam khoi do
        assert fp[3][2:] == (construct.FOOT_W, construct.FOOT_H)


def test_card_tooltip_is_not_a_footprint():
    # the khong keo duoc (bang 'Yeu cau' chu do) -> van la nofp, khong keo nham
    assert construct.footprint(_img("card_tooltip_i5.png")) is None


def test_red_footprint_gets_a_spot():
    img = _img("red_arrows_i2.png")
    assert construct.free_spot(img, construct.footprint(img)[3]) is not None


def test_spot_size_ignores_dragged_box():
    # khung o dang keo phinh to (mui ten / cat mep) khong duoc lam cho trong doi lon hon 2x2
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = (60, 120, 110)                           # nen den
    hsv_grass = np.uint8([[[34, 160, 110]]])
    grass = cv2.cvtColor(hsv_grass, cv2.COLOR_HSV2BGR)[0, 0]
    img[400:520, 200:340] = grass                     # 1 cho co vua 2x2
    small = construct.free_spot(img, (0, 0, 10, 10))
    big = construct.free_spot(img, (0, 0, 300, 200))
    assert small is not None and big == small


def test_ring_positions_two_rings():
    pos = expand.ring_positions(2)
    assert pos[:8] == list(build.PAN_RING)
    assert pos[8:] == [(2 * x, 2 * y) for x, y in build.PAN_RING]


class Dev:
    def __init__(self):
        self.swipes = []

    def swipe(self, x1, y1, x2, y2, ms):
        self.swipes.append((x2 - x1, y2 - y1))


def test_pan_chunks_stay_on_screen():
    ctx = type("C", (), {})()
    ctx.dev = Dev()
    expand.pan(ctx, -3, 2)
    assert all(abs(dx) <= expand.PAN_DX and abs(dy) <= expand.PAN_DY for dx, dy in ctx.dev.swipes)
    assert sum(dx for dx, _ in ctx.dev.swipes) == -3 * expand.PAN_DX
    assert sum(dy for _, dy in ctx.dev.swipes) == 2 * expand.PAN_DY


def test_owner_frame_rebel_found():
    from bot.vision import Vision
    g = expand.find_rebel(Vision("templates", 0.82), _img("expand_rebel_i2.png"))
    assert g and abs(g.x - 344) < 15 and abs(g.y - 366) < 15     # cho chu du an da cham
