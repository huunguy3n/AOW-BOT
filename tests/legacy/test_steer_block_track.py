"""14/12: rao gai mat dau khi toi gan -> van nho va du doan troi xuong (tran thua #1 1797253077)."""
from bot.steer import BLOCK_END_Y, BlockTrack


def test_lost_block_is_predicted_down():
    bt = BlockTrack()
    for t, y in ((18.0, 185), (18.7, 216), (19.1, 232), (19.4, 246)):
        bt.update([(338, y, 126)], t)
    out = bt.update([], 22.4)
    assert len(out) == 1 and out[0][0] == 338 and 380 <= out[0][1] <= 470


def test_single_sighting_not_remembered():
    bt = BlockTrack()
    bt.update([(338, 200, 126)], 10.0)
    assert bt.update([], 10.5) == []


def test_dropped_after_passing_squad():
    bt = BlockTrack()
    bt.update([(338, 400, 126)], 0.0)
    bt.update([(338, 450, 126)], 0.5)
    assert bt.update([], 30.0) == []
    assert BLOCK_END_Y < 700
