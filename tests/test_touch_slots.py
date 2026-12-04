"""#2 29/11: game bo qua ngon tay cua bot toi khi nguoi click chuot -> luon chon khe 0, nhac moi ngon ket truoc tran."""
from bot import touch


def _capture(monkeypatch):
    cmds = []
    monkeypatch.setattr(touch.subprocess, "run", lambda args, **k: cmds.append(args[-1]))
    return cmds


def test_down_up_select_slot0(monkeypatch):
    cmds = _capture(monkeypatch)
    f = touch.Finger("adb", "s")
    f.down(270, 700)
    f.up()
    assert cmds[0].startswith("sendevent /dev/input/event2 3 47 0;")
    assert cmds[1].startswith("sendevent /dev/input/event2 3 47 0;")


def test_drag_selects_slot_first(monkeypatch):
    cmds = _capture(monkeypatch)
    f = touch.Finger("adb", "s")
    f.down(270, 700)
    f.drag_by(60)
    assert cmds[-1].startswith("sendevent /dev/input/event2 3 47 0;") and cmds[-1].count("3 47") == 1


def test_release_all_clears_every_slot_then_back_to_0(monkeypatch):
    cmds = _capture(monkeypatch)
    f = touch.Finger("adb", "s")
    f.down(270, 700)
    f.release_all()
    c = cmds[-1]
    for k in range(touch.Finger.NSLOTS):
        assert f"3 47 {k}; sendevent /dev/input/event2 3 57 4294967295" in c
    assert c.rstrip().endswith("3 47 0; sendevent /dev/input/event2 0 0 0") and not f.down_


def test_down_sends_pressure_so_android_sees_touch_not_hover(monkeypatch):
    """dumpsys #2: pressure=0 -> isHovering=true, HOVER_MOVE -> game khong nhan keo."""
    cmds = _capture(monkeypatch)
    touch.Finger("adb", "s").down(270, 700)
    c = cmds[0]
    assert "3 58 1;" in c and "1 330 1;" in c and "1 325 1;" in c
    assert c.index("3 58 1") < c.index("3 53 ")          # pressure truoc toa do, cung 1 SYN
