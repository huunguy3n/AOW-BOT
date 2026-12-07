"""06/12: man Su menh dang bang ghep hinh "nghe thuat chi huy" -> cham manh co cham do."""
import os

import cv2
import pytest

from bot.badges import red_dots
from bot.modules import mission


def test_puzzle_taps_pure():
    taps = mission.puzzle_taps([(270, 347), (168, 507), (600, 10), (500, 400)])
    assert taps[0] == (231, 376) and (129, 536) in taps
    assert (475, 425) in taps                 # ruong cot phai co cham do
    assert all(mission.tap_ok("puzzle", *p) for p in taps)


def test_puzzle_never_taps_outside():
    assert not mission.tap_ok("puzzle", 270, 200)     # tieu de / icon su kien
    assert not mission.tap_ok("puzzle", 50, 900)      # vat pham duoi trai


def test_puzzle_owner_image():
    p = "tests/fixtures/mission/puzzle_owner.png"
    if not os.path.exists(p):
        pytest.skip("thieu anh fixture")
    taps = mission.puzzle_taps(red_dots(cv2.imread(p), (60, 300, 480, 600)))
    assert len(taps) == 8
