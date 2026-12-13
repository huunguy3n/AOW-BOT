"""Chu du an 08/12: mo theo CAP roi toi loai; tab quan doan co tuong; dong ho khung Hanh quan va tren mo."""
import os

import cv2
import numpy as np
import pytest

from bot import gather_rules, ocr
from bot.modules import gather, observe

TESS = "C:/Program Files/Tesseract-OCR/tesseract.exe"


def fx(name):
    p = os.path.join("tests", "fixtures", name)
    if not os.path.exists(p):
        pytest.skip("anh fixture chi co tren may")
    return cv2.imread(p)


def test_search_order_level_before_type():
    got = gather_rules.search_order(["alloy", "metal", "food"], {"alloy": 8, "metal": 8, "food": 7}, 7)
    assert got == [("alloy", 8), ("metal", 8), ("alloy", 7), ("metal", 7), ("food", 7)]
    assert gather_rules.search_order(["alloy"], {}, 1) == []


def test_parse_clock_wants_full_time():
    assert ocr.parse_clock("02:07:22") == 7642
    assert ocr.parse_clock("0004:00") == 240
    for bad in ("7:22", "200:06:55", "00:61:00", ""):
        assert ocr.parse_clock(bad) is None
    assert ocr.vote_clock(lambda c: "00:00:05" if c == 1 else "", cfgs=(1, 2, 3)) is None   # 1 phieu: khong tin
    assert ocr.vote_clock(lambda c: "00:00:05", cfgs=(1, 2, 3)) == 5


def test_has_heroes_on_real_screens():
    assert not gather.has_heroes(fx("legion_empty_i1.png"))
    assert gather.has_heroes(fx("rebels_rally_legion_i1.png"))


def test_dim_march_panel_reads_hours():
    if not os.path.exists(TESS) or not ocr.init(TESS):
        pytest.skip("khong co Tesseract")
    rows = ocr.marches(fx("march_dim_hours_i1.png"), 3)
    assert [r["remaining"] for r in rows] == [7642, 7609, 7568]


def test_mine_timer_owner_picture():
    if not os.path.exists(TESS) or not ocr.init(TESS):
        pytest.skip("khong co Tesseract")
    crop = fx("mine_gather_timer_owner.png")
    img = np.zeros((960, 540, 3), np.uint8)
    img[340:340 + crop.shape[0], 175:175 + crop.shape[1]] = crop      # mo ~ giua man (270, 452)
    assert observe.mine_timer(img) == 3 * 3600 + 27 * 60 + 6
