"""14/12 (chu du an): so tan khi bi danh van giu luat tai trong >= mo, chi tim mo cap 1-2."""
import types

from bot.modules import defense, gather


def test_evacuate_keeps_load_rule_low_levels(monkeypatch):
    seen = {}
    monkeypatch.setattr(gather, "run", lambda ctx: seen.update(ctx.cfg["gather"]) or 1)
    g = {"max_level": 8, "min_level": 3, "load_ge_mine": True, "only_full": True}
    ctx = types.SimpleNamespace(cfg={"gather": g, "defense": {}})
    assert defense.evacuate(ctx) == 1
    assert seen["load_ge_mine"] is True and seen["max_level"] == 2 and seen["min_level"] == 1
    assert g == {"max_level": 8, "min_level": 3, "load_ge_mine": True, "only_full": True}   # tra lai cau hinh


def test_evacuate_level_from_config(monkeypatch):
    seen = {}
    monkeypatch.setattr(gather, "run", lambda ctx: seen.update(ctx.cfg["gather"]) or 0)
    ctx = types.SimpleNamespace(cfg={"gather": {"max_level": 8, "min_level": 1}, "defense": {"evacuate_max_level": 1}})
    defense.evacuate(ctx)
    assert seen["max_level"] == 1
