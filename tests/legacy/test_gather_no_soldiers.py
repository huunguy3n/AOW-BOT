"""20/12 (#6 hut tai nguyen): het linh -> dung ngay, khong tim lai 9 mo."""
import os

import cv2
import pytest

from bot import gather_rules, ocr
from bot.modules import gather

FX = os.path.join("tests", "fixtures", "gather_p3", "no_soldiers_i6.png")
TES = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def test_classify_no_soldiers():
    t = "Thua Chi huy, thanh pho cua ngai hien khong co binh linh kha d\nung, vui long den huan luyen!"
    assert gather_rules.classify_msg(t) == "no_troops"


@pytest.mark.ocr
@pytest.mark.skipif(not (os.path.exists(FX) and os.path.exists(TES)), reason="thieu anh fixture hoac Tesseract")
def test_no_soldiers_on_real_screen():
    ocr.init(TES)
    im = cv2.imread(FX)
    assert gather.no_soldiers(im)
    im[580:640] = 30
    assert not gather.no_soldiers(im)
