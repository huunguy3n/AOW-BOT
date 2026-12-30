"""Nang cap cong trinh tu menu cong trinh / man "Tang cap" (dung cho nhiem vu va xay theo nhiem vu).

Man Tang cap (540x960): tieu de + "Cap hien tai N"; dieu kien chua dat co nut "Nhay" -> sang cong trinh do;
nut PHAI "Tang cap" (co dong ho). Nhieu dong chua dat -> "Nhay" cua DONG DAU (P13m, first_jump); chi con thieu tai
nguyen (dong "Nhan cang nhieu" - khong bam) -> "Tang cap" -> popup "Thieu tai nguyen" -> bot/resources.py ("Dung dao
cu", khong kim cuong / khong mua). KHONG BAO GIO bam "Tang cap ngay" (nut trai, ton kim cuong) TRU khi dong duoi ghi
"Mien phi" va khong co so (chu du an 2026-11-22; free_instant_button).

P13m t108u: nang nha chinh 7 -> 8 hien bang "het giai doan tan thu" -> bot/novice_popup.py bam "Xac nhan", roi bam
"Tang cap" (nut co dong ho) tiep - khong bao gio "Tang cap ngay".
"""
import os, re, time, logging
from aowbot.domain.blockers import normalize
from bot import hqlevel, novice_popup, ocr, resources

log = logging.getLogger("aow")
LEVEL_ROI = (180, 148, 180, 26)   # "Cap hien tai N"
BUILDER_ROI = (62, 128, 36, 20)   # "x/y" tho xay canh icon bua (goc trai thanh pho)


def builders(ctx, img=None):
    """(dang dung, tong) tho xay; None neu khong doc duoc."""
    import re
    img = img if img is not None else ctx.shot()
    v = getattr(ctx, "v", None)
    if v is not None:       # P13f-2: anh chu so quanh icon bua (doc duoc "1/1" ma OCR vung co dinh hay hut)
        from bot import queues
        p = v.find(img, queues.ICONS["build"], th=0.8, roi=queues.COLUMN)
        got = queues.read_count(img, p[0], p[1]) if p else None
        if got:
            return got
    m = re.search(r"(\d)\s*/\s*(\d)", ocr.text(img, BUILDER_ROI, "0123456789/"))
    return (int(m.group(1)), int(m.group(2))) if m else None


SLOTS_KEY, SLOTS_AT = "builder_slots", "builder_slots_at"
SLOTS_TTL_S = 24 * 3600      # doc lai so o tho moi ngay (o thue tam co the het han)


def builder_slots(v, img):
    """Bang "Tao doi ngu" (chu du an 24/12): so o tho DUNG DUOC. O thu 2 khoa ("Thue them ky su" / "Mo khoa" / "Dung
    thu") -> 1; hai o deu co nut lam viec -> 2; khong phai bang nay / khong chac -> None. Ham thuan."""
    from bot import buttons
    if not v.has("build/msg_no_builder"):
        return None
    t = v.find(img, "build/msg_no_builder")
    if not t:
        return None
    tx, ty = t[0], t[1]
    x, y = max(0, tx - 230), ty + 40
    w, h = min(460, img.shape[1] - x), min(240, img.shape[0] - y)
    text = buttons._norm(ocr.text(img, (x, y, w, h), psm=6, scale=2) or "")
    if re.search(r"thue|mo\s*khoa|dung\s*thu", text):
        return 1
    rows = sorted(b.y for b in buttons.find(img, (tx + 110, y, min(150, img.shape[1] - tx - 110), h)))
    return 2 if len(rows) >= 2 and rows[-1] - rows[0] > 60 else None


def note_slots(ctx, img):
    """Dang thay bang tho xay -> nho so o cho tai khoan nay. -> 1 | 2 | None."""
    n, m = builder_slots(ctx.v, img), getattr(ctx, "mem", None)
    if n and m:
        m.set_fact(ctx.dev.idx, SLOTS_KEY, n)
        log.info("Tho xay: tai khoan co %d o tho dung duoc", n)
    return n


def probe_slots(ctx, img):
    """Dang o thanh pho: moi ngay 1 lan cham icon bua o cot trai de mo bang tho xay, doc so o roi dong. KHONG bam nut
    nao trong bang (Tang toc / Dung thu / Mo khoa). -> 1 | 2 | None."""
    from bot import queues
    m = getattr(ctx, "mem", None)
    if not m or not ctx.v.has("build/msg_no_builder"):
        return None
    try:
        if time.time() - float(m.fact(ctx.dev.idx, SLOTS_AT) or 0) < SLOTS_TTL_S:
            return None
    except (TypeError, ValueError):
        pass
    p = ctx.v.find(img, queues.ICONS["build"], th=0.8, roi=queues.COLUMN)
    if not p:
        return None
    m.set_fact(ctx.dev.idx, SLOTS_AT, time.time())
    ctx.tap(p[0], p[1], wait=2.0)
    shot = ctx.shot()
    n = note_slots(ctx, shot)
    if ctx.v.find(shot, "build/msg_no_builder"):
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
    elif n is None:
        ctx.save_debug("builder_panel_unknown")
    ctx.ensure_city()
    return n


def max_builders(ctx, total=None):
    """P13f-1: so tho xay dung duoc = build.max_builders cua may (farm 1, #1 = 2), kep xuong theo y game bao neu it hon.
    KHONG lay y lam so tho (farm game bao 1/2 nhung o thu 2 chua mua). Khong bao gio thue / mua tho."""
    from aowbot.domain import builders as dom
    m = getattr(ctx, "mem", None)
    cfg_max = ctx.cfg.get("build", {}).get("max_builders", 1)
    try:
        seen = m.fact(ctx.dev.idx, SLOTS_KEY) if m else None
    except Exception:  # noqa: BLE001
        seen = None
    cfg_max = seen if seen in (1, 2) else cfg_max      # doc duoc tren bang tho xay thi tin so doc
    if total is None:
        try:
            total = m.fact(ctx.dev.idx, "builders_total") if m else None
        except Exception:  # noqa: BLE001
            total = None
    return dom.effective_max(cfg_max, total)


def builder_state(ctx, img=None):
    """-> (so tho dung duoc dang RANH, (dang xay, tong)) hoac (None, None) neu khong doc duoc."""
    from aowbot.domain import builders as dom
    b = builders(ctx, img) if img is not None else builders(ctx)
    if b is None:
        return None, None
    return dom.idle_count(b[0], min(max_builders(ctx, b[1]), b[1])), b


TITLE_ROI = (90, 94, 360, 50)           # ten cong trinh tren man nang cap


def is_war_hall(title):
    """(ham thuan) "Sanh chien tranh" (OCR chiu meo)."""
    return bool(re.search(r"s\w{1,2}nh\s*ch\w{1,3}n\s*tr", title or ""))


def note_started(ctx):
    """Dem cong trinh da bat dau trong luot ghe (runner: lan thu xay co tien trien khong) -> 'started'."""
    ctx.builds_started = getattr(ctx, "builds_started", 0) + 1
    m = getattr(ctx, "mem", None)
    if m and is_war_hall(getattr(ctx, "last_title", "")):      # chu du an 27/12: xong -> gioi han quan tang (legions.due)
        done = time.time() + (getattr(ctx, "last_build_s", None) or 0)
        m.set_fact(ctx.dev.idx, "war_hall_done", done)
        log.info("Sanh chien tranh: xong thi them linh T3 vao cac quan doan")
    return "started"


def level_glyphs(img):
    """(ham thuan) Cac chu so sau "Cap hien tai" = cum chu trang ben phai nhat -> [(x, y, w, h), ...] trong LEVEL_ROI."""
    import cv2
    import numpy as np
    if not hasattr(img, "shape"):
        return []
    x, y, w, h = LEVEL_ROI
    mask = (img[y:y + h, x:x + w].min(2) > 150).astype(np.uint8)
    # 25/12: so "3" vo thanh 2-3 manh thap hon 9 px -> "13" doc thanh "1" (#5 bi ha 13 -> 1): noi manh theo chieu doc
    mask = cv2.morphologyEx(cv2.copyMakeBorder(mask, 9, 9, 0, 0, cv2.BORDER_CONSTANT), cv2.MORPH_CLOSE,
                            np.ones((9, 1), np.uint8))[9:-9]
    _, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    b = sorted(tuple(int(v) for v in s[:4]) for s in st[1:] if s[3] >= 9 and 3 <= s[2] <= 16)
    if not b:
        return []
    run = [b[-1]]
    for c in b[-2::-1]:
        if run[0][0] - (c[0] + c[2]) > 4:      # khe rong hon khe giua 2 chu so = dau cach truoc so
            break
        run.insert(0, c)
    return run


def screen_level(img):
    """Cap cong trinh tren man Tang cap. Chu du an 19/12 (#11 nha chinh 25 doc thanh 2 -> xay tiep nhu tai khoan moi; "10"
    luon doc thanh "1"): dem so chu so bang hinh, cat sat roi OCR; OCR ra IT chu so hon hinh -> None (khong doan)."""
    import re
    g = level_glyphs(img)
    if g:
        x, y, _, h = LEVEL_ROI
        x0, x1 = g[0][0] - 5, g[-1][0] + g[-1][2] + 5
        t = ocr.text(img, (x + x0, y, x1 - x0, h), "0123456789", scale=4, pad=20)
        if t.isdigit() and len(t) == len(g) and 1 <= int(t) <= MAX_LEVEL:
            return int(t)
    m = re.search(r"(\d+)", ocr.text(img, LEVEL_ROI, "0123456789"))
    lv = int(m.group(1)) if m else None
    if lv is not None and len(g) == 2 and lv < 10:
        log.info("Doc cap cong trinh ra %d nhung tren man co 2 chu so - bo", lv)
        return None
    if lv is not None and not 1 <= lv <= MAX_LEVEL:
        log.info("Doc cap cong trinh ra %d (ngoai 1..%d) - bo", lv, MAX_LEVEL)
        return None
    return lv


MAX_LEVEL = 30   # cap toi da moi cong trinh (chu du an 2026-11-21)
JUMP = "build/btn_jump"
JUMP_ROW_TH = 0.72      # dong dau bi tia sang che bot van tinh (anh chu: nut "Nhan cang nhieu" khop < 0,6)
JUMP_COLUMN = 40        # cac nut "Nhay" nam cung 1 cot


def first_jump(v, img):
    """P13m (chu du an t106u, anh hq_prereq_nhay): nut "Nhay" cua dong dieu kien CHUA DAT DAU TIEN (tren -> duoi)
    -> (x, y) | None. Ham thuan. v.find chi tra nut KHOP CAO NHAT: 3 dong khop 0,997-0,999 nen hay roi vao dong 2/3.
    Chi nhin cac nut khop mau "Nhay" cung cot - "Nhan cang nhieu" (dong tai nguyen) va "Tang cap ngay" khong khop."""
    best = v.find(img, JUMP)
    if not best:
        return None
    find_all = getattr(v, "find_all", None)
    rows = find_all(img, JUMP, th=JUMP_ROW_TH) if find_all else []
    p = min([r for r in rows if abs(r[0] - best[0]) <= JUMP_COLUMN] + [best], key=lambda r: r[1])
    return int(p[0]), int(p[1])


def menu_level(img, px, py):
    """Nhan "Xuong Tank Lv.30" phia tren menu cong trinh (icon Tang cap o px, py). OCR nhieu khung, lay so hay gap."""
    import re
    votes = {}
    for roi in ((px - 160, py - 208, 240, 30), (px - 130, py - 205, 200, 24), (px - 150, py - 212, 220, 36)):
        for b in (170, None):
            m = re.search(r"L[vVy]\.?\s*(\d{1,2})", ocr.text(img, roi, bright=b) or "")
            if m and 1 <= int(m.group(1)) <= MAX_LEVEL:
                votes[int(m.group(1))] = votes.get(int(m.group(1)), 0) + 1
    return max(votes, key=votes.get) if votes else None


def menu_busy(img, px, py):
    """Cong trinh dang chon co thanh tien do (dang xay) ngay tren? -> giay con lai | 0 (co thanh, khong doc duoc) | None"""
    from bot.modules.observe import progress_bars
    for bx, by, t in progress_bars(img, roi=(max(0, px - 200), max(0, py - 170), 320, 120)):
        return t or 0
    return None


def inv_capture(ctx, tag):
    """A-INV-1: luu anh man hien tai de dieu tra vi sao nhiem vu khong dan toi man nang cap.
    Toi da 1 anh / ngay / tag / may (logs/inv/<tag>/), KHONG qua save_debug -> khong doi ket qua buoc."""
    import cv2
    d = os.path.join("logs", "inv", tag)
    path = os.path.join(d, time.strftime("%Y%m%d") + f"-i{ctx.dev.idx}.png")
    if os.path.exists(path):
        return None
    try:
        os.makedirs(d, exist_ok=True)
        cv2.imwrite(path, ctx.dev.screencap(tries=1))
        log.info("Dieu tra: luu %s", path)
        return path
    except (OSError, RuntimeError) as e:
        log.debug("inv_capture %s: %s", tag, e)
        return None


PAN_RING = ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1))


def find_plot_lock(ctx, dx=200, dy=300):
    """Tim bieu tuong o khoa lo dat: xem man hien tai roi luot camera theo vong quanh (nhu tim nha chinh)."""
    roi = (40, 150, 460, 700)
    img = ctx.settle()
    pos = (0, 0)
    for step in range(len(PAN_RING) + 1):
        p = ctx.v.find(img, "build/plot_lock", th=0.75, roi=roi)
        if p:
            return p
        if step >= len(PAN_RING):
            break
        nx, ny = PAN_RING[step]
        ctx.dev.swipe(270, 480, 270 + (nx - pos[0]) * dx, 480 + (ny - pos[1]) * dy, 600)
        pos = (nx, ny)
        img = ctx.settle()
    return None


def probe_plot_lock(ctx):
    """Giai doan 1 (chu du an cho phep 2026-11-22: mo lo dat khi KHONG ton kim cuong): camera dang o lo dat khoa ->
    cham o khoa, chup hop thoai + doc chu de biet chi phi. KHONG xac nhan. Tra ve chuoi OCR hop thoai hoac None."""
    p = find_plot_lock(ctx)
    if not p:
        log.info("O khoa lo dat: khong thay bieu tuong tren man")
        inv_capture(ctx, "plot_lock_missing")
        return None
    log.info("O khoa lo dat @%d,%d (%.2f) - mo hop thoai de doc chi phi", p[0], p[1], p[2])
    ctx.tap(p[0], p[1], wait=1.8)
    img = ctx.settle()
    import cv2
    d = os.path.join("logs", "inv", "plot_lock_dialog")
    os.makedirs(d, exist_ok=True)
    cv2.imwrite(os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + f"-i{ctx.dev.idx}.png"), img)
    from bot import ocr
    txt = " | ".join(ocr.text(img, roi, psm=6) or "" for roi in ((0, 150, 540, 400), (0, 400, 540, 400), (0, 760, 540, 200)))
    log.info("O khoa lo dat - hop thoai: %r", txt[:200])
    ctx.back_out(1)
    return txt


FREE_RX = re.compile(r"\bmi\w{1,2}n ph\w{0,2}\b")


def is_free_instant(top, bottom):
    """Nut "Tang cap ngay" CHI duoc bam khi dong duoi ghi "Mien phi" va KHONG co so (gia kim cuong) - chu du an 2026-11-21/22:
    'Tang cap ngay - Mien phi' (0 kim cuong, moc nang cap ngan) thi bam. Ham thuan (text da bo dau, chu thuong)."""
    return "ngay" in top and bool(FREE_RX.search(bottom)) and not re.search(r"\d", bottom)


def free_instant_button(img, up):
    """Nut trai "Tang cap ngay / Mien phi" canh nut "Tang cap" (up = tam nut Tang cap) -> (x, y) | None."""
    from bot import buttons, ocr
    for b in buttons.find(img):
        if abs(b.y - up[1]) > 14 or not 150 < up[0] - b.x < 320:
            continue
        top = buttons._norm(ocr.text(img, (b.x - 70, b.y - 22, 140, 22), scale=3, psm=7, bright=170))
        bottom = buttons._norm(ocr.text(img, (b.x - 60, b.y, 120, 24), scale=3, psm=7, bright=170))
        if is_free_instant(top, bottom):
            return b.x, b.y
    return None


def read_build_time(img, btn):
    """Thoi gian xay ghi duoi nut 'Tang cap' / 'Xay dung' (icon dong ho + 00:00:30) -> giay | None. btn = tam nut.
    Doc 3 lan (Otsu + 2 nguong sang), chi tin khi >= 2 lan cung ra 1 gia tri (icon dong ho hay bi doc thanh so)."""
    from collections import Counter
    x, y = btn[0], btn[1]
    votes = Counter()
    for b in (None, 150, 170):
        t = ocr.seconds(ocr.text(img, (x - 24, y + 7, 74, 26), "0123456789:", scale=4, psm=7, bright=b) or "")
        if t is not None:
            votes[t] += 1
    for v, n in votes.most_common(1):
        if n >= 2:
            return v
    return None


QUICK_IGNORE = frozenset({"observe", "reddots", "upgrade", "construct", "quests", "mainquest"})


def should_quick_wait(pending, busy_total, maxb):
    """(ham thuan) Vua bat dau xay - co DUNG CHO cong trinh ngan xong khong? -> (cho?, ly do).
    P13f-2: con tho dung duoc RANH (busy_total = (dang xay, tong)) -> khong cho, ben goi XAY TIEP NGAY. Moi tho da ban
    va con buoc khac trong luot (pending) -> lam buoc do; runner doc lai tho sau moi buoc, ranh la xay tiep ngay.
    Het tho va khong con viec gi khac -> cho (khong chan ai)."""
    if busy_total is not None and busy_total[0] < min(maxb, busy_total[1]):
        return False, "con tho ranh - xay tiep ngay"
    others = sorted(n for n in (pending or ()) if n not in QUICK_IGNORE)
    if others:
        return False, f"tho dang ban het - lam viec khac ({','.join(others[:4])}), tho ranh la xay tiep"
    return True, ""


SPEEDUP_FREE_RX = r"\bmi\w{1,2}n ph\w{1,2}\b"      # "Mien phi" (OCR eng mat dau)


def free_speedup_button(img, roi=None):
    """Nut 'Mien phi' (0 kim cuong) tren bang Tang toc: nut xanh co chu Mien phi, KHONG co chu so/gia/chu tra phi.
    Ham thuan. -> (x, y) | None. Nut co gia kim cuong / 'Dung' vat pham / 'Tang toc' khong bao gio khop."""
    from bot import buttons
    for b in buttons.with_text(img, SPEEDUP_FREE_RX, roi=roi):
        if not any(ch.isdigit() for ch in b.text):
            return b.x, b.y
    return None


ITEM_USE_RX = r"\bdu\w?ng\b"     # nut "Dung" vat pham (khong khop "Dong" = dong bang); "Mua & Dung" bi is_danger
ITEM_DUR_RX = re.compile(r"(\d{1,3})\s*(phut|ph|p|m|gio|g|h|ngay|d)\b")
ITEM_DUR_UNIT = {"phut": 60, "ph": 60, "p": 60, "m": 60, "gio": 3600, "g": 3600, "h": 3600, "ngay": 86400, "d": 86400}


def item_duration(text):
    """(ham thuan) Chu dong vat pham tang toc ("Tang toc 5 phut", "5m", "1 gio") -> giay | None (khong doc duoc)."""
    from bot.buttons import _norm
    m = ITEM_DUR_RX.search(_norm(text))
    if not m:
        return None
    return int(m.group(1)) * ITEM_DUR_UNIT[m.group(2)] or None


def pick_speedup_item(items, remain_s, cap_s):
    """(ham thuan) items = [(x, y, giay)] vat pham DA CO (nut "Dung"). Chu du an 2026-11-29: con <= cap_s (15 phut) moi
    dung. Uu tien vat pham LON NHAT khong vuot thoi gian con lai (khong phi); khong co thi vat pham NHO NHAT <= cap_s
    (phi it nhat, vd con 3 phut dung goi 5 phut). Khong doc duoc thoi luong -> khong dung. -> (x, y, giay) | None."""
    if remain_s is None or remain_s <= 0 or remain_s > cap_s:
        return None
    ok = [it for it in items if it[2]]
    fit = [it for it in ok if it[2] <= remain_s]
    if fit:
        return max(fit, key=lambda it: it[2])
    small = [it for it in ok if it[2] <= cap_s]
    return min(small, key=lambda it: it[2]) if small else None


def speedup_items(img):
    """Bang Tang toc: cac nut "Dung" (xanh, khong chu Mua / so kim cuong / "Tang toc ngay") + thoi luong doc o dong
    ben trai nut. -> [(x, y, giay | None)]"""
    from bot import buttons
    out = []
    for b in buttons.with_text(img, ITEM_USE_RX):
        if any(ch.isdigit() for ch in b.text):
            continue
        left = max(0, b.x - b.w // 2 - 10)
        row = ocr.text(img, (10, max(0, b.y - 45), max(40, left - 10), 90), psm=6) or ""
        out.append((b.x, b.y, item_duration(row)))
    return out


def use_speedup_items(ctx, remain_s):
    """Bang Tang toc dang mo, thanh tien do con remain_s giay. Chi bam "Dung" vat pham da co (khong bao gio Mua / kim
    cuong / "Tang toc ngay"). -> so lan dung."""
    bc = (getattr(ctx, "cfg", None) or {}).get("build", {})
    cap_s, max_taps = bc.get("item_speedup_under_s", 900), bc.get("item_speedup_max_taps", 6)
    if not cap_s or remain_s is None or remain_s > cap_s:
        return 0
    n = 0
    for _ in range(max_taps):
        img = ctx.shot()
        fb = free_speedup_button(img)       # con <= 5 phut game cho mien phi -> bam mien phi, khong ton vat pham
        if fb:
            ctx.tap(fb[0], fb[1], wait=2.0)
            log.info("Tang toc: con %d s -> bam MIEN PHI", remain_s)
            return n + 1
        it = pick_speedup_item(speedup_items(img), remain_s, cap_s)
        if not it:
            if n == 0:
                log.info("Tang toc: con %d s <= %d s nhung khong co vat pham phu hop (hoac khong doc duoc)", remain_s, cap_s)
            break
        ctx.tap(it[0], it[1], wait=1.5)
        ctx.skip_dialogs()
        n += 1
        remain_s -= it[2]
        log.info("Tang toc: dung vat pham %d s @%d,%d (con ~%d s)", it[2], it[0], it[1], max(0, remain_s))
        if remain_s <= 0:
            break
    return n


def free_speedup(ctx):
    """Cong trinh dang xay co the co moc 'Tang toc - Mien phi': cham thanh tien do tren thanh pho, neu bang Tang toc co nut
    'Mien phi' thi bam. Chu du an 2026-11-29: con <= build.item_speedup_under_s (15 phut) -> dung vat pham tang toc DA CO
    (use_speedup_items). KHONG bao gio bam nut kim cuong / Mua. -> so lan bam."""
    from bot.modules.observe import progress_bars
    ctx.ensure_city()
    bars = progress_bars(ctx.shot())
    if not bars:
        return 0
    n = 0
    for bx, by, t in bars[:2]:
        ctx.tap(bx + 10, by - 12, wait=1.5)
        btn = free_speedup_button(ctx.shot())
        if btn:
            ctx.tap(btn[0], btn[1], wait=2.0)
            ctx.skip_dialogs()
            n += 1
            log.info("Tang toc xay: bam nut MIEN PHI (0 kim cuong)")
        else:
            n += use_speedup_items(ctx, t)
        ctx.back_out(2)
        ctx.ensure_city()
    return n


def quick_wait(ctx):
    """Goi sau khi bat dau 1 cong trinh. -> True khi tho RANH (ben goi xay tiep ngay): con ranh san (nang cap tuc thi /
    tho thu 2 cua #1), vua bam 'Mien phi' xong, hoac vua cho xong cong trinh ngan (chu du an 2026-11-22: 'xay nhanh thi
    xay lien tuc'; thanh tien do <= build.quick_s giay, tran build.quick_total_s giay / luot). False = moi tho da ban."""
    from bot.modules.observe import progress_bars
    bc = ctx.cfg.get("build", {})
    quick, total_cap = bc.get("quick_s", 180), bc.get("quick_total_s", 600)

    def free_now():
        idle, b = builder_state(ctx)
        if idle:
            ctx.last_build_s = None
            log.info("Xay: con tho ranh (%d/%d, dung toi da %d) - xay tiep ngay", b[0], b[1], max_builders(ctx, b[1]))
        return bool(idle), b

    ctx.ensure_city()
    free, b = free_now()
    if free:
        return True
    pressed = 0
    try:
        pressed = free_speedup(ctx)   # P13d-3: co moc 'Mien phi' thi bam (0 kim cuong), roi moi tinh co cho khong
    except Exception as e:            # noqa: BLE001 - loi o day khong duoc lam hong buoc xay
        log.warning("Tang toc mien phi: loi %s", e)
        ctx.ensure_city()
    ctx.ensure_city()
    if pressed:
        free, b = free_now()
        if free:
            return True
    ok_wait, why_wait = should_quick_wait(getattr(ctx, "visit_pending", None), b, max_builders(ctx, b[1] if b else None))
    if not ok_wait:
        log.info("Xay: %s", why_wait)
        return False
    used = getattr(ctx, "_quick_waited", 0.0)
    if quick <= 0 or used >= total_cap:
        return False
    known = getattr(ctx, "last_build_s", None)      # thoi gian xay doc duoc tren man Tang cap / Xay dung truoc khi bam
    ctx.last_build_s = None
    ts = [known] if known else sorted(t for _, _, t in progress_bars(ctx.shot()) if t)
    if not ts or ts[0] > quick or ts[0] + used > total_cap:
        log.info("Xay: %s - khong cho xay lien tuc", f"con {ts[0]} s > {quick} s" if ts else "khong doc duoc thoi gian xay")
        return False
    t0 = time.time()
    deadline = t0 + ts[0] + 6
    log.info("Xay nhanh (con %d s <= %d s) - cho xong de xay tiep", ts[0], quick)
    while time.time() < deadline:
        time.sleep(4)
        ctx.wd_reset(getattr(ctx, "step_limit", None))   # dang cho co chu dich: dem lai watchdog, giu gioi han buoc
        if builder_state(ctx)[0]:
            break
    ctx._quick_waited = used + (time.time() - t0)
    ctx.ensure_city()
    return True


SUCCESS_ROI = (120, 300, 300, 44)   # chu "Tang cap thanh cong!" giua man Tang cap (anh build_blocked #2/#4 22/11)


def upgraded_ok(img):
    """Man Tang cap dang hien "Tang cap thanh cong!"? (OCR, chu trang tren nen mo). Ham thuan tren anh."""
    from aowbot.domain.blockers import normalize
    for b in (200, None):
        s = normalize(ocr.text(img, SUCCESS_ROI, bright=b, psm=7) or "")
        if "thanh cong" in s or ("tang cap" in s and "thanh c" in s):
            return True
    return False


NOVICE_ROUNDS = 2       # bang het tan thu hien lai sau khi bam "Tang cap": xu ly toi da chung nay lan


def press_upgrade_again(ctx, lv):
    """Sau khi xac nhan bang het tan thu: man Tang cap con o cap `lv` -> bam "Tang cap" (nut PHAI, co dong ho). Nut
    trai / co icon kim cuong ("Tang cap ngay") khong bao gio. Man da dong / da len cap = game tu bat dau -> khong bam.
    -> True neu da bam."""
    img = ctx.settle(max_s=2.0)
    up = ctx.v.find(img, "build/btn_upgrade")
    if not up or upgraded_ok(img):
        return False
    now = screen_level(img)
    if lv is not None and now is not None and now != lv:
        return False
    if up[0] < resources.LEFT_X or resources.has_gem(img, ctx.v, up[0], up[1]):
        log.warning("Sau bang tan thu: nut @%d,%d khong phai 'Tang cap' (trai / kim cuong) - khong bam", up[0], up[1])
        return False
    ctx.tap(up[0], up[1], wait=2.0, tpl="build/btn_upgrade")
    resources.retry(ctx, lambda: ctx.tap_tpl("build/btn_upgrade", wait=2.0))
    ctx.skip_dialogs()
    return True


def hq_capped(ctx, img, lv=None):
    """Man dang hien la nang cap NHA CHINH va da toi build.hq_max_level? Lay so lon hon giua cap vua doc va cap da
    nho, de OCR doc hong / doc thap khong lam lot tran (chu du an 08/12: farm dung o 19)."""
    if not ctx.v.find(img, "build/title_hq"):
        return False
    prev = hqlevel.stored(ctx)
    if lv is not None and not hqlevel.sane(prev, lv):   # P14: lan doc vo ly khong duoc kich hoat "da toi gioi han"
        log.warning("Nha chinh: BO lan doc cap %s (dang luu %s)", lv, prev)
        lv = None
    known = [x for x in (lv, prev) if x is not None]
    return bool(known) and max(known) >= ctx.cfg.get("build", {}).get("hq_max_level", 22)


def build_allowed(cfg):
    """(ham thuan) Tai khoan cho phep nang cap cong trinh? = buoc "Xay theo nha chinh" (modules.upgrade) dang bat."""
    return bool(((cfg or {}).get("modules") or {}).get("upgrade", True))


def cap_done(cfg, hq):
    """(ham thuan) Chu du an 19/12: nha chinh da toi gioi han cua farm (build.hq_max_level) -> DUNG xay han, ke ca cong trinh
    phu. Gioi han = cap toi da cua game (tai khoan chinh, 30) thi khong ap dung: cong trinh phu van nang."""
    cap = ((cfg or {}).get("build") or {}).get("hq_max_level", MAX_LEVEL)
    return hq is not None and cap < MAX_LEVEL and int(hq) >= cap


def finished(ctx):
    """Tai khoan da xay xong theo gioi han nha chinh? (cap nha chinh lay tu tri nho)"""
    cfg = getattr(ctx, "cfg", None)
    return cap_done(cfg, hqlevel.stored(ctx)) if cfg and getattr(ctx, "dev", None) is not None else False


SCREEN_WAIT_S = 5.0


TOAST_WAIT_S = 40.0        # thong bao Android xep hang (moi lenh su 1 cai, ~3 s) che hang nut day man


def toast_over(img):
    """(ham thuan) Thong bao noi cua Android ("Superuser granted to Shell", sau khi doi tai khoan) dang che nut day man."""
    if getattr(img, "ndim", 0) != 3:
        return False
    box = img[862:912, 135:405].astype("int16")
    grey = (box.min(axis=2) >= 200) & (box.max(axis=2) - box.min(axis=2) <= 12)
    return bool(grey.mean() >= 0.6)


def wait_screen(ctx, icon_tapped):
    """25/12 (#0 06:06): vua cham "Tang cap", thanh pho DUNG YEN trong luc man nang cap con tai -> settle() tra ve ngay va
    ket luan 'none'. -> cho toi khi THAY nut that; menu van con sau nua thoi gian (cham khong an) -> cham lai 1 lan."""
    img = ctx.settle(max_s=4.0)
    t0, again = time.time(), False
    while time.time() - t0 < (TOAST_WAIT_S if toast_over(img) else SCREEN_WAIT_S):
        if ctx.v.find(img, "build/btn_upgrade") or ctx.v.find(img, "build/btn_jump"):
            return ctx.settle(max_s=1.5)
        ic = ctx.v.find(img, "build/btn_upgrade_icon")
        if ic and not icon_tapped:
            return img
        if ic and not again and time.time() - t0 > SCREEN_WAIT_S / 2:
            again = True
            log.info("Menu cong trinh van con sau khi cham Tang cap - cham lai 1 lan")
            ctx.tap(ic[0], ic[1], wait=0.8)
        time.sleep(0.4)
        img = ctx.shot()
    inv_capture(ctx, "upgrade_no_screen")
    return img


def upgrade_here(ctx, depth=0, max_depth=4, late=False):
    """Dang o menu cong trinh (icon Tang cap) hoac man Tang cap. Tra ve: 'started' | 'hq_cap' |
    'blocked' (thieu dieu kien/tai nguyen/het tho) | 'expanded' (sau 'Nhay' da danh phien quan mo rong lanh tho) |
    'none' (khong phai man nang cap)."""
    cap = ctx.cfg.get("build", {}).get("hq_max_level", 22)
    ctx.settle()   # S1: camera con truot sau 'Den'/'Nhay' -> doc man khi da dung yen (A-INV-1: nut hien ngay sau do)
    ic = ctx.find("build/btn_upgrade_icon", fresh=False)
    if ic and finished(ctx):
        log.info("Nha chinh da toi gioi han %d - dung xay, khong nang cong trinh nao", cap)
        ctx.back_out(1)
        return "hq_cap"
    if ic:
        # chu du an 2026-11-21: cong trinh DANG XAY -> ghi nhan, khong lam lai toi khi xong; Lv.30 = toi da -> bo
        busy = menu_busy(ctx._img, ic[0], ic[1])
        if busy is not None:
            ctx.last_busy = busy
            log.info("Cong trinh dang xay (con %s) - khong lam lai", f"{busy // 3600}h{busy % 3600 // 60:02d}" if busy else "?")
            ctx.back_out(1)
            return "busy"
        lvm = menu_level(ctx._img, ic[0], ic[1])
        if lvm is not None and lvm >= MAX_LEVEL:
            log.info("Cong trinh Lv.%d = cap toi da - bo qua", lvm)
            ctx.back_out(1)
            return "maxed"
        ctx.tap_tpl("build/btn_upgrade_icon", wait=1.5, fresh=False)
    ctx.skip_dialogs()   # vd "Can thoa man dieu kien tien de moi" che man Tang cap (do #5, 2026-11-18)
    img = ctx.shot()
    novice = novice_popup.confirm(ctx, img)    # P13m t108u: bang het tan thu che man Tang cap
    if novice is False:
        return "blocked"
    if novice:
        img = ctx.settle()
    if not (ctx.v.find(img, "build/btn_upgrade") or ctx.v.find(img, "build/btn_jump")) and (ic or not late):
        # 25/12: man nang cap / menu hien tre ("unreached" 11 lan / ngay) -> cho toi khi thay nut that
        img = wait_screen(ctx, bool(ic))
        if not ic and ctx.v.find(img, "build/btn_upgrade_icon"):
            log.info("Menu cong trinh hien tre - doc lai")
            return upgrade_here(ctx, depth, max_depth, late=True)
    if not (ctx.v.find(img, "build/btn_upgrade") or ctx.v.find(img, "build/btn_jump")):
        if depth:      # da 'Nhay' sang cong trinh dieu kien ma khong toi man nang cap (A-INV-1)
            from bot.modules import expand
            if expand.clear_after_jump(ctx):     # 'Nhay' toi phien quan tren o do: danh + nhat vat pham
                return "expanded"
            inv_capture(ctx, f"jump_none_d{depth}")
        return "none"
    lv = screen_level(img)
    is_hq = bool(ctx.v.find(img, "build/title_hq"))
    ctx.last_is_hq = is_hq
    if is_hq and lv is not None:   # nho cap cho huan luyen / web - P13i: qua cong, 1 lan doc khong ha cap
        hqlevel.record(ctx, [(lv, True)], "man nang cap nha chinh (title_hq)")
    if not build_allowed(ctx.cfg):
        # chu du an 15/12 (#1 tat "Xay theo nha chinh" ma van xay): lam theo huong dan game / nhiem vu / nghien cuu deu
        # di qua day -> buoc upgrade tat thi KHONG bam "Tang cap" / "Nhay", dong man nang cap
        log.info("Buoc xay dung (upgrade) dang tat tren tai khoan nay - khong nang cap, dong man")
        ctx.back_out()
        return "blocked"
    from bot import hqplan
    hold = None if getattr(ctx, "lab_go", False) else hqplan.holding(ctx)     # 25/12: So Cong Nghe di truoc nha chinh
    if hold:
        # chu du an 16/12 ("giu dung 1 duong"): nha chinh dang cho DU tai nguyen da biet so can -> moi duong khac (bong
        # bong co le, nhiem vu, lam theo huong dan, nghien cuu) khong bam Tang cap tieu tai nguyen do
        log.info("Khong nang cap: %s - dong", hold)
        ctx.back_out()
        return "blocked"
    if is_hq and hq_capped(ctx, img, lv):
        log.info("Nha chinh (cap %s) da toi gioi han %d - khong nang", lv if lv is not None else "?", cap)
        return "hq_cap"
    if finished(ctx):
        log.info("Nha chinh da toi gioi han %d - dung xay, khong nang cong trinh nao", cap)
        ctx.back_out()
        return "hq_cap"
    jump = first_jump(ctx.v, img)
    if jump:
        if depth >= max_depth:
            log.info("Chuoi dieu kien qua dai - dung")
            return "blocked"
        log.info("Thieu dieu kien (cap %s) -> Nhay (dong dau chua dat @%d,%d) sang cong trinh can nang truoc", lv, *jump)
        ctx.tap(jump[0], jump[1], wait=2.0)
        ctx.skip_dialogs()
        return upgrade_here(ctx, depth + 1, max_depth)
    if not ctx.cfg.get("build", {}).get("follow_quests", True):
        return "blocked"
    up = ctx.v.find(img, "build/btn_upgrade")
    ctx.last_build_s = read_build_time(img, up) if up else None
    ctx.last_title = normalize(ocr.text(img, TITLE_ROI, vi=True) or "") if up else ""
    free = free_instant_button(img, up) if up and not novice else None   # sau bang tan thu: chi "Tang cap"
    if free:
        log.info("Tang cap ngay MIEN PHI (0 kim cuong) - bam")
        ctx.tap(free[0], free[1], wait=2.0, tpl="btn:tang_cap_ngay_mien_phi")
    else:
        ctx.tap_tpl("build/btn_upgrade", wait=2.0, fresh=False)
        # P13l: nang nha chinh / cong trinh thieu tai nguyen -> "Dung dao cu" (goi trong tui) roi bam Tang cap lai
        resources.retry(ctx, lambda: ctx.tap_tpl("build/btn_upgrade", wait=2.0))
    ctx.skip_dialogs()   # "Xuong kien truc bat dau tang cap, hay tang toc..." hien SAU khi da bat dau (do #5)
    # Thanh cong: man Tang cap dong lai, ve thanh pho. Con man / hien hop thoai -> thieu tai nguyen hoac
    # het tho -> DONG lai (khong bao gio xac nhan hop thoai co the ton kim cuong).
    # P13m t108u: NGOAI LE duy nhat la bang het tan thu (nha chinh 7 -> 8, nhan bang chu) - xu ly TRUOC khi ket luan
    for k in range(NOVICE_ROUNDS + 1):
        passed = novice_popup.confirm(ctx)
        if passed is None:
            break
        if not passed or k >= NOVICE_ROUNDS:
            log.warning("Bang het tan thu van hien - dung, khong dong X")
            return "blocked"
        press_upgrade_again(ctx, lv)
    img = ctx.shot()
    if ctx.v.find(img, "build/msg_no_builder"):
        # bang "Tao doi ngu": het tho ranh (tho thu 2 la tho thue chua mo). Co nut "Tang toc"/"Dung thu" -> KHONG bam
        log.info("Het tho xay ranh - dong bang, dung xay")
        note_slots(ctx, img)
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
        ctx.back_out()
        return "no_builder"
    lv2 = screen_level(img)
    if lv is not None and lv2 is not None and lv2 == lv + 1:
        # nang cap xong NGAY (vd 'Tang cap ngay - Mien phi'): man van o trang nang cap cua cap ke tiep, cap hien tai
        # da tang -> la thanh cong, khong phai 'blocked' (do #4 2026-11-22: Radar 1 -> 2 'Tang cap thanh cong!')
        log.info("Da nang cap xong ngay (cap %s -> %s)", lv, lv2)
        ctx.back_out()
        return note_started(ctx)
    if upgraded_ok(img):
        # P4: "Tang cap thanh cong!" (nang ngay mien phi / cong trinh nho) - man van mo trang cap ke tiep nen nut Tang cap
        # con -> truoc bi tinh 'blocked' (7/7 anh build_blocked 22/11) -> ke hoach nha chinh lui 1 gio vo ly
        log.info("Tang cap thanh cong (cap %s -> %s)", lv, lv2 if lv2 is not None else "?")
        ctx.back_out()
        return note_started(ctx)
    if ctx.v.find(img, "build/btn_upgrade") or not ctx.is_home():
        log.info("Khong nang cap duoc (thieu tai nguyen / het tho?) - dong")
        ctx.save_debug("build_blocked")
        try:      # 16/12: nho tai nguyen CAN (dong do muc Yeu cau) -> ke hoach nha chinh chi mo lai khi du
            from bot import needres
            ctx.last_need = needres.need_rows(ctx.shot()) or None
            if ctx.last_need:
                log.info("Tai nguyen can de nang cap: %s", ctx.last_need)
        except Exception as e:      # noqa: BLE001 - doc so can hong khong duoc lam hong buoc xay
            log.debug("need_rows: %s", e)
        ctx.tap_first(ctx.POPUP_CLOSERS, wait=0.8)
        ctx.back_out()
        return "blocked"
    log.info("Da bat dau nang cap cong trinh (cap %s -> %s)", lv, (lv or 0) + 1)
    return note_started(ctx)
