"""23/12 (5 anh chu du an): ghi danh Cuoc thi Lien minh."""
import types
from pathlib import Path

import cv2
import pytest

from bot.modules import allywar
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "allywar"


class Ctx:
    def __init__(self, names):
        if not FIX.exists():
            pytest.skip("anh chi co tren may chu du an")
        self.frames = [cv2.imread(str(FIX / f"a_{n}.png")) for n in names]
        self.i, self.taps, self.mem = 0, [], None
        self.v, self.dev = Vision(str(ROOT / "templates")), types.SimpleNamespace(idx=5)

    def shot(self):
        return self.frames[min(self.i, len(self.frames) - 1)]

    def tap(self, x, y, **k):
        self.taps.append((int(x), int(y)))
        self.i += 1

    def tap_tpl(self, name, th=None, **k):
        r = self.v.find(self.shot(), name, th=th)
        if r:
            self.tap(r[0], r[1])
        return bool(r)

    def save_debug(self, tag):
        pass

    def back_out(self, n=1):
        self.i += 1

    def is_home(self):
        return False


def test_full_flow():
    ctx = Ctx(["7", "8", "9", "10", "11", "8"])
    assert allywar.from_tab(ctx) == 1
    xy = ctx.taps
    assert len(xy) == 5
    assert abs(xy[0][0] - 270) < 10 and abs(xy[0][1] - 905) < 10       # Bao danh
    assert abs(xy[1][0] - 314) < 10                                     # Dieu dong (khong phai "Doi")
    assert xy[2][0] < 220 and xy[3][0] > 320                            # De xuat roi Luu
    assert xy[4][0] > 460 and xy[4][1] < 230                            # X bang doi hinh


def test_other_tab_is_ignored():
    ctx = Ctx(["8"])
    assert allywar.from_tab(ctx) is None and ctx.taps == []


def test_unknown_screen_stops():
    ctx = Ctx(["9"])
    ctx.frames = [ctx.frames[0] * 0]
    assert allywar.register(ctx) is False and ctx.taps == []
