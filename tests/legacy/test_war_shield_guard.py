"""Chu du an 2026-11-29: #3 'Chua bao ho' giua ngay chien tranh ma buoc shield nhuong warday (lan ghe khong co warday)."""
from types import SimpleNamespace

from bot.modules import shield, warday


def test_war_needs_shield():
    assert shield.war_needs_shield("off", None, 1200)
    assert shield.war_needs_shield("on", 600, 1200)
    assert not shield.war_needs_shield("on", 3 * 3600, 1200)
    assert not shield.war_needs_shield("on", None, 1200)
    assert not shield.war_needs_shield(None, None, 1200)


def _ctx():
    return SimpleNamespace(cfg={}, mem=None, dev=SimpleNamespace(idx=3), ensure_city=lambda: None)


def test_run_on_war_day_screen_off_calls_ensure(monkeypatch):
    calls = []
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())
    monkeypatch.setattr(warday, "screen_shield", lambda ctx: ("off", None))
    monkeypatch.setattr(warday, "ensure", lambda ctx, c, days, now, why="": calls.append(why) or 1)
    assert shield.run(_ctx()) == 1 and calls


def test_run_on_war_day_shield_on_defers(monkeypatch):
    calls = []
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())
    monkeypatch.setattr(warday, "screen_shield", lambda ctx: ("on", 20 * 3600))
    monkeypatch.setattr(warday, "ensure", lambda *a, **k: calls.append(1) or 1)
    assert shield.run(_ctx()) == 0 and not calls


def test_guard_throttled_and_only_war(monkeypatch):
    calls = []
    shield._LAST_GUARD.clear()
    monkeypatch.setattr(warday, "screen_shield", lambda ctx: ("off", None))
    monkeypatch.setattr(warday, "ensure", lambda *a, **k: calls.append(1) or 1)
    monkeypatch.setattr(warday, "window", lambda *a, **k: None)
    assert shield.war_guard(_ctx()) == 0 and not calls          # ngay thuong: khong lam gi
    shield._LAST_GUARD.clear()
    monkeypatch.setattr(warday, "window", lambda *a, **k: object())
    assert shield.war_guard(_ctx()) == 1 and calls == [1]
    assert shield.war_guard(_ctx()) == 0 and calls == [1]       # trong 120 s: khong doc lai
