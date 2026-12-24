"""Chup man hinh TRUC TIEP tu LDPlayer (20/12, chu du an: "con rat nhieu diem lap lai, cai thien thoi gian").

Do 20/12 luot ghe #0 24 phut: 1144 lan chup qua ADB = 43 % thoi gian (0,33-0,55 s / lan). LDPlayer co san ham chup trong
ldopengl64.dll (CreateScreenShotInstance) doc thang bo dem khung cua may: ~5 ms, anh giong het ADB tung diem (do tren #0, #1).
CHI DOC hinh, khong gui gi vao may / game. Hong o bat ky cho nao -> tra None, bot/device.py dung ADB nhu cu.

An toan:
- tien trinh may (pid trong `ldconsole list2`) phai con song truoc moi lan chup; may bat lai -> mo lai.
- luc mo va moi `check_s` giay: doi chieu voi 1 khung ADB. Man dung yen ma hai anh khac nhau -> bo chup nhanh `RETRY_S`.
  Khung ADB dinh ky nay cung la cho phat hien may treo (Device.dead) nhu truoc.
- cach nhau toi thieu `min_gap_s` giua 2 khung va `pad_s` sau thao tac: cho code cu dua vao do tre san co cua ADB.
"""
import ctypes as C
import logging
import os
import subprocess
import threading
import time

import numpy as np

log = logging.getLogger("aow")

W, H = 540, 960
RETRY_S = 60.0          # khong mo duoc / doi chieu sai -> thu lai sau N giay
SAME_MEAN = 3.0         # lech trung binh (0..255) giua 2 anh coi la CUNG man
_dll = None
_dll_lock = threading.Lock()


def row_of(text, vm):
    """Ham thuan: `ldconsole list2` -> (pid may ao, w, h) cua may `vm` | None (tat / khong doc duoc)."""
    for line in (text or "").splitlines():
        a = line.strip().split(",")
        if len(a) >= 10 and a[0] == str(vm):
            try:
                pid, w, h = int(a[5]), int(a[7]), int(a[8])
            except ValueError:
                return None
            return (pid, w, h) if a[4] == "1" and pid > 0 else None
    return None


def diff(a, b):
    return float(np.abs(a[::4, ::4].astype(np.int16) - b[::4, ::4]).mean())


def verdict(before, ref, after):
    """Ham thuan: khung ADB `ref` chup giua 2 khung nhanh. -> True (khop) | False (man dung yen ma khac) | None (man dang
    chuyen dong, chua ket luan duoc)."""
    if ref is None or ref.shape != before.shape:
        return False
    if min(diff(before, ref), diff(after, ref)) <= SAME_MEAN:
        return True
    return False if diff(before, after) <= 1.0 else None


class _Native:
    """1 phien chup cua 1 may (dll + pid)."""

    def __init__(self, dll, vm, pid):
        self.obj = None
        self.k32 = C.WinDLL("kernel32", use_last_error=True)
        self.k32.OpenProcess.restype = C.c_void_p
        self.k32.WaitForSingleObject.argtypes = [C.c_void_p, C.c_uint]
        self.k32.CloseHandle.argtypes = [C.c_void_p]
        self.h = self.k32.OpenProcess(0x00100000, False, pid)     # SYNCHRONIZE: chi de biet tien trinh con song
        if not self.h:
            raise OSError("khong mo duoc tien trinh may ao")
        f = dll.CreateScreenShotInstance
        f.restype, f.argtypes = C.c_void_p, [C.c_uint, C.c_uint]
        self.obj = f(vm, pid)
        if not self.obj:
            self.close()
            raise OSError("CreateScreenShotInstance tra ve rong")
        vt = C.cast(C.cast(self.obj, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
        self._cap = C.WINFUNCTYPE(C.c_void_p, C.c_void_p)(vt[1])
        self._rel = C.WINFUNCTYPE(None, C.c_void_p)(vt[2])

    def alive(self):
        return bool(self.h) and self.k32.WaitForSingleObject(self.h, 0) == 0x102      # WAIT_TIMEOUT = con chay

    def grab(self):
        p = self._cap(self.obj)
        if not p:
            return None
        return np.frombuffer(C.string_at(p, W * H * 3), np.uint8).reshape(H, W, 3)[::-1].copy()

    def close(self):
        obj, h, self.obj, self.h = self.obj, self.h, None, None
        if obj:
            try:
                self._rel(obj)
            except (OSError, AttributeError):
                pass
        if h:
            self.k32.CloseHandle(h)


def _load(folder):
    global _dll
    with _dll_lock:
        if _dll is None:
            _dll = C.WinDLL(os.path.join(folder, "ldopengl64.dll"))
        return _dll


class FastShot:
    """Nguon khung nhanh cua 1 may. shot(ref) -> anh BGR 540x960 | None (nguoi goi dung ADB).
    ref: ham chup 1 khung bang ADB (de doi chieu)."""

    def __init__(self, console, vm, min_gap_s=0.2, pad_s=0.15, check_s=120.0, opener=None, clock=time.time,
                 sleep=time.sleep):
        self.console, self.vm = console, vm
        self.min_gap_s, self.pad_s, self.check_s = min_gap_s, pad_s, check_s
        self.opener = opener or self._open_native
        self.clock, self.sleep = clock, sleep
        self.nat, self.ok = None, False
        self.retry_at = self.checked_at = self.last_at = 0.0
        self.lock = threading.RLock()
        self.count = 0

    def _open_native(self):
        r = subprocess.run([self.console, "list2"], capture_output=True, timeout=15)
        row = row_of(r.stdout.decode("utf-8", "ignore"), self.vm)
        if not row:
            raise OSError("may chua chay")
        if row[1:] != (W, H):
            raise OSError("do phan giai %dx%d khac 540x960" % row[1:])
        return _Native(_load(os.path.dirname(self.console)), self.vm, row[0])

    def drop(self, why, hold=RETRY_S):
        if self.nat:
            self.nat.close()
        if why:
            log.info("Chup nhanh may #%s: %s - dung ADB, thu lai sau %d s", self.vm, why, hold)
        self.nat, self.ok, self.retry_at = None, False, self.clock() + hold

    def _grab(self):
        if not self.nat.alive():
            self.drop("may da tat / bat lai", 5)
            return None
        img = self.nat.grab()
        if img is None:
            self.drop("khong doc duoc khung")
        return img

    def _check(self, ref):
        """Doi chieu voi ADB (ref nem loi -> day len cho Device xu ly nhu truoc). -> khung dung duoc | None."""
        before = self._grab()
        if before is None:
            return None
        img = ref()
        if not self.nat:
            return img
        after = self._grab()
        if after is None:
            return img
        v = verdict(before, img, after)
        if v is False:
            self.drop("khac anh ADB", 600)
            return img
        if v or self.ok:              # man dang dong: phien da duoc xac nhan truoc do -> lan sau xet tiep
            if not self.ok:
                log.info("Chup nhanh may #%s: bat (anh khop ADB)", self.vm)
            self.ok, self.checked_at = True, self.clock() - (0 if v else self.check_s * 0.9)
        return img

    def shot(self, ref, after_action=False):
        with self.lock:
            now = self.clock()
            if self.nat is None:
                if now < self.retry_at:
                    return None
                try:
                    self.nat = self.opener()
                except (OSError, AttributeError, subprocess.SubprocessError) as e:
                    self.drop(str(e))
                    return None
            try:
                if not self.ok or now - self.checked_at >= self.check_s:
                    img = self._check(ref)
                else:
                    gap = max(self.min_gap_s - (now - self.last_at), self.pad_s if after_action else 0.0)
                    if gap > 0:
                        self.sleep(min(gap, 1.0))
                    img = self._grab()
            except OSError as e:          # gom ca loi truy cap bo nho cua dll (ctypes doi thanh OSError)
                self.drop(str(e))
                return None
            self.last_at = self.clock()
            self.count += img is not None
            return img


_all = {}
_all_lock = threading.Lock()


def get(console, vm, sc=None):
    """Nguon khung dung chung cua may `vm` (1 phien / may ca chuong trinh) | None khi tat trong cau hinh."""
    sc = sc or {}
    if not sc.get("fast", False) or not console or os.name != "nt" or not os.path.isfile(console):
        return None
    with _all_lock:
        if vm not in _all:
            _all[vm] = FastShot(console, vm)
        fs = _all[vm]
    fs.min_gap_s, fs.pad_s = float(sc.get("fast_min_gap_s", 0.2)), float(sc.get("fast_pad_s", 0.15))
    fs.check_s = float(sc.get("fast_check_s", 120))
    return fs


class LdStream:
    """Cung giao dien bot.stream.FrameStream (tran chay duong) nhung lay khung truc tiep: moi luc goi latest() chup 1 khung
    MOI, gioi han `fps` (bo lai duoc chinh o ~2-3 khung/s)."""

    def __init__(self, fast, fps=3.0, fallback=None):
        self.fast, self.step = fast, 1.0 / max(0.5, fps)
        self.fallback, self.inner = fallback, None       # fallback(): tao FrameStream (ADB) khi chup truc tiep hong
        self.frame, self.t, self.count, self.restarts = None, 0, 0, 0
        self.started_at = time.time()

    def fps(self):
        if self.inner:
            return self.inner.fps()
        dt = time.time() - self.started_at
        return self.count / dt if dt > 0.5 else 0.0

    def restart(self):
        """Dung hinh -> sang luong ADB toi het tran."""
        self.restarts += 1
        if self.inner:
            self.inner.restart()
        elif self.fallback:
            self.inner = self.fallback()

    def latest(self, newer_than=0, timeout=2.0):
        if self.inner:
            return self.inner.latest(newer_than, timeout)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.frame is not None and self.t > newer_than:
                break
            w = self.step - (time.time() - self.t)
            if w > 0:
                time.sleep(min(w, 0.05))
                continue
            with self.fast.lock:
                img = None
                if self.fast.nat and self.fast.ok:
                    try:
                        img = self.fast._grab()
                    except OSError as e:
                        self.fast.drop(str(e))
            if img is None:
                time.sleep(0.1)
                continue
            self.frame, self.t = img, time.time()
            self.count += 1
        return self.frame, self.t

    def close(self):
        if self.inner:
            self.inner.close()
