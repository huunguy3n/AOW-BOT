"""Phoi canh + camera cua tran chay duong (chu du an 19/12: "Chien dich chua bao gio biet ne chuong ngai vat").

Truoc day bot coi x TREN MAN la lan duong. Do tren 348 tran da ghi (19/12) thi sai 2 cho:
  1. Duong co PHOI CANH, diem tu (270, -300): vat o (u, y) xa lao xuong VA dat ra hai ben. Con lan o (173, 133) toi hang
     doi quan o x ~ 46 (khong dung vao doi quan), bot lai ne no; con lan o giua man moi la cai dam trung.
  2. CAMERA CHAY THEO doi quan: doi quan luon o x ~ 250 tren man du da sang het le duong; chi nen duong dich ngang
     (camera 0 -> +-300). Bot tuong keo tay khong an, keo mai / nhac tay dat lai.

He toa do "duong" (W): px ngang tai HANG DOI QUAN (y = ROW), goc = giua duong luc vao tran. Vat dung yen tren duong co
W khong doi suot tran. Moi ham deu thuan (thoi gian / anh truyen vao)."""
import warnings

import cv2
import numpy as np

VP_X, VP_Y = 270.0, -300.0   # diem tu (do bang quy dao 382 cap con lan / cong luc tay khong keo, sai so trung binh 2 px)
ROW = 700.0                  # hang doi quan
FALL = 1.63e-4               # dy/dt = FALL x (y - VP_Y)^2 (do: 33 px/s o y 145, 45 o 220, 56 o 305, 85 o 425)
HOME_X = 255.0               # tam doi hinh tren man khi camera da theo kip
CAM_MAX = 240                # camera dich toi da moi ben (do 60 tran: dung o ~210-230)


def scale(y):
    """Ti le phong o hang y so voi hang doi quan (1.0 tai ROW)."""
    return (y - VP_Y) / (ROW - VP_Y)


def land_x(u, y):
    """Vat o (u, y) se toi hang doi quan o x nao TREN MAN neu camera dung yen."""
    return VP_X + (u - VP_X) / max(0.2, scale(y))


def eta(y):
    """Bao nhieu giay nua vat o hang y toi hang doi quan (<= 0: da toi)."""
    return (1.0 / max(60.0, y - VP_Y) - 1.0 / (ROW - VP_Y)) / FALL


def y_after(y, dt):
    """Hang y cua vat sau dt giay."""
    r = 1.0 / max(60.0, y - VP_Y) - FALL * dt
    return VP_Y + 1.0 / r if r > 1e-4 else 5000.0


STEP = 10
_WS = np.arange(-700, 701, STEP, dtype=float)
_YS = np.arange(120, 950, 12, dtype=float)
_K = (_YS - VP_Y) / (ROW - VP_Y)
_MX = (VP_X + _WS[None, :] * _K[:, None]).astype(np.float32)
_MY = np.repeat(_YS[:, None], len(_WS), 1).astype(np.float32)
_VIS = (_MX >= 2) & (_MX <= 537)
_N = _VIS.sum(0)


def profile(img):
    """Mau nen duong theo tung lan W (trung vi theo chieu doc -> linh, so sat thuong, lua khong dang ke)."""
    lab = cv2.cvtColor(cv2.blur(img, (5, 5)), cv2.COLOR_BGR2LAB).astype(np.float32)
    r = cv2.remap(lab, _MX, _MY, cv2.INTER_LINEAR)
    r[~_VIS] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p = np.nanmedian(r, axis=0)
    p[_N < 12] = np.nan
    return p


class CamTrack:
    """Camera dang lech bao nhieu (W) so voi luc vao tran: so mau nen khung nay voi BAN DO nen gom tu cac khung truoc."""
    SPAN = 110           # W: ban do rong hon man (camera di toi dau ve them toi do)

    def __init__(self):
        self.n = len(_WS) + 2 * self.SPAN
        self.map = np.full((self.n, 3), np.nan, np.float32)
        self.cam = 0.0
        self.err = None
        self.frames = 0

    def _put(self, p, s, a):
        sl = slice(self.SPAN + s, self.SPAN + s + len(p))
        old, ok = self.map[sl], ~np.isnan(p[:, 0])
        new = np.isnan(old[:, 0]) & ok
        both = ok & ~new
        old[both] = (1 - a) * old[both] + a * p[both]
        old[new] = p[new]

    def update(self, img, push=0.0, dt=0.45):
        """push: W doi quan du kien da dich (do keo tay x gain) -> vung tim quanh cam cu. -> cam moi."""
        p = profile(img)
        self.frames += 1
        if self.frames == 1:
            self._put(p, 0, 1.0)
            return self.cam
        ok = ~np.isnan(p[:, 0])
        reach = 60 + 330 * min(1.5, max(0.1, dt))        # camera di toi da ~330 W/s
        best, errs = None, []
        for s in range(-CAM_MAX // STEP, CAM_MAX // STEP + 1):
            if abs(s * STEP - self.cam) > reach:
                continue
            m = self.map[self.SPAN + s:self.SPAN + s + len(p)]
            both = ok & ~np.isnan(m[:, 0])
            if both.sum() < 30:
                continue
            d = m[both] - p[both]
            d -= np.median(d, axis=0)                    # man chop sang / toi ca khung
            e = float(np.minimum(np.abs(d), 25).mean()) + 0.0015 * abs(s * STEP - self.cam - push)
            errs.append(e)
            if best is None or e < best[0]:
                best = (e, s)
        if best is None:
            return self.cam
        self.err = best[0]
        self.cam = float(best[1] * STEP)
        if best[0] < 6.0:                                # khung bi lua / may bay che kin -> khong ghi vao ban do
            self._put(p, best[1], 0.15)
        return self.cam


# CON LAN GAI: luon cung mot hinh, chi khac ti le theo hang y -> 1 anh mau (trung vi 12 con lan sach, 1 W = 0,5 px) so
# o ti le dung cua tung dai y. Cach cu (khoi xam, loai khi dinh mau do) MAT con lan co linh dung truoc / an lua.
ROLLER = "templates/steer/roller.png"
ROLLER_SC = 0.5
ROLLER_W = 215.0             # be ngang con lan (W)
ROLLER_TH = 0.45             # diem khop anh xam (con lan bi linh / lua che van >= 0,45) ...
ROLLER_GX = 0.42             # ... VA diem khop "rang" doc (Sobel x): loai thanh mau trum, dan, so sat thuong
ROLLER_SURE = 0.62           # diem xam tu muc nay: 1 lan thay la tin; thap hon phai thay 2 lan dung quy dao
_BANDS = [0.43 * 1.1 ** i for i in range(8)]   # y ~130 .. 540
_tpl = {}


def _roller_tpl(path=ROLLER):
    if path not in _tpl:
        t = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        _tpl[path] = t
        if t is None:
            import logging
            logging.getLogger("aow").warning("thieu anh mau %s - khong nhan duoc con lan gai theo phoi canh", path)
    return _tpl[path]


def _teeth(g):
    return cv2.Sobel(cv2.GaussianBlur(g, (3, 3), 0).astype(np.float32), cv2.CV_32F, 1, 0)


def find_rollers(img, th=ROLLER_TH, gx=ROLLER_GX):
    """-> [(cx, cy, w_tren_man, diem)] con lan gai thay trong khung. Ham thuan (tru lan doc anh mau dau tien)."""
    t = _roller_tpl()
    if t is None:
        return []
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    th_, tw = t.shape
    tt = _teeth(t)
    out = []
    for k in _BANDS:
        f = ROLLER_SC / k
        y = VP_Y + k * (ROW - VP_Y)
        hb = 0.5 * 0.1 * k * (ROW - VP_Y) + 6                  # nua dai y cua ti le nay
        y0, y1 = int(max(0, y - hb - th_ / f / 2)), int(min(img.shape[0], y + hb + th_ / f / 2))
        s = cv2.resize(g[y0:y1], None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
        if s.shape[0] < th_ or s.shape[1] < tw:
            continue
        r = cv2.matchTemplate(s, t, cv2.TM_CCOEFF_NORMED)
        while True:
            _, v, _, p = cv2.minMaxLoc(r)
            if v < th:
                break
            ya, xa = max(0, p[1] - 4), max(0, p[0] - 4)
            q = cv2.matchTemplate(_teeth(s[ya:p[1] + th_ + 4, xa:p[0] + tw + 4]), tt, cv2.TM_CCOEFF_NORMED)
            if float(q.max()) >= gx:
                out.append((int((p[0] + tw / 2) / f), int(y0 + (p[1] + th_ / 2) / f), int(ROLLER_W * k), round(float(v), 3)))
            r[max(0, p[1] - th_):p[1] + th_, max(0, p[0] - tw // 2):p[0] + tw // 2] = -1
    out.sort(key=lambda o: -o[3])
    keep = []
    for o in out:
        if all(abs(o[0] - q[0]) > 60 or abs(o[1] - q[1]) > 45 for q in keep):
            keep.append(o)
    return keep


SQUAD_W = 110.0              # nua be ngang doi hinh (W). Con lan nam o 3 lan -225 / 0 / +225 -> sang lan ben la vua thoat
CLEAR = ROLLER_W / 2 + SQUAD_W + 8
SPEED = 170.0                # W/s doi quan di ngang duoc khi keo tay (than trong)
REACT = 0.5                  # s tu khung hinh toi khi doi quan bat dau di
FRONT_Y, TAIL_Y = 560.0, 880.0   # con lan cham dau doi hinh / ra khoi duoi doi hinh


class RollerTrack:
    """Nho con lan theo LAN duong (W khong doi) va GIO TOI (phoi canh biet truoc toc do) -> bi linh / lua che luc toi
    gan van biet no o dau. Ham thuan (thoi gian truyen vao)."""

    def __init__(self):
        self.tracks = []     # [W, gio toi ROW, so lan thay, tin chac]

    def update(self, seen, cam, t):
        """seen: [(cx, cy, w, diem)] khung nay. -> [(W, y du doan)] cac con lan da tin, chua qua khoi doi hinh."""
        for cx, cy, _, sc in seen:
            w, ta = land_x(cx, cy) - VP_X + cam, t + eta(cy)
            tr = min((k for k in self.tracks if abs(k[0] - w) < 75 and abs(k[1] - ta) < 1.3),
                     key=lambda k: abs(k[0] - w), default=None)
            if tr is None:
                self.tracks.append([w, ta, 1, sc >= ROLLER_SURE])
            else:
                a = 1.0 / min(4, tr[2] + 1)
                tr[0] += a * (w - tr[0])
                tr[1] += max(a, 0.4) * (ta - tr[1])
                tr[2] += 1
        out, keep = [], []
        for tr in self.tracks:
            y = y_after(ROW, t - tr[1]) if t >= tr[1] else VP_Y + 1.0 / (1.0 / (ROW - VP_Y) + FALL * (tr[1] - t))
            if y > TAIL_Y:
                continue
            keep.append(tr)
            if tr[2] >= 2 or tr[3]:
                out.append((tr[0], y))
        self.tracks = keep
        return out


LANES = np.arange(-225, 226, 15, dtype=float)


def _at(x, lane, sec):
    """Doi quan o dau sau sec giay neu bat dau di tu x toi lane."""
    m = SPEED * max(0.0, sec - REACT)
    return x + np.clip(lane - x, -m, m)


def overlap(p, w):
    """0 = tranh hoan toan, 1 = dam chinh giua."""
    return np.clip((CLEAR - np.abs(p - w)) / CLEAR, 0.0, 1.0)


def hit_cost(lanes, x, rollers):
    """Muc bi can o tung lan, tinh theo VI TRI THAT luc con lan toi (dang chay ngang qua lan no cung la bi can)."""
    cost = np.zeros(len(lanes))
    for w, y in rollers:
        t0 = max(0.0, eta(y) - eta(FRONT_Y)) if y < FRONT_Y else 0.0
        t1 = max(0.0, eta(y) - eta(TAIL_Y))
        o = np.max([overlap(_at(x, lanes, t0 + f * (t1 - t0)), w) for f in (0.0, 0.5, 1.0)], axis=0)
        cost += np.where(o > 0.04, 0.5 + o, 0.0) * (1.0 if t0 < 4.5 else 0.6)
    return cost


def choose(det, x, rollers, cam, wts, prev=None, keep=0.35):
    """Chon lan (W) cho tam doi hinh. det: vat TREN MAN (steer.detect). Cung thu tu uu tien voi steer.choose, them:
    vat quy ve lan that, con lan = khong bao gio di vao khi con lan khac trong. -> (lan, diem)."""
    lanes = LANES
    near_y = 330

    def layer(objs, reach=False, half=0.0):
        sc = np.zeros(len(lanes))
        for cx, cy, w in objs:
            cx, cy, w = float(cx), float(cy), float(w)
            if cy > 670:
                continue
            c, ww = land_x(cx, cy) - VP_X + cam, w / scale(cy)
            e = eta(cy)
            if reach and abs(c - x) > SPEED * max(0.0, e - REACT) + ww / 2 + SQUAD_W * 0.6:
                continue
            near = 0.4 + 0.6 * min(1.0, max(0.0, (cy - 110) / 490))
            sg = min(ww, 320) / 2 + half
            sc += near * np.exp(-((lanes - c) ** 2) / (2 * sg ** 2))
        return sc

    buff = layer(det["buff"] + det.get("flip", []), reach=True, half=15)
    enemy = layer(det.get("enemy", []) + det.get("target", []), half=35)
    if enemy.max() > 0:
        enemy = enemy / enemy.max()
    score = wts["buff"] * buff + (wts["attack_with_buff"] if buff.max() > 0.05 else wts["attack"]) * enemy
    score -= wts["nerf"] * layer([o for o in det["nerf"] if o[1] >= near_y], half=35)
    score -= wts["danger"] * layer(det["danger"], half=35)
    for h in det.get("bolt", []):
        score -= wts["bolt"] * np.clip((100.0 - np.abs(lanes - (h - VP_X + cam))) / 30.0, 0.0, 1.0)
    score -= 2.0 * wts["block"] * hit_cost(lanes, x, rollers)
    score -= wts["move"] * np.abs(lanes - x)
    i = int(np.argmax(score))
    if prev is not None:
        ip = int(np.argmin(np.abs(lanes - prev)))
        if score[ip] >= score[i] - keep:
            i = ip
    return float(lanes[i]), float(score[i])
