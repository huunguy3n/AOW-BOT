"""Chu du an 20/12: Tinh bao - tiep te co gioi han rieng 2/2, khong cong vao quan doan; nho mau thua / mau bi khoa; lam
tiep ghim moi toi khi het."""
import types

import pytest

from bot import intel_pins
from bot import intel_rules as IR
from bot.modules import notify


class Mem:
    def __init__(self, **facts):
        self.facts = {"hq_level": 12, **facts}

    def fact(self, idx, key, default=None):
        return self.facts.get(key, default)

    def set_fact(self, idx, key, value):
        self.facts[key] = value


class V:
    def __init__(self, ctx):
        self.ctx = ctx

    def has(self, name):
        return True

    def find(self, img, name, **k):
        return (270, 300, 0.95) if name in self.ctx.seen else None

    def find_all(self, img, name, **k):
        return [(x, y, 0.9) for (x, y) in self.ctx.pins] if name == "intel/pin_base" else []


class Ctx:
    """Ban do Tinh bao gia: pins {(x, y): lop}; `marches` = so doc that tren ban do the gioi."""

    def __init__(self, pins, mem=None, marches=None):
        self.pins, self.mem, self.marches = dict(pins), mem, marches
        self.seen, self.taps, self.looks, self.sent = {"intel/title"}, [], 0, 0
        self.cfg, self.dev = {"notify": {}}, types.SimpleNamespace(idx=0)
        self.v, self.POPUP_CLOSERS = V(self), []

    def shot(self):
        return "img"

    def find(self, name, **k):
        return (1, 1, 1) if name in self.seen else None

    def tap(self, x, y, **k):
        self.taps.append((x, y + 35))

    def tap_tpl(self, name, **k):
        self.seen.discard(name)
        return True

    def back_out(self, *a):
        pass

    close_popups = ensure_world = back_out

    def read_marches(self):
        self.looks += 1
        return self.marches

    def march_sent(self):
        self.sent += 1


@pytest.fixture
def run(monkeypatch):
    now = [1_800_000_000.0]
    monkeypatch.setattr(notify.time, "time", lambda: now[0])
    monkeypatch.setattr(notify.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(notify, "energy", lambda c: 99)
    monkeypatch.setattr(notify, "done_ticks", lambda img: [])
    monkeypatch.setattr(intel_pins, "find_pins", lambda img, v: [
        intel_pins.Pin(x, y - intel_pins.BASE_DY, *cls.split("-"), 1.0) for (x, y), cls in v.ctx.pins.items()])

    def go(ctx, result, max_n=60):
        """result(cls, ctx) -> ket qua ghim; -> [lop da bam]. Ghim lam xong bien khoi ban do."""
        log = []

        def mission(c):
            pos = c.taps[-1]
            cls = c.pins[pos]
            r = result(cls, c)
            log.append((cls, now[0]))
            if r == "picked":
                notify._pickups(c).add(now[0], pos)
            if r in IR.DONE:
                c.pins.pop(pos, None)
            return r
        monkeypatch.setattr(notify, "intel_mission", mission)
        notify.intel(ctx, max_n)
        go.log = log
        return [c for c, _ in log]
    return go


def test_two_supplies_first_then_rebels_then_campaign(run):
    c = Ctx({(100, 200): "guns-green", (200, 300): "skull-blue", (300, 400): "crate-blue", (400, 500): "crate-gold"})
    res = {"guns": "win", "skull": "marched", "crate": "picked"}
    assert run(c, lambda cls, _: res[cls.split("-")[0]]) == ["crate-blue", "crate-gold", "skull-blue", "guns-green"]
    assert run.log[0][1] == run.log[1][1]               # 2 tiep te gui lien nhau, khong cho


def test_third_supply_waits_while_other_pins_are_done(run):
    c = Ctx({(100, 200): "crate-blue", (200, 300): "crate-blue", (300, 400): "crate-blue", (400, 500): "guns-green"})
    got = run(c, lambda cls, _: "picked" if cls.startswith("crate") else "win")
    assert got == ["crate-blue", "crate-blue", "guns-green", "crate-blue"]


def test_full_legions_do_not_block_supplies(run):
    c = Ctx({(100, 200): "skull-blue", (200, 300): "crate-blue", (300, 400): "crate-gold"}, marches=(2, 2))
    c.intel_no_legion = True
    assert run(c, lambda cls, _: "picked") == ["crate-blue", "crate-gold"]
    assert 1 <= c.looks <= 2                            # chi nhin lai so quan doan (cach >= 60 s), khong cho quan ve


def test_legion_really_free_continues_rebels(run):
    c = Ctx({(100, 200): "skull-blue", (200, 300): "skull-gold"}, marches=(1, 2))
    c.intel_no_legion = True                            # tri nho ghi het quan doan, ban do that 1/2
    assert sorted(run(c, lambda cls, _: "marched")) == ["skull-blue", "skull-gold"]


def test_departure_counts_one_legion_once(monkeypatch):
    monkeypatch.setattr(notify, "march_limit_toast", lambda x: False)
    c = Ctx({})
    seq = [None, (1, 2)]                                # truoc: khong doc duoc; sau: 1/2 DA gom doi vua gui
    c.read_marches = lambda: seq.pop(0)
    c.seen.add("gather/btn_march")
    assert notify.confirm_departure(c, "gather/btn_march") == "marched" and c.sent == 0


def test_supply_departure_never_reads_legions(monkeypatch):
    monkeypatch.setattr(notify, "march_limit_toast", lambda x: False)
    c = Ctx({}, marches=(2, 2))
    c.seen.add("intel/btn_pickup")
    assert notify.confirm_departure(c, "intel/btn_pickup", ok="picked") == "picked"
    assert c.looks == 0 and c.sent == 0


def test_supply_limit_toast_is_not_no_march(monkeypatch):
    monkeypatch.setattr(notify, "march_limit_toast", lambda x: True)
    c = Ctx({})
    c.seen.add("intel/btn_pickup")
    assert notify.confirm_departure(c, "intel/btn_pickup", ok="picked") == IR.PICKUP_BUSY
    assert not notify._pickups(c).can_pick(notify.time.time())


@pytest.mark.parametrize("r", ["lose", "skip"])
def test_campaign_color_dropped_after_one_loss(run, r):
    mem = Mem(resources={"power": 1000000})
    c = Ctx({(100, 200): "guns-purple", (200, 300): "guns-purple", (300, 400): "guns-green"}, mem)
    assert run(c, lambda cls, _: r if cls == "guns-purple" else "win") == ["guns-purple", "guns-green"]
    assert run(Ctx({(150, 250): "guns-purple"}, mem), lambda *_: "win") == []      # luot ghe sau cung khong bam
    mem.facts["resources"] = {"power": 1060000}
    assert run(Ctx({(150, 250): "guns-purple"}, mem), lambda *_: "win") == ["guns-purple"]


def test_locked_supply_color_remembered(run):
    mem = Mem()
    pins = {(100, 200): "crate-gold", (200, 300): "crate-gold", (300, 400): "crate-blue"}
    got = run(Ctx(pins, mem), lambda cls, _: IR.LOCKED if cls == "crate-gold" else "picked")
    assert got == ["crate-gold", "crate-blue"]
    assert run(Ctx({(100, 250): "crate-gold"}, mem), lambda *_: "picked") == []
    mem.facts["hq_level"] = 13                          # nha chinh len cap -> xem lai
    assert run(Ctx({(100, 250): "crate-gold"}, mem), lambda *_: "picked") == ["crate-gold"]


def test_grey_button_while_two_are_out_is_not_remembered():
    c = Ctx({}, Mem())
    notify.note_locked(c, IR.LOCKED, "crate-gold", busy=True)
    notify.note_locked(c, IR.LOCKED, "guns-gold")
    assert notify.locked_classes(c) == {}


def test_new_points_until_none_left(run):
    c = Ctx({(100, 200): "guns-green"})
    left = [8]

    def spawn(cls, ctx):
        if left[0]:
            left[0] -= 1
            ctx.pins[(100 + 40 * left[0], 300)] = "guns-green"
        return "win"
    assert len(run(c, spawn)) == 9                      # truoc day dung sau 3 lan quet lai


def test_point_born_after_last_supply_returns(run):
    c = Ctx({(100, 200): "crate-blue"})
    t0 = notify.time.time()
    real = c.shot

    def shot():
        if notify.time.time() - t0 > 40 and not getattr(c, "born", False):
            c.born = True
            c.pins[(300, 300)] = "guns-green"
        return real()
    c.shot = shot
    assert run(c, lambda cls, _: "picked" if cls.startswith("crate") else "win") == ["crate-blue", "guns-green"]


def test_log_line_with_class_still_counted():
    assert IR.parse_log(["2026-12-20 00:35:06 INFO [#0] Tinh bao: locked (crate-gold)"]) == {"locked": 1}
