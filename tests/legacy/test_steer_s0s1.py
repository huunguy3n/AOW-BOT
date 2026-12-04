"""S0 + S1 lo trinh ML tran chay duong (chu du an duyet 2026-11-28): keo o luong rieng, ghi du lieu tran sach."""
import glob
import itertools
import json
import os
import threading
import time

import cv2
import numpy as np
import pytest

from bot import steer, steerrec
from bot.touch import DragWorker, SyncDrag


class FakeFinger:
    def __init__(self, delay=0.05):
        self.down_, self.x, self.y = False, None, None
        self.calls, self.delay = [], delay
        self.lock = threading.Lock()

    def down(self, x, y):
        self.down_, self.x, self.y = True, x, y
        self.calls.append(("down", x))

    def up(self):
        self.down_ = False
        self.calls.append(("up", None))

    def release_all(self):
        self.down_ = False
        self.calls.append(("release_all", None))

    def drag_by(self, dx, step=15, dt=0.01, y=None):
        assert self.lock.acquire(blocking=False), "2 lenh adb cung luc tren 1 ngon tay"
        try:
            time.sleep(self.delay)
            self.calls.append(("drag", dx))
            self.x += dx
        finally:
            self.lock.release()

    def close(self):
        self.up()


def _wait(cond, t=3.0):
    t0 = time.time()
    while time.time() - t0 < t:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_worker_set_target_never_blocks_and_moves_in_chunks():
    fg = FakeFinger(delay=0.1)
    fg.down(270, 700)
    w = DragWorker(fg, chunk=90)
    try:
        t = time.perf_counter()
        w.set_target(500)
        assert time.perf_counter() - t < 0.02           # vong lai khong cho lenh adb
        assert _wait(lambda: not w.busy())
        drags = [c[1] for c in fg.calls if c[0] == "drag"]
        assert all(abs(d) <= 90 for d in drags) and sum(drags) == pytest.approx(230)
        x, moved = w.snapshot()
        assert x == pytest.approx(500) and moved == pytest.approx(230)
        assert w.snapshot()[1] == 0                      # snapshot xoa bo dem
    finally:
        w.stop()


def test_worker_retargets_between_chunks():
    """Khung moi bao vat can -> doi huong ngay sau khuc dang chay, khong keo het lenh cu."""
    fg = FakeFinger(delay=0.15)
    fg.down(270, 700)
    w = DragWorker(fg, chunk=60)
    try:
        w.set_target(500)
        assert _wait(lambda: any(c[0] == "drag" for c in fg.calls))
        w.set_target(100)
        assert _wait(lambda: not w.busy())
        drags = [c[1] for c in fg.calls if c[0] == "drag"]
        assert drags[0] > 0 and drags[-1] < 0
        assert sum(d for d in drags if d > 0) <= 120     # khong keo het 230 px ve phai
        assert fg.x == pytest.approx(100)
    finally:
        w.stop()


def test_worker_regrip_waits_for_chunk_and_drops_target():
    fg = FakeFinger(delay=0.1)
    fg.down(270, 700)
    w = DragWorker(fg, chunk=90)
    try:
        w.set_target(480)
        assert _wait(w.busy)
        w.regrip(40, 700)
        assert fg.down_ and fg.x == 40
        time.sleep(0.3)
        assert fg.x == 40                                # dich cu bi huy, khong keo tiep tu cho moi
        assert w.snapshot()[0] == 40
    finally:
        w.stop()


def test_worker_ignores_small_moves_and_up():
    fg = FakeFinger()
    fg.down(270, 700)
    w = DragWorker(fg, min_px=20)
    try:
        w.set_target(280)
        time.sleep(0.15)
        assert not [c for c in fg.calls if c[0] == "drag"]
        w.up()
        w.set_target(450)
        time.sleep(0.15)
        assert not [c for c in fg.calls if c[0] == "drag"]   # tay da nhac -> khong keo
    finally:
        w.stop()


def test_sync_drag_keeps_old_behaviour():
    fg = FakeFinger(delay=0.0)
    fg.down(270, 700)
    d = SyncDrag(fg)
    d.set_target(400)
    assert fg.x == 400 and d.snapshot() == (400, 130)
    d.set_target(410)                                    # < 20 px -> bo qua nhu cu (abs(d) >= 8 linh)
    assert fg.x == 400


# ---------------------------------------------------------------- S1 ghi du lieu
def _road(badge_y=None):
    img = np.zeros((960, 540, 3), np.uint8)
    img[:] = (95, 115, 140)
    cv2.line(img, (520, 253), (520, 593), (40, 40, 40), 4)
    if badge_y is not None:
        blue = cv2.cvtColor(np.uint8([[[112, 200, 160]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
        cv2.circle(img, (520, badge_y), 14, blue, -1)
    return img


def test_progress_reads_badge_height():
    assert steerrec.progress(_road(593)) == pytest.approx(0.0, abs=0.02)
    assert steerrec.progress(_road(253)) == pytest.approx(1.0, abs=0.02)
    assert steerrec.progress(_road(423)) == pytest.approx(0.5, abs=0.02)
    assert steerrec.progress(_road()) is None
    img = _road()
    blue = cv2.cvtColor(np.uint8([[[112, 200, 160]]]), cv2.COLOR_HSV2BGR)[0, 0].tolist()
    cv2.circle(img, (505, 400), 14, blue, -1)                           # khoi xanh lech khoi vach
    assert steerrec.progress(img) is None


FIX = sorted(glob.glob("logs/steer/1795882753_0[0-2][0-9].jpg"))


@pytest.mark.skipif(len(FIX) < 20, reason="khung that logs/steer khong co")
def test_progress_rises_on_real_battle():
    p = [steerrec.progress(cv2.imread(f)) for f in FIX[:25]]
    p = [v for v in p if v is not None]
    assert len(p) >= 20 and p[-1] > p[0] + 0.5
    assert all(b >= a - 0.03 for a, b in itertools.pairwise(p))                # chi tang (sai so nho)


def test_battle_rec_writes_frames_trace_meta_and_prunes(tmp_path):
    root = str(tmp_path)
    for k in range(3):
        os.makedirs(os.path.join(root, f"{100 + k}_i9"))
    r = steerrec.BattleRec(root, {"inst": 2, "step": "intel", "t0": 2000}, keep=2, start=False)
    assert steerrec.last_id() == "2000_i2"
    for i in range(3):
        r.add(i, _road(500 - 50 * i), {"i": i, "t": i * 0.4, "lat_ms": 120, "loop_ms": 90, "prog": 0.1 * i,
                                       "det": steerrec.det_json({"buff": [(1, 2, 3)], "nerf": [], "bolt": [270]})})
    d = r.close(result="win", dur_s=1.2)
    meta, rows = steerrec.load(d)
    assert meta["result"] == "win" and meta["frames"] == 3 and meta["inst"] == 2 and meta["id"] == "2000_i2"
    assert rows[0]["img"] == "f_000.jpg" and os.path.exists(os.path.join(d, "f_002.jpg"))
    assert rows[1]["det"] == {"buff": [[1, 2, 3]], "bolt": [270]}
    assert sorted(os.listdir(root)) == ["102_i9", "2000_i2"]          # giu 2 tran moi nhat
    s = steerrec.summarize(meta, rows)
    assert s["dps"] == pytest.approx(2.5) and s["prog_end"] == pytest.approx(0.2) and s["lat_p50"] == 120


def test_battle_rec_drops_when_queue_full(tmp_path):
    r = steerrec.BattleRec(str(tmp_path), {"inst": 1, "t0": 5}, max_queue=2, start=False)
    for i in range(5):
        r.add(i, None, {"i": i})
    assert r.dropped == 3
    meta, rows = steerrec.load(r.close(result="lose"))
    assert meta["dropped"] == 3 and len(rows) == 2


def test_battle_opts_defaults():
    o = steer.battle_opts({"rec_dir": "x"}, inst=3, step="campaign")
    assert o["async_drag"] is True and o["drag_chunk_px"] == 90 and o["rec_dir"] == "x"
    assert o["meta"] == {"inst": 3, "step": "campaign"}
    assert steer.battle_opts(None)["rec_dir"] is None


# ---------------------------------------------------------------- vong lai that voi luong anh / ngon tay gia
class FakeStream:
    def __init__(self, *a, **k):
        self.t0, self.n, self.restarts = time.time(), 0, 0

    def latest(self, newer_than=0, timeout=2.0):
        time.sleep(0.05)                                  # ~20 khung/s
        self.n += 1
        y = max(253, 593 - 10 * self.n)
        return _road(y), time.time()

    def restart(self):
        self.restarts += 1

    def fps(self):
        return 20.0

    def close(self):
        pass


class FakeVision:
    def __init__(self, end_after):
        self.t_end = time.time() + end_after

    def list(self, prefix):
        return []

    def find(self, img, name, th=None):
        if name == "campaign/res_win":
            return time.time() > self.t_end
        if name in steer.RESULT_TPLS:
            return time.time() > self.t_end
        return False

    def best(self, img, name):
        return None


@pytest.mark.parametrize("use_async", [True, False])
def test_run_battle_loop_records_and_reports(tmp_path, monkeypatch, use_async):
    fingers = []

    def mk_finger(*a, **k):
        f = FakeFinger(delay=0.3)                         # lenh adb keo cham nhu may that
        fingers.append(f)
        return f
    monkeypatch.setattr(steer, "FrameStream", FakeStream)
    monkeypatch.setattr(steer, "Finger", mk_finger)
    monkeypatch.setattr(steer, "detect", lambda img: {"buff": [(450, 500, 60)], "nerf": [], "danger": [],
                                                      "enemy": [], "block": [], "target": []})
    opts = steer.battle_opts({"rec_dir": str(tmp_path), "async_drag": use_async}, inst=4, step="campaign")
    r = steer.run_battle("adb", "emulator-5562", FakeVision(end_after=2.5), timeout=20, is_battle=lambda v, i: True,
                         enter_wait=2, opts=opts)
    assert r == "win"
    d = glob.glob(os.path.join(str(tmp_path), "*_i4"))[0]
    meta, rows = steerrec.load(d)
    assert meta["result"] == "win" and meta["step"] == "campaign" and meta["async_drag"] is use_async
    assert meta["arm"] == "base" and meta["prog_end"] is not None   # S3: chua co tran -> bo goc truoc
    assert rows and all(set(("lat_ms", "finger", "target", "prog", "det")) <= set(x) for x in rows)
    assert rows[-1]["prog"] > rows[0]["prog"]
    assert any(c[0] == "drag" for c in fingers[0].calls)  # da keo ve phia buff
    if use_async:   # keo 0,3 s/khuc khong chan vong lai -> nhieu quyet dinh hon so khuc keo
        assert len(rows) > 2 * sum(c[0] == "drag" for c in fingers[0].calls)
    assert not fingers[0].down_                           # tran xong -> nhac tay
    json.dumps(meta)
