"""18/12/2026 (chu du an): dang o man huan luyen -> doi loai linh bang tab co cham do, khong thoat ra bam icon."""
import types
from pathlib import Path

import cv2
import pytest

from bot.modules import train


def test_tabs_on_owner_image():
    f = Path("tests/fixtures/train/three_dots_i1.png")
    if not f.exists():
        pytest.skip("thieu anh fixture")
    assert train.tabs(cv2.imread(str(f))) == (1, [0, 1, 2])
    assert train.tabs("khung gia") == (None, [])


def test_parse_tier_two_lines():
    assert train.parse_tier("Xe tang bac\n4") == 4 and train.parse_tier("Quan linh\nbac 1") == 1
    assert train.parse_tier("Tank bac 10") == 10 and train.parse_tier("") is None and train.parse_tier("bac 99") is None


class Game:
    """3 nha linh; dots = tab ranh; results = ket qua luyen tung tab."""

    def __init__(self, monkeypatch, results, dots=(0, 1, 2), stuck=(), has_tabs=True):
        self.sel, self.dots, self.opens, self.order = 1, set(dots), 0, []
        self.facts = {}
        self.ctx = types.SimpleNamespace(
            cfg={"train": {}}, dev=types.SimpleNamespace(idx=1), ensure_city=lambda: None, back_out=lambda: None,
            help_and_free=lambda **k: None, tap=self.tap, _img=None, shot=lambda: None,
            mem=types.SimpleNamespace(fact=lambda i, k: self.facts.get(k),
                                      set_fact=lambda i, k, v: self.facts.__setitem__(k, v)))
        self.stuck, self.results = stuck, results
        monkeypatch.setattr(train.time, "sleep", lambda s: None)
        monkeypatch.setattr(train, "queue_full", lambda c: False)
        monkeypatch.setattr(train, "wait_tab",
                            lambda c, want=None, timeout=0: (self.sel if has_tabs else None, sorted(self.dots)))
        monkeypatch.setattr(train, "train_here", self.here)
        monkeypatch.setattr(train, "train_once", self.once)

    def tap(self, x, y, **k):
        k = train.TAB_X.index(x)
        if k not in self.stuck:
            self.sel = k

    def once(self, ctx, tc):
        self.opens += 1
        ctx._train_tab = self.sel
        return self.here(ctx, tc)

    def here(self, ctx, tc):
        self.order.append(self.sel)
        r = self.results[self.sel]
        if r is True:
            self.dots.discard(self.sel)
        return r


def test_all_three_trained_with_one_open(monkeypatch):
    g = Game(monkeypatch, [True, True, True])
    assert train.run(g.ctx) == 3 and g.opens == 1 and g.order == [1, 0, 2]


def test_full_type_does_not_stop_the_others(monkeypatch):
    g = Game(monkeypatch, [True, "full", "full"])
    assert train.run(g.ctx) == 1 and g.order == [1, 0, 2] and train.FULL_FACT not in g.facts


def test_tab_without_dot_is_not_tapped(monkeypatch):
    g = Game(monkeypatch, [True, True, True], dots=(1,))
    assert train.run(g.ctx) == 1 and g.order == [1]


def test_all_full_waits_before_reopening(monkeypatch):
    g = Game(monkeypatch, ["full"] * 3)
    assert train.run(g.ctx) == 0 and g.opens == 1
    assert train.run(g.ctx) == 0 and g.opens == 1


def test_stuck_tab_and_no_res_stop(monkeypatch):
    g = Game(monkeypatch, [True, True, True], stuck=(0,))
    assert train.run(g.ctx) == 2 and g.order == [1, 2]
    g = Game(monkeypatch, [True, "no_res", True])
    assert train.run(g.ctx) == 0 and g.order == [1]


def test_no_tab_row_falls_back_to_queue_panel(monkeypatch):
    g = Game(monkeypatch, [True, True, True], has_tabs=False)
    g.ctx.cfg["train"]["max_queues"] = 3
    assert train.run(g.ctx) == 3 and g.opens == 3


class Screen:
    """Man huan luyen gia: hang the (cuon duoc) + tab; cham the / doi tab doi cap dang chon."""
    XS = [100, 205, 308, 410]

    def __init__(self, monkeypatch, top, dead_cards=False, tab_refocus=True):
        self.top, self.tier, self.first, self.sel = top, 3, 1, 1
        self.dead, self.refocus, self.taps = dead_cards, tab_refocus, []
        self.ctx = types.SimpleNamespace(
            tap=self.tap, find=lambda n, **k: (1, 1, 1), shot=lambda: None,
            dev=types.SimpleNamespace(idx=3, swipe=self.swipe))
        monkeypatch.setattr(train.time, "sleep", lambda s: None)
        monkeypatch.setattr(train, "read_tier", lambda c: self.tier)
        monkeypatch.setattr(train, "wait_tab", lambda c, want=None, timeout=0: (self.sel, []))

    def swipe(self, x0, y0, x1, y1, ms):
        self.first = max(1, min(self.top - 3, self.first + round((x0 - x1) / 103)))

    def tap(self, x, y, **k):
        self.taps.append((x, y))
        if y == train.TAB_Y:
            self.sel = train.TAB_X.index(x)
            self.tier = self.top if self.refocus else self.tier
        elif not self.dead:
            self.tier = self.first + min(range(4), key=lambda i: abs(self.XS[i] - x))


@pytest.mark.parametrize("top", [4, 5, 7])
def test_back_to_highest_tier_without_leaving(monkeypatch, top):
    g = Screen(monkeypatch, top)
    assert train.back_to_focus(g.ctx, {}, top) and g.tier == top
    assert all(y != train.TAB_Y for _, y in g.taps)


def test_back_to_highest_tier_by_tab_bounce_then_gives_up(monkeypatch):
    g = Screen(monkeypatch, 4, dead_cards=True)
    assert train.back_to_focus(g.ctx, {}, 4) and g.sel == 1
    g = Screen(monkeypatch, 4, dead_cards=True, tab_refocus=False)
    assert not train.back_to_focus(g.ctx, {}, 4)


def test_t3_full_continues_on_same_screen(monkeypatch):
    g = Screen(monkeypatch, 4)
    g.tier = 4
    g.ctx._train_tab = 1
    monkeypatch.setattr(train.ocr, "text", lambda *a, **k: "")
    monkeypatch.setattr(train.ocr, "amount", lambda t: 31743)
    assert train.pick_auto(g.ctx, {"tier": 3}, 1, 10000) == 4


def test_late_red_dot_is_seen_on_second_look(monkeypatch):
    g = Game(monkeypatch, [True, True, True])
    looks = []

    def wait_tab(c, want=None, timeout=0):
        looks.append(1)
        late = g.order == [1, 0] and len([x for x in looks if x]) % 2 == 1
        return g.sel, [] if late else sorted(g.dots)
    monkeypatch.setattr(train, "wait_tab", wait_tab)
    assert train.run(g.ctx) == 3 and g.opens == 1


def test_kind_the_teams_lack_is_trained_first(monkeypatch):
    """28/12/2026 (chu du an): doi thieu linh T3 -> luyen loai do truoc."""
    g = Game(monkeypatch, {0: True, 1: True, 2: True})
    g.facts["t3_fill"] = {"lack": {"0": 100, "2": 6000}}
    assert train.run(g.ctx) == 3 and g.order == [1, 2, 0]   # dang dung o tab 1, con lai xep theo so thieu


def test_lacking_kind_trains_t3_without_known_capacity(monkeypatch):
    facts = {"t3_fill": {"lack": {"1": 500}, "need": {"1": 13550}}}
    ctx = types.SimpleNamespace(dev=types.SimpleNamespace(idx=1), _train_tab=1, shot=lambda: None,
                                mem=types.SimpleNamespace(fact=lambda i, k: facts.get(k), set_fact=facts.__setitem__))
    monkeypatch.setattr(train, "pick_tier_auto", lambda *a: None)
    monkeypatch.setattr(train, "t3_full_recent", lambda *a: False)
    monkeypatch.setattr(train, "select_t3", lambda *a: True)
    monkeypatch.setattr(train.ocr, "text", lambda *a, **k: "9,000")
    assert train.pick_auto(ctx, {"tier": 3}, 1, None) == 3
    ctx._train_tab = 0                                      # loai khong thieu: giu luat cu
    assert train.pick_auto(ctx, {"tier": 3}, 1, None) is None


def test_clock_of_running_batch():
    f = Path("tests/fixtures/train/busy_t3_i12.png")
    if not f.exists():
        pytest.skip("thieu anh fixture")
    from bot import ocr
    ocr.init(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if not ocr._ok:
        pytest.skip("khong co Tesseract")
    assert train.read_left(cv2.imread(str(f))) == 5586      # 01:33:06
