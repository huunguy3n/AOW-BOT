"""29/12: nhan dien nut va tab chung (bot/widgets.py), so nho theo ten tab (bot/tabbook.py), quet hang tab."""
import os
import types

import cv2
import numpy as np
import pytest

from bot import buttons, ocr, screens, tabbook, widgets
from bot.modules import notify

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures")
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _img(name):
    p = os.path.join(FIX, name)
    if not os.path.exists(p):
        pytest.skip("anh fixture chi co o may chu du an")
    return cv2.imread(p)


@pytest.fixture
def tess():
    if not os.path.exists(TESS):
        pytest.skip("khong co Tesseract")
    ocr.init(TESS)


@pytest.mark.parametrize("name,kind,n", [
    ("screens/panel/snap-ally.png", "cell", 5), ("rally/war.png", "cell", 3), ("siphon_gems/bag_other.png", "cell", 5),
    ("allywar/a_7.png", "icon", 4), ("snow_count_29.png", "icon", 4), ("dice_count_41.png", "icon", 4),
    ("dice_count_41.png", "cell", 3)])
def test_tab_rows_found(name, kind, n):
    assert len(widgets.tabs(_img(name), kind=kind)) == n


@pytest.mark.parametrize("name", ["legions/list.png", "siphon/food_panel.png", "steer_view/f_024.jpg", "steer_view/f_039.jpg",
                                  "novice_popup/hq7to8_confirm.png"])
def test_no_tab_row(name):
    assert widgets.tabs(_img(name)) == []


def test_blurred_background_is_ignored():
    ys = [b.y for b in widgets.find_buttons(_img("novice_popup/hq7to8_confirm.png"))]
    assert ys and max(ys) < 700         # nut "Tang cap" mo phia sau popup (y ~ 925) khong duoc tinh


def test_small_or_empty_frame():
    assert widgets.tabs(np.zeros((8, 8, 3), np.uint8)) == []
    assert widgets.tabs(np.zeros((960, 540, 3), np.uint8)) == []


def test_ally_tabs_read(tess):
    names = [t.text for t in widgets.tabs(_img("screens/panel/snap-ally.png"), read=True)]
    for want in ("lien minh", "cong nghe", "lanh tho"):
        assert any(widgets.same_name(want, n) for n in names), names


@pytest.mark.parametrize("t,role", [
    ("nhan", "claim"), ("mien phi", "claim"), ("xac nhan", "confirm"), ("nhan cang nhieu", "unknown"), ("huy", "cancel"),
    ("dong", "cancel"), ("tu dong gia nhap", "unknown"), ("xay dung", "build"), ("dung", "use"), ("den", "go"),
    ("tang cap ngay", "pay"), ("d500000", "price")])
def test_role(t, role):
    assert widgets.role(t) == role


def test_confirm_is_not_a_claim():
    assert not buttons.is_claim_text("Xac nhan")
    assert not buttons.is_claim_text("Nhan cang nhieu")
    assert buttons.is_claim_text("Nhan") and buttons.is_claim_text("Nhan ngay")


def test_tabbook_rest_after_two_empty():
    e = tabbook.update([], "qua ky dieu", 0, 5, 1000)
    assert not tabbook.resting(e, "qua ky dieu", 1001)
    e = tabbook.update(e, "qua ky dieu!", 0, 5, 1100)           # OCR lech 1 ky tu: van la mot tab
    assert len(e) == 1 and tabbook.resting(e, "qua ky dieu", 1200)
    assert not tabbook.resting(e, "qua ky dieu", 1100 + 3 * 3600)
    e = tabbook.update(e, "qua ky dieu", 1, 5, 1300)
    assert not tabbook.resting(e, "qua ky dieu", 1301)
    assert (e[0]["opens"], e[0]["useful"], e[0]["secs"]) == (3, 1, 15)


def _tab(text, x, dot=False, selected=False):
    return widgets.Widget("tab", x, 85, 100, 40, selected, dot, text)


def _ctx(taps, claims):
    return types.SimpleNamespace(shot=lambda: None, tap=lambda x, y, wait=0: taps.append((x, y)),
                                 claim_buttons=lambda: claims.append(1) or 1)


def test_tab_rows_only_dotted_safe_tabs(monkeypatch):
    monkeypatch.setattr(notify, "in_alliance", lambda c: False)
    row = [_tab("chien tranh", 60, selected=True, dot=True), _tab("he thong", 170, dot=True), _tab("the thong hanh", 280, dot=True),
           _tab("", 390, dot=True), _tab("luu lai", 490)]
    monkeypatch.setattr(widgets, "tabs", lambda img, read=False, kind=None: row)
    taps, claims = [], []
    assert notify.tab_rows(_ctx(taps, claims)) == 1
    assert taps == [(170, 85)]


@pytest.mark.parametrize("names", [("server", "lien minh"), ("thuoc tinh", "ky nang")])
def test_tab_rows_skips_chat_and_hero(monkeypatch, names):
    monkeypatch.setattr(notify, "in_alliance", lambda c: False)
    monkeypatch.setattr(widgets, "tabs", lambda img, read=False, kind=None: [_tab(n, 100 + 200 * i, dot=True)
                                                                            for i, n in enumerate(names)])
    taps = []
    assert notify.tab_rows(_ctx(taps, [])) == 0 and not taps


def test_android_home_is_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(screens, "UNKNOWN_DIR", str(tmp_path))
    img = np.full((960, 540, 3), 32, np.uint8)
    assert screens.is_android(img) and screens.save_unknown(img, 0) is None
    assert not screens.is_android(np.zeros((960, 540, 3), np.uint8))
