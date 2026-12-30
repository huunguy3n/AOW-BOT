"""Chu du an 28/12: hut tai nguyen -> farm doi het kim cuong + goi trong tui ra tai nguyen (anh that #7, #4)."""
import os
import types

import cv2
import pytest

from bot import ocr
from bot.modules import siphon
from bot.modules import siphon_gems as G
from bot.vision import Vision

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIX = os.path.join(ROOT, "tests", "fixtures", "siphon_gems")
TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
needs = pytest.mark.skipif(not (os.path.isdir(FIX) and os.path.isfile(TESS)), reason="thieu anh / tesseract")


@pytest.fixture(autouse=True, scope="module")
def _ocr():
    if os.path.isfile(TESS):
        ocr.init(TESS)


def im(n):
    return cv2.imread(os.path.join(FIX, n + ".png"))


def test_least_kind_alloy_counts_twenty_times():
    assert G.least({"metal": 155_300, "food": 4_000_000, "alloy": 499_500}) == "metal"
    assert G.least({"metal": 3_200_000, "food": 3_900_000, "alloy": 100_000}) == "alloy"    # 2M < 3,2M
    assert G.least({"metal": 3_200_000, "food": 3_900_000, "alloy": 200_000}) == "metal"    # 4M


def test_shop_order_follows_current_stock():
    ks = ["food", "metal", "alloy"]
    assert G.by_stock({"food": 1_000_000, "metal": 3_000_000, "alloy": 100_000}, ks) == ["food", "alloy", "metal"]
    assert G.by_stock({"food": 4_000_000, "metal": 158_000, "alloy": None}, ks) == ["metal", "food", "alloy"]


def test_pick_100k_pack_then_smaller():
    ps = [5, 25, 50, 125, 250, 500, 1250, 2500]
    assert G.pick_pack(ps, 10 ** 9) == 50
    assert G.pick_pack(ps, 50) == 25 and G.pick_pack(ps, 25) == 5 and G.pick_pack(ps, 5) is None
    assert G.pick_pack([125, 250], 10 ** 9) == 125       # goi 100K dang co san (nut "Dung") -> goi nho nhat ban


@needs
def test_reads_resource_screen():
    assert list(G.gem_rows(im("res_alloy")))[:4] == [50, 125, 500, 1250]
    assert list(G.gem_rows(im("res_metal"))) == [25, 125, 250, 500, 1250]
    assert G.gem_rows(im("res_none")) == {}         # farm nha chinh thap: tab hop kim trong
    assert G.read_stock(im("res_alloy"), G.RES_TAB) == {"metal": 3_200_000, "food": 3_900_000, "alloy": 528_500}


@needs
def test_reads_buy_dialog():
    got = {n: (G.dialog_kind(im(n)), G.quantity(im(n)), G.price(im(n)), G.price_red(im(n)))
           for n in ("buy_600", "buy_1410", "buy_25")}
    assert got == {"buy_600": ("food", 200, 600, False), "buy_1410": ("alloy", 47, 1410, False),
                   "buy_25": ("metal", 1, 25, False)}
    assert G.price_red(im("buy_red5"))              # gia 1 chu so "5" do
    assert G.price_red(im("buy_red")) and G.dialog_kind(im("buy_red")) == "alloy"
    assert [G.dialog_kind(im(n)) for n in ("shop_v3", "res_alloy", "bag_res", "bag_other")] == [None] * 4


@needs
def test_vip_shop_buttons():
    v = Vision(os.path.join(ROOT, "templates"), 0.82)
    for n, want in (("shop_v3", [True, True, False]), ("shop_v4", [True, True, True])):   # VIP 3: hop kim con khoa
        i, got = im(n), []
        for kind, bx, dy in G.SHOP:
            p = v.find(i, "siphon/shop_" + kind, th=0.8)
            got.append(G.resources.is_teal(i, bx - 35, int(p[1]) + dy))
        assert got == want
    assert len(v.find_all(im("bag_other"), "siphon/chest", th=0.75)) == 2
    assert len(G.cells(im("bag_res"))) == 20


class Dev:
    idx = 7

    def __init__(self, ctx):
        self.ctx, self.taps = ctx, []

    def tap(self, x, y):
        self.taps.append((x, y))
        if (x, y) == G.MINUS and self.ctx.after:
            self.ctx.frame = self.ctx.after
        if (x, y) in (G.BUY, G.CLOSE):
            self.ctx.frame = "shop_v3"


def fake(frame, after=None):
    c = types.SimpleNamespace(frame=frame, after=after, gems=[], v=Vision(os.path.join(ROOT, "templates"), 0.82))
    c.dev = Dev(c)
    c.shot = lambda: im(c.frame)
    c.save_debug = lambda *a: None
    c.dismiss_reward = lambda *a: 0
    c.mem = types.SimpleNamespace(log_gem=lambda *a: c.gems.append(a))
    return c


@needs
def test_confirm_buys_only_right_kind_and_affordable(monkeypatch):
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    c = fake("buy_600")
    assert G._confirm(c, "food", "Tiem VIP") == 600 and G.BUY in c.dev.taps
    assert c.gems == [(7, "siphon", 600, "Tiem VIP food x200")]
    c = fake("buy_600")                             # bang loai khac -> khong mua
    assert G._confirm(c, "metal", "x") == 0 and G.BUY not in c.dev.taps
    c = fake("buy_red")                             # gia do mai -> khong mua
    assert G._confirm(c, "alloy", "x") == 0 and G.BUY not in c.dev.taps and not c.gems
    c = fake("buy_red", after="buy_1410")           # bot 1 cai la du tien
    assert G._confirm(c, "alloy", "x") == 1410


@needs
def test_confirm_answers_second_question(monkeypatch):
    """28/12 chay that #7: sau nut gia game hoi lai "Ban muon mua 10K thuc pham x 200?"."""
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    assert G.asks_again(im("buy_confirm")) and not G.asks_again(im("buy_600")) and not G.asks_again(im("shop_v3"))
    c = fake("buy_600")
    base = c.dev.tap

    def tap(x, y):
        base(x, y)
        if (x, y) == G.BUY:
            c.frame = "buy_confirm"
        elif (x, y) == G.CONFIRM:
            c.frame = "shop_v3"
    c.dev.tap = tap
    assert G._confirm(c, "food", "x") == 600 and c.dev.taps[-1] == G.CONFIRM


def test_failed_part_does_not_block_the_rest(monkeypatch):
    calls = []
    monkeypatch.setattr(G, "use_items", lambda c, tab, rx, **k: calls.append((tab, rx)) or 2)
    monkeypatch.setattr(G, "vip_shop", lambda c: 1 / 0)
    monkeypatch.setattr(G, "top_up", lambda c: 500)
    monkeypatch.setattr(siphon, "use_bag", lambda c: 3)
    c = types.SimpleNamespace(dev=types.SimpleNamespace(idx=7), ensure_city=lambda: None, save_debug=lambda *a: None)
    assert G.run(c) == {"gems": 500, "bag": 7}
    assert calls == [("res", G.GEM_RX), ("other", G.CHEST_RX)]
