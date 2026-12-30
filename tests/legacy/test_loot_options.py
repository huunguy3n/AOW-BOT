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


@pytest.mark.parametrize("rar", ["SR", "SSR"])
def test_busy_always_waits(monkeypatch, rar):
    ctx, now = _ctx(), M.day_start(NOW) + 60
    for _ in range(8):                      # co doi du luc chien -> cho mai, khong tu di
        assert _depart(monkeypatch, ctx, ["busy"], now, rar) == ("wait", ["support"])
        assert _depart(monkeypatch, ctx, [], now + 60, rar) == ("wait", [])          # chua toi gio thu lai
        assert scheduler.mine_due(ctx.mem, 1, "play", now + 1801)
        assert not scheduler.mine_due(ctx.mem, 1, "play", now + 60)
        assert M.pending_hire(ctx, now) and M.next_retry(ctx.mem, 1, now) == now + 1800
        now += 1801
    # doi du luc chien bien mat khoi danh sach -> bo cho, tu di
    assert _depart(monkeypatch, ctx, ["none"], now, rar) == ("sent", ["support", "normal"])
    assert not M.pending_hire(ctx, now) and not scheduler.mine_due(ctx.mem, 1, "play", now + 9999)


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


def test_retry_follows_helper_countdown(monkeypatch):
    ctx, now = _ctx(), M.day_start(NOW) + 60

    def busy(x, *a):
        x.mine_free_s = 5400
        return "busy"

    monkeypatch.setattr(M, "support_depart", busy)
    assert M.depart_high(ctx, M.mcfg({}), "SSR", now) == "wait"
    assert M.next_retry(ctx.mem, 1, now) == now + 5430
    assert M.parse_clock("01:30:00") == 5400 and M.parse_clock("abc") is None


@pytest.mark.parametrize("left,sent", [("1/4", 0), ("3/4", 1)])
def test_keeps_last_attempt_for_waiting_truck(monkeypatch, left, sent):
    ctx = _ctx()
    ctx.cfg = {"mine_trucks": {"max_trucks": 1}}
    M.set_wait(ctx, "SSR", 1, 9e12, M.time.time())
    ctx.shot = lambda: np.zeros((960, 540, 3), np.uint8)
    ctx.tap = lambda *a, **k: None
    ctx.back_out = lambda *a: None
    ctx.find = lambda *a, **k: (1, 1, 1.0)
    ctx.save_debug = lambda tag: None
    reads = iter([left, "", "2/4"])
    monkeypatch.setattr(M.ocr, "text", lambda *a, **k: next(reads, ""))
    monkeypatch.setattr(M.time, "sleep", lambda s: None)
    monkeypatch.setattr(M, "plus_marks", lambda img: [(153, 478)])
    monkeypatch.setattr(M, "rarity_letter", lambda img: "N")
    monkeypatch.setattr(play, "has_crystal", lambda *a: False)
    monkeypatch.setattr(M, "normal_depart", lambda x: True)
    assert M.run(ctx) == sent


def test_fire_under_escort_portrait_counts_for_the_portrait(monkeypatch):
    """01/01: anh dai dien (do thanh 'xe tim') nam tren than xe chay -> ca xe la dang chay; xe hang duoi thi khong."""
    monkeypatch.setattr(play, "road_trucks", lambda img, rar: [("purple", 199, 518), ("orange", 208, 534)])
    monkeypatch.setattr(play, "_burning_at", lambda img, x, y, half=(38, 48): (x, y) == (208, 534))
    assert play.is_burning(None, 199, 518)
    assert not play.is_burning(None, 199, 300)
