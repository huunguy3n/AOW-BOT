"""23/12: dong nhanh bang qua lien minh bang cach cham vung trong."""
from pathlib import Path

import cv2
import pytest

from bot.modules import alliance
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]


class Ctx:
    def __init__(self, popup):
        self.popup, self.taps, self.slow = popup, [], False

    def find(self, name):
        return None if self.popup else (270, 30)

    def tap(self, x, y, **k):
        self.taps.append((x, y))
        self.popup = False

    def dismiss_reward(self):
        self.slow = True


def test_taps_blank_only_while_popup():
    ctx = Ctx(True)
    alliance.close_gift_popup(ctx)
    assert ctx.taps == [alliance.GIFT_POPUP_BLANK] and not ctx.slow
    ctx = Ctx(False)
    alliance.close_gift_popup(ctx)
    assert ctx.taps == []


def test_real_popup_hides_gift_title():
    f = ROOT / "tests" / "fixtures" / "ally_gift_popup.png"
    if not f.exists():
        pytest.skip("anh chi co tren may chu du an")
    v = Vision(str(ROOT / "templates"))
    assert v.find(cv2.imread(str(f)), "ally/gift_title") is None
