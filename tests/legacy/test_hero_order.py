"""24/12 (chu du an): tang cap tuong lan luot theo o, chi so quan doan x 3 tuong."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import hero_up, notify

ROOT = Path(__file__).resolve().parents[2]
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def test_slots_follow_legion_count():
    assert len(hero_up.slots(2)) == 6 and len(hero_up.slots(3)) == 9
    assert hero_up.slots(2)[:5] == [(69, 172), (203, 172), (336, 172), (470, 172), (69, 392)]


def test_capped_reads_red_condition_line():
    f = ROOT / "tests" / "fixtures" / "rally" / "hero_capped.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    img = cv2.imread(str(f))
    assert hero_up.capped(img)
    assert not hero_up.capped(img * 0)


class Ctx:
    """Danh sach Tuong <-> chi tiet: cham the thi mo, back thi ve."""
    def __init__(self):
        self.on_list, self.opened = True, []
        self.v = types.SimpleNamespace(find=lambda img, name: (270, 27) if img == "list" else None)

    def shot(self):
        return "list" if self.on_list else "detail"

    def tap(self, x, y, **k):
        self.on_list = False
        self.opened.append((x, y))

    def tap_first(self, *a, **k):
        self.on_list = True

    def _known_march_total(self):
        return 2


@pytest.mark.parametrize("capped,opened", [([False], 1), ([True, True, False], 3), ([True] * 6, 6)])
def test_next_hero_only_after_limit(monkeypatch, capped, opened):
    seq = iter(capped)
    monkeypatch.setattr(notify, "hero_detail", lambda ctx, **k: 1)
    monkeypatch.setattr(hero_up, "capped", lambda img: next(seq))
    ctx = Ctx()
    assert notify.level_in_order(ctx) == opened
    assert ctx.opened == hero_up.slots(2)[:opened]
