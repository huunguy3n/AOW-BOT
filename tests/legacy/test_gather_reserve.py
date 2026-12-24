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


def _pick(monkeypatch, heroes, cur, idx=0, g=None, loads=None, amount=None):
    monkeypatch.setattr(gather, "has_heroes", lambda img: img in heroes)
    monkeypatch.setattr(gather, "read_load", lambda img, g=None: (loads or {}).get(img))
    c = _PickCtx(cur, idx)
    return gather.pick_legion(c, g or {}, amount), c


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


def test_pick_first_tab_with_enough_load(monkeypatch):
    """15/12 (chu du an): tab 1..5, chon tab dau tien co tuong VA tai trong >= mo; khong bam de xuat."""
    r, c = _pick(monkeypatch, {"1", "2", "4"}, "1", loads={"1": 100, "2": 500, "4": 900}, amount=400)
    assert r == "2" and len(c.taps) == 2 and c.rec == 0


def test_pick_recommends_on_best_tab_when_none_enough(monkeypatch):
    """Khong tab nao du -> chon tab co tuong tai lon nhat roi bam Doi hinh de xuat."""
    r, c = _pick(monkeypatch, {"1", "3"}, "1", loads={"1": 100, "3": 300}, amount=400)
    assert r == "recommended" and c.rec == 1 and c.cur == "3" and len(c.taps) == 6


def test_pick_main_account_keeps_best_tab_without_recommend(monkeypatch):
    """#1 (doi hinh tu xep): khong bam de xuat, giu tab tai lon nhat -> luat tai trong quay ra tim mo thap hon."""
    r, c = _pick(monkeypatch, {"1", "3"}, "1", idx=1, loads={"1": 100, "3": 300}, amount=400)
    assert r == "3" and c.rec == 0 and c.cur == "3"


# ---------- 18/12: #1 bo buoc phan quan vi so quan doan cu ----------
def _idle_ctx(reads):
    from types import SimpleNamespace
    facts, moves = {}, []
    return SimpleNamespace(march_full=lambda: reads.pop(0), ensure_world=lambda: moves.append("world"),
                           dev=SimpleNamespace(idx=1), facts=facts, moves=moves,
                           mem=SimpleNamespace(set_fact=lambda i, k, v: facts.__setitem__(k, v)))


def test_no_idle_rechecks_on_world_map():
    from bot.modules import rebels
    c = _idle_ctx([False])                             # doc tren BAN DO (so trong tri nho sai ca 2 chieu: 19/12)
    assert not rebels.no_idle(c) and c.moves == ["world"] and not c.facts
    c = _idle_ctx([True])                              # day that -> thu thap phai de danh
    assert rebels.no_idle(c) and "rebels_starved" in c.facts


def test_reserve_top_legion_until_daily_target(monkeypatch):
    """19/12: #1 (co legion_levels) de danh ca khi phan quan chua tung thieu quan doan; du luot -> gui het."""
    monkeypatch.setattr(warday, "gather_day", lambda cfg, now=None: False)
    rc = {"rebels": {"min_hq_level": 15, "daily_target": 5, "legion_levels": {"1": 30, "2": 25}}}
    assert gather.rebels_reserve(ctx(cfg=rc)) == 1
    assert gather.rebels_reserve(ctx(done=5, cfg=rc)) == 0


def test_top_legion_from_table():
    from bot.modules import rebels
    assert rebels.top_legion({"legion_levels": {"2": 25, "1": 30, "3": 25}}) == "1"
    assert rebels.top_legion({"legion_levels": {"2": 25, "4": 30}}) == "4" and rebels.top_legion({}) is None
