"""Su kien "Su menh" (P7-7, chu du an 2026-11-24; anh data/pm-shots/owner-20261124/su_menh_*.png).

Mo tu icon ben phai man thanh pho (mission/icon, cot icon phai ~512,305, co so do).
  * CHI tab "Nhiem vu hang ngay" (goc phai hang tab) -> nhan thuong (nut "Nhan" xanh theo mau + chu, bot/buttons.py loc
    nut tra phi).
  * "Qua ky dieu" (icon hop qua tren cung): ruong nho goc tren-trai (co dong ho) nhan MIEN PHI khi co cham do.
  * KHONG BAO GIO cham: tab "The thong hanh" (d250000), tab / ban xuc xac "San kho bau", cac goi tra phi
    (d250000, d500000, d1250000). Moi lan cham deu qua tap_ok() (vung cho phep theo man) + loc chu tra phi.
Thieu anh mau -> bo qua em (log "thieu anh mau", bot/tplneed.py).
"""
import logging
import re
import time

import cv2
import numpy as np

from bot import buttons, digits, tplneed, visit
from bot.badges import red_dots

log = logging.getLogger("aow")

ICON_ROI = (440, 90, 100, 420)        # cot icon phai man thanh pho (Qua, Hoat dong, Phuc loi, Su menh...)
TAB_ROI = (0, 180, 540, 70)           # hang tab: San kho bau | The thong hanh | Nhiem vu hang ngay
DAILY_ROI = (0, 245, 540, 715)        # noi dung tab Nhiem vu hang ngay (nut Nhan)
GIFT_ROI = (0, 60, 540, 140)          # hang icon su kien tren cung (San kho bau tren chien truong | Qua ky dieu)
FREE_CHEST_ROI = (0, 200, 280, 260)   # man Qua ky dieu: ruong nho goc tren-trai (co dong ho)

# vung cho phep cham theo man (x, y, w, h). Ngoai vung -> KHONG cham (The thong hanh x 180-350, San kho bau x < 180
# o hang tab; ban xuc xac / nut "+" xuc xac / goi gia tien nam ngoai cac vung nay)
CART_ROI = (460, 265, 80, 75)         # P9-4: icon xe day (cua hang xuc xac) goc phai tren tab San kho bau
SHOP_ROI = (0, 90, 540, 870)          # noi dung "Cua hang xuc xac dieu khien tu xa"
ALLOW = {
    "main": [(355, 185, 185, 60),       # tab "Nhiem vu hang ngay"
             (140, 70, 110, 120)],      # icon "Qua ky dieu"
    "hunt_nav": [(20, 70, 115, 115)],   # P9-4: icon su kien "San kho bau tren chien truong" - CHI hunt_shop dung
    "daily": [DAILY_ROI],               # nut Nhan / ruong moc trong tab Nhiem vu hang ngay
    "gift": [FREE_CHEST_ROI],           # ruong mien phi goc tren-trai
    "hunt": [CART_ROI],                 # P9-4: CHI icon xe day - khong bao gio ban xuc xac / nut "+" xuc xac / tab
    "shop": [SHOP_ROI],                 # P9-4: trong cua hang: chi nut "Mien phi" CO cham do (free_with_dot)
}
# Chu du an 23/12 (3 anh): tung XUC XAC THUONG dang co (khong mat gi). KHONG BAO GIO nut "+" canh so (x >= 487: mua
# bang kim cuong). Vung: hinh xuc xac phai, o tich "Bo qua hoat anh", cho dong bang qua, tab con "San kho bau".
DICE = (420, 862)
DICE_COUNT_ROI = (432, 900, 52, 28)
DICE_SKIP_BOX = (202, 931, 14, 13)    # o tich: den = chua tich
DICE_SKIP = (209, 938)
DICE_DISMISS = (265, 506)             # duoi bang "Chuc mung nhan duoc" (chu du an khoanh do)
HUNT_TAB = (103, 212)
# Chu du an 23/12 (anh "Tran chien nguoi tuyet"): nem het bong tuyet dang co (nut "Tan cong" ton 1). KHONG nut "+"
# (mua them, goc tren-phai) / "Tu dong tan cong" / ruong.
SNOW_ATTACK = (272, 892)
SNOW_STALL = 8                   # so lan bam lien tiep ma so bong tuyet khong giam moi bo
SNOW_DISMISS = (270, 600)
SNOW_COUNT_ROI = (450, 226, 42, 21)     # 23/12: o cu dinh vach xanh duoi o so -> "29" doc rong, nem 1-2 qua roi bo
# Do tren anh that da luu (260 anh xuc xac, 316 anh bong tuyet): nguong sang + vien trang doc duoc het; Otsu mac dinh
# tra rong voi hau het so xuc xac ("41") va so bong tuyet ("29", "25").
ALLOW["snow"] = [(55, 75, 70, 100), (200, 870, 145, 60), (60, 560, 420, 80)]
ALLOW["dice"] = [(385, 835, 70, 55), (195, 925, 30, 28), (195, 490, 140, 32), (30, 192, 150, 40)]
# Chu du an 06/12 (anh "nghe thuat chi huy"): man Su menh co the la BANG GHEP HINH 3x5 thay cho tab Nhiem vu hang ngay
# -> manh co cham do = nhiem vu da xong, cham de nhan (truoc day bot mo man roi thoat, 0 lan nhan). Ruong cot phai /
# hang duoi (hang / cot xong) chi cham khi CO cham do. Nut "Nhan" ruong toi thuong duoi cung: chi nut xanh (claims).
PUZZLE_ROI = (70, 315, 320, 420)      # 3 cot x ~130/231/331, 5 hang y ~367/460/545/629/703 (anh 530 -> 540)
PUZZLE_TAP = (-39, 29)                # tam manh nam trai-duoi cham do goc tren-phai
PUZZLE_CHESTS = [(450, 320, 90, 420), (80, 790, 300, 90)]   # cot ruong phai + hang ruong duoi
PUZZLE_FINAL = (400, 870, 140, 70)    # nut "Nhan" ruong toi thuong
ALLOW["puzzle"] = [PUZZLE_ROI, *PUZZLE_CHESTS, PUZZLE_FINAL]
# Chu du an 27/12 (anh #9 "Le hoi"): the thuong theo cap - cot trai Mien phi, cot phai "Hanh trinh vinh quang" tra phi (khoa).
# CHI nut "Nhan" xanh cot phai (nhan phan mien phi). Khong "Tiep tuc nhan" (vang) / "Cap mua" / "+" / "Mo khoa" (deu tren y 480).
PASS_ROI = (425, 480, 112, 478)
ALLOW["pass"] = [PASS_ROI]
PASS_PAGES = 8
FREE_RX = r"mi\w{0,2}n ph"
PAID = re.compile(r"₫|\bd\s?\d{3}|\d{3}[.,]?\d{3}\s*(d|vnd)|250\s?000|500\s?000|1\s?250\s?000|\bmua\b|the thong hanh|san kho bau")


def tap_ok(screen, x, y):
    """Ham thuan: toa do (x, y) co nam trong vung cho phep cua man `screen` khong."""
    return any(rx <= x <= rx + rw and ry <= y <= ry + rh for rx, ry, rw, rh in ALLOW.get(screen, ()))


def paid_text(text):
    """Chu co dau hieu tra phi / vung cam (gia d250000..., 'Mua', 'The thong hanh', 'San kho bau') -> True."""
    t = buttons._norm(text)
    return bool(PAID.search(t) or PAID.search(text or "") or buttons.is_danger(t))


def _tap(ctx, screen, p, wait=1.5):
    x, y = int(p[0]), int(p[1])
    if not tap_ok(screen, x, y):
        log.warning("Su menh: cham @%d,%d ngoai vung cho phep (%s) - KHONG cham", x, y, screen)
        return False
    ctx.tap(x, y, wait=wait)
    return True


def claim_safe(ctx, screen, roi, max_taps=10):
    """Nut "Nhan" xanh (buttons.claims da loc nut tra phi) trong roi, moi nut kiem lai vung cho phep + chu."""
    n, dead = 0, set()
    for _ in range(max_taps):
        todo = [b for b in buttons.claims(ctx.shot(), roi)
                if (b.x // 20, b.y // 20) not in dead and tap_ok(screen, b.x, b.y) and not paid_text(b.text)]
        if not todo:
            break
        b = todo[0]
        dead.add((b.x // 20, b.y // 20))
        if _tap(ctx, screen, (b.x, b.y), wait=1.2):
            n += 1
            ctx.dismiss_reward()
    return n


def chest_dot(img, c):
    """P8-1: cham do cua ruong mien phi Qua ky dieu (goc tren-phai ruong). Do tren anh ADB #1 (mis2, 2026-11-24): tam
    ~81,285 khi ruong ~43,311, 17x17 px, H ~8, S 255, V 130-170 -> TOI va CAM hon cham thong bao thuong (red_dots
    H <= 6, V >= 190 khong thay). Chi xet hop canh ruong (x c..c+65, y c-50..c) de khong lay mau do cua anh nen."""
    near = any(abs(dx - c[0]) <= 60 and abs(dy - c[1]) <= 60 for dx, dy in red_dots(img, FREE_CHEST_ROI))
    if near or not isinstance(img, np.ndarray):
        return near
    x0, y0 = max(0, int(c[0])), max(0, int(c[1]) - 50)
    box = img[y0:int(c[1]), x0:x0 + 65]
    if box.size == 0:
        return False
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = (((H <= 10) | (H >= 172)) & (S >= 170) & (V >= 110)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    return any(10 <= st[k][2] <= 26 and 10 <= st[k][3] <= 26 and st[k][4] >= 0.6 * st[k][2] * st[k][3] for k in range(1, n))


LABEL_ROI = (0, 328, 130, 30)         # nhan "Mien phi" (chu cam) ngay duoi ruong goc tren-trai


def free_chest_by_text(img):
    """(x, y) tam ruong neu duoi no co nhan chu CAM ("Mien phi"), khong thi None (chua toi gio -> nhan la dong ho trang).
    OCR doc rong chu cam tren nen dong (anh chu du an 13/12) nen dem diem anh cam: 94 diem tren anh that."""
    if not isinstance(img, np.ndarray):
        return None
    x, y, w, h = LABEL_ROI
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= 8) & (hsv[..., 0] <= 22) & (hsv[..., 1] >= 140) & (hsv[..., 2] >= 190)
    return (50, 300) if int(m.sum()) >= 50 else None


def snow_count(img):
    return digits.read(img, SNOW_COUNT_ROI, 120)     # 23/12: OCR doc rong so mot chu so ("5")


def snowman(ctx):
    """Dang o man su kien co icon nguoi tuyet o hang tren -> mo "Tran chien nguoi tuyet" -> danh toi het bong tuyet.
    -> so lan danh."""
    mc = ctx.cfg.get("mission", {})
    if not mc.get("snowman", True) or visit.seen(ctx, "festival_snow"):
        return 0
    img = ctx.shot()
    if not ctx.v.find(img, "mission/snow_title"):
        p = ctx.v.find(img, "mission/snow_icon", roi=GIFT_ROI, th=0.8)
        if not p or not _tap(ctx, "snow", p, wait=2.0):
            return 0
    visit.mark(ctx, "festival_snow")          # 24/12: toi da 1 lan / luot ghe
    cap, t_end = mc.get("snow_max", 100), time.time() + mc.get("snow_max_s", 300)
    n = stall = pop = miss = 0
    last = None
    while n < cap and time.time() < t_end:
        img = ctx.shot()
        if reward_popup(ctx, img) and pop < 6:
            _tap(ctx, "snow", SNOW_DISMISS, wait=0.8)
            pop += 1
            continue
        if not (ctx.v.find(img, "mission/snow_title") and ctx.v.find(img, "mission/snow_attack")):
            if n and miss < 2:          # bang qua hien cham / khung chuyen canh: nhin lai truoc khi bo
                miss += 1
                time.sleep(1.0)
                continue
            if n:
                ctx.save_debug("snow_unknown")
            break
        left = snow_count(img)
        if left is None:
            ctx.save_debug("snow_unreadable")
        if not left:
            break
        pop = miss = 0
        stall = 0 if last is None or left < last else stall + 1
        if stall >= SNOW_STALL:         # don "Mien phi" / lien hoan khong tru bong tuyet: kien nhan hon
            ctx.save_debug("snow_stall")
            break
        last = left
        if not _tap(ctx, "snow", SNOW_ATTACK, wait=3.0 if stall else 1.5):
            break
        n += 1
    log.info("Le hoi: nem bong tuyet %d lan (so doc truoc lan cuoi: %s)", n, last)
    return n


def gift_screen(ctx, img):
    """14/12: man dang mo la "Qua ky dieu" (ruong nho goc tren-trai, vd Le hoi Giang sinh mo qua cham do)? Anh mau ruong,
    hoac chu cam "Mien phi" duoi ruong KEM cham do ruong (chu cam mot minh de nham man khac)."""
    if ctx.v.find(img, "mission/free_chest", roi=FREE_CHEST_ROI):
        return True
    c = free_chest_by_text(img)
    # duong chu cam: man thanh pho #2 11/12 cung khop (icon cam goc trai) -> chi tin khi KHONG o thanh pho
    home = getattr(ctx, "is_home", None)
    return bool(c and chest_dot(img, c) and not (home and home()))


def free_chest(ctx):
    """Qua ky dieu: ruong goc tren-trai co CHAM DO -> cham (mien phi) -> nhan."""
    if not tplneed.has(ctx.v, "mission/free_chest", "ruong mien phi Qua ky dieu (goc tren-trai, co dong ho)"):
        return 0
    img = ctx.shot()
    c = ctx.v.find(img, "mission/free_chest", roi=FREE_CHEST_ROI)
    if not c:
        c = free_chest_by_text(img)     # 13/12: anh mau cu chi 0,49 tren anh that (nen game dong) -> doc chu "Mien phi" duoi ruong
        if not c:
            log.info("Su menh: khong thay ruong Qua ky dieu (anh mau / chu 'Mien phi')")
            return 0
    if not chest_dot(img, c):
        log.info("Su menh: ruong Qua ky dieu chua co cham do (chua toi gio mien phi)")
        return 0
    if not _tap(ctx, "gift", c):
        return 0
    n = claim_safe(ctx, "gift", FREE_CHEST_ROI, 2) or 1     # cham ruong thuong nhan ngay (bang thuong)
    ctx.dismiss_reward()
    log.info("Su menh: nhan ruong mien phi Qua ky dieu")
    return n


def free_with_dot(btns, dots, tol=24):
    """P9-4 (anh cua_hang_xuc_xac_mien_phi): nut "Mien phi" CO cham do o goc tren-phai (gioi han 1/1) -> duoc bam.
    Khong cham do (da nhan / het luot) -> khong bam. Ham thuan."""
    out = []
    for b in btns:
        cx, cy = b.x + b.w // 2, b.y - b.h // 2
        if any(abs(d[0] - cx) <= tol and abs(d[1] - cy) <= tol for d in dots) and not paid_text(b.text):
            out.append(b)
    return out


def dice_shop_free(ctx, max_taps=3):
    """"Cua hang xuc xac dieu khien tu xa": CHI bam nut "Mien phi" dang co cham do. Khong mua gi tra phi."""
    n = 0
    for _ in range(max_taps):
        img = ctx.shot()
        todo = free_with_dot(buttons.with_text(img, FREE_RX, SHOP_ROI), red_dots(img, SHOP_ROI))
        if not todo:
            break
        b = todo[0]
        if not _tap(ctx, "shop", (b.x, b.y), wait=1.5):
            break
        ctx.dismiss_reward()
        n += 1
        log.info("Su menh: cua hang xuc xac - nhan 'Mien phi' @%d,%d", b.x, b.y)
    return n


def cart_dot(img, c):
    """Cham do goc tren-phai icon xe day (mis1: xe 501,311 -> cham 522,288)."""
    return any(5 <= d[0] - c[0] <= 35 and -40 <= d[1] - c[1] <= -8 for d in red_dots(img, CART_ROI))


def hunt_shop(ctx):
    """P9-4 (chu du an 2026-11-24): San kho bau -> icon xe day co cham do -> cua hang xuc xac -> nut Mien phi co cham
    do. KHONG choi ban xuc xac, khong The thong hanh, khong goi tra phi."""
    if not tplneed.has(ctx.v, "mission/cart", "icon xe day cua hang xuc xac (tab San kho bau)"):
        return 0
    c = ctx.find("mission/cart", roi=CART_ROI)
    if not c:
        _tap(ctx, "hunt_nav", (75, 125), wait=2.0)      # icon su kien San kho bau (mac dinh mo tab San kho bau)
        c = ctx.find("mission/cart", roi=CART_ROI)
    if not c:
        return 0
    if not cart_dot(ctx._img if isinstance(ctx._img, np.ndarray) else ctx.shot(), c):
        log.info("Su menh: xe day cua hang xuc xac khong co cham do - bo qua")
        return 0
    if not _tap(ctx, "hunt", c, wait=2.0):
        return 0
    n = dice_shop_free(ctx)
    ctx.back_out(1)
    return n


def dice_count(img):
    """So xuc xac thuong con lai | None (khong doc duoc)."""
    return digits.read(img, DICE_COUNT_ROI, 150)     # 24/12: OCR doc rong so "8" -> anh mau chu so


def skip_unchecked(img):
    x, y, w, h = DICE_SKIP_BOX
    return float(img[y:y + h, x:x + w].max(axis=2).mean()) < 45


def reward_popup(ctx, img):
    """Bang "Chuc mung nhan duoc". 23/12 chay that #6: hieu ung loe sang che dong chu (msg_reward 0,61) -> tung 1 lan roi
    bo -> them anh mau vien duoi bang (reward_frame, khong bi loe: >= 0,94; man khac <= 0,66)."""
    return bool(ctx.v.find(img, "common/msg_reward", th=0.75) or ctx.v.find(img, "mission/reward_frame", th=0.85))


def roll_dice(ctx):
    """Tung het xuc xac thuong dang co. Dung khi: het, khong doc duoc so, so khong giam 3 lan lien, roi khoi man San kho
    bau, qua tran `mission.dice_max` / `mission.dice_max_s`. -> so lan tung."""
    mc = ctx.cfg.get("mission", {})
    cap, t_end = mc.get("dice_max", 150), time.time() + mc.get("dice_max_s", 420)
    img = ctx.shot()
    if not ctx.v.find(img, "mission/cart", roi=CART_ROI):
        return 0
    if dice_count(img) and skip_unchecked(img):
        _tap(ctx, "dice", DICE_SKIP, wait=0.8)
    n = stall = miss = 0
    last = None
    while n < cap and time.time() < t_end:
        img = ctx.shot()
        if reward_popup(ctx, img):
            _tap(ctx, "dice", DICE_DISMISS, wait=0.8)
            stall += 1
            if stall > 6:
                break
            continue
        if not ctx.v.find(img, "mission/cart", roi=CART_ROI):
            if miss < 2:                # bang qua dang hien dan: nhin lai truoc khi coi la man la
                miss += 1
                time.sleep(1.0)
                continue
            ctx.save_debug("dice_unknown")
            break
        miss = 0
        left = dice_count(img)
        if left is None:
            ctx.save_debug("dice_unreadable")
        if not left:
            break
        stall = 0 if last is None or left < last else stall + 1
        if stall >= 3:
            ctx.save_debug("dice_stall")
            break
        last = left
        if not _tap(ctx, "dice", DICE, wait=1.2):
            break
        n += 1
    log.info("Le hoi: tung xuc xac %d lan (so doc truoc lan cuoi: %s)", n, last)
    return n


def daily_chests(ctx):
    """P9-4: ruong moc diem (10/30/50/80/120) trong tab Nhiem vu hang ngay: bam ruong sang khi diem >= moc, lap toi het.
    Moi lan cham qua vung cho phep 'daily'."""
    from bot.modules import daily
    return daily.claim_chests(ctx, by_color=True, tap=lambda x, y: _tap(ctx, "daily", (x, y), wait=1.2),
                              mem_key="mission_chests")


def puzzle_taps(dots):
    """Ham thuan: cham do tren bang ghep hinh / ruong -> [(x, y)] diem cham, tren -> duoi, trai -> phai."""
    x0, y0, w0, h0 = PUZZLE_ROI
    out = []
    for x, y in dots:
        if x0 <= x <= x0 + w0 and y0 <= y <= y0 + h0:
            out.append((x + PUZZLE_TAP[0], y + PUZZLE_TAP[1]))
        elif any(cx <= x <= cx + cw and cy <= y <= cy + ch for cx, cy, cw, ch in PUZZLE_CHESTS):
            out.append((x - 25, y + 25))      # ruong: than nam trai-duoi cham do
    return sorted(out, key=lambda p: (p[1] // 50, p[0]))


def puzzle(ctx, max_taps=20):
    """Bang ghep hinh (vd "nghe thuat chi huy"): cham tung manh / ruong CO cham do -> nhan thuong. Cham ra bang la
    (khong ve lai man Su menh) -> luu anh logs/inv/mission_puzzle, dong, dung. -> so lan nhan."""
    from bot import build
    n, dead = 0, set()
    for _ in range(max_taps):
        img = ctx.shot()
        todo = [p for p in puzzle_taps(red_dots(img, (60, 300, 480, 600))) if (p[0] // 30, p[1] // 30) not in dead]
        if not todo:
            break
        p = todo[0]
        dead.add((p[0] // 30, p[1] // 30))
        if not _tap(ctx, "puzzle", p, wait=1.5):
            continue
        ctx.dismiss_reward()
        if tplneed.has(ctx.v, "mission/title", "tieu de man Su menh") and not ctx.find("mission/title"):
            build.inv_capture(ctx, "mission_puzzle")
            got = [b for b in buttons.claims(ctx.shot()) if not paid_text(b.text)]
            if got:                            # bang nhiem vu manh: nut "Nhan" xanh
                ctx.tap(got[0].x, got[0].y, wait=1.2)
                ctx.dismiss_reward()
                n += 1
            ctx.tap_first(["common/btn_x", "common/btn_close"], wait=1.0) or ctx.back_out()
            if not ctx.find("mission/title"):
                log.info("Su menh: cham manh ghep @%d,%d ra man la - dung (anh logs/inv/mission_puzzle)", *p)
                break
            continue
        n += 1
    b = [b for b in buttons.claims(ctx.shot(), PUZZLE_FINAL) if not paid_text(b.text)]
    if b and _tap(ctx, "puzzle", (b[0].x, b[0].y), wait=1.5):
        ctx.dismiss_reward()
        n += 1
    if n:
        log.info("Su menh: bang ghep hinh -> nhan %d", n)
    return n


def run(ctx):
    mc = ctx.cfg.get("mission", {})
    if visit.seen(ctx, "mission"):
        log.info("Su menh: reddots vua mo icon nay trong lan ghe nay - khong mo lai")
        return 0
    if not tplneed.has(ctx.v, "mission/icon", "icon Su menh ben phai man thanh pho"):
        return 0
    ctx.ensure_city()
    p = ctx.find("mission/icon", roi=ICON_ROI)
    if not p:
        log.info("Su menh: khong thay icon (su kien chua mo / da het) - bo qua")
        return 0
    ctx.tap(p[0], p[1], wait=2.0)
    n = 0
    try:
        if tplneed.has(ctx.v, "mission/title", "tieu de man Su menh") and not ctx.wait_for("mission/title", timeout=3):
            log.info("Su menh: khong mo duoc man Su menh")
            return 0
        t = None
        if tplneed.has(ctx.v, "mission/tab_daily", "tab Nhiem vu hang ngay"):
            t = ctx.find("mission/tab_daily", roi=TAB_ROI)
            if t and _tap(ctx, "main", t):
                got = claim_safe(ctx, "daily", DAILY_ROI, mc.get("max_claims", 12))
                got += daily_chests(ctx)
                log.info("Su menh: tab Nhiem vu hang ngay -> nhan %d", got)
                n += got
        if not t and mc.get("puzzle", True):     # chi man KHONG co hang tab (bang ghep hinh)
            n += puzzle(ctx)
        if mc.get("free_gift", True) and tplneed.has(ctx.v, "mission/gift_icon", "icon Qua ky dieu"):
            g = ctx.find("mission/gift_icon", roi=GIFT_ROI)
            if g and _tap(ctx, "main", g, wait=2.0):
                n += free_chest(ctx)
        if mc.get("dice_shop", True):
            n += hunt_shop(ctx)
    finally:
        ctx.back_out()
        ctx.ensure_city()
    return n


DAILY_TAB_TH = 0.7      # tab "Nhiem vu hang ngay" dang chon (nen xanh) khop mau 0,78 tren anh chu du an 21/12
GIFT_ICON_TH = 0.7      # icon Qua ky dieu khop 0,83 tren anh chu du an - sat nguong chung 0,82


# 24/12 (chu du an: "bot dang con ket rat nhieu"): cham do "The thong hanh" (tra phi) khong bao gio tat -> moi vong quet
# lai vao su kien (trung binh 6 lan / luot ghe, nhieu nhat 14). Nay: moi luot ghe 1 lan; vao ma khong nhan duoc gi thi
# `mission.festival_idle_min` phut sau moi vao lai (theo tai khoan); reddots khong cham lai icon su kien do.
IDLE_KEY, DOT_KEY = "festival_idle_at", "festival_dot"


def _fact(ctx, key):
    m = getattr(ctx, "mem", None)
    return m.fact(ctx.dev.idx, key) if m else None


def _set_fact(ctx, key, value):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, key, value)


def festival_idle(ctx):
    try:
        at = float(_fact(ctx, IDLE_KEY) or 0)
    except (TypeError, ValueError):
        return False
    return time.time() - at < ctx.cfg.get("mission", {}).get("festival_idle_min", 60) * 60


def festival_at(ctx, x, y):
    """Cham do @x,y mo ra su kien nay."""
    _set_fact(ctx, DOT_KEY, f"{int(x)},{int(y)}")


def festival_skip(ctx, x, y, tol=12):
    """Cham do @x,y la icon su kien da lam trong luot ghe (hoac vua vao ma khong co gi) -> khong mo lai."""
    try:
        ax, ay = (int(v) for v in str(_fact(ctx, DOT_KEY) or "").split(","))
    except ValueError:
        return False
    if abs(ax - x) > tol or abs(ay - y) > tol:
        return False
    return visit.seen(ctx, "festival") or visit.seen(ctx, "festival_gift") or festival_idle(ctx)


def pass_screen(img):
    """Ham thuan: tab "Le hoi" (the thuong theo cap)? Dau cot "Mien phi" tim + than cot trai tim + cot phai vang."""
    def part(x, y, w, h, lo, hi, smin, vmin):
        hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
        return float(((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] >= smin) & (hsv[..., 2] >= vmin)).mean())
    if not isinstance(img, np.ndarray) or img.shape[:2] != (960, 540):
        return False
    return (part(180, 434, 60, 30, 125, 142, 100, 170) >= 0.7 and part(185, 485, 50, 470, 125, 170, 50, 110) >= 0.8
            and part(246, 485, 24, 470, 16, 26, 120, 130) >= 0.8)


def pass_free(ctx):
    """Tab "Le hoi": nhan moi cap da dat o cot Mien phi, cuon xuong toi khi het nut "Nhan" xanh. -> so lan nhan."""
    n = 0
    for page in range(PASS_PAGES):
        img = ctx.shot()
        if not pass_screen(img):            # bang la che man: khong bam / cuon mu
            ctx.save_debug("festival_pass")
            break
        got = claim_safe(ctx, "pass", PASS_ROI, 6)
        n += got
        if page and not got:
            break
        ctx.dev.swipe(140, 860, 140, 560, 700)      # keo o cot trai (khong co nut), duoi 1 trang de khong sot dong
        time.sleep(1.0)
    log.info("Le hoi: the thuong theo cap - nhan %d muc cot Mien phi", n)
    return n


def festival_tab(ctx, tab_x=None):
    """Chu du an 21/12 (anh Le hoi Giang sinh): man su kien mo qua cham do (notify.hub) cung la Su menh nhung icon khac,
    truoc day quet chung -> cham thung dau "20K" tren goi TRA PHI (tuong la cham do, 9 lan / luot) va khong bao gio nhan
    ruong Mien phi / nhiem vu hang ngay.
      * tab "Qua ky dieu" (vua cham tab o tab_x, hoac thay ruong) -> CHI ruong Mien phi goc tren-trai.
      * tab co hang tab con "San kho bau | The thong hanh | Nhiem vu hang ngay" -> CHI tab Nhiem vu hang ngay: nut
        "Nhan" xanh (khong co ruong moc). Khong cham ban xuc xac / The thong hanh / goi gia tien.
      * tab "Le hoi" (the thuong theo cap, 27/12) -> CHI nut "Nhan" xanh = phan Mien phi.
      * tab khac CUA SU KIEN NAY (24/12): 0, khong quet chung (truoc day bam vao muc tra phi / bi khoa).
    -> so lan nhan | None (khong phai man su kien: de hub quet nhu cu)."""
    img = ctx.shot()
    if ctx.v.find(img, "welfare/title", roi=(150, 5, 240, 45), th=0.8):
        return None         # 28/12: TT phuc loi > "Qua dang nhap" cung co cot Mien phi / Su thi -> bi nham la "Le hoi", nhan 0
    if pass_screen(img):
        return pass_free(ctx)
    g = ctx.v.find(img, "mission/gift_icon", roi=GIFT_ROI, th=GIFT_ICON_TH)
    if gift_screen(ctx, img) or (g and tab_x is not None and abs(g[0] - tab_x) <= 45):
        if visit.seen(ctx, "festival_gift"):
            return 0
        visit.mark(ctx, "festival_gift")
        log.info("Le hoi: tab Qua ky dieu -> chi ruong Mien phi")
        return free_chest(ctx) + snowman(ctx)
    t = ctx.v.find(img, "mission/tab_daily", roi=TAB_ROI, th=DAILY_TAB_TH)
    if not t or not g:          # hang tab con o man su kien khac: chi tin khi hang icon tren cung co "Qua ky dieu"
        if g or ctx.v.find(img, "mission/snow_title"):
            return snowman(ctx)
        return None
    if visit.seen(ctx, "festival") or festival_idle(ctx):
        return 0
    visit.mark(ctx, "festival")
    if not _tap(ctx, "main", t):
        return 0
    mc = ctx.cfg.get("mission", {})
    # 23/12: tab nay KHONG co ruong moc diem - o thuong xuc xac (tim) bi nhan la ruong va bi cham moi lan ghe
    got = claim_safe(ctx, "daily", DAILY_ROI, mc.get("max_claims", 12))
    log.info("Le hoi: tab Nhiem vu hang ngay -> nhan %d", got)
    if mc.get("dice_roll", True):          # chu du an 23/12: nhan nhiem vu truoc (co the duoc them xuc xac) roi tung
        got += treasure(ctx)
    got += snowman(ctx)
    _set_fact(ctx, IDLE_KEY, 0 if got else time.time())
    return got


def treasure(ctx):
    """Tab con "San kho bau": qua mien phi trong gio hang (cham do) roi tung het xuc xac thuong."""
    if not _tap(ctx, "dice", HUNT_TAB, wait=1.5):
        return 0
    img = ctx.shot()
    c = ctx.v.find(img, "mission/cart", roi=CART_ROI)
    if not c:
        return 0
    n = 0
    if cart_dot(img, c) and _tap(ctx, "hunt", c, wait=2.0):
        n = dice_shop_free(ctx)
        ctx.back_out(1)
    return n + roll_dice(ctx)
