"""24/12: moi luot ghe chi vao su kien 1 lan; vao khong duoc gi thi nghi; reddots khong cham lai icon do."""
import time
import types

from bot import visit
from bot.modules import mission


class Mem:
    def __init__(self):
        self.d = {}

    def fact(self, i, k):
        return self.d.get((i, k))

    def set_fact(self, i, k, v):
        self.d[(i, k)] = v


def _ctx():
    return types.SimpleNamespace(cfg={}, mem=Mem(), dev=types.SimpleNamespace(idx=3))


def test_skip_same_icon_after_visit():
    ctx = _ctx()
    assert not mission.festival_skip(ctx, 527, 298)
    mission.festival_at(ctx, 527, 298)
    assert not mission.festival_skip(ctx, 527, 298)          # luot ghe moi, chua nghi
    visit.mark(ctx, "festival")
    assert mission.festival_skip(ctx, 530, 300)
    assert not mission.festival_skip(ctx, 527, 120)          # icon khac


def test_idle_blocks_next_visit_then_expires():
    ctx = _ctx()
    mission.festival_at(ctx, 527, 298)
    ctx.mem.set_fact(3, mission.IDLE_KEY, time.time())
    assert mission.festival_idle(ctx) and mission.festival_skip(ctx, 527, 298)
    ctx.mem.set_fact(3, mission.IDLE_KEY, time.time() - 3700)
    assert not mission.festival_idle(ctx)


def test_snowman_only_once_per_visit():
    ctx = _ctx()
    visit.mark(ctx, "festival_snow")
    assert mission.snowman(ctx) == 0
