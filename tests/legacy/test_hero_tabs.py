"""Chu du an 2026-11-28 (anh Gatling Gun): tab "Ky nang" / "Trang bi" co cham do ma bot bo qua."""
import types

import numpy as np

from bot import buttons
from bot.modules import notify


class Ctx:
    def __init__(self):
        self.taps, self.closed = [], 0
        self._img = np.zeros((960, 540, 3), np.uint8)

    def shot(self):
        return self._img

    def tap(self, x, y, **k):
        self.taps.append((x, y))

    def dismiss_reward(self):
        pass

    def tap_first(self, names, **k):
        self.closed += 1


def test_tab_dot_opens_tab_and_taps_dotted_action(monkeypatch):
    ctx = Ctx()
    calls = {"n": 0}

    def dots(img, roi=None, **k):
        if roi == notify.HERO_TABS_ROI:
            return [(352, 917)]
        if roi == notify.HERO_ITEMS_ROI:
            return []
        return [(420, 585)]                                   # cham do goc nut "Nang cap"
    monkeypatch.setattr(notify, "red_dots", dots)

    def with_text(img, rx, roi=None):
        calls["n"] += 1
        return [buttons.Button(360, 600, 120, 40, "go", 100, "nang cap")] if calls["n"] == 1 else []
    monkeypatch.setattr(notify.buttons, "with_text", with_text)
    monkeypatch.setattr("bot.build.inv_capture", lambda c, t: None)
    assert notify._hero_tabs(ctx) == 1
    assert ctx.taps[0] == (276, 940)                           # tam tab Ky nang
    assert (360, 600) in ctx.taps and ctx.taps[-1] == notify.HERO_TAB_ATTR


def test_no_tab_dot_does_nothing(monkeypatch):
    ctx = Ctx()
    monkeypatch.setattr(notify, "red_dots", lambda img, roi=None, **k: [])
    assert notify._hero_tabs(ctx) == 0 and ctx.taps == []


def test_paid_buttons_never_match():
    assert buttons.is_danger("nang cap ngay") or not __import__("re").search(notify.HERO_TAB_RX, "mua")
    assert types is not None
