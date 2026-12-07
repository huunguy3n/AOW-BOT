"""Giai doan D (thi giac): ghi lai 'bot thay gi'. Chi doc/ghi quan sat, KHONG doi hanh vi bot.
Moi lan Vision.find tra mot anh mau -> ghi (ten, diem, nguong, hop) vao vong dem cua may do; thong ke theo anh mau
(so lan tra, so lan thay, gan khop = diem trong [nguong-NEAR, nguong)). Khung moi nhat + vong dem ghi ra data/eyes/
moi >= DUMP_S giay de web (qua trinh khac) doc."""
import json
import os
import threading
import time
from collections import deque

import cv2

NEAR = 0.15        # diem trong [nguong-NEAR, nguong) = 'gan khop' (diem mu: anh mau co nhung khop thieu chut)
DUMP_S = 2.0
MSG_MAX_BYTES = 2_000_000
KEEP = 60          # so lan tra gan nhat giu cho moi may
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "eyes")


class Eyes:
    def __init__(self, out=OUT):
        self.out = out
        self._tl = threading.local()
        self._lock = threading.Lock()
        self.ring = {}         # idx -> deque cac lan tra
        self.frame = {}        # idx -> (ts, anh)
        self.stats = {}        # ten -> [n, thay, gan_khop, tong_diem_khi_khong_thay]
        self._dump_t = {}
        self.msgs = {}         # idx -> deque thong bao game doc duoc (giai doan A)
        self.retry = [0, 0]    # nhin lai khi gan khop: [so lan, so lan thay]
        self.enabled = True

    def bind(self, idx, img):
        """Goi tu Ctx.shot (luong cua may): nho may hien tai + khung moi nhat; ghi ra dia han che tan suat."""
        if not self.enabled or idx is None:
            return
        self._tl.idx = idx
        now = time.time()
        with self._lock:
            self.frame[idx] = (now, img)
            due = now - self._dump_t.get(idx, 0.0) >= DUMP_S
            if due:
                self._dump_t[idx] = now
        if due:
            self._dump(idx)

    def note(self, name, score, th, loc, size, shape):
        """Mot lan tra anh mau. score None = khong co diem (mau lon hon vung tim / thieu mau)."""
        if not self.enabled:
            return
        idx = getattr(self._tl, "idx", None)
        hit = score is not None and score >= th
        near = score is not None and not hit and score >= th - NEAR
        with self._lock:
            s = self.stats.setdefault(name, [0, 0, 0, 0.0])
            s[0] += 1
            if hit:
                s[1] += 1
            else:
                s[2] += 1 if near else 0
                s[3] += score or 0.0
            if idx is None:
                return
            d = self.ring.setdefault(idx, deque(maxlen=KEEP))
            box = [loc[0] - size[0] // 2, loc[1] - size[1] // 2, size[0], size[1]] if loc and size else None
            d.append({"t": round(time.time(), 2), "n": name, "s": None if score is None else round(score, 3),
                      "th": round(th, 2), "hit": hit, "box": box, "fw": shape[1], "fh": shape[0]})

    def note_msg(self, idx, step, reason, text):
        """Thong bao noi cua game sau mot cu cham: giu trong bo nho (web) + ghi noi vao messages.jsonl (de bo sung
        luat chan viec tu du lieu that)."""
        if not self.enabled:
            return
        row = {"t": round(time.time()), "idx": idx, "step": step, "reason": reason, "text": text[:160]}
        with self._lock:
            self.msgs.setdefault(idx, deque(maxlen=20)).append(row)
        try:
            os.makedirs(self.out, exist_ok=True)
            path = os.path.join(self.out, "messages.jsonl")
            if os.path.exists(path) and os.path.getsize(path) > MSG_MAX_BYTES:
                os.replace(path, path + ".1")
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def note_retry(self, found):
        with self._lock:
            self.retry[0] += 1
            self.retry[1] += int(bool(found))

    def _dump(self, idx):
        try:
            os.makedirs(self.out, exist_ok=True)
            with self._lock:
                ts, img = self.frame.get(idx, (0, None))
                rows = list(self.ring.get(idx, ()))
                stats = {k: list(v) for k, v in self.stats.items()}
                msgs, retry = list(self.msgs.get(idx, ())), list(self.retry)
            if img is None:
                return
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                self._atomic(os.path.join(self.out, f"{idx}.jpg"), buf.tobytes())
            data = {"idx": idx, "ts": ts, "rows": rows, "stats": stats, "msgs": msgs, "retry": retry}
            self._atomic(os.path.join(self.out, f"{idx}.json"), json.dumps(data).encode("utf-8"))
        except Exception:      # quan sat phu: khong bao gio duoc lam hong bot
            pass

    @staticmethod
    def _atomic(path, b):
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(b)
        os.replace(tmp, path)


EYES = Eyes()
