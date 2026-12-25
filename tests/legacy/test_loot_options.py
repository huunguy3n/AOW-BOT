"""24/12: cuop xe / thue ho tro dat theo tai khoan; xe SR/SSR khong thue duoc thi tu di."""
import types

import cv2
import numpy as np
import pytest

from bot import scheduler
from bot.modules import mine_trucks as M
from bot.modules import play
from web import options, server

NOW = 1_900_000_000.0


class Mem:
    def __init__(self):
        self.d = {}

    def fact(self, i, k):
        return self.d.get((i, k))

    def set_fact(self, i, k, v):
        self.d[(i, k)] = v


def _ctx():
    return types.SimpleNamespace(mem=Mem(), dev=types.SimpleNamespace(idx=1))


def _depart(monkeypatch, ctx, results, now=NOW, rar="SR"):
    it = iter(results)
    calls = []
    monkeypatch.setattr(M, "support_depart", lambda *a: calls.append("support") or next(it))
    monkeypatch.setattr(M, "normal_depart", lambda c: calls.append("normal") or True)
    return M.depart_high(ctx, M.mcfg({}), rar, now), calls


def test_no_helper_means_go_alone(monkeypatch):
    assert _depart(monkeypatch, _ctx(), ["none"]) == ("sent", ["support", "normal"])


def test_hire_once_a_day(monkeypatch):
    ctx = _ctx()
    assert _depart(monkeypatch, ctx, ["hired"]) == ("sent", ["support"])
    assert _depart(monkeypatch, ctx, [], now=NOW + 60) == ("sent", ["normal"])


@pytest.mark.parametrize("rar,limit", [("SR", 3), ("SSR", 5)])
def test_busy_waits_then_goes_alone(monkeypatch, rar, limit):
    ctx, now = _ctx(), M.day_start(NOW) + 60
    for i in range(limit - 1):
        assert _depart(monkeypatch, ctx, ["busy"], now, rar) == ("wait", ["support"])
        assert _depart(monkeypatch, ctx, [], now + 60, rar) == ("wait", [])          # chua toi gio thu lai
        assert scheduler.mine_due(ctx.mem, 1, "play", now + 1801)
        assert not scheduler.mine_due(ctx.mem, 1, "play", now + 60)
        now += 1801
    assert _depart(monkeypatch, ctx, ["busy"], now, rar) == ("sent", ["support", "normal"])
    assert not scheduler.mine_due(ctx.mem, 1, "play", now + 9999)


def test_road_trucks_filtered_by_rarity():
    img = np.zeros((960, 540, 3), np.uint8)
    for x, bgr in ((150, (200, 110, 20)), (300, (90, 130, 20))):       # xe xanh duong / xanh la
        cv2.rectangle(img, (x - 20, 400), (x + 20, 480), bgr, -1)
    assert [t[0] for t in play.road_trucks(img, ("R",))] == ["blue"]
    assert [t[0] for t in play.road_trucks(img, ("N",))] == ["green"]
    assert play.road_trucks(img, ("SSR", "SR")) == []


def test_select_option_values():
    o = next(o for o in options.INSTANCE_OPTIONS if o["key"] == "loot.max_fights")
    assert server.instance_value_error(o, 2) is None
    assert server.instance_value_error(o, "2") and server.instance_value_error(o, 0)
