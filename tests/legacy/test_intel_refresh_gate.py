"""Chu du an 16/12: bang Tinh bao hien "Lam moi lan sau" -> lam het ghim thi khong mo lai toi gio do."""
from types import SimpleNamespace

from bot import intel_watch


class _Mem:
    def __init__(self):
        self.f = {}

    def fact(self, idx, k, d=None):
        return self.f.get((idx, k), d)

    def set_fact(self, idx, k, v):
        self.f[(idx, k)] = v


def test_mark_empty_waits_for_refresh():
    m = _Mem()
    ctx = SimpleNamespace(mem=m, dev=SimpleNamespace(idx=3))
    assert intel_watch.mark_empty(ctx, now=100) is None          # chua doc duoc gio lam moi -> khong cho
    m.set_fact(3, "intel_next_refresh", 5000)
    t = intel_watch.mark_empty(ctx, now=100)
    assert t and intel_watch.empty_until(m, 3, 200) == t
    assert intel_watch.empty_until(m, 3, t + 1) is None          # qua gio lam moi -> mo lai


def test_refresh_in_past_is_ignored():
    m = _Mem()
    m.set_fact(1, "intel_next_refresh", 50)
    assert intel_watch.mark_empty(SimpleNamespace(mem=m, dev=SimpleNamespace(idx=1)), now=100) is None
