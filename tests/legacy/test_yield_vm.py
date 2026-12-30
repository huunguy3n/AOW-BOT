"""28/12 (chu du an): bam "Them tai khoan" -> luot dang chay tren may do ngat NGAY giua buoc, khong cho lam xong."""
import contextlib
import threading
import types

import numpy as np
import pytest

from bot import runner, scheduler
from bot.ctx import Ctx, Yielded, no_break
from bot.memory import Memory
from bot.modules import defense, siphon_gems

IMG = np.zeros((960, 540, 3), np.uint8)


def _ctx(why):
    dev = types.SimpleNamespace(screencap=lambda *a, **k: IMG.copy(), idx=4, act_seq=0)
    c = Ctx(dev, None, {"screen": {"width": 540, "height": 960}, "match_threshold": 0.8})
    c.watch_yield(lambda: why[0])
    return c


def test_shot_stops_the_step_even_inside_except_exception():
    why = [None]
    c = _ctx(why)
    assert c.shot() is not None
    why[0] = "thêm tài khoản"
    with pytest.raises(Yielded), contextlib.suppress(Exception):   # module nuot loi thuong, khong duoc nuot lenh nay
        c.shot()


def test_shield_and_purchase_finish_first():
    c = _ctx(["thêm tài khoản"])
    assert no_break(lambda ctx: ctx.shot() is not None)(c)
    with pytest.raises(Yielded):
        c.shot()                     # xong viec dang do thi ngat
    c.defending = True
    assert c.shot() is not None


def test_no_break_released_after_error():
    c = _ctx([None])

    def bad(ctx):
        raise ValueError
    with pytest.raises(ValueError):
        no_break(bad)(c)
    assert c.hold_break == 0


def test_background_thread_not_interrupted():
    c, got = _ctx(["x"]), []
    th = threading.Thread(target=lambda: got.append(c.shot() is not None))
    th.start()
    th.join(5)
    assert got == [True]


def test_defense_and_gem_buys_are_protected():
    for f in (defense.shield, defense.peace, siphon_gems._confirm):
        assert hasattr(f, "__wrapped__")


def test_interrupted_visit_not_counted(tmp_path):
    m = Memory(str(tmp_path / "m.db"))
    a = m.visit_start(4, why="x")
    m.visit_end(a, "ok")
    end = scheduler.last_visit_end(m, 4)
    b = m.visit_start(4, why="y")
    m.visit_end(b, "yielded")
    assert end and scheduler.last_visit_end(m, 4) == end


def test_wait_game_yields(monkeypatch):
    monkeypatch.setattr(runner.time, "sleep", lambda s: None)
    r = runner.Runner.__new__(runner.Runner)
    with pytest.raises(Yielded):
        r._wait_game(_ctx(["thêm tài khoản"]), {"ldplayer": {"launch_min_wait": 0}}, None)
