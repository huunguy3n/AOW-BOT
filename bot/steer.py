"""Lai doi quan trong tran kieu chay duong (Mo ruong lanh tho, Tieu diet quan noi loan...):
giu ngon tay tren doi quan suot tran, truot ngang de NHAT buff (bang xanh +N, vu khi phat sang xanh la,
cong +%) va NE nerf (bang do -N, cong -%) va NE vong do nem bom.

Nhan dien theo mau tren khung 540x960 (khong can anh mau):
  buff : khoi xanh duong (bang +N) hoac xanh la sang (vu khi) dac, nam phia truoc doi quan
  nerf : khoi do DAC hinh chu nhat (bang -N). Linh dich mau do co hinh khong deu -> do dac thap, bo qua
  nguy: vong do RONG (hinh elip lon, ruot rong) = vung nem bom
"""
import time, logging, threading, os, re
from typing import NamedTuple

import cv2, numpy as np

from bot import ldshot
from bot.stream import FrameStream
from bot.touch import Finger

log = logging.getLogger("aow")
AHEAD = (110, 600)        # dai y phia truoc doi quan can xet (nhin xa hon de kip doi lan truoc cong)
SQUAD_Y = 700             # cho dat ngon tay (tren doi quan)
SQUAD_BAND = (560, 820)   # dai y tim doi quan (dong phuc xanh)
X_MIN, X_MAX = 90, 450    # pham vi duoc di chuyen
LANES = np.arange(X_MIN, X_MAX + 1, 15)
# Chu du an cho thu #2 (2026-11-29, tools/drag_probe.py): TAM doi hinh chi di duoc ~213-356 (keo them van dung o bien);
# du lieu tran that p5-p95 = 200-304. Truoc day bot chon dich 90-450 -> 43 % dich ngoai vung di duoc -> quan ket o
# bien, bot keo mai ("Keo khong co hieu luc") roi nhac tay dat lai. Vat o xa hon van duoc tinh diem (doi hinh rong
# +-SQUAD_HALF), chi DICH cua tam doi hinh bi gioi han. battle.reach trong config de chinh.
REACH = (205, 360)


def lanes_for(reach=REACH, step=15):
    """(ham thuan) Cac lan tam doi hinh co the toi (gioi han reach)."""
    lo, hi = int(reach[0]), int(reach[1])
    return np.arange(lo, hi + 1, step) if hi > lo else LANES


GAIN = 0.4                # linh di = 0.4 x do keo ngon tay (do 2026-11-18: keo -165 -> -66, +305 -> +136)
MAX_SQUAD_STEP = 100      # px linh toi da moi nhip (chu du an 2026-11-27: tang toc ne trai phai; truoc 70)
DODGE_STEP = 150          # ... khi dang nam tren duong tia dan / vat can
RESYNC_N = 3              # N khung lien do lech xa uoc luong -> tin anh (truoc: uoc luong troi 200 px ca tran)
FINGER_MIN, FINGER_MAX = 40, 500


def squad_x(img):
    """Vi tri x THAT cua doi quan (dong phuc xanh, cac cham nho) - ngon tay va doi quan co the lech nhau
    (doi quan theo sau ngon tay co do tre, bi chan o mep). -> x hoac None (khong thay)."""
    y0, y1 = SQUAD_BAND
    hsv = cv2.cvtColor(img[y0:y1, 40:500], cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = ((H >= 100) & (H <= 125) & (S >= 90) & (V >= 70)).astype(np.uint8)
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    pts = [(cen[k][0] + 40, st[k][4]) for k in range(1, n) if 4 <= st[k][4] <= 400 and st[k][2] < 40]  # bo khoi lon = cong
    tot = sum(a for _, a in pts)
    if tot < 8:
        return None
    return int(sum(x * a for x, a in pts) / tot)


def _blobs(mask, min_area):
    n, _, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a >= min_area:
            out.append((x, y, w, h, a, a / float(w * h)))
    return out


def _barricade(p):
    """Hang rao gai sat: ong kim loai NGANG (co hang canh ngang dai >= 70% be rong), khong lan mau do
    (dam linh / mech dich xam co mau do + so sat thuong -> loai). Do tren 3401 khung logs/steer 2026-11-21."""
    hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    if (((H <= 10) | (H >= 165)) & (S >= 120) & (V >= 90)).mean() >= 0.03:
        return False
    if ((H >= 95) & (H <= 125) & (S >= 90) & (V >= 80)).mean() >= 0.05:   # mech / xe xanh
        return False
    gy = np.abs(cv2.Sobel(cv2.cvtColor(p, cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F, 0, 1, ksize=3))
    return float((gy > 60).mean(axis=1).max()) >= 0.7


def detect(img):
    """-> dict(buff=[(cx, cy, w)], nerf=[...], danger=[...], enemy=[...])"""
    y0, y1 = AHEAD
    roi = img[y0:y1]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    blue = (H >= 95) & (H <= 118) & (S >= 130) & (V >= 150)
    green = (H >= 45) & (H <= 85) & (S >= 120) & (V >= 170)
    red = ((H <= 7) | (H >= 172)) & (S >= 140) & (V >= 110)
    k = np.ones((5, 5), np.uint8)
    out = {"buff": [], "nerf": [], "danger": [], "enemy": [], "block": [], "target": []}
    for m in (blue, green):
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, k)
        for x, y, w, h, a, fill in _blobs(m, 900):
            if fill >= 0.45 and w >= 30 and h >= 25:
                # 2-3 cong xanh dat sat nhau bi dinh thanh 1 khoi -> tam roi vao KHE GIUA (di lot giua, mat ca 2).
                # Cong gan vuong (w/h ~1.1-1.3) -> khoi qua dai thi tach deu thanh tung cong.
                parts = max(1, int(round(w / (h * 1.2)))) if w > 1.7 * h else 1
                for j in range(parts):
                    out["buff"].append((x + int(w * (2 * j + 1) / (2 * parts)), y0 + y + h // 2, w // parts))
    # P9-10 (anh chu du an runner_ne_vat_can: "+5" linh tren MUI TEN XANH LA, mau nhat H 38-75 S 90-180): khoi mui ten
    # rong ~85x60, do dac thap (0.3-0.4, hinh mui ten) -> loc rieng, khong trung buff da co.
    ga = cv2.morphologyEx(((H >= 38) & (H <= 75) & (S >= 90) & (V >= 140)).astype(np.uint8), cv2.MORPH_CLOSE, k)
    for x, y, w, h, a, fill in _blobs(ga, 1500):
        cx, cy = x + w // 2, y0 + y + h // 2
        if (0.3 <= fill < 0.45 and 50 <= w <= 140 and 40 <= h <= 120
                and all(abs(cx - a2) >= 50 or abs(cy - b2) >= 50 for a2, b2, _ in out["buff"])):
            out["buff"].append((cx, cy, w))
    gm = cv2.morphologyEx(green.astype(np.uint8), cv2.MORPH_CLOSE, k)
    rm = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_CLOSE, k)
    for x, y, w, h, a, fill in _blobs(rm, 700):
        if w >= 140 and h >= 50 and fill < 0.25:        # vong tron rong lon -> vung nem bom
            out["danger"].append((x + w // 2, y0 + y + h // 2, w))
        elif fill >= 0.55 and 40 <= w <= 200 and 30 <= h <= 140 and 0.8 <= w / h <= 3.0:
            # bang do co anh sang xanh la ngay phia tren (icon linh) = THUNG CUU TRO (ban vo duoc +linh) -> buff
            above = gm[max(0, y - 70):y + 5, x:x + w]
            if above.size and above.mean() > 0.08:
                out["buff"].append((x + w // 2, y0 + y + h // 2, w))
            else:
                out["nerf"].append((x + w // 2, y0 + y + h // 2, w))  # bang do -N
    # cong nhat / trong mo (anh chu du an 2026-11-21: "-10%" do S~140, "+5" xanh S~85) -> loc rieng, bo trung

    def _new(lst, cx, cy):
        return not any(abs(cx - a) < 60 and abs(cy - b) < 50 for a, b, _ in lst)
    # P13d-2 (anh runner_khong_dieu_khien: 3 VONG TIM/hong phat sang tren duong + bang "+5%"): vong elip hong H 140-172,
    # ruot rong (do dac 0.2-0.65), rong 80-160 x cao 45-95 -> nhat nhu buff (bot truoc day khong nhan ra vong tim)
    pm = cv2.morphologyEx(((H >= 140) & (H <= 172) & (S >= 40) & (V >= 215)).astype(np.uint8), cv2.MORPH_CLOSE, k)
    for x, y, w, h, a_, fill in _blobs(pm, 1500):
        cx, cy = x + w // 2, y0 + y + h // 2
        if 80 <= w <= 160 and 45 <= h <= 95 and 1.3 <= w / h <= 2.0 and 0.2 <= fill <= 0.65 and _new(out["buff"], cx, cy):
            out["buff"].append((cx, cy, w))
    for key, m in (("nerf", ((H <= 10) | (H >= 160)) & (S >= 80) & (V >= 170)),
                   ("buff", (H >= 95) & (H <= 118) & (S >= 55) & (V >= 170))):
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))   # bo vet dan / duong manh
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        for x, y, w, h, a, fill in _blobs(m, 2500):
            cx, cy = x + w // 2, y0 + y + h // 2
            if fill >= 0.45 and 80 <= w <= 200 and 40 <= h <= 120 and 1.0 <= w / h <= 3.2 and _new(out[key], cx, cy):
                out[key].append((cx, cy, w))
    # Chu du an 2026-11-21: bang do CO SO = vat the can TAN CONG (ban vao so tang len, >0 thanh co loi) ->
    # con XA (cy < FAR_Y) thi vao lan de ban; toi GAN ma van do thi NE (giu trong nerf, choose() chi phat khi gan)
    out["target"] = [(cx, cy, w) for cx, cy, w in out["nerf"] if cy < FAR_Y]
    # HANG RAO GAI SAT (xam kim loai, nhieu canh, dai ngang) -> chuong ngai bat buoc NE (khong ban vo duoc)
    g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    ed = cv2.blur((cv2.Canny(g, 60, 160) > 0).astype(np.float32), (25, 25))
    mm = cv2.morphologyEx(((S < 45) & (ed > 0.12)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    for x, y, w, h, a, fill in _blobs(mm, 2500):
        if fill >= 0.5 and 40 <= h <= 100 and 70 <= w <= 240 and w / h >= 1.4 and y0 + y + h < SQUAD_BAND[0]:
            if _barricade(roi[y:y + h, x:x + w]):
                out["block"].append((x + w // 2, y0 + y + h // 2, w))
    # linh dich: khoi do NHO, hinh khong deu (khac bang do -N dac hinh chu nhat) -> muc tieu de ban
    nerf_boxes = [(cx - w // 2 - 10, cx + w // 2 + 10, cy) for cx, cy, w in out["nerf"]]
    for x, y, w, h, a, fill in _blobs(rm, 40):
        cx, cy = x + w // 2, y0 + y + h // 2
        if a > 1500 or (fill >= 0.55 and w >= 40):          # khoi lon / dac = bang, vong bom -> da xu ly o tren
            continue
        if any(x1 <= cx <= x2 and abs(cy - by) < 70 for x1, x2, by in nerf_boxes):
            continue
        out["enemy"].append((cx, cy, max(w, 20)))
    # vet do trong suot doc theo lan duong (xe lao toi) -> nguy hiem ca cot
    b, g, r = [roi[..., i].astype(int) for i in range(3)]
    tint = ((r - g > 25) & (r - b > 30) & (S >= 50) & (S < 170)).astype(np.uint8)
    col = tint.mean(axis=0)                       # ti le diem do theo tung cot
    hot = col > 0.3
    if hot.any():
        xs = np.where(hot)[0]
        groups = np.split(xs, np.where(np.diff(xs) > 6)[0] + 1)
        for gx in groups:
            if 40 <= len(gx) <= 200:
                out["danger"].append((int(gx.mean()), (y0 + y1) // 2, int(len(gx) + 30)))
    return out


FAR_Y = 330  # bang do co so o tren muc nay = con xa -> ban; duoi = gan -> ne
VY_S = 45    # px/giay: vat the lao xuong (do: 18 px/khung x 2.5 khung/giay, tran tan thu)
VX_S = 120   # px/giay: linh di ngang khi keo (MAX_SQUAD_STEP 70 px / nhip ~0.5 s, lay than trong)


STALL_S = 1.5            # P13d-2: khong co khung moi qua N giay -> luong anh dung hinh -> khoi dong lai
MAX_STREAM_RESTARTS = 4


class DragWatch:
    """P13d-2 (anh runner_khong_dieu_khien: bot keo ma doi quan dung yen): lenh keo vua gui (cmd_dx) ma sau do x doi quan
    khong doi theo huong do >= min_move px, `need` lan lien tiep -> keo khong co hieu luc (ngon tay mat / id cham cu) ->
    nguoi goi nhac tay roi dat lai. Ham thuan: x doi quan truyen vao, bo qua khi doi quan sat mep (bi chan that)."""

    def __init__(self, need=4, min_cmd=20, min_move=6, edge=(60, 480)):
        self.need, self.min_cmd, self.min_move, self.edge = need, min_cmd, min_move, edge
        self.prev_sx, self.prev_cmd, self.streak = None, 0.0, 0

    def update(self, sx, cmd_dx):
        """sx: x doi quan do duoc o khung nay (None neu khong thay); cmd_dx: do keo se gui sau khung nay (0 = khong keo).
        -> True khi can dat lai ngon tay."""
        stuck = False
        if sx is not None and self.prev_sx is not None and abs(self.prev_cmd) >= self.min_cmd:
            moved = (sx - self.prev_sx) * (1 if self.prev_cmd > 0 else -1)
            at_edge = (sx <= self.edge[0] and self.prev_cmd < 0) or (sx >= self.edge[1] and self.prev_cmd > 0)
            if moved >= self.min_move or at_edge:
                self.streak = 0
            else:
                self.streak += 1
                if self.streak >= self.need:
                    stuck, self.streak = True, 0
        if sx is not None:
            self.prev_sx = sx
            self.prev_cmd = cmd_dx
        elif cmd_dx:
            self.prev_cmd = cmd_dx
        return stuck


# ---------- tia dan cua boss cuoi (chu du an 2026-11-27: "do goc toi va du doan diem den de ne") ----------
# Vien sang xanh dam (H ~114, S ~200, V ~245) boc loi trang, thuon dai, bay XIEN tu boss xuong doi quan
# (do tren logs/steer/1795784752_032/034/041/043: dai 35-95 px, goc 27-85 do so voi phuong ngang).
BOLT_Y = (380, 940)        # dai y xet: duoi than boss toi qua doi quan
BOLT_LEN = (34, 150)       # chieu dai VIEN dan; dai hon chi nhan khi XIEN (tia quet cua boss robot)
BEAM_MIN_ANGLE = 18        # do lech phuong thang dung: laser cua doi quan gan thang (<= ~10 do)
BEAM_ABOVE = (30, 150)     # tia gan thang ma con loi trang noi tiep phia tren = mot khuc laser cua doi quan
LASER_SKEW = 35            # khuc laser bi lua / dan che co the do lech toi muc nay -> nhin them thang len tren
BOLT_SIDE = 55             # hai ben tia (vuong goc) khong duoc dac xanh (loc bang "+N")
BOLT_WIDTH_MAX = 62       # ca quang: loi trang ~25 px + 2 vien xanh ~10-15 px
BOLT_MIN_ASPECT = 1.6
BOLT_CORE_MIN = 0.15       # ti le diem loi trang trong than tia (loc dong phuc / khoi xanh)
BOLT_MIN_STEEP = 0.25      # |vy| toi thieu (don vi): tia gan nam ngang khong du doan diem den
BOLT_HOLD_S = 0.7          # nho diem den sau lan thay cuoi: khong quay lai ngay duong dan
SQUAD_HALF = 70            # nua be ngang vung doi quan can tranh quanh diem den
BOLT_FIRE_MAX = 0.05       # laser cua doi quan di kem vung lua cam (do: >= 0,08; quanh tia boss <= 0,03)


class Bolt(NamedTuple):
    cx: int
    cy: int
    hit: int               # x du doan tai hang doi quan (SQUAD_Y)
    angle: float           # do lech so voi phuong thang dung (do, + = bay sang phai)


def predict_hit(cx, cy, vx, vy, y=SQUAD_Y):
    """Tia tai (cx, cy) huong (vx, vy) -> x khi toi hang y. Huong lay chieu DI XUONG. Ham thuan."""
    if vy < 0:
        vx, vy = -vx, -vy
    return cx + vx / vy * (y - cy)


def find_bolts(img):
    """-> [Bolt] cac tia dan dang bay trong khung (ham thuan)."""
    y0, y1 = BOLT_Y
    hsv = cv2.cvtColor(img[y0:y1], cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    glow = ((H >= 108) & (H <= 122) & (S >= 170) & (V >= 215)).astype(np.uint8)
    if int(glow.sum()) < 80:
        return []
    near = cv2.dilate(glow, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))) > 0
    core = (S < 60) & (V >= 245) & near                       # loi trang sat vien xanh
    body = cv2.morphologyEx(glow | core.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(body)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < 250:
            continue
        part = lab[y:y + h, x:x + w] == i
        ys, xs = np.nonzero(part)
        mx, my = float(xs.mean()), float(ys.mean())
        vals, vecs = np.linalg.eigh(np.cov(np.vstack([xs - mx, ys - my])))
        vx, vy = float(vecs[0, 1]), float(vecs[1, 1])           # truc dai
        along = (xs - mx) * vx + (ys - my) * vy
        across = (ys - my) * vx - (xs - mx) * vy
        length, width = float(np.ptp(along)), float(np.ptp(across))
        if not (BOLT_LEN[0] <= length and width <= BOLT_WIDTH_MAX
                and length >= BOLT_MIN_ASPECT * max(width, 1.0) and abs(vy) >= BOLT_MIN_STEEP):
            continue
        if float(core[y:y + h, x:x + w][part].mean()) < BOLT_CORE_MIN:
            continue
        if vy < 0:
            vx, vy = -vx, -vy
        cx, cy = int(round(x + mx)), int(round(y0 + y + my))
        angle = float(np.degrees(np.arctan2(vx, vy)))
        if abs(angle) < BEAM_MIN_ANGLE and (length > BOLT_LEN[1]
                                            or _beam_above(img, cx, cy, vx, vy, length)):
            continue                                        # laser cua doi quan
        if abs(angle) < LASER_SKEW and _beam_above(img, cx, cy, 0.0, 1.0, length, (60, BEAM_ABOVE[1])):
            continue
        if _solid_sides(img, cx, cy, vx, vy):
            continue                                        # bang "+N" / hieu ung xanh dac
        if _fire_above(img, cx, cy) > BOLT_FIRE_MAX:
            continue                                        # khuc laser cua doi quan xuyen qua lua
        out.append(Bolt(cx, cy, int(round(predict_hit(cx, cy, vx, vy))), angle))
    return out


def _hsv_at(img, pts):
    """HSV tai cac diem (x, y) nam trong khung -> mang (n, 3)."""
    px = [img[int(y), int(x)] for x, y in pts if 0 <= x < img.shape[1] and 0 <= y < img.shape[0]]
    if not px:
        return np.zeros((0, 3), np.uint8)
    return cv2.cvtColor(np.array([px], np.uint8), cv2.COLOR_BGR2HSV)[0]


def _beam_above(img, cx, cy, vx, vy, length, span=BEAM_ABOVE):
    """Loi trang con noi tiep phia TREN dau tren cua khuc tia (di nguoc huong bay)?"""
    a, b = span
    pts = [(cx - vx * (length / 2 + d) + off, cy - vy * (length / 2 + d))
           for d in range(a, b, 6) for off in (-9, 0, 9)]
    p = _hsv_at(img, pts)
    if len(p) < 15:
        return False
    white = ((p[:, 1] < 60) & (p[:, 2] >= 245)).reshape(-1)
    return float(white.mean()) >= 0.25


def _solid_sides(img, cx, cy, vx, vy):
    """Hai ben tia (vuong goc, cach BOLT_SIDE px) van dac mau xanh -> khong phai tia dan."""
    pts = [(cx + side * vy * r + vx * d, cy - side * vx * r + vy * d)
           for side in (-1, 1) for r in (BOLT_SIDE - 15, BOLT_SIDE) for d in range(-20, 21, 5)]
    p = _hsv_at(img, pts)
    if not len(p):
        return False
    blue = (p[:, 0] >= 95) & (p[:, 0] <= 125) & (p[:, 1] >= 130) & (p[:, 2] >= 150)
    return float(blue.mean()) >= 0.3


def _fire_above(img, cx, cy):
    """Ti le diem lua cam trong vung phia tren tia."""
    r = img[max(0, cy - 220):cy + 20, max(0, cx - 60):cx + 60]
    h = cv2.cvtColor(r, cv2.COLOR_BGR2HSV)
    return float(((h[..., 0] >= 3) & (h[..., 0] <= 28) & (h[..., 1] >= 130) & (h[..., 2] >= 220)).mean())


def off_gates(bolts, buffs):
    """Bo "tia" nam tren bang buff xanh da nhan ra (chu so trang tren nen xanh). Ham thuan."""
    return [b for b in bolts
            if not any(abs(b.cx - cx) <= w / 2 + 15 and abs(b.cy - cy) <= 60 for cx, cy, w in buffs)]


BLOCK_SEEN_MIN = 2       # rao phai thay >= 2 khung moi duoc nho (1 khung nham khong ep ne 8 s)
BLOCK_TTL_S = 8.0        # nho toi da tu lan thay cuoi
BLOCK_END_Y = SQUAD_Y - 20   # rao du doan qua dau doi quan -> bo
BLOCK_V_MIN, BLOCK_V_MAX = 40.0, 220.0   # px/s (do 14/12: 43-60 px/s o xa)
BLOCK_PERSP = 1.4        # vat troi nhanh dan khi toi gan (phoi canh)
BLOCK_MATCH_DX = 70


class BoltTrack:
    """Nho diem den cua cac tia vua thay BOLT_HOLD_S giay. Tia da qua doi quan thi bo. Ham thuan (thoi gian truyen vao)."""

    def __init__(self, hold_s=BOLT_HOLD_S):
        self.hold_s, self.seen = hold_s, []

    def update(self, bolts, t):
        """-> [x diem den con nguy hiem]."""
        self.seen = [(tt, x) for tt, x in self.seen if t - tt <= self.hold_s]
        self.seen += [(t, b.hit) for b in bolts
                      if b.cy <= SQUAD_Y + 60 and X_MIN - SQUAD_HALF <= b.hit <= X_MAX + SQUAD_HALF]
        return [x for _, x in self.seen]


class BlockTrack:
    """14/12 (chu du an: "Tinh bao van con ui vao chuong ngai vat"): hang rao gai thay o XA (khung 44-48 tran #1
    1797253077) roi MAT DAU khi toi gan (linh dich / so sat thuong do / khoi / may bay che -> _barricade loai) ->
    choose() quen vat can, lai thang vao lan cua rao. -> nho rao da thay >= BLOCK_SEEN_MIN lan, du doan no troi
    xuong (toc do do duoc, phoi canh nhanh dan BLOCK_PERSP) toi khi qua doi quan (BLOCK_END_Y) / BLOCK_TTL_S.
    Ham thuan (thoi gian truyen vao)."""

    def __init__(self):
        self.tracks = []          # dict(cx, cy, w, t, v, n)

    def update(self, blocks, t):
        """blocks: [(cx, cy, w)] thay o khung nay -> danh sach + rao du doan (khong thay lai)."""
        seen = set()
        for cx, cy, w in blocks:
            best = None
            for k, tr in enumerate(self.tracks):
                if k in seen or abs(cx - tr["cx"]) > BLOCK_MATCH_DX:
                    continue
                py = self._pred(tr, t)
                if -60 <= cy - py <= 140 and (best is None or abs(cy - py) < abs(cy - self._pred(self.tracks[best], t))):
                    best = k
            if best is None:
                self.tracks.append({"cx": cx, "cy": cy, "w": w, "t": t, "v": BLOCK_V_MIN, "n": 1})
                seen.add(len(self.tracks) - 1)
                continue
            tr = self.tracks[best]
            dt = t - tr["t"]
            if dt > 0.05 and cy > tr["cy"]:
                tr["v"] = min(BLOCK_V_MAX, max(BLOCK_V_MIN, 0.5 * tr["v"] + 0.5 * (cy - tr["cy"]) / dt))
            tr.update(cx=cx, cy=cy, w=max(w, tr["w"]), t=t, n=tr["n"] + 1)
            seen.add(best)
        out, keep = list(blocks), []
        for k, tr in enumerate(self.tracks):
            if k in seen:
                keep.append(tr)
                continue
            py = self._pred(tr, t)
            if t - tr["t"] > BLOCK_TTL_S or py > BLOCK_END_Y:
                continue
            keep.append(tr)
            if tr["n"] >= BLOCK_SEEN_MIN:
                out.append((tr["cx"], int(py), tr["w"]))
        self.tracks = keep
        return out

    @staticmethod
    def _pred(tr, t):
        return tr["cy"] + tr["v"] * BLOCK_PERSP * max(0.0, t - tr["t"])


def threatened(hits, x):
    return any(abs(h - x) < SQUAD_HALF for h in hits)


def reachable(cx, cy, w, cur_x):
    """Buff con kip toi khong: khoang cach ngang <= quang duong doi quan di duoc truoc khi vat toi."""
    t = max(0.3, (SQUAD_Y - cy) / VY_S)
    return abs(cx - cur_x) <= VX_S * t + w / 2 + 15


# ---------- P7-8 (chu du an 2026-11-24, anh minigame_runner_gates_minus_plus): cong do "-X" ban du se lat "+Y" ----------
GATE_MIN_W = 60          # bang do co so (cong) - nho hon la linh dich / dan
GATE_SAFETY = 0.8        # chi lao vao cong khi du doan con du 20 % thoi gian (ban cham hon uoc luong -> van kip)
GATE_DEFAULT_RATE = 1.0  # P13-10 (chu du an t72u: bot chua dung buff do): cong -2 xa -> ban 1/giay toi khi duong roi lao vao
GATE_DEFAULT_MAX = 3    # ... ap dung cho cong -1..-3 (cong lon hon van phai do toc do that, nhu P7-8)
GATE_OCR_MAX = 2         # doc so toi da 2 cong / khung (moi lan OCR ~0.1-0.2 s)
GATE_RX = re.compile(r"([+-]?)\s*(\d{1,4})")


def parse_gate(txt):
    """Chu OCR tren bang cong -> so co dau ('-5' -> -5, '+3' -> 3). Bang do mac dinh am khi mat dau '-'."""
    m = GATE_RX.search(txt or "")
    if not m:
        return None
    v = int(m.group(2))
    return v if m.group(1) == "+" else -v


def gate_value(img, cx, cy, w):
    """Doc so tren bang cong do (giua bang, chu trang)."""
    from bot import ocr
    h = max(20, int(w * 0.45))
    x0, y0 = max(0, cx - w // 2 + 6), max(0, cy - h // 2)
    roi = (x0, y0, min(img.shape[1] - x0, w - 12), min(img.shape[0] - y0, h))
    if roi[2] < 10 or roi[3] < 10:
        return None
    return parse_gate(ocr.text(img, roi, "+-0123456789", bright=170))


class GateTrack:
    """Theo doi gia tri tung cong do theo lan (x // 60) qua cac khung -> toc do tang (do doi quan ban). Ham thuan:
    thoi gian truyen vao."""

    def __init__(self, keep_s=6.0):
        self.keep_s, self.hist = keep_s, {}

    def update(self, cx, value, t):
        k = int(cx) // 60
        h = [(tt, vv) for tt, vv in self.hist.get(k, []) if t - tt <= self.keep_s] + [(t, value)]
        self.hist[k] = h
        return self.rate(cx)

    def rate(self, cx):
        """Gia tri tang / giay (>0 = dang bi ban, tien ve 0). Chua du 2 lan doc -> None."""
        h = self.hist.get(int(cx) // 60, [])
        if len(h) < 2 or h[-1][0] - h[0][0] < 0.3:
            return None
        return (h[-1][1] - h[0][1]) / (h[-1][0] - h[0][0])


def flip_ok(value, rate, cy, vy=VY_S, safety=GATE_SAFETY):
    """Cong am `value` (vd -5) dang tang `rate`/giay, cach doi quan (SQUAD_Y - cy) px, roi xuong vy px/giay -> kip lat
    thanh "+" truoc khi cham doi quan? Duong / chua doc duoc toc do -> False (giu luat cu: xa thi ban, gan thi ne)."""
    if value is None:
        return False
    if rate is None and -GATE_DEFAULT_MAX <= value <= 0:     # chi cong NHO (rui ro thap) khi chua do duoc toc do
        rate = GATE_DEFAULT_RATE      # P13-10: chua do duoc toc do (cong vua hien) -> gia dinh toc do ban mac dinh
    if rate is None or rate <= 0:
        return value > 0
    t = max(0.0, (SQUAD_Y - cy) / vy)
    return value + rate * t * safety >= 1


def classify_gates(det, img, track, t, read=gate_value, max_ocr=GATE_OCR_MAX):
    """Cong do co so (nerf rong >= GATE_MIN_W): doc so, cap nhat toc do; du doan lat kip -> det['flip'] (lao vao ban,
    an "+"), khong thi giu trong nerf (gan thi ne). Sua det tai cho, tra det."""
    flip, keep, n = [], [], 0
    for o in sorted(det["nerf"], key=lambda o: -o[1]):        # cong gan doi quan truoc
        cx, cy, w = o
        if w < GATE_MIN_W or n >= max_ocr:
            keep.append(o)
            continue
        n += 1
        v = read(img, cx, cy, w)
        r = track.update(cx, v, t) if v is not None else track.rate(cx)
        (flip if flip_ok(v, r, cy) else keep).append(o)
    det["nerf"], det["flip"] = keep, flip
    det["target"] = [o for o in det.get("target", []) if o not in flip]
    return det


WEIGHTS = {"buff": 1.0, "attack": 1.0, "attack_with_buff": 0.25, "nerf": 1.6, "danger": 1.0, "block": 2.5,
           "bolt": 4.0, "move": 0.002}   # S3: bo trong so goc (truoc 2026-11-28); bandit chon bien the (bot/steerml.py)


def step_limit(urgent, dt, vx=None, dodge=None, squad=None):
    """S0 sua (live #0 29/11): buoc linh toi da moi quyet dinh THEO THOI GIAN giua 2 quyet dinh. Truoc S0 ~1,3 s/quyet
    dinh -> 100 px hop ly; sau S0 ~0,45 s ma van 100 px -> ngon tay chay truoc doi quan, cham mep, nhac tay dat lai 12
    lan / 30 s (truoc 4,4). Gio: ~ toc do linh (VX_S) x dt x 1,2 (ne gap x 2). Ham thuan."""
    vx, dodge, squad = vx or VX_S, dodge or DODGE_STEP, squad or MAX_SQUAD_STEP
    dt = max(0.1, min(2.0, dt))
    if urgent:
        return max(50.0, min(float(dodge), vx * dt * 2.0))
    return max(30.0, min(float(squad), vx * dt * 1.2))


LANE_KEEP = 0.5           # S0 sua: lan cu chi kem lan tot nhat <= muc nay -> giu lan cu. Phat lai 4 tran #0 29/11: lat
                          # lan >= 150 px 6,3 -> ~3,5 lan/30 s, dat lai tay 8,4 -> ~2,5. Dang ne gap (tia / con lan) -> khong giu


def choose(det, cur_x, w=None, prev=None, keep=LANE_KEEP, lanes=None):
    """Chon lan theo uu tien:
      1. co buff con KIP toi -> nhat buff
      2. khong co buff kip toi -> TAN CONG: vao lan co nhieu linh dich nhat (doi quan ban thang phia truoc)
      luon tranh di XUYEN bang do -N; vung nem bom chi tru nhe (tan cong uu tien hon ne).
    w: trong so (S3), thieu khoa -> WEIGHTS. prev: lan vua chon - giu neu diem chi kem toi da `keep`."""
    wt = WEIGHTS if not w else {**WEIGHTS, **w}
    LANES = lanes if lanes is not None else globals()["LANES"]   # noqa: N806 - ten cu, gioi han theo battle.reach

    def layer(objs, only_reachable=False):
        sc = np.zeros(len(LANES))
        for cx, cy, w in objs:
            if cy > SQUAD_Y - 30:                    # da di qua doi quan -> khong con lien quan
                continue
            if only_reachable and not reachable(cx, cy, w, cur_x):
                continue
            near = 0.4 + 0.6 * (cy - AHEAD[0]) / (AHEAD[1] - AHEAD[0])   # cang gan doi quan cang quan trong
            sigma = w / 2 + 35
            sc += near * np.exp(-((LANES - cx) ** 2) / (2 * sigma ** 2))
        return sc
    buff = layer(det["buff"] + det.get("flip", []), only_reachable=True)   # P7-8: cong se lat "+" = buff
    enemy = layer(det.get("enemy", []) + det.get("target", []))
    if enemy.max() > 0:
        enemy = enemy / enemy.max()                  # chuan hoa: dam dong dich nhat = 1.0
    attack_w = wt["attack_with_buff"] if buff.max() > 0.05 else wt["attack"]   # co buff kip -> buff truoc
    near_nerf = [o for o in det["nerf"] if o[1] >= FAR_Y]            # bang do xa = muc tieu ban, gan = ne
    bolt = np.zeros(len(LANES))
    for h in det.get("bolt", []):                                     # tia boss: ne diem den du doan, uu tien cao nhat
        bolt = np.maximum(bolt, np.clip((SQUAD_HALF + 30 - np.abs(LANES - h)) / 30.0, 0.0, 1.0))
    score = (wt["buff"] * buff + attack_w * enemy - wt["nerf"] * layer(near_nerf) - wt["danger"] * layer(det["danger"])
             - wt["block"] * layer(det.get("block", [])) - wt["bolt"] * bolt)        # hang rao gai: ne rat manh
    score -= wt["move"] * np.abs(LANES - cur_x)   # uu tien it di chuyen khi khong co gi
    if prev is not None:
        ip = int(np.argmin(np.abs(LANES - prev)))
        if score[ip] >= score.max() - keep:
            return int(LANES[ip]), float(score[ip])
    return int(LANES[int(np.argmax(score))]), float(score.max())


def in_battle(v, img):
    if v.find(img, "campaign/btn_fight") or v.find(img, "common/btn_to_world") or v.find(img, "common/btn_to_city"):
        return False
    return bool(v.find(img, "campaign/battle_hud", th=0.9))


ENTER_WAIT_S = 25        # P7-9: tran chien dich #1 tai lau hon 10 s (live #1 2026-11-24: "Khong xac nhan duoc dang trong tran")


def campaign_battle(v, img):
    """P7-9: nhan tran chien dich rong hon in_battle (live #1: tran thua 79,7M/83,1M ma bot KHONG lai - battle_hud cu
    khong khop -> khong dat ngon tay, khong ne, khong an buff). Them: bien the campaign/battle_hud_* (chu du an cat) +
    dau hieu tran chay duong tan thu (battle_top/flag). -> True | False | None (chac chan khong phai tran)."""
    if v.find(img, "campaign/btn_fight") or v.find(img, "common/btn_to_world") or v.find(img, "common/btn_to_city"):
        return False
    if v.find(img, "campaign/res_win") or v.find(img, "campaign/res_lose"):
        return None
    if v.find(img, "campaign/battle_hud", th=0.85):
        return True
    for n in v.list("campaign/battle_hud_"):
        if v.find(img, n, th=0.85):
            return True
    from bot.modules import tutorial
    return bool(tutorial.is_battle(v, img))


def template_buffs(v, img, names=None, th=0.8):
    """P7-9: buff cat bang anh mau (templates/steer/buff_*.png: linh "+N" xanh, dan "+%" xanh la...) trong dai phia
    truoc doi quan -> [(cx, cy, w)] bo sung cho nhan dien theo mau (hieu ung lua/khoi che mau)."""
    out = []
    y0, y1 = AHEAD
    for n in (names if names is not None else v.list("steer/buff_")):
        for x, y, _ in v.find_all(img, n, th=th, roi=(0, y0, img.shape[1], y1 - y0)):
            out.append((int(x), int(y), 60))
    return out


# P9-10 (chu du an 2026-11-24, runner_ne_vat_can.png: live #1 thua chien dich vi khong ne con lan gai): CON LAN GAI
# (truc kim loai + 5 dia rang cua, ~160x80) - lua / khoi che mat mau nen nhan bang ANH MAU, them vao det['block'] (ne manh
# nhat, -2.5). Mau cat lech trai con lan -> dx = tam con lan - tam mau.
#   steer/block_roller      : logs/steer/1795203553_024.jpg (540x960 cua bot) 17,415,150,492 - con lan sach
#   steer/block_roller_fire : anh chu du an (dien thoai 541x956 -> 540x960) 142,388,235,465 - nua trai, nua phai chay
# Khop >= 0.62 tren 8817 khung logs/steer: deu la con lan that (kiem bang mat 6 khung), nen p99 ~0.59.
BLOCK_TH = 0.62
ROLLER_W = 170
BLOCK_DX = {"steer/block_roller": 14, "steer/block_roller_fire": 28}


def template_blocks(v, img, names=None, th=BLOCK_TH):
    """Vat can theo anh mau (templates/steer/block_*.png) trong dai phia truoc doi quan -> [(cx, cy, w)]."""
    out = []
    y0, y1 = AHEAD
    for n in (names if names is not None else v.list("steer/block_")):
        for x, y, _ in v.find_all(img, n, th=th, roi=(0, y0, img.shape[1], y1 - y0), min_dist=60):
            out.append((int(x) + BLOCK_DX.get(n, 0), int(y), ROLLER_W))
    return out


def merge_blocks(det, extra, dist=80):
    """Them vat can tu anh mau, bo trung (gan nhau < dist px) voi vat can theo mau / mau khac."""
    for cx, cy, w in extra:
        if all(abs(cx - a) >= dist or abs(cy - b) >= dist for a, b, _ in det["block"]):
            det["block"].append((cx, cy, w))
    return det


def merge_buffs(det, extra, dist=50):
    """Them buff tu anh mau, bo trung voi buff theo mau (gan nhau < dist px)."""
    for cx, cy, w in extra:
        if all(abs(cx - a) >= dist or abs(cy - b) >= dist for a, b, _ in det["buff"]):
            det["buff"].append((cx, cy, w))
    return det


def save_enter_fail(img, root="logs/inv/steer_no_battle", keep=30):
    """Khong xac nhan duoc dang trong tran -> luu khung cuoi (toi da `keep` anh) de chu du an cat anh mau HUD tran."""
    try:
        if img is None:
            return None
        os.makedirs(root, exist_ok=True)
        if len(os.listdir(root)) >= keep:
            return None
        path = os.path.join(root, time.strftime("%Y%m%d-%H%M%S") + ".png")
        cv2.imwrite(path, img)
        return path
    except Exception:
        return None


RESULT_TPLS = ["campaign/btn_done", "campaign/btn_done_lose", "campaign/btn_retry", "campaign/btn_continue"]


# 2 may chay song song (2026-11-20): luc 1 may dang lai quan, luong may kia tam dung thao tac (ctx.shot/tap goi
# wait_battle) -> CPU host danh cho tran (khung hinh tran rot tu 1.6 xuong 1.0/s khi 2 may cung lam viec).
_battle_owner = None
active_serials = set()   # may dang lai quan bang sendevent -> bot/human.py bo qua su kien cham tren may nay
_battle_cv = threading.Condition()


def wait_battle(max_wait=150):
    """Luong KHAC dang lai quan -> cho toi khi tran xong (toi da max_wait giay)."""
    me = threading.get_ident()
    with _battle_cv:
        t0 = time.time()
        while _battle_owner not in (None, me) and time.time() - t0 < max_wait:
            _battle_cv.wait(1.0)


def result_of(vision, img):
    """Man ket qua tran -> 'win' | 'lose'. Man thang kieu moi (#1 2026-11-21: huy hieu kiem vang, "So ke dich tieu
    diet", nut "Dong" giua, co hang "Nhan" thuong) KHONG khop res_win -> truoc day bi ghi 'lose'.
    Thu tu: res_lose -> thua; res_win -> thang; con lai: nut "Dong" (btn_done) khop hon nut cua man thua -> thang."""
    if vision.find(img, "campaign/res_lose"):
        return "lose"
    if vision.find(img, "campaign/res_win") or vision.find(img, "campaign/btn_continue"):
        return "win"          # P13-10: man 'Thang loi' co nut 'Tiep tuc Chien dich'
    d = vision.best(img, "campaign/btn_done")
    dl = vision.best(img, "campaign/btn_done_lose")
    return "win" if d and d[2] >= 0.82 and (not dl or d[2] > dl[2]) else "lose"


def restart_x(fdx):
    """Cho dat lai ngon tay khi het cho keo: mep nguoc huong keo (keo phai -> dat ben trai). Ham thuan."""
    if abs(fdx) <= min(270 - FINGER_MIN, FINGER_MAX - 270):
        return 270
    return FINGER_MIN if fdx > 0 else FINGER_MAX


GAIN_W = 0.6              # W doi quan di = 0.6 x do keo ngon tay (do 60 tran 19/12, tuong quan 0,89)
W_MAX = 300.0


def squad_w(x, moved, cam, sx):
    """Vi tri that cua doi quan tren duong (W): cong don theo do keo, keo ve so do (camera + cho dung tren man).
    Ham thuan."""
    from bot.steerview import HOME_X
    x += moved * GAIN_W
    see = cam + (max(-70.0, min(70.0, sx - HOME_X)) if sx is not None else 0.0)
    x += 0.5 * (see - x)
    return max(-W_MAX, min(W_MAX, x))


class SquadEstimate:
    """x doi quan: cong don theo lenh keo, hieu chinh bang anh. Do anh gan -> tron; xa 1-2 khung = nhieu (cong / thung
    xanh) -> bo; xa RESYNC_N khung lien va cac lan do khop nhau -> uoc luong da troi, tin anh. Ham thuan."""

    def __init__(self, x):
        self.x, self.far = float(x), []

    def see(self, sx):
        if sx is None:
            return self.x
        if abs(sx - self.x) < 70:
            self.x, self.far = 0.6 * self.x + 0.4 * sx, []
            return self.x
        self.far = (self.far + [sx])[-RESYNC_N:]
        if len(self.far) == RESYNC_N and max(self.far) - min(self.far) <= 90:
            self.x, self.far = sum(self.far) / RESYNC_N, []
        return self.x


HUD_PAUSE_S = 0.15


class HudWatch:
    """Luong rieng: xem khung moi nhat co man ket qua / con trong tran khong (so anh mau toan man ~0,2-0,4 s/khung).
    result: 'win' | 'lose' | None; left: da roi tran (4 lan lien khong con dau hieu tran - banner CANH BAO che 1-2
    khung); off: (tran thuong) khung vua xem khong phai tran -> nhac tay."""

    def __init__(self, stream, vision, in_battle_fn, custom, start=True):
        self.stream, self.v, self.fn, self.custom = stream, vision, in_battle_fn, custom
        self.result, self.left, self.off, self.miss, self.seen = None, False, False, 0, 0
        self._stop = False
        if start:
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def check(self, img):
        if any(self.v.find(img, n) for n in RESULT_TPLS):
            self.result = result_of(self.v, img)
        elif self.custom:
            ib = self.fn(self.v, img)
            self.miss = 0 if ib else (99 if ib is None else self.miss + 1)      # None = chac chan da roi tran
            self.left = self.miss >= 4
        else:
            self.off = not self.fn(self.v, img) and not self.v.find(img, "campaign/battle_hud", th=0.7)

    def _loop(self):
        while not self._stop and self.result is None and not self.left:
            img, t = self.stream.latest(self.seen, timeout=0.5)
            if img is None or t <= self.seen:
                time.sleep(0.05)
                continue
            self.seen = t
            try:
                self.check(img)
            except Exception as e:                       # noqa: BLE001 - khong de luong xem chet lang le
                log.warning("Xem man tran: loi %s", e)
                time.sleep(0.5)
            time.sleep(HUD_PAUSE_S)                      # nhuong CPU cho vong lai (2 may chay song song)

    def stop(self):
        self._stop = True


def open_stream(adb, serial, opts):
    """20/12: luong khung chup truc tiep tu LDPlayer (bot.ldshot) khi may dang chup nhanh duoc; khong thi luong ADB."""
    fast = (opts or {}).get("fast")
    if fast is not None and fast.ok:
        return ldshot.LdStream(fast, opts.get("stream_fps") or 3.0, fallback=lambda: FrameStream(adb, serial))
    return FrameStream(adb, serial)


def battle_opts(bc, ml=None, fast=None, **meta):
    """S0/S1: tuy chon lai tu config `battle` + meta tran (may, buoc) -> dict cho run_battle.
    ml: config `steer_ml` (S2 bo loc, S3 bandit trong so)."""
    bc = bc or {}
    return {"ml": ml or {}, "async_drag": bool(bc.get("async_drag", True)), "drag_chunk_px": int(bc.get("drag_chunk_px", 90)),
            "rec_dir": bc.get("rec_dir"), "rec_keep": int(bc.get("rec_keep", 400)),
            "rec_quality": int(bc.get("rec_quality", 85)), "serialize": bool(bc.get("serialize", False)), "reach": tuple(bc.get("reach") or REACH), "meta": meta,
            "world_view": bool(bc.get("world_view", True)), "fast": fast, "stream_fps": float(bc.get("stream_fps", 3.0)),
            # 10/12 (chu du an: tay nguoi keo nhanh hon bot nhieu): tran so do 150 tran, muc tieu cach quan > gioi han buoc
            # o 21 % nhip thuong / 37 % nhip ne gap -> nang tran buoc (vx_s toc do linh px/s gia dinh, 2 tran buoc)
            "vx_s": float(bc.get("vx_s", VX_S)), "dodge_step": float(bc.get("dodge_step", DODGE_STEP)),
            "squad_step": float(bc.get("squad_step", MAX_SQUAD_STEP))}


def run_battle(adb, serial, vision, timeout=150, debug_dir=None, is_battle=None, enter_wait=10, scale=1.0, opts=None):
    global _battle_owner
    if (opts or {}).get("serialize", False):     # 09/12: mac dinh 2 may lai tran CUNG LUC (truoc: lan luot, may sau cho het tran may truoc)
        with _battle_cv:
            while _battle_owner not in (None, threading.get_ident()):
                _battle_cv.wait(1.0)        # may kia cung dang trong tran -> lan luot
            _battle_owner = threading.get_ident()
    try:
        if debug_dir:
            os.makedirs(debug_dir, exist_ok=True)
        active_serials.add(serial)
        return _run_battle(adb, serial, vision, timeout, debug_dir, is_battle, enter_wait, scale, opts or {})
    finally:
        active_serials.discard(serial)
        if (opts or {}).get("serialize", False):
            with _battle_cv:
                _battle_owner = None
                _battle_cv.notify_all()


def _draw_debug(img, det, x, cur, tx):
    """Khung debug co chu thich (logs/steer) - chi de nguoi xem, KHONG dung de hoc (S1 ghi khung tho rieng)."""
    dbg = img.copy()
    for k, col in (("buff", (255, 200, 0)), ("nerf", (0, 0, 255)), ("danger", (0, 0, 180))):
        for cx, cy, w in det[k]:
            cv2.circle(dbg, (cx, cy), max(12, w // 2), col, 3)
    cv2.line(dbg, (x, 640), (x, 760), (0, 255, 0), 4)          # xanh la: ngon tay
    cv2.line(dbg, (cur, 770), (cur, 830), (0, 255, 255), 4)    # vang: uoc luong vi tri doi quan
    for cx, cy, w in det.get("enemy", []):
        cv2.circle(dbg, (cx, cy), 6, (0, 140, 255), 2)        # cam: linh dich
    cv2.line(dbg, (tx, 640), (tx, 700), (255, 0, 255), 2)       # tim: dich
    for h in det["bolt"]:
        cv2.drawMarker(dbg, (h, SQUAD_Y), (0, 255, 0), cv2.MARKER_TILTED_CROSS, 24, 3)  # diem den tia
    return dbg


def _run_battle(adb, serial, vision, timeout=150, debug_dir=None, is_battle=None, enter_wait=10, scale=1.0, opts=None):
    """Da bam 'Chien dau'. Lai den khi hien man ket qua. -> 'win' | 'lose' | 'error'
    is_battle(vision, img) -> bool: bo nhan dien tran rieng (vd tran tan thu khong co battle_hud).
    opts (battle_opts): async_drag (S0: keo o luong rieng), rec_dir (S1: ghi khung tho + trace + meta)."""
    from bot import steerml, steerrec, steerview
    from bot.touch import DragWorker, SyncDrag
    opts = opts or {}
    in_battle_fn = is_battle or in_battle
    s = open_stream(adb, serial, opts)
    fg = Finger(adb, serial, scale=scale)
    use_async = opts.get("async_drag", True)
    reach = tuple(opts.get("reach") or REACH)
    lanes = lanes_for(reach)
    drag = None
    rec = None
    gates = GateTrack()
    bolts = BoltTrack()
    btrack = BlockTrack()
    # 19/12 (chu du an: "Chien dich chua bao gio biet ne chuong ngai vat"): lai theo LAN THAT tren duong (bot/steerview.py)
    view = opts.get("world_view", True)
    cam, rollers, xw, wprev = steerview.CamTrack(), steerview.RollerTrack(), 0.0, None
    watch = DragWatch(need=8 if opts.get("async_drag", True) else 4)   # S0: ~2,3 khung/s -> can nhieu khung hon
    pos = SquadEstimate(270.0)
    hud = None
    stalls, reissued = 0, 0
    t0, last, i = time.time(), 0, 0
    lat_all = []
    prog_last = None
    prev_tx = prev_t = None
    result = "error"
    mlc = {"steer_ml": opts.get("ml") or {}}
    arm, wts = steerml.choose_weights(mlc, opts.get("rec_dir"), (opts.get("meta") or {}).get("step"))
    ver = steerml.verifier(mlc)
    steerrec.clear_last()
    try:
        # cho vao tran that su (KHONG BAO GIO dat ngon tay khi chua chac dang trong tran)
        img = None
        abort = opts.get("abort") or (lambda: None)      # 28/12: phai nhuong may (them tai khoan) -> bo tran
        while time.time() - t0 < enter_wait:
            if abort():
                return "error"
            img, last = s.latest(last)
            if img is not None and in_battle_fn(vision, img):
                break
        else:
            log.warning("Khong xac nhan duoc dang trong tran sau %ss - khong lai (anh %s)", enter_wait, save_enter_fail(img))
            return "error"
        tbuffs = vision.list("steer/buff_")       # P7-9: buff theo anh mau (neu chu du an da cat)
        tblocks = vision.list("steer/block_")     # P9-10: con lan gai theo anh mau
        time.sleep(0.8)          # cho het hieu ung vao tran / dem nguoc: cham dat xuong luc nay game bo qua
        fg.release_all()         # #2 29/11: nhac moi ngon ket (khe khac) truoc - game bam ngon dau tien
        fg.down(270, SQUAD_Y)
        drag = DragWorker(fg, chunk=opts.get("drag_chunk_px", 90)) if use_async else SyncDrag(fg)
        est = pos.x              # uoc luong x cua doi quan (cong don theo do keo, hieu chinh bang anh)
        hud = HudWatch(s, vision, in_battle_fn, is_battle is not None)
        if opts.get("rec_dir"):
            rec = steerrec.BattleRec(opts["rec_dir"], dict(opts.get("meta") or {}, serial=serial, t0=t0,
                                                         async_drag=use_async, chunk=opts.get("drag_chunk_px"),
                                                         arm=arm, weights=wts,
                                                         verifier=sorted(ver.gated) if ver else None),
                                     keep=opts.get("rec_keep", 400), quality=opts.get("rec_quality", 85))
        tele = open(f"{debug_dir}/{int(t0)}_trace.csv", "w") if debug_dir else None
        if tele:
            tele.write("i,t,finger,squad_raw,squad_est,target,score,buff,buff_reach,nerf,enemy,danger,recenter,bolt\n")
        while time.time() - t0 < timeout:
            if abort():
                log.info("Bo tran dang lai: %s", abort())
                drag.up()
                result = "left"
                break
            img, t_new = s.latest(last)
            if t_new <= last:      # P13d-2: khong co khung moi trong timeout -> luong anh dung hinh
                stalls += 1
                if stalls >= 2 and time.time() - last > STALL_S:
                    if s.restarts >= MAX_STREAM_RESTARTS:
                        log.warning("Luong anh dung hinh %d lan - bo lai", s.restarts)
                        drag.up()
                        result = "error"
                        break
                    log.warning("Luong anh dung hinh %.1fs - khoi dong lai luong (lan %d)", time.time() - last,
                                s.restarts + 1)
                    s.restart()
                    stalls = 0
                if img is None:
                    continue
            else:
                stalls = 0
            last = t_new
            t_loop = time.time()
            # so anh mau man ket qua / HUD (~0,4 s) chay o luong rieng -> vong lai khong phai cho
            if hud.result:
                result = hud.result
                break
            if hud.left:
                drag.up()
                result = "left"
                break
            if hud.off:
                drag.up()  # roi khoi tran (man khac) -> nhac tay ngay
            det = detect(img)
            det["bolt"] = bolts.update(off_gates(find_bolts(img), det["buff"]), t_new)
            if tbuffs:
                merge_buffs(det, template_buffs(vision, img, tbuffs))
            if tblocks and not view:
                merge_blocks(det, template_blocks(vision, img, tblocks))
            if not view:
                det["block"] = btrack.update(det["block"], t_new)   # 14/12: rao mat dau khi toi gan -> van ne
            det["buff_loose"] = steerml.loose_buffs(img, det) if rec or ver else []   # S2b: ung vien nong (ghi / loc)
            vs = ver.apply(img, det) if ver else None         # S2: loai ung vien lop da du tin (con lai: chi cham diem)
            if det["nerf"]:
                classify_gates(det, img, gates, time.time() - t0)   # P7-8: cong do lat duoc -> lao vao
            sx = squad_x(img)
            # S0: cong vao uoc luong do keo DA GUI tu khung truoc (luong keo); truoc S0 cong ngay luc ra lenh
            fx, moved = drag.snapshot()
            est = max(reach[0] - 20.0, min(reach[1] + 20.0, est + moved * GAIN))
            pos.x = est
            est = pos.see(sx)
            cur = int(est)
            vinfo = None
            if view:
                dt_f = t_new - (prev_t or t_new - 0.45)
                cam.update(img, push=moved * GAIN_W, dt=dt_f)
                seen = steerview.find_rollers(img)
                seen += [(cx, cy, w, 0.5) for cx, cy, w in det["block"]
                         if all(abs(cx - o[0]) > 60 or abs(cy - o[1]) > 45 for o in seen)]
                rl = rollers.update(seen, cam.cam, t_new)
                xw = squad_w(xw, moved, cam.cam, sx)
                tw, sc = steerview.choose(det, xw, rl, cam.cam, {**WEIGHTS, **(wts or {})}, prev=wprev)
                wprev, gap = tw, tw - xw
                tx = int(max(0, min(540, cur + gap)))        # chi de ghi / ve
                urgent = threatened(det["bolt"], cur) or bool(steerview.hit_cost(np.array([xw]), xw, rl)[0] > 0)
                vinfo = {"cam": round(cam.cam), "err": round(cam.err or 0, 2), "x": round(xw), "lane": round(tw),
                         "roll": [[round(a), round(b)] for a, b in rl], "seen": [list(o) for o in seen]}
            else:
                urgent = threatened(det["bolt"] + [cx for cx, cy, _ in det["block"] if cy >= FAR_Y], cur)
                tx, sc = choose(det, cur, wts, prev=prev_tx if use_async and not urgent else None,
                                lanes=lanes)                 # S3: trong so bandit; lanes: vung tam doi hinh toi duoc
            prev_tx = tx
            # Linh di theo DO LECH keo tuong doi, he so GAIN (~0.4), chi khi keo cham theo thoi gian (drag_by).
            if use_async:
                limit = step_limit(urgent, t_new - (prev_t or t_new - 0.45), opts.get("vx_s"), opts.get("dodge_step"),
                                   opts.get("squad_step"))
                prev_t = t_new
            else:
                limit = DODGE_STEP if urgent else MAX_SQUAD_STEP
            d = max(-limit, min(limit, tx - est))
            gain = GAIN
            if view:     # keo du toi lan (W); luong keo tu chia khuc, khung sau dat lai dich theo vi tri do duoc
                cap = 400.0 if urgent else 200.0
                d, gain = max(-cap, min(cap, gap)), GAIN_W
            recenter = 0
            # view: so vi tri tren DUONG (camera chay theo nen x tren man dung yen la binh thuong); sat le duong thi bo qua
            wx = sx if not view else (cam.cam + sx if sx is not None and abs(xw) < 180 else None)
            if fg.down_ and watch.update(wx, moved if use_async else (d / gain if abs(d) >= 8 else 0.0)):
                log.warning("Keo khong co hieu luc (doi quan dung yen x=%s) - dat lai ngon tay (lan %d)", sx, reissued + 1)
                drag.regrip(270, SQUAD_Y)
                fx = fg.x
                reissued += 1
                recenter = 2
            if fg.down_ and fx is not None:
                if abs(d) >= 8:
                    fdx = d / gain
                    if not (FINGER_MIN <= fx + fdx <= FINGER_MAX):   # het cho keo -> nhac tay, dat lai (nhu touchpad)
                        drag.regrip(restart_x(fdx), SQUAD_Y)         # mep nguoc huong keo -> du cho cho ca cu keo
                        fx = fg.x
                        fdx = max(FINGER_MIN - fx, min(FINGER_MAX - fx, fdx))
                        recenter = 1
                    drag.set_target(fx + fdx)   # async: tra ve ngay, luong keo lam; dong bo: keo xong moi tra ve
                else:
                    drag.set_target(fx)         # da toi dich -> huy phan keo con treo
            x = int(fg.x) if fg.x is not None else 270
            now = time.time()
            lat_ms = int(1000 * (now - t_new))
            lat_all.append(lat_ms)
            prog = steerrec.progress(img) if rec else None
            prog_last = prog if prog is not None else prog_last
            if rec:
                rec.add(i, img, {"i": i, "t": round(t_new - t0, 3), "lat_ms": lat_ms,
                                 "loop_ms": int(1000 * (now - t_loop)), "finger": x, "sq_raw": sx, "sq_est": cur,
                                 "target": tx, "score": round(sc, 3), "fdx": round(d / gain, 1) if abs(d) >= 8 else 0,
                                 "view": vinfo,
                                 "moved": round(moved, 1), "urgent": bool(urgent), "recenter": recenter,
                                 "prog": prog, "det": steerrec.det_json(det), "ver": vs})
            if tele:
                tele.write(f"{i},{time.time() - t0:.2f},{x},{sx if sx is not None else ''},{cur},{tx},{sc:.2f},"
                           f"{len(det['buff'])},{sum(reachable(*b, cur) for b in det['buff'])},{len(det['nerf'])},"
                           f"{len(det.get('enemy', []))},{len(det['danger'])},{recenter},{len(det['bolt'])}\n")
            if debug_dir:
                cv2.imwrite(f"{debug_dir}/{int(t0)}_{i:03d}.jpg", _draw_debug(img, det, x, cur, tx),
                            [cv2.IMWRITE_JPEG_QUALITY, 70])
            i += 1
    finally:
        if hud:
            hud.stop()
        if drag:
            drag.stop()
        fg.close()
        s.close()
        if debug_dir and "tele" in locals() and tele:
            tele.close()
    dur = time.time() - t0
    lat_all.sort()
    p50 = lat_all[len(lat_all) // 2] if lat_all else None
    p90 = lat_all[int(0.9 * len(lat_all))] if lat_all else None
    if rec:
        rec.close(result=result, dur_s=round(dur, 1), decisions=i, stream_fps=round(s.fps(), 2),
                  restarts=s.restarts, regrips=reissued, lat_p50=p50, lat_p90=p90, prog_end=prog_last,
                  drag_chunks=getattr(drag, "sent", None), drag_error=str(getattr(drag, "error", None) or "") or None)
    log.info("Tran lai: %s sau %.0fs (%d khung, %.1f khung/s luong anh, %d lan khoi dong lai luong, %d lan dat lai tay)"
             " | %.2f quyet dinh/s, tre %s/%s ms (p50/p90), keo %s, bo trong so %s",
             result, dur, i, s.fps(), s.restarts, reissued, i / dur if dur > 0 else 0, p50, p90,
             "luong rieng" if use_async else "dong bo", arm)
    return result
