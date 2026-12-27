"""27/12 (chu du an, 2 anh bang nap tien): chi duoc bam X, moi cu cham khac bi chan."""
import os
import types

import cv2
import numpy as np
import pytest

from bot import ocr, pay_popup
from bot.ctx import Ctx
from bot.vision import Vision

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
FIX = os.path.join(ROOT, "tests", "fixtures", "pay")
CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
need = pytest.mark.skipif(not (os.path.isdir(FIX) and os.path.exists(CMD)), reason="thieu anh fixture / Tesseract")
CITY = np.zeros((960, 540, 3), np.uint8)


@pytest.mark.parametrize("text,ok", [("₫500000", True), ("arnnnnn d500000", True), ("đ1.250.000", True), ("$4.99", True),
                                     ("dung dao cu 4800", False), ("nhan", False), ("10 lan 2500", False), ("", False)])
def test_is_price(text, ok):
    assert pay_popup.is_price(text) is ok


@pytest.fixture
def vis():
    ocr.init(CMD)
    return Vision(os.path.join(ROOT, "templates"))


def make(vis, frames):
    taps = []

    def tap(x, y):
        taps.append((x, y))
        if len(frames) > 1:
            frames.pop(0)
    dev = types.SimpleNamespace(idx=9, act_seq=0, tap=tap, screencap=lambda **k: frames[0])
    c = Ctx(dev, vis, {"speed": {"reuse_frame_s": 0}, "screen": {"width": 540, "height": 960}})
    c.wd_enabled = False
    return c, taps


@need
@pytest.mark.parametrize("name,kind", [("buy_christmas", "buy"), ("pay_method", "pay")])
def test_found_and_only_x_tapped(vis, monkeypatch, name, kind):
    monkeypatch.setattr(pay_popup.time, "sleep", lambda s: None)
    img = cv2.imread(os.path.join(FIX, name + ".png"))
    k, x = pay_popup.find(img, vis)
    assert k == kind and x[0] > 480
    c, taps = make(vis, [img, CITY])
    assert c.blocked_tap(273, 778, img) and taps == [x]           # dinh bam nut gia tien -> chan, bam X


@need
def test_closed_on_next_frame_after_tap(vis, monkeypatch):
    monkeypatch.setattr(pay_popup.time, "sleep", lambda s: None)
    pay, buy = (cv2.imread(os.path.join(FIX, f)) for f in ("pay_method.png", "buy_christmas.png"))
    c, taps = make(vis, [pay, buy, CITY])                         # dong bang thanh toan -> con bang goi -> dong tiep
    c._tapped(465, 398)
    assert c.shot() is CITY and len(taps) == 2
    assert not c.blocked_tap(100, 100, CITY)
