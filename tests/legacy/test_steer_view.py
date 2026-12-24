"""19/12 (chu du an: "Chien dich chua bao gio biet ne chuong ngai vat"): lai theo lan that (phoi canh + camera)."""
import os

import cv2
import numpy as np
import pytest

from bot import steer
from bot import steerview as V

FX = "tests/fixtures/steer_view"
EMPTY = {"buff": [], "nerf": [], "danger": [], "enemy": [], "target": [], "bolt": []}


def _img(i):
    p = f"{FX}/f_{i:03d}.jpg"
    if not os.path.exists(p):
        pytest.skip("khong co fixture")
    return cv2.imread(p)


def test_perspective_matches_measured_fall_speed():
    for y, v in ((145, 33), (220, 45), (305, 56), (425, 85)):
        assert abs((V.y_after(y, 0.1) - y) / 0.1 - v) < 5
    assert abs(V.eta(V.ROW)) < 1e-9 and 7 < V.eta(133) < 9
    assert abs(V.y_after(133, V.eta(133)) - V.ROW) < 1


def test_far_object_is_not_where_it_looks():
    assert V.land_x(173, 133) < 60          # nhin nhu o gan giua, that ra ra sat mep trai
    assert abs(V.land_x(270, 133) - 270) < 1


def test_camera_follows_squad():
    c = V.CamTrack()
    c.update(_img(0))
    assert abs(c.update(_img(13), dt=2)) <= 10
    c.update(_img(24), dt=2)
    assert c.cam > 50
    assert 180 <= c.update(_img(30), dt=2) <= 240


def test_roller_seen_in_front_of_soldiers():
    for i in (33, 35, 39):                  # cach cu mat con lan nay o 12/13 khung -> dam trung, thua
        r = V.find_rollers(_img(i))
        assert r and abs(r[0][0] - 258) < 8
    assert not V.find_rollers(_img(0)) or V.find_rollers(_img(0))[0][1] < 160


def test_track_remembers_hidden_roller_until_passed():
    t, y0 = V.RollerTrack(), 200
    assert t.update([(270, y0, 100, 0.5)], 0, 0.0) == []            # 1 lan thay yeu: chua tin
    y1 = int(V.y_after(y0, 0.5))
    assert len(t.update([(270, y1, 100, 0.5)], 0, 0.5)) == 1
    w, y = t.update([], 150, 3.0)[0]                                # bi che + camera da dich: lan khong doi
    assert abs(w) < 5 and abs(y - V.y_after(y0, 3.0)) < 12
    assert t.update([], 0, 12.0) == []


def test_one_fixed_bar_is_not_a_roller():
    t = V.RollerTrack()
    for k in range(12):                                             # thanh mau trum: y dung yen -> gio toi lui dan
        out = t.update([(270, 230, 110, 0.5)], 0, k * 1.5)
        assert not out


@pytest.mark.parametrize("w,x", [(0, 0), (-225, -200), (225, 200), (0, 60)])
def test_choose_leaves_roller_lane(w, x):
    lane, _ = V.choose(EMPTY, x, [(w, 250)], 0, steer.WEIGHTS)
    assert abs(lane - w) >= 205


def test_choose_stays_when_roller_is_in_other_lane():
    lane, _ = V.choose(EMPTY, 0, [(-225, 250)], 0, steer.WEIGHTS)
    assert abs(lane) <= 30


def test_roller_beats_buff_and_enemies_in_same_lane():
    det = dict(EMPTY, buff=[(270, 300, 90)], enemy=[(270, 250, 20)] * 8)
    lane, _ = V.choose(det, 0, [(0, 300)], 0, steer.WEIGHTS)
    assert abs(lane) >= 205


def test_does_not_cross_in_front_of_near_roller():
    lanes = np.array([-225.0, 225.0])
    c = V.hit_cost(lanes, 215, [(0, 480)])                          # con lan o giua sap toi: dung bang qua
    assert c[0] > 0.5 and c[1] == 0


def test_squad_position_uses_camera():
    x = 0.0
    for _ in range(6):
        x = steer.squad_w(x, 0, 200, 255)
    assert abs(x - 200) < 5
    assert steer.battle_opts({})["world_view"] is True
    assert steer.battle_opts({"world_view": False})["world_view"] is False


def test_regrip_is_one_command(monkeypatch):
    from bot import touch
    calls = []

    class R:
        stdout = b"OK\n"
    monkeypatch.setattr(touch.subprocess, "run", lambda a, **k: (calls.append(a), R())[1])
    f = touch.Finger("adb", "emulator-5554")
    f.regrip(40, 700)
    assert len(calls) == 1 and f.down_ and f.x == 40
    R.stdout = b""                                                  # ghi hong -> cach cu (release_all + down)
    f.regrip(500, 700)
    assert len(calls) == 4 and f.down_ and f.x == 500
