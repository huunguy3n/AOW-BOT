"""P13d-5 (t87u) Quan quan tuan - DAT CUOC bang diem su kien ("So huu 9000"), KHONG kim cuong.

Luong (chu du an 08/12, anh tests/fixtures/champion/):
  0. khong phai buoc rieng (chu du an 09/12): tab "Quan quan tuan" cua Hoat dong co cham do -> notify.hub goi
     from_tab() -> "Vao lich thi dau" -> tab duoi co chu "cuoc"
  1. popup "Cuoc cua toi": bam "Dat cuoc" duoi "Goi y cuoc" (ke ca khi da co cuoc khac dang cho)
  2. man tran ("Giai doan cuoc", Phe Cong / Phe thu): bam "Dat cuoc"
  3. hop "Cuoc va dat cuoc": doc % hai ben (thanh do-xanh), KEO thanh truot HET ve ben % CAO HON, kiem nut keo nam o
     dau do va so diem ben do > 0 (moi tran co tran rieng, vd 1000/9000 so huu), roi bam "Dat cuoc".
An toan: chi nut co chu "cuoc" (khong co dau hieu tra phi - buttons.is_danger); khong thay chu "So huu" (tien su kien)
thi KHONG dat; khong bao gio nut "+" / kim cuong / mua them. Ham quyet dinh la ham thuan (test offline).
"""
import logging
import re
import time

import cv2
import numpy as np

from bot import badges, buttons, ocr

log = logging.getLogger("aow")

BET_RX = r"\bcu[oa][a-z]?\b"              # "Dat cuoc" (OCR hay hong chu "Dat" / chu cuoi)
TITLE_MY = (140, 105, 260, 55)             # "Cuoc cua toi"
TITLE_STAGE = (100, 125, 340, 40)          # "Giai doan cuoc  hh:mm:ss"
MAX_DRAGS = 3
MAX_BETS = 30              # tran an toan 1 lan vao; dung that khi het cham do / het diem
RETRY_MIN = 60             # 09/12: vao ma khong dat duoc tran nao -> N phut sau moi vao lai (champion.retry_min)
END_MIN_DX = 80                            # nut keo cach tam >= px nay = da o dau thanh truot
AMOUNT_DX, AMOUNT_W = (-190, 138), 52      # so diem hai dau: lech x so voi tam nut keo luc chua keo
SUGGEST_Y = 0.7                            # "Goi y cuoc" o 30% duoi popup "Cuoc cua toi"
COUNTDOWN_ROI = (40, 270, 100, 30)         # "13:13:10  Se mo tran dau sau" o dau tab Quan quan tuan
MAX_COUNTDOWN = 48 * 3600                  # lon hon = doc sai
SKIP = -1                                  # from_tab: dung dung toi tab nay (cham do cua game khong tat)
SCHEDULE_TABS = 5                          # so tab duoi man lich thi dau
SCHEDULE_LABEL = (925, 30)                 # (y, cao) dong CHU cua tab duoi (cao hon thi lan icon: "ko cua toi")


# ---------------- ham thuan ----------------
def _norm(s):
    return buttons._norm(s)


def pick_side(left_pct, right_pct):
    """% hai ben -> 'left' | 'right' | None (khong doc duoc / bang nhau -> khong dat)."""
    if left_pct is None or right_pct is None or left_pct == right_pct:
        return None
    return "left" if left_pct > right_pct else "right"


def bar_split(img, roi=None):
    """Thanh ty le cuoc (do ben trai, xanh duong ben phai): do rong doan do / (do + xanh) -> (left%, right%) | None."""
    if roi:
        x, y, w, h = roi
        img = img[y:y + h, x:x + w]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    red = (((H <= 6) | (H >= 172)) & (S >= 150) & (V >= 90))
    blue = ((H >= 100) & (H <= 125) & (S >= 150) & (V >= 90))
    both = (red | blue).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(both, cv2.MORPH_CLOSE, np.ones((3, 9), np.uint8)))
    best = None
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w >= 100 and 6 <= h <= 30 and w / h >= 8 and a >= 0.7 * w * h and (best is None or w > best[2]):
            best = (x, y, w, h)
    if best is None:
        return None
    x, y, w, h = best
    rc = int((red[y:y + h, x:x + w].sum(axis=0) >= h // 2).sum())     # so cot "do" / "xanh" trong thanh
    bc = int((blue[y:y + h, x:x + w].sum(axis=0) >= h // 2).sum())
    if rc + bc < 0.9 * w or rc + bc == 0:
        return None
    left = round(100.0 * rc / (rc + bc))
    return left, 100 - left


def handle_center(img, roi=None):
    """Nut keo hinh luc giac xanh ngoc cua thanh truot ('Dat cuoc' nho): khoi ~40 px gan vuong (nut 'Dat cuoc' rong >> 60,
    nut '+' < 32). -> (x, y) | None."""
    ox, oy = 0, 0
    if roi:
        x, y, w, h = roi
        img, ox, oy = img[y:y + h, x:x + w], x, y
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 80) & (hsv[..., 0] <= 100) & (hsv[..., 1] >= 110) & (hsv[..., 2] >= 110)).astype(np.uint8)
    n, _, st, cent = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)))
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 34 <= w <= 60 and 34 <= h <= 60 and 0.75 <= w / h <= 1.35 and a >= 0.4 * w * h:
            return int(cent[i][0]) + ox, int(cent[i][1]) + oy
    return None


def drag_plan(side, handle, width=540):
    """Keo nut truot HET ve phia `side` (tha ngoai mep: thanh truot kep ve cuc). -> (x1, y1, x2, y2) | None.
    Toa do kep 0..width-1 (device.clamp_xy cung kep)."""
    if side not in ("left", "right") or not handle:
        return None
    x, y = handle
    return x, y, (2 if side == "left" else width - 3), y


def parse_amounts(text):
    """'20000 0' -> [20000, 0] (so tien hai dau thanh truot)."""
    return [int(t) for t in re.findall(r"\d+", text or "")]


def verified(side, start_x, handle_x, amount, owned):
    """Sau khi keo: nut keo nam o dau ben `side` va so diem ben do trong 1..So huu (tran moi tran < So huu)."""
    if side not in ("left", "right") or None in (start_x, handle_x, amount, owned):
        return False
    moved = start_x - handle_x if side == "left" else handle_x - start_x
    return moved >= END_MIN_DX and 0 < amount <= owned


def amount_roi(side, start_x, y):
    """O chua so diem ben `side` (cung hang thanh truot)."""
    x = start_x + AMOUNT_DX[0 if side == "left" else 1]
    return max(0, x), max(0, y - 16), AMOUNT_W, 32


def is_bet_text(text):
    t = _norm(text)
    return bool(re.search(BET_RX, t)) and not buttons.is_danger(t)


def bet_buttons(img, roi=None):
    """Nut co chu '...cuoc' (khong dau hieu tra phi), duoi len tren: nut LOW NHAT = nut dat cuoc chinh cua man."""
    out = [b for b in buttons.find(img, roi=roi)
           if is_bet_text(ocr.text(img, (b.x - b.w // 2, b.y - b.h // 2, b.w, b.h), vi=True))]
    return sorted(out, key=lambda b: -b.y)


def schedule_button(img):
    """Nut 'Vao lich thi dau' o day tab Quan quan tuan -> Button | None."""
    for b in buttons.find(img, roi=(0, 820, 540, 120)):
        t = _norm(ocr.text(img, (b.x - b.w // 2, b.y - b.h // 2, b.w, b.h), vi=True))
        if "thi d" in t and not buttons.is_danger(t):
            return b
    return None


def countdown(img):
    """Dong ho "Se mo tran dau sau hh:mm:ss" -> giay | None."""
    s = ocr.seconds(ocr.text(img, COUNTDOWN_ROI, "0123456789:"))
    return s if s and s <= MAX_COUNTDOWN else None


def skipping(ctx):
    """Da xu ly cuoc cua dot nay, chua toi gio mo tran."""
    m = getattr(ctx, "mem", None)
    return bool(m) and time.time() < float(m.fact(ctx.dev.idx, "champion_until") or 0)


def has_owned_label(text):
    return "huu" in _norm(text)


# ---------------- thiet bi ----------------
def _txt(ctx, img, roi):
    return _norm(ocr.text(img, roi, scale=3, psm=7, vi=True))


def screen_of(ctx, img):
    """'my_bets' (Cuoc cua toi) | 'schedule' (lich thi dau) | 'stage' (man tran) | 'dialog' (Cuoc va dat cuoc) | None."""
    if "cuoc cua" in _txt(ctx, img, TITLE_MY):
        return "my_bets"
    if my_bets_tab(ctx, img):                  # truoc 'stage': man lich cung co dong "Giai doan cuoc"
        return "schedule"
    if "doan cuoc" in _txt(ctx, img, TITLE_STAGE):
        return "stage"
    if handle_center(img) and bar_split(img) and bet_buttons(img):
        return "dialog"
    return None


def owned_amount(ctx, img, handle_y):
    """'So huu N' nam duoi thanh truot ~ +85 px."""
    roi = (150, min(900, handle_y + 68), 240, 34)
    t = ocr.text(img, roi, scale=3, psm=7, vi=True)
    n = parse_amounts(t)
    return n[-1] if n and has_owned_label(t) else None     # khong thay chu "So huu" -> khong dat (khong biet loai tien)


def _bet_dialog(ctx):
    img = ctx.shot()
    pct = bar_split(img)
    h = handle_center(img)
    side = pick_side(*pct) if pct else None
    if side is None or h is None:
        log.info("Quan quan: khong doc duoc ty le cuoc (%s) / nut keo (%s) - khong dat", pct, h)
        ctx.save_debug("champion_dialog")
        return 0
    owned = owned_amount(ctx, img, h[1])
    if owned is None or owned <= 0:
        log.info("Quan quan: khong doc duoc 'So huu' - khong dat (khong dung kim cuong)")
        return 0
    start_x, ok, amount = h[0], False, None
    for k in range(MAX_DRAGS):
        x1, y1, x2, y2 = drag_plan(side, h)
        ctx.dev.swipe(x1, y1, x2, y2, ms=700)
        time.sleep(0.8)
        img = ctx.shot()
        now = handle_center(img)
        n = parse_amounts(ocr.text(img, amount_roi(side, start_x, y1), "0123456789", scale=3, psm=7))
        amount = n[0] if n else None
        if now and verified(side, start_x, now[0], amount, owned):
            ok = True
            break
        log.info("Quan quan: keo lan %d chua het (nut %s, so diem %s, so huu %s)", k + 1, now, amount, owned)
        h = now or h
    if not ok:
        log.info("Quan quan: keo khong het ve ben %s - huy, khong dat", side)
        ctx.save_debug("champion_drag")
        return 0
    btns = bet_buttons(img)
    if not btns:
        ctx.save_debug("champion_dialog")
        return 0
    b = btns[0]
    ctx.tap(b.x, b.y, wait=2.0)
    if screen_of(ctx, ctx.shot()) == "dialog":
        log.info("Quan quan: bam 'Dat cuoc' ma hop van mo - dung")
        ctx.save_debug("champion_confirm")
        return 0
    log.info("Quan quan: dat cuoc %d (so huu %d) ben %s (%s%%)", amount, owned, side,
             pct[0] if side == "left" else pct[1])
    return 1


def bet_dot(img, tab):
    """Cham do goc tren-phai tab "Cuoc cua toi" (tab = diem cham). Con cham = con tran phai dat."""
    x = tab[0]
    return bool(badges.red_dots(img, (x + 20, 872, 45, 45)))


def handle(ctx, max_bets=MAX_BETS):
    """Dang o 1 trong 3 man cuoc -> dat ("Goi y cuoc") TOI KHI tab "Cuoc cua toi" het cham do (chu du an 08/12) hoac
    het diem. max_bets chi la tran an toan.
    -> so tran da dat."""
    done, just_bet, tab_taps = 0, False, 0
    ctx._champion_done = False      # True = dot nay khong con gi de cuoc (het cham do / het diem / het goi y)
    # moi tran 5 man: lich -> cuoc cua toi -> tran -> hop cuoc -> tran (quay ra); 4n+2 cu chi dat 4/5 (#0 08/12)
    for _ in range(6 * max_bets + 4):
        img = ctx.shot()
        scr = screen_of(ctx, img)
        if scr == "my_bets":
            just_bet = False
            owned = _txt(ctx, img, (150, 155, 240, 34))
            if not has_owned_label(owned):
                break
            if parse_amounts(owned)[-1:] == [0]:
                log.info("Quan quan: het diem su kien")
                ctx._champion_done = True
                break
            btns = bet_buttons(img, roi=(0, int(img.shape[0] * SUGGEST_Y), img.shape[1], int(img.shape[0] * 0.22)))
            if not btns:
                log.info("Quan quan: khong con goi y cuoc")
                ctx._champion_done = True
                break
            ctx.tap(btns[0].x, btns[0].y, wait=2.0)
        elif scr == "schedule":
            just_bet = False
            tab = my_bets_tab(ctx, img)
            if tab and not bet_dot(img, tab):
                log.info("Quan quan: het cham do - xong (%d tran lan nay)", done)
                ctx._champion_done = True
                break
            if tab_taps <= done and tap_my_bets(ctx, img):     # 1 lan mo "Cuoc cua toi" cho moi tran
                tab_taps += 1
                continue
            btns = bet_buttons(img) if not done else []       # tab khong mo duoc -> nut "Dat cuoc" tren so do
            if not btns:
                break
            ctx.tap(btns[0].x, btns[0].y, wait=2.0)
        elif scr == "stage":
            if just_bet:                       # vua dat xong tran nay -> quay ra, khong dat lai
                ctx.back_out(1)
                continue
            btns = bet_buttons(img)
            if not btns:
                break
            ctx.tap(btns[0].x, btns[0].y, wait=2.0)
        elif scr == "dialog":
            if not _bet_dialog(ctx):
                break
            done, just_bet = done + 1, True
            if done >= max_bets:
                break
        elif just_bet:                          # dat xong popup dong (chay that 08/12 chi dat 1 tran) -> mo lai
            ctx.save_debug("champion_after_bet")
            just_bet = False
            if not tap_my_bets(ctx, img):
                break
        else:
            break
    return done


def my_bets_tab(ctx, img):
    """Man lich thi dau: diem cham tab duoi "Cuoc cua toi" -> (x, y) | None."""
    if img.shape[0] < 940:                     # anh cat / man khac co
        return None
    w = img.shape[1] // SCHEDULE_TABS
    y, h = SCHEDULE_LABEL
    for i in range(SCHEDULE_TABS):
        if "cuoc cua" in _txt(ctx, img, (i * w, y, w, h)):
            return i * w + w // 2, 915
    return None


def tap_my_bets(ctx, img):
    p = my_bets_tab(ctx, img)
    if p:
        ctx.tap(p[0], p[1], wait=2.0)
    return bool(p)


def from_tab(ctx):
    """Dang o 1 tab cua "Hoat dong tro choi". Tab co nut "Vao lich thi dau" -> vao, cuoc toi khi het cham do, quay lai
    trung tam. -> so tran da dat | None (khong phai tab cuoc / dang tat modules.champion)."""
    if not ctx.cfg.get("modules", {}).get("champion", True):
        return None
    img = ctx.shot()
    go = schedule_button(img)
    if not go:
        return None
    if skipping(ctx):               # 23/12 chu du an: cuoc xong game van de cham do -> bo qua toi gio mo tran
        log.info("Quan quan: da cuoc dot nay - bo qua toi gio mo tran")
        return SKIP
    wait = countdown(img)
    m, idx = getattr(ctx, "mem", None), ctx.dev.idx
    wait_min = float(ctx.cfg.get("champion", {}).get("retry_min", RETRY_MIN))
    if m and wait_min > 0 and time.time() - float(m.fact(idx, "champion_none_at") or 0) < wait_min * 60:
        return SKIP                 # 09/12: lan truoc khong dat duoc tran nao -> khong vao lai (217 lan keo hong / 2 ngay)
    ctx.tap(go.x, go.y, wait=2.5)
    n = 0
    if screen_of(ctx, ctx.shot()):
        n = handle(ctx, int(ctx.cfg.get("champion", {}).get("max_bets", MAX_BETS)))
    else:
        log.info("Quan quan: khong nhan ra man lich thi dau - luu anh")
        ctx.save_debug("champion_schedule")
    if m:
        m.set_fact(idx, "champion_none_at", None if n else time.time())
        if wait and getattr(ctx, "_champion_done", False):
            m.set_fact(idx, "champion_until", time.time() + wait)
            m.set_fact(idx, "champion_none_at", None)
            log.info("Quan quan: tran mo sau %d phut - toi do moi vao lai", wait // 60)
    for _ in range(4):
        if ctx.is_home() or schedule_button(ctx.shot()):
            break
        ctx.back_out(1)
    return n
