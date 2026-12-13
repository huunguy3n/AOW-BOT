"""09/12 (chu du an): popup kieu "Mo khoa kien truc moi / Radar..." co dong chu "Bam de dong giao dien" duoi tam bang
-> bam RA CHO KHAC la dong (khong can nut). Mau anh `common/tap_to_close` khop chu tren nen thay doi rat de truot,
nen them duong du phong: tim DAI TOI nam ngang man hinh (bang popup) bang do sang, roi OCR dong chu ngay duoi dai.
Gate re (< 1 ms) -> chi khi co dai toi moi ton 1 lan OCR (~0,3 s)."""
import cv2
import numpy as np

from aowbot.domain.blockers import normalize
from bot import ocr

Y_RANGE = (120, 820)
MIN_H, MAX_H = 90, 420
OCR_BELOW = 84


def panel_band(img):
    """(ham thuan) Dai toi ngang man hinh (bang popup) -> (y_tren, y_duoi) | None."""
    if img is None or img.shape[0] < Y_RANGE[1]:
        return None
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[:, 20:img.shape[1] - 20].mean(axis=1)
    g = np.convolve(g, np.ones(9) / 9, mode="same")
    y0, y1 = Y_RANGE
    seg = g[y0:y1]
    dark = seg < float(np.median(seg)) * 0.7
    best, start = None, None
    for i, d in enumerate([*list(dark), False]):
        if d and start is None:
            start = i
        elif not d and start is not None:
            if MIN_H <= i - start <= MAX_H and (best is None or i - start > best[1] - best[0]):
                best = (start, i)
            start = None
    return None if best is None else (best[0] + y0, best[1] + y0)


def is_close_text(s):
    n = normalize(s or "")
    return "dong giao" in n or "bam de dong" in n or ("giao dien" in n and "dong" in n)


def reward_point(img, vision):
    """Bang "Chuc mung nhan duoc" (khong co dong chu 'bam de dong', chu du an 09/12) -> diem trong ben duoi bang
    de bam dong (khong bam thanh menu duoi cung). Khong phai bang nay -> None."""
    if img is None or not vision.find(img, "common/msg_reward", th=0.75):
        return None
    band = panel_band(img)
    h = img.shape[0]
    y = band[1] + 70 if band else int(h * 0.62)
    return 270, min(y, h - 150)


def novice_join_point(img, vision):
    """Bang "Tan binh gia nhap" (+200 quan, chu du an 09/12: "bam xac nhan"): tieu de (anh mau
    common/novice_join_title) -> nut "Xac nhan" (common/novice_join_btn) | diem du phong duoi bang.
    Khong thay tieu de -> None.
    Chi bam khi THAY tieu de nen khong dung chung voi nut Xac nhan cua hop thoai thoat game."""
    if img is None or not vision.find(img, "common/novice_join_title", th=0.8):
        return None
    b = vision.find(img, "common/novice_join_btn", th=0.8)
    return (b[0], b[1]) if b else (274, 751)


def find(img):
    """Anh -> (x, y) diem bam de dong popup | None. OCR chi chay khi co dai toi."""
    band = panel_band(img)
    if band is None:
        return None
    ya, yb = band[1] + 4, min(img.shape[0], band[1] + OCR_BELOW)
    if yb - ya < 20:
        return None
    t = ocr.text(img, (60, ya, 420, yb - ya), scale=3, psm=6, vi=True, marks=False)
    return (270, (ya + yb) // 2) if is_close_text(t) else None
