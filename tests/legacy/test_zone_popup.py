"""23/12: Chien Khu manh nhat - nhan het ruong, dong bang qua che man giua cac ruong."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from bot.modules import notify

F = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "zone_two_rows.png"


class Ctx:
    """Sau moi cu cham ruong hien 'bang qua' (man den) - chi cham vung trong moi dong."""
    def __init__(self, img):
        self.img, self.popup, self.chests = img, False, []

    def shot(self):
        return np.zeros_like(self.img) if self.popup else self.img

    def tap(self, x, y, **k):
        if (x, y) == notify.ZONE_BLANK:
            self.popup = False
        elif y > 560:
            assert not self.popup
            self.chests.append((x, y))
            self.popup = True

    def tap_tpl(self, *a, **k):
        return False

    def dismiss_reward(self):
        pass

    def save_debug(self, tag):
        pass


def test_claims_every_dotted_chest(monkeypatch):
    if not F.exists():
        pytest.skip("anh chi co tren may chu du an")
    img = cv2.imread(str(F))
    monkeypatch.setattr(notify, "zone_open", lambda im: bool(im.any()))
    ctx = Ctx(img)
    assert notify.zone_chests(ctx) == len(notify.zone_chest_points(img)) == 2
    assert len(set(ctx.chests)) == 2
