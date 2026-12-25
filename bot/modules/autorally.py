"""Tu dong gia nhap tap ket Phan quan Co giap (chu du an 24/12, 4 anh).

Lien minh -> Su vu -> man "Chien tranh lien minh" -> nut duoi "Tu dong gia nhap tap ket" -> hop thoai: "Doi hinh de
xuat", tick cac cap (mac dinh 1..25, khong 30 / quai dac biet), gat OFF -> ON. Game giu 8 gio -> nho gio het, toi gan
het moi mo lai.

25/12 (chu du an: "Tham gia tap ket lien minh va Tu dong gia nhap tap ket la 1"): MOT tuy chon duy nhat
`rebels.join_mech_rally` (web). Tat = khong bat, khong dung thuoc cho viec nay, va gat TAT cong tac bot da bat truoc do.

Tap ket ton the luc: the luc (man Tinh bao) duoi `auto_rally_refill_below` -> bang "Thuoc The Luc" dung thuoc DA CO toi
gan day (nut "X<n>" dung nhieu binh mot lan, khong thi "Dung" tung binh). KHONG BAO GIO "Mua" / kim cuong.

Cac o tick nam co dinh so voi nut gat (do tren anh that), nen chi can tim nut gat (do = OFF, xanh la = ON).
"""
import logging
import re
import time

import cv2
import numpy as np

from bot import buttons, intel_rules, ocr, tplneed

log = logging.getLogger("aow")

LEVELS = (1, 5, 10, 15, 20, 25)
# lech so voi tam nut gat (cx, cy) - do tren anh chu du an 24/12 (hop thoai giua man 540x960)
FORMATION = (-164, -325)                                   # o "Doi hinh de xuat"
LEVEL_BOXES = {1: (-164, -178), 5: (-18, -178), 10: (128, -178),
               15: (-164, -138), 20: (-18, -138), 25: (128, -138), 30: (-164, -98)}
CLOSE = (220, -553)                                        # nut X do goc phai hop thoai
TITLE_DY, TIMER_DY = -553, -470
TOGGLE_ROI = (180, 420, 180, 520)
WAR_TITLE_ROI = (80, 8, 400, 46)
AUTO_BTN_ROI = (100, 865, 340, 92)                         # nut 2 dong "Tu dong gia nhap tap ket"
SEE_MORE_ROI = (280, 420, 240, 56)                         # "Xem nhieu hon" o tab Su vu
WAR_HEADER = (270, 150)                                    # dai "Tin van chien tranh"
VALID_S = 8 * 3600                                         # game giu 8 gio
RENEW_MARGIN_S = 10 * 60
RETRY_S = 60 * 60


def rally_cfg(cfg):
    a = (cfg or {}).get("alliance", {})
    return {"on": bool((cfg or {}).get("rebels", {}).get("join_mech_rally", False)), "levels": tuple(a.get("auto_rally_levels") or LEVELS),
            "below": int(a.get("auto_rally_refill_below", 30)),
            "check_s": float(a.get("auto_rally_energy_check_min", 60)) * 60}


def due(mem, idx, cfg, now=None):
    """Can mo hop thoai? Tuy chon bat: het 8 gio / chua bat bao gio. Tuy chon tat: cong tac bot da bat con hieu luc.
    Lan truoc hong thi cho RETRY_S."""
    if mem is None:
        return False
    now = now or time.time()
    until = float(mem.fact(idx, "autorally_until") or 0)
    tried = float(mem.fact(idx, "autorally_try") or 0)
    want = now >= until - RENEW_MARGIN_S if rally_cfg(cfg)["on"] else until > now
    return want and now - tried >= RETRY_S


# ---------- ham thuan tren anh ----------
def find_toggle(img):
    """Nut gat duoi hop thoai -> (cx, cy, dang_bat) | None."""
    x0, y0, w, h = TOGGLE_ROI
    hsv = cv2.cvtColor(img[y0:y0 + h, x0:x0 + w], cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    masks = ((False, ((H <= 8) | (H >= 170)) & (S >= 150) & (V >= 70)),
             (True, (H >= 45) & (H <= 85) & (S >= 120) & (V >= 60)))
    best = None
    for on, raw in masks:
        m = cv2.morphologyEx(raw.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        n, _, st, _ = cv2.connectedComponentsWithStats(m)
        for x, y, bw, bh, area in st[1:n]:
            box = slice(y, y + bh), slice(x, x + bw)
            # cong tac that co NUM TRANG; nut xanh mo phia sau hop thoai cung co dung co nay (anh that #10 24/12)
            knob = float(((S[box] < 80) & (V[box] > 200)).mean())
            if 70 <= bw <= 110 and 32 <= bh <= 56 and area >= 0.35 * bw * bh and knob >= 0.12:
                cand = (int(x0 + x + bw // 2), int(y0 + y + bh // 2), on)
                if best is None or cand[1] > best[1]:
                    best = cand
    return best


def checked(img, x, y):
    """O vuong tai (x, y) co dau tick xanh?"""
    box = img[max(0, y - 16):y + 16, max(0, x - 16):x + 18]
    if box.size == 0:
        return False
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 35) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 110)
    return int(green.sum()) >= 60


def remaining(img, cy):
    """"Thoi gian con hieu luc: hh:mm:ss" (chu xanh) -> giay | None ("Chua mo" / khong doc duoc)."""
    y = cy + TIMER_DY - 22
    if y < 0:
        return None
    crop = img[y:y + 44, 100:440]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 45) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 130)
    mask = np.zeros_like(crop)
    mask[green] = 255
    cols = np.where(green.sum(0) > 0)[0]
    if not len(cols):
        return None
    x0, x1 = max(0, int(cols[0]) - 4), min(mask.shape[1], int(cols[-1]) + 5)
    return ocr.parse_clock(ocr.text(mask, (x0, 0, x1 - x0, mask.shape[0]), "0123456789:", pad=10))


def wanted_taps(img, toggle, levels=LEVELS):
    """Cac o can bam de dung cau hinh: "Doi hinh de xuat" phai tick; cap trong `levels` tick, cap khac bo tick."""
    cx, cy = toggle[0], toggle[1]
    taps = []
    fx, fy = cx + FORMATION[0], cy + FORMATION[1]
    if not checked(img, fx, fy):
        taps.append((fx, fy))
    for lv, (dx, dy) in sorted(LEVEL_BOXES.items()):
        x, y = cx + dx, cy + dy
        if checked(img, x, y) != (lv in levels):
            taps.append((x, y))
    return taps


def _norm_text(img, roi):
    return buttons._norm(ocr.text(img, roi, psm=6, vi=True) or "")


def on_war_screen(img):
    t = _norm_text(img, WAR_TITLE_ROI)
    return "tranh" in t and "lien" in t


def auto_button(img):
    """Nut xanh ngoc duoi man Chien tranh lien minh -> (x, y) | None."""
    b = [b for b in buttons.find(img, AUTO_BTN_ROI) if b.kind == buttons.CLAIM]
    return (b[0].x, b[0].y) if b else None


def bubble_count(img, use):
    """Bong "X18" ben trai nut "Dung" -> (x, y, n) | None."""
    x, y = int(use[0]) - 132, int(use[1]) - 12
    if x < 0:
        return None
    for bright in (None, 170):
        t = (ocr.text(img, (x, y, 66, 26), "xX0123456789", bright=bright, pad=8) or "").strip()
        m = re.fullmatch(r"[xX](\d{1,3})", t)
        if m:
            return (x + 33, int(use[1]), int(m.group(1)))
    return None


def dialog_energy(img, title):
    """"13/200" tren thanh trong bang Thuoc The Luc (duoi tieu de) -> (co, toi_da) | None."""
    x, y = int(title[0]) - 45, int(title[1]) + 62
    m = re.search(r"(\d+)/(\d+)", ocr.text(img, (x, y, 96, 30), "0123456789/", pad=8) or "")
    return (int(m.group(1)), int(m.group(2))) if m and int(m.group(2)) >= 50 else None


# ---------- thao tac ----------
def _use_button(ctx, img):
    uses = ctx.v.find_all(img, "intel/btn_use_potion")
    buys = ctx.v.find_all(img, "intel/btn_buy_potion") if ctx.v.has("intel/btn_buy_potion") else []
    row = ctx.v.find(img, "intel/potion_10") if ctx.v.has("intel/potion_10") else None
    return intel_rules.pick_use_button(uses, row, buys)


def fill_potions(ctx, rounds=25):
    """Bang "Thuoc The Luc" dang mo: dung thuoc 10 diem toi khi them 1 binh se vuot toi da. -> so binh da dung."""
    used, stall, last = 0, 0, None
    for _ in range(rounds):
        img = ctx.shot()
        title = ctx.v.find(img, "intel/potion_title")
        if not title:
            break
        e = dialog_energy(img, title)
        if e and e[0] + 10 > e[1]:
            break
        use = _use_button(ctx, img)
        if not use:
            break
        stall = stall + 1 if last is not None and e is not None and e[0] <= last else 0
        if stall >= 2:                    # bam 2 lan the luc khong tang (het thuoc) -> thoi
            break
        last = e[0] if e else last
        bulk = bubble_count(img, use)
        if bulk and (e is None or e[0] + 10 * bulk[2] <= e[1] + 10):
            ctx.tap(bulk[0], bulk[1], wait=1.5)
            used += bulk[2]
        else:
            ctx.tap(use[0], use[1], wait=1.5)
            used += 1
        ctx.dismiss_reward()
        if e is None and used >= 1 and not bulk:
            break                         # khong doc duoc the luc -> chi 1 binh, khong dot het thuoc
    return used


def check_energy(ctx, rc):
    """The luc duoi nguong -> mo bang thuoc o man Tinh bao va bom day. -> so binh da dung."""
    from bot.modules import notify  # noqa: PLC0415      # alliance -> autorally -> notify: import tai cho
    if not ctx.cfg.get("notify", {}).get("intel_use_potions", True):
        return 0
    m, idx, now = ctx.mem, ctx.dev.idx, time.time()
    if now - float(m.fact(idx, "autorally_energy_at") or 0) < rc["check_s"]:
        return 0
    if not (tplneed.has(ctx.v, "intel/btn_energy_plus", "nut + the luc man Tinh bao")
            and tplneed.has(ctx.v, "intel/potion_title", "bang Thuoc The Luc")):
        return 0
    ctx.ensure_city()
    if not notify.open_intel(ctx) or not ctx.wait_for("intel/title", timeout=4):
        log.info("Tap ket tu dong: khong mo duoc Tinh bao de xem the luc")
        ctx.ensure_city()
        return 0
    m.set_fact(idx, "autorally_energy_at", now)
    e = notify.energy(ctx)
    used = 0
    if e is not None and e < rc["below"]:
        if ctx.tap_tpl("intel/btn_energy_plus", wait=1.5) and ctx.wait_for("intel/potion_title", timeout=3):
            used = fill_potions(ctx)
            ctx.tap_first(ctx.POPUP_CLOSERS, wait=1.0)
        log.info("Tap ket tu dong: the luc %s < %d -> dung %d binh", e, rc["below"], used)
    ctx.ensure_city()
    return used


def open_war(ctx):
    """Lien minh -> Su vu -> man "Chien tranh lien minh". -> True khi da o man do."""
    from bot.modules import alliance  # noqa: PLC0415 - alliance import autorally
    if not alliance.open_alliance(ctx) or not ctx.tap_tpl("ally/tab_affairs", wait=1.5):
        return False
    img = ctx.shot()
    more = SEE_MORE_ROI
    p = (more[0] + more[2] // 2, more[1] + more[3] // 2)
    for point in ((p,) if "nhi" in _norm_text(img, more) else ()) + (WAR_HEADER,):
        ctx.tap(*point, wait=2.0)
        if on_war_screen(ctx.shot()):
            return True
    ctx.save_debug("autorally_no_war")
    return False


def configure(ctx, rc):
    """Hop thoai dang mo -> dat o tick + bat. -> so giay con hieu luc | None (khong bat duoc)."""
    img = ctx.shot()
    t = find_toggle(img)
    if not t or "gia nhap" not in _norm_text(img, (100, max(0, t[1] + TITLE_DY - 22), 340, 44)):
        ctx.save_debug("autorally_no_dialog")
        return None
    for x, y in wanted_taps(img, t, rc["levels"]):
        ctx.tap(x, y, wait=0.8)
    img = ctx.shot()
    t = find_toggle(img)
    if not t:
        return None
    if wanted_taps(img, t, rc["levels"]):
        ctx.save_debug("autorally_boxes")     # tick khong an -> khong bat voi cau hinh sai
        return None
    if not t[2]:
        ctx.tap(t[0], t[1], wait=2.0)
        img = ctx.shot()
        t = find_toggle(img)
        if not t or not t[2]:
            ctx.save_debug("autorally_off")
            return None
    left = remaining(img, t[1])
    ctx.save_debug("autorally_on")
    return left or VALID_S


def turn_off(ctx):
    """Hop thoai dang mo -> gat TAT. -> True khi thay cong tac dang tat."""
    img = ctx.shot()
    t = find_toggle(img)
    if not t or "gia nhap" not in _norm_text(img, (100, max(0, t[1] + TITLE_DY - 22), 340, 44)):
        ctx.save_debug("autorally_no_dialog")
        return False
    if t[2]:
        ctx.tap(t[0], t[1], wait=2.0)
        t = find_toggle(ctx.shot())
    ok = bool(t) and not t[2]
    ctx.save_debug("autorally_turned_off" if ok else "autorally_still_on")
    return ok


def run(ctx):
    rc = rally_cfg(ctx.cfg)
    m = getattr(ctx, "mem", None)
    if m is None:
        return 0
    n = check_energy(ctx, rc) if rc["on"] else 0
    idx, now = ctx.dev.idx, time.time()
    if not due(m, idx, ctx.cfg, now):
        return n
    m.set_fact(idx, "autorally_try", now)
    if open_war(ctx):
        btn = auto_button(ctx.shot())
        if btn:
            ctx.tap(*btn, wait=2.0)
            left = configure(ctx, rc) if rc["on"] else None
            if not rc["on"]:
                if turn_off(ctx):
                    m.set_fact(idx, "autorally_until", 0)
                    log.info("Tap ket tu dong: tuy chon dang tat -> da gat TAT trong game")
                    n += 1
                else:
                    log.warning("Tap ket tu dong: tuy chon dang tat nhung chua gat tat duoc - thu lai sau %d phut",
                                RETRY_S // 60)
            elif left:
                m.set_fact(idx, "autorally_until", now + left)
                log.info("Tap ket tu dong: dang bat, con %d phut", left // 60)
                n += 1
            t = find_toggle(ctx.shot())
            if t:
                ctx.tap(t[0] + CLOSE[0], t[1] + CLOSE[1], wait=1.0)
        else:
            log.info("Tap ket tu dong: khong thay nut 'Tu dong gia nhap tap ket'")
            ctx.save_debug("autorally_no_button")
    ctx.ensure_city()
    return n
