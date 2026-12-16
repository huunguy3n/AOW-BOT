"""Chu du an 16/12: bang Nhiem vu lien minh chi co 6 nhiem vu -> khong cuon."""
from types import SimpleNamespace

from bot.modules import alliance


def test_quests_tile_claims_once_without_swipe():
    swipes, claims = [], []
    ctx = SimpleNamespace(tap_tpl=lambda *a, **k: True, back_out=lambda n=1: None,
                          claim_buttons=lambda **k: claims.append(k) or 2,
                          dev=SimpleNamespace(swipe=lambda *a: swipes.append(a)))
    assert alliance.quests_tile(ctx) == 2
    assert not swipes and len(claims) == 1
