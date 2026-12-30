"""27/12 (chu du an: "#9 khong nhan qua?"): tab "Le hoi" - nhan cot Mien phi, khong bao gio bam muc tra phi."""
import os
import types

import cv2
import numpy as np
import pytest

from bot import buttons
from bot.modules import mission

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures", "festival")
PATH = os.path.join(FIX, "pass_levels_i9.png")
need = pytest.mark.skipif(not os.path.exists(PATH), reason="anh fixture chi co o may chu du an")


@need
def test_only_this_tab_matches():
    for f in os.listdir(FIX):
        img = cv2.imread(os.path.join(FIX, f))
        assert mission.pass_screen(img) is (f == "pass_levels_i9.png"), f
    assert not mission.pass_screen(None)
    assert not mission.pass_screen(np.zeros((960, 540, 3), np.uint8))


def test_paid_buttons_outside_area():
    for p in ((465, 398), (389, 400), (442, 342), (490, 100)):        # Cap mua, +, Mo khoa, tab
        assert not mission.tap_ok("pass", *p)


@need
def test_claims_then_scrolls_until_empty(monkeypatch):
    img = cv2.imread(PATH)
    monkeypatch.setattr(buttons, "read_text", lambda i, b: "nhan" if b.x > 420 and b.y > 480 else "cap mua")
    monkeypatch.setattr(mission.time, "sleep", lambda s: None)
    left, taps, swipes = [img.copy()], [], []

    def tap(x, y, **k):
        taps.append((x, y))
        left[0][y - 25:y + 25, 420:535] = (40, 160, 200)              # nut thanh vang "Tiep tuc nhan"
    ctx = types.SimpleNamespace(shot=lambda: left[0], tap=tap, dismiss_reward=lambda: None, save_debug=lambda n: None,
                                dev=types.SimpleNamespace(idx=9, swipe=lambda *a: swipes.append(a)),
                                v=types.SimpleNamespace(find=lambda *a, **k: None))
    assert mission.festival_tab(ctx, 459) == 3
    assert sorted(y for _, y in taps) == [716, 815, 914] and len(swipes) == 1


@need
def test_strange_popup_stops(monkeypatch):
    ctx = types.SimpleNamespace(shot=lambda: np.zeros((960, 540, 3), np.uint8), save_debug=lambda n: None,
                                tap=lambda *a, **k: pytest.fail("cham mu"), dev=types.SimpleNamespace(
                                    swipe=lambda *a: pytest.fail("cuon mu")))
    assert mission.pass_free(ctx) == 0


def test_login_gift_tab_is_not_the_festival_pass():
    """28/12 (#12): TT phuc loi > "Qua dang nhap" bi nham la the thuong Le hoi -> khong bao gio cham o phat sang."""
    from bot.modules import notify
    from bot.vision import Vision
    p = os.path.join(FIX, "..", "welfare", "login_gift_i12.png")
    if not os.path.isfile(p):
        pytest.skip("thieu anh")
    img = cv2.imread(p)
    v = Vision(os.path.join(FIX, "..", "..", "..", "templates"), 0.82)
    assert mission.festival_tab(types.SimpleNamespace(shot=lambda: img, v=v, cfg={})) is None
    # khung that #12: vien sang la den chay, dung luc tat -> khong nhan ra; phai nhin lai
    assert notify.glow_tiles(img) == []
    frames = [img, img, cv2.imread(os.path.join(FIX, "..", "welfare", "login_gift_owner.png"))]
    ctx = types.SimpleNamespace(shot=lambda: frames.pop(0) if len(frames) > 1 else frames[0], _img=None)
    got = notify._glow_now(ctx, notify.glow_tiles)
    assert got and abs(got[0][0] - 138) < 8 and abs(got[0][1] - 530) < 8
