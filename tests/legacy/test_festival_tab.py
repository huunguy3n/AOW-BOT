"""21/12 (anh chu du an Le hoi Giang sinh): hub cham do -> tab Qua ky dieu chi nhan ruong Mien phi, tab San kho bau ->
tab con Nhiem vu hang ngay -> nut Nhan; khong cham thung dau tren goi tra phi."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import mission
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "festival"
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


class Ctx:
    def __init__(self, frames):
        self.frames, self.i, self.taps = frames, 0, []
        self.v, self.cfg, self.mem = Vision(str(ROOT / "templates")), {}, None
        self.dev = types.SimpleNamespace(idx=5)

    def shot(self):
        return self.frames[min(self.i, len(self.frames) - 1)]

    def tap(self, x, y, **k):
        self.taps.append((x, y))
        self.i += 1

    def dismiss_reward(self, *a, **k):
        pass

    def is_home(self):
        return False


def _img(name):
    f = FIX / f"{name}.png"
    if not f.exists():
        pytest.skip("anh chi co tren may chu du an")
    return cv2.imread(str(f))


def test_gift_tab_only_free_chest():
    img = _img("gift_tab")
    ctx = Ctx([img])
    mission.festival_tab(ctx, 415)
    assert ctx.taps and mission.tap_ok("gift", *ctx.taps[0])
    assert all(mission.tap_ok("snow", x, y) for x, y in ctx.taps[1:])      # 23/12: sau ruong chi cham icon nguoi tuyet
    assert all(y < 460 for _, y in ctx.taps)          # khong cham goi tra phi / thung dau ben duoi


def test_hunt_tab_claims_daily_buttons(monkeypatch):
    if not TESS.exists():
        pytest.skip("thieu Tesseract")
    ocr.init(str(TESS))
    img = _img("hunt_daily")
    ctx = Ctx([img] * 6 + [img[:, :, :] * 0])
    seen = []

    def claim_safe(c, screen, roi, max_taps=10):
        from bot import buttons
        b = buttons.claims(c.shot(), roi)
        seen.extend((x.x, x.y) for x in b)
        return len(b)
    monkeypatch.setattr(mission, "claim_safe", claim_safe)
    assert mission.festival_tab(ctx, 302) == 4
    assert mission.tap_ok("main", *ctx.taps[0])        # cham tab Nhiem vu hang ngay, khong ban xuc xac
    assert seen == [(459, 419), (459, 528), (459, 638), (459, 747)]


def test_other_screen_returns_none():
    ctx = Ctx([_img("gift_tab")[:, ::-1] * 0])
    assert mission.festival_tab(ctx, 100) is None


def test_reddot_tree_icon_goes_festival_path(monkeypatch):
    """21/12 chay that #0: icon cay thong mo tu reddots -> hub(cards=True) bo qua festival_tab -> cham thung dau."""
    from bot.modules import champion, notify, reddots
    calls = []
    monkeypatch.setattr(champion, "screen_of", lambda ctx, img: False)
    monkeypatch.setattr(mission, "gift_screen", lambda ctx, img: False)
    monkeypatch.setattr(mission, "festival_tab", lambda ctx, tab_x=None: calls.append(tab_x) or 4)
    monkeypatch.setattr(notify, "hub", lambda ctx, cards: calls.append(("hub", cards)) or 1)
    monkeypatch.setattr(notify, "event_tiles", lambda ctx, **k: pytest.fail("khong quet o su kien tren man le hoi"))
    ctx = Ctx([_img("hunt_daily")])
    assert reddots._open_dot(ctx, 527, 298) == 5
    assert calls == [None, ("hub", True)]


def test_hub_cards_true_still_checks_festival():
    import inspect

    from bot.modules import notify
    src = inspect.getsource(notify.hub)
    assert "None if cards else mission.festival_tab" not in src and "mission.festival_tab(ctx, x - 30)" in src


def test_daily_tab_never_taps_dice_rewards():
    """23/12 (chay that): o thuong xuc xac trong tab Nhiem vu hang ngay bi cham nhu ruong moc."""
    img = _img("hunt_daily")
    ctx = Ctx([img] * 6 + [img * 0])
    mission.festival_tab(ctx, 302)
    assert not [(x, y) for x, y in ctx.taps if x < 130 and y > 250]
