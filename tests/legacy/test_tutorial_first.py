"""Chu du an 08/12: tai khoan moi cho gan 8 phut moi toi buoc tan thu."""
from types import SimpleNamespace

import pytest

from bot import runner
from bot.modules import campaign, expand, tutorial


@pytest.mark.parametrize("enabled,done,hq,want", [
    (True, None, None, True),
    (True, None, 5, True),
    (True, None, 11, False),   # farm cu chua ghi tutorial_done
    (True, True, 3, False),
    (False, None, None, False),
    (True, True, None, True),    # P14: chua biet cap nha chinh -> van chay tan thu
])
def test_newbie(enabled, done, hq, want):
    assert runner.newbie(enabled, done, hq) is want


def test_tutorial_first():
    got = runner.tutorial_first(["warday", "tutorial", "shield"])
    assert got == ["tutorial", "warday", "shield"]
    assert runner.tutorial_first(["warday", "observe"]) == ["warday", "observe"]


@pytest.mark.parametrize("follow,hq,want", [
    (False, None, True), (False, 5, True), (False, 11, False), (True, 5, False)])
def test_rebel_without_prediction_only_in_new_account_tutorial(follow, hq, want):
    ctx = SimpleNamespace(dev=SimpleNamespace(idx=7), mem=None, store=SimpleNamespace(inst=lambda i: {"hq_level": hq}))
    assert tutorial._rebel_any_pred(ctx, follow) is want


@pytest.mark.parametrize("any_pred,want,fought", [(True, "win", [False]), (False, "skip", [])])
def test_gated_fight(monkeypatch, any_pred, want, fought):
    calls = []
    monkeypatch.setattr(campaign, "auto_formation", lambda ctx: None)
    monkeypatch.setattr(campaign, "legion_screen", lambda v, img: False)
    monkeypatch.setattr(campaign, "predicted_win", lambda v, img: False)
    monkeypatch.setattr(campaign, "battle", lambda ctx, only_win=True, **kw: calls.append(only_win) or "win")
    ctx = SimpleNamespace(v=None, shot=lambda: None, back_out=lambda n=1: None)
    assert expand._gated_fight(ctx, any_pred) == want
    assert calls == fought
