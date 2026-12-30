"""28/12 (chu du an): ghi nhan server cua tung tai khoan, hien o danh sach may."""
import os
import types

import cv2
import pytest

from bot import ocr, rebelmap
from bot.modules import observe

FIX = os.path.join(os.path.dirname(__file__), "..", "fixtures", "profile")
TESS = "C:/Program Files/Tesseract-OCR/tesseract.exe"
need = pytest.mark.skipif(not (os.path.isdir(FIX) and os.path.exists(TESS)), reason="thieu anh fixture hoac Tesseract")


class Mem:
    def __init__(self):
        self.f = {}

    def fact(self, i, k, default=None):
        return self.f.get(k, default)

    def set_fact(self, i, k, v):
        self.f[k] = v


def _ctx(img, mem, taps=None, done=True):
    return types.SimpleNamespace(mem=mem, dev=types.SimpleNamespace(idx=5), cfg={"modules": {"tutorial": True}},
                                 store=types.SimpleNamespace(inst=lambda i: {"tutorial_done": done}),
                                 ensure_city=lambda: None, shot=lambda: img,
                                 tap=lambda *a, **k: taps.append(a))


def test_parse():
    assert observe.parse_profile("[Wee] abc9", "ServerID #48:Thoi khac") == {
        "server": 48, "server_name": "Thoi khac", "name": "abc9", "ally": "Wee"}
    assert observe.parse_profile("abc", "ServerID #32")["ally"] is None
    assert observe.parse_profile("[Wee] abc9", "Cap Xuong kien truc: 25") is None
    assert rebelmap.parse_server("#48X:319Y:384") == 48 and rebelmap.parse_server("X:319Y:384") is None


@need
def test_real_screens_read_once():
    ocr.init(TESS)
    for f, n in (("s48_i14.png", 48), ("s32_i10.png", 32)):
        mem, taps = Mem(), []
        ctx = _ctx(cv2.imread(os.path.join(FIX, f)), mem, taps)
        p = observe.read_profile(ctx)
        assert p["server"] == mem.f["server"] == n and p["name"] and p["ally"]
        assert observe.read_profile(ctx) is None and len(taps) == 1        # da co -> khong mo lai


@need
def test_map_bar_and_failed_read_not_repeated():
    ocr.init(TESS)
    world = cv2.imread(os.path.join(FIX, "world_s48.png"))
    assert rebelmap.server_no(world) == 48
    mem, taps = Mem(), []
    ctx = _ctx(world, mem, taps)
    assert observe.read_profile(ctx) is None and observe.read_profile(ctx) is None and len(taps) == 1
    assert observe.read_profile(_ctx(world, Mem(), taps, done=False)) is None and len(taps) == 1   # tan thu


def test_server_changes_only_when_seen_twice(monkeypatch):
    mem = Mem()
    ctx = _ctx(None, mem)
    seq = iter([32, 48, 32, 48, 48, None])
    monkeypatch.setattr(rebelmap, "server_no", lambda img: next(seq))
    got = []
    for _ in range(6):
        observe.note_server(ctx, None)
        got.append(mem.f["server"])
    assert got == [32, 32, 32, 32, 48, 48]
