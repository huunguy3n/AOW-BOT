"""Huan luyen linh qua bang "Doi ngu huan luyen" (khong can tim nha linh tren ban do).

Luong (giao dien that, man 540x960):
  icon train/queue_icon (goc trai, "0/1") -> bang liet ke nha linh; nha nao NHAN ROI co nut "Den"
  -> cham "Den" -> vao thang man huan luyen -> chon cap linh cao nhat da mo khoa (the cap I..IV
  o vi tri co dinh) -> thanh so luong mac dinh da toi da -> bam "Huan luyen" (nut PHAI).

KHONG BAO GIO bam "Huan luyen ngay" (nut trai, ton kim cuong).
Cap bi khoa: man hinh hien "Khi Xuong ... dat cap N se mo khoa" va KHONG co nut Huan luyen
-> bot thu cap thap hon.
"""
import logging
import time

from bot import ocr, queues, resources, tplneed

log = logging.getLogger("aow")
TPL_MAX = "train/btn_max"          # nut "Toi da" canh thanh so luong (chu du an chup tren #1 - P2)
MAX_ROI = (0, 560, 540, 330)       # vung tim nut toi da (nua duoi man huan luyen)
NORES_FACT = "train_nores"         # {"until": epoch, "n": k}: lan truoc thieu tai nguyen -> khong mo lai toi moc


def open_queue(ctx):
    ctx.ensure_city()
    # th 0,7: so "0/3" doi thanh "1/3" sau khi luyen -> diem khop tut 0,89 -> 0,82 (sat nguong, #0 2026-11-22) nen lan 2/3 'khong thay';
    # cho khac < 0,45 nen nguong thap an toan
    if not ctx.tap_tpl("train/queue_icon", wait=1.5, th=0.7, roi=(0, 90, 120, 320)):
        log.info("Khong thay icon doi ngu huan luyen")
        return False
    return True


OWNED_ROI = (104, 226, 80, 24)  # "So huu: 1,180" cua cap dang chon


def limits(ctx, tc):
    """(cap thap nhat duoc luyen, so T3 muc tieu hoac None)."""
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    low = tc.get("min_tier", 1)
    hq, cap = st.get("hq_level"), ctx.cfg.get("build", {}).get("hq_max_level", 22)
    if hq and hq >= cap:
        low = max(low, tc.get("tier", 3))  # nha chinh da toi gioi han -> chi luyen cap muc tieu (T3)
    target = None
    if tc.get("only_for_gather"):
        marches = st.get("march_total") or 1
        target = marches * tc.get("troops_per_march", 1200)
    return low, target


def pick_tier(ctx, tc, low):
    """Cham the cap tu cao xuong thap, tra ve cap dau tien co nut Huan luyen."""
    xs = tc.get("card_x", [100, 205, 308, 410])
    y = tc.get("card_y", 695)
    top = min(tc.get("tier", 3), len(xs))
    for tier in range(top, low - 1, -1):
        ctx.tap(xs[tier - 1], y, wait=1.0)
        if ctx.find("train/btn_train"):
            return tier
    return None


TIER_ROI = (20, 170, 160, 60)   # tieu de "Quan linh bac 9" (chu 'bac N') cua cap dang chon


def read_tier(ctx):
    """Cap dang chon doc tu tieu de 'bac N' (1..12) hoac None."""
    try:
        v = ocr.amount(ocr.text(ctx.shot(), TIER_ROI, "0123456789"))
    except Exception as e:
        log.debug("train read_tier: %s", e)
        return None
    return int(v) if v and 1 <= v <= 12 else None


def pick_tier_auto(ctx, tc, low):
    """Chu du an 13/12: dat cap thi game tu FOCUS bac linh cao nhat mo khoa khi vao man huan luyen -> KHONG chon the,
    khong cham gi: chi doc cap tu tieu de 'bac N' va nut Huan luyen. Chi T3 (auto_tier false) moi can tim bang keo/cham
    (pick_tier). Doc cap khong ra -> log canh bao, coi nhu cap muc tieu. Tra cap hoac None."""
    if not ctx.find("train/btn_train"):
        log.info("Huan luyen: bac linh dang focus khong co nut Huan luyen")
        return None
    tier = read_tier(ctx)
    if tier is None:
        log.warning("Huan luyen: khong doc duoc cap tu tieu de - coi la T%d", tc.get("tier", 3))
        tier = tc.get("tier", 3)
    if tier < low:
        log.info("Huan luyen: cap dang focus T%d < T%d toi thieu", tier, low)
        return None
    return tier


T3_FACT = "train_t3_full"      # {"at": epoch}: T3 da du quan -> bo qua buoc keo/cham tim T3 trong t3_recheck_min phut


def t3_full_recent(ctx, tc):
    m = getattr(ctx, "mem", None)
    v = m.fact(ctx.dev.idx, T3_FACT) if m else None
    try:
        return time.time() - float((v or {}).get("at") or 0) < tc.get("t3_recheck_min", 20) * 60
    except (TypeError, ValueError, AttributeError):
        return False


def note_t3_full(ctx, flag):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, T3_FACT, {"at": time.time()} if flag else None)


def select_t3(ctx, tc):
    """Keo hang the ve dau (I..IV) roi cham the cap 3; kiem lai nut Huan luyen + cap doc tu tieu de. True neu dung T3."""
    xs = tc.get("card_x", [100, 205, 308, 410])
    y = tc.get("card_y", 695)
    for _ in range(2):
        ctx.dev.swipe(xs[0] - 40, y, xs[-1] + 40, y, 400)
        time.sleep(0.6)
    ctx.tap(xs[2], y, wait=1.0)
    return bool(ctx.find("train/btn_train")) and read_tier(ctx) == 3


def pick_auto(ctx, tc, low, target):
    """T3 quan trong nhat (chu du an 13/12): luon luyen T3 toi du marches x troops_per_march; T3 du roi moi luyen bac
    dang focus (cao nhat mo khoa) cung toi so do. Tra cap, None (khong luyen duoc) hoac 't3_full' (T3 vua du -> vao lai
    man huan luyen de game focus lai bac cao nhat)."""
    focus = pick_tier_auto(ctx, tc, low)
    t3 = tc.get("tier", 3)
    if not focus or focus == t3 or not target or t3_full_recent(ctx, tc):
        return focus
    if not select_t3(ctx, tc):
        log.info("Huan luyen: khong chon duoc T%d (keo/cham) - bo qua T%d lan nay", t3, t3)
        note_t3_full(ctx, True)
        return "t3_full"
    owned = ocr.amount(ocr.text(ctx.shot(), OWNED_ROI, "0123456789,"))
    if owned is not None and owned >= target:
        log.info("T%d da du: co %d >= %d - chuyen sang bac cao nhat", t3, owned, target)
        note_t3_full(ctx, True)
        return "t3_full"
    log.info("T%d chua du (%s / %d) - luyen T%d truoc", t3, owned, target, t3)
    return t3


def train_once(ctx, tc):
    """Huan luyen o 1 nha linh dang ranh. Tra ve True neu da bam Huan luyen."""
    if not open_queue(ctx):
        return False
    if not ctx.tap_tpl("train/btn_goto", wait=2.0):
        log.info("Khong con nha linh nao nhan roi")
        ctx.close_popups(2)
        return False
    if not ctx.wait_for("common/btn_back", timeout=4):
        log.info("Khong vao duoc man huan luyen")
        ctx.save_debug("train_no_panel")
        return False
    low, target = limits(ctx, tc)
    auto = bool(tc.get("auto_tier", False))
    tier = pick_auto(ctx, tc, low, target) if auto else pick_tier(ctx, tc, low)
    if tier == "t3_full":
        return "t3_full"
    if not tier:
        log.warning("Khong co cap linh nao mo khoa trong khoang T%d..T%d", low, tc.get("tier", 3))
        return False
    if target and (auto or tier == tc.get("tier", 3)):
        owned = ocr.amount(ocr.text(ctx._img, OWNED_ROI, "0123456789,"))
        if owned is not None and owned >= target:
            log.info("Da du T%d: co %d >= %d (doi x linh moi doi) - khong luyen them", tier, owned, target)
            return False
    use_max(ctx, tc)
    ctx.tap_tpl("train/btn_train", wait=1.5)
    # P13l: popup "Thieu tai nguyen" -> bo sung bang goi trong tui ("Dung") roi bam Huan luyen lai; khong kim cuong
    resources.retry(ctx, lambda: ctx.tap_tpl("train/btn_train", wait=1.5))
    if not started(ctx):
        log.info("Thieu tai nguyen huan luyen T%d (nut Huan luyen van con / hop thoai thieu)", tier)
        ctx.close_popups(2)          # chi nut X/Dong - KHONG bam 'Dung vat pham' / mua bang kim cuong
        note_nores(ctx, tc)
        return "no_res"
    if auto and tier == tc.get("tier", 3):
        note_t3_full(ctx, False)     # vua luyen them T3 -> lan sau kiem lai
    if not auto and tier < tc.get("tier", 3):
        log.info("Da huan luyen T%d (T%d chua mo khoa)", tier, tc.get("tier", 3))
    else:
        log.info("Da huan luyen T%d", tier)
    return True


def use_max(ctx, tc):
    """P2: bam nut 'Toi da' (train/btn_max) truoc khi Huan luyen. MAC DINH TAT (chu du an 2026-11-23: thanh so luong
    mac dinh da toi da - anh #1 03_train_after_goto, khong co nut MAX) -> khong can anh mau. Bat use_max_button ma
    thieu anh mau -> log 'thieu anh mau train/btn_max', giu so mac dinh - khong bam mo vao thanh truot."""
    if not tc.get("use_max_button", False):
        return False
    if not tplneed.has(ctx.v, TPL_MAX, "giu so luong mac dinh"):
        return False
    if ctx.tap_tpl(TPL_MAX, wait=0.6, th=0.85, roi=MAX_ROI):
        return True
    log.info("Huan luyen: co anh mau %s nhung khong thay nut tren man - giu so luong mac dinh", TPL_MAX)
    return False


def started(ctx):
    """Sau khi bam 'Huan luyen': da bat dau? Hop thoai thieu tai nguyen (neu co anh mau) hoac nut 'Huan luyen' van con
    -> chua bat dau."""
    for i in range(2):                   # nut con thi nhin lai 1 lan (man co the dang chuyen)
        img = ctx.shot()
        if ctx.v.has("common/msg_insufficient") and ctx.v.find(img, "common/msg_insufficient", th=0.8):
            return False
        if not ctx.v.find(img, "train/btn_train"):          # cung cach tim nhu luc bam
            return True
        if not i:
            time.sleep(1.2)
    return False


def nores_until(ctx):
    m = getattr(ctx, "mem", None)
    v = m.fact(ctx.dev.idx, NORES_FACT) if m else None
    try:
        t = float((v or {}).get("until") or 0)
    except (TypeError, ValueError, AttributeError):
        return None
    return t if t > time.time() else None


def note_nores(ctx, tc):
    m = getattr(ctx, "mem", None)
    if not m:
        return
    from bot.modules import research
    e = research.note_nores(m.fact(ctx.dev.idx, NORES_FACT), time.time(), tc.get("nores_backoff_min", 30),
                            tc.get("nores_cap_h", 4))
    m.set_fact(ctx.dev.idx, NORES_FACT, e)


def queue_full(ctx):
    """Doc nhanh icon huan luyen cot trai (anh chu so, ~ms): 'x/y' voi x >= y -> moi nha linh dang luyen. None = khong
    doc duoc (van mo bang nhu cu)."""
    try:
        img = ctx.shot()
        p = ctx.v.find(img, "train/queue_icon", th=0.7, roi=queues.COLUMN)
        if not p:
            return None
        q = queues.resolve(queues.read_glyphs(img, p[0], p[1]), queues.has_dot(img, p[0], p[1]))
        return None if not q else q[0] >= q[1]
    except Exception as e:      # doc hang cho khong duoc lam hong buoc
        log.debug("train queue_full: %s", e)
        return None


def run(ctx):
    tc = ctx.cfg["train"]
    n = 0
    nr = nores_until(ctx)
    if nr:
        log.info("Huan luyen: lan truoc thieu tai nguyen - bo toi %s", time.strftime("%H:%M", time.localtime(nr)))
        return 0
    ctx.ensure_city()
    if queue_full(ctx):
        log.info("Huan luyen: moi nha linh dang luyen (icon cot trai x/x) - bo qua")
        return 0
    for _ in range(tc.get("max_queues", 4) + 1):  # moi lan 1 nha linh; het nha ranh thi dung (+1: lan 't3_full' khong tinh)
        try:
            ok = train_once(ctx, tc)
        finally:
            ctx.back_out()
        if ok == "t3_full":
            continue
        if ok is not True:
            break
        n += 1
        if tc.get("auto_tier") and n >= tc.get("max_queues", 4):
            break
    if n:
        m = getattr(ctx, "mem", None)
        if m and m.fact(ctx.dev.idx, NORES_FACT):
            m.set_fact(ctx.dev.idx, NORES_FACT, None)
    ctx.ensure_city()
    ctx.help_and_free(use_help=tc.get("use_help", True), use_free=tc.get("use_free_speedup", True))
    return n
