"""Gather: tai trong thay doi theo QUAN DOAN (Odin/Thor/...): chi cap vuot quan doan LON NHAT moi bi bo."""
import time
from types import SimpleNamespace

from bot.modules import gather


class Mem:
    def __init__(self, facts=None):
        self.f = dict(facts or {})

    def fact(self, idx, key, default=None):
        return self.f.get((idx, key), default)

    def set_fact(self, idx, key, value):
        self.f[(idx, key)] = value


def ctx(facts=None):
    return SimpleNamespace(mem=Mem(facts), dev=SimpleNamespace(idx=1))


def test_max_load_keeps_biggest_legion_not_last():
    c = ctx()
    for load in (517590, 44767, 72383):        # 3 doi lien tiep o #1 2026-11-22
        gather.note_load(c, load)
    assert gather.max_load(c) == 517590


def test_load_window_expires_old_max():
    old = time.time() - gather.LOAD_WINDOW_S - 10
    c = ctx({(1, "march_load_max"): [900000, old]})
    gather.note_load(c, 50000)
    assert gather.max_load(c) == 50000


def test_too_big_known_uses_max_load_so_big_levels_are_not_skipped_after_small_legion():
    c = ctx({(1, "mine_cap:oil:8"): 330000, (1, "mine_cap:oil:7"): 260000, (1, "march_load"): 72383})
    gather.note_load(c, 517590, "oil")
    gather.note_load(c, 72383, "oil")                  # quan doan nho vua di: KHONG duoc keo nguong xuong
    assert not gather.too_big_known(c, "oil", 8, 1)
    assert not gather.too_big_known(c, "oil", 7, 1)
    c2 = ctx({(1, "mine_cap:food:8"): 1320000})
    gather.note_load(c2, 517590, "food")
    assert gather.too_big_known(c2, "food", 8, 1)           # khong quan doan nao cho het -> bo qua dung
    assert not gather.too_big_known(c2, "food", 1, 1)       # cap thap nhat luon thu


def test_load_is_per_resource_type():
    """Chu du an 09/12: cung doi, hop kim tai 90K nhung kim loai tai 1,8M -> nho rieng tung loai, loai chua doc = chua biet."""
    c = ctx({})
    gather.note_load(c, 95925, "alloy")
    assert gather.max_load(c, "alloy") == 95925
    assert gather.max_load(c, "metal") is None          # chua doc kim loai -> khong loc truoc bang tai trong hop kim
    gather.note_load(c, 1800000, "metal")
    assert gather.max_load(c, "metal") == 1800000 and gather.max_load(c, "alloy") == 95925
    from bot import gather_rules
    caps = {"metal": [40000, 80000, 160000, 320000, 560000, 800000, 1040000, 1320000]}
    assert gather_rules.best_level(caps, "metal", 1800000, 8, 1) == 8
