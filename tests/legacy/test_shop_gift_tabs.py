"""Chu du an 2026-11-28: bang Qua ($) co ruong "Mien phi" o tab "Phai mua moi ngay" (tab co cham do, nam ngoai man khi
mo bang) -> bot chi xem tab dau (The thang) -> bo. Hang tab cuon ngang: keo toi tab co cham do; cham do ruong do-cam sam."""
import types

import cv2
import numpy as np

from bot.badges import red_dots
from bot.modules import reddots


def test_tabs_scrolled_until_dotted_tab_found(monkeypatch):
    state = {"swiped": 0}
    taps, pages = [], []

    def dots(img, roi=None, **k):
        if roi == reddots.SHOP_TABS:
            return [(243, 73)] if state["swiped"] >= 1 else []
        return []
    monkeypatch.setattr(reddots, "red_dots", dots)
    monkeypatch.setattr(reddots, "_shop_page", lambda ctx: pages.append(state["swiped"]) or 0)
    monkeypatch.setattr(reddots.time, "sleep", lambda s: None)
    ctx = types.SimpleNamespace(shot=lambda: None, tap=lambda x, y, **k: taps.append((x, y)),
                                dev=types.SimpleNamespace(swipe=lambda *a, **k: state.__setitem__("swiped", state["swiped"] + 1)))
    reddots._shop_gift(ctx)
    assert state["swiped"] >= 1 and (198, 101) in taps          # keo 1 lan roi mo tab co cham do
    assert state["swiped"] <= reddots.SHOP_TAB_SWIPES + 1


def test_dark_chest_dot_found_with_loose_threshold():
    img = np.full((960, 540, 3), 60, np.uint8)
    color = tuple(int(c) for c in cv2.cvtColor(np.uint8([[[8, 255, 181]]]), cv2.COLOR_HSV2BGR)[0, 0])
    cv2.circle(img, (122, 258), 8, color, -1)
    assert red_dots(img, (0, 125, 540, 700)) == []
    assert red_dots(img, (0, 125, 540, 700), min_v=150, hue=10) == [(122, 258)]
