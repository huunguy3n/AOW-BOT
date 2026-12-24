"""Cham/keo cap thap bang sendevent (giu ngon tay suot tran va truot ngang - kieu nguoi choi lai doi quan).

LDPlayer: thiet bi /dev/input/event2, truc KHONG xoay ma co ti le: X_touch = x * 960/540, Y_touch = y * 540/960
(do tu ban ghi thao tac that). 'input swipe' khong dung duoc: game chi di chuyen khi ngon tay giu lien tuc.
P13g-2: may chay do phan giai khac (Device.scale != 1) -> nhan them scale (gia dinh truc cham ti le theo do phan
giai - CHUA do tren may that).
"""
import subprocess
import threading
import time

DEV = "/dev/input/event2"
SX, SY = 960 / 540, 540 / 960


class Finger:
    """Moi thao tac = 1 lenh 'adb shell' rieng (shell giu san qua stdin bi adb tren Windows dem lai,
    chi chay khi dong -> giu/keo bien thanh 1 cu cham). Trang thai cham giu nguyen tren thiet bi giua cac lenh."""

    def __init__(self, adb, serial, dev=DEV, scale=1.0):
        self.dev, self.adb, self.serial = dev, adb, serial
        self.sx, self.sy = SX * scale, SY * scale
        self.down_ = False
        self.x = self.y = None
        self.tid = 300

    def _send(self, *events):
        cmd = "; ".join(f"sendevent {self.dev} {t} {c} {v}" for t, c, v in events)
        subprocess.run([self.adb, "-s", self.serial, "shell", cmd],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)

    PRESSURE = 1             # ABS_MT_PRESSURE (0-2 tren LDPlayer); 0 = lo lung (hover)
    SLOT = 0                 # luon chon khe 0: chuot LDPlayer / thao tac khac co the doi khe hien tai cua thiet bi
    NSLOTS = 10              # event2 co 16 khe (ABS_MT_SLOT 0-15); 10 du cho moi ngon ket

    def release_all(self):
        """#2 29/11 (chu du an: 'phai click vao man hinh moi di chuyen'): tran tinh bao keo ngon 270 -> 476, nhac tay
        dat lai 3 lan, doi quan van dung yen; click chuot that thi chay. Nghi: con 1 ngon KET o khe khac (game bam ngon
        dau tien) -> nhac MOI khe roi moi dat tay. Vo hai khi khong co ngon nao."""
        evs = []
        for k in range(self.NSLOTS):
            evs += [(3, 47, k), (3, 57, 4294967295)]
        self._send(*evs, (1, 330, 0), (1, 325, 0), (0, 0, 0), (3, 47, self.SLOT), (0, 0, 0))
        self.down_ = False

    def down(self, x, y):
        self.tid += 1
        self.x, self.y = x, y
        # #2 29/11 (dumpsys input giua tran: action=HOVER_MOVE, isHovering=true, pressure=0): event2 co ABS_MT_PRESSURE
        # 0-2, Android coi pressure 0 = LO LUNG, khong phai cham -> game bo qua ngon. Truoc day khong gui pressure ->
        # khe dung lai gia tri cu (chuot LDPlayer de lai > 0 thi chay, = 0 thi ket: "phai click moi di chuyen").
        self._send((3, 47, self.SLOT), (3, 57, self.tid), (3, 58, self.PRESSURE), (1, 330, 1), (1, 325, 1),
                   (3, 53, int(x * self.sx)), (3, 54, int(y * self.sy)), (0, 0, 0))
        self.down_ = True

    def regrip(self, x, y):
        """19/12: nhac moi ngon + dat lai bang 1 lenh adb, ghi thang su kien (printf, nhu Device.tap_script). Truoc day
        release_all + down = ~35 tien trinh sendevent = 1,2-1,8 s bot dung hinh giua tran. Ghi hong -> cach cu."""
        from bot.device import Device
        up = []
        for k in range(self.NSLOTS):
            up += [(3, 47, k), (3, 57, 4294967295)]
        up += [(1, 330, 0), (1, 325, 0), (0, 0, 0)]
        self.tid += 1
        dn = [(3, 47, self.SLOT), (3, 57, self.tid), (3, 58, self.PRESSURE), (1, 330, 1), (1, 325, 1),
              (3, 53, int(x * self.sx)), (3, 54, int(y * self.sy)), (0, 0, 0)]
        esc = lambda evs: "".join("\\%03o" % c for c in Device.event_bytes(evs))      # noqa: E731
        cmd = (f"printf '{esc(up)}' > {self.dev} && sleep 0.03 && printf '{esc(dn)}' > {self.dev} && echo OK")
        try:
            r = subprocess.run([self.adb, "-s", self.serial, "shell", cmd], capture_output=True, timeout=10)
            ok = b"OK" in (r.stdout or b"")
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            self.release_all()
            time.sleep(0.03)
            self.down(x, y)
        self.x, self.y, self.down_ = x, y, True

    def move(self, x, y=None, step=6):
        """Truot tu vi tri hien tai toi x (nhieu buoc nho nhu ngon tay that)."""
        if not self.down_:
            return
        y = self.y if y is None else y
        n = max(1, int(abs(x - self.x) / step))
        evs = [(3, 47, self.SLOT)]
        for i in range(1, n + 1):
            xi = self.x + (x - self.x) * i / n
            evs += [(3, 53, int(xi * self.sx)), (3, 54, int(y * self.sy)), (0, 0, 0)]
        self._send(*evs)
        self.x, self.y = x, y

    def drag_by(self, dx, step=15, dt=0.01, y=None):
        """Keo ngang dx px THEO THOI GIAN (moi buoc <= step px, cach nhau dt giay) trong 1 lenh adb.
        Do tren tran tan thu 2026-11-18: game BO QUA cu nhay lon trong 1 khung (gui +200 px 1 lan -> linh dung yen);
        keo cham 15 px/80 ms -> linh di theo voi he so ~0.4. Gui het cac buoc 6 px trong 1 lan (nhu move()) cung bi bo qua."""
        if not self.down_ or dx == 0:
            return
        keep_y = y is None or y == self.y     # Y giu nguyen tren thiet bi -> moi buoc 2 lenh thay vi 3
        y = self.y if y is None else y
        n = max(1, -int(-abs(dx) // step))     # lam tron LEN: moi buoc <= step (game bo qua cu nhay lon)
        parts = []
        for i in range(1, n + 1):
            xi = self.x + dx * i / n
            mid = "" if keep_y else f"sendevent {self.dev} 3 54 {int(y * self.sy)}; "
            parts.append(f"sendevent {self.dev} 3 53 {int(xi * self.sx)}; {mid}sendevent {self.dev} 0 0 0")
        cmd = f"sendevent {self.dev} 3 47 {self.SLOT}; " + f"; sleep {dt}; ".join(parts)
        subprocess.run([self.adb, "-s", self.serial, "shell", cmd],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        self.x, self.y = self.x + dx, y

    def drag_to(self, x, y, step=10, dt=0.02):
        """Keo 2 chieu toi (x, y) theo thoi gian (moi buoc <= step px, cach dt giay) - dung keo cong trinh vao o xay."""
        if not self.down_:
            return
        dist = max(abs(x - self.x), abs(y - self.y))
        n = max(1, int(dist / step))
        parts = []
        for i in range(1, n + 1):
            xi = self.x + (x - self.x) * i / n
            yi = self.y + (y - self.y) * i / n
            parts.append(f"sendevent {self.dev} 3 53 {int(xi * self.sx)}; sendevent {self.dev} 3 54 {int(yi * self.sy)}; "
                         f"sendevent {self.dev} 0 0 0")
        subprocess.run([self.adb, "-s", self.serial, "shell",
                        f"sendevent {self.dev} 3 47 {self.SLOT}; " + f"; sleep {dt}; ".join(parts)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        self.x, self.y = x, y

    def up(self):
        if self.down_:
            self._send((3, 47, self.SLOT), (3, 57, 4294967295), (1, 330, 0), (1, 325, 0), (0, 0, 0))
            self.down_ = False

    def close(self):
        try:
            self.up()
        except Exception:
            pass


class SyncDrag:
    """Keo NGAY trong luong goi (hanh vi cu truoc S0): set_target chay drag_by toi dich roi moi tra ve.
    Cung giao dien voi DragWorker -> vong lai khong phan biet (cong tac battle.async_drag)."""

    def __init__(self, finger, min_px=20):
        self.fg, self.min_px = finger, min_px
        self.moved = 0.0

    def set_target(self, x):
        if self.fg.down_ and abs(x - self.fg.x) >= self.min_px:
            dx = x - self.fg.x
            self.fg.drag_by(dx)
            self.moved += dx

    def snapshot(self):
        """-> (x ngon tay hien tai, do keo DA GUI tu lan goi truoc). Xoa bo dem."""
        m, self.moved = self.moved, 0.0
        return self.fg.x, m

    def busy(self):
        return False

    def down(self, x, y):
        self.fg.down(x, y)

    def up(self):
        self.fg.up()

    def regrip(self, x, y):
        self.fg.up()
        time.sleep(0.03)
        self.fg.down(x, y)

    def stop(self):
        pass


class DragWorker:
    """S0 (lo trinh ML tran chay duong, chu du an duyet 2026-11-28): KEO O LUONG RIENG.

    Do 21-28/11: moi lenh keo (drag_by, 1 lenh adb shell, ~17 buoc x 2 sendevent + sleep) chan vong lai 0,5-1 s ->
    trung vi 1-1,5 s/quyet dinh du luong anh co 3 khung/s. Gio: vong lai chi DAT DICH (x ngon tay), luong nay keo
    tung KHUC <= chunk px (van moi buoc <= step px, cach dt giay nhu cu - game bo qua cu nhay lon), giua 2 khuc doc
    lai dich moi nhat -> doi huong ngay khi khung moi bao vat can.

    Hai khoa: _io (moi lenh adb len ngon tay: keo / nhac / dat) va _st (dich, vi tri, do keo da gui). set_target chi
    lay _st -> khong bao gio cho mot khuc keo dang chay."""

    def __init__(self, finger, chunk=90, step=15, dt=0.01, min_px=20, start=True):
        self.fg, self.chunk, self.step, self.dt, self.min_px = finger, chunk, step, dt, min_px
        self._io = threading.Lock()
        self._st = threading.Condition()
        self.target = None
        self.x = finger.x
        self.moved = 0.0
        self.sent = 0           # so khuc da gui (do toc do)
        self.error = None
        self._busy = False
        self._stop = False
        self.thread = None
        if start:
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    # ---- goi tu vong lai
    def set_target(self, x):
        with self._st:
            self.target = float(x)
            self._st.notify()

    def snapshot(self):
        with self._st:
            m, self.moved = self.moved, 0.0
            return self.x, m

    def busy(self):
        with self._st:
            return self._busy or (self.target is not None and self.x is not None
                                  and abs(self.target - self.x) >= self.min_px)

    def down(self, x, y):
        with self._st:
            self.target = None
        with self._io:
            self.fg.down(x, y)
            with self._st:
                self.x = self.fg.x

    def up(self):
        with self._st:
            self.target = None
        with self._io:
            self.fg.up()

    def regrip(self, x, y):
        """Nhac tay roi dat lai tai x (het cho keo / keo khong hieu luc). Cho khuc keo dang chay xong (< ~0,3 s)."""
        with self._st:
            self.target = None
        with self._io:
            if hasattr(self.fg, "regrip"):
                self.fg.regrip(x, y)         # 1 lenh ghi thang su kien (~0,15 s)
            else:
                if hasattr(self.fg, "release_all"):
                    self.fg.release_all()    # nhac ca ngon ket o khe khac (khong chi ngon cua minh)
                else:
                    self.fg.up()
                time.sleep(0.03)
                self.fg.down(x, y)
            with self._st:
                self.x = self.fg.x

    def stop(self):
        with self._st:
            self._stop = True
            self.target = None
            self._st.notify_all()
        if self.thread:
            self.thread.join(timeout=2.0)

    # ---- luong keo
    def _next_dx(self):
        """Duoi khoa _st: do keo khuc ke tiep (0 = khong keo)."""
        if self.target is None or self.x is None or not self.fg.down_:
            return 0.0
        d = self.target - self.x
        if abs(d) < self.min_px:
            return 0.0
        return max(-self.chunk, min(self.chunk, d))

    def _loop(self):
        while True:
            with self._st:
                while not self._stop and not self._next_dx():
                    self._st.wait(0.2)
                if self._stop:
                    return
            with self._io:
                with self._st:                 # doc lai sau khi lay _io: regrip vua xong thi x / dich da doi
                    dx = self._next_dx()
                    if not dx:
                        continue
                    self._busy = True
                try:
                    self.fg.drag_by(dx, step=self.step, dt=self.dt)
                    ok = True
                except Exception as e:         # noqa: BLE001 - adb loi: dung keo, vong lai van chay (bao qua error)
                    self.error, ok = e, False
                with self._st:
                    self._busy = False
                    if ok:
                        self.x = self.fg.x
                        self.moved += dx
                        self.sent += 1
                    else:
                        self.target = None
