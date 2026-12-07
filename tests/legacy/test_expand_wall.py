"""Chu du an 07/12: mo rong thanh pho men camera theo vien tuong."""
import os

import cv2
import numpy as np
import pytest

from bot.modules import expand as E

FX = "tests/fixtures/expand/"


def _img(n):
    if not os.path.exists(FX + n):
        pytest.skip("thieu anh fixture")
    return cv2.imread(FX + n)


def test_step_follows_heading():
    seg = [(100, 300, 440, 480)]                        # tuong cheo xuong phai
    (tx, ty), u = E.wall_step(seg, (0.88, 0.47))
    assert u[0] > 0 and u[1] > 0 and tx > 270 and ty > 480
    (tx, ty), u = E.wall_step(seg, (-0.88, -0.47))     # di nguoc lai
    assert u[0] < 0 and tx < 270


def test_step_turns_at_corner():
    # dang di xuong phai, chi con doan vuong goc (cheo len phai) -> re, khong quay lui
    seg = [(300, 600, 440, 525)]
    (tx, ty), u = E.wall_step(seg, (0.88, 0.47))
    assert u[0] > 0 and u[1] < 0           # re sang huong cheo len phai


def test_step_clamped_to_safe_area():
    (tx, ty), _ = E.wall_step([(0, 0, 900, 470)], (0.88, 0.47))
    x0, y0, x1, y1 = E.WALL_SAFE
    assert x0 <= tx <= x1 and y0 <= ty <= y1


def test_no_wall_no_step():
    assert E.wall_step([], None) is None
    assert E.wall_segments(np.zeros((960, 540, 3), np.uint8)) == []


def test_real_frames():
    assert E.wall_segments(_img("wall_diag.png"), E.WALL_FIND_LEN)
    assert E.wall_segments(_img("wall_bottom.png"), E.WALL_FIND_LEN)
    assert E.wall_segments(_img("hq_no_wall.png"), E.WALL_FIND_LEN) == []   # mai nha chinh xanh khong phai tuong


class _Dev:
    idx = 4

    def __init__(self):
        self.swipes = []

    def swipe(self, *a):
        self.swipes.append(a)


class _Ctx:
    def __init__(self, frames):
        self.frames, self.dev, self.v = list(frames), _Dev(), None

    def settle(self):
        return self.frames.pop(0) if len(self.frames) > 1 else self.frames[0]


def test_sweep_wall_no_wall_falls_back(monkeypatch):
    monkeypatch.setattr(E, "_scan", lambda ctx, img: (None, None))
    monkeypatch.setattr(E, "pan", lambda ctx, dx, dy: None)
    monkeypatch.setattr(E, "save_sweep", lambda idx, seen: None)
    p, no_wall = E.sweep_wall(_Ctx([np.zeros((960, 540, 3), np.uint8)]), max_steps=4, find_steps=3)
    assert p is None and no_wall


def test_sweep_wall_walks_and_stops(monkeypatch):
    img = _img("wall_diag.png")
    monkeypatch.setattr(E, "_scan", lambda ctx, img: (None, None))
    monkeypatch.setattr(E, "save_sweep", lambda idx, seen: None)
    ctx = _Ctx([img])
    p, no_wall = E.sweep_wall(ctx, max_steps=5, find_steps=2)
    assert p is None and not no_wall and 1 <= len(ctx.dev.swipes) <= 7


def test_sweep_wall_returns_hit(monkeypatch):
    monkeypatch.setattr(E, "_scan", lambda ctx, img: ((300, 400), None))
    p, _ = E.sweep_wall(_Ctx([np.zeros((960, 540, 3), np.uint8)]))
    assert p == (300, 400)
