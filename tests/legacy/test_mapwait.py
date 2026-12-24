"""18/12/2026 (chu du an): tim kiem bat cu gi cung phai cho ban do tai xong roi moi cham."""
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from bot import mapwait
from bot.vision import Vision

FX = Path("tests/fixtures/mapwait")
V = Vision("templates", 0.82)


def _ready(name):
    f = FX / name
    if not f.exists():
        pytest.skip("thieu anh fixture")
    img = cv2.imread(str(f))
    at = mapwait.arrival(img, V)
    return bool(at), bool(at and mapwait.loaded(img, V, at))


@pytest.mark.parametrize("name,want", [
    ("20261218-214343-i1-lv30.png", (False, False)),      # camera con o can cu minh
    ("20261218-215255-i9-lv5.png", (True, False)),        # da toi, Co giap chua ve ra
    ("20261218-220557-i3-lv1.png", (True, False)),
    ("ok_mine.png", (True, True)),
    ("ok_rebel.png", (True, True)),
])
def test_real_frames(name, want):
    assert _ready(name) == want


class Clock:
    def __init__(self, monkeypatch):
        self.t = 0.0
        monkeypatch.setattr(mapwait.time, "time", lambda: self.t)
        monkeypatch.setattr(mapwait.time, "sleep", self.add)

    def add(self, s):
        self.t += s


def _ctx(monkeypatch, frames, world=True):
    """frames: [(da toi, da tai)], lap khung cuoi."""
    clock, n = Clock(monkeypatch), {"i": -1}
    img = np.zeros((960, 540, 3), np.uint8)

    def shot():
        n["i"] += 1
        return img
    cur = lambda: frames[min(n["i"], len(frames) - 1)]  # noqa: E731
    monkeypatch.setattr(mapwait, "arrival", lambda i, v: (270, 357) if cur()[0] else None)
    monkeypatch.setattr(mapwait, "loaded", lambda i, v, at: cur()[1])
    v = SimpleNamespace(find=lambda i, name, **k: (1, 1) if world and name == "common/btn_to_city" else None)
    return SimpleNamespace(shot=shot, v=v, cfg={}), clock, n


def test_wait_until_object_drawn(monkeypatch):
    ctx, clock, n = _ctx(monkeypatch, [(False, False)] * 3 + [(True, False)] * 4 + [(True, True)])
    mapwait.wait(ctx)
    assert n["i"] == 8 and clock.t < 6          # 2 khung lien tiep da tai


def test_old_target_first_frame_not_accepted(monkeypatch):
    ctx, clock, _ = _ctx(monkeypatch, [(True, True)])
    mapwait.wait(ctx)
    assert clock.t >= mapwait.MIN_S


def test_limits(monkeypatch):
    ctx, clock, _ = _ctx(monkeypatch, [(True, False)])
    mapwait.wait(ctx)
    assert 6 <= clock.t < 7                     # vat khong bao gio hien -> het tran, khong treo
    ctx, clock, _ = _ctx(monkeypatch, [(False, False)])
    mapwait.wait(ctx)
    assert 3 <= clock.t < 4                     # khong co dau hieu nao
    ctx, clock, _ = _ctx(monkeypatch, [(False, False)], world=False)
    mapwait.wait(ctx)
    assert clock.t < 1.5                        # thanh pho / bang: chi cho dung yen
    ctx, clock, _ = _ctx(monkeypatch, [(False, False)])
    mapwait.wait(ctx, done=lambda i: True)
    assert clock.t == 0
