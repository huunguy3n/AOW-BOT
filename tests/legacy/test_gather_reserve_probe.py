"""23/12 chu du an "gui not di": doi manh nhat dang di thi khong giu doi yeu."""
import types

import pytest

from bot.modules import gather


class Ctx:
    reserved_legion, reserve_probe, _reserve_home = "1", True, False
    dev = types.SimpleNamespace(idx=1)

    def __init__(self):
        self.x, self.taps = None, []

    def find(self, *a, **k):
        return None

    def tap(self, x, y, **k):
        self.x = x
        self.taps.append(x)

    def tap_tpl(self, *a, **k):
        pass

    def shot(self):
        return self.x


@pytest.mark.parametrize("home,want,kept", [({125, 215}, None, True), ({215}, "2", False)])
def test_probe(monkeypatch, home, want, kept):
    monkeypatch.setattr(gather, "has_heroes", lambda img: img in home)
    ctx = Ctx()
    assert gather.pick_legion(ctx, {}) == want
    assert ctx._reserve_home is kept and ctx.taps[0] == 125
