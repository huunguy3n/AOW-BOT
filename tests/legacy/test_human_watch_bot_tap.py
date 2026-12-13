"""09/12: HumanWatch khong chup anh cho cu cham cua chinh bot (truoc: 26.590 anh thua / 24 gio)."""
import time
import types

from bot import human


class _Proc:
    def __init__(self, lines):
        self.stdout = iter(lines)


def _tap_lines(x=300, y=500):
    rx, ry = int(x * 960 / 540), int(y * 960 / 540)      # toa do cham tho (chi can so hop le)
    L = "[  1.0] /dev/input/event2: "
    return [L + "EV_KEY BTN_TOUCH DOWN\n", L + f"EV_ABS ABS_MT_POSITION_X {rx:08x}\n",
            L + f"EV_ABS ABS_MT_POSITION_Y {ry:08x}\n", L + "EV_SYN SYN_REPORT 00000000\n",
            L + "EV_KEY BTN_TOUCH UP\n"]


def _watch(monkeypatch, mine, lines):
    dev = types.SimpleNamespace(idx=0, serial="s", perf=None, scale=1.0, is_mine=lambda *a: mine)
    ctx = types.SimpleNamespace(dev=dev, step="x", human_pause=None, debug_shots=[], learner=None)
    w = human.HumanWatch(ctx, "adb")
    shots, done = [], []
    monkeypatch.setattr(w, "_shot", lambda: shots.append(1) or "img")
    monkeypatch.setattr(w, "_steering", lambda: False)
    monkeypatch.setattr(w, "_finish", lambda ev, before: done.append(ev))
    monkeypatch.setattr(human.subprocess, "Popen", lambda *a, **k: _Proc(lines))
    w._read()
    time.sleep(1.0)
    return shots, done


def test_bot_tap_takes_no_screenshot(monkeypatch):
    shots, done = _watch(monkeypatch, True, _tap_lines())
    assert shots == [] and done == []


def test_human_tap_still_recorded(monkeypatch):
    shots, done = _watch(monkeypatch, False, _tap_lines())
    assert len(shots) == 1 and len(done) == 1 and done[0]["type"] == "tap"


def test_touch_without_position_is_ignored(monkeypatch):
    L = "[  1.0] /dev/input/event2: "
    _shots, done = _watch(monkeypatch, False, [L + "EV_KEY BTN_TOUCH DOWN\n", L + "EV_KEY BTN_TOUCH UP\n"])
    assert done == []
