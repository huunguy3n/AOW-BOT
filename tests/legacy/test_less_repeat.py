"""20/12 (chu du an: "con rat nhieu diem lap lai"): chup nhanh tu LDPlayer + moi viec 1 lan / luot ghe."""
import types

import numpy as np
import pytest

from bot import ldshot, steer, visit
from bot.modules import campaign, research, upgrade

H, W = ldshot.H, ldshot.W


def img(v):
    return np.full((H, W, 3), v, np.uint8)


class Nat:
    def __init__(self, frames):
        self.frames, self.up, self.closed = frames, True, False

    def alive(self):
        return self.up

    def grab(self):
        f = self.frames[0] if len(self.frames) == 1 else self.frames.pop(0)
        if isinstance(f, Exception):
            raise f
        return f

    def close(self):
        self.closed = True


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def fast(nat, clk=None):
    clk = clk or Clock()
    return ldshot.FastShot("x", 0, opener=lambda: nat, clock=clk, sleep=clk.sleep), clk


def adb(v, calls):
    def f():
        calls.append(v)
        return img(v)
    return f


def test_list2_row():
    t = "0,LDPlayer,1,2,1,111,222,540,960,240\n1,B,0,0,0,-1,-1,540,960,240\n"
    assert ldshot.row_of(t, 0) == (111, 540, 960)
    assert ldshot.row_of(t, 1) is None and ldshot.row_of(t, 5) is None and ldshot.row_of("", 0) is None


def test_fast_after_validation_then_periodic_adb():
    calls = []
    f, clk = fast(Nat([img(50)]))
    assert f.shot(adb(50, calls)).mean() == 50 and f.ok and len(calls) == 1
    for _ in range(5):
        assert f.shot(adb(50, calls)) is not None
    assert len(calls) == 1                       # khong con goi ADB
    clk.t += 121
    f.shot(adb(50, calls))
    assert len(calls) == 2                       # doi chieu dinh ky (phat hien may treo)


def test_mismatch_on_static_screen_uses_adb_and_stops_fast():
    calls = []
    f, _ = fast(Nat([img(50)]))
    assert f.shot(adb(120, calls)).mean() == 120     # anh ADB duoc dung, khong phai anh sai
    assert not f.ok and f.nat is None
    assert f.shot(adb(120, calls)) is None           # -> Device dung ADB


def test_moving_screen_is_not_a_mismatch():
    calls = []
    f, _ = fast(Nat([img(10), img(200), img(90)]))
    assert f.shot(adb(90, calls)).mean() == 90
    assert f.nat is not None and not f.ok            # chua ket luan -> lan sau doi chieu lai


def test_vm_gone_or_crash_falls_back():
    calls = []
    n = Nat([img(50)])
    f, _ = fast(n)
    f.shot(adb(50, calls))
    n.up = False
    assert f.shot(adb(50, calls)) is None and n.closed
    f2, _ = fast(Nat([OSError("access violation")]))
    assert f2.shot(adb(50, calls)) is None


def test_adb_error_during_check_reaches_device():
    f, clk = fast(Nat([img(50)]))
    f.shot(adb(50, []))
    clk.t += 500

    def bad():
        raise RuntimeError("treo")
    with pytest.raises(RuntimeError):
        f.shot(bad)
    with pytest.raises(RuntimeError):                # lan sau van hoi ADB -> Device.dead nhu truoc
        f.shot(bad)


def test_gap_and_pad():
    f, clk = fast(Nat([img(50)]))
    f.shot(adb(50, []))
    t = clk.t
    f.shot(adb(50, []))
    assert clk.t - t == pytest.approx(0.2)
    clk.t += 5
    t = clk.t
    f.shot(adb(50, []), after_action=True)
    assert clk.t - t == pytest.approx(0.15)


def test_stream_uses_fast_only_when_ready(monkeypatch):
    monkeypatch.setattr(steer, "FrameStream", lambda *a: "adb")
    f, _ = fast(Nat([img(50)]))
    assert steer.open_stream("a", "s", {"fast": f}) == "adb" and steer.open_stream("a", "s", {}) == "adb"
    f.shot(adb(50, []))
    s = steer.open_stream("a", "s", {"fast": f, "stream_fps": 100})
    fr, t = s.latest(0)
    assert fr.shape == (H, W, 3) and s.latest(t)[1] > t
    s.restart()
    assert s.inner == "adb"


def test_device_uses_fast_then_adb():
    from bot.device import Device
    d = Device("adb", 0)
    d._screencap = lambda tries: "ADB"
    assert d.screencap() == "ADB"
    d.fast = types.SimpleNamespace(shot=lambda ref, after_action: "NHANH")
    assert d.screencap() == "NHANH"
    d.fast = types.SimpleNamespace(shot=lambda ref, after_action: None)
    assert d.screencap() == "ADB"


def test_once_per_visit():
    c = types.SimpleNamespace()
    assert visit.ran_lately(c, "campaign", 0) == (False, None)
    visit.note_ran(c, "campaign", 1, 100)
    visit.note_ran(c, "intel", 1, 100)
    assert visit.ran_lately(c, "campaign", 200) == (True, 1)
    assert visit.ran_lately(c, "campaign", 100 + visit.ONCE_MAX_S)[0] is False
    assert visit.ran_lately(c, "intel", 101)[0] is False          # ghim moi sinh lien tuc -> khong chan


class Mem(dict):
    def fact(self, i, k):
        return self.get(k)

    def set_fact(self, i, k, v):
        self[k] = v


def test_campaign_waits_for_power_even_when_setting_fights_all():
    m = Mem(campaign_need_power=105, resources={"power": 100})
    assert campaign.power_need(m, 0, 5, 3) == (105, 100)
    assert campaign.power_need(m, 0, 2, 3) == (None, None)        # chua thua du 3 lan -> van danh
    m["resources"] = {"power": 106}
    assert campaign.power_need(m, 0, 5, 3) == (None, None)
    assert campaign.power_need(None, 0, 5, 3) == (None, None)


def test_upgrade_does_not_touch_screen_while_holding(monkeypatch):
    monkeypatch.setattr(upgrade.build, "finished", lambda c: False)
    monkeypatch.setattr(upgrade.hqplan, "holding", lambda c: "giu tai nguyen")
    c = types.SimpleNamespace(cfg={}, mem=Mem(hq_level=12), dev=types.SimpleNamespace(idx=0))   # khong co ensure_city
    assert upgrade.run(c) == 0


def test_research_skips_kept_until_level_changes():
    now = 1000
    m = Mem(hq_level=12, research_skip={"0:1": 5000})
    c = types.SimpleNamespace(mem=m, dev=types.SimpleNamespace(idx=0))
    assert research.fresh_skips(c, now) == {"0:1": 5000}
    assert research.fresh_skips(c, now) == {"0:1": 5000}
    m["research_wait_lab_until"] = 2000                           # dang nang Vien: chua xong -> giu
    assert research.fresh_skips(c, now) == {"0:1": 5000}
    assert research.fresh_skips(c, 2001) == {}                    # Vien len cap -> thu lai
    m["research_skip"] = {"0:1": 5000}
    m["hq_level"] = 13
    assert research.fresh_skips(c, 2002) == {}


def test_research_all_idle():
    tree = {"scan": {str(b): {"t": 100, "hq": 12} for b in (0, 1, 2)}, "nodes": {"0:0:1:1": [1, 5, 100]}}
    assert not research.all_idle(tree, {}, [0, 1, 2], 200, 3600, 12)          # con node mo
    assert research.all_idle(tree, {"0:0:1:1": 999}, [0, 1, 2], 200, 3600, 12)
    assert not research.all_idle(tree, {"0:0:1:1": 999}, [0, 1, 2], 200, 3600, 13)
    assert not research.all_idle({}, {}, [0, 1, 2], 200, 3600, 12)
