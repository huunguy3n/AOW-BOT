import glob

import cv2
import pytest

from bot import intel_pins
from bot.vision import Vision

IMG = glob.glob(r"C:/Users/huung/AppData/Local/Temp/claude/0223e151d6a3c63b/97e7e806-709e-492d-b4dd-646d5f447634/images/3.png")


@pytest.mark.skipif(not IMG, reason="khong co anh chu du an")
def test_locked_crate_dropped_normal_kept():
    im = cv2.imread(IMG[0])
    if im is None or im.shape[:2] != (432, 413):
        pytest.skip("anh khac")
    pins = intel_pins.find_pins(im, Vision("templates"))
    pos = {(p.icon, p.color) for p in pins}
    assert not any(abs(p.x - 158) < 10 and abs(p.y - 173) < 10 for p in pins)   # hop khoa
    assert any(abs(p.x - 341) < 10 and abs(p.y - 100) < 10 for p in pins)       # hop vang thuong
    assert ("skull", "gold") in pos


def test_locked_needs_crate_hsv():
    import numpy as np
    assert not intel_pins.locked_crate(np.zeros((10, 10, 3), np.uint8), 5, 5)
