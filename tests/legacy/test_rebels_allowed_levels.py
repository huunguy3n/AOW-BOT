"""Chu du an 02/12: #1 chi danh Phan quan Co giap cap 30, 25 (cam 20 moi duong); farm bat dau tu cap 1."""
import types

import yaml

from bot.modules import mainquest, rebels

RC1 = {"levels": ["30", "25"], "legion_levels": {"1": 30, "2": 25, "3": 25, "4": 25, "5": 25}}


def test_allowed_levels():
    assert rebels.allowed_levels(RC1) == {30, 25}
    assert rebels.allowed_levels({}) is None


def test_ladder_of_main_never_has_20():
    # ca khi cap 30 / 25 bi bo (quan doan ban) thang cap cung khong ha xuong 20
    busy = {"busy": {str(lv): {k: 9e18 for k in "12345"} for lv in (30, 25)}}
    for rec in ({}, busy):
        assert all(lv in (30, 25) for lv in rebels.ladder_levels(RC1, rec, now=1000))


def test_farm_starts_at_level_1():
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))["rebels"]
    assert not cfg.get("levels") and cfg["start_level"] == 1
    assert rebels.search_levels({}, cfg["start_level"]) == [1]
    assert rebels.search_levels({"best": 1}, cfg["start_level"], tries=1) == [2]


class Ctx:
    def __init__(self):
        self.closed = 0
        self.v = types.SimpleNamespace()

    def tap_first(self, names, **k):
        self.closed += 1


def _popup(monkeypatch, lv):
    monkeypatch.setattr(mainquest, "npc_popup", lambda img, v: None)
    monkeypatch.setattr(rebels, "popup_level", lambda img, title: lv)
    monkeypatch.setattr(rebels.ocr, "text", lambda *a, **k: "")
    launched = []
    monkeypatch.setattr(rebels, "launch_rally", lambda *a: launched.append(a[3]) or 1)
    return launched


def test_popup_level_20_refused_on_main(monkeypatch):
    launched = _popup(monkeypatch, 20)
    ctx = Ctx()
    assert rebels.popup_target(ctx, RC1, {}, None, (100, 100)) == -1
    assert launched == [] and ctx.closed == 1


def test_popup_unread_level_refused_on_main(monkeypatch):
    launched = _popup(monkeypatch, None)
    assert rebels.popup_target(Ctx(), RC1, {}, None, (100, 100)) == -1 and launched == []


def test_popup_level_30_allowed_on_main(monkeypatch):
    launched = _popup(monkeypatch, 30)
    assert rebels.popup_target(Ctx(), RC1, {"lvmax": 30}, None, (100, 100)) == 1 and launched == [30]
