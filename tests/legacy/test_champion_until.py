"""23/12: cham do Quan quan tuan khong tat -> nho gio mo tran, toi do moi vao lai."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import champion as C

F = Path(__file__).resolve().parents[1] / "fixtures" / "champion" / "countdown.png"


class Mem(dict):
    def fact(self, idx, k):
        return self.get(k)

    def __bool__(self):
        return True

    def set_fact(self, idx, k, v):
        self[k] = v


def ctx_for(img, mem):
    return types.SimpleNamespace(cfg={}, mem=mem, dev=types.SimpleNamespace(idx=2), shot=lambda: img,
                                 tap=lambda *a, **k: None, is_home=lambda: True, save_debug=lambda t: None,
                                 back_out=lambda n: None)


def test_done_then_skip_until_match(monkeypatch):
    if not F.exists() or not ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe"):
        pytest.skip("can anh fixture va Tesseract")
    img = cv2.imread(str(F))
    assert C.countdown(img) == 13 * 3600 + 13 * 60 + 10
    mem = Mem()
    ctx = ctx_for(img, mem)

    def fake_handle(c, n):
        c._champion_done = True
        return 0
    monkeypatch.setattr(C, "screen_of", lambda c, i: "schedule")
    monkeypatch.setattr(C, "handle", fake_handle)
    assert C.from_tab(ctx) == 0 and mem["champion_until"] and C.skipping(ctx)
    assert C.from_tab(ctx) == C.SKIP
