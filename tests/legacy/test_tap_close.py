"""09/12: popup "Bam de dong giao dien" -> bam ra cho khac."""
from types import SimpleNamespace

import cv2
import numpy as np

from bot import tap_close
from bot.vision import Vision


def _frame(panel=True):
    img = np.full((960, 540, 3), 120, np.uint8)
    if panel:
        img[300:500] = 40
    return img


def test_band_found_only_with_dark_panel():
    assert tap_close.panel_band(_frame(False)) is None
    y0, y1 = tap_close.panel_band(_frame())
    assert 295 <= y0 <= 310 and 490 <= y1 <= 505


def test_close_text_variants():
    assert tap_close.is_close_text("Bấm để đóng giao diện")
    assert tap_close.is_close_text("Bam de dong giao dien")
    assert not tap_close.is_close_text("Radar mở khóa cấp 1")


def test_find_taps_below_panel_only_when_text_read(monkeypatch):
    monkeypatch.setattr(tap_close.ocr, "text", lambda *a, **k: "Bấm để đóng giao diện")
    x, y = tap_close.find(_frame())
    assert x == 270 and 500 < y < 600
    monkeypatch.setattr(tap_close.ocr, "text", lambda *a, **k: "xx")
    assert tap_close.find(_frame()) is None
    assert tap_close.find(_frame(False)) is None


def test_reward_panel_without_text_taps_blank_below():
    v = SimpleNamespace(find=lambda img, name, th=0: (270, 150) if name == "common/msg_reward" else None)
    x, y = tap_close.reward_point(_frame(), v)
    assert x == 270 and 500 < y <= 810
    assert tap_close.reward_point(_frame(), SimpleNamespace(find=lambda *a, **k: None)) is None


def test_novice_join_popup_taps_confirm():
    v = Vision("templates")
    t = cv2.imread("templates/common/novice_join_title.png")
    b = cv2.imread("templates/common/novice_join_btn.png")
    img = np.full((960, 540, 3), 60, np.uint8)
    assert tap_close.novice_join_point(img, v) is None
    img[128:128 + t.shape[0], 108:108 + t.shape[1]] = t
    x, y = tap_close.novice_join_point(img, v)              # co tieu de, chua co nut -> diem du phong
    assert (x, y) == (274, 751)
    img[724:724 + b.shape[0], 204:204 + b.shape[1]] = b
    x, y = tap_close.novice_join_point(img, v)
    assert abs(x - 274) <= 6 and abs(y - 751) <= 6
