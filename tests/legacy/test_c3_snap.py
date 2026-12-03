"""C3 (docs/strategy/ml-chinh-xac.md): bam dung muc tieu - mau muc tieu tu cac lan cham an, che do bong."""
import os
import threading
import time

import cv2
import numpy as np

from bot import learn


def _button(cx=48, cy=48, size=96):
    img = np.full((size, size), 40, np.uint8)
    cv2.rectangle(img, (cx - 20, cy - 10), (cx + 20, cy + 10), 220, -1)
    cv2.putText(img, "OK", (cx - 12, cy + 6), 0, 0.5, 30, 2)
    return img


def test_build_target_needs_enough_crops_and_shape():
    crops = [_button() for _ in range(40)]
    assert learn.build_target(crops[:5]) is None
    t = learn.build_target(crops)
    assert t is not None and t.shape == (48, 48)
    assert learn.build_target([np.full((96, 96), 90, np.uint8)] * 40) is None      # mau phang


def test_match_shift_and_stability():
    t = learn.build_target([_button() for _ in range(40)])
    m = learn.match_shift(_button(), t)
    assert m[0] > 0.9 and abs(m[1]) <= 1 and abs(m[2]) <= 1
    off = learn.match_shift(_button(60, 40), t)                                   # nut lech 12 px phai, 8 px len
    assert abs(off[1] - 12) <= 1 and abs(off[2] + 8) <= 1
    assert learn.target_stable(t, [_button() for _ in range(10)]) == 1.0
    assert learn.target_stable(t, [_button(70, 48) for _ in range(10)]) == 0.0


def test_snap_stats():
    rows = [("k", 100, 100, 100, 100, 0.9, "changed"), ("k", 120, 100, 100, 100, 0.9, "none"),
            ("k", 121, 100, 100, 100, 0.9, "none"), ("k", 140, 100, 100, 100, 0.3, "changed"),
            ("k", None, None, 100, 100, None, "none")]
    r = learn.snap_stats(rows)[0]
    assert r == {"who": "k", "n": 4, "moved": 2, "moved_fail_pct": 100.0, "stay_fail_pct": 0.0}


class _Mem:
    def query(self, *a, **k):
        return []


def test_snap_suggest_shadow_on_frame():
    L = learn.Learner(_Mem(), {"learn": {}})
    L._targets = {"btn": {"tpl": learn.build_target([_button() for _ in range(40)]), "n": 40, "stable": 1.0}}
    frame = np.full((960, 540, 3), 40, np.uint8)
    g = _button(48, 48)
    frame[300:396, 200:296] = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)                  # nut tam (248, 348)
    sx, sy, conf = L.snap_suggest("btn", frame, 260, 340)                         # cham lech 12 / -8
    assert abs(sx - 248) <= 1 and abs(sy - 348) <= 1 and conf > 0.9
    assert L.snap_suggest("khac", frame, 260, 340) is None
    L.cfg["snap_shadow"] = False
    assert L.snap_suggest("btn", frame, 260, 340) is None


def test_crop_rotation_drops_oldest(tmp_path, monkeypatch):
    monkeypatch.setattr(learn, "CROPS", str(tmp_path))
    monkeypatch.setattr(learn, "CROPS_MAX", 10)
    monkeypatch.setattr(learn, "_crops", {"n": None, "busy": False})
    for i in range(10):
        p = tmp_path / f"{i:02d}.png"
        p.write_bytes(b"x")
        os.utime(p, (time.time() - 100 + i, time.time() - 100 + i))
    learn._crop_added()                      # 11 >= 10 -> xoay vong o luong nen
    for t in threading.enumerate():
        if t.name == "learn-crops":
            t.join(5)
    left = sorted(os.listdir(tmp_path))
    assert len(left) == 9 and "00.png" not in left                               # giu 90 %, xoa cu nhat
