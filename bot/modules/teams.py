"""Tao doi (chu du an 2026-11-29, 8 anh: thanh duoi "Tao doi" -> danh sach Quan doan I..V -> "Cai dat Quan doan" ->
o tuong "+" -> bang "Tuong ra tran" (chon tuong, "Ra tran") -> o may bay "+" -> "Chon may bay chien dau" ("Chon") ->
"Doi hinh de xuat" -> "Luu" -> "Luu thiet lap doi hinh N thanh cong").

Muc dich: farm chua co doi (quan doan trong, o "Chua len tran") -> phan quan / thu thap / tinh bao xuat chinh doi yeu
hoac khong xuat duoc. Chon tuong theo BAC (mau khung the): vang (S) > tim (A) > xanh (B), cung bac thi the dung truoc
(game xep luc chien giam dan). Day la luat xep hang co the hoc them tu bang battle_ev (M2) khi du du lieu.

#1 (TK chinh) TAT buoc nay (data/settings.json): doi do chu du an tu xep.
An toan: chi bam o "+" xanh (o trong), nut theo CHU ("Ra tran", "Chon", "Doi hinh de xuat", "Luu"; buttons.with_text da
bo nut tra phi); moi man xac nhan bang tieu de OCR truoc khi bam; khong doi tuong dang co trong doi.
Toa do lay tu anh chu du an (cung ti le 540x960) -> luu 1 anh/ngay moi man (logs/inv/teams_*) de chinh lai.
"""
import logging
import re
import time

import cv2
import numpy as np

from aowbot.domain.blockers import normalize
from bot import buttons, build, ocr

log = logging.getLogger("aow")

TAB_TEAMS = (243, 935)                # nut "Tao doi" thanh duoi man thanh pho
TITLE_ROI = (100, 8, 300, 40)         # tieu de man (Tao doi / Cai dat Quan doan)
CARD_Y0, CARD_STEP = 80, 255          # the Quan doan I bat dau y~80, moi the cao ~255
CARD_SLOTS_ROI = (20, 120, 300, 820)  # cot 3 o tuong cua cac the (dau "+" xanh)
HERO_SLOTS = ((248, 152), (360, 210), (472, 152))   # 3 o tuong man "Cai dat Quan doan"
PLANE_SLOT = (110, 240)               # o may bay
PICK_ROI = (0, 380, 540, 320)         # hang the tuong trong bang "Tuong ra tran"
TIER_RANK = {"gold": 0, "purple": 1, "blue": 2}
TIER_HUE = {"gold": (12, 32), "blue": (95, 120), "purple": (125, 158)}


def green_plus(img, roi):
    """Dau "+" xanh la sang (o trong) trong roi -> [(x, y)] tam, tren -> duoi, trai -> phai."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 45) & (hsv[..., 0] <= 80) & (hsv[..., 1] >= 150) & (hsv[..., 2] >= 150)).astype(np.uint8)
    # 07/12 (anh that #5): net ngang / doc cua dau "+" tach roi (tam toi hon) -> 1 net doc 19x33 bi loai -> noi lai
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, st, cent = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 18 <= w <= 70 and 18 <= h <= 70 and 0.6 <= w / max(h, 1) <= 1.6 and a >= 0.15 * w * h:
            out.append((int(cent[i][0]) + x0, int(cent[i][1]) + y0))
    return sorted(out, key=lambda p: (p[1] // 40, p[0]))


def plus_at(img, p, r=28):
    """Co dau "+" xanh quanh diem p (o tuong / may bay trong)?"""
    x, y = p
    return bool(green_plus(img, (max(0, x - r), max(0, y - r), 2 * r, 2 * r)))


def hero_cards(img, roi=PICK_ROI):
    """The tuong trong bang "Tuong ra tran" -> [(x, y, bac)] theo MAU KHUNG the (vang / tim / xanh). Ham thuan."""
    x0, y0, w0, h0 = roi
    hsv = cv2.cvtColor(img[y0:y0 + h0, x0:x0 + w0], cv2.COLOR_BGR2HSV)
    out = []
    for tier, (lo, hi) in TIER_HUE.items():
        m = ((hsv[..., 0] >= lo) & (hsv[..., 0] <= hi) & (hsv[..., 1] >= 100) & (hsv[..., 2] >= 90)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, _, st, cent = cv2.connectedComponentsWithStats(m)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if 60 <= w <= 115 and 70 <= h <= 150 and a >= 0.3 * w * h:
                out.append((int(cent[i][0]) + x0, int(cent[i][1]) + y0, tier))
    return out


def rank_heroes(cards):
    """Xep tuong: bac vang > tim > xanh, cung bac -> trai truoc (game xep luc chien giam dan). Ham thuan."""
    return sorted(cards, key=lambda c: (TIER_RANK.get(c[2], 9), c[0]))


def _title(img):
    return normalize(ocr.text(img, TITLE_ROI, vi=True) or "")


# Chu du an 07/12: OCR 'eng' doc tieu de "Tao doi" thanh 'tao dei' (anh #4 #5 07/12) -> buoc chua chay lan nao tren
# moi farm (log "khong mo duoc man Tao doi") -> chap nhan nguyen am meo.
LIST_RX = re.compile(r"\bt\w{0,2}o\s*d\w{1,2}i\b")
SETUP_RX = re.compile(r"c\w{1,2}i\s*d\w{1,2}t\s*qu\w{1,2}n\s*d\w{1,3}n")


def is_list(t):
    """(ham thuan) Tieu de man danh sach "Tao doi"."""
    return bool(LIST_RX.search(t or ""))


def is_setup(t):
    """(ham thuan) Tieu de man "Cai dat Quan doan"."""
    return bool(SETUP_RX.search(t or ""))


def on_setup(ctx):
    """Dang o man "Cai dat Quan doan"? 27/12 (#9, #11): OCR tieu de ra rong vi nen sang -> khop anh mau truoc."""
    return bool(ctx.find("rebels/legion_title")) or is_setup(_title(ctx.shot()))


def _tap_text(ctx, rx, why, wait=1.5):
    for b in buttons.with_text(ctx.shot(), rx):
        log.info("Tao doi: bam '%s' @%d,%d (%s)", b.text, b.x, b.y, why)
        ctx.tap(b.x, b.y, wait=wait)
        return True
    return False


def pick_hero(ctx):
    """Bang "Tuong ra tran" dang mo -> chon tuong bac cao nhat -> "Ra tran". -> True neu da dua 1 tuong ra tran."""
    build.inv_capture(ctx, "teams_pick")
    cards = rank_heroes(hero_cards(ctx.shot()))
    if not cards:
        log.info("Tao doi: bang Tuong ra tran khong con tuong (hoac chua nhan ra the) - dong")
        ctx.tap_first(["common/btn_x", "common/btn_close", "common/btn_x_red"], wait=1.0)
        return False
    x, y, tier = cards[0]
    ctx.tap(x, y, wait=1.0)
    if not _tap_text(ctx, r"ra tran", f"tuong {tier} @{x},{y}"):
        ctx.tap_first(["common/btn_x", "common/btn_close", "common/btn_x_red"], wait=1.0)
        return False
    return True


def setup_legion(ctx):
    """Man "Cai dat Quan doan" dang mo -> lap o tuong trong + may bay -> Doi hinh de xuat -> Luu. -> so o da lap."""
    build.inv_capture(ctx, "teams_setup")
    n = 0
    for slot in HERO_SLOTS:
        if not plus_at(ctx.shot(), slot):
            continue
        ctx.tap(*slot, wait=1.5)
        if "ra tran" not in normalize(ocr.text(ctx.shot(), (100, 60, 340, 60)) or "") and not ctx.find("common/btn_x"):
            log.info("Tao doi: cham o tuong @%d,%d khong ra bang Tuong ra tran", *slot)
            build.inv_capture(ctx, "teams_slot_unknown")
            break
        if not pick_hero(ctx):
            break
        n += 1
    if plus_at(ctx.shot(), PLANE_SLOT):
        ctx.tap(*PLANE_SLOT, wait=1.5)
        build.inv_capture(ctx, "teams_plane")
        if _tap_text(ctx, r"\bchon\b", "may bay"):
            n += 1
        else:
            ctx.tap_first(["common/btn_x", "common/btn_close", "common/btn_x_red"], wait=1.0)
    _tap_text(ctx, r"de xuat", "doi hinh de xuat")
    saved = _tap_text(ctx, r"\bluu\b", "luu doi hinh", wait=2.0)
    log.info("Tao doi: lap %d o, %s", n, "da Luu" if saved else "KHONG thay nut Luu")
    return n if saved else 0


def legion_limit(tc, march_total):
    """(ham thuan) So quan doan can lap = so hanh quan cua may (chu du an 07/12: farm co 2 hanh quan) - lap quan doan
    khong bao gio xuat chinh chi chia tuong / linh; chua biet -> teams.max_legions."""
    cap = int(tc.get("max_legions", 5))
    return min(cap, int(march_total)) if march_total else cap


def run(ctx):
    """Lap quan doan trong, tang cap tuong trong doi, roi them linh T3 vao cho trong (bot/modules/legions.py)."""
    from bot.modules import legions
    n = fill_empty(ctx)
    n += legions.level_heroes(ctx)
    n += legions.fill_t3(ctx)
    ctx.ensure_city()
    return n


def empty_slots(img, limit, done=()):
    """O "+" cua cac the duoc phep lap: chi `limit` quan doan dau (chu du an 27/12: nha chinh < 19 chi co 2 quan doan,
    6 tuong - lap doi thu 3 chi chia mong tuong)."""
    return [p for p in green_plus(img, CARD_SLOTS_ROI)
            if (p[1] - CARD_Y0) // CARD_STEP < limit and (p[1] - CARD_Y0) // CARD_STEP not in done]


def fill_empty(ctx):
    """Mo "Tao doi" -> moi quan doan con o "+" (chua len tran) -> Cai dat Quan doan. -> so o da lap."""
    tc = ctx.cfg.get("teams", {})
    m = getattr(ctx, "mem", None)
    last = m.fact(ctx.dev.idx, "teams_checked_at") if m else None
    if last and time.time() - float(last) < float(tc.get("every_h", 12)) * 3600:
        return 0
    ctx.ensure_city()
    ctx.tap(*TAB_TEAMS, wait=2.0)
    if not is_list(_title(ctx.shot())):
        log.info("Tao doi: khong mo duoc man Tao doi (tieu de '%s')", _title(ctx._img))
        build.inv_capture(ctx, "teams_no_title")
        ctx.ensure_city()
        return 0
    build.inv_capture(ctx, "teams_list")
    total, done = 0, set()
    limit = legion_limit(tc, ctx._known_march_total() if hasattr(ctx, "_known_march_total") else None)
    for _ in range(limit):
        plus = empty_slots(ctx.shot(), limit, done)
        if not plus:
            break
        p = plus[0]
        done.add((p[1] - CARD_Y0) // CARD_STEP)
        ctx.tap(*p, wait=2.0)
        if not on_setup(ctx):
            log.info("Tao doi: cham o @%d,%d khong ra man Cai dat Quan doan", *p)
            build.inv_capture(ctx, "teams_card_unknown")
            ctx.back_out(1)
            continue
        total += setup_legion(ctx)
        for _ in range(3):                        # ve danh sach Tao doi
            if is_list(_title(ctx.shot())):
                break
            ctx.back_out(1)
    if m:
        m.set_fact(ctx.dev.idx, "teams_checked_at", time.time())
    log.info("Tao doi: xong, lap %d o", total)
    ctx.ensure_city()
    return total
