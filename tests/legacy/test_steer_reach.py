"""2026-11-29 thu #2: tam doi hinh chi di duoc ~213-356 -> dich chon phai trong battle.reach."""
from bot import steer


def _det(**kw):
    d = {"buff": [], "nerf": [], "danger": [], "block": [], "bolt": [], "enemy": [], "target": [], "flip": []}
    d.update(kw)
    return d


def test_lanes_for_range():
    ln = steer.lanes_for((205, 360))
    assert ln.min() == 205 and ln.max() <= 360


def test_far_buff_pulls_to_edge_not_beyond():
    lanes = steer.lanes_for((205, 360))
    tx, _ = steer.choose(_det(buff=[(470, 500, 60)]), 300, lanes=lanes)
    assert 330 <= tx <= 360


def test_default_lanes_unchanged_without_param():
    tx, _ = steer.choose(_det(buff=[(450, 600, 60)]), 430)
    assert tx >= 400


def test_battle_opts_has_reach():
    assert steer.battle_opts({"reach": [200, 350]})["reach"] == (200, 350)
    assert steer.battle_opts({})["reach"] == steer.REACH
