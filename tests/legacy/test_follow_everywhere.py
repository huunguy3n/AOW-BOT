from types import SimpleNamespace

from bot.modules import tutorial


def ctx(cfg=None, after_swap=False):
    return SimpleNamespace(cfg=cfg or {}, after_swap=after_swap, store=None, mem=None)


def test_follow_everywhere_default_on():
    assert tutorial.follow_everywhere(ctx()) is True
    assert tutorial.guide_wanted(ctx()) is True


def test_follow_everywhere_off_needs_swap_or_newbie():
    off = {"tutorial": {"follow_everywhere": False}}
    assert tutorial.guide_wanted(ctx(off)) is False        # khong store/mem -> unfinished() False
    assert tutorial.guide_wanted(ctx(off, after_swap=True)) is True
