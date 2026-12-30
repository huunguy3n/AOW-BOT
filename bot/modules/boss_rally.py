"""Tap ket BOSS lien minh (chu du an 31/12, anh "Robo sen do"): man BOSS -> "Di tieu diet" -> ban do, cham con BOSS ->
bang "BOSS lien minh" "Tap ket tan cong (n/3)" -> "Thoi gian tap ket" 3 phut -> "Cai dat Quan doan" -> Xuat chinh.
KHONG dung rebels.march_out: man BOSS ghi "Tieu hao the luc:0", luong phan quan coi do la muc tieu da bi diet.
BOSS khong lam chet linh (95 % hoi ngay / 5 % vao vien). Khong bao gio bam "+" mua them luot."""
import logging
import re
import time

import cv2
import numpy as np

from bot import buttons, mapwait, ocr, world_target
from bot.modules import rebels

log = logging.getLogger("aowbot")

GO_ROI = (100, 780, 340, 130)        # nut "Di tieu diet" duoi man BOSS (anh chu du an: tam 272,848)
POPUP_ROI = (100, 560, 340, 260)     # nut "Tap ket tan cong (3/3)" (bot #15 31/12: tam 270,752 - bang cao hon anh chu du an)
TIMER_ROI = (200, 105, 180, 40)      # dong ho xanh duoi ten BOSS tren man "BOSS lien minh"
END_FACT = "boss_end"                # {"end": moc het gio, "tried": lan thu gan nhat, "sent": da tap ket}
MIN_LEFT_S = 300                     # tap ket 3 phut + di duong: con it hon thi thoi
RETRY_S = 1200                       # trong gio cuoi chua gui duoc (het quan doan...) -> ghe thu lai
SPOTS = ((270, 452), (270, 485), (240, 452))   # BOSS o giua man sau khi ban do bay toi


def turns_left(text):
    """(ham thuan) "tap ket tan cong (2/3)" -> 2 | None khi khong doc duoc."""
    m = re.search(r"\(\s*(\d)\s*/\s*\d\s*\)", text or "")
    return int(m.group(1)) if m else None


def time_left(img):
    """Dong ho dem nguoc tren man BOSS -> giay | None. Chu xanh tren nen troi: tach theo mau (chi giu net cao <= 22 px)."""
    x, y, w, h = TIMER_ROI
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (40, 90, 130), (90, 255, 255))
    _, lab, st, _ = cv2.connectedComponentsWithStats(mask)
    keep = [i for i in range(1, len(st)) if st[i, 3] <= 22]      # bo vong dong ho / nen lon
    glyphs = np.where(np.isin(lab, keep), 0, 255).astype(np.uint8)
    glyphs = cv2.cvtColor(cv2.copyMakeBorder(glyphs, 6, 6, 6, 6, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
    return ocr.parse_clock(ocr.text(glyphs, (0, 0, w + 12, h + 12), whitelist="0123456789:", scale=4))


def window_s(cfg):
    return float(((cfg or {}).get("alliance") or {}).get("boss_within_h", 1) or 0) * 3600


def visit_at(mem, idx, cfg, now):
    """Moc can ghe de danh BOSS (gio cuoi cua dem nguoc) -> ts | None."""
    f, within = mem.fact(idx, END_FACT), window_s(cfg)
    if not within or not isinstance(f, dict) or f.get("sent"):
        return None
    end, start = float(f.get("end") or 0), float(f.get("end") or 0) - within
    tried = float(f.get("tried") or 0)
    at = tried + RETRY_S if tried >= start else start
    return at if at < end - MIN_LEFT_S and now < end - MIN_LEFT_S else None


def _popup(ctx, timeout=2.5):
    end = time.time() + timeout
    while True:
        btn = buttons.with_text(ctx.shot(), r"tap\s*ket\s*tan", POPUP_ROI)
        if btn or time.time() >= end:
            return btn[0] if btn else None
        time.sleep(0.4)


def _find_boss(ctx):
    img = mapwait.wait(ctx)
    arrow = world_target.find_green_chevron(img)
    spots = ([(arrow[0], arrow[1] + 60)] if arrow else []) + list(SPOTS)
    for x, y in spots:
        ctx.tap(x, y, wait=1.0)          # menu can cu / o dat hien ra thi map_menu tu dong bang Back
        btn = _popup(ctx)
        if btn:
            return btn
        if ctx.find("ally/boss_title"):    # bang BOSS da mo ma khong thay nut -> cham tiep se trung o thuong
            return None
    return None


def attack(ctx):
    """Dang o man "BOSS lien minh". -> 1 da tap ket | 0 (khong con nut / het luot / het quan doan / khong thay)."""
    img = ctx.shot()
    go = buttons.with_text(img, r"tieu\s*diet", GO_ROI)
    if not go:
        return 0
    mem, idx, now = getattr(ctx, "mem", None), ctx.dev.idx, time.time()
    within, fact = window_s(ctx.cfg), None
    if within:                               # chu du an 31/12: chi danh khi dem nguoc con toi da 1 gio
        left = time_left(img)
        if left is None:
            log.info("BOSS lien minh: khong doc duoc dong ho dem nguoc -> khong danh")
            ctx.save_debug("boss_no_timer")
            return 0
        fact = {"end": now + left}
        old = mem.fact(idx, END_FACT) if mem else None
        if isinstance(old, dict) and abs(float(old.get("end") or 0) - fact["end"]) < 600:    # cung 1 con BOSS
            fact = {**old, "end": fact["end"]}
        if left <= within:
            fact["tried"] = now
        if mem:
            mem.set_fact(idx, END_FACT, fact)
        if left > within:
            log.info("BOSS lien minh: con %d gio %02d phut -> danh khi con toi da %.0f phut",
                     left // 3600, left % 3600 // 60, within / 60)
            return 0
    if ctx.march_full():
        return 0
    ctx.tap(go[0].x, go[0].y, wait=2.0)
    btn = _find_boss(ctx)
    if not btn:
        log.info("BOSS lien minh: khong mo duoc bang 'Tap ket tan cong' tren ban do")
        ctx.save_debug("boss_no_popup")
        ctx.close_popups(1)
        return 0
    if turns_left(btn.text) == 0:
        log.info("BOSS lien minh: het luot khieu chien")
        ctx.close_popups(1)
        return 0
    ctx.tap(btn.x, btn.y, wait=1.8)
    if ctx.wait_for("rebels/rally_time_title", timeout=3):
        rebels.rally_ticks(ctx)
        ctx.tap_tpl("rebels/btn_rally_confirm", wait=2.0)
    if not ctx.wait_for("rebels/legion_title", timeout=4):
        ctx.save_debug("boss_no_legion")
        ctx.back_out(3)
        return 0
    rebels.recommend(ctx)
    if not ctx.tap_tpl("rebels/btn_march_out", wait=2.0):
        ctx.save_debug("boss_no_march")
        ctx.back_out(3)
        return 0
    if rebels.weak_dialog(ctx.shot()):        # farm yeu cung khong sao (boss khong chet linh) nhung giu luat: Huy
        ctx.tap(*rebels.WEAK_CANCEL, wait=1.0)
        ctx.back_out(3)
        return 0
    if ctx.find("rebels/legion_title") or ctx.find("common/btn_cancel_exit"):
        log.info("BOSS lien minh: Xuat chinh khong di")
        ctx.save_debug("boss_not_sent")
        ctx.tap_tpl("common/btn_cancel_exit", wait=1.0)
        ctx.back_out(3)
        return 0
    ctx.march_sent()
    if mem and fact:
        mem.set_fact(idx, END_FACT, {**fact, "sent": True})
    log.info("BOSS lien minh: tap ket 3 phut, da Xuat chinh")
    return 1
