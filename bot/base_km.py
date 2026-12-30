"""Khoang cach tu can cu toi cho dang xem: vong tron "172km" (icon toa nha) o mep ban do the gioi - chu du an 30/12:
chon mo la game da hien khoang cach, khong can doc / luu toa do can cu. Gan can cu game chi ghi "Tro ve" (khong co so).
Tesseract doc sai so nay (311 -> 341, 170 -> 70) nen doc bang anh mau chu so templates/digits/km.png."""
import functools
import os
import statistics

import cv2
import numpy as np

CW, CH = 8, 10     # o mot chu so
POS = 3            # toi da 3 chu so (ban do 560 x 560 o)
ICON = "gather/base_km"
STRIP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates", "digits", "km.png")
MIN_SCORE = 0.75
SPEED_N = 3        # van toc = trung vi vai lan gui moi nhat (buff toc do hanh quan doi bat cu luc nao)


def cells(img, cx, cy):
    """(cx, cy) = tam anh mau icon -> cac o chu so cua "NNNkm", TU PHAI SANG | []. Chu so ngoai cung de len vien trang
    cua vong tron nen khong tach theo khoi duoc: tim chu 'm' roi cat o vi tri co dinh (moi chu cach nhau 7 px)."""
    x0, y0 = cx - 23, cy + 13
    if x0 < 0 or y0 < 0 or x0 + 46 > img.shape[1] or y0 + 14 > img.shape[0]:
        return []
    g = cv2.cvtColor(img[y0:y0 + 14, x0:x0 + 46], cv2.COLOR_BGR2GRAY)
    _, _, st, _ = cv2.connectedComponentsWithStats((g > 200).astype(np.uint8), 8)
    m = max((int(s[0]) for s in st[1:] if 8 <= s[2] <= 11 and 4 <= s[1] <= 6 and 4 <= s[3] <= 7 and 22 <= s[0] <= 34),
            default=None)
    if m is None:
        return []
    n = 3 if m >= 30 else 2 if m >= 26 else 1                 # chu can giua -> vi tri 'm' cho biet so chu so
    return [g[2:2 + CH, max(0, m - 15 - 7 * i):max(0, m - 15 - 7 * i) + CW] for i in range(n)]


@functools.lru_cache(maxsize=1)
def _strip():
    return cv2.imread(STRIP, cv2.IMREAD_GRAYSCALE)


def digits_of(found, strip):
    """Ham thuan: cac o (tu phai sang) + bang mau (POS hang x 10 cot, o den = chua co mau) -> so km | None."""
    if strip is None or not 0 < len(found) <= POS:
        return None
    tpl = {(p, d): strip[p * CH:(p + 1) * CH, d * CW:(d + 1) * CW] for p in range(POS) for d in range(10)}
    tpl = {k: v for k, v in tpl.items() if v.any()}
    s = ""
    for p, c in enumerate(found):
        cand = [(float(cv2.matchTemplate(c, v, cv2.TM_CCOEFF_NORMED)[0, 0]) - (0 if q == p else 0.03), d)
                for (q, d), v in tpl.items() if q == p or (p, d) not in tpl]   # thieu mau -> muon vi tri khac
        score, d = max(cand)
        if score < MIN_SCORE:
            return None
        s = str(d) + s
    return int(s) or None


def read(v, img):
    """v = Vision. -> so km tren vong tron | None (khong thay vong tron / "Tro ve" / doc khong chac)."""
    hit = v.find(img, ICON)
    return digits_of(cells(img, int(hit[0]), int(hit[1])), _strip()) if hit else None


def secs_per_km(dispatches):
    """Ham thuan: cac lan gui co ca 'km' va 'travel' (cu -> moi) -> giay moi km | None."""
    r = [d["travel"] / d["km"] for d in dispatches or [] if d.get("km") and d.get("travel") and not d.get("travel_est")]
    return statistics.median(r[-SPEED_N:]) if r else None


def travel_of(km, dispatches):
    """Thoi gian di uoc tu khoang cach khi khong doc duoc "di mat" | None."""
    s = secs_per_km(dispatches)
    return round(km * s) if km and s else None
