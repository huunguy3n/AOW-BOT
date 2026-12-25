"""R1/R2 (chu du an 13/12: "bot lap lai cac buoc kha nhieu, han che bam du thua"): nho CHO CHAM VO ICH xuyen luot ghe.

Cho = o luoi 40 px + dHash vung 96x96 quanh diem cham (giu dung "hinh dang" vat duoc cham, de cung toa do o trang khac
khong bi nham). Cham ma man khong doi `need` lan lien tiep -> bo qua `ttl_h` gio; cham an (man doi) -> quen ngay.
Luu fact theo may "dead:<ten>" trong memory.db (khong co tri nho -> chi trong ctx). Ham thuan o tren, lop luu o duoi.
Khong ap cho nut dong / quay lai (khong goi o do)."""
import time

import cv2

CELL = 40
HALF = 48
KEEP = 60           # toi da so cho nho moi noi
HAM_MAX = 6         # dHash 64 bit: <= 6 bit khac = cung vat (hoat anh nhe, so dem doi)


def _dhash(img):
    g = cv2.cvtColor(cv2.resize(img, (9, 8), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def key(img, x, y, half=HALF):
    """(o luoi, dHash vung quanh diem) | None khi khong cat duoc."""
    if getattr(img, "shape", None) is None:
        return None
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, x - half), max(0, y - half), min(w, x + half), min(h, y + half)
    if x1 - x0 < 16 or y1 - y0 < 16:
        return None
    return f"{x // CELL},{y // CELL}", _dhash(img[y0:y1, x0:x1])


def match(entries, k):
    """Ham thuan: ban ghi trung cho k (cung o, dHash gan) | None."""
    if not k:
        return None
    cell, hv = k
    for e in entries:
        if e.get("cell") == cell and bin(int(e.get("h", 0)) ^ hv).count("1") <= HAM_MAX:
            return e
    return None


def is_dead(entries, k, now, need=2):
    e = match(entries, k)
    return bool(e and int(e.get("n", 0)) >= need and float(e.get("until", 0)) > now)


def note(entries, k, changed, now, ttl_h=12.0):
    """Ham thuan -> danh sach moi. changed: cham lam man doi."""
    if not k:
        return entries
    out = [e for e in entries if float(e.get("until", 0)) > now or int(e.get("n", 0)) < 2]
    e = match(out, k)
    if changed:
        return [x for x in out if x is not e]
    if e is None:
        e = {"cell": k[0], "h": k[1], "n": 0}
        out.append(e)
    e["n"] = int(e.get("n", 0)) + 1
    e["until"] = now + ttl_h * 3600
    return out[-KEEP:]


class Spots:
    """Cho cham vo ich cua 1 noi (ten) tren 1 may."""

    def __init__(self, ctx, name, ttl_h=None, need=2, half=HALF, off=(0, 0)):
        """half / off: nua canh va do lech vung so hinh. 25/12: bieu tuong tren man thanh pho phai cat DUNG bieu tuong (nen
        3D troi phia sau): vung 96 px chi khop lai 37 % giua cac luot ghe, 32 px khop 95-100 %."""
        self.ctx, self.name = ctx, name
        self.half, self.off = half, off
        cfg = (getattr(ctx, "cfg", None) or {}).get("deadspots") or {}
        self.on = cfg.get("enabled", True)
        self.ttl_h = float(ttl_h if ttl_h is not None else cfg.get("ttl_h", 12))
        self.need = int(cfg.get("need", need))
        self.skipped = 0

    def _fact(self):
        return f"dead:{self.name}"

    def _load(self):
        m = getattr(self.ctx, "mem", None)
        v = m.fact(self.ctx.dev.idx, self._fact()) if m else getattr(self.ctx, "_dead_" + self.name, None)
        return list(v) if isinstance(v, list) else []

    def _save(self, entries):
        setattr(self.ctx, "_dead_" + self.name, entries)
        m = getattr(self.ctx, "mem", None)
        if m:
            m.set_fact(self.ctx.dev.idx, self._fact(), entries)

    def _key(self, img, x, y):
        return key(img, x + self.off[0], y + self.off[1], self.half)

    def dead(self, img, x, y):
        if not self.on:
            return False
        if is_dead(self._load(), self._key(img, x, y), time.time(), self.need):
            self.skipped += 1
            return True
        return False

    def note(self, img, x, y, changed):
        if not self.on:
            return
        before = self._load()
        after = note(before, self._key(img, x, y), changed, time.time(), self.ttl_h)
        if after != before:
            self._save(after)
