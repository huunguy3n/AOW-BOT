"""31/12: thu thap tu suy ra loai dang thieu va tim mo loai do truoc (chi 2 cap cao nhat)."""
import time
import types

from bot import gather_rules
from bot.modules import gather


def _ctx(facts, marches=()):
    mem = types.SimpleNamespace(fact=lambda i, k, d=None: facts.get(k, d))
    store = types.SimpleNamespace(inst=lambda i: {"marches": list(marches)})
    return types.SimpleNamespace(mem=mem, store=store, dev=types.SimpleNamespace(idx=15), cfg={})


G = {"priority": ["metal", "food", "alloy"]}
LOW_FOOD = {"resources": {"metal": 25_100_000, "food": 755}}


def test_soft_order_moves_only_the_top_levels():
    tops = {"metal": 7, "food": 6}
    order = gather_rules.search_order(G["priority"], tops)
    got = gather_rules.soft_order(order, "food", tops)
    assert got[:3] == [("food", 6), ("food", 5), ("metal", 7)]
    assert sorted(got) == sorted(order) and got.index(("food", 4)) > got.index(("metal", 4))
    assert gather_rules.soft_order(order, "oil", tops) == order


def test_bottleneck_reads_stock_and_marches():
    assert gather.bottleneck(_ctx(LOW_FOOD), G) == "food"
    coming = [{"type": "food", "amount": 800_000}]
    assert gather.bottleneck(_ctx(LOW_FOOD, coming), G) is None
    stuck = {**LOW_FOOD, "train_nores": {"until": time.time() + 600, "n": 3}}
    assert gather.bottleneck(_ctx(stuck, coming), G) == "food"


def test_bottleneck_can_be_switched_off_and_survives_bad_memory():
    assert gather.bottleneck(_ctx(LOW_FOOD), {**G, "infer_need": False}) is None
    assert gather.bottleneck(_ctx({**LOW_FOOD, "train_nores": "hong"}), G) is None
