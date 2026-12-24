"""23/12 (anh chu du an): Tran chien nguoi tuyet - nem het bong tuyet, khong bao gio nut "+"."""
import pytest

from bot import ocr
from bot.modules import mission

from test_festival_dice import Dice
from test_festival_tab import TESS, _img


def test_attacks_until_empty(monkeypatch):
    it = iter([2, 1, 0])
    monkeypatch.setattr(mission, "snow_count", lambda img: next(it))
    ctx = Dice([_img("snowman")])
    assert mission.snowman(ctx) == 2
    assert ctx.taps == [mission.SNOW_ATTACK] * 2
    assert all(mission.tap_ok("snow", x, y) for x, y in ctx.taps)


def test_opens_from_icon_on_other_tab(monkeypatch):
    monkeypatch.setattr(mission, "snow_count", lambda img: 0)
    ctx = Dice([_img("dice_tab"), _img("snowman")])
    assert mission.snowman(ctx) == 0
    assert len(ctx.taps) == 1 and ctx.taps[0][0] < 130          # chi cham icon nguoi tuyet


def test_stops_when_count_stuck(monkeypatch):
    monkeypatch.setattr(mission, "snow_count", lambda img: 9)
    assert mission.snowman(Dice([_img("snowman")])) == mission.SNOW_STALL     # don mien phi khong tru bong


def test_real_count():
    if not TESS.exists():
        pytest.skip("thieu Tesseract")
    ocr.init(str(TESS))
    assert mission.snow_count(_img("snowman")) == 23
