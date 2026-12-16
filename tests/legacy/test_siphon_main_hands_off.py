"""14/12 (chu du an tu dang nhap tai khoan chinh bang dien thoai): dang hut -> bot khong dang nhap tai khoan chinh."""
from bot.modules import siphon


class Store:
    def __init__(self, phases):
        self.p = phases

    def inst(self, i):
        return {siphon.PHASE_KEY: self.p.get(i)}


CFG = {"siphon": {"main_idx": 1}}


def test_main_off_only_while_siphoning():
    ids = [0, 1, 2, 3]
    assert siphon.main_off(Store({}), CFG, 1, ids) is None
    for ph in (siphon.GO, siphon.OUT, siphon.BACK):
        assert siphon.main_off(Store({2: ph}), CFG, 1, ids)
    assert siphon.main_off(Store({2: siphon.OUT}), CFG, 3, ids) is None     # farm van chay


def test_main_off_can_be_disabled():
    cfg = {"siphon": {"main_idx": 1, "main_hands_off": False}}
    assert siphon.main_off(Store({2: siphon.OUT}), cfg, 1, [1, 2]) is None
