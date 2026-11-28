"""Chu du an 2026-11-27: ne trai phai nhanh hon va ne tia dan cua boss cuoi (do goc toi, du doan diem den)."""
import cv2
import numpy as np
import pytest

from bot import steer, touch

FIX = "tests/fixtures/steer_bolt/"          # khung that (logs/steer), khong co trong git


def _road():
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = (95, 115, 140)
    return img


def _bolt(img, p0, p1):
    """Vien dan: quang xanh dam rong, loi trang o giua."""
    glow = cv2.cvtColor(np.uint8([[[114, 200, 250]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.line(img, p0, p1, glow, 36, cv2.LINE_8)
    cv2.line(img, p0, p1, (255, 255, 255), 16, cv2.LINE_8)
    return img


def test_predict_hit_follows_the_angle_downwards():
    assert steer.predict_hit(200, 500, 1, 1, y=700) == 400
    assert steer.predict_hit(200, 500, -1, -1, y=700) == 400      # huong nguoc chieu = cung duong thang
    assert steer.predict_hit(200, 500, 0, 1, y=700) == 200


@pytest.mark.parametrize("p0, p1, hit", [((180, 480), (230, 530), 400), ((360, 480), (310, 530), 140)])
def test_slanted_bolt_found_and_hit_predicted(p0, p1, hit):
    bolts = steer.find_bolts(_bolt(_road(), p0, p1))
    assert len(bolts) == 1 and abs(bolts[0].hit - hit) <= 30, bolts
    assert 35 <= abs(bolts[0].angle) <= 55


def test_squad_laser_going_straight_up_is_ignored():
    assert steer.find_bolts(_bolt(_road(), (270, 380), (272, 640))) == []


def test_long_slanted_boss_beam_is_kept():
    bolts = steer.find_bolts(_bolt(_road(), (200, 400), (360, 640)))
    assert len(bolts) == 1 and abs(bolts[0].hit - 400) <= 30, bolts


def test_off_gates_drops_detection_on_a_buff_gate():
    b = steer.Bolt(200, 500, 300, 30.0)
    assert steer.off_gates([b], [(210, 510, 120)]) == []
    assert steer.off_gates([b], [(420, 510, 80)]) == [b]


def test_choose_leaves_the_predicted_impact_point():
    det = {"buff": [], "nerf": [], "danger": [], "enemy": [], "block": [], "target": [], "bolt": [270]}
    tx, _ = steer.choose(det, 270)
    assert abs(tx - 270) >= steer.SQUAD_HALF
    det["buff"] = [(270, 500, 80)]                                  # buff ngay duoi tia: van ne
    assert abs(steer.choose(det, 270)[0] - 270) >= steer.SQUAD_HALF


def test_bolt_track_holds_then_forgets_and_skips_passed_bolts():
    t = steer.BoltTrack(hold_s=0.7)
    assert t.update([steer.Bolt(200, 500, 300, 30.0)], 1.0) == [300]
    assert t.update([], 1.5) == [300]
    assert t.update([], 2.0) == []
    assert t.update([steer.Bolt(200, 900, 100, 30.0)], 3.0) == []   # da qua doi quan


def test_squad_estimate_resyncs_after_three_consistent_far_reads():
    e = steer.SquadEstimate(270)
    assert e.see(450) == 270 and e.see(455) == 270
    assert abs(e.see(460) - 455) < 1
    e = steer.SquadEstimate(270)
    for sx in (450, 100, 460, 90):                                  # nhieu nhay lung tung -> giu uoc luong
        assert e.see(sx) == 270


def test_restart_x_gives_room_for_a_long_drag():
    assert steer.restart_x(100) == 270
    fdx = steer.DODGE_STEP / steer.GAIN
    assert steer.restart_x(fdx) == steer.FINGER_MIN and steer.FINGER_MIN + fdx <= steer.FINGER_MAX
    assert steer.restart_x(-fdx) == steer.FINGER_MAX


def test_drag_by_keeps_y_and_never_exceeds_step(monkeypatch):
    sent = []
    monkeypatch.setattr(touch.subprocess, "run", lambda args, **k: sent.append(args[-1]))
    fg = touch.Finger("adb", "emulator-5554")
    fg.down(100, 700)
    sent.clear()
    fg.drag_by(100)
    assert " 3 54 " not in sent[0] and sent[0].count(" 0 0 0") == 7 and fg.x == 200


class _V:
    def __init__(self, found):
        self.found = found

    def find(self, img, name, **k):
        return (1, 1, 1.0) if name in self.found else None


def test_hud_watch_reports_result_and_leaving():
    h = steer.HudWatch(None, _V({"campaign/res_lose", "campaign/btn_retry"}), None, False, start=False)
    h.check(_road())
    assert h.result == "lose"
    h = steer.HudWatch(None, _V(set()), lambda v, img: False, True, start=False)
    for _ in range(3):
        h.check(_road())
    assert not h.left
    h.check(_road())
    assert h.left


@pytest.mark.parametrize("name, side", [("spider_043", "right"), ("mech_087", "right"), ("mech_076", "left")])
def test_real_boss_frames(name, side):
    img = cv2.imread(FIX + name + ".jpg")
    if img is None:
        pytest.skip("khong co anh fixture")
    bolts = steer.find_bolts(img)
    assert bolts
    assert any((b.angle < 0) == (side == "left") for b in bolts), bolts
