"""Hut tai nguyen (chu du an 28/12/2026): truoc khi gui quan di, doi HET kim cuong + goi trong tui cua farm ra tai nguyen.

  1. Tui > Tai nguyen: dung het vat pham Kim cuong; Tui > Khac: "Ruong Chon Tai Nguyen" -> chon Thuc pham.
  2. VIP > Tiem > Tiem VIP: mua Thuc pham, Kim loai, Hop kim toi het gioi han tuan / het kim cuong (3.333 / kim cuong).
  3. Man "Tai nguyen" (bang Thuc pham > Dung dao cu, chu du an 28/12): dung het moi goi, ke ca goi vua mua.
  4. Con du kim cuong: man "Tai nguyen" (bam bieu tuong tai nguyen > Dung dao cu) mua loai DANG IT NHAT trong kim loai /
     thuc pham / hop kim x20 (2.000 / kim cuong): goi 100K, keo thanh so luong het co, mua 1 lan; con le thi goi nho hon.

Noi DUY NHAT ngoai khien duoc tieu kim cuong (ADR-0008); chi siphon.run goi, khong bao gio cho tai khoan chinh. Moi lan mua:
tieu de bang phai dung loai tai nguyen, gia khong do (do = khong du kim cuong). KHONG bam "Mua o Tiem" cua bang Thuc pham
(ra man goi nap tien that).
"""
import logging
import re
import time

import cv2

from bot import ocr, pay_popup, resources
from bot.ctx import no_break

log = logging.getLogger("aow")

PER_GEM = 2000                                  # tai nguyen / kim cuong o man "Tai nguyen" (hop kim: 100, x20)
ALLOY_X = 20                                    # chu du an: hop kim he so 20
KINDS = {"food": ("Thuc pham", re.compile(r"th.{1,3}\s*ph.m", re.I)),
         "metal": ("Kim loai", re.compile(r"k.m\s*lo.{1,2}", re.I)),
         "alloy": ("Hop kim", re.compile(r"h.p\s*k.m", re.I))}
GEM_RX = re.compile(r"k.m\s*c.{2,4}ng", re.I)
CHEST_RX = re.compile(r"ch.n\s*t.i\s*ng", re.I)
RES_TAB = {"metal": 55, "food": 162, "alloy": 378}      # tab man "Tai nguyen", y = 90; so ton kho ngay duoi
SHOP = (("food", 105, 72), ("metal", 269, 77), ("alloy", 435, 85))      # (loai, x nut gia, nut gia duoi tam hinh)

BAG = (495, 920)
BAG_TABS = {"other": (57, 82), "res": (163, 82)}
GRID_X, GRID_Y, GRID_DY, GRID_ROWS = (65, 167, 269, 372, 474), 175, 101, 6
USE_DY, NAME_DY = 165, 54                       # nut "Dung" / dong ten vat pham so voi tam o vua cham
VIP_LABEL, SHOP_ICON, SHOP_TAB = (98, 42), (475, 105), (55, 120)

# bang mua (Tiem VIP va man Tai nguyen giong nhau)
ALLOY_HQ = 13                                   # game: nha chinh duoi 13 "chua dung duoc hop kim"
CONFIRM = (270, 583)                            # hop hoi lai "Ban muon mua ... x 200?" -> "Xac nhan"
BUY, MINUS, PLUS, CLOSE = (269, 673), (118, 508), (429, 508), (489, 267)
KNOB_X, END_X = 157, 402
TITLE_ROI, QTY_ROI, PRICE_ROI = (110, 252, 320, 30), (225, 558, 90, 20), (262, 658, 60, 32)
CHEST_Y = (275, 355, 435, 515)                  # 4 dong chon cua "Ruong Chon Tai Nguyen"
PRICES = (5, 25, 50, 125, 250, 500, 1250, 2500)    # gia cac goi o man "Tai nguyen"; OCR ra so khac = doc sai, bo hang do
PACKS = (50, 25, 5)                             # 100K, 50K, 10K (hop kim: 5K, 2,5K, 500)
NUM = "0123456789.,"


# ---------- ham thuan ----------
def weight(kind, n):
    return n * ALLOY_X if kind == "alloy" else n


def least(stock):
    """{loai: ton kho} -> loai dang it nhat (hop kim x20)."""
    return min(stock, key=lambda k: weight(k, stock[k]))


def pick_pack(prices, broke):
    """[gia tung hang] -> goi se mua: goi 100K (50 kim cuong) keo thanh het co (chu du an 28/12); con le thi goi nho hon.
    `broke` = gia nho nhat da biet khong du tien."""
    ok = [p for p in prices if p < broke]
    return next((p for p in PACKS if p in ok), min(ok) if ok else None)


def gem_rows(img):
    """Man "Tai nguyen" -> {gia: y nut kim cuong}. Nut "Dung" xanh dam (goi dang co) khong tinh."""
    hsv = cv2.cvtColor(img[170:, 411:421], cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= 70) & (hsv[..., 0] <= 91) & (hsv[..., 1] > 150) & (hsv[..., 2] > 70)
    on, out, start = m.mean(1) > 0.6, {}, None
    for y, v in enumerate(list(on) + [False]):
        if v and start is None:
            start = y
        elif not v and start is not None:
            if 25 <= y - start <= 45:
                c = 170 + (start + y) // 2
                for roi in ((450, c - 16, 66, 32), (464, c - 15, 53, 30), (456, c - 13, 60, 26)):
                    p = ocr.amount(ocr.text(img, roi, NUM, scale=3))
                    if p in PRICES:
                        out[int(p)] = c
                        break
            start = None
    return out


def price_red(img):
    """Gia tren nut mua mau DO = khong du kim cuong."""
    x, y, w, h = 225, 655, 100, 37
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] > 150) & (hsv[..., 2] > 110)
    return int(red.sum()) >= 20                     # "5" do: 46 diem; gia thuong: 0


def dialog_kind(img):
    """Bang mua dang mo cua loai nao -> 'food' | 'metal' | 'alloy' | None (khong phai bang mua / loai khac)."""
    if not resources.is_teal(img, 215, 673):
        return None
    t = ocr.text(img, TITLE_ROI, vi=True)
    return next((k for k, (_, rx) in KINDS.items() if rx.search(t)), None)


def asks_again(img):
    """Hop hoi lai sau nut gia: "Chi huy truong, ban muon mua 10K thuc pham x 200?" + nut "Xac nhan" xanh dam."""
    return resources.is_blue(img, 205, CONFIRM[1]) and bool(
        re.search(r"mu.n\s*mua", ocr.text(img, (60, 420, 420, 40), vi=True), re.I))


def quantity(img):
    return ocr.amount(ocr.text(img, QTY_ROI, NUM, scale=3, psm=7))


def price(img):
    return ocr.amount(ocr.text(img, PRICE_ROI, NUM, scale=3, psm=7))


def filled(img, x, y):
    """O tui (tam x, y) co vat pham? O trong = nen phang."""
    return float(img[y - 30:y + 30, x - 30:x + 30].std()) > 15


def cells(img):
    return [(x, GRID_Y + GRID_DY * r) for r in range(GRID_ROWS + 1) for x in GRID_X if filled(img, x, GRID_Y + GRID_DY * r)]


# ---------- tui ----------
def _bag(ctx, tab):
    """Mo tui, tab `tab`, khong o nao dang chon (doi tab de bo chon). -> True neu dang o man "Vat pham"."""
    if "ph" not in ocr.text(ctx.shot(), (105, 10, 140, 36), vi=True).lower():
        ctx.ensure_city()
        ctx.tap(*BAG, wait=1.6)
        if "ph" not in ocr.text(ctx.shot(), (105, 10, 140, 36), vi=True).lower():
            ctx.save_debug("siphon_no_bag")
            return False
    ctx.tap(*BAG_TABS["res" if tab == "other" else "other"], wait=0.8)
    ctx.tap(*BAG_TABS[tab], wait=1.0)
    return True


def _use_cell(ctx, x, y, rx):
    """Cham o, kiem ten, "Dung" het ca chong. -> True (da dung) | False (hong) | None (khong phai vat pham can)."""
    ctx.tap(x, y, wait=0.9)
    img = ctx.shot()
    name = ocr.text(img, (25, y + NAME_DY, 400, 30), vi=True)
    if rx is not None and not rx.search(name):
        return None
    if not resources.is_blue(img, 215, y + USE_DY):
        return False
    ctx.tap(270, y + USE_DY, wait=1.2)
    if rx is CHEST_RX:
        done = _open_chest(ctx)
    else:
        from bot.modules import siphon
        big, dimg = resources._wait(ctx, resources.find_dialog, looks=3)
        if big:                                     # chong 1 cai co the dung thang, khong hien bang
            siphon._max_slider(ctx, dimg)
            big = resources.find_dialog(ctx.shot(), ctx.v) or big
            ctx.tap(big[0], big[1], wait=1.3, tpl=resources.USE_BIG)
        done = resources.find_dialog(ctx.shot(), ctx.v) is None
    ctx.dismiss_reward(1)
    log.info("Hut tai nguyen: tui - dung '%s'%s", name.strip(), "" if done else " HONG")
    return done


def _open_chest(ctx):
    """Bang "Ruong Chon Tai Nguyen": tick dong Thuc pham, keo het so luong, "Dung"."""
    img = ctx.shot()
    y = next((y for y in CHEST_Y if KINDS["food"][1].search(ocr.text(img, (90, y - 16, 300, 32), vi=True))), None)
    if y is None:
        ctx.save_debug("siphon_chest_no_food")
        ctx.tap(512, 213, wait=0.8)
        return False
    ctx.tap(300, y, wait=0.6)
    ctx.dev.swipe(118, 665, 390, 665, 600)
    time.sleep(0.6)
    img = ctx.shot()
    tick = cv2.cvtColor(img[y - 14:y + 14, 474:502], cv2.COLOR_BGR2HSV)
    if int(((tick[..., 0] > 40) & (tick[..., 0] < 80) & (tick[..., 1] > 150) & (tick[..., 2] > 120)).sum()) < 40:
        ctx.save_debug("siphon_chest_tick")
        ctx.tap(512, 213, wait=0.8)
        return False
    ctx.tap(269, 728, wait=1.5)
    return True


def use_items(ctx, tab, rx, cap=60, tpl=None):
    """Dung het vat pham hop `rx` (None = moi vat pham) trong `tab`. -> so chong da dung | None (khong mo duoc tui)."""
    n, skip = 0, 0
    for _ in range(cap):
        if not _bag(ctx, tab):
            return None if not n else n
        img = ctx.shot()
        cs = [(int(x), int(y)) for x, y, _ in ctx.v.find_all(img, tpl, th=0.75)] if tpl else cells(img)
        if tpl:                                     # tam hinh -> tam o
            cs = [(min(GRID_X, key=lambda g: abs(g - x)), GRID_Y + GRID_DY * round((y - GRID_Y) / GRID_DY)) for x, y in cs]
        if len(cs) <= skip:
            break
        r = _use_cell(ctx, *cs[skip], rx)
        if r is None and not tpl:                   # tui xep kim cuong dau tien -> gap loai khac la het
            break
        if r:
            n += 1
        else:
            skip += 1
            if skip >= 5:
                break
    return n


# ---------- mua ----------
@no_break
def _confirm(ctx, kind, src, unit=None):
    """Bang mua dang mo, so luong da dat -> kiem loai + gia roi bam. -> kim cuong da tieu | 0 (khong mua)."""
    img = ctx.shot()
    for _ in range(6):                              # thanh keo het co the qua so kim cuong 1 don vi -> bam "-"
        if not price_red(img) or (quantity(img) or 1) <= 1:
            break
        ctx.dev.tap(*MINUS)
        time.sleep(0.5)
        img = ctx.shot()
    q, p = quantity(img), price(img)
    if dialog_kind(img) != kind or price_red(img) or not q or not p:
        log.info("Hut tai nguyen: khong mua %s (so luong %s, gia %s%s)", KINDS[kind][0], q, p,
                 ", khong du kim cuong" if price_red(img) else "")
        if not price_red(img):
            ctx.save_debug("siphon_buy_unread")
        _close(ctx)
        return 0
    if unit:                                        # OCR doc "2,500" thanh 2.900 -> so sach theo gia goi da biet
        p = unit * q
    ctx.dev.tap(*BUY)
    time.sleep(1.3)
    img = ctx.shot()
    if pay_popup.find(img, ctx.v):
        log.warning("Hut tai nguyen: hien bang nap tien - dong, dung mua")
        pay_popup.dismiss(ctx, img)
        return 0
    if asks_again(img):
        ctx.dev.tap(*CONFIRM)
        time.sleep(1.3)
        img = ctx.shot()
    if asks_again(img) or dialog_kind(img) is not None:
        ctx.save_debug("siphon_buy_stuck")
        _close(ctx)
        return 0
    ctx.dismiss_reward(1)
    log.info("Hut tai nguyen: mua %s x%d het %d kim cuong (%s)", KINDS[kind][0], q, p, src)
    if getattr(ctx, "mem", None):
        ctx.mem.log_gem(ctx.dev.idx, "siphon", int(p), f"{src} {kind} x{int(q)}")
    return int(p)


def _close(ctx):
    if dialog_kind(ctx.shot()) is not None:
        ctx.dev.tap(*CLOSE)
        time.sleep(0.8)


def hq_level(ctx):
    """Cap nha chinh da biet (0 = chua biet)."""
    mem = getattr(ctx, "mem", None)
    return int((mem.fact(ctx.dev.idx, "hq_level") if mem else None) or 0)


def by_stock(stock, kinds):
    """Thu tu mua: loai dang it nhat truoc (hop kim x20); loai chua doc duoc ton kho thi sau cung."""
    return sorted(kinds, key=lambda k: weight(k, stock[k]) if stock.get(k) is not None else float("inf"))


def vip_shop(ctx):
    """Tiem VIP: thuc pham, kim loai, hop kim - moi loai toi gioi han tuan / het kim cuong. -> kim cuong da tieu."""
    ctx.ensure_city()
    stock = ocr.topbar(ctx.shot())                  # chu du an 28/12: xem kho hien tai, loai it nhat mua truoc
    at = {k: (bx, dy) for k, bx, dy in SHOP}
    ctx.tap(*VIP_LABEL, wait=1.8)
    ctx.tap(*SHOP_ICON, wait=1.8)
    if not re.search(r"ti.m", ocr.text(ctx.shot(), (100, 8, 90, 38), vi=True), re.I):
        ctx.save_debug("siphon_no_shop")
        log.warning("Hut tai nguyen: khong mo duoc Tiem VIP")
        return 0
    ctx.tap(*SHOP_TAB, wait=1.0)
    spent = 0
    for _ in range(3):                              # tiem nho vi tri cuon lan truoc
        ctx.dev.swipe(270, 350, 270, 900, 250)
        time.sleep(0.8)
    for kind in by_stock(stock, at):
        bx, dy = at[kind]
        if kind == "alloy" and hq_level(ctx) < ALLOY_HQ:
            log.info("Hut tai nguyen: nha chinh duoi %d chua dung duoc hop kim - khong mua", ALLOY_HQ)
            continue
        for _ in range(4):                          # vua mua xong: man con mo / thong bao noi che
            img = ctx.shot()
            p = ctx.v.find(img, "siphon/shop_" + kind, th=0.8)
            if p:
                break
            time.sleep(0.7)
        by = int(p[1]) + dy if p else None
        if by is None or not resources.is_teal(img, bx - 35, by):
            log.info("Hut tai nguyen: Tiem VIP khong ban %s (chua mo khoa VIP / het luot tuan)", KINDS[kind][0])
            continue
        ctx.dev.tap(bx, by)
        time.sleep(1.3)
        if dialog_kind(ctx.shot()) != kind:
            log.info("Hut tai nguyen: Tiem VIP khong ra bang mua %s", KINDS[kind][0])
            _close(ctx)
            continue
        ctx.dev.swipe(KNOB_X, PLUS[1], END_X, PLUS[1], 600)
        time.sleep(0.7)
        spent += _confirm(ctx, kind, "Tiem VIP")
    return spent


def read_stock(img, kinds):
    out = {k: ocr.short_amount(img, (RES_TAB[k] - 40, 94, 80, 20)) for k in kinds}
    return {k: v for k, v in out.items() if v is not None}


def top_up(ctx, rounds=20):
    """Man "Tai nguyen": moi vong mua loai dang it nhat (hop kim x20) toi khi het kim cuong. -> kim cuong da tieu."""
    from bot.modules import siphon
    if not siphon._open_res_screen(ctx):
        return 0
    kinds, broke, spent, fails = set(RES_TAB), 10 ** 9, 0, 0
    stock = read_stock(ctx.shot(), kinds)
    for _ in range(rounds):
        stock = {k: v for k, v in stock.items() if k in kinds}
        if not stock or fails >= 3:
            break
        kind = least(stock)
        ctx.tap(RES_TAB[kind], 90, wait=1.3)
        rows = gem_rows(ctx.shot())
        if not rows:                                # farm nha chinh thap: tab Hop kim trong
            log.info("Hut tai nguyen: man Tai nguyen khong ban %s", KINDS[kind][0])
            kinds.discard(kind)
            continue
        unit = pick_pack(list(rows), broke)
        if unit is None:                             # goi re nhat cua loai nay da khong du tien -> thu loai re hon
            kinds.discard(kind)
            continue
        ctx.dev.tap(463, rows[unit])
        time.sleep(1.2)
        img = ctx.shot()
        if dialog_kind(img) != kind:
            fails += 1
            _close(ctx)
            continue
        if price_red(img):
            broke = min(broke, unit)
            _close(ctx)
            continue
        ctx.dev.swipe(KNOB_X, PLUS[1], END_X, PLUS[1], 600)
        time.sleep(0.7)
        p = _confirm(ctx, kind, "Dung dao cu", unit)
        if not p:
            fails += 1
            continue
        fails, spent = 0, spent + p
        stock[kind] += p * PER_GEM // (ALLOY_X if kind == "alloy" else 1)
        stock.update(read_stock(ctx.shot(), kinds))
    resources._leave_list(ctx)
    ctx.ensure_city()
    return spent


def run(ctx):
    """-> {"gems": kim cuong da tieu, "bag": so chong da dung}. Loi 1 phan khong chan viec gui quan."""
    from bot.modules import siphon
    out = {"gems": 0, "bag": 0}
    if hasattr(ctx, "wd_reset"):
        ctx.wd_reset(None)                          # buoc dai (~10 phut): chi con canh man hinh dung yen

    def step(name, key, fn):
        try:
            v = fn()
            out[key] += v or 0
            return v
        except Exception as e:      # noqa: BLE001 - ctx.Stuck / UnderAttack la BaseException, van di qua
            log.warning("Hut tai nguyen: %s loi %s", name, e)
            ctx.save_debug("siphon_gems_error")
            return None

    step("dung kim cuong trong tui", "bag", lambda: use_items(ctx, "res", GEM_RX))
    step("ruong chon tai nguyen", "bag", lambda: use_items(ctx, "other", CHEST_RX, tpl="siphon/chest"))
    step("Tiem VIP", "gems", lambda: vip_shop(ctx))
    ctx.ensure_city()
    step("dung goi (Dung dao cu)", "bag", lambda: siphon.use_bag(ctx))
    step("mua bang kim cuong", "gems", lambda: top_up(ctx))
    ctx.ensure_city()
    log.info("Hut tai nguyen may #%d: da tieu %d kim cuong, dung %d chong vat pham", ctx.dev.idx, out["gems"], out["bag"])
    return out
