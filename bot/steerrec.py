"""S1 (lo trinh ML tran chay duong, chu du an duyet 2026-11-28): GHI DU LIEU SACH cho moi tran lai.

Moi tran = 1 thu muc <root>/<t0>_i<may>/:
  f_000.jpg ...   khung THO (khong ve chu thich - khung debug logs/steer da ve vong len, khong hoc duoc)
  trace.jsonl     moi khung 1 dong: thoi diem, do tre, nhan dien (toa do vat), hanh dong (dich, ngon tay, do keo
                  da gui), tien do quang duong (thanh doc ben phai) = tin hieu thuong day dac
  meta.json       may, buoc, ket qua, thoi gian, toc do vong lai, phien ban bo lai
Ghi o LUONG RIENG (hang doi) -> vong lai khong cho ma JPEG / dia. Hang doi day -> bo khung (dem trong meta).
Giu toi da `keep` tran (xoa cu nhat). Moi loi ghi bi nuot: ghi du lieu khong duoc lam hong tran.

progress(img): ham thuan, doc thanh tien do doc ben phai (vach x 519-522, y 253 dinh -> 593 day; huy hieu mu xanh
di len khi doi quan tien). Do tren logs/steer/1795882753_*: huy hieu y 561 (8 M) -> 266 (~63 M).
"""
import json
import logging
import os
import queue
import shutil
import threading
import time

import cv2
import numpy as np

log = logging.getLogger("aow")

VERSION = "s1-1"
BAR_X = (505, 536)          # vung tim huy hieu (rong hon vach 519-522: huy hieu ~30 px)
BAR_Y = (253, 593)          # dinh / day vach tien do
BADGE_MIN_PX = 150          # so diem xanh toi thieu de tin la huy hieu (khung that: 300-350)
_tl = threading.local()


def progress(img):
    """-> ti le quang duong 0..1 (0 = vach day, 1 = toi co dich) hoac None (khong thay huy hieu). Ham thuan."""
    try:
        y0, y1 = BAR_Y[0] - 25, BAR_Y[1] + 25
        hsv = cv2.cvtColor(img[y0:y1, BAR_X[0]:BAR_X[1]], cv2.COLOR_BGR2HSV)
        m = (hsv[..., 0] >= 100) & (hsv[..., 0] <= 125) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 80)
        ys, xs = np.nonzero(m)
        if len(ys) < BADGE_MIN_PX:
            return None
        if abs(float(np.median(xs)) + BAR_X[0] - 520) > 6:      # khoi xanh khong nam tren vach -> khong phai huy hieu
            return None
        y = float(np.median(ys)) + y0
        return round(min(1.0, max(0.0, (BAR_Y[1] - y) / (BAR_Y[1] - BAR_Y[0]))), 4)
    except Exception:
        return None


def _boxes(objs):
    return [[int(a), int(b), int(c)] for a, b, c in objs]


def det_json(det):
    """Nhan dien -> dict gon de ghi (bo khoa rong)."""
    out = {}
    for k, v in det.items():
        if not v:
            continue
        if k == "bolt":
            out[k] = [int(h) for h in v]
        else:
            try:
                out[k] = _boxes(v)
            except (TypeError, ValueError):
                pass
    return out


def prune(root, keep):
    """Giu `keep` thu muc tran moi nhat (ten bat dau bang t0) trong root."""
    try:
        ds = sorted((d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)) and d.split("_")[0].isdigit()),
                    key=lambda d: int(d.split("_")[0]))
        for d in ds[:max(0, len(ds) - keep)]:
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
    except OSError:
        pass


class BattleRec:
    def __init__(self, root, meta, keep=400, quality=85, max_queue=40, start=True):
        self.root, self.keep, self.quality = root, keep, quality
        self.meta = dict(meta)
        self.t0 = self.meta.setdefault("t0", time.time())
        self.id = f"{int(self.t0)}_i{self.meta.get('inst', 'x')}"
        self.meta["id"] = self.id
        self.dir = os.path.join(root, self.id)
        self.q = queue.Queue(maxsize=max_queue)
        self.frames = self.dropped = 0
        self.ok = True
        try:
            os.makedirs(self.dir, exist_ok=True)
            self.trace = open(os.path.join(self.dir, "trace.jsonl"), "w", encoding="utf-8")
        except OSError as e:
            log.debug("BattleRec: %s", e)
            self.ok, self.trace = False, None
        self.thread = None
        if self.ok and start:
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()
        _tl.last = self.id

    def add(self, i, img, row):
        """Vong lai goi moi khung. Khong bao gio chan: hang doi day -> bo khung."""
        if not self.ok:
            return
        try:
            self.q.put_nowait((i, img, row))
        except queue.Full:
            self.dropped += 1

    def _write(self, item):
        i, img, row = item
        if img is not None:
            cv2.imwrite(os.path.join(self.dir, f"f_{i:03d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            row = dict(row, img=f"f_{i:03d}.jpg")
        self.trace.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.frames += 1

    def _loop(self):
        while True:
            item = self.q.get()
            if item is None:
                return
            try:
                self._write(item)
            except Exception as e:                       # noqa: BLE001 - loi dia khong lam hong tran
                log.debug("BattleRec ghi: %s", e)

    def close(self, **extra):
        if not self.ok:
            return None
        try:
            if self.thread:
                self.q.put(None)
                self.thread.join(timeout=15)
            else:                                        # test: ghi dong bo
                while not self.q.empty():
                    it = self.q.get_nowait()
                    if it is not None:
                        self._write(it)
            self.trace.close()
            self.meta.update(extra, frames=self.frames, dropped=self.dropped, version=VERSION)
            with open(os.path.join(self.dir, "meta.json"), "w", encoding="utf-8") as f:
                json.dump(self.meta, f, ensure_ascii=False, indent=1)
            prune(self.root, self.keep)
            return self.dir
        except Exception as e:                           # noqa: BLE001
            log.debug("BattleRec close: %s", e)
            return None


def last_id():
    """Id ban ghi tran gan nhat cua luong nay (gan vao battle_ev.note)."""
    return getattr(_tl, "last", None)


def clear_last():
    _tl.last = None


def load(d):
    """Doc 1 ban ghi -> (meta, [dong trace])."""
    meta = {}
    p = os.path.join(d, "meta.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            meta = json.load(f)
    rows = []
    p = os.path.join(d, "trace.jsonl")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return meta, rows


def summarize(meta, rows):
    """So do 1 tran (ham thuan): quyet dinh/giay, do tre, tien do dau-cuoi, toc do tien do."""
    ts = [r["t"] for r in rows if "t" in r]
    dur = (ts[-1] - ts[0]) if len(ts) >= 2 else 0.0
    lat = sorted(r["lat_ms"] for r in rows if r.get("lat_ms") is not None)
    loop = sorted(r["loop_ms"] for r in rows if r.get("loop_ms") is not None)
    prog = [(r["t"], r["prog"]) for r in rows if r.get("prog") is not None]

    def pct(a, q):
        return a[min(len(a) - 1, int(q * len(a)))] if a else None
    return {"id": meta.get("id"), "inst": meta.get("inst"), "step": meta.get("step"), "result": meta.get("result"),
            "frames": len(rows), "dur_s": round(dur, 1),
            "dps": round((len(rows) - 1) / dur, 2) if dur > 0 else None,
            "lat_p50": pct(lat, 0.5), "lat_p90": pct(lat, 0.9), "loop_p50": pct(loop, 0.5),
            "prog_end": prog[-1][1] if prog else None,
            "prog_rate": round((prog[-1][1] - prog[0][1]) / (prog[-1][0] - prog[0][0]), 4)
            if len(prog) >= 2 and prog[-1][0] > prog[0][0] else None,
            "dropped": meta.get("dropped", 0), "async": meta.get("async_drag"), "arm": meta.get("arm")}
