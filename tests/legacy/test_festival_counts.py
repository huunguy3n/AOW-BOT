"""23/12: so xuc xac "41" va so bong tuyet "29" tren anh that tung doc rong -> khong tung / nem 1-2 qua roi bo."""
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import mission

FIX = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.ocr
@pytest.mark.parametrize("name,read,want", [("snow_count_29", mission.snow_count, 29),
                                            ("snow_count_5", mission.snow_count, 5),
                                            ("dice_count_41", mission.dice_count, 41),
                                            ("dice_count_8", mission.dice_count, 8),
                                            ("snow_count_7", mission.snow_count, 7)])
def test_counter_on_real_frame(name, read, want):
    img = cv2.imread(str(FIX / f"{name}.png"))
    if img is None:
        pytest.skip("anh fixture chi co local")
    if not ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe"):
        pytest.skip("khong co Tesseract")
    assert read(img) == want
