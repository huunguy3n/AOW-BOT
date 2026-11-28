"""Chu du an 27/11: bang benh vien - bam nut "Hoi phuc" (nut xanh ngoc 2 dong: chu + dong ho). Doc ca nut ra rong nen
bot khong bao gio chua thuong binh."""
import cv2
import numpy as np
import pytest

from bot import buttons, ocr
from bot.modules import heal

TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
FIX = "tests/fixtures/heal/"          # khung that, khong co trong git


def _panel():
    """3 nut day bang: Chon tat ca (xanh duong), Hoi phuc ngay (xanh duong), Hoi phuc (xanh ngoc)."""
    img = np.full((960, 540, 3), (48, 40, 34), np.uint8)
    for x, hue in ((14, 97), (190, 98), (366, 86)):
        col = cv2.cvtColor(np.uint8([[[hue, 255, 130]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
        cv2.rectangle(img, (x, 883), (x + 158, 931), col, -1)
    return img


@pytest.mark.parametrize("top, want", [("Hoi phuc", [446]), ("H6i phuc", [446]), ("Hoi phuc ngay", []), ("Dong", [])])
def test_reads_title_line_of_teal_button_only(monkeypatch, top, want):
    def text(img, roi, *a, **k):
        x, _, _, h = roi
        if h > 30:                      # doc ca nut 2 dong -> rong (nhu Tesseract that)
            return ""
        return top if x > 360 else "Hoi phuc ngay"
    monkeypatch.setattr(ocr, "text", text)
    got = heal.heal_buttons(_panel())
    assert len(got) == len(want) and all(abs(b.x - x) <= 4 for b, x in zip(got, want, strict=True)), got
    assert all(b.kind == buttons.CLAIM for b in got)


@pytest.mark.parametrize("name", ["panel_i0", "panel_i5"])
def test_real_hospital_panel(name):
    img = cv2.imread(FIX + name + ".png")
    if img is None or not ocr.init(TESS):
        pytest.skip("khong co anh fixture hoac Tesseract")
    got = heal.heal_buttons(img)
    assert len(got) == 1 and abs(got[0].x - 446) <= 6 and abs(got[0].y - 907) <= 6, got
