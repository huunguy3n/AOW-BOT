"""Tang toc (chu du an 04/12): cham bang ghi su kien, dung lai khung vua chup, cho sau cham ngan hon."""
import struct
import time
import types

import numpy as np

from bot import learn, steer
from bot.ctx import Ctx
from bot.device import Device


def test_event_bytes_layout():
    b = Device.event_bytes([(3, 53, 480), (3, 57, 4294967295), (0, 0, 0)])
    assert len(b) == 72
    assert struct.unpack("<qqHHi", b[24:48]) == (0, 0, 3, 57, -1)          # tracking id -1 = nhac ngon
    assert struct.unpack("<qqHHi", b[:24])[2:] == (3, 53, 480)


def test_tap_script_down_then_up():
    s = Device.tap_script(480, 270, 0.04)
    assert s.count("printf '") == 2 and "sleep 0.04" in s and s.endswith("echo OK")
    assert s.count("> /dev/input/event2") == 2
    bs = chr(92)
    assert bs * 2 not in s and bs + "000" in s                               # bat phan dung 1 dau gach


def _dev(out):
    d = Device.__new__(Device)
    d.idx, d.scale, d.tap_mode, d.tap_hold_s, d.perf = 3, 1.0, "event", 0.04, None
    d.calls = []

    def cmd(*a, **k):
        d.calls.append(a)
        return out
    d._cmd = cmd
    return d


def test_event_tap_one_adb_call():
    d = _dev("OK\r\n")
    d.tap(270, 480)
    assert len(d.calls) == 1 and d.calls[0][0] == "shell" and "event2" in d.calls[0][1]
    assert d.tap_mode == "event"


def test_event_tap_failure_releases_and_falls_back_to_input():
    d = _dev("")
    d.tap(270, 480)
    assert d.tap_mode == "input"
    assert d.calls[1][1].startswith("printf") and "sleep" not in d.calls[1][1]   # nhac ngon
    assert d.calls[2][:3] == ("shell", "input", "tap")
    d.calls.clear()
    d.tap(10, 10)
    assert d.calls == [("shell", "input", "tap", 10, 10)]                     # tu do: chi 'input tap'


def test_tap_mode_safety_net():
    c = Ctx.__new__(Ctx)
    c.dev = types.SimpleNamespace(tap_mode="event", use_input_taps=lambda why: setattr(c.dev, "tap_mode", "input"))
    for _ in range(5):
        c._check_tap_mode({"kind": "tpl", "outcome": "none"})
    assert c.dev.tap_mode == "event"
    c._check_tap_mode({"kind": "tap", "outcome": "none"})                    # cham toa do khong tinh
    c._check_tap_mode({"kind": "first", "outcome": "none"})
    assert c.dev.tap_mode == "input"
    c2 = Ctx.__new__(Ctx)
    c2.dev = types.SimpleNamespace(tap_mode="event", use_input_taps=lambda why: setattr(c2.dev, "tap_mode", "input"))
    c2._check_tap_mode({"kind": "tpl", "outcome": "changed"})                # 1 lan an la tin
    for _ in range(10):
        c2._check_tap_mode({"kind": "tpl", "outcome": "none"})
    assert c2.dev.tap_mode == "event"


def _shot_ctx(reuse):
    c = Ctx.__new__(Ctx)
    c.cfg = {"speed": {"reuse_frame_s": reuse}}
    c.dev = types.SimpleNamespace(act_seq=1, n=0)

    def cap():
        c.dev.n += 1
        return np.full((960, 540, 3), c.dev.n, np.uint8)
    c.dev.screencap = cap
    c._img, c._img_t, c._pend, c.attack_watch, c.wd_enabled, c._menu_watch = None, 0.0, None, False, False, 0
    return c


def test_shot_reuses_fresh_frame_until_action(monkeypatch):
    monkeypatch.setattr(steer, "wait_battle", lambda *a, **k: None)
    c = _shot_ctx(0.5)
    a = c.shot()
    assert c.shot() is a and c.dev.n == 1                                     # chua thao tac: dung lai
    c.dev.act_seq = 2                                                         # vua cham / keo
    assert c.shot() is not a and c.dev.n == 2
    c._img_t = time.time() - 1                                                # khung cu qua
    c.shot()
    assert c.dev.n == 3
    c2 = _shot_ctx(0)
    c2.shot()
    c2.shot()
    assert c2.dev.n == 2                                                      # tat


def test_react_wait_margin():
    L = learn.Learner.__new__(learn.Learner)
    L.cfg, L.react = {}, {"k": [0.5] * 10}
    assert abs(L.react_wait("k", 2.0) - 0.7) < 1e-9
    L.cfg = {"react_margin_s": 0.35}
    assert abs(L.react_wait("k", 2.0) - 0.85) < 1e-9
    assert L.react_wait("k", 0.6) == 0.6


def test_event_tap_clamps_and_scales():
    d = _dev("OK")
    d.scale = 720 / 540                                      # may 720x1280: toa do cham nhan them ti le
    d.tap(161, 964)                                          # y ngoai man -> kep 959
    s = d.calls[0][1]
    first = bytes(int(o, 8) for o in s.split("'")[1].split(chr(92))[1:])
    evs = [struct.unpack("<qqHHi", first[i:i + 24])[2:] for i in range(0, len(first), 24)]
    assert (3, 53, int(round(161 * d.scale) * 960 / 540)) in evs
    assert (3, 54, int(round(959 * d.scale) * 540 / 960)) in evs
