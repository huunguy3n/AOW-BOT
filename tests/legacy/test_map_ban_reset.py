"""23/12 chay that #1: diem cam giua man tu phan quan lam Tinh bao bo sot ghim."""
import types

from bot import map_menu, mapwait, tapguard


def test_new_map_view_forgets_world_bans():
    ctx = types.SimpleNamespace(cfg={"map_wait": {"timeout_s": 0}}, shot=lambda: None)
    g = tapguard.of(ctx)
    g.ban(map_menu.SCOPE, 270, 452, "mo menu land")
    g.ban("reddots", 100, 100, "x")
    assert map_menu.blocked(ctx, 268, 438)
    mapwait.wait(ctx)
    assert not map_menu.blocked(ctx, 268, 438) and g.blocked("reddots", 100, 100)
