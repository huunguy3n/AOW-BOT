"""24/12 (4 anh chu du an): tu dong gia nhap tap ket + dung thuoc the luc. Anh mau chi co tren may chu du an."""
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import autorally
from bot.vision import Vision

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "rally"
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def _img(name):
    f = FIX / f"{name}.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    return cv2.imread(str(f))


def test_dialog_off_needs_every_level_and_toggle():
    img = _img("auto_off")
    t = autorally.find_toggle(img)
    assert t and t[2] is False
    assert autorally.checked(img, t[0] + autorally.FORMATION[0], t[1] + autorally.FORMATION[1])
    assert len(autorally.wanted_taps(img, t)) == 6          # 1..25 chua tick, 30 de trong
    assert autorally.remaining(img, t[1]) is None           # "Chua mo"
    assert "gia nhap" in autorally._norm_text(img, (100, t[1] + autorally.TITLE_DY - 22, 340, 44))


def test_dialog_on_is_already_right():
    img = _img("auto_on")
    t = autorally.find_toggle(img)
    assert t and t[2] is True
    assert autorally.wanted_taps(img, t) == []
    left = autorally.remaining(img, t[1])
    assert left and 7 * 3600 + 3500 < left <= 8 * 3600


def test_war_screen_and_button():
    img = _img("war")
    assert autorally.on_war_screen(img)
    x, y = autorally.auto_button(img)
    assert 170 <= x <= 370 and 885 <= y <= 945
    assert autorally.find_toggle(img) is None


def test_potion_dialog_bulk_and_energy():
    img = _img("potion")
    v = Vision(str(ROOT / "templates"))
    title = v.find(img, "intel/potion_title")
    assert title and autorally.dialog_energy(img, title) == (13, 200)
    ctx = type("C", (), {"v": v})()
    use = autorally._use_button(ctx, img)
    assert use
    bulk = autorally.bubble_count(img, use)
    assert bulk and bulk[2] == 18 and bulk[0] < use[0]


class Mem(dict):
    def fact(self, idx, k, d=None):
        return self.get(k, d)


def test_due_after_expiry_and_retry_backoff():
    cfg = {"rebels": {"join_mech_rally": True}}
    assert autorally.due(Mem(), 1, cfg, 1_000_000)
    assert not autorally.due(Mem(autorally_until=1_000_000 + 3600), 1, cfg, 1_000_000)
    assert not autorally.due(Mem(autorally_try=1_000_000 - 60), 1, cfg, 1_000_000)
    assert not autorally.due(Mem(), 1, {"alliance": {}}, 1_000_000)


def test_one_option_off_means_switch_off_in_game():
    """25/12: tuy chon web tat -> mo hop thoai de gat tat cong tac bot da bat; het hieu luc roi thi thoi."""
    off, now = {"rebels": {"join_mech_rally": False}, "alliance": {"auto_rally": True}}, 1_000_000
    assert not autorally.rally_cfg(off)["on"]
    assert autorally.due(Mem(autorally_until=now + 3600), 1, off, now)
    assert not autorally.due(Mem(autorally_until=now - 1), 1, off, now)
    assert not autorally.due(Mem(autorally_until=now + 3600, autorally_try=now - 60), 1, off, now)


class DialogCtx:
    """Hop thoai that: dang BAT; cham dung nut gat -> TAT (tru khi stuck)."""
    def __init__(self, stuck=False):
        self.img, self.stuck, self.taps, self.saved = _img("auto_on"), stuck, [], []

    def shot(self):
        return self.img

    def tap(self, x, y, wait=0):
        self.taps.append((x, y))
        if not self.stuck:
            self.img = _img("auto_off_live")

    def save_debug(self, name):
        self.saved.append(name)


def test_turn_off_checks_the_result():
    c = DialogCtx()
    assert autorally.turn_off(c) and len(c.taps) == 1
    assert autorally.turn_off(c) and len(c.taps) == 1        # da tat -> khong cham nua
    assert not autorally.turn_off(DialogCtx(stuck=True))


def test_blurred_button_behind_dialog_is_not_the_toggle():
    """24/12 (#10): nut xanh mo phia sau tung bi nhan la cong tac dang BAT trong khi cong tac that dang TAT."""
    t = autorally.find_toggle(_img("auto_off_live"))
    assert t and not t[2] and abs(t[1] - 748) <= 8
