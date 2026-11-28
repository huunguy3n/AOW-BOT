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


def test_khong_thay_cham_do_luc_mo_bang_van_keo_tab(monkeypatch):
    """29/11 moi may log "Qua ($): nhan 0 lan / 0 vong": tab co cham do nam ngoai man ben phai -> truoc day khong
    bao gio chay _shop_gift (keo hang tab). Gio luon chay 1 vong."""
    calls = []
    monkeypatch.setattr(reddots, "red_dots", lambda img, roi=None, **k: [])
    monkeypatch.setattr(reddots, "_shop_gift", lambda ctx: calls.append(1) or 1)
    monkeypatch.setattr(reddots.notify, "leave", lambda ctx: None)
    ctx = types.SimpleNamespace(tap=lambda *a, **k: None, is_home=lambda: False, save_debug=lambda *a: None,
                                shot=lambda: None, ensure_city=lambda: None)
    assert reddots._handle(ctx, "shop_gift", 526, 115) == 1
    assert calls == [1]


SHOP_FX = "tests/fixtures/shop_daily_free_i0.png"


def test_free_text_ocr_variants():
    """29/11 #0: OCR "Mien phi" -> 'mien piti' -> ruong khong bao gio duoc bam."""
    for t in ("mien piti", "mien phi", "mien pht"):
        assert reddots.FREE_RX.search(t), t
    for t in ("gia goc", "toan bo mua", "d125000", ""):
        assert not reddots.FREE_RX.search(t), t


def test_real_daily_tab_only_free_chest(monkeypatch):
    import os

    import pytest

    from bot import ocr
    if not os.path.exists(SHOP_FX) or not ocr.init("C:/Program Files/Tesseract-OCR/tesseract.exe"):
        pytest.skip("thieu anh fixture / Tesseract")
    img = cv2.imread(SHOP_FX)
    assert red_dots(img, reddots.SHOP_TABS) == [(145, 67)]               # tab "Phai mua moi ngay"
    taps = []
    ctx = types.SimpleNamespace(tap=lambda x, y, **k: taps.append((x, y)), dismiss_reward=lambda: None)
    dots = red_dots(img, (0, 125, 540, 700), min_v=150, hue=10)
    assert sum(reddots._free_chest(ctx, img, d) for d in dots) == 1    # chi ruong Mien phi, khong goi tra phi
    (x, y), = taps
    assert 40 < x < 120 and 240 < y < 310


def test_shop_tab_tap_never_ml_blocked():
    import yaml
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    assert "reddots._shop_gift" in cfg["learn"]["skip_exempt"]
