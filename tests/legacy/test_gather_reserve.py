from types import SimpleNamespace

from bot.modules import gather, warday


class Mem:
    def __init__(self, done=0):
        self.f = {}
        self.done = done

    def fact(self, idx, key, default=None):
        return self.f.get((idx, key), default)

    def set_fact(self, idx, key, value):
        self.f[(idx, key)] = value

    def query(self, sql, args=()):
        if "FROM runs" in sql:
            return [(str(self.done),)] if self.done else []
        return []


def ctx(hq=30, done=0, cfg=None):
    c = {"rebels": {"min_hq_level": 15, "daily_target": 5}, "modules": {"rebels": True}, "schedule": {}}
    c.update(cfg or {})
    m = Mem(done)
    m.set_fact(1, "hq_level", hq)
    return SimpleNamespace(cfg=c, mem=m, dev=SimpleNamespace(idx=1))


def test_reserve_when_rebels_due(monkeypatch):
    monkeypatch.setattr(warday, "gather_day", lambda cfg, now=None: False)   # khong phu thuoc hom nay co la thu 2
    c = ctx()
    # 07/12: phan quan chua tung thieu quan doan hom nay -> gui het (khong de danh)
    assert gather.rebels_reserve(c) == 0
    import time
    c.mem.set_fact(1, "rebels_starved", time.time())   # phan quan vua het quan doan ranh -> de danh 1
    assert gather.rebels_reserve(c) == 1 and c.mem.fact(1, "rebels_reserve") == 1
    c.mem.set_fact(1, "rebels_starved", time.time() - 3 * 86400)   # thieu tu hom truoc -> khong tinh
    assert gather.rebels_reserve(c) == 0


def test_no_reserve_when_low_hq_done_or_disabled():
    assert gather.rebels_reserve(ctx(hq=7)) == 0                       # nha chinh < 15
    assert gather.rebels_reserve(ctx(done=5)) == 0                     # du 5 luot hom nay
    assert gather.rebels_reserve(ctx(cfg={"rebels": {"reserve_legion": False}})) == 0
    assert gather.rebels_reserve(ctx(cfg={"modules": {"rebels": False}})) == 0


class _PickCtx:
    """Man Cai dat Quan doan gia: anh = so tab dang chon."""
    def __init__(self, cur, idx=0):
        self.cur, self.taps, self.rec = cur, [], 0
        self.v = SimpleNamespace()
        self.dev = SimpleNamespace(idx=idx)

    def shot(self):
        return self.cur

    def find(self, *a, **k):
        return None

    def tap(self, x, y, wait=0):
        from bot.modules import rebels
        self.taps.append((x, y))
        self.cur = {v: k for k, v in rebels.LEGION_TABS.items()}[x]

    def tap_tpl(self, name, **k):
        self.rec += 1
        return True


def _pick(monkeypatch, heroes, cur, idx=0, g=None):
    monkeypatch.setattr(gather, "has_heroes", lambda img: img in heroes)
    c = _PickCtx(cur, idx)
    return gather.pick_legion(c, g or {}), c


def test_pick_keeps_formation_when_always_pick_off(monkeypatch):
    r, c = _pick(monkeypatch, {"2"}, "2", g={"always_pick_tab": False})
    assert r == "keep" and c.taps == [] and c.rec == 0        # KHONG bam Doi hinh de xuat


def test_pick_always_taps_a_tab_first(monkeypatch):
    """12/12: mac dinh luon bam chon tab (tu tab 1) roi moi thu thap, ke ca khi tab dang mo da co tuong."""
    r, c = _pick(monkeypatch, {"2"}, "2")
    assert r == "2" and len(c.taps) == 2 and c.rec == 0


def test_pick_goes_through_tabs_to_one_with_heroes(monkeypatch):
    r, c = _pick(monkeypatch, {"3"}, "1")
    assert r == "3" and len(c.taps) == 3 and c.rec == 0


def test_pick_recommends_only_for_farm_without_heroes(monkeypatch):
    r, c = _pick(monkeypatch, set(), "1")
    assert r == "recommended" and c.rec == 1
    r, c = _pick(monkeypatch, set(), "1", idx=1)              # TK chinh: khong xep lai doi hinh
    assert r is None and c.rec == 0
