"""29/11: ghim Tinh bao xanh luc (tiep te) / tim / xanh duong tren nen dat vang - mau rieng tung mau, khong gop."""
import cv2
import numpy as np

from bot.modules import notify


def _scene(pin_hsv):
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = cv2.cvtColor(np.uint8([[[22, 160, 150]]]), cv2.COLOR_HSV2BGR)[0, 0]      # nen dat vang (H 22)
    pin = cv2.cvtColor(np.uint8([[pin_hsv]]), cv2.COLOR_HSV2BGR)[0, 0]
    cv2.ellipse(img, (267, 394), (22, 27), 0, 0, 360, tuple(int(c) for c in pin), -1)
    cv2.circle(img, (267, 388), 8, (255, 255, 255), -1)                                 # icon trang
    return img


def test_pins_on_yellow_ground():
    for hsv in ([78, 195, 120], [136, 160, 115], [104, 195, 114]):                     # xanh luc, tim, xanh duong
        p = notify.special_pins(_scene(hsv), roi=notify.PIN_CENTER_ROI)
        assert p and abs(p[0][0] - 267) <= 4 and abs(p[0][1] - 394) <= 4, hsv


def test_wait_legion_returns_when_free(monkeypatch):
    from types import SimpleNamespace
    seq = iter([(1, 1), (1, 1), (0, 1)])
    monkeypatch.setattr(notify.time, "sleep", lambda s: None)
    ctx = SimpleNamespace(read_marches=lambda: next(seq), wd_reset=lambda *a: None)
    assert notify.wait_legion(ctx, max_s=60, every=0)


def test_wait_legion_times_out(monkeypatch):
    from types import SimpleNamespace
    t = {"now": 0.0}
    monkeypatch.setattr(notify.time, "time", lambda: t["now"])
    monkeypatch.setattr(notify.time, "sleep", lambda s: t.__setitem__("now", t["now"] + s))
    ctx = SimpleNamespace(read_marches=lambda: (1, 1), wd_reset=lambda *a: None)
    assert not notify.wait_legion(ctx, max_s=30, every=10)


def test_march_limit_text():
    from bot import intel_rules as IR
    assert IR.march_limit_text("doi ngi xuat chinh da dat gidi han, xuat chinh that-ba cy. i, vui long thu lai")
    assert not IR.march_limit_text("hanh quan 1/1 dang tro ve")


def test_confirm_departure_march_limit_is_no_march(monkeypatch):
    from types import SimpleNamespace

    from bot import intel_rules as IR
    monkeypatch.setattr(notify, "march_limit_toast", lambda ctx: True)
    ctx = SimpleNamespace(read_marches=lambda: None, tap_tpl=lambda n, **k: True, find=lambda n, **k: None,
                          march_sent=lambda: None, back_out=lambda *a: None)
    assert notify.confirm_departure(ctx, "rebels/btn_march_out") == IR.NO_MARCH
