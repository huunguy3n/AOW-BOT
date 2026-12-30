"""30/12 (chu du an): so tan chi khi khong co khien; co khien roi thi giu quan o nha."""
import types

from bot import scheduler
from bot.ctx import Ctx
from bot.modules import defense, gather, warday


class Mem:
    def __init__(self):
        self.f = {}

    def fact(self, idx, key):
        return self.f.get(key)

    def set_fact(self, idx, key, value, *a, **k):
        self.f[key] = value


def _ctx(monkeypatch, shield):
    sent = []
    monkeypatch.setattr(defense, "attack_shield", lambda ctx: shield)
    monkeypatch.setattr(defense, "evacuate", lambda ctx: sent.append(1))
    monkeypatch.setattr(warday, "window", lambda *a: None)
    monkeypatch.setattr(warday, "recorded_until", lambda ctx, c: None)
    ctx = types.SimpleNamespace(cfg={}, dev=types.SimpleNamespace(idx=1), mem=Mem(), march_full=lambda: False)
    return ctx, sent


def test_shield_keeps_troops_home(monkeypatch):
    for res in ("shielded", "active"):
        ctx, sent = _ctx(monkeypatch, res)
        defense._defend(ctx, {"evacuate_troops": True}, False)
        assert not sent and scheduler.home_until(ctx.mem, 1, 0)


def test_no_shield_evacuates_and_releases(monkeypatch):
    for res in ("peace", "cooldown", "error"):
        ctx, sent = _ctx(monkeypatch, res)
        ctx.mem.f[scheduler.HOME_KEY] = 4e9
        defense._defend(ctx, {"evacuate_troops": True}, False)
        assert sent and not scheduler.home_until(ctx.mem, 1, 0)


def test_held_account_sends_nothing():
    mem = Mem()
    mem.f[scheduler.HOME_KEY] = 4e9
    ctx = types.SimpleNamespace(cfg={"gather": {}}, dev=types.SimpleNamespace(idx=1), mem=mem)
    ctx.troops_home = lambda: Ctx.troops_home(ctx)
    assert Ctx.march_full(ctx) is True and Ctx.march_free(ctx) == 0
    assert gather.run(ctx) == 0 and mem.f["gather_war_until"] == 4e9
    for step in ("gather", "rebels"):
        assert scheduler.plan_step(mem, 1, step, {}, 1000.0, True).ready is False
