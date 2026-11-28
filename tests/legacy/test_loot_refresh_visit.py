"""Chu du an 27/11: cuop boc - bam nut lam moi toi khi cuop duoc 1 xe hoac 50 lan moi luot ghe."""
import time

import cv2
import numpy as np
import pytest

from bot import scheduler
from bot.modules import play
from bot.vision import Vision

FIX = "tests/fixtures/loot_refresh/"          # anh chu du an, khong co trong git
NOW = 20 * 86400 + 12 * 3600                  # 12h UTC, sau gio reset 4h


def _button(digit):
    img = np.full((960, 540, 3), 30, np.uint8)
    cv2.ellipse(img, (493, 210), (14, 14), 0, 20, 160, (255, 255, 255), 4)
    cv2.ellipse(img, (493, 210), (14, 14), 0, 200, 340, (160, 160, 160), 4)
    if digit:
        cv2.putText(img, "2", (488, 216), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 2)
    return img


def test_cooldown_digit_detected():
    assert play.refresh_cooling(_button(True), (493, 210))
    assert not play.refresh_cooling(_button(False), (493, 210))


class V:
    def find(self, img, name, **k):
        return (493, 210, 1.0)

    def has(self, name):
        return True


class Ctx:
    POPUP_CLOSERS = ()

    def __init__(self, frames):
        self.v, self.frames, self.taps = V(), list(frames), []

    def shot(self):
        return self.frames.pop(0) if len(self.frames) > 1 else self.frames[0]

    def tap_tpl(self, name, **k):
        self.taps.append(len(self.frames))
        return True

    def find(self, name, **k):
        return (1, 1, 1.0)

    def save_debug(self, tag):
        pass


def test_refresh_waits_for_countdown_then_taps(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    c = Ctx([_button(True), _button(True), _button(False)])
    assert play.refresh_trucks(c, {}) and c.taps == [1]


def test_refresh_default_is_50_per_visit(monkeypatch):
    c = Ctx([_button(False)])
    got = [play.refresh_trucks(c, {}) for _ in range(52)]
    assert got.count(True) == 50 and got[-1] is False


class Mem:
    def __init__(self, fact):
        self.f = fact

    def fact(self, idx, key):
        return self.f if key == "loot_left" else None


@pytest.mark.parametrize("fact, want", [
    (None, False), ({"left": 3, "at": NOW - 600}, True), ({"left": 0, "at": NOW - 600}, False),
    ({"left": 0, "at": NOW - 86400}, True)])
def test_play_joins_every_visit_while_attempts_left(fact, want):
    assert scheduler.loot_pending(Mem(fact), 1, "play", {}, NOW) is want
    assert not scheduler.loot_pending(Mem(fact), 1, "daily", {}, NOW)
    assert not scheduler.loot_pending(Mem(fact), 1, "play", {"loot": {"every_visit": False}}, NOW)


@pytest.mark.parametrize("name, cooling", [("ready", False), ("countdown", True)])
def test_real_refresh_button(name, cooling):
    img = cv2.imread(FIX + name + ".png")
    if img is None:
        pytest.skip("khong co anh fixture")
    p = Vision("templates").find(img, "play/btn_refresh", th=0.85)
    assert p and play.refresh_cooling(img, p) is cooling
