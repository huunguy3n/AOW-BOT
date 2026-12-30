import glob
import types

import cv2
import pytest

from bot import vision
from bot.modules import boss_rally, notify


def test_turns_left():
    assert boss_rally.turns_left("tap ket tan cong (3/3)") == 3
    assert boss_rally.turns_left("tap ket tan cong (0/3)") == 0
    assert boss_rally.turns_left("tap ket tan cong") is None


def test_pick_hero_button_template():
    shots = glob.glob("logs/shots/*-i17-recruit_dot_left.png")
    if not shots:
        pytest.skip("thieu anh")
    ctx = types.SimpleNamespace(v=vision.Vision("templates"))
    x, y = notify._pick_button(ctx, cv2.imread(sorted(shots)[-1]))
    assert abs(x - 270) < 40 and 700 < y < 750


def test_custom_tab_offscreen_dot_is_ignored(monkeypatch):
    """Cham do cua tab cao cap lo nua ngoai man (63,843) -> tam x = -24: khong duoc bam."""
    cands = notify.custom_tab_candidates([(63, 843), (290, 843)], [])
    assert [c for c in cands if 40 <= c[0] <= 500] == [(203, 927)]


def test_boss_popup_button_is_inside_roi():
    from bot import buttons, ocr
    path = "logs/shots/20261231-185646-i15-boss_no_popup.png"
    exe = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if not glob.glob(path) or not glob.glob(exe):
        pytest.skip("thieu anh hoac Tesseract")
    ocr.init(exe)
    btn = buttons.with_text(cv2.imread(path), r"tap\s*ket\s*tan", boss_rally.POPUP_ROI)
    assert btn and abs(btn[0].y - 752) < 10


def test_visit_in_last_hour():
    class Mem:
        f = None

        def fact(self, idx, key):
            return self.f

    m, cfg, now = Mem(), {"alliance": {"boss_within_h": 1}}, 1_000_000.0
    m.f = {"end": now + 10 * 3600}
    assert boss_rally.visit_at(m, 1, cfg, now) == now + 9 * 3600
    m.f = {"end": now + 2000, "tried": now - 60}
    assert boss_rally.visit_at(m, 1, cfg, now) == now - 60 + boss_rally.RETRY_S
    m.f = {"end": now + 2000, "sent": True}
    assert boss_rally.visit_at(m, 1, cfg, now) is None
    m.f = {"end": now + 100}
    assert boss_rally.visit_at(m, 1, cfg, now) is None


def test_boss_timer():
    path = "tests/fixtures/ally_boss_i1.png"
    exe = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if not glob.glob(path) or not glob.glob(exe):
        pytest.skip("thieu anh hoac Tesseract")
    from bot import ocr
    ocr.init(exe)
    assert boss_rally.time_left(cv2.imread(path)) == 5 * 3600 + 46 * 60 + 39
