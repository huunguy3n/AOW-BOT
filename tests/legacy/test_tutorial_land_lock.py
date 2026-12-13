"""08/12 #9: ket che do xay tren dat chua mo khoa (anh that, local)."""
from pathlib import Path

import cv2
import pytest

from bot import vision
from bot.modules import tutorial as T

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "expand" / "i9_stuck_build_lock.jpg"


@pytest.fixture
def img():
    if not FIX.exists():
        pytest.skip("thieu anh that")
    return cv2.imread(str(FIX))


@pytest.fixture
def v():
    return vision.Vision(str(ROOT / "templates"))


@pytest.mark.parametrize("follow", [False, True])
def test_build_mode_on_locked_land_cancels_instead_of_waiting_forever(img, v, follow):
    state = {"follow": follow}
    first = T.decide(v, img, 0, state)
    second = T.decide(v, img, 1, state)
    assert first[0] == "wait"
    assert second[0] == "build_fail" and "mo khoa" in second[3]
    assert second[1] > 440 and second[2] > 820                    # nut X cua thanh duoi


def test_lock_bubble_tapped_after_leaving_build_mode(img, v):
    city = img.copy()
    city[730:] = (40, 70, 60)                                     # bo thanh xay + nut tick
    state = {}
    taps = [T.decide(v, city, 0, state) for _ in range(T.UNLOCK_TAPS + 1)]
    assert taps[0][3] == "mo khoa lanh tho" and abs(taps[0][1] - 271) <= 8 and abs(taps[0][2] - 499) <= 8
    assert taps[-1][3] != "mo khoa lanh tho"                      # khong bam mai 1 cho
