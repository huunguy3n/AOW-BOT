"""06/12: nut "Kich hoat" trang bi doc quyen OCR doc rong -> nhan theo mau xanh ngoc + cham do (anh that #6)."""
import os

import cv2
import pytest

from bot.modules import notify

FX = os.path.join(os.path.dirname(__file__), "..", "fixtures", "hero")


def _img(name):
    p = os.path.join(FX, name)
    if not os.path.exists(p):
        pytest.skip("thieu anh fixture")
    return cv2.imread(p)


def test_activate_button_found_on_panel():
    p = notify.activate_button(_img("activate_i6.png"))
    assert p and abs(p[0] - 269) < 20 and abs(p[1] - 727) < 20


def test_activate_button_not_on_equip_tab():
    assert notify.activate_button(_img("equip_tab_i6.png")) is None


def test_activate_button_needs_dot():
    img = _img("activate_i6.png")
    assert notify.activate_button(img, dots=[]) is None
