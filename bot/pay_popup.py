"""Chu du an 27/12 (2 anh, "chi can ne 2 kieu man hinh nay"): bang NAP TIEN THAT.
  buy : bang goi tra phi (vd "Mo khoa qua giang sinh") - nut xanh giua bang ghi GIA TIEN "₫500000", CUNG MAU nut "Nhan".
  pay : "Chon phuong thuc thanh toan" (Google / OEG).
Dang hien -> KHONG cham diem nao tru nut X, dong ngay. Gan trong Ctx: moi lan cham (blocked_tap) + vai khung sau moi lan
cham (shot). find() la ham thuan; OCR chi chay khi thay nut X goc tren-phai bang.
"""
import logging
import re
import time

import numpy as np

from bot import buttons, ocr

log = logging.getLogger("aow")

X = "common/btn_close"
X_ROI = (455, 0, 75, 700)
X_TH = 0.8
TRIES = 4
PAY_RX = re.compile(r"ph\w{0,3}ng th\w{0,2}c|thanh toan")
PRICE_RX = re.compile(r"(?:₫|\bd|\bvnd|\$)\s?\d{1,3}(?:[.,]?\d{3}){1,2}(?!\d)|\$\s?\d+[.,]\d{2}|\d{2,3}[.,]?\d{3}\s?(?:₫|d\b|vnd)")


def is_price(text):
    """Chu tren nut la gia TIEN THAT ("₫500000", OCR ra "d500000"); so kim cuong "4800" khong tinh. Ham thuan."""
    return bool(PRICE_RX.search((text or "").lower()) or PRICE_RX.search(buttons._norm(text)))


def find(img, v):
    """-> ("buy" | "pay", (x, y) nut X) | None."""
    if not isinstance(img, np.ndarray) or img.ndim != 3:
        return None
    p = v.find(img, X, th=X_TH, roi=X_ROI)
    if not p:
        return None
    x, y = int(p[0]), int(p[1])
    if PAY_RX.search(buttons._norm(ocr.text(img, (70, max(0, y - 24), 390, 46), vi=True))):
        return "pay", (x, y)
    top = y + 60
    if img.shape[0] - top < 60:
        return None
    for b in buttons.find(img, (120, top, 300, img.shape[0] - top)):
        if abs(b.x - 270) <= 40 and b.w >= 100 and is_price(buttons.read_text(img, b)):
            return "buy", (x, y)
    return None


def dismiss(ctx, img):
    """Bang nap tien dang mo -> bam X toi khi het (bang thanh toan dong thi bang goi phia duoi co the con). -> kieu | None."""
    hit = find(img, ctx.v)
    if not hit:
        return None
    kind = hit[0]
    ctx._menu_watch = 0                 # chan de quy tu shot()
    for _ in range(TRIES):
        log.warning("BANG NAP TIEN (%s, buoc %s) -> chi bam X @%d,%d", hit[0], getattr(ctx, "step", None), *hit[1])
        ctx.dev.tap(*hit[1])
        time.sleep(1.0)
        hit = find(ctx.shot(), ctx.v)
        if not hit:
            return kind
    ctx.save_debug("pay_popup_stuck")
    return kind
