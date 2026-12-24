"""24/12 (chu du an): duong mui ten chay toi mo = co can cu khac dang hanh quan thu thap."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot.modules import gather

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def _img():
    f = FIX / "mine" / "march_line.png"
    if not f.exists():
        pytest.skip("anh chi co tren may chu du an")
    return cv2.imread(str(f))


def test_line_ends_at_mine():
    assert gather.march_line_to(_img(), (270, 452))


def test_neighbour_mine_is_not_the_target():
    assert not gather.march_line_to(_img(), (337, 503))


def test_line_passing_by_is_ignored():
    img = np.zeros((960, 540, 3), np.uint8)
    for y in range(300, 620, 11):
        cv2.rectangle(img, (268, y), (273, y + 5), (255, 190, 0), -1)
    assert not gather.march_line_to(img, (270, 452))


def test_plain_mine_has_no_line():
    f = FIX / "mapwait" / "ok_mine.png"
    if not f.exists():
        pytest.skip("anh chi co tren may chu du an")
    assert not gather.march_line_to(cv2.imread(str(f)), (270, 452))
