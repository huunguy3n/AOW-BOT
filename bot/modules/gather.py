"""Gui quan di mo cho den khi MOI doi hanh quan deu da di (Hanh quan x/y voi x == y).

Tim theo CAP truoc, trong cung cap theo gather.priority (chu du an 08/12/2026): alloy8 > metal8 > food8 > alloy7 >
metal7 ... bat dau tu cap CAO NHAT (gather.max_level = 8), cap nao thoa (tai trong doi >= tru luong mo) thi xuat chinh. Cap
(loai, cap) tim that bai bi bo qua trong luot nay; mo biet chac qua tai moi quan doan thi bo qua khong mo ban do.

P13g-3: KHONG gui 2 quan doan toi cung 1 mo - doc toa do mo sau khi Tim kiem, trung o vua gui -> bo, ha cap; trung
`same_mine_type_limit` lan -> chuyen loai uu tien ke tiep.

Tri nho: loai bi khoa theo cap nha chinh (gather_locked:<loai>), xoa khi "chu ky" (gather_sig) = [cap nha chinh, so
lan tuong tang cap] thay doi.
"""
import collections, re, time, logging
import cv2
import numpy as np
from bot import base_km, gather_rules, mapwait, ocr, screens, tplneed
from aowbot.domain import shortage

log = logging.getLogger("aow")

OK, NOT_FOUND, FULL, NO_TROOPS, ERROR, NO_SEARCH = "ok", "notfound", "full", "notroops", "error", "nosearch"
UNREAD = "unread"  # khong doc duoc tru luong mo / tai trong -> khong ket luan duoc mo to hay nho (khong nho lai)
LOCKED = "locked"  # "Ban chua dat cap N, tam thoi khong the thu thap ..." -> bo ca loai mo
TOO_BIG = "toobig"  # mo con nhieu hon tai trong doi quan (doi khong cho het) -> bo qua cap nay, thu cap thap hon
# P3 (PM 2026-11-23)
OWN = "own"              # doi cua minh dang di toi chinh mo nay (cung loai/cap, cung thoi gian di) -> khong Xuat chinh
CONTESTED = "contested"  # hop thoai "Co Chi huy truong khac dang hanh quan den..." -> Huy (khong gay chien), doi mo khac
OCCUPIED = "occupied"    # mo da co nguoi (anh mau gather/mine_occupied) -> doi mo khac, khong bam nut tren mo
UNDER = "under"          # #1 29/11: tai trong that cho het mo cap CAO hon (tri nho tai trong cu sai) -> tim lai tu cap cao
PARTIAL = "partial"        # 31/12 so mo: mo da bi dao do -> bo, thu mo khac trong so
EARLY = "early"            # 31/12 dua thu thap: gui bay gio thi dao xong truoc 0h UTC -> quay ra, hen dung gio gui
BADLEVEL = "badlevel"    # P13g: o "Cap" khong ra cap can tim -> khong bam Tim (se ra lai mo cap khac)
GATHER_TYPES = ("alloy", "metal", "food", "oil")
# P13g: vung doc toa do mo: thanh duoi ban do, duoi menu o (co / khong co dong tru luong), thanh duoi tren nen roi
XY_ROIS = (((206, 692, 160, 22), {}), ((226, 536, 112, 19), {"pad": 8}), ((226, 524, 112, 19), {"pad": 8}),
           ((232, 693, 130, 20), {"bright": 180, "pad": 8}))
MSG_BAND = (0, 270, 540, 110)        # thong bao noi giua man (bot/game_msg.py)
DLG_BAND = (40, 400, 460, 110)       # than hop thoai xac nhan Xuat chinh (y 425-490)


def _ev(ctx, kind, rtype=None, level=None, note=None):
    """Ghi su kien thu thap vao memory.db (gather_ev) cho report_ro; khong co tri nho -> bo qua."""
    m = _mem(ctx)
    if m and hasattr(m, "log_gather"):
        m.log_gather(ctx.dev.idx, kind, rtype, level, note)


NO_SOLDIER_ROI = (0, 580, 540, 60)      # man "Cai dat Quan doan": dong chu thay cho danh sach linh khi het linh


def no_soldiers(img):
    """Man quan doan ghi "... thanh pho cua ngai hien khong co binh linh kha dung, vui long den huan luyen!"? 20/12 (#6 hut tai
    nguyen): khong nhan ra -> tim lai 9 mo trong 3 phut, mo nao cung hong."""
    return gather_rules.classify_msg(ocr.text(img, NO_SOLDIER_ROI, scale=2, psm=6, vi=True)) == "no_troops"


def _msg(img, band=MSG_BAND):
    """OCR thong bao/hop thoai -> loai (gather_rules.classify_msg) | None. Chi goi o nhanh that bai (~150-250 ms)."""
    try:
        return gather_rules.classify_msg(ocr.text(img, band, scale=2, psm=6))
    except Exception as e:
        log.debug("gather: OCR thong bao loi: %s", e)
        return None


def _has_msg(ctx, img, name, why):
    """Anh mau thong bao: co -> tim; thieu -> log 'thieu anh mau <ten>' (1 lan/gio) va tra False (dung OCR thay)."""
    return tplneed.has(ctx.v, name, why) and bool(ctx.v.find(img, name))


TAB_TH = 0.72  # chu tren thanh tab bi lech nua pixel khi cuon -> diem ~0.80; tab khac <= 0.65


LEVEL_BOX_DX = (204, 39, 72, 24)   # P9-7: o "Cap: NN" so voi nut "-" (live2 s110928: nut - 68,758 -> o 272..344,797..821)
LEVEL_TAP_DX = (239, 50)           # tam o "Cap" so voi nut "-" (truoc P9 cham GIUA - va + = THANH TRUOT -> doi cap)


def level_box(minus, cfg_box=None):
    """Vung chu so o 'Cap' (2 chu so). Biet nut '-' -> theo nut; khong -> cau hinh (mo rong cho 2 chu so)."""
    if minus:
        dx, dy, w, h = LEVEL_BOX_DX
        return (int(minus[0]) + dx, int(minus[1]) + dy, w, h)
    x, y, w, h = cfg_box or (292, 798, 30, 20)
    return (x - 20, y - 1, max(w, 72), max(h, 24))


def parse_level(text):
    """'20' / '30' / ' 9' -> int (1..60) | None."""
    d = re.sub(r"\D", "", text or "")
    return int(d) if d and 1 <= int(d) <= 60 else None


def read_level(ctx):
    """Doc so trong o 'Cap:'. P9-7 (live-run-2: go 10/9/8 deu 'doc None'): anh mau gather/lv/1..9 chi co 1 chu so trong
    o rong 30 px -> cap >= 10 (phan quan 20/30) KHONG BAO GIO doc duoc. Nay: OCR chu so o rong (theo nut '-'), roi
    moi den anh mau 1 chu so."""
    g = ctx.cfg["gather"]
    img = ctx.shot()
    minus = ctx.v.find(img, "gather/btn_level_minus", roi=(0, 600, 200, 300)) if hasattr(ctx.v, "find") else None
    lv = parse_level(ocr.text(img, level_box(minus, g.get("level_box")), "0123456789", scale=3, psm=7))
    if lv is not None:
        return lv
    x, y, w, h = g.get("level_box", [292, 798, 30, 20])
    box = img[y:y + h, x:x + w]
    best, score = None, 0.0
    for n in range(1, 10):
        if not ctx.v.has(f"gather/lv/{n}"):
            continue
        p = ctx.v.find(box, f"gather/lv/{n}", th=0.5)
        if p and p[2] > score:
            best, score = n, p[2]
    return best if score >= 0.9 else None


KB_BAR_Y = (870, 950)              # P10-3: thanh nhap lieu trang cua ban phim ao (live3 s154354: "1|" ... "OK")
KB_OK = (511, 910)                 # nut "OK" ben phai thanh nhap lieu


def keyboard_bar(img):
    """Thanh nhap lieu ban phim ao (nen trang day man) dang mo? -> toa do nut OK | None. Ham thuan."""
    if img is None or img.shape[0] < KB_BAR_Y[1]:
        return None
    g = cv2.cvtColor(img[KB_BAR_Y[0]:KB_BAR_Y[1]], cv2.COLOR_BGR2GRAY)
    return KB_OK if float(g.mean()) > 200 else None


def plus_minus_plan(cur, level):
    """Ham thuan: so lan bam va nut ('+' / '-') de tu cur toi level. -> (nut, so lan) | None (da dung / khong biet)."""
    if cur is None or cur == level:
        return None
    return ("+" if cur < level else "-", abs(level - cur))


def step_of(ctx):
    """Buoc nhay cua o "Cap" o TAB dang mo. Chi Co giap (phan quan) co buoc 5; tab MO TAI NGUYEN luon buoc 1.
    P13g-3 (log #1 26/11 07:28 -> 07:29, 09:40 -> 09:42): buoc 5 hoc o buoc phan quan dinh vao ctx -> thu thap trong
    cung luot ghe doi cap 3 / 2 / 1 thanh 5 -> "Tim" ra dung 1 mo cap 5, gui doi 80692 vao mo 560000."""
    if getattr(ctx, "search_tab", None) in GATHER_TYPES:
        return 1
    return getattr(ctx, "level_step", 1) or 1


def snap_level(level, step):
    """Ham thuan P12-4: o 'Cap' chi nhan boi so cua step (live4 #1 s184116/s184141: Co giap 5 -> 10 -> 5 moi lan bam
    +/-, cap 7/8/9 khong ton tai) -> cap hop le gan nhat <= level. 05/12 (live #4: go 1 an, go 2 doc 1, bam + 1 -> 5):
    cap hop le = {1} + boi so step -> level < step thi 1 (truoc day len step = danh cap kho hon cap muon)."""
    step = max(1, int(step or 1))
    if step <= 1:
        return int(level)
    return int(level) // step * step if int(level) >= step else 1


def snap_up(level, step):
    """Ham thuan 05/12: cap hop le nho nhat >= level ({1} + boi so step) - cap thu thach moi sau khi thang."""
    step = max(1, int(step or 1))
    level = int(level)
    if step <= 1 or level <= 1:
        return max(1, level)
    return -(-level // step) * step


def overshoot(cur, new, target):
    """Ham thuan 05/12: 1 lan bam nhay QUA muc tieu (cur < target < new hoac nguoc lai) -> muc tieu khong ton tai.
    Truoc day bam - / + dao 1 <-> 5 toi 40 lan (#4 05/12, ~75 s moi lan tim cap 2)."""
    return cur is not None and new is not None and min(cur, new) < target < max(cur, new)


def learn_step(cur, new):
    """Ham thuan 05/12: nhay qua giua 2 cap hop le lo -> hi -> buoc (1 -> 5: buoc 5; 5 -> 10: buoc 5) | None."""
    lo, hi = sorted((int(cur), int(new)))
    for st in (hi - lo, hi - lo + 1):
        if st > 1 and hi % st == 0 and (lo == 1 or lo % st == 0):
            return st
    return None


def set_level(ctx, level, misses=2):
    """Bam +/- tung buoc (cham nhanh qua game bo qua) cho toi khi o 'Cap' = level, DOC LAI sau moi lan bam.
    P10-3: bam ma so khong doi `misses` lan lien tiep -> da cham tran/san (truoc: 1 lan la bo - lan cham dau co the chi
    dong ban phim). P12-4: 1 lan bam doi > 1 cap (buoc 5 cua Co giap) -> nho ctx.level_step, dich muc tieu ve boi so
    gan nhat (snap_level) thay vi dao 5 <-> 10 roi bo. Tra ve False neu khong dat duoc (vd mo hop kim thap nhat la cap 3)."""
    minus = ctx.find("gather/btn_level_minus")
    plus = ctx.find("gather/btn_level_plus", fresh=False)
    if not (minus and plus):
        log.debug("Khong thay nut +/- cap, dung cap mac dinh cua game")
        return True
    miss, target, jumped = 0, snap_level(level, step_of(ctx)), False
    for _ in range(40):
        cur = read_level(ctx)
        if cur is None:
            log.debug("Khong doc duoc cap - dung cap hien tai")
            return True
        plan = plus_minus_plan(cur, target)
        if plan is None:
            if target != level:
                log.info("O Cap: buoc %s -> dung cap %d thay cho %d", step_of(ctx), target, level)
            return True
        btn = plus if plan[0] == "+" else minus
        ctx.dev.tap(btn[0], btn[1])
        time.sleep(0.6)
        new = read_level(ctx)
        if overshoot(cur, new, target):
            # 05/12: cap muc tieu khong co (Co giap: 1, 5, 10...) -> hoc buoc, ha ve cap hop le 1 LAN; nhay qua lan
            # nua -> dung (truoc day dao +/- 1 <-> 5 toi 40 lan, ~75 s)
            st_ = learn_step(cur, new) if getattr(ctx, "search_tab", None) not in GATHER_TYPES else None
            t2 = snap_level(level, st_) if st_ else None
            if st_ and not jumped and t2 != target:
                jumped = True
                ctx.level_step = st_
                log.info("O Cap: bam %s nhay %d -> %d qua cap %d -> buoc %d, muc tieu %d", plan[0], cur, new, target,
                         st_, t2)
                target = t2
                continue
            log.info("O Cap: bam %s nhay %d -> %d qua cap %d (khong co cap nay) - dung", plan[0], cur, new, target)
            return False
        if new == cur:  # bam ma khong doi
            miss += 1
            if miss >= misses:
                return False
            continue
        miss = 0
        if (new is not None and abs(new - cur) > 1 and new % abs(new - cur) == 0
                and getattr(ctx, "search_tab", None) not in GATHER_TYPES):   # tab mo: nhay > 1 = doc nham, khong hoc
            ctx.level_step = abs(new - cur)
            t2 = snap_level(level, ctx.level_step)
            if t2 != target:
                log.info("O Cap: moi lan bam doi %d cap -> chi co boi so %d, muc tieu %d -> %d", ctx.level_step,
                         ctx.level_step, level, t2)
                target = t2
    return False


def type_level(ctx, level):
    """P7-10 (chu du an 2026-11-24): GO SO truc tiep vao o "Cap" (giua nut - va +) thay vi bam +/- tung buoc.
    P10-3 (live3 15:43: go 9/8 'khong an (doc 1)'): xoa sach o (MOVE_END + DEL tung phim), go so, bam "OK" cua ban phim
    ao, roi OCR xac nhan; sai -> bam +/- co doc lai (set_level). -> True neu o 'Cap' = level."""
    minus = ctx.find("gather/btn_level_minus")
    plus = ctx.find("gather/btn_level_plus", fresh=False)
    if not (minus and plus) or not hasattr(ctx.dev, "type_digits"):
        return set_level(ctx, level)
    level = snap_level(level, step_of(ctx))                    # P12-4: buoc 5 (Co giap) da biet -> go boi so
    ctx.tap(minus[0] + LEVEL_TAP_DX[0], minus[1] + LEVEL_TAP_DX[1], wait=0.8)   # o "Cap" (KHONG phai thanh truot)
    ctx.dev.type_digits(int(level))
    time.sleep(0.5)
    shot = getattr(ctx, "shot", None)
    ok_btn = keyboard_bar(shot()) if callable(shot) else None
    if ok_btn:
        ctx.tap(ok_btn[0], ok_btn[1], wait=0.8)            # "OK" ban phim ao -> game nhan so
    time.sleep(0.5)
    got = read_level(ctx)
    if got == level:
        log.info("O Cap: go truc tiep %d", level)
        return True
    if got is None:   # P9-7: khong doc lai duoc -> giu so da go (bam +/- mu khi khong doc duoc cung vo ich)
        log.info("O Cap: go %d (khong doc lai duoc o Cap - giu so da go)", level)
        return True
    log.info("O Cap: go %d khong an (doc %s) -> bam +/- co doc lai", level, got)
    ok = set_level(ctx, level)
    log.info("O Cap: +/- -> %s (doc %s)", level if ok else "KHONG dat", read_level(ctx))
    return ok


def select_tab(ctx, rtype, name=None):
    name = name or f"gather/tab_{rtype}"
    p = ctx.find(name, th=TAB_TH)
    for dx in (-330, 330):  # tab khong hien -> cuon thanh tab sang trai/phai
        if p:
            break
        ctx.dev.swipe(ctx.W // 2, 650, max(0, ctx.W // 2 + dx), 650, 500)   # -330 ra ngoai man -> 70 canh bao/ngay
        time.sleep(0.8)
        p = ctx.find(name, th=TAB_TH)
    if not p:
        return False
    ctx.tap(p[0], p[1] - 30, wait=1.0)  # cham vao hinh mo phia tren chu
    ctx.search_tab = rtype              # P13g: step_of biet dang o tab nao
    return True


def close_map_menu(ctx, before=None):
    """Dong menu vong tron quanh o dat bang phim Back (KHONG cham man hinh: de cham trung icon su kien).
    before = anh ban do TRUOC khi cham o dat: man khong doi -> khong co menu nao mo -> KHONG bam Back
    (Back tren ban do = hop thoai 'Roi tro choi?'; truoc day moi lan cham trat deu bat hop thoai nay, 2026-11-21).
    O day khong dung ctx.press_back: menu mo thi nut 'Thanh pho' van hien -> is_home() van dung."""
    if before is not None and screens.same(before, ctx.shot()):
        return
    seq = getattr(ctx, "_menu_closed_seq", None)
    if seq is not None and seq == getattr(ctx.dev, "act_seq", None):
        return                    # P13l: map_menu vua dong menu o dat -> khong Back lan nua
    ctx._exp_begin("back", None, None, "gather.close_map_menu")
    ctx.dev.back()
    time.sleep(0.8)
    if ctx.tap_tpl("common/btn_cancel_exit", wait=0.6):
        log.warning("gather: Back dong menu o dat lai mo hop thoai thoat game -> da Huy")


def plausible(amount, g, known_cap=None, bounds=None):
    """Mo DAY (only_full) co tru luong tron chuc nghin (80000, 560000, 800000, 1320000 - do 2026-11-19).
    So le / qua nho = OCR doc sai (vd '606' cho mo cap 6 ~800000 -> bot da gui doi sai quy tac, #0 08:35)."""
    if not amount:
        return False
    if g.get("only_full", True):
        # mo alloy cap 7/8 = 62500 / 82500 (boi cua 2500, chu du an 2026-11-22) -> kiem boi 500 chu khong phai 1000
        if amount < g.get("min_mine_amount", 10000) or amount % 500:
            return False
        if known_cap and amount < known_cap * 0.9:
            return False
        if bounds:     # dung tich tang theo cap: lech khoi khoang cap thap/cap cao da biet = OCR rot chu so dau (1040000 -> 40000)
            lo, hi = bounds
            if (lo and amount < lo) or (hi and amount > hi):
                return False
    return True


def cap_bounds(ctx, rtype, level):
    """(cap lon nhat cua cac cap thap hon, cap nho nhat cua cac cap cao hon) da nho cho loai mo nay."""
    m = _mem(ctx)
    if not m:
        return None
    lo = hi = None
    for lv in range(1, 13):
        v = m.fact(ctx.dev.idx, f"mine_cap:{rtype}:{lv}")
        if not v or lv == level:
            continue
        v = int(v)
        if lv < level:
            lo = max(lo or 0, v)
        else:
            hi = min(hi or v, v)
    return (lo, hi)


def read_mine_xy(img):
    """Toa do o dang o giua ban do / dang mo menu -> (x, y) | None."""
    for roi, kw in XY_ROIS:
        xy = gather_rules.parse_xy(ocr.text(img, roi, **kw))
        if xy:
            return xy
    return None


TILES_KEY = "own_tiles"       # fact: [[x, y, luc gui], ...] - giu rieng vi 'dispatches' chi giu 10 lan gan nhat


def _block_min(ctx):
    return ctx.cfg["gather"].get("own_tile_block_min", gather_rules.OWN_TILE_BLOCK_MIN)


def _tiles(ctx):
    m = _mem(ctx)
    return list((m.fact(ctx.dev.idx, TILES_KEY) if m else None) or [])


def own_tile(ctx, xy, now):
    """O (x, y) nay vua co quan doan cua minh gui toi -> dict lan gui | None."""
    sent = _dispatches(ctx) + [{"xy": e[:2], "t": e[2]} for e in _tiles(ctx)]
    return gather_rules.same_mine(sent, xy, now, _block_min(ctx))


def read_amount(ctx, g, tries=3, known_cap=None, bounds=None, seen=None):
    """Tru luong mo duoi icon mo. Lan chay that 2026-11-19 doc ra None (anh chup luc bang mo chua hien xong)
    -> chup lai toi da 'tries' lan. (ROI rong hon da thu: doc sai -> chi dung ROI cau hinh.)"""
    rois = [tuple(g.get("node_amount_roi", [230, 521, 120, 17]))]
    img = ctx._img
    for i in range(tries):
        for roi in rois:
            v = ocr.label_number(img, roi)
            if v and seen is not None:
                seen.append(v)
            if plausible(v, g, known_cap, bounds):
                return v
            if v:
                log.info("  doc tru luong mo '%s' khong hop ly - doc lai", v)
        time.sleep(0.6)
        img = ctx.shot()
    return None


def nudge_map(ctx, px=None, back=True):
    """Chu du an 2026-11-29: Tim kiem mo / Co giap doi khi nhay toi dung cho nhung ban do CHUA TAI vat (o trong) ->
    keo nhe ban do qua roi ve (giu muc tieu o giua man) de game tai lai. Keo o hang y=600, tranh nut / khung giua man."""
    px = px or ctx.cfg.get("gather", {}).get("nudge_px", 40)
    x, y = ctx.W // 2, 600
    x0, x1 = (x, x + px) if px > 0 else (x - px, x)       # px < 0: keo nguoc chieu
    if back:
        log.info("  ban do co the chua tai vat tai diem tim kiem -> keo nhe ban do %d px qua lai", abs(px))
    ctx.dev.swipe(x0, y, x1, y, 400) if px > 0 else ctx.dev.swipe(x1, y, x0, y, 400)
    time.sleep(0.6)
    if back:                                             # back=False: giu ban do lech (doi nen sau khung Hanh quan)
        ctx.dev.swipe(x1, y, x0, y, 400) if px > 0 else ctx.dev.swipe(x0, y, x1, y, 400)
        time.sleep(1.2)


# Chu du an 24/12 (anh): duong mui ten xanh chay toi mo = can cu khac dang keo quan toi mo do
LINE_NEAR = 60          # px: cham mui ten gan tam mo nhat
LINE_AIM = 35           # px: duong keo dai phai di sat tam mo
LINE_MIN = 5            # so mui ten thang hang toi thieu


def march_line_to(img, center=(270, 452)):
    """Co duong hanh quan (day tam giac xanh nho) KET THUC o mo giua man? Duong chi di ngang qua (mui ten ca 2 phia)
    khong tinh. Mui ten tim kiem cua game to hon nhieu nen khong lot."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = ((hsv[..., 0] >= 90) & (hsv[..., 0] <= 104) & (hsv[..., 1] >= 200) & (hsv[..., 2] >= 200)).astype(np.uint8)
    n, _, st, cen = cv2.connectedComponentsWithStats(mask)
    pts = [cen[i] for i in range(1, n) if 6 <= st[i, 4] <= 45 and st[i, 2] <= 11 and st[i, 3] <= 11]
    if len(pts) < LINE_MIN:
        return False
    c = np.array(center, float)
    pts = np.array(pts)
    pts = pts[np.linalg.norm(pts - c, axis=1) <= 220]
    for e in pts[np.linalg.norm(pts - c, axis=1) <= LINE_NEAR]:
        for j in pts:
            d = np.linalg.norm(j - e)
            if not 25 <= d <= 130:
                continue
            u = (j - e) / d
            rel = pts - e
            t = rel @ u
            off = np.abs(rel[:, 0] * u[1] - rel[:, 1] * u[0])
            on = off <= 4
            ahead = np.sort(t[on & (t >= 0) & (t <= 150)])
            if len(ahead) < LINE_MIN or np.diff(ahead[:LINE_MIN]).max() > 30:
                continue
            if abs((c - e)[0] * u[1] - (c - e)[1] * u[0]) > LINE_AIM:
                continue
            if int((on & (t <= -25) & (t >= -150)).sum()) >= 3:
                continue
            return True
    return False


def wait_search(ctx, frames=None):
    """Da bam "Tim kiem" (mo / Co giap): cho toi khi muc tieu hien ra giua man. Thong bao 'khong tim thay' / o tim kiem van
    mo sau 2 giay -> thoi cho. -> khung cuoi. `frames`: list nhan cac khung dau (thong bao noi chi hien ~2 giay)."""
    t0 = time.time()

    def done(img):
        if frames is not None and len(frames) < 8:
            frames.append(img)
        return bool((ctx.v.has("gather/msg_not_found") and ctx.v.find(img, "gather/msg_not_found"))
                    or (time.time() - t0 >= 2 and ctx.v.find(img, "gather/btn_search_go")))
    return mapwait.wait(ctx, done=done)


def from_book(ctx, rtype, level, max_level):
    """31/12: dua thu thap -> thu cac mo da nho toa do truoc (moi nguoi cung gui, o Tim kiem moi cap chi ra 1 mo).
    -> ket qua nhu try_dispatch | None: so khong con mo nao -> tim binh thuong."""
    from bot import gather_race, minebook
    if not gather_race.racing(ctx):
        return None
    for xy in minebook.options(ctx, rtype, level)[:gather_race.rcfg(ctx.cfg)["book_tries"]]:
        img = minebook.goto(ctx, xy, rtype, level)
        if img is None:
            continue
        res = try_dispatch(ctx, rtype, level, max_level, at=(xy, img))
        log.info("  so mo: %s cap %d tai X:%d Y:%d -> %s", rtype, level, *xy, res)
        if res in (OK, OCCUPIED, CONTESTED, OWN):
            minebook.mark(ctx, xy)
        elif res in (NOT_FOUND, PARTIAL):
            minebook.mark(ctx, xy, taken_=False)
        if res not in (OCCUPIED, CONTESTED, OWN, NOT_FOUND, PARTIAL, ERROR, UNREAD):
            return res
        ctx.ensure_world()
    return None


def try_dispatch(ctx, rtype, level, max_level, at=None):
    """at = (toa do, khung hinh): camera da dung ngay tren mo (so mo) -> khong mo bang tim kiem."""
    if at:
        return dispatch_here(ctx, rtype, level, max_level, at[1], True, book=True)
    if not ctx.tap_tpl("gather/btn_search", wait=1.5):
        ctx.ensure_world()
        if not ctx.tap_tpl("gather/btn_search", wait=1.5):
            ctx.save_debug("no_search_btn")
            return NO_SEARCH
    if not ctx.wait_for("gather/btn_search_go", timeout=3):
        ctx.save_debug("no_search_panel")
        ctx.back_out()
        return ERROR
    if not select_tab(ctx, rtype):
        log.info("Khong thay tab %s", rtype)
        ctx.back_out()
        return NOT_FOUND
    if not set_level(ctx, level):
        log.debug("%s khong co cap %d", rtype, level)
        ctx.back_out()
        return NOT_FOUND
    shown = read_level(ctx)        # P13g: doc lai o "Cap" truoc khi Tim - sai cap = ra lai mo cap khac
    if shown is not None and shown != level:
        log.warning("gather: o 'Cap' dang la %d, can %d (%s) - khong tim", shown, level, rtype)
        ctx.back_out()
        return BADLEVEL
    level_ok = shown == level      # khong doc duoc -> khong tin bang dung tich theo cap, phai doc duoc tru luong
    if ctx.cfg["gather"].get("only_full", True):  # o "Chi tim kiem tai nguyen o diem tai nguyen day"
        ctx.tap_tpl("gather/chk_full_off", wait=0.6)
    ctx.tap_tpl("gather/btn_search_go", wait=3.0)
    img = wait_search(ctx)                 # 18/12: cho ban do toi noi VA mo hien ra
    if (_has_msg(ctx, img, "gather/msg_not_found", "thong bao khong tim thay mo")
            or ctx.v.find(img, "gather/btn_search_go")):
        ctx.back_out()
        return NOT_FOUND
    try:
        from bot import minebook
        minebook.see(ctx, img)             # 31/12: ghi san toa do moi mo dang thay
    except Exception as e:                 # noqa: BLE001 - viec phu, khong duoc lam hong thu thap
        log.debug("so mo: %s", e)
    return dispatch_here(ctx, rtype, level, max_level, img, level_ok)


def dispatch_here(ctx, rtype, level, max_level, img, level_ok, book=False):
    """Mo can gui nam giua man (img): cham, kiem, chon quan doan, Xuat chinh."""
    if march_line_to(img, tuple(ctx.cfg["gather"].get("node_xy", [ctx.W // 2, 452]))):
        log.info("  mo %s cap %d co duong quan cua nguoi khac dang toi - doi mo khac", rtype, level)
        _ev(ctx, "march_line", rtype, level)
        return OCCUPIED
    # Ban do can giua mo vao 1 diem co dinh (~270,452 tren man 540x960). KHONG tinh theo mui ten xanh:
    # mui ten nhun len xuong nen lech ~25px -> cham trung o dat trong (menu Chuyen thanh/Chiem linh).
    cx, cy = ctx.cfg["gather"].get("node_xy", [ctx.W // 2, 452])
    occupied = tried = found = False
    taps = ((0, 0), (0, 12), (0, -12))
    if ctx.cfg["gather"].get("nudge_map", True):
        taps += (None, (0, 0), (0, 12))      # None = keo nhe ban do roi cham lai (ban do chua tai vat)
    for t in taps:
        if tried and not ctx.find("common/btn_to_city"):
            break                          # 18/12: khong con o ban do (da ve thanh pho) -> khong cham mu
        tried = True
        if t is None:
            nudge_map(ctx)
            mapwait.wait(ctx, timeout=3)
            continue
        dx, dy = t
        before = ctx.shot()
        menus = getattr(ctx, "_menu_closed", 0)
        ctx.tap(cx + dx, cy + dy, wait=1.2)
        found = mapwait.wait_popup(ctx, ("gather/btn_gather",), timeout=1.5)
        if getattr(ctx, "_menu_closed", 0) != menus and getattr(ctx, "last_menu", None) == "city":
            return OCCUPIED       # P13l: can cu / quan nguoi choi (menu da dong) -> doi mo khac, khong thu lech
        xy = read_mine_xy(ctx._img)
        if own_tile(ctx, xy, time.time()):
            # P13g: "Tim" ra lai dung o da gui quan (dang hanh quan / dang thu thap) -> khong bam gi tren mo
            log.info("  mo %s cap %d tai X:%d Y:%d da co quan doan cua minh - khong gui nua", rtype, level, *xy)
            close_map_menu(ctx, before)
            return OWN
        if found:
            break
        # mo da co nguoi (doi nguoi khac dang thu thap): KHONG bam nut nao tren bang mo (Tan cong / Trinh sat...)
        if tplneed.has(ctx.v, "gather/mine_occupied", "bang mo dang bi chiem") and                 ctx.find("gather/mine_occupied", fresh=False):
            occupied = True
        close_map_menu(ctx, before)  # cham trat (o dat trong / phien quan) -> dong menu (neu co) roi thu lech
        if occupied:
            log.info("  mo %s cap %d dang bi chiem - doi mo khac", rtype, level)
            return OCCUPIED
    if not found:
        ctx.save_debug(f"no_gather_btn_{rtype}{level}")
        return NOT_FOUND
    if book:                                 # o Tim kiem chi ra mo day; mo trong so co the da bi dao do
        from bot import minebook
        want = gather_rules.table_cap(ctx.cfg["gather"].get("mine_caps"), rtype, level)
        if not want or not (minebook.full(ctx._img, want) or minebook.full(ctx.shot(), want)):
            log.info("  so mo: %s cap %d khong con day - bo", rtype, level)
            close_map_menu(ctx)
            return PARTIAL
    km = base_km.read(ctx.v, ctx._img)       # 30/12 (chu du an): game hien san khoang cach tu can cu khi chon mo
    g = ctx.cfg["gather"]
    only_full = g.get("only_full", True)
    known = _mem(ctx).fact(ctx.dev.idx, f"mine_cap:{rtype}:{level}") if _mem(ctx) else None
    cap = gather_rules.table_cap(g.get("mine_caps"), rtype, level) or (int(known) if known else None)
    if not level_ok:
        cap = None                 # P13g: khong chac cap -> khong dung dung tich theo cap
    # P3: biet dung tich mo day -> chi doc 1 lan (OCR hong thi dung dung tich), khong biet -> doc lai toi 3 lan nhu cu
    seen = []
    if cap and only_full and gather_rules.table_cap(g.get("mine_caps"), rtype, level):
        # chu du an 2026-11-28: mo day co tru luong CO DINH theo bang -> dung bang (OCR sai lam chon sai cap). Van doc 1 lan
        # CHI de bat truong hop game tra mo cap CAO HON cap da tim (bigger_mine, log 26/11 doc 560000 khi tim cap 2)
        read = read_amount(ctx, g, tries=1, known_cap=cap, bounds=cap_bounds(ctx, rtype, level), seen=seen)
        amount, src = cap, "bang"
    else:
        read = read_amount(ctx, g, tries=1 if (cap and only_full) else 3, known_cap=cap,
                           bounds=cap_bounds(ctx, rtype, level), seen=seen)
        amount, src = gather_rules.choose_amount(read, cap, only_full)
    big = gather_rules.bigger_mine(seen, g.get("mine_caps"), rtype, level)
    if big:
        log.warning("  doc %d duoi mo = dung tich cap cao hon cap %d -> tinh theo %d", big, level, big)
        amount, src = big, "ocr-lon"
    ctx.tap_tpl("gather/btn_gather", wait=1.5, fresh=False)
    if ctx.find("gather/msg_type_locked"):
        log.info("Chua du cap de thu thap %s - bo qua loai nay", rtype)
        if not ctx.tap_tpl("common/btn_confirm", wait=1.0, fresh=False):
            ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
        return LOCKED
    img = ctx.shot()
    if _has_msg(ctx, img, "gather/msg_march_full", "thong bao het doi hanh quan"):
        ctx.close_popups()
        return FULL
    if _has_msg(ctx, img, "gather/msg_no_troops", "thong bao het linh"):
        ctx.back_out()
        return NO_TROOPS
    if not ctx.wait_for("gather/btn_march", timeout=1.5) and no_soldiers(ctx.shot()):
        log.info("  thanh pho khong con linh kha dung -> dung gui quan (can huan luyen / cho quan ve)")
        ctx.back_out()
        return NO_TROOPS
    if ctx.find("gather/btn_gather"):        # 31/12: 1.182 lan "Thu thap" khong ra man quan doan (menu con nguyen) -> cham lai 1 lan
        ctx.tap_tpl("gather/btn_gather", wait=1.5, fresh=False)
    if not ctx.wait_for("gather/btn_march", timeout=3.5):
        kind = _msg(ctx.shot())          # thieu anh mau msg_* -> doc thong bao bang OCR
        ctx.save_debug(f"no_march_panel_{kind or 'unknown'}")
        ctx.back_out()
        return {"march_full": FULL, "no_troops": NO_TROOPS, "locked": LOCKED, "occupied": OCCUPIED}.get(kind, ERROR)
    # 15/12 (chu du an): tab 1..5 du tai -> tab do; khong -> Doi hinh de xuat; van khong du -> TOO_BIG, tim mo cap thap hon
    tab = pick_legion(ctx, g, amount if g.get("load_ge_mine", True) else None)
    if tab is None:
        ctx.back_out()
        return NO_TROOPS
    img = ctx.shot()
    load = read_load(img, g)
    travel = read_travel(img, g)
    log.info("  mo %s cap %d: con %s (doc %s, %s), tai trong doi %s, di mat %ss", rtype, level, amount, read,
             src or "-", load, travel)
    if src == "bang" and read != amount:
        log.info("  tru luong: dung dung tich mo day %s cho %s cap %d (OCR %s)", amount, rtype, level, read)
        _ev(ctx, "cap_table", rtype, level, read)
    ctx._gather_load = load
    note_load(ctx, load, rtype)
    m = _mem(ctx)
    if m:  # nho: dung tich mo day theo (loai, cap) + tai trong doi -> lan sau bo qua cap qua suc cho ma khong mo ban do
        if load:
            m.set_fact(ctx.dev.idx, "march_load", load)
        if amount and only_full and level_ok and not big and src != "bang":   # 28/11: chi hoc khi bang khong co cap nay
            m.set_fact(ctx.dev.idx, f"mine_cap:{rtype}:{level}", max(amount, int(known or 0)))
    # Chu du an 2026-11-19: LUON dam bao tai trong doi >= tru luong mo (doi cho het mo).
    # Khong doc duoc 1 trong 2 so -> khong gui (khong dam bao duoc). Phong thu so tan tat kiem tra nay.
    if g.get("load_ge_mine", True):
        if not amount or not load:
            log.info("  khong doc duoc tru luong (%s) / tai trong (%s) - khong gui", amount, load)
            ctx.save_debug(f"gather_unread_{rtype}{level}")
            ctx.back_out()
            return UNREAD
        if load < amount:
            log.info("  tai trong %d < mo con %d - doi khong cho het, bo qua", load, amount)
            ctx.back_out()
            return TOO_BIG
        up = gather_rules.best_level(g.get("mine_caps"), rtype, load, max_level, g.get("min_level", 1))
        done = getattr(ctx, "_gather_under_done", None)
        tried = getattr(ctx, "_gather_exhausted", None) or set()
        if (up and up > level and isinstance(done, set) and (rtype, level) not in done
                and any((rtype, x) not in tried for x in range(level + 1, up + 1))):   # con cap cao chua thu trong luot
            done.add((rtype, level))
            log.info("  tai trong %d cho het %s cap %d > cap %d dang mo - quay ra, tim cap cao hon", load, rtype, up, level)
            ctx.back_out()
            return UNDER
    now = time.time()
    if travel and gather_rules.own_target(_dispatches(ctx), rtype, level, now, travel=travel, xy=xy):
        # P3: cung loai/cap + cung thoi gian di voi doi minh vua gui ma chua toi = CUNG MO -> bam Xuat chinh se hien hop
        # thoai "Chi huy truong khac..." (truoc P3 bot Huy o do = Huy oan, 7 lan 21-22/11) -> khong bam, doi cap khac
        log.info("  mo %s cap %d: doi minh dang toi dung mo nay (di %ss) - khong xuat chinh", rtype, level, travel)
        ctx.back_out()
        return OWN
    heroes = read_heroes(img)
    from bot import planes
    planes.note_legion(ctx, img, tab)
    if getattr(ctx, "_race", None):          # 31/12: dua thu thap thu 2 tuan SVS - khong duoc roi mo truoc 0h UTC
        from bot import gather_race
        if not gather_race.at_panel(ctx, rtype, level, travel, tab, heroes, amount):
            ctx.back_out()
            return EARLY
        now = time.time()
    disp = {"type": rtype, "level": level, "amount": amount, "load": load, "travel": travel, "t": now,
            "xy": list(xy) if xy else None, "tab": tab, "heroes": heroes, "km": km}      # tab: so tab quan doan | keep | recommended (tri nho thoi gian thu thap)
    if km and travel:
        log.info("  cach %d km, di %ss -> %.2f s/km", km, travel, travel / km)
    elif km:                                 # khong doc duoc "di mat" -> uoc tu khoang cach va van toc may lan gui gan nhat
        est = base_km.travel_of(km, _dispatches(ctx))
        if est:
            log.info("  cach %d km -> uoc di %ss (khong doc duoc 'di mat')", km, est)
            disp.update(travel=est, travel_est=True)
    ctx.tap_tpl("gather/btn_march", wait=2.0)
    img = ctx.shot()
    contested = ctx.v.has("gather/dlg_contested") and ctx.v.find(img, "gather/dlg_contested")
    if contested or ctx.v.find(img, "common/btn_cancel_exit"):
        # Hop thoai xac nhan sau Xuat chinh: "Chu y! Co Chi huy truong khac dang hanh quan den diem tai nguyen nay, neu
        # ban tiep tuc hanh quan, co the se xay ra chien tranh! muon tiep tuc xuat chinh? [Huy] [Tiep tuc]".
        # KHONG BAO GIO bam "Tiep tuc" (co the danh nhau voi nguoi choi khac - CLAUDE.md). Huy + doi mo khac.
        if not contested and _msg(img, DLG_BAND) == "contested":
            contested = True
        own = gather_rules.own_target(_dispatches(ctx), rtype, level, now)
        if contested:
            kind = "own_dialog" if own else "contested"
            ctx.save_debug(f"march_{kind}_{rtype}{level}")
            log.warning("gather: hop thoai 'Chi huy truong khac dang hanh quan den mo nay' (%s cap %d, di %ss, %s) - Huy, "
                        "doi mo khac", rtype, level, travel, "doi cua minh" if own else "doi khac")
        else:
            kind = "dialog_unknown"
            ctx.save_debug(f"march_confirm_{rtype}{level}")
            log.warning("gather: hop thoai la sau Xuat chinh (%s cap %d) - Huy, khong tinh la da gui", rtype, level)
        _ev(ctx, kind, rtype, level, travel)
        ctx.tap_tpl("common/btn_cancel_exit", wait=1.0, fresh=False)
        ctx.back_out()
        return CONTESTED if contested else ERROR
    if ctx.v.find(img, "gather/btn_march"):  # van con bang -> khong co linh / het doi
        kind = _msg(img)
        log.info("Khong xuat chinh duoc (%s)", kind or "het linh?")
        ctx.back_out()
        return FULL if kind == "march_full" else NO_TROOPS
    ctx.last_dispatch = disp          # chi ghi khi THAT SU da gui (khong con bang / hop thoai)
    predict_return(ctx, disp)
    record_dispatch(ctx, disp)
    remember_tile(ctx, disp)
    return OK


def read_heroes(img):
    """3 tuong cua doi tren man quan doan (bo tuong quyet dinh toc do thu thap) | None."""
    try:
        from bot import heroes
        return heroes.read_combo(img)
    except Exception as e:      # noqa: BLE001 - chi de hoc toc do, khong duoc chan gui quan
        log.debug("doc tuong: %s", e)
        return None


def predict_return(ctx, d):
    """Gio ve (epoch) tinh ngay luc gui = gui + 2 x thoi gian di + tru luong / toc do | None. Ghi vao d['pred_*']."""
    m = _mem(ctx)
    if not (m and d.get("travel") and d.get("level")):
        return None
    try:
        from bot import gather_dur
        p = gather_dur.rate_predict(m, ctx.dev.idx, d["type"], d["level"], d.get("tab"),
                                    ctx.cfg.get("gather", {}).get("mine_caps"), d.get("heroes"), d.get("amount"))
    except Exception as e:      # noqa: BLE001
        log.debug("du doan gio ve: %s", e)
        return None
    if not p:
        return None
    d["pred_done"] = d["t"] + d["travel"] + p[0]
    d["pred_return"] = d["pred_done"] + d["travel"]
    log.info("  du doan ve luc %s (thu thap %d phut, he so theo %s)",
             time.strftime("%H:%M:%S", time.localtime(d["pred_return"])), round(p[0] / 60), p[1])
    return d["pred_return"]


def read_travel(img, g):
    """Thoi gian di (giay) tren man quan doan | None."""
    return ocr.seconds(ocr.text(img, tuple(g.get("travel_roi", [350, 905, 72, 15])), "0123456789:"))


def _dispatches(ctx):
    """Cac lan gui gan day (state.json 'dispatches', giu qua cac lan ghe) + lan gui trong luot nay."""
    st = getattr(ctx, "store", None)
    out = list((st.inst(ctx.dev.idx).get("dispatches") or []) if st else [])
    last = getattr(ctx, "last_dispatch", None)
    if last and last not in out:
        out.append(last)
    return out


def remember_tile(ctx, d):
    m = _mem(ctx)
    if not m or not d or not d.get("xy"):
        return
    keep = [e for e in _tiles(ctx) if d["t"] - e[2] <= _block_min(ctx) * 60]
    m.set_fact(ctx.dev.idx, TILES_KEY, [*keep, [*d["xy"], round(d["t"])]])


def record_dispatch(ctx, d):
    """Hien ngay doi vua gui len web (timeline: xuat phat -> toi mo -> thu thap xong -> ve thanh), khong cho
    'observe' cuoi luot (chu du an 2026-11-20: "gui quan di thu thap chua thay timeline"). observe se thay
    bang so doc OCR va giu lai thong tin mo (loai/cap/tru luong) qua 'dispatches'."""
    st = getattr(ctx, "store", None)
    if not st or not d:
        return
    t = d["t"]
    m = {"state": "marching", "remaining": d.get("travel"), "depart_at": t, "type": d["type"], "level": d["level"],
         "amount": d.get("amount"), "load": d.get("load"), "travel": d.get("travel"), "provisional": True}
    if d.get("travel"):
        m["arrive_at"] = t + d["travel"]
    m.update({k: d[k] for k in ("pred_done", "pred_return") if d.get(k)})
    cur = st.inst(ctx.dev.idx)
    disp = [x for x in (cur.get("dispatches") or []) if t - x.get("t", 0) < 86400][-9:] + [dict(d)]
    st.update(ctx.dev.idx, marches=(cur.get("marches") or []) + [m], dispatches=disp,
              march_used=(cur.get("march_used") or 0) + 1)


def _mem(ctx):
    return getattr(ctx, "mem", None)


def hq_level(ctx):
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    hq = st.get("hq_level")
    if hq is None and _mem(ctx):
        hq = _mem(ctx).fact(ctx.dev.idx, "hq_level")
    return hq


HERO_BRIGHT = 0.45          # ti le diem sang trong o tuong: the tuong 0.65-0.85, o trong "+" 0.04-0.27


def has_heroes(img):
    """(ham thuan) Man "Cai dat Quan doan": quan doan dang chon co it nhat 1 the tuong o 3 o tuong?"""
    from bot.modules import teams
    if getattr(img, "shape", None) is None:
        return False
    for x, y in teams.HERO_SLOTS:
        v = cv2.cvtColor(img[y - 60:y + 60, x - 35:x + 35], cv2.COLOR_BGR2HSV)[..., 2]
        if float((v > 140).mean()) > HERO_BRIGHT and not teams.plus_at(img, (x, y)):
            return True
    return False


def pick_legion(ctx, g, amount=None):
    """Man "Cai dat Quan doan" sau Xuat chinh toi mo. -> "keep" | so tab | "recommended" | None (khong tab nao co tuong).
    Chu du an 15/12 (thu tu dung): bam lan luot tab 1..5, chon tab DAU TIEN co tuong (quan doan ranh; dang di / chua lap =
    3 o "+") ma tai trong >= tru luong mo `amount`. Khong tab nao du -> bam "Doi hinh de xuat" (tren tab co tuong tai
    trong lon nhat, de de xuat dung quan doan ranh); de xuat van khong du thi buoc sau (luat load_ge_mine) quay ra tim mo
    cap thap hon. Tai khoan trong gather.keep_formation_accounts (#1, doi hinh tu xep) khong bam de xuat: giu tab co tuong
    tai trong lon nhat. amount None (mo lien minh, khong doc duoc tru luong) -> tab dau tien co tuong nhu cu (08/12).
    gather.always_pick_tab false: tab dang mo co tuong (va du tai) thi giu nguyen."""
    from bot.modules import rebels
    idx = getattr(getattr(ctx, "dev", None), "idx", None)
    cfg = getattr(ctx, "cfg", None) or {}
    keep = idx in cfg.get("main_accounts", []) or (       # tick tai khoan chinh 24/12
        idx in g.get("keep_formation_accounts", [1]) and (cfg.get("account") or {}).get("main") is not False)

    def enough(img):
        if not has_heroes(img):
            return False, None
        if not amount:
            return True, None
        load = read_load(img, g)
        return bool(load and load >= amount), load

    if not g.get("always_pick_tab", True) and enough(ctx.shot())[0]:
        log.info("  quan doan dang chon co tuong -> giu doi hinh")
        return "keep"
    tab = ctx.find("rebels/tab_odin", th=0.75)
    ty = tab[1] if tab else 424
    cap_y = int(ty) + 21              # dong "dang xep/suc chua" ngay duoi hang tab
    best = None                       # (tai trong, tab) tab co tuong tai lon nhat
    held = getattr(ctx, "reserved_legion", None)
    if held and getattr(ctx, "reserve_probe", False):
        # 23/12 (chu du an "gui not di"): chi con 1 quan doan ranh. Doi de danh dang o nha -> chinh no la doi ranh, giu;
        # dang di ngoai -> doi con lai khong giu duoc gi cho phan quan -> gui di
        ctx.tap(rebels.LEGION_TABS[held], ty, wait=1.2)
        if has_heroes(ctx.shot()):
            log.info("  quan doan %s (de danh cho phan quan) la doi ranh cuoi cung - giu lai", held)
            ctx._reserve_home = True
            return None
        log.info("  quan doan %s dang di ngoai - gui not quan doan con lai di thu thap", held)
        held = None
    for k, x in rebels.LEGION_TABS.items():
        if k == held:
            log.info("  quan doan %s de danh cho phan quan - khong gui thu thap", k)
            continue
        ctx.tap(x, ty, wait=1.2)
        img = ctx.shot()
        if _mem(ctx) and has_heroes(img):
            note_caps(ctx, read_caps(img, cap_y))
        ok, load = enough(img)
        if ok:
            log.info("  chon tab quan doan %s (co tuong%s)", k, f", tai trong {load} >= mo {amount}" if amount else "")
            return k
        if load is not None:
            log.info("  tab quan doan %s: tai trong %s < mo %s", k, load, amount)
            if best is None or load > best[0]:
                best = (load, k)
        elif amount and has_heroes(ctx.shot()):
            best = best or (0, k)     # co tuong nhung khong doc duoc tai trong
    if best is None:
        log.info("  khong tab quan doan nao co tuong")
    if keep:
        if best is None:
            return None
        ctx.tap(rebels.LEGION_TABS[best[1]], ty, wait=1.2)
        log.info("  tai khoan tu xep doi hinh: giu tab %s (tai %s) - khong bam Doi hinh de xuat", best[1], best[0])
        return best[1]
    if not g.get("recommend_empty", True):
        if best is None:
            return None
        ctx.tap(rebels.LEGION_TABS[best[1]], ty, wait=1.2)
        return best[1]
    if best is not None:
        ctx.tap(rebels.LEGION_TABS[best[1]], ty, wait=1.2)
    ctx.tap_tpl("gather/btn_recommended", wait=1.0)
    log.info("  khong tab nao du tai -> bam Doi hinh de xuat%s", f" (tren tab {best[1]})" if best else "")
    return "recommended"


def cfg_rebels(ctx):
    return ctx.cfg.get("rebels") or {}


def rebels_reserve(ctx):
    """So quan doan DE DANH cho buoc phan quan (0|1): phan quan can 1 quan doan ranh nhung thu thap lap day ca 5/5 truoc nen buoc
    rebels luon 'het quan doan ranh' (#1 2026-11-22: 4 lan ghe lien tiep). Chi de khi phan quan con den han (nha chinh >=
    rebels.min_hq_level, chua du luot/ngay) va khong tat reserve_legion. Ghi ra facts de agent (planning) tinh dung doi ranh."""
    cfg = ctx.cfg
    rc = cfg.get("rebels", {})
    m = _mem(ctx)
    from bot import gather_race
    from bot.modules import warday
    if getattr(ctx, "no_reserve", False):   # 07/12: hut tai nguyen -> gui HET quan doan ra ngoai
        r = 0
    elif not m or not rc.get("reserve_legion", True) or not cfg.get("modules", {}).get("rebels", True):
        r = 0
    elif gather_race.full_send(ctx):   # 31/12: cac gio cuoi truoc dua thu thap -> gui het
        r = 0
    elif warday.gather_day(cfg):   # chu du an 2026-11-23: thu 2 = ngay thu thap -> moi quan doan di thu thap
        r = 0
    else:
        from bot import scheduler
        # Chu du an 07/12 (#1 5 quan doan nhung thuong chi gui 4): chi de danh khi phan quan HOM NAY da tung het quan
        # doan ranh (fact rebels_starved, ghi o rebels.attack) - phan quan chua bao gio thieu quan doan -> gui het.
        starved = m.fact(ctx.dev.idx, "rebels_starved")
        since = scheduler.last_reset(time.time(), scheduler.sched_cfg(cfg)["daily_reset_utc"])
        # 19/12 (#1 22:17 thu thap gui luon quan doan 1 khi phan quan moi 2/10 luot -> Lv.30 va Lv.25 deu thieu luc
        # chien ca dem): may co bang legion_levels -> de danh doi manh nhat toi khi DU luot ngay, khong cho thieu moi de
        need = bool(rc.get("legion_levels")) or (starved and float(starved) >= since)
        r = 1 if (need and scheduler.rebels_ready(m, ctx.dev.idx, cfg)[0]) else 0
        from bot.modules import rebels
        if r and not rebels.can_attack_soon(m, ctx.dev.idx, rc):
            log.info("Phan quan: moi cap dang bi khoa (vua khong du luc chien) -> khong de danh quan doan")
            r = 0
    if m:
        m.set_fact(ctx.dev.idx, "rebels_reserve", r)
    return r


def sync_memory(ctx):
    """Chu ky tri nho: doi (cap nha chinh, so lan tuong tang cap) -> xoa loai mo bi khoa da nho de thu lai."""
    m = _mem(ctx)
    if not m:
        return
    idx = ctx.dev.idx
    sig = [hq_level(ctx), m.fact(idx, "hero_ups", 0)]
    old = m.fact(idx, "gather_sig")
    if old == sig:
        return
    log.info("gather: nha chinh / tuong doi %s -> %s - thu lai loai mo bi khoa", old, sig)
    m.set_fact(idx, "gather_sig", sig)
    for t in GATHER_TYPES:
        m.set_fact(idx, f"gather_locked:{t}", None)


HOLD_KEY = "gather_hold:{}:{}"       # fact: (loai, cap) tam bo toi moc nay (mo bi chiem / tranh chap / khong tim thay)


def hold(ctx, rtype, lv, result):
    """P3: tim kiem luon tra lai mo GAN NHAT -> mo bi chiem / tranh chap / khong co thi lan ghe sau cung vay. Nho
    (loai, cap) toi moc gather_rules.skip_until de khong lap vo ich qua cac lan ghe."""
    m = _mem(ctx)
    kind = {OCCUPIED: "occupied", CONTESTED: "contested", NOT_FOUND: "not_found"}.get(result)
    until = gather_rules.skip_until(kind, time.time(), ctx.cfg["gather"]) if kind else None
    if m and until:
        m.set_fact(ctx.dev.idx, HOLD_KEY.format(rtype, lv), [round(until), kind])


def _mine_secs(ctx, rtype, lv):
    """Thoi gian vet mo theo toc do da hoc cua tai khoan (+5 % vi chua biet doi nao di) | None (dung bang du phong)."""
    try:
        from bot import gather_dur
        p = gather_dur.rate_predict(_mem(ctx), ctx.dev.idx, rtype, lv, None, ctx.cfg.get("gather", {}).get("mine_caps"))
    except Exception as e:      # noqa: BLE001
        log.debug("thoi gian vet mo: %s", e)
        return None
    return p[0] * 1.05 if p and p[1] != "goc" else None


def in_book(ctx, rtype, lv):
    from bot import gather_race, minebook
    return bool(gather_race.racing(ctx) and minebook.options(ctx, rtype, lv))


def skip_reason(ctx, rtype, lv, now=None):
    """Ly do bo (loai, cap) TRUOC khi mo bang tim kiem | None: dang tam bo (hold) hoac doi minh dang di toi mo do."""
    now = now or time.time()
    m = _mem(ctx)
    h = m.fact(ctx.dev.idx, HOLD_KEY.format(rtype, lv)) if m else None
    from bot import war_recall
    dead = war_recall.next_deadline(m, ctx.dev.idx, ctx.cfg, now) if m else None
    if dead is not None and war_recall.too_long(lv, now, dead, secs=_mine_secs(ctx, rtype, lv)):
        return "ve sau gio chien tranh (0h UTC)"      # 26/12: linh o ngoai mo se bi tan cong
    if (h and h[0] > now or gather_rules.own_target(_dispatches(ctx), rtype, lv, now)) and in_book(ctx, rtype, lv):
        return None                               # 31/12: mo tim kiem ra dang bi chiem, nhung so con mo khac cung cap
    if h and h[0] > now:
        return f"tam bo ({h[1]}) toi {time.strftime('%H:%M', time.localtime(h[0]))}"
    d = gather_rules.own_target(_dispatches(ctx), rtype, lv, now)
    if d:
        _ev(ctx, "own_skip", rtype, lv)
        return f"doi minh dang di toi mo nay (toi luc {time.strftime('%H:%M:%S', time.localtime(d['t'] + d['travel']))})"
    return None


LOAD_ROI = (90, 836, 300, 24)   # ca dong "Tai trong quan doi:N" (chu can giua -> so dai lan sang trai)


def parse_load(s):
    """'Tai trong quan d6i:3087951 Qap' -> 3087951. Lay so sau dau ':' cuoi; khong co ':' -> day so dai nhat
    (>= 4 chu so). None neu khong doc duoc. #1 29/11: vung cu 50 px chi bat 5 chu so giua (3087951 -> 8795)."""
    s = (s or "").replace(",", "").replace(".", "")
    m = re.search(r":\s*(\d{3,})", s)
    if m:
        return int(m.group(1))
    runs = re.findall(r"\d{4,}", s)
    return int(max(runs, key=len)) if runs else None


def read_load(img, g=None):
    roi = tuple((g or {}).get("load_roi") or LOAD_ROI)
    return parse_load(ocr.text(img, roi))


CAP_FACT = "legion_cap"       # {"cap": [tank, xe, linh], "at": [..]}: suc chua lon nhat 1 quan doan theo loai quan
CAP_ROIS = ((112, 112), (266, 108), (408, 118))    # (x, w) 3 o "dang xep/suc chua" (27/12: o cu cat mat chu so -> tank khong bao gio doc duoc, 27850 thanh 2785)
CAP_MIN, CAP_MAX = 200, 500000


def parse_cap(s):
    """Ham thuan: '5111398/111,398' -> 111398 (so SAU dau '/'; phia truoc co the dinh icon). Ngoai khoang -> None."""
    m = re.search(r"/\s*(\d{3,})\s*$", (s or "").replace(",", "").replace(".", "").strip())
    v = int(m.group(1)) if m else 0
    return v if CAP_MIN <= v <= CAP_MAX else None


def read_caps(img, y):
    """Suc chua [tank, xe tang, quan linh] cua quan doan dang chon; o nao khong doc duoc -> None."""
    def one(x, w):
        return parse_cap(ocr.text(img, (x, y - 2, w, 28), "0123456789/", scale=3, psm=7))
    caps = [one(x, w) for x, w in CAP_ROIS]
    return [caps[0] or one(60, 105)] + caps[1:]        # man quan doan khong co hang tab lui ve trai 50 px


def note_caps(ctx, caps, now=None):
    """Chu du an 23/12: muc luyen theo quan doan CHINH -> nho suc chua LON NHAT tung loai (qua LOAD_WINDOW_S thi thay)."""
    m = _mem(ctx)
    if not m or not any(caps):
        return
    now = now or time.time()
    cur = m.fact(ctx.dev.idx, CAP_FACT) or {}
    cap, at = list(cur.get("cap") or [None] * 3), list(cur.get("at") or [0] * 3)
    for k, v in enumerate(caps):
        if v and (not cap[k] or v >= cap[k] or now - at[k] > LOAD_WINDOW_S):
            cap[k], at[k] = v, now
    m.set_fact(ctx.dev.idx, CAP_FACT, {"cap": cap, "at": at})


LOAD_WINDOW_S = 3 * 86400     # tai trong lon nhat cua cac quan doan duoc nho toi da 3 ngay


def note_load(ctx, load, rtype=None):
    """Nho tai trong LON NHAT trong cac quan doan da thay. Moi doi gui di dung 1 quan doan (1..5) co tai
    trong rieng: #1 2026-11-22 doc 44767 / 72383 / 75495 / 289534 / 517590 trong cung 1 gio. Cai da dung 'tai trong lan truoc'
    lam bo qua cap cao khi quan doan nho vua di."""
    m = _mem(ctx)
    if not m or not load:
        return
    now = time.time()
    # chu du an 09/12: TAI TRONG PHU THUOC LOAI TAI NGUYEN (cung doi: hop kim 90K, kim loai 1,8M) -> nho rieng tung loai
    for key in ([f"march_load_max:{rtype}"] if rtype else []) + ["march_load_max"]:
        cur = m.fact(ctx.dev.idx, key)
        if not cur or load >= cur[0] or now - cur[1] > LOAD_WINDOW_S:
            m.set_fact(ctx.dev.idx, key, [int(load), now])


def max_load(ctx, rtype=None):
    """Tai trong lon nhat da thay. rtype: THEO LOAI (chua tung doc loai do -> None = chua biet, khong loc truoc, tim tu cap cao);
    khong rtype: chung (cu, chi dung cho test / noi khong biet loai)."""
    m = _mem(ctx)
    if not m:
        return None
    if rtype:
        cur = m.fact(ctx.dev.idx, f"march_load_max:{rtype}")
        return cur[0] if cur and time.time() - cur[1] <= LOAD_WINDOW_S else None
    cur = m.fact(ctx.dev.idx, "march_load_max")
    if cur and time.time() - cur[1] <= LOAD_WINDOW_S:
        return cur[0]
    return m.fact(ctx.dev.idx, "march_load")


def too_big_known(ctx, rtype, lv, min_lv):
    """Tri nho: mo (loai, cap) day co dung tich > tai trong cua BAT KY quan doan nao da thay -> khong quan doan nao cho het
    -> bo qua KHONG can mo ban do. Cap thap nhat luon thu (de doc lai tai trong khi linh tang). Quan doan nho hon thi mo
    ban do roi bo (TOO_BIG) tung lan, khong ghi nho."""
    m = _mem(ctx)
    if not m or lv <= min_lv:
        return False
    caps = ((getattr(ctx, "cfg", None) or {}).get("gather") or {}).get("mine_caps")
    # 28/11: bang co dinh truoc, tri nho OCR cu chi du phong
    cap = gather_rules.table_cap(caps, rtype, lv) or m.fact(ctx.dev.idx, f"mine_cap:{rtype}:{lv}")
    load = max_load(ctx, rtype)
    return bool(cap and load and load < cap)


def needed(ctx, g, sent_types=None):
    """25/12: loai tai nguyen nha chinh dang thieu (hq_plan.need) -> tim mo loai do truoc (farm truoc day 7 ngay gui 0 doi
    lay dau trong khi #6 cho 990K dau)."""
    if not g.get("need_first", True) or not getattr(ctx, "mem", None):
        return []
    try:
        from bot import hqplan
        p, have = hqplan.load(ctx), hqplan.have(ctx)
        first = gather_rules.needed_types(hqplan.lab_need(ctx), have, sent_types)      # So Cong Nghe truoc nha chinh
        return first + [t for t in gather_rules.needed_types(p.need if p else None, have, sent_types) if t not in first]
    except Exception as e:     # noqa: BLE001 - khong doc duoc ke hoach -> thu tu cu
        log.debug("needed loi %s", e)
        return []


def bottleneck(ctx, g):
    """31/12: khong ai noi ro thieu loai nao -> tu suy ra tu kho + doi dang ve + viec dang dung (aowbot.domain.shortage).
    Chi trong cac loai chu du an cho di (gather.priority). -> loai | None."""
    m = _mem(ctx)
    if not g.get("infer_need", True) or not m:
        return None
    try:
        from bot import hqplan
        idx, now = ctx.dev.idx, time.time()
        blocked = [ten for key, ten in (("train_nores", "huan luyen"), ("research_nores", "nghien cuu"))
                   if float((m.fact(idx, key) or {}).get("until") or 0) > now]
        st = getattr(ctx, "store", None)
        coming = shortage.incoming((st.inst(idx).get("marches") if st else None) or [])
        s = shortage.infer(hqplan.have(ctx), coming, blocked, g["priority"])
    except Exception as e:     # noqa: BLE001 - suy luan hong -> thu tu cu
        log.debug("bottleneck loi %s", e)
        return None
    if s and getattr(ctx, "_bottleneck_said", None) != s.why:
        ctx._bottleneck_said = s.why
        log.info("Thu thap: suy ra dang thieu %s - %s -> tim loai nay truoc", s.kind, s.why)
    return s.kind if s else None


def war_blocked(ctx):
    """12/12 (chu du an: "ngay chien tranh khong gui quan thu thap"): cua so chien tranh dang mo -> KHONG gui quan di thu thap
    o BAT KY duong nao (runner chi chan buoc gather; day chan ca hut tai nguyen gui lai, so tan, mo lien minh, agent)."""
    try:
        from bot import scheduler
        return bool(scheduler.war_blocks(getattr(ctx, "mem", None), ctx.dev.idx, "gather", ctx.cfg, time.time()))
    except Exception as e:     # noqa: BLE001 - khong doc duoc lich thi khong chan
        log.debug("war_blocked loi %s", e)
        return False


def run(ctx, limit=None):
    """limit: gui toi da N doi roi dung (agent gui tung doi, xac minh tung lan - B4); None = toi khi day."""
    from bot import gather_race, scheduler
    g = ctx.cfg["gather"]
    if war_blocked(ctx):
        log.info("Thu thap: ngay chien tranh - khong gui quan thu thap")
        m = _mem(ctx)
        w = scheduler.war_window(m, ctx.dev.idx, ctx.cfg, time.time()) if m else None
        if w:       # agent cuoi luot khong doi gui nua (26/12: ghe #11 lai moi 2,5 phut suot cua so)
            m.set_fact(ctx.dev.idx, "gather_war_until", w.end)
        return 0
    m = _mem(ctx)
    home = scheduler.home_until(m, ctx.dev.idx, time.time())
    if home:        # 30/12: vua bi danh, da co khien -> quan o nha (agent cung khong doi gui toi moc do)
        log.info("Thu thap: vua bi tan cong - giu quan o nha toi %s", time.strftime("%H:%M", time.localtime(home)))
        m.set_fact(ctx.dev.idx, "gather_war_until", home)
        return 0
    if limit is None:                  # P13b: mo lien minh hoan tu buoc lien minh -> gui cuoi luot, ngay truoc thu thap
        try:
            from bot.modules import alliance
            alliance.ally_mine_end(ctx)
        except Exception as e:         # khong de mo lien minh lam hong thu thap
            log.warning("Mo lien minh cuoi luot: loi %s", e)
    max_lv, min_lv = g["max_level"], g["min_level"]
    # Chu du an 2026-11-19: tai trong doi phai >= mo; truoc nha chinh cap 9 (du 3 nha linh) doi khong cho het
    # noi mo cap 1 -> khong di thu thap, de thoi gian cho nhiem vu trong can cu.
    hq, min_hq = hq_level(ctx), g.get("min_hq_level", 0)
    if g.get("load_ge_mine", True) and hq is not None and hq < min_hq:
        log.info("Nha chinh cap %d < %d: tai trong doi chua du cho mo nao - bo qua thu thap", hq, min_hq)
        return 0
    ctx.ensure_world()
    sync_memory(ctx)
    mem, idx = _mem(ctx), ctx.dev.idx
    reserve = rebels_reserve(ctx)
    from bot.modules import rebels
    ctx.reserved_legion = rebels.top_legion(cfg_rebels(ctx)) if reserve else None   # 18/12: de danh DUNG doi manh nhat (#1)
    ctx.reserve_probe = ctx._reserve_home = False
    exhausted = set()
    ctx._gather_exhausted = exhausted
    ctx._gather_under_done = set()       # (loai, cap) da quay ra 1 lan vi doi cho duoc cap cao hon
    own_hits = collections.Counter()   # P13g: so lan "Tim" ra lai mo cua chinh minh, theo loai
    sent = attempts = 0
    sent_types = {}
    unknown_reads = 0
    result = ctx._race = None
    g = {**g, "priority": gather_race.priority(ctx, g["priority"])}
    while attempts < g.get("max_attempts", 40):
        mv = ctx.read_marches()
        if mv:
            used, total = mv
            if used >= total:
                log.info("Da day doi hanh quan %d/%d - xong", used, total)
                break
            if reserve and used >= total - reserve:
                if ctx.reserved_legion and not ctx._reserve_home:      # xem doi de danh co dang o nha khong (pick_legion)
                    ctx.reserve_probe = True
                else:
                    log.info("Hanh quan %d/%d: de %d quan doan cho phan quan - dung gui thu thap", used, total, reserve)
                    break
        else:
            unknown_reads += 1
            if sent >= g.get("fallback_march_slots", 1):
                log.warning("Khong doc duoc 'Hanh quan x/y'; da gui %d doi (fallback) - dung", sent)
                break
        result = None
        tops = {}
        need = needed(ctx, g, sent_types)
        for rtype in dict.fromkeys(need + list(g["priority"])):
            if mem and mem.fact(idx, f"gather_locked:{rtype}"):
                continue                      # tri nho: loai nay chua du cap nha chinh de thu thap
            if not any(gather_rules.table_cap(g.get("mine_caps"), rtype, x) for x in range(min_lv, max_lv + 1)):
                continue                      # 31/12: tran cap mo thap hon cap thap nhat cua loai nay (hop kim tu cap 3, dau tu 2)
            top = max_lv
            if g.get("load_ge_mine", True):
                # chu du an 2026-11-28: tru luong co dinh theo bang -> bat dau NGAY tu cap cao nhat ma quan doan tai trong
                # lon nhat da ghi nhan cho het (khong mo ban do thu cap 8, 7... vo ich)
                top = gather_rules.best_level(g.get("mine_caps"), rtype, max_load(ctx, rtype), max_lv, min_lv)
                if top is None:
                    log.info("  %s: tai trong %s khong cho het cap thap nhat - bo loai nay", rtype, max_load(ctx, rtype))
                    continue
            tops[rtype] = top
        order = [p for t in need for p in gather_rules.search_order([t], {k: v for k, v in tops.items() if k == t}, min_lv)]
        order += gather_rules.search_order(g["priority"], {k: v for k, v in tops.items() if k not in need}, min_lv)
        soft = None if need else bottleneck(ctx, g)
        if soft:
            order = gather_rules.soft_order(order, soft, tops, min_level=min_lv)
        order = gather_race.arrange(ctx, order, lambda t, x: (t, x) not in exhausted
                                    and not (g.get("load_ge_mine", True) and too_big_known(ctx, t, x, min_lv))
                                    and not skip_reason(ctx, t, x),
                                    fits=lambda t, x: not (g.get("load_ge_mine", True) and too_big_known(ctx, t, x, min_lv)))
        if not order and ctx._race:
            break
        for rtype, lv in order:     # 08/12: cap truoc, roi loai
            if (rtype, lv) in exhausted:
                continue
            if g.get("load_ge_mine", True) and too_big_known(ctx, rtype, lv, min_lv):
                log.info("  %s cap %d: tri nho - mo lon hon tai trong doi, bo qua", rtype, lv)
                exhausted.add((rtype, lv))
                continue
            why = skip_reason(ctx, rtype, lv)
            if why:
                log.info("  %s cap %d: %s - bo qua", rtype, lv, why)
                exhausted.add((rtype, lv))
                continue
            attempts += 1
            result = from_book(ctx, rtype, lv, max_lv) or try_dispatch(ctx, rtype, lv, max_lv)
            log.info("  %s cap %d -> %s", rtype, lv, result)
            _ev(ctx, {OK: "sent"}.get(result, result), rtype, lv)
            if result in (OCCUPIED, CONTESTED, NOT_FOUND):
                hold(ctx, rtype, lv, result)
            if result == OK:
                sent_types[rtype] = sent_types.get(rtype, 0) + 1
                sent += 1
                break
            if result == UNDER:      # max_load vua cap nhat -> vong ngoai tinh lai cap bat dau
                break
            if result in (FULL, NO_TROOPS, NO_SEARCH):
                break
            if result == LOCKED:  # ca loai mo bi khoa theo cap -> bo moi cap cua loai nay (nho toi khi nha chinh len cap)
                exhausted.update((rtype, x) for x in range(min_lv, max_lv + 1))
                if mem:
                    mem.set_fact(idx, f"gather_locked:{rtype}", True)
                continue
            if result == TOO_BIG:
                load_ = getattr(ctx, "_gather_load", None)
                # P7-1: cap thap hon ma bang van > tai trong -> bo luon (khong mo ban do tung cap)
                skip = gather_rules.too_big_levels(g.get("mine_caps"), rtype, load_, lv, min_lv)
                if skip:
                    log.info("  %s: quan doan ranh (tai %s) khong cho het cap %s - bo qua", rtype, load_,
                             ",".join(map(str, skip)))
                    exhausted.update((rtype, x) for x in skip)
            if result in (NOT_FOUND, ERROR, TOO_BIG, UNREAD, OWN, CONTESTED, OCCUPIED, BADLEVEL, EARLY):
                exhausted.add((rtype, lv))
            if result == OWN:        # P13g: trung mo vua chiem -> ha cap; van trung -> bo loai nay
                own_hits[rtype] += 1
                if own_hits[rtype] >= g.get("same_mine_type_limit", 2):
                    log.info("  %s: %d lan tim ra mo cua minh -> bo loai nay", rtype, own_hits[rtype])
                    exhausted.update((rtype, x) for x in range(min_lv, max_lv + 1))
        if result == UNDER:
            continue
        if result == OK:
            if limit is not None and sent >= limit:
                break
            time.sleep(1.0)
            continue
        if ctx._reserve_home:
            log.info("Thu thap: giu doi manh nhat cho phan quan")
        elif result == FULL:
            log.info("Game bao het doi hanh quan - xong")
        elif result == NO_SEARCH:
            log.error("Khong thay nut tim kiem (kinh lup) - kiem tra anh mau gather/btn_search.png")
        elif result == NO_TROOPS:
            log.warning("Het linh ranh - khong lap day duoc cac doi con lai")
        else:
            log.warning("Moi loai/moi cap deu khong tim duoc mo - dung")
        break
    gather_race.after_run(ctx, result not in (OK, FULL, NO_TROOPS))
    log.info("Gui quan: %d doi moi", sent)
    ctx.ensure_city()
    return sent
