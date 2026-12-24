"""23/12 (3 anh chu du an): San kho bau - tung xuc xac thuong dang co, khong bao gio nut "+"."""
import numpy as np
import pytest

from bot import ocr
from bot.modules import mission

from test_festival_tab import TESS, Ctx, _img


class Dice(Ctx):
    def save_debug(self, tag):
        pass


def _run(frames, monkeypatch, counts):
    it = iter(counts)
    monkeypatch.setattr(mission, "dice_count", lambda img: next(it))
    ctx = Dice(frames)
    return mission.roll_dice(ctx), ctx.taps


def test_checks_box_rolls_and_dismisses(monkeypatch):
    tab, rew = _img("dice_tab"), _img("dice_reward")
    n, taps = _run([tab, tab, rew, tab, tab, tab], monkeypatch, [2, 2, 1, 0])
    assert n == 2
    assert taps == [mission.DICE_SKIP, mission.DICE, mission.DICE_DISMISS, mission.DICE]
    assert all(mission.tap_ok("dice", x, y) and x < 487 for x, y in taps)     # khong bao gio nut "+"


def test_stops_when_count_does_not_drop(monkeypatch):
    n, _ = _run([_img("dice_tab")], monkeypatch, [5] * 10)
    assert n == 3


def test_not_treasure_screen(monkeypatch):
    ctx = Dice([np.zeros((960, 540, 3), np.uint8)])
    assert mission.roll_dice(ctx) == 0 and ctx.taps == []


def test_real_count():
    if not TESS.exists():
        pytest.skip("thieu Tesseract")
    ocr.init(str(TESS))
    assert mission.dice_count(_img("dice_tab")) == 116
    assert mission.skip_unchecked(_img("dice_tab"))


def test_reward_popup_with_light_burst():
    """23/12 chay that #6: loe sang che chu "Chuc mung" -> truoc day khong nhan ra bang qua."""
    ctx = Dice([])
    assert mission.reward_popup(ctx, _img("dice_burst")) and mission.reward_popup(ctx, _img("dice_reward"))
    for n in ("dice_tab", "snowman", "gift_tab", "hunt_daily"):
        assert not mission.reward_popup(ctx, _img(n)), n
