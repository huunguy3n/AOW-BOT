"""Q5 - BENH VIEN (chu du an 2026-11-21: "neu co thuong binh tien hanh chua tri tai benh vien").

Luong (anh chu du an gui): cong trinh "Benh Vien" tren thanh pho -> cham -> vong menu "Chi tiet / Tang cap / Hoi phuc"
-> "Hoi phuc" (xam khi khong co thuong binh) -> bang chua tri -> nut "Hoi phuc" (TAI NGUYEN). KHONG BAO GIO
"Hoi phuc ngay" / nut co gia kim cuong (ADR-0008) - bot/buttons.py chan chu "... ngay" va gia tien.

Tim benh vien: CHU THAP DO tren mai = khoi do 46x24 px, phu ~46 % khung (hinh chu thap nhin nghieng) - do tren 2 anh
chu du an + anh that #0; cham do / nut do khac co kich thuoc / do phu khac. Ve thanh pho tu the gioi (camera dat nha
chinh giua man); benh vien khong nam trong khung nhin -> bo qua (ghi log), khong keo ban do mo.

P5-3 (PM 2026-11-23): 21-22/11 heal chay 45 lan, ca 45 tra 0 (moi lan mo benh vien ra xem). Dau hieu co thuong binh
= BONG BONG chua tri (build/heal_bubble). Khong thay bong bong va lan ghe nay chua co tran (rebels / phong thu)
-> tra 0 ngay, KHONG cham benh vien (heal.open_without_bubble: false). Thieu anh mau bong bong -> cach cu.
(42 anh heal_no_target KHONG phai cua buoc nay: la su kien "chua thuong" trong notify.heal_event.)
"""
import logging
import re
import time
from dataclasses import replace

import cv2
import numpy as np

from bot import build, buttons, ocr, tplneed
from aowbot.domain import drain
from aowbot.domain.blockers import normalize

log = logging.getLogger("aow")
RING_HEAL = (80, -15)            # icon "Hoi phuc" so voi icon "Tang cap" tren vong menu (anh chu du an)
HEAL_TXT = r"\bh\w{0,2}i ph\w{0,2}c\b"
TITLE_H = 0.52                   # nut 2 dong: chu "Hoi phuc" o tren, dong ho / gia kim cuong o duoi


def heal_buttons(img):
    """Nut "Hoi phuc" (tai nguyen) -> [Button]. Nut co 2 dong (chu + dong ho) nen doc ca nut ra rong (chu du an
    27/11: bam nut nay; log: bong bong mo dung bang ma bot khong thay nut) -> doc rieng DONG TREN cua nut xanh ngoc.
    "Hoi phuc ngay" (xanh duong, kim cuong) khong bao gio lot."""
    out = []
    for b in buttons.find(img):
        if b.kind != buttons.CLAIM:
            continue
        roi = (b.x - b.w // 2 + 4, b.y - b.h // 2 + 2, b.w - 8, int(b.h * TITLE_H))
        for bright in (170, 200):
            t = buttons._norm(ocr.text(img, roi, scale=3, psm=7, bright=bright))
            if re.search(HEAL_TXT, t) and not buttons.is_danger(t):
                out.append(replace(b, text=t))
                break
    return out or buttons.with_text(img, HEAL_TXT)       # nut 1 dong kieu cu


BUBBLE_TPL = "build/heal_bubble"
BUBBLE_ROI = (0, 110, 540, 700)
BUBBLE_TH = 0.75                 # mau xoay: khung lac nghieng that 0,77-0,81 (truoc day 0,8 mau thang -> truot)
BUBBLE_ANGLES = (0, -8, 8, -16, 16, -24)   # lac nghieng (bong bong co le do that -25..0, bot/wrench.py)
BUBBLE_FRAMES = 3                # bong bong DUNG DUA qua lai (chu du an 03/12) -> chup them khung neu khung dau truot
_ROT = {}


def _rotated(t):
    """Mau bong bong nghieng theo BUBBLE_ANGLES (bo vien 4 px de goc nen sau khi xoay khong anh huong diem khop)."""
    key = id(t)
    if key not in _ROT:
        h, w = t.shape[:2]
        out = []
        for a in BUBBLE_ANGLES:
            m = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
            r = cv2.warpAffine(t, m, (w, h), borderMode=cv2.BORDER_REPLICATE)
            out.append(r[4:h - 4, 4:w - 4] if h > 16 and w > 16 else r)
        _ROT[key] = (t, out)
    return _ROT[key][1]


def bubble_score(v, img, roi=BUBBLE_ROI):
    """Ham thuan: diem khop cao nhat cua bong bong chua tri (moi bien the anh mau x moi goc nghieng) -> (x, y, diem)
    hoac None khi thieu anh mau. Bong bong lac qua lai nen 1 mau thang truot o khung nghieng."""
    x0, y0, w0, h0 = roi
    a = img[y0:y0 + h0, x0:x0 + w0]
    best = None
    for t in v._tpls(BUBBLE_TPL):
        for r in _rotated(t):
            rh, rw = r.shape[:2]
            if rh > a.shape[0] or rw > a.shape[1]:
                continue
            _, mx, _, loc = cv2.minMaxLoc(cv2.matchTemplate(a, r, cv2.TM_CCOEFF_NORMED))
            if best is None or mx > best[2]:
                best = (x0 + loc[0] + rw // 2, y0 + loc[1] + rh // 2, float(mx))
    return best


def find_bubble(v, img, th=BUBBLE_TH):
    if not isinstance(img, np.ndarray) or not hasattr(v, "_tpls"):
        return v.find(img, BUBBLE_TPL, th=th, roi=BUBBLE_ROI)       # Vision gia trong test cu
    b = bubble_score(v, img)
    return b if b and b[2] >= th else None


def find_bubble_live(ctx, img, frames=BUBBLE_FRAMES):
    """Thu toi da `frames` khung (khung dau = img), cach nhau ~0,3 s, vi bong bong dang dung dua."""
    for i in range(frames):
        if i:
            time.sleep(0.3)
            img = ctx.shot()
        b = find_bubble(ctx.v, img)
        if b:
            return b
    return None


def crosses(img, roi=(0, 110, 540, 700)):
    """Chu thap do benh vien -> [(x, y)] tam."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = (((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 120)).astype(np.uint8)
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 40 <= w <= 54 and 19 <= h <= 30 and 0.38 <= a / (w * h) <= 0.54:
            out.append((int(x0 + cen[i][0]), int(y0 + cen[i][1])))
    return out


def is_hospital_label(text):
    s = normalize(text)
    return "benh vi" in s or "vien" in s and "benh" in s


FIGHT_STEPS = ("rebels", "defense")   # trong lan ghe co tran -> co the co thuong binh


def fought(done):
    """Lan ghe nay co tran (phan quan xuat chinh / bi tan cong) -> co the co thuong binh."""
    return any(drain.worked((done or {}).get(s)) for s in FIGHT_STEPS)


def should_open(has_bubble_tpl, bubble, fought_now, open_without_bubble=False):
    """Ham thuan P5-3: co mo benh vien (theo chu thap do) khi KHONG cham duoc bong bong chua tri?
    Chi khi: chua co anh mau bong bong (khong biet) / vua co tran / cau hinh cho phep. Thay bong bong -> luong bong bong."""
    if bubble:
        return True
    return (not has_bubble_tpl) or fought_now or bool(open_without_bubble)


def run(ctx):
    if ctx.world_ready():
        ctx.ensure_world()
    ctx.ensure_city()
    img = ctx.settle()
    # BONG BONG chua tri tren benh vien (icon vang '+', chu du an 2026-11-22: khoanh do) = co thuong binh -> cham thang vao bong
    # bong; khong phu thuoc chu thap do (benh vien dang nang cap khong co chu thap do nhung bong bong van hien)
    bub = find_bubble_live(ctx, img)
    if bub:
        log.info("Benh vien: thay bong bong chua tri @%d,%d - cham", bub[0], bub[1])
        ctx.tap(bub[0], bub[1], wait=1.8)
        img = open_panel(ctx, ctx.settle())
        btns = heal_buttons(img) if img is not None else []
        if btns:
            return press_heal(ctx, btns[-1])
        log.info("Benh vien: cham bong bong khong mo bang chua tri - thu cach cu")
        build.inv_capture(ctx, "heal_bubble_no_panel")
        ctx.back_out()
        ctx.ensure_city()
        img = ctx.settle()
    hc = ctx.cfg.get("heal", {}) or {}
    has_tpl = tplneed.has(ctx.v, "build/heal_bubble", "bong bong chua tri tren benh vien")
    if not should_open(has_tpl, bool(bub), fought(getattr(ctx, "visit_done", None)), hc.get("open_without_bubble", False)):
        log.info("Benh vien: khong thay bong bong chua tri, lan ghe chua co tran -> khong mo benh vien")
        return 0
    cs = crosses(img)
    if not cs:
        log.info("Benh vien: khong thay trong khung nhin thanh pho - bo qua")
        return 0
    x, y = cs[0]
    ctx.tap(x, y + 20, wait=1.5)
    img = ctx.settle()
    up = ctx.v.find(img, "build/btn_upgrade_icon")
    if not up:
        log.info("Benh vien: cham khong mo vong menu")
        build.inv_capture(ctx, "heal_no_menu")
        ctx.back_out()
        return 0
    from bot.modules.upgrade import hq_label
    label = hq_label(img, up[0], up[1])
    if not is_hospital_label(label):
        log.info("Benh vien: cong trinh duoc chon khong phai benh vien (%r)", label[:40])
        ctx.back_out()
        return 0
    ctx.tap(up[0] + RING_HEAL[0], up[1] + RING_HEAL[1], wait=1.5)
    img = open_panel(ctx, ctx.settle())
    btns = heal_buttons(img) if img is not None else []                          # 'Hoi phuc ngay' / gia kim cuong khong lot
    if not btns:
        log.info("Benh vien: khong co thuong binh (hoac chua nhan ra bang chua tri)")
        build.inv_capture(ctx, "heal_panel")
        ctx.back_out()
        ctx.ensure_city()
        return 0
    return press_heal(ctx, btns[-1])


WOUNDED_ROI = (125, 76, 260, 38)   # dong "Quan bi thuong:N/M" dau bang chua tri (anh #1 14/12)
NOW_ROI = (195, 884, 150, 22)       # dong tren nut giua "Hoi phuc ngay" - chi co tren bang chua tri (KHONG bam)


def wounded(text):
    """Ham thuan: chu OCR dong "Quan bi thuong:12,345/327,350" -> 12345 | None (khong doc duoc)."""
    m = re.search(r"(\d[\d.,]*)\s*/\s*\d", text or "")
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else None


def heal_verdict(before, after, still_panel):
    """Ham thuan 14/12 (chu du an: "chua tri thuong binh khong hoat dong" - truoc day man doi = bao da chua):
    'ok' so quan bi thuong giam / bang da dong | 'none' van con tren bang, so khong doi | 'unknown' khong doc duoc."""
    if before is not None and after is not None:
        return "ok" if after < before else "none"
    return "unknown" if still_panel else "ok"


def is_panel_text(text):
    """Ham thuan: chu OCR dong dau bang chua tri ("Quan bi thuong:N/M") -> dang o bang chua tri."""
    t = (text or "").lower()
    return wounded(t) is not None and bool(re.search(r"th\w{1,4}ng", t))


def open_panel(ctx, img, steps=2):
    """14/12 (chu du an): cham bong bong chua tri co khi chi hien NUT "Hoi phuc" (chua phai bang) -> bam tiep nut do
    moi ra bang chua tri. Truoc day nut trung gian bi coi la nut chua (heal_buttons doc chu "Hoi phuc") -> bam,
    man doi, Back -> khong chua gi. -> anh bang chua tri | None."""
    for _ in range(steps + 1):
        if is_panel_text(ocr.text(img, WOUNDED_ROI)) or re.search(r"ngay", ocr.text(img, NOW_ROI).lower()):
            return img
        btns = heal_buttons(img)
        if not btns:
            return None
        b = btns[-1]
        log.info("Benh vien: nut '%s' @%d,%d chua phai bang chua tri - bam tiep", b.text, b.x, b.y)
        ctx.tap(b.x, b.y, wait=1.5, tpl="btn:hoi_phuc_open")
        img = ctx.settle()
    return None


def press_heal(ctx, b):
    """Bang chua ttri: bam nut "Hoi phuc" (tai nguyen); KHONG BAO GIO "Hoi phuc ngay" (buttons chan, ADR-0008).
    14/12: doc "Quan bi thuong" truoc / sau khi bam -> chi bao da chua khi so giam; luu anh sau cu bam
    (logs/inv/heal_after) de xem man game hien gi."""
    n0 = wounded(ocr.text(ctx.shot(), WOUNDED_ROI))
    if n0 == 0:
        log.info("Benh vien: bang chua tri - khong co quan bi thuong")
        ctx.back_out()
        ctx.ensure_city()
        return 0
    ctx.tap(b.x, b.y, wait=1.5, tpl="btn:hoi_phuc")
    build.inv_capture(ctx, "heal_after")
    if ctx.find("common/msg_insufficient"):
        log.info("Benh vien: thieu tai nguyen de chua")
        ctx.close_popups()
        ctx.back_out()
        return 0
    img = ctx.shot()
    still = bool(heal_buttons(img))
    n1 = wounded(ocr.text(img, WOUNDED_ROI)) if still else None
    v = heal_verdict(n0, n1, still)
    ctx.back_out()
    ctx.ensure_city()
    if v == "none":
        log.warning("Benh vien: bam '%s' KHONG an - quan bi thuong van %s (anh logs/inv/heal_after)", b.text, n1)
        return 0
    log.info("Benh vien: chua thuong binh (nut '%s', quan bi thuong %s -> %s)", b.text, n0, n1 if still else "bang da dong")
    return 1
