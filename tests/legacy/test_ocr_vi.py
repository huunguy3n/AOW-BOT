import os

import numpy as np
import pytest

from bot import ocr


def test_bo_dau():
    assert ocr.strip_marks("Miễn phí · Đấu trường 5") == "Mien phi · Dau truong 5"


def test_chu_dung_goi_viet_so_dung_eng(monkeypatch):
    pytesseract = pytest.importorskip("pytesseract")
    seen = []
    monkeypatch.setattr(pytesseract, "image_to_string", lambda img, config="": seen.append(config) or "Tạo đội")
    monkeypatch.setattr(ocr.tessapi, "read", lambda *a, **k: None)      # duong cu (tesseract.exe)
    monkeypatch.setattr(ocr, "_ok", True)
    monkeypatch.setattr(ocr, "_vi", "E:/x/tessdata")
    img = np.zeros((40, 100, 3), np.uint8)
    assert ocr.text(img, (0, 0, 100, 40), vi=True) == "Tao doi"
    assert "-l vie" in seen[-1]
    ocr.text(img, (0, 0, 100, 40), "0123456789", vi=True)
    assert "vie" not in seen[-1]
    ocr.text(img, (0, 0, 100, 40))
    assert "vie" not in seen[-1]


def test_thieu_goi_thi_ve_eng(tmp_path):
    assert ocr.vi_dir(str(tmp_path)) is None
    if " " not in str(tmp_path):
        open(os.path.join(tmp_path, "vie.traineddata"), "wb").close()
        assert ocr.vi_dir(str(tmp_path))


def _bar(s):
    import cv2
    img = np.full((30, 80, 3), 30, np.uint8)
    cv2.putText(img, s, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 1, cv2.LINE_AA)
    return img


def test_tim_dau_cham_va_lam_tron(monkeypatch):
    assert ocr.decimal_dot(_bar("1.5M"), (0, 0, 80, 30))
    assert not ocr.decimal_dot(_bar("15M"), (0, 0, 80, 30))
    monkeypatch.setattr(ocr, "text", lambda *a, **k: "15M")
    assert ocr.short_amount(_bar("1.5M"), (0, 0, 80, 30)) == 1_500_000
    assert ocr.short_amount(_bar("15M"), (0, 0, 80, 30)) == 15_000_000
    assert ocr.amount("4.1M") == 4_100_000
