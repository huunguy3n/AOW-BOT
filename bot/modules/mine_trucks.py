"""P9-6 (chu du an 2026-11-24, anh live2-feedback/xe_mo_*.png, mo_khoang_xe_cua_toi_4_4.png): Mo khoang san >
"Xe khai thac cua toi" - dua xe CUA MINH di khai thac toi het luot "So lan khai thac con lai X/4".

Luong (moi xe trong, dau "+" xanh):
  1. cham "+" -> popup xe (do hiem N/R/SR/SSR, nut lam moi vong vang, banh rang, bat tay, "Xuat phat").
  2. lam moi (vong vang) CHI khi chu duoi nut la "Mien phi" hoac con luot (a/b voi a < b); "1/0" = het luot -> thoi.
  3. xe SR/SSR CO tinh the -> nut bat tay (Ho tro) -> tab "Doi quan ho tro lien minh" -> luot danh sach, chon nguoi luc
     chien > `min_support_power` (theo tai khoan; tai khoan chinh 500M) -> "Moi xuat phat".
     Thue 1 lan / ngay. Chu du an 01/01 (moi tai khoan): KHONG co doi nao du luc chien -> khong cho, tu di (xe thuong).
     Co doi du luc chien ma dang ban (nut XAM) -> PHAI cho: de xe lai, giu 1 luot khai thac cho no, nho thoi gian con
     lai cua doi do va hen quay lai dung luc (khong doc duoc -> `busy_retry_min`).
  4. xe thuong -> banh rang -> "Doi hinh de xuat" -> "Luu" -> "Xuat phat".
  5. hop "Chu y" (xe gia tri thap) -> CHI "Xac nhan"; KHONG BAO GIO tick "Hom nay khong hien thi lai".
  6. thanh cong = so luot X/4 giam (xe chay tren duong co dong ho).

CHUA CO anh ADB 540x960 cua popup xe / bang Ho tro: toa do lay tu anh chu du an (gan du man hinh, lech vai px) va moi nut
bam deu tim theo CHU (bot/buttons.py: mau + chu, loc nut tra phi). Khong thay chu -> khong bam.
"""
import logging
import re
import time

import cv2
import numpy as np

from bot import buttons, ocr

log = logging.getLogger("aow")

TAB_MINE = (175, 88)                  # tab "Xe khai thac cua toi" (live2 s110403)
LEFT_ROI = (100, 862, 340, 30)        # "So lan khai thac con lai:4/4"
PLUS_ROI = (60, 400, 420, 170)        # vung 2 xe trong co dau "+" xanh (s110403: 153,478 va 389,478)
REFRESH = (462, 368)                  # nut lam moi vong vang (anh xe_mo_1)
REFRESH_LABEL_ROI = (400, 395, 120, 26)   # chu duoi nut lam moi: "Mien phi" | "1/0"
RARITY_ROI = (55, 360, 70, 65)        # chu N / R / SR / SSR goc trai popup
CARGO_ROI = (150, 450, 260, 80)       # hang vat pham van chuyen (tinh the xanh)
GEAR = (467, 587)                     # banh rang "Doi ho ve" (cai dat quan doan)
HANDSHAKE = (468, 768)                # nut bat tay "Ho tro"
# o tick "Hom nay khong hien thi lai" trong hop Chu y - KHONG BAO GIO cham. Anh that 29/11: o tick ~(95,527), nut Huy
# ~(156,602), Xac nhan ~(383,602) (doi chieu nut "Xuat phat" @270,778) -> vung cu (80,380) + y 430-550 deu truot
CHECKBOX_ROI = (60, 370, 90, 200)
ATTN_ROI = (250, 430, 290, 230)       # nut "Xac nhan" hop Chu y (phu ca vi tri cu uoc luong va vi tri that)
POWER_ROW_X = (370, 520)              # cot luc chien moi dong trong bang Ho tro (x 370-520)
LEFT_RX = re.compile(r"(\d)\s*/\s*(\d)")
SLASH_RX = re.compile(r"(\d+)\s*/\s*(\d+)")
CLOCK_RX = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})")


def mcfg(cfg):
    return {"enabled": True, "min_support_power": 400_000_000, "refresh_max": 3, "max_trucks": 4,
            "support_pages": 12, "busy_retry_min": 30,
            **((cfg or {}).get("mine_trucks") or {})}


HIRED_KEY, WAIT_KEY = "mine_hired_at", "mine_wait"
RESET_UTC = 4


def _fact(ctx, key):
    m = getattr(ctx, "mem", None)
    return m.fact(ctx.dev.idx, key) if m else None


def _set_fact(ctx, key, value):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, key, value)


def day_start(now, hour=RESET_UTC):
    """Moc reset gan nhat (epoch). Ham thuan."""
    return ((now - hour * 3600) // 86400) * 86400 + hour * 3600


def hired_today(ctx, now):
    return float(_fact(ctx, HIRED_KEY) or 0) >= day_start(now)


def wait_state(ctx, rar, now):
    """-> (so lan gap 'deu ban' hom nay, gio thu lai)."""
    w = (_fact(ctx, WAIT_KEY) or {}).get(rar) or {}
    if float(w.get("at", 0)) < day_start(now):
        return 0, 0.0
    return int(w.get("tries", 0)), float(w.get("until", 0))


def set_wait(ctx, rar, tries=0, until=0.0, now=0.0):
    d = dict(_fact(ctx, WAIT_KEY) or {})
    if tries:
        d[rar] = {"tries": tries, "until": until, "at": now}
    else:
        d.pop(rar, None)
    _set_fact(ctx, WAIT_KEY, d)


def pending_hire(ctx, now):
    """Dang co xe SR/SSR cho thue (chu du an 01/01) -> phai giu 1 luot khai thac cho no."""
    if hired_today(ctx, now):
        return False
    return any(wait_state(ctx, rar, now)[0] for rar in ("SSR", "SR"))


def next_retry(mem, idx, now):
    """Gio hen thue som nhat con hieu luc trong ngay (scheduler) | None."""
    if not mem or float(mem.fact(idx, HIRED_KEY) or 0) >= day_start(now):
        return None
    untils = [float(v.get("until", 0)) for v in (mem.fact(idx, WAIT_KEY) or {}).values()
              if float(v.get("at", 0)) >= day_start(now)]
    return min(untils) if untils else None


# ---------------------------------------------------------------- ham thuan
def parse_clock(text):
    """'02:15:30' -> giay | None."""
    m = CLOCK_RX.search(text or "")
    if not m or int(m.group(2)) > 59 or int(m.group(3)) > 59:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def parse_left(text):
    """'So lan khai thac con lai:4/4' -> 4 | None."""
    m = LEFT_RX.search(text or "")
    return int(m.group(1)) if m and int(m.group(1)) <= int(m.group(2)) else None


def refresh_allowed(label):
    """Chu duoi nut lam moi: 'Mien phi' -> True; 'a/b' -> con luot khi b > 0 va a < b; '1/0' -> False (het luot).
    Khong doc duoc -> False (khong bam - co the ton phi)."""
    t = buttons._norm(label)
    if re.search(r"mi\w{0,2}n\s*ph", t):
        return True
    m = SLASH_RX.search(t)
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    return b > 0 and a < b


def truck_plan(rarity, crystal):
    """'support' (SR/SSR co tinh the: moi doi ho tro lien minh) | 'normal' (doi hinh de xuat + Luu + Xuat phat)."""
    return "support" if rarity in ("SR", "SSR") and crystal else "normal"


def pick_supporter(rows, min_power):
    """rows: [(luc chien | None, (x, y) nut 'Moi xuat phat')] -> dong DAU TIEN co luc chien > min_power | None.
    Khong doc duoc luc chien -> bo dong do."""
    for pw, btn in rows:
        if pw is not None and pw > min_power and btn:
            return pw, btn
    return None


def safe_tap_point(x, y):
    """Khong bao gio cham o tick 'Hom nay khong hien thi lai'."""
    rx, ry, rw, rh = CHECKBOX_ROI
    return not (rx <= x <= rx + rw and ry <= y <= ry + rh)


def plus_marks(img, roi=PLUS_ROI):
    """Dau "+" xanh la tren xe trong (s110403: 2 dau ~60x45 px, H 55-75, S > 150, V > 150). -> [(x, y)] trai -> phai."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 45) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 150)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))   # noi 2 net cua dau "+"
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    out = [(int(x0 + st[i][0] + st[i][2] // 2), int(y0 + st[i][1] + st[i][3] // 2)) for i in range(1, n)
           if 40 <= st[i][2] <= 90 and 35 <= st[i][3] <= 75 and 300 <= st[i][4] < 0.75 * st[i][2] * st[i][3]]
    return sorted(out)


def rarity_letter(img, roi=RARITY_ROI):
    """Mau chu do hiem: N xanh la, R xanh duong, SR tim, SSR vang/cam."""
    x, y, w, h = roi
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    r = hsv[(hsv[:, 1] > 120) & (hsv[:, 2] > 150)]
    if len(r) < 120:
        return None
    hue = float(np.median(r[:, 0]))
    if 10 <= hue <= 35:
        return "SSR"
    if 120 <= hue <= 165:
        return "SR"
    if 40 <= hue <= 85:
        return "N"
    if 90 <= hue <= 118:
        return "R"
    return None


# ---------------------------------------------------------------- thao tac
def _btn(ctx, pattern, roi=None):
    img = ctx.shot()
    bs = buttons.with_text(img, pattern, roi)
    return (bs[0].x, bs[0].y) if bs else None


def _tap_text(ctx, pattern, roi=None, wait=1.5, why=""):
    p = _btn(ctx, pattern, roi)
    if not p or not safe_tap_point(*p):
        return False
    ctx.tap(p[0], p[1], wait=wait)
    log.info("Xe khai thac: bam '%s' @%d,%d", why or pattern, p[0], p[1])
    return True


def attention_confirm(ctx):
    """Hop "Chu y" (xe gia tri thap): CHI "Xac nhan" (khong tick o 'Hom nay khong hien thi lai')."""
    for i in range(2):                     # hop hien cham sau "Xuat phat" -> thu lai 1 lan
        if _tap_text(ctx, r"x\w{0,2}c nh\w{0,2}n", ATTN_ROI, why="Xac nhan (Chu y)"):
            return True
        if i == 0:
            time.sleep(1.0)
    return False


def _depart(ctx):
    if not _tap_text(ctx, r"xu\w{0,2}t ph\w{0,2}t", (120, 700, 300, 140), wait=2.0, why="Xuat phat"):
        return False
    attention_confirm(ctx)
    return True


def normal_depart(ctx):
    """Banh rang -> Doi hinh de xuat -> Luu -> Xuat phat (-> Chu y: Xac nhan)."""
    ctx.tap(*GEAR, wait=2.0)
    if not _tap_text(ctx, r"de xu\w{0,2}t", (0, 840, 300, 120), why="Doi hinh de xuat"):
        log.info("Xe khai thac: khong thay 'Doi hinh de xuat' - thoat")
        ctx.back_out(1)
        return False
    if not _tap_text(ctx, r"\blu\w{0,2}\b", (260, 840, 280, 120), wait=2.0, why="Luu"):
        ctx.back_out(1)
        return False
    return _depart(ctx)


def _read_power(img, y):
    d = re.sub(r"\D", "", ocr.text(img, (POWER_ROW_X[0], y, POWER_ROW_X[1] - POWER_ROW_X[0], 30), "0123456789") or "")
    return int(d) if 6 <= len(d) <= 12 else None


def grey_buttons(img, roi=(330, 180, 210, 700)):
    """Nut "Moi xuat phat" XAM (nguoi do dang ban; anh chu du an 24/12) - buttons.find chi thay nut co mau. -> [(x, y)]."""
    if not isinstance(img, np.ndarray):
        return []
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 1] <= 30) & (hsv[..., 2] >= 66) & (hsv[..., 2] <= 190)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if 80 <= w <= 160 and 28 <= h <= 56 and area >= 0.6 * w * h:
            text = buttons._norm(ocr.text(img, (x0 + x, y0 + y, w, h), psm=6, vi=True) or "")
            if re.search(r"m\w{0,2}i\s*xu|xu\w{0,2}t\s*ph", text) or CLOCK_RX.search(text):
                out.append((int(x0 + x + w // 2), int(y0 + y + h // 2)))
    return out


def busy_rows(img):
    """[(luc chien | None, (x, y))] cac dong dang ban."""
    return [(_read_power(img, max(0, y - 100)) or _read_power(img, max(0, y - 85)), (x, y)) for x, y in grey_buttons(img)]


def busy_left(img, x, y):
    """Thoi gian con lai tren / quanh nut xam cua dong dang ban (giay) | None."""
    if not isinstance(img, np.ndarray):
        return None
    return parse_clock(ocr.text(img, (max(0, x - 90), max(0, y - 45), 180, 90), psm=6))


def support_open(img):
    """Bang "Ho tro" dang mo? (khong chac thi KHONG tu quyet 'khong co nguoi')."""
    return "ho tro" in buttons._norm(ocr.text(img, (40, 0, 460, 260), psm=6, vi=True) or "")


def support_rows(img):
    """Bang Ho tro (tab Doi quan ho tro lien minh): moi nut 'Moi xuat phat' + luc chien dong do (~80-110 px phia tren)."""
    rows = []
    for b in buttons.with_text(img, r"m\w{0,2}i xu\w{0,2}t", (330, 180, 210, 700)):
        rows.append((_read_power(img, max(0, b.y - 100)) or _read_power(img, max(0, b.y - 85)), (b.x, b.y)))
    return rows


def support_depart(ctx, min_power, pages=12):
    """Bat tay -> tab "Doi quan ho tro lien minh" -> luot, chon nguoi > min_power -> "Moi xuat phat".
    -> "hired" (da moi) | "busy" (nguoi du luc chien deu ban) | "none" (khong co ai du) | "error" (khong mo duoc bang).
    Tru "hired", bang da duoc dong."""
    ctx.tap(*HANDSHAKE, wait=2.0)
    _tap_text(ctx, r"li\w{0,2}n\s*minh", (260, 80, 280, 80), why="tab Doi quan ho tro lien minh")
    if not support_open(ctx.shot()):
        log.info("Xe khai thac SR/SSR: khong chac da mo bang Ho tro - dung")
        ctx.save_debug("support_unknown")
        ctx.back_out(1)
        return "error"
    busy = False
    ctx.mine_free_s = None                              # thoi gian con lai ngan nhat cua nguoi du luc chien dang ban
    prev = None
    for page in range(pages):
        img = ctx.shot()
        if page == 0 and not support_rows(img) and not busy_rows(img):
            time.sleep(1.5)                             # 25/12: anh trang dau trong tron = danh sach chua tai xong
            img = ctx.shot()
        if prev is not None and np.mean(cv2.absdiff(img[340:750], prev)) < 2.0:
            break                                       # vuot khong cuon nua = het danh sach
        prev = img[340:750].copy()
        ctx.save_debug("support_list" if page == 0 else f"support_list_p{page}")
        got = pick_supporter(support_rows(img), min_power)
        if got:
            pw, (x, y) = got
            ctx.tap(x, y, wait=2.0)
            log.info("Xe khai thac SR/SSR: moi ho tro luc chien %s (> %s)", f"{pw:,}", f"{min_power:,}")
            attention_confirm(ctx)
            return "hired"
        for pw, (x, y) in busy_rows(img):
            if pw is None or pw <= min_power:
                continue
            busy, left = True, busy_left(img, x, y)
            if left and (ctx.mine_free_s is None or left < ctx.mine_free_s):
                ctx.mine_free_s = left
        if page + 1 < pages:
            ctx.dev.swipe(270, 700, 270, 330, 600)
    log.info("Xe khai thac SR/SSR: %s", f"nguoi > {min_power:,} deu dang ban" if busy
             else f"khong co ai luc chien > {min_power:,}")
    ctx.back_out(1)
    return "busy" if busy else "none"


def depart_high(ctx, c, rar, now):
    """Xe SR/SSR cho tinh the. -> "sent" | "wait" (de lai, quay lai sau) | "fail"."""
    if hired_today(ctx, now):
        log.info("Xe khai thac SR/SSR: hom nay da thue ho tro - tu di")
    else:
        tries, until = wait_state(ctx, rar, now)
        if until > now:
            log.info("Xe khai thac %s: cho doi ho tro ranh (con %d phut, lan %d)", rar, (until - now) // 60, tries)
            return "wait"
        res = support_depart(ctx, c["min_support_power"], c["support_pages"])
        if res == "hired":
            _set_fact(ctx, HIRED_KEY, now)
            set_wait(ctx, rar)
            return "sent"
        if res == "error":
            return "fail"
        if res == "busy":                               # co doi du luc chien -> phai cho (01/01)
            left = getattr(ctx, "mine_free_s", None)
            sec = max(60, left + 30) if left else float(c["busy_retry_min"]) * 60
            set_wait(ctx, rar, tries + 1, now + sec, now)
            log.info("Xe khai thac %s: doi du luc chien dang ban - giu xe va luot, thu lai sau %d phut%s", rar,
                     sec // 60, " (theo thoi gian con lai)" if left else "")
            return "wait"
    if not normal_depart(ctx):
        return "fail"
    set_wait(ctx, rar)
    return "sent"


def run(ctx):
    """Dang o man Mo khoang san. -> so xe da dua di."""
    c = mcfg(ctx.cfg)
    if not c["enabled"]:
        return 0
    from bot.modules import play
    if not back_to_mine(ctx):
        log.info("Xe khai thac cua toi: khong ve duoc man Mo khoang san (popup qua?) - bo, luu anh")
        ctx.save_debug("mine_trucks_no_title")
        return 0
    ctx.tap(*TAB_MINE, wait=1.5)
    sent = waiting = 0                     # waiting = so xe de lai cho nguoi ho tro (bo qua o "+" do)
    held = False                           # luot nay co thay xe dang cho thue
    for k in range(c["max_trucks"]):
        img = ctx.shot()
        left = parse_left(ocr.text(img, LEFT_ROI))
        log.info("Xe khai thac cua toi: con %s/4 luot khai thac, %d xe trong (xe %d)", left, len(plus_marks(img)), k + 1)
        if left == 0:
            log.info("Xe khai thac cua toi: het luot (0/4)")
            break
        plus = plus_marks(img)
        if len(plus) <= waiting:
            if not held and pending_hire(ctx, time.time()):
                set_wait(ctx, "SSR")       # khong con xe nao dang cho (da gui tay / het) -> thoi giu luot
                set_wait(ctx, "SR")
            log.info("Xe khai thac cua toi: khong con xe trong (luot %s)", left)
            break
        if not ctx.find("play/mine_title"):              # chi cham "+" o man Mo khoang san
            break
        ctx.tap(plus[waiting][0], plus[waiting][1], wait=2.0)
        refreshed = 0
        while True:
            p = ctx.shot()
            # 24/12: mau xanh nhan nham tang toc + the xanh la tinh the (anh xe N that) -> so anh mau
            rar, crystal = rarity_letter(p), play.has_crystal(ctx, p, CARGO_ROI)
            if rar in ("SR", "SSR") or refreshed >= c["refresh_max"]:
                break
            if not refresh_allowed(ocr.text(p, REFRESH_LABEL_ROI)):
                break                                    # "1/0" = het luot lam moi / khong doc duoc -> khong bam
            ctx.tap(*REFRESH, wait=2.0)
            refreshed += 1
            log.info("Xe khai thac: lam moi (%d)", refreshed)
        plan = truck_plan(rar, crystal)
        if rar in ("SR", "SSR"):
            ctx.save_debug("mine_cargo")                # chua co anh that xe SR/SSR cua minh -> doi chieu nhan tinh the
        log.info("Xe khai thac: do hiem %s, tinh the %s -> %s", rar, crystal, plan)
        now = time.time()
        if (left is not None and left <= 1 and pending_hire(ctx, now)
                and (plan != "support" or hired_today(ctx, now))):
            log.info("Xe khai thac: con %d luot - giu cho xe dang cho thue, khong gui xe %s", left, rar)
            res = "keep"
        elif plan == "support":
            res = depart_high(ctx, c, rar, time.time())
        else:
            res = "sent" if normal_depart(ctx) else "fail"
        held = held or res == "wait"
        if res in ("wait", "keep"):
            ctx.back_out(1)                             # dong popup xe, thu xe ke tiep
            waiting += 1
            back_to_mine(ctx)
            ctx.tap(*TAB_MINE, wait=1.5)
            continue
        if res == "fail":
            ctx.back_out(1)
            break                                        # khong xuat phat duoc -> khong lap (cung xe se hien lai)
        # 28/11 (#1: 2 xe trong ma chi dua 1): doc NGAY sau "Xuat phat" con o man xe / ban do -> "None/4, 0 xe trong"
        # -> vong sau dung. Ve lai man Mo khoang san + tab "Xe khai thac cua toi" roi moi doc.
        time.sleep(1.5)
        back_to_mine(ctx)
        ctx.tap(*TAB_MINE, wait=1.5)
        after = parse_left(ocr.text(ctx.shot(), LEFT_ROI))
        if left is not None and after is not None and after >= left:
            log.info("Xe khai thac: so luot khong giam (%s -> %s) - dung", left, after)
            break
        sent += 1
        log.info("Xe khai thac: xe %d (%s, %s) da xuat phat - luot %s/4 -> %s/4", k + 1, rar, plan, left, after)
    log.info("Xe khai thac cua toi: dua di %d xe", sent)
    return sent


def back_to_mine(ctx, tries=4):
    """P10-4 (live3 15:38:58): sau khi nhan ruong, bang "Chuc mung nhan duoc" con de len man -> find('play/mine_title')
    hut va run() tra 0 LANG LE (khong mo tab Xe khai thac cua toi). Dong bang qua / cho toi khi thay tieu de."""
    for _ in range(tries):
        if ctx.find("play/mine_title"):
            return True
        ctx.dismiss_reward()
        time.sleep(0.8)
    return bool(ctx.find("play/mine_title"))
