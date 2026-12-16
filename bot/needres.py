"""Tai nguyen CAN cho lan nang cap dang thieu (chu du an 16/12).

Man "Tang cap" muc "Yeu cau": dong tai nguyen THIEU co so mau do + dau X do (anh logs/shots/*build_blocked.png).
Doc cac dong do -> {loai: so can}; ke hoach nha chinh nho so nay va chi mo lai man nang cap khi tai nguyen quan sat
(fact 'resources', thanh tren) da du moi loai. Loai nhan theo mau bieu tuong dong:
  kim loai = thoi bac (S thap), dau = ong do (H <= 10), luong thuc = gio cam (H 12-22, S <= 170), vang = thoi vang.
Do tren ~500 dong that (13-16/12): 3 cum tach ro (H~16 S~120 / H~108 S~20 / H~4 S~140). Khong chac -> bo dong do.
Ham thuan (test: tests/legacy/test_needres.py).
"""
import re

import cv2
import numpy as np

from aowbot.domain.hqplan import need_met
from bot import ocr

X_BAND = (325, 365)          # cot dau X do
Y_RANGE = (420, 900)         # vung muc "Yeu cau"
ICON_X = (24, 56)            # bieu tuong tai nguyen dau dong
NUM_ROI_X = (58, 150)        # so can (mau do) ngay sau bieu tuong: x, rong
RES_KEYS = ("metal", "food", "oil", "alloy", "gold")


def classify(h, s):
    """(H, S) trung vi bieu tuong (OpenCV HSV) -> loai | None."""
    if s < 60:
        return "metal"
    if h <= 10 or h >= 170:
        return "oil"
    if 12 <= h <= 22 and s <= 170:
        return "food"
    if 20 <= h <= 34 and s > 170:
        return "gold"
    return None


def red_rows(hsv):
    """Toa do y cac dong co dau X do (muc Yeu cau)."""
    y0, y1 = Y_RANGE
    band = hsv[y0:y1, X_BAND[0]:X_BAND[1]]
    hue = band[..., 0]
    red = ((hue <= 8) | (hue >= 170)) & (band[..., 1] > 120) & (band[..., 2] > 120)
    rows = np.where(red.sum(1) >= 3)[0] + y0
    if not len(rows):
        return []
    return [int(g.mean()) for g in np.split(rows, np.where(np.diff(rows) > 6)[0] + 1) if len(g) >= 10]


def parse_need(text):
    """'1,400,000' -> 1400000; doc hong -> None."""
    s = re.sub(r"[^\d]", "", text or "")
    return int(s) if 3 <= len(s) <= 12 else None


def need_rows(img, read=None):
    """Anh man Tang cap -> {loai: so can} cac dong THIEU (do). read(img, roi) -> chu (mac dinh bot.ocr.text).
    Dong khong nhan loai / khong doc duoc so -> bo qua (dict co the rong)."""
    if getattr(img, "shape", None) is None or img.shape[:2] != (960, 540):
        return {}
    if read is None:
        def read(im, roi):
            return ocr.text(im, roi, "0123456789,.")
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    out = {}
    for y in red_rows(hsv):
        ic = hsv[y - 12:y + 12, ICON_X[0]:ICON_X[1]]
        m = ic[..., 2] > 90
        if m.sum() < 20:
            continue
        kind = classify(int(np.median(ic[..., 0][m])), int(np.median(ic[..., 1][m])))
        n = parse_need(read(img, (NUM_ROI_X[0], y - 12, NUM_ROI_X[1], 24)))
        if kind and n:
            out[kind] = max(n, out.get(kind, 0))
    return out


def enough(need, have):
    """need, have {loai: so} -> True | False | None (aowbot.domain.hqplan.need_met)."""
    return need_met(need, have)
