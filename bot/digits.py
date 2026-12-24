"""Doc so ngan mau trang tren o toi (so bong tuyet) bang anh mau chu so. Tesseract doc RONG so mot chu so ("5", anh
that #1 23/12) nen khong dung OCR cho o nay. Anh mau templates/digits/counter.png: 10 o 0..9, moi o W x H."""
import functools
import os

import cv2
import numpy as np

W, H = 12, 16
DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "digits")
# 24/12: moi kieu chu mot dai (counter = dai dau tien, snow = bong tuyet, dice = xuc xac). Chi co "counter" thi so 8
# (xuc xac) va 7 (bong tuyet) doc RONG -> bot bo do su kien. Diem cua mot chu so = dai khop nhat.
STRIPS = ("counter.png", "snow.png", "dice.png")


def glyphs(img, roi, thr=150):
    """Cac chu so trong o, trai -> phai, moi cai chuan hoa W x H (giu ti le: cao = H, can giua ngang)."""
    x, y, w, h = roi
    g = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
    mask = (g > thr).astype(np.uint8)
    # net chu dut theo chieu doc (so "5", "4") -> noi lai truoc khi tach, khong thi mat chu so
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 1), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(closed, 8)
    out = []
    for i in sorted(range(1, n), key=lambda i: st[i][0]):
        gx, gy, gw, gh, area = st[i]
        if not (8 <= gh <= 22 and gw <= 16 and area >= 8) or gx == 0 or gx + gw == w:
            continue
        box = (slice(gy, gy + gh), slice(gx, gx + gw))
        c = np.where((lab[box] == i) & (mask[box] > 0), g[box], 0).astype(np.uint8)
        nw = min(W, max(1, round(gw * H / gh)))
        cell = np.zeros((H, W), np.uint8)
        cell[:, (W - nw) // 2:(W - nw) // 2 + nw] = cv2.resize(c, (nw, H), interpolation=cv2.INTER_CUBIC)
        out.append(cell)
    return out


@functools.lru_cache(maxsize=1)
def _templates():
    out = [cv2.imread(os.path.join(DIR, n), cv2.IMREAD_GRAYSCALE) for n in STRIPS]
    return [s for s in out if s is not None]


def read(img, roi, thr=150, min_score=0.62):
    """So (int) | None: khong co chu so nao / co chu so khong giong mau nao / chua co anh mau."""
    strips = _templates()
    if not strips:
        return None
    s = ""
    for cell in glyphs(img, roi, thr):
        sc = [max(float(cv2.matchTemplate(cell, s[:, d * W:(d + 1) * W], cv2.TM_CCOEFF_NORMED)[0, 0]) for s in strips)
              for d in range(10)]
        if max(sc) < min_score:
            return None
        s += str(int(np.argmax(sc)))
    return int(s) if 0 < len(s) <= 4 else None
