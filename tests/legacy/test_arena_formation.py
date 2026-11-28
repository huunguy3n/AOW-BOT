"""Chu du an 2026-11-28: Dau truong nhac "Vui long bo tri doi hinh Dau truong truoc" + chu V chi nut "Doi hinh"."""
import os

import cv2
import pytest

from bot import ocr
from bot.modules import play
from bot.vision import Vision

IMG = os.path.join("tests", "fixtures", "arena", "formation_tip.png")
TESS = "C:/Program Files/Tesseract-OCR/tesseract.exe"


@pytest.mark.skipif(not (os.path.exists(IMG) and os.path.exists(TESS)), reason="thieu anh fixture / Tesseract")
def test_real_tip_detected_and_formation_button_tapped(monkeypatch):
    ocr.init(TESS)
    img = cv2.imread(IMG)
    taps = []

    class Ctx:
        v = Vision("templates", 0.82)

        def shot(self):
            return img

        def tap(self, x, y, **k):
            taps.append((x, y))

        def tap_tpl(self, *a, **k):
            return False

        def find(self, name, **k):
            return (1, 1) if name == "play/arena_title" else None

        def back_out(self, n=1):
            pass
    monkeypatch.setattr("bot.build.inv_capture", lambda c, t: None)
    play.arena_formation(Ctx())
    assert taps and taps[0] == play.ARENA_FORMATION_BTN
