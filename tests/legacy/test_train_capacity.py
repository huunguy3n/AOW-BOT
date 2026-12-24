"""23/12 chu du an: muc luyen theo suc chua quan doan (nha chinh + so quan doan), khong con T3 co dinh 1200 / doi."""
import types
from pathlib import Path

import cv2
import pytest

from bot import ocr
from bot.modules import gather, train

ROOT = Path(__file__).resolve().parents[2]
TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


class Mem(dict):
    def __bool__(self):          # tri nho that luon "co", dict rong thi khong
        return True

    def fact(self, i, k, d=None):
        return self.get((i, k), d)

    def set_fact(self, i, k, v):
        self[(i, k)] = v


def _ctx(hq, march_total, caps=None, tab=0):
    m = Mem()
    ctx = types.SimpleNamespace(mem=m, dev=types.SimpleNamespace(idx=5), _train_tab=tab,
                                store=types.SimpleNamespace(inst=lambda i: {"hq_level": hq, "march_total": march_total}))
    if caps:
        gather.note_caps(ctx, caps, now=1000)
    return ctx


def test_targets_by_corps_and_main_corps():
    ctx = _ctx(12, 2, [4250, 4000, None])
    assert train.target_for(ctx, {}, 3) == 8500           # duoi 19: 2 quan doan
    assert train.target_for(ctx, {}, 5) == 4250           # T4+: 1 quan doan chinh
    ctx._train_tab = 1
    assert train.target_for(ctx, {}, 3) == 8000
    assert train.target_for(_ctx(19, 2, [5000] * 3), {}, 3) == 15000
    assert train.target_for(_ctx(30, 5, [100000] * 3), {}, 3) == 500000


def test_unknown_capacity_no_limit():
    """23/12 chu du an "tat config gioi han quan doan": khong con moc co dinh, ke ca gia tri cu trong settings.json."""
    assert train.target_for(_ctx(12, 2), {"troops_per_march": 6001}, 3) is None


def test_note_caps_keeps_biggest_until_old():
    ctx = _ctx(12, 2, [4250, None, 3000])
    gather.note_caps(ctx, [2000, 4000, None], now=2000)
    assert ctx.mem.fact(5, gather.CAP_FACT)["cap"] == [4250, 4000, 3000]
    gather.note_caps(ctx, [2000, None, None], now=1000 + gather.LOAD_WINDOW_S + 1)
    assert ctx.mem.fact(5, gather.CAP_FACT)["cap"] == [2000, 4000, 3000]


def test_parse_cap():
    assert gather.parse_cap("5111398/111,398") == 111398
    assert gather.parse_cap("0/0") is None
    assert gather.parse_cap("111398") is None


@pytest.mark.parametrize("name,y,want", [("loot_legion_i1", 423, [111398] * 3), ("legion_empty_i1", 445, [None] * 3)])
def test_read_caps_real(name, y, want):
    f = ROOT / "tests" / "fixtures" / f"{name}.png"
    if not f.exists() or not TESS.exists():
        pytest.skip("anh / Tesseract chi co tren may chu du an")
    ocr.init(str(TESS))
    assert gather.read_caps(cv2.imread(str(f)), y) == want
