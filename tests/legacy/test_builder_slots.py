"""24/12 (chu du an): so o tho xay tu doc tren bang "Tao doi ngu", mac dinh 1."""
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot import build, ocr
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
V = Vision(str(ROOT / "templates"))


def test_locked_second_slot_means_one():
    f = ROOT / "tests" / "fixtures" / "builders" / "one_slot.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    assert build.builder_slots(V, cv2.imread(str(f))) == 1


def test_other_screen_is_unknown():
    assert build.builder_slots(V, np.zeros((960, 540, 3), np.uint8)) is None


@pytest.mark.parametrize("seen,cfg_max,want", [(None, 1, 1), (2, 1, 2), (1, 2, 1), (None, 2, 2)])
def test_observed_slots_win_over_config(seen, cfg_max, want):
    mem = types.SimpleNamespace(fact=lambda i, k: seen if k == "builder_slots" else None)
    ctx = types.SimpleNamespace(cfg={"build": {"max_builders": cfg_max}}, dev=types.SimpleNamespace(idx=3), mem=mem)
    assert build.max_builders(ctx, 2) == want
