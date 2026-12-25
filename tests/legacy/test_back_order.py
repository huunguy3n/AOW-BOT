import types

from bot.ctx import Ctx


def make(dim):
    c = types.SimpleNamespace()
    c.back_dimmed = lambda img: dim
    c.POPUP_CLOSERS = ["common/btn_x"]
    return c


def test_dim_back_goes_last():
    o = Ctx.back_order(make(True), None)
    assert o.index("common/btn_x") < o.index("common/btn_back")


def test_normal_back_before_closers():
    o = Ctx.back_order(make(False), None)
    assert o.index("common/btn_back") < o.index("common/btn_x")
