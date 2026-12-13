from bot.modules import rebels
from bot.modules.gather import snap_level, snap_up


def test_valid_levels_step5():
    assert [snap_up(x, 5) for x in (1, 2, 5, 6, 31, 35)] == [1, 5, 5, 10, 35, 35]
    assert [snap_level(x, 5) for x in (1, 2, 4, 5, 9, 35)] == [1, 1, 1, 5, 5, 35]


def test_first_valid_challenge_two_becomes_five():
    assert rebels.first_valid([2], {"best": 1}, 5) == [5]
