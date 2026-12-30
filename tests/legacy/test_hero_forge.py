"""31/12 (chu du an): nut "Ren chuyen nghiep" co cham do bi bo qua; chi ren vao ngay da chon cua tuan SVS."""
import calendar
import os
import re
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from aowbot.domain import warday as W
from bot import buttons
from bot.modules import notify as N
from bot.vision import Vision

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
FX = os.path.join(ROOT, "tests", "fixtures", "hero")
V = Vision(os.path.join(ROOT, "templates"))


def _img(name):
    p = os.path.join(FX, name)
    if not os.path.exists(p):
        pytest.skip("thieu anh fixture")
    return cv2.imread(p)


def _utc(y, m, d, h=12):
    return calendar.timegm((y, m, d, h, 0, 0))


def _ctx(now_cfg):
    mem = SimpleNamespace(fact=lambda *a, **k: None)
    war = {"weekdays": [5], "every_weeks": 2, "anchor": "2026-12-12", "reset_hour_utc": 0}
    return SimpleNamespace(mem=mem, dev=SimpleNamespace(idx=6), cfg={"notify": now_cfg, "warday": war})


@pytest.mark.parametrize("day,want", [((2027, 1, 8), True), ((2027, 1, 7), False), ((2027, 1, 9), False), ((2027, 1, 1), False), ((2027, 1, 15), False)])
def test_only_on_chosen_day_of_svs_week(day, want):
    assert N.forge_day(_ctx({"forge": True, "forge_weekday": 4}), _utc(*day)) is want


def test_day_switches():
    assert not N.forge_day(_ctx({"forge": False, "forge_weekday": 4}), _utc(2027, 1, 8))
    assert N.forge_day(_ctx({"forge": True, "forge_weekday": None}), _utc(2027, 1, 5))
    assert N.forge_day(_ctx({"forge": True, "forge_weekday": 3}), _utc(2027, 1, 7))
    assert not W.is_svs_weekday([], 4, _utc(2027, 1, 8))


def test_button_needs_red_dot_and_right_panel():
    d, p = _img("forge_detail.png"), _img("forge_panel.png")
    x, y = N.forge_button(V, d, N.FORGE_OPEN_ROI)
    assert abs(x - 157) < 12 and abs(y - 625) < 12
    x, y = N.forge_button(V, p, N.FORGE_DO_ROI)
    assert abs(x - 268) < 12 and abs(y - 680) < 12
    assert N.forge_button(V, d, N.FORGE_DO_ROI) is None
    assert N.forge_button(V, _img("forge_no_stone.png"), N.FORGE_OPEN_ROI) is None     # co nut, khong cham do = khong du da
    assert N.forge_button(V, _img("advance_only.png"), N.FORGE_OPEN_ROI) is None       # chi co "Nang cao"


def test_only_gold_slots():
    assert N.forge_slots(_img("equip_tab_gold.png")) == list(N.FORGE_SLOTS)
    assert N.forge_slots(_img("equip_tab_i6.png")) == []


def test_other_paths_never_press_forge():
    for name in ("forge_detail.png", "forge_panel.png"):
        img = _img(name)
        assert N.activate_button(img) is None
        assert all(N.HERO_SKIP_RX.search(b.text) for b in buttons.with_text(img, N.HERO_TAB_RX, roi=N.HERO_ITEMS_ROI)), name


class Game:
    """Man gia: 2 mon cam, `stones` lan ren; moi lan ren doi vung cap."""

    def __init__(self, stones, works=True):
        self.stones, self.works, self.at, self.lv, self.taps, self.forged = stones, works, "tab", 0, [], []
        self.v, self.slot = self, None

    def shot(self):
        img = np.zeros((960, 540, 3), np.uint8)
        img[:] = self.lv * 10
        return img

    def find(self, img, name, **k):
        return (488, 194) if name == "common/btn_x" and self.at != "tab" else None

    def button(self, roi):
        want = "detail" if roi == N.FORGE_OPEN_ROI else "forge"
        return (157, 625) if self.at == want and self.stones else None

    def tap(self, x, y, wait=0):
        if self.at == "tab":
            self.at, self.slot = "detail", (x, y)
        elif self.at == "detail":
            self.at = "forge"
        elif self.works:
            self.stones, self.lv = self.stones - 1, self.lv + 1
            self.forged.append(self.slot)

    def close(self):
        self.at = "detail" if self.at == "forge" else "tab"


@pytest.fixture
def play(monkeypatch):
    def go(g, day=True):
        monkeypatch.setattr(N, "forge_day", lambda ctx: day)
        monkeypatch.setattr(N, "forge_slots", lambda img: [(1, 1), (2, 2)])
        monkeypatch.setattr(N, "forge_button", lambda v, img, roi: g.button(roi))
        monkeypatch.setattr(N, "_close_panel", lambda ctx: g.close())
        monkeypatch.setattr("bot.build.inv_capture", lambda *a, **k: None)
        return N._hero_forge(g)
    return go


def test_forge_spreads_over_items_until_out_of_stones(play):
    g = Game(3)
    assert play(g) == 3
    assert g.forged == [(1, 1), (2, 2), (1, 1)] and g.at == "tab"


def test_forge_stops_when_level_does_not_change(play):
    g = Game(5, works=False)
    assert play(g) == 0 and g.at == "tab"


def test_not_the_day_touches_nothing(play):
    g = Game(3)
    assert play(g, day=False) == 0 and g.at == "tab" and not g.forged


def test_config_has_day():
    s = open(os.path.join(ROOT, "config.yaml"), encoding="utf-8").read()
    assert re.search(r"^  forge: true", s, re.M) and re.search(r"^  forge_weekday: 3\b", s, re.M)      # thu 5
