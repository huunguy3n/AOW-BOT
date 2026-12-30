"""Huan luyen linh qua bang "Doi ngu huan luyen" (khong can tim nha linh tren ban do).

Luong (giao dien that, man 540x960):
  icon train/queue_icon (goc trai, "0/1") -> bang liet ke nha linh; nha nao NHAN ROI co nut "Den"
  -> cham "Den" -> vao thang man huan luyen -> chon cap linh cao nhat da mo khoa (the cap I..IV
  o vi tri co dinh) -> thanh so luong mac dinh da toi da -> bam "Huan luyen" (nut PHAI).

KHONG BAO GIO bam "Huan luyen ngay" (nut trai, ton kim cuong).
Cap bi khoa: man hinh hien "Khi Xuong ... dat cap N se mo khoa" va KHONG co nut Huan luyen
-> bot thu cap thap hon.
Doi loai linh (chu du an 18/12): dang o man huan luyen -> cham TAB co cham do goc tren-phai (Tank / Xe tang / Quan linh),
khong thoat ra bam lai icon.
"""
import logging
import re
import time

import cv2
import numpy as np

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
        target = target_for(ctx, tc, tc.get("tier", 3))
    return low, target


def corps(st):
    """So quan doan: chu du an 23/12 - nha chinh < 19 chi co 2, tu 19 co 3; khung "Hanh quan" doc duoc nhieu hon (#1: 5)
    thi lay so do."""
    hq = st.get("hq_level")
    by_hq = 0 if not hq else (3 if hq >= 19 else 2)
    return max(st.get("march_total") or 0, by_hq) or 1


def target_for(ctx, tc, tier):
    """Chu du an 23/12 (bo gioi han T3 co dinh 1200 linh / doi): T3 tro xuong = so quan doan x suc chua quan doan chinh
    (di thu thap); T4+ = suc chua 1 quan doan chinh. Suc chua theo dung loai linh cua tab (gather.note_caps doc tren man
    quan doan); chua doc duoc -> None = khong gioi han (chu du an bo moc co dinh)."""
    want = goal(getattr(ctx, "cfg", None))
    if want and tier == want[0]:
        return want[1]
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    m = getattr(ctx, "mem", None)
    v = (m.fact(ctx.dev.idx, "legion_cap") if m else None) or {}
    caps = list(v.get("cap") or [None] * 3)
    k = getattr(ctx, "_train_tab", None)
    cap = caps[k] if k is not None else min((c for c in caps if c), default=None)
    if not cap:
        return None
    return cap if tier > tc.get("tier", 3) else corps(st) * cap


def goal(cfg):
    """Chu du an 31/12: muc rieng cua tai khoan (cfg da gop theo tai khoan) -> (bac, so linh moi loai) | None."""
    tc = (cfg or {}).get("train") or {}
    t, n = int(tc.get("goal_tier") or 0), int(tc.get("goal_count") or 0)
    return (t, n) if t and n else None


def goal_key(ctx):
    k = getattr(ctx, "_train_tab", None)
    return "train_goal_full" if k is None else f"train_goal_full:{k}"


def goal_full_recent(ctx, tc, want):
    """Vua thay bac muc tieu da du (hoac khong chon duoc) va muc chua doi -> khong keo/cham lai."""
    m = getattr(ctx, "mem", None)
    v = (m.fact(ctx.dev.idx, goal_key(ctx)) if m else None) or {}
    return v.get("goal") == list(want) and time.time() - v.get("at", 0) < tc.get("t3_recheck_min", 20) * 60


def note_goal_full(ctx, want):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, goal_key(ctx), {"at": time.time(), "goal": list(want)} if want else None)


def goal_pending(m, idx, want, now):
    """Loai linh (0..2) CHUA dat muc tieu `want`: chua thay du so muc tieu trong 24 gio qua (so quan co the giam -> kiem lai)."""
    out = []
    for k in range(3):
        v = (m.fact(idx, f"train_goal_full:{k}") if m else None) or {}
        if v.get("goal") != list(want) or now - float(v.get("at") or 0) >= 86400:
            out.append(k)
    return out


def select_tier(ctx, tc, tier):
    """Keo hang the ve dau roi chon bac `tier` (1..10). True khi tieu de dung bac + co nut Huan luyen."""
    xs, y = tc.get("card_x", [100, 205, 308, 410]), tc.get("card_y", 695)
    for _ in range(3):
        ctx.dev.swipe(xs[0] - 40, y, xs[-1] + 40, y, 400)
        time.sleep(0.6)
    return back_to_focus(ctx, tc, tier)


def pick_goal(ctx, tc, focus, want):
    """Bac muc tieu chua du -> tra bac do. Du / khong chon duoc -> tra man ve bac focus, None (hoac 't3_full' khi
    khong ve duoc: vao lai man huan luyen)."""
    tier, count = want
    if focus != tier and not select_tier(ctx, tc, tier):
        log.info("Huan luyen: khong chon duoc bac muc tieu T%d (chua mo khoa?) - lam theo luat thuong", tier)
    else:
        owned = ocr.amount(ocr.text(ctx.shot(), OWNED_ROI, "0123456789,"))
        if owned is None or owned < count:
            log.info("Muc tieu T%d chua du (%s / %d) - luyen T%d", tier, owned, count, tier)
            return tier
        log.info("Muc tieu T%d da du: co %d >= %d", tier, owned, count)
    note_goal_full(ctx, want)
    if focus and focus != tier and not back_to_focus(ctx, tc, focus):
        return "t3_full"
    return None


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


def lack_t3(ctx):
    """{loai: so T3 cac doi trong "Tao doi" con thieu} (chu du an 28/12: doi thieu linh T3 thi luyen loai do truoc)."""
    from bot.modules import legions
    return legions.lacking(getattr(ctx, "mem", None), ctx.dev.idx)


def by_lack(ctx, ks):
    """Cac tab `ks` xep loai doi thieu nhieu nhat len dau (tai nguyen co han: #0 28/12 het tai nguyen truoc khi toi tank)."""
    need = lack_t3(ctx)
    return sorted(ks, key=lambda k: -need.get(k, 0))


CLOCK_ROI = (250, 834, 104, 19)     # dong ho tren thanh "Dang huan luyen" cua man huan luyen


def read_left(img):
    """(ham thuan) Man huan luyen dang luyen -> so giay con lai | None."""
    x, y, w, h = CLOCK_ROI
    return ocr.vote_clock(lambda c: ocr.white_clock(img, x, y + c[1], w, c[2], c[0], c[3]))


def note_batch(ctx, tier):
    """Vua bam Huan luyen -> nho bac + gio xong cua me nay: lich ghe dung luc do de them linh vao doi va luyen tiep."""
    from bot.modules import legions
    m, k = getattr(ctx, "mem", None), getattr(ctx, "_train_tab", None)
    if not m or k is None:
        return
    left = None
    for _ in range(3):
        left = read_left(ctx.shot())
        if left:
            break
        time.sleep(0.5)
    busy = dict(m.fact(ctx.dev.idx, legions.BUSY_FACT) or {})
    busy.pop(str(k), None)
    if left:
        busy[str(k)] = {"tier": tier, "until": time.time() + left}
        log.info("Huan luyen: me T%d xong luc %s", tier, time.strftime("%H:%M", time.localtime(time.time() + left)))
    else:
        log.info("Huan luyen: khong doc duoc gio luyen xong")
        ctx.save_debug("train_no_clock")
    m.set_fact(ctx.dev.idx, legions.BUSY_FACT, busy)


TIER_ROI = (20, 170, 160, 60)   # tieu de "Quan linh bac 9" (chu 'bac N') cua cap dang chon


def read_tier(ctx):
    """Cap dang chon doc tu tieu de 'bac N' (1..12) hoac None."""
    try:
        t = ocr.text(ctx.shot(), TIER_ROI, psm=6, vi=True)      # tieu de 2 dong ("Xe tang bac" / "4") -> doc ca khoi
    except Exception as e:
        log.debug("train read_tier: %s", e)
        return None
    return parse_tier(t)


def parse_tier(t):
    """(ham thuan) 'Xe tang bac\\n4' / 'Quan linh\\nbac 1' -> cap 1..12 | None."""
    m = re.search(r"(\d{1,2})\W*$", t or "")
    v = int(m.group(1)) if m else 0
    return v if 1 <= v <= 12 else None


TAB_X, TAB_Y = (361, 432, 503), 92     # tam 3 tab Tank / Xe tang / Quan linh
FULL_FACT = "train_full"               # epoch: moi loai da du quan -> khong mo lai truoc moc nay


def tabs(img):
    """(ham thuan) Man huan luyen -> (tab dang chon 0..2 | None, [tab co cham do = nha linh ranh]). Tab dang chon nen
    xanh ngoc sang; cham do o goc tren-phai tab (do tren anh chu du an 18/12: 96-178 diem do, khong co: 0)."""
    if not isinstance(img, np.ndarray) or img.ndim != 3:
        return None, []
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    sel, dots = None, []
    for k, x in enumerate(TAB_X):
        c = hsv[66:90, x + 10:x + 34]
        if int((((c[..., 0] <= 12) | (c[..., 0] >= 174)) & (c[..., 1] >= 180) & (c[..., 2] >= 140)).sum()) >= 40:
            dots.append(k)
        t = hsv[84:106, x - 28:x + 10]
        if ((t[..., 0] >= 75) & (t[..., 0] <= 95) & (t[..., 1] >= 90) & (t[..., 2] >= 110)).mean() >= 0.4:
            sel = k
    return sel, dots


def wait_tab(ctx, want=None, timeout=2.5):
    """Cho thay tab dang chon (want: dung tab do) -> (tab | None, [tab co cham do])."""
    t_end = time.time() + timeout
    while True:
        sel, dots = tabs(ctx.shot())
        if (sel is not None and want in (None, sel)) or time.time() >= t_end:
            return sel, dots
        time.sleep(0.4)


def pick_tier_auto(ctx, tc, low):
    """Chu du an 13/12: dat cap thi game tu FOCUS bac linh cao nhat mo khoa khi vao man huan luyen -> KHONG chon the,
    khong cham gi: chi doc cap tu tieu de 'bac N' va nut Huan luyen. Chi T3 (auto_tier false) moi can tim bang keo/cham
    (pick_tier). Doc cap khong ra -> log canh bao, coi nhu cap muc tieu. Tra cap hoac None."""
    for _ in range(3):              # 28/12 (#12): vua mo man, nut chua ve xong -> bo oan ca loai linh
        if ctx.find("train/btn_train"):
            break
        time.sleep(0.7)
    else:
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


def t3_key(ctx):
    k = getattr(ctx, "_train_tab", None)        # nho rieng tung loai linh (Tank du T3 khong co nghia Quan linh du)
    return T3_FACT if k is None else f"{T3_FACT}:{k}"


def t3_full_recent(ctx, tc):
    m = getattr(ctx, "mem", None)
    v = m.fact(ctx.dev.idx, t3_key(ctx)) if m else None
    try:
        return time.time() - float((v or {}).get("at") or 0) < tc.get("t3_recheck_min", 20) * 60
    except (TypeError, ValueError, AttributeError):
        return False


def note_t3_full(ctx, flag):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, t3_key(ctx), {"at": time.time()} if flag else None)


def select_t3(ctx, tc):
    """Keo hang the ve dau (I..IV) roi cham the cap 3; kiem lai nut Huan luyen + cap doc tu tieu de. True neu dung T3."""
    xs = tc.get("card_x", [100, 205, 308, 410])
    y = tc.get("card_y", 695)
    for _ in range(2):
        ctx.dev.swipe(xs[0] - 40, y, xs[-1] + 40, y, 400)
        time.sleep(0.6)
    ctx.tap(xs[2], y, wait=1.0)
    return bool(ctx.find("train/btn_train")) and read_tier(ctx) == 3


def back_to_focus(ctx, tc, focus):
    """Chu du an 20/12: "chi can vao 1 lan roi bam tab". Vua xem T3 xong -> chon lai bac cao nhat `focus` NGAY TREN MAN
    (truoc day thoat ra mo lai bang de game tu focus). Cham the (bac > so the dang thay: keo hang the roi cham, lech thi
    chinh theo cap doc duoc); khong duoc thi doi sang tab khac roi ve. -> True khi tieu de dung cap + co nut Huan luyen."""
    xs, y = tc.get("card_x", [100, 205, 308, 410]), tc.get("card_y", 695)
    gap = (xs[-1] - xs[0]) / (len(xs) - 1)

    def there():
        return bool(ctx.find("train/btn_train")) and read_tier(ctx) == focus

    if focus <= len(xs):
        ctx.tap(xs[focus - 1], y, wait=0.8)
    else:
        for _ in range(focus - len(xs)):
            ctx.dev.swipe(xs[-1], y, int(xs[-1] - gap), y, 700)
            time.sleep(0.4)
        ctx.tap(xs[-1], y, wait=0.8)
        t = read_tier(ctx)
        x = xs[-1] + gap * (focus - t) if t else 0
        if t and t != focus and xs[0] - 10 <= x <= 480:
            ctx.tap(int(x), y, wait=0.8)
    if there():
        return True
    cur = wait_tab(ctx)[0]
    if cur is not None:
        other = 1 if cur != 1 else 0
        ctx.tap(TAB_X[other], TAB_Y, wait=0.6)
        wait_tab(ctx, want=other)
        ctx.tap(TAB_X[cur], TAB_Y, wait=0.6)
        if wait_tab(ctx, want=cur)[0] == cur and there():
            return True
    log.info("Huan luyen: khong chon lai duoc T%d tren man - mo lai bang", focus)
    return False


def pick_auto(ctx, tc, low, target):
    """T3 quan trong nhat (chu du an 13/12): luon luyen T3 toi du muc (target_for); T3 du roi moi luyen bac
    dang focus (cao nhat mo khoa) cung toi so do. Tra cap, None (khong luyen duoc) hoac 't3_full' (T3 vua du ma khong
    chon lai duoc bac cao nhat tren man -> vao lai man huan luyen de game focus lai)."""
    focus = pick_tier_auto(ctx, tc, low)
    t3 = tc.get("tier", 3)
    k = getattr(ctx, "_train_tab", None)
    want = goal(getattr(ctx, "cfg", None))
    if want and want[0] != t3 and not goal_full_recent(ctx, tc, want):    # muc T3 di theo duong T3 ben duoi
        got = pick_goal(ctx, tc, focus, want)
        if got:
            return got
    if not lack_t3(ctx).get(k):
        if not focus:
            return None
    elif not target:                # chua doc duoc suc chua -> lay so linh cac doi can
        target = ((ctx.mem.fact(ctx.dev.idx, "t3_fill") or {}).get("need") or {}).get(str(k))
    if focus == t3 or not target or t3_full_recent(ctx, tc):
        return focus
    if not select_t3(ctx, tc):
        log.info("Huan luyen: khong chon duoc T%d (keo/cham) - bo qua T%d lan nay", t3, t3)
        note_t3_full(ctx, True)
        return focus and (focus if back_to_focus(ctx, tc, focus) else "t3_full")
    owned = ocr.amount(ocr.text(ctx.shot(), OWNED_ROI, "0123456789,"))
    if owned is not None and owned >= target:
        log.info("T%d da du: co %d >= %d - chuyen sang bac cao nhat", t3, owned, target)
        note_t3_full(ctx, True)
        return focus and (focus if back_to_focus(ctx, tc, focus) else "t3_full")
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
    ctx._train_tab, dots = wait_tab(ctx)
    done = getattr(ctx, "_train_done", ())
    k = next(iter(by_lack(ctx, [d for d in dots if d not in done])), None)
    if None not in (k, ctx._train_tab) and lack_t3(ctx).get(k, 0) > lack_t3(ctx).get(ctx._train_tab, 0):
        log.info("Huan luyen: doi thieu T3 loai %d nhieu nhat - luyen truoc", k + 1)
        ctx.tap(TAB_X[k], TAB_Y, wait=1.0)
        ctx._train_tab = wait_tab(ctx, want=k)[0]
    if ctx._train_tab is not None and ctx._train_tab in getattr(ctx, "_train_done", ()):
        return "done"                # nut "Den" mo lai loai da xem trong luot nay
    return train_here(ctx, tc)


def held(ctx, tc):
    """25/12: nha chinh dang cho tai nguyen da biet so can -> khong luyen linh tieu mat (#6 can dau 990K, 3 me T3 keo
    201K -> 25K; #2 can kim loai 660K, 1 me T4 597K -> 471K). -> ly do | None."""
    from bot import hqplan
    return hqplan.holding(ctx) if tc.get("hold_for_hq", True) else None


def train_here(ctx, tc):
    """Dang o man huan luyen cua 1 loai linh -> True (da luyen) | 't3_full' | 'full' (du quan) | 'no_res' | False."""
    low, target = limits(ctx, tc)
    want = goal(getattr(ctx, "cfg", None))
    auto = bool(tc.get("auto_tier", False)) or bool(want)
    tier = pick_auto(ctx, tc, low, target) if auto else pick_tier(ctx, tc, low)
    if tier == "t3_full":
        return "t3_full"
    if not tier:
        log.warning("Khong co cap linh nao mo khoa trong khoang T%d..T%d", low, tc.get("tier", 3))
        return False
    why = held(ctx, tc) if tier > tc.get("tier", 3) else None      # T3 (linh thu thap) van luyen: luat 13/12
    if why:
        log.info("Huan luyen: %s - khong luyen T%d", why, tier)
        return "full"
    if (want and tier == want[0]) or (target and (auto or tier == tc.get("tier", 3))):
        target = target_for(ctx, tc, tier)
        owned = ocr.amount(ocr.text(ctx._img, OWNED_ROI, "0123456789,"))
        if owned is not None and owned >= target:
            log.info("Da du T%d: co %d >= %d (doi x linh moi doi) - khong luyen them", tier, owned, target)
            return "full"
    use_max(ctx, tc)
    ctx.tap_tpl("train/btn_train", wait=1.5)
    # P13l: popup "Thieu tai nguyen" -> bo sung bang goi trong tui ("Dung") roi bam Huan luyen lai; khong kim cuong
    resources.retry(ctx, lambda: ctx.tap_tpl("train/btn_train", wait=1.5))
    if not started(ctx):
        log.info("Thieu tai nguyen huan luyen T%d (nut Huan luyen van con / hop thoai thieu)", tier)
        ctx.close_popups(2)          # chi nut X/Dong - KHONG bam 'Dung vat pham' / mua bang kim cuong
        note_nores(ctx, tc)
        return "no_res"
    note_batch(ctx, tier)
    if want and tier == want[0]:
        note_goal_full(ctx, None)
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


def train_tabs(ctx, tc, ok):
    """Vua xu ly xong 1 loai (ket qua `ok`) -> doi sang tab CON CHAM DO, luyen tiep, khong thoat ra. -> ([ket qua tung
    loai], con can mo lai bang "Doi ngu huan luyen"?)."""
    out = [ok]
    while ok not in ("no_res", "t3_full"):
        cur, dots = wait_tab(ctx)
        if cur is None:                              # khong thay hang tab -> cach cu: thoat ra, mo lai bang
            return out, ok is True
        ctx._train_done.add(getattr(ctx, "_train_tab", None) if ok is True else cur)
        ctx._train_done.discard(None)
        rest = [k for k in dots if k not in ctx._train_done]
        if not rest and len(ctx._train_done) < len(TAB_X):
            time.sleep(1.0)                          # 20/12 (#5: luyen 2 loai roi thoat, lat sau vao lai cho loai 3):
            dots = wait_tab(ctx)[1]                  # man vua doi, cham do chua ve xong -> nhin lai 1 lan
            rest = [k for k in dots if k not in ctx._train_done]
        if not rest:
            log.info("Huan luyen: khong con tab co cham do (da xem %s)", sorted(k + 1 for k in ctx._train_done))
            return out, False
        k = by_lack(ctx, rest)[0]
        log.info("Huan luyen: doi sang tab %d (co cham do)", k + 1)
        ctx.tap(TAB_X[k], TAB_Y, wait=1.0)
        if wait_tab(ctx, want=k)[0] != k:
            log.info("Huan luyen: tab %d khong mo duoc - bo", k + 1)
            ctx._train_done.add(k)
            ok = False
            continue
        ctx._train_tab = k
        ok = train_here(ctx, tc)
        out.append(ok)
    return out, ok == "t3_full"                      # t3_full: vao lai de game focus lai bac cao nhat


def run(ctx):
    tc = ctx.cfg["train"]
    n = 0
    nr = nores_until(ctx)
    if nr:
        log.info("Huan luyen: lan truoc thieu tai nguyen - bo toi %s", time.strftime("%H:%M", time.localtime(nr)))
        return 0
    m = getattr(ctx, "mem", None)
    fu = m.fact(ctx.dev.idx, FULL_FACT) if m else None
    if fu and time.time() < float(fu):
        log.info("Huan luyen: moi loai linh da du quan - bo toi %s", time.strftime("%H:%M", time.localtime(float(fu))))
        return 0
    ctx.ensure_city()
    if queue_full(ctx):
        log.info("Huan luyen: moi nha linh dang luyen (icon cot trai x/x) - bo qua")
        return 0
    ctx._train_done, seen = set(), []
    for _ in range(tc.get("max_queues", 4) + 1):  # moi lan mo bang 1 lan; trong man thi doi loai bang tab co cham do
        try:
            ok = train_once(ctx, tc)
            got, more = train_tabs(ctx, tc, ok)
        finally:
            ctx.back_out()
        seen += got
        n = seen.count(True)
        if not more or n >= tc.get("max_queues", 4):
            break
    if seen and set(seen) <= {"full", "done"} and getattr(ctx, "mem", None) and ctx._train_done:
        mins = tc.get("full_recheck_min", 60)
        ctx.mem.set_fact(ctx.dev.idx, FULL_FACT, time.time() + mins * 60)
        log.info("Huan luyen: moi loai linh ranh da du quan - %d phut sau xem lai", mins)
    if n:
        m = getattr(ctx, "mem", None)
        if m and m.fact(ctx.dev.idx, NORES_FACT):
            m.set_fact(ctx.dev.idx, NORES_FACT, None)
    ctx.ensure_city()
    ctx.help_and_free(use_help=tc.get("use_help", True), use_free=tc.get("use_free_speedup", True))
    return n
