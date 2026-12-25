"""Chu du an 08/12: tha cong trinh ra roi CHAM o dat trong (khong keo khap ban do)."""
from types import SimpleNamespace

import numpy as np
import pytest

from bot.modules import construct as C


def _ctx(monkeypatch, frames):
    """frames: danh sach footprint tra ve lan luot."""
    log = []
    it = iter(frames)
    last = [None]

    def fp(img):
        last[0] = next(it, last[0])
        return last[0]

    monkeypatch.setattr(C, "footprint", fp)
    monkeypatch.setattr(C, "_confirm", lambda ctx, img, cx, cy: "ok")
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    ctx = SimpleNamespace(dev=SimpleNamespace(swipe=lambda *a: log.append(("swipe",) + a)),
                          tap=lambda x, y, **k: log.append(("tap", x, y)),
                          shot=lambda: np.zeros((960, 540, 3), np.uint8), save_debug=lambda *a: None)
    return ctx, log


BAD = ("bad", 270, 450, (210, 402, 120, 97))


def test_taps_free_tile_instead_of_dragging(monkeypatch):
    monkeypatch.setattr(C, "next_spot", lambda img, fp, tried: (120, 250))
    ctx, log = _ctx(monkeypatch, [BAD, ("ok", 120, 250, (60, 200, 120, 97))])
    assert C._place(ctx, 95, 12) == "ok"
    assert [a[0] for a in log] == ["swipe", "tap"] and log[1][1:] == (120, 250)   # 1 lan keo the, roi cham


def test_pans_map_when_no_spot_in_view(monkeypatch):
    spots = iter([None, (120, 250)])
    monkeypatch.setattr(C, "next_spot", lambda img, fp, tried: next(spots, None))
    ctx, log = _ctx(monkeypatch, [BAD, None, ("ok", 120, 250, (60, 200, 120, 97))])
    assert C._place(ctx, 95, 12) == "ok"
    assert [a[0] for a in log] == ["swipe", "swipe", "tap"]


def test_gives_up_after_all_pans(monkeypatch):
    monkeypatch.setattr(C, "next_spot", lambda img, fp, tried: None)
    ctx, log = _ctx(monkeypatch, [BAD])
    assert C._place(ctx, 95, 12) == "no_spot"
    assert len([a for a in log if a[0] == "swipe"]) == 1 + len(C.PANS)


def test_falls_back_to_drag_when_tap_does_not_move(monkeypatch):
    monkeypatch.setattr(C, "next_spot", lambda img, fp, tried: (100, 220))
    ctx, log = _ctx(monkeypatch, [BAD, BAD, ("ok", 100, 220, (40, 170, 120, 97))])
    assert C._place(ctx, 95, 12) == "ok"
    assert log[-1][:5] == ("swipe", 270, 450, 100, 220)


def test_locked_card_is_not_a_placement_failure(monkeypatch):
    monkeypatch.setattr(C, "locked_popup", lambda img: True)
    ctx, log = _ctx(monkeypatch, [None])
    assert C._place(ctx, 95, 12) == "locked"
    assert C.note_fail({}, "k", 1000.0, reason="locked")["k"]["until"] == 1000.0 + 24 * 3600


def test_pan_never_starts_on_the_building():
    x1, y1, _, _ = C.pan_points(0, (360, 440, 120, 97))
    assert not (340 <= x1 <= 500 and 420 <= y1 <= 557)


@pytest.mark.parametrize("name,want", [("20261208-232919-i10-construct_nofp.png", True),
                                       ("20261208-213550-i10-construct_no_spot.png", False)])
def test_real_locked_popup(name, want):
    import shutil
    from pathlib import Path

    import cv2

    from bot import ocr
    fix = Path(__file__).resolve().parents[1] / "fixtures" / "construct" / name
    src = Path(__file__).resolve().parents[2] / "logs" / "shots" / name
    if not fix.exists() and src.exists():
        shutil.copy(src, fix)
    if not fix.exists() or not ocr.init("C:/Program Files/Tesseract-OCR/tesseract.exe"):
        pytest.skip("khong co anh that / Tesseract")
    assert C.locked_popup(cv2.imread(str(fix))) is want
