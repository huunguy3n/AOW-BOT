"""Nghien cuu (So Cong Nghe). Chu du an 2026-11-21 (#1, anh So Cong Nghe Cap 30):
  - CHI CO 1 hang nghien cuu (icon "1/1" thu hai cot trai thanh pho). Dang nghien cuu (thanh tien do + nut
    "Chi tiet" o day man) -> KHONG bat dau duoc gi -> chi ghi thoi gian con lai (lich ghe lai luc xong, web hien).
  - Chi nghien cuu duoc node co huy hieu x/y voi x < y (3/3 = da xong).
Mo bang: cham icon hang cho nghien cuu (research/icon_queue) -> "So Cong Nghe" (research/title).
KHONG BAO GIO bam nut tang toc / nghien cuu ngay bang kim cuong.
"""
import os, re, time, logging
import cv2
import numpy as np
from bot import ocr, resources
from bot.vnames import fix_name

log = logging.getLogger("aow")
STRICT = re.compile(r"(?:(\d{1,2})d:)?(\d{2}):(\d{2}):(\d{2})")
BUSY_NAME, BUSY_TIME = (30, 818, 420, 28), (100, 888, 200, 24)


def parse_left(t):
    m = STRICT.search(t or "")
    if not m:
        return None
    d, h, mi, s = (int(v) if v else 0 for v in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s if h < 24 and mi < 60 and s < 60 else None


def busy(v, img):
    """Dang nghien cuu? -> (ten, giay_con_lai) | None. Dau hieu: nut "Chi tiet" goc phai duoi."""
    if not v.find(img, "research/btn_detail", th=0.8, roi=(360, 840, 180, 110)):
        return None
    return (ocr.text(img, BUSY_NAME, vi=True, marks=True) or "").strip(), parse_left(ocr.text(img, BUSY_TIME, "0123456789d:", scale=4))


def badges(img, roi_y=(90, 790)):
    """Huy hieu "x/y" (vong tron toi goc phai duoi moi node) -> [(x, y, a, b)]."""
    g = cv2.medianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 3)
    c = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, 1, 30, param1=100, param2=18, minRadius=13, maxRadius=19)
    out = []
    for x, y, r in (c[0] if c is not None else []):
        x, y, r = int(x), int(y), int(r)
        if not roi_y[0] <= y <= roi_y[1]:
            continue
        m = re.search(r"(\d+)\s*/\s*(\d+)", ocr.text(img, (x - r, y - r // 2 - 2, 2 * r, r + 4), "0123456789/", scale=5) or "")
        if m:
            out.append((x, y, int(m.group(1)), int(m.group(2))))
    return out


def glow_score(img, x, y, r=62):
    """Do 'sang xanh' (hao quang node duoc de xuat sau khi bam "Den"): so diem xanh-trang rat sang trong vong ban kinh r
    quanh tam node (x, y). Node thuong khong co vet sang nay (anh chu du an 2026-11-22: node Khuyen khich co hao quang)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(0, x - r), max(0, y - r), min(w, x + r), min(h, y + r)
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= 90) & (hsv[..., 0] <= 118) & (hsv[..., 1] >= 40) & (hsv[..., 2] >= 235)
    return int(m.sum())


def pick_recommended(img, cands, min_score=25):
    """cands = [(x, y, a, b)] huy hieu x/y con nghien cuu duoc -> node co hao quang manh nhat | None."""
    best = None
    for x, y, a, b in cands:
        sc = glow_score(img, x - 55, y - 45)
        if sc >= min_score and (best is None or sc > best[0]):
            best = (sc, (x, y, a, b))
    return best[1] if best else None


def recommended(ctx):
    """Buoc cua chu du an 2026-11-22: man So Cong Nghe -> o duoi "Khuyen khich" co nut "Den" -> bam -> cay cuon toi node duoc de
    xuat (co hao quang) -> bam node -> bang chi tiet -> "Nghien cuu" (node(ctx)). -> 'started'|ket qua node|None (khong lam duoc,
    de vong cu lam tiep)."""
    from bot import buttons
    img = ctx.shot()
    go = [b for b in buttons.with_text(img, GO_TXT, roi=(240, 860, 300, 100), kinds=(buttons.GO,))]
    if not go:
        return None
    b = go[-1]
    ctx.tap(b.x, b.y, wait=1.8, tpl="btn:den_khuyen_khich")
    img = ctx.settle()
    cands = [p for p in badges(img) if p[2] < p[3]]
    pick = pick_recommended(img, cands)
    if not pick:
        log.info("Nghien cuu: bam 'Den' nhung khong thay node co hao quang - lam theo thu tu")
        return None
    x, y, a, bb = pick
    log.info("Nghien cuu: node de xuat %d/%d @%d,%d", a, bb, x, y)
    ctx.tap(x - 55, y - 45, wait=1.5)
    res = node(ctx)
    log.info("Nghien cuu node de xuat -> %s", res)
    close_node(ctx)
    return res


def open_research(ctx):
    ctx.ensure_city()
    if ctx.tap_tpl("research/icon_queue", wait=2.0, th=0.8, roi=(0, 90, 120, 320)) and ctx.wait_for("research/title", timeout=4):
        return True
    if ctx.v.has("research/btn_research_building") and ctx.tap_tpl("research/btn_research_building", wait=1.2):
        ctx.tap_tpl("research/btn_research_enter", wait=1.5)
        if ctx.wait_for("research/title", timeout=4):
            return True
    log.info("Khong mo duoc So Cong Nghe")
    ctx.save_debug("research_open")
    return False


def record(ctx, name, left):
    """Ghi nghien cuu dang chay: timer 'research' (lich) + state (web)."""
    until = time.time() + left if left else None
    vi = ocr.has_vi()                            # co goi tieng Viet -> chu da dung dau, KHONG "sua" (08/12)
    name = fix_name(name) if name and not vi else name
    m = getattr(ctx, "mem", None)
    if m:
        m.clear_timers(ctx.dev.idx, "research")
        if until:
            m.set_timer(ctx.dev.idx, "research", until, "ocr", 0.9)
    if getattr(ctx, "store", None):
        ctx.store.update(ctx.dev.idx, research={"name": name, "until": until, "at": time.time(), "idle": not name,
                                                 "vi": vi})


RESEARCH_TXT = r"\bngh\w{0,3}n c\w{0,2}u\b"        # "Nghien cuu" (OCR mat dau); "... ngay" bi buttons chan
GO_TXT = r"\bd\w{0,2}n\b"                         # "Den"


TITLE_ROI = (60, 92, 420, 56)          # ten cong trinh tren man Tang cap (phia tren "Cap hien tai N")
LAB_WAIT_S = 20 * 60                   # nang cap Vien nghien cuu khong doc duoc gio xong -> ghe lai sau N giay


def classify_building(text):
    """Ten cong trinh tren man Tang cap -> 'hq' | 'lab' | None (ham thuan; OCR 'eng' mat dau nen so khop gan dung)."""
    from aowbot.domain.blockers import normalize
    s = normalize(text or "")
    if "kien truc" in s or "kien tr" in s or "xuong kien" in s:
        return "hq"
    if "nghien" in s or "vien ngh" in s or "cong nghe" in s or "so cong" in s:
        return "lab"
    return None


def building_title(img):
    return " ".join(ocr.text(img, TITLE_ROI, bright=b, psm=6) or "" for b in (170, None))


def lab_wait_until(ctx):
    """Dang cho nang cap Vien nghien cuu xong (epoch) hoac None."""
    m = getattr(ctx, "mem", None)
    t = m.fact(ctx.dev.idx, "research_wait_lab_until") if m else None
    try:
        t = float(t) if t is not None else None
    except (TypeError, ValueError):
        t = None
    return t if t and t > time.time() else None


def upgrade_lab(ctx):
    """Dang o man Tang cap Vien nghien cuu (node can cap N): nang cap no (build.upgrade_here, thieu dieu kien thi
    'Nhay' sang cong trinh can nang truoc), xong moi nghien cuu tiep. Chu du an 2026-11-21.
    Dat moc 'cho' de khong ghe lai lien tuc: nang cap bat dau/het tho/thieu tai nguyen -> LAB_WAIT_S."""
    from bot import build
    res = build.upgrade_here(ctx)
    log.info("Nghien cuu: nang cap Vien nghien cuu -> %s", res)
    m = getattr(ctx, "mem", None)
    if m and res in ("started", "busy", "blocked", "no_builder"):
        wait = max(LAB_WAIT_S, getattr(ctx, "last_busy", 0) or 0) if res in ("started", "busy") else LAB_WAIT_S
        m.set_fact(ctx.dev.idx, "research_wait_lab_until", time.time() + wait)
    return "lab_upgrade" if res == "started" else f"lab_{res}"


def wait_hq(ctx):
    """Q3: nghien cuu dang cho nha chinh len cap (node yeu cau cap Xuong kien truc) -> True neu van phai cho."""
    m = getattr(ctx, "mem", None)
    if not m:
        return False
    need, hq = m.fact(ctx.dev.idx, "research_wait_hq"), m.fact(ctx.dev.idx, "hq_level")
    if need is None:
        return False
    if hq is not None and hq > need:
        m.set_fact(ctx.dev.idx, "research_wait_hq", None)
        log.info("Nha chinh da len cap %d > %d - nghien cuu tiep", hq, need)
        return False
    return True


# ---- P2 muc 3 (PM 2026-11-23): anh mau bang node (chu du an chup tren #1 sau). Thieu -> dung MAU + CHU (khong bam mo),
# log "thieu anh mau <ten>" (bot/tplneed.py).
TPL_BTN = "research/btn_research"      # nut PHAI "Nghien cuu" o day bang chi tiet node (KHONG phai "Nghien cuu ngay")
TPL_PANEL = "research/node_panel"      # tieu de / khung bang chi tiet node (xac nhan da mo dung bang)
TPL_NORES = "research/msg_no_res"      # hop thoai / thong bao thieu tai nguyen sau khi bam "Nghien cuu"
BTN_ROI = (200, 320, 340, 640)         # vung tim nut "Nghien cuu" khi khong thay khung bang: nua phai, 2/3 duoi man
PANEL_TH = 0.9                         # node_panel khop 0,807 voi hop thoai 'Doi da du' (#1 2026-11-23) -> nguong 0,9
BTN_TH = 0.85                          # btn_research: 1,0 tren nut that, 0,41 voi nut "Nghien cuu ngay" (kim cuong)


def btn_roi(panel):
    """Vung tim nut "Nghien cuu" (ham thuan). Bang chi tiet node tren #1 nam GIUA man (nut o y~491, khung X/i o
    (489, 282)) chu khong sat day -> tim tu tren khung bang toi day man, nua phai. Khong thay khung -> BTN_ROI."""
    if not panel:
        return BTN_ROI
    top = max(0, int(panel[1]) - 60)
    return (200, top, 340, 960 - top)


NORES_FACT = "research_nores"          # {"until": epoch, "n": so lan lien tiep}: het tai nguyen -> khong mo lai toi moc
SIG_FACT = "research_capped_sig"      # [cap nha chinh, lan nang Vien nghien cuu xong] luc ghi SKIP_FACT
SKIP_FACT = "research_skip"            # {khoa node: epoch}: node bam vao khong lam duoc gi -> bo qua toi moc


LAB_WANTED = "research_lab_wanted"     # {"at", "retry"}: moi nhanh deu cham moc So Cong Nghe -> can nang So Cong Nghe
LAB_BUILDING = "research_lab_building" # epoch: da bat dau nang So Cong Nghe -> tho ranh lai thi xet lai moi node
EXHAUSTED = "research_exhausted"       # {"at", "sig"}: vua quet het cay, khong con node -> khong mo lai (tree_ttl_h gio)


def lab_capped(img, below_y, roi_x=(330, 540)):
    """Node dang cham moc So Cong Nghe? (xem lab_jump_xy)"""
    return lab_jump_xy(img, below_y, roi_x) is not None


def lab_jump_xy(img, below_y, roi_x=(330, 540)):
    """Ham thuan: dong dieu kien duoi nut "Nghien cuu" co nut DO dac "Nhay" (vd "So Cong Nghe Cap 8" chua dat, dau X do)
    -> node da cham moc gioi han cua So Cong Nghe. Anh #? 2026-11-29: nut ~(428,548) 87x32, X do ~(381,557).
    Khung do RONG (nguoi khoanh tren anh) bi loai nho do phu."""
    if getattr(img, "ndim", 0) != 3:
        return None
    y0 = int(below_y) + 25
    if y0 >= img.shape[0] - 30:
        return None
    sub = img[y0:min(img.shape[0], y0 + 260), roi_x[0]:roi_x[1]]
    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    m = (((hsv[..., 0] <= 10) | (hsv[..., 0] >= 170)) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 80)).astype("uint8")
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 55 <= w <= 130 and 20 <= h <= 48 and a >= 0.6 * w * h:
            return int(roi_x[0] + x + w // 2), int(y0 + y + h // 2)
    return None


def go_lab(ctx, xy):
    """Bam nut do "Nhay" cua dong 'So Cong Nghe cap N' -> man nang cap So Cong Nghe -> nang (khong kim cuong)."""
    from bot import build
    build.inv_capture(ctx, "lab_jump")
    ctx.tap(xy[0], xy[1], wait=2.0, tpl="btn:nhay_so_cong_nghe")
    ctx.settle()
    build.inv_capture(ctx, "lab_jump_after")
    at = jump_building(ctx.shot()) if ctx.is_home() else None
    if at:      # that #4 25/12 04:39: "Nhay" chi dua camera toi toa nha (mui ten xanh tren noc) -> phai cham toa nha
        log.info("Nghien cuu: 'Nhay' ve thanh pho, mui ten xanh -> cham toa nha @%d,%d", *at)
        ctx.tap(*at, wait=1.8)
        build.inv_capture(ctx, "lab_jump_menu")
    return upgrade_lab(ctx)


def jump_building(img):
    """(ham thuan) Mui ten xanh la chi xuong toa nha giua man sau khi bam "Nhay" -> diem cham than nha | None."""
    x0, y0, x1, y1 = 225, 380, 315, 480
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 50) & (hsv[..., 0] <= 75) & (hsv[..., 1] >= 180) & (hsv[..., 2] >= 170)).astype("uint8")
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((5, 5), "uint8")))
    best = max(((st[i][4], i) for i in range(1, n) if 14 <= st[i][2] <= 50 and 14 <= st[i][3] <= 60), default=None)
    if not best or best[0] < 200:
        return None
    x, y, w, h, _ = st[best[1]]
    return int(x0 + x + w // 2), int(y0 + y + h + 35)


def lab_first(ctx):
    """25/12: So Cong Nghe cua MOI farm ket cap 11 tu 16-20/12 (6.896 lan bo qua nut "Nhay") -> nghien cuu dung han. Tho
    ranh + khong giu tai nguyen cho nha chinh + cay het node -> nang So Cong Nghe TRUOC nha chinh 1 lan (luat 21/11 "node
    can Vien nghien cuu -> nang no truoc"). Goi tu buoc upgrade. -> 'lab_upgrade' (da bat dau) | ket qua khac | None."""
    from bot import build, hqplan
    rc, m = ctx.cfg.get("research", {}), getattr(ctx, "mem", None)
    if not m or not rc.get("lab_first", True) or not (ctx.cfg.get("modules") or {}).get("research", True):
        return None
    w, now, i = m.fact(ctx.dev.idx, LAB_WANTED), time.time(), ctx.dev.idx
    if hqplan.lab_now(ctx) != "ready" or build.finished(ctx):
        return None
    ctx.last_need = None
    if not open_research(ctx):
        return None
    log.info("Nghien cuu: moi nhanh cham moc So Cong Nghe -> nang So Cong Nghe truoc")
    ctx.lab_go = True
    try:
        res = None if busy(ctx.v, ctx.shot()) else recommended(ctx)
    finally:
        ctx.lab_go = False
        ctx.ensure_city()
    need = ctx.last_need if res == "lab_blocked" else None
    if res in ("lab_upgrade", "started"):
        w = None
    elif need:      # biet so can -> thu lai ngay khi du (khong cho 3 gio), trong luc do giu tai nguyen cho no
        w = {**w, "retry": now + 1800, "need": need, "need_at": now, "since": w.get("since") or now}
    else:
        w = {k: v for k, v in w.items() if k not in ("need", "need_at")} | {"retry": now + rc.get("lab_retry_h", 3) * 3600}
    m.set_fact(i, LAB_WANTED, w)
    if res == "lab_upgrade":
        m.set_fact(i, LAB_BUILDING, now)
    log.info("Nghien cuu: nang So Cong Nghe -> %s", res)
    return res


def recheck_after_lab(ctx):
    """So Cong Nghe da nang xong (tho ranh lai) -> quen node cham moc + dau 'het node', quet lai cay."""
    from bot import build
    m = getattr(ctx, "mem", None)
    if not m or not m.fact(ctx.dev.idx, LAB_BUILDING):
        return
    ctx.ensure_city()
    if (build.builder_state(ctx)[0] or 0) > 0:
        log.info("Nghien cuu: So Cong Nghe da nang xong -> xet lai moi node")
        for k in (LAB_BUILDING, EXHAUSTED, LAB_WANTED, SKIP_FACT, REC_CAPPED_FACT):
            m.set_fact(ctx.dev.idx, k, None)


def exhausted_now(e, sig, now, ttl_s):
    """(ham thuan) Vua quet het cay ma cap nha chinh / So Cong Nghe chua doi -> True (khong mo lai)."""
    return isinstance(e, dict) and e.get("sig") == sig and now - float(e.get("at") or 0) < ttl_s


def start_buttons(ctx, img):
    """Nut "Nghien cuu" tren bang node -> [(x, y, nhan)] (duoi cung truoc). Anh mau neu co, khong thi MAU + CHU
    (buttons.with_text tu chan '... ngay' / kim cuong)."""
    from bot import buttons, tplneed
    if tplneed.has(ctx.v, TPL_BTN, "dung mau + chu thay the"):
        panel = ctx.v.find(img, TPL_PANEL, th=PANEL_TH) if ctx.v.has(TPL_PANEL) else None
        p = ctx.v.find(img, TPL_BTN, th=BTN_TH, roi=btn_roi(panel))
        return [(p[0], p[1], "tpl")] if p else []
    return [(b.x, b.y, b.text) for b in reversed(buttons.with_text(img, RESEARCH_TXT))]


def no_res_shown(ctx, img):
    """Sau khi bam "Nghien cuu": co hop thoai thieu tai nguyen? (anh mau neu co; common/msg_insufficient du phong)."""
    from bot import tplneed
    for name in (TPL_NORES, "common/msg_insufficient"):
        why = "khong nhan ra thieu tai nguyen bang anh - kiem bang trang thai dang nghien cuu"
        if tplneed.has(ctx.v, name, why) and ctx.v.find(img, name, th=0.8):
            return True
    return False


def verify_start(ctx):
    """Sau khi bam "Nghien cuu" -> 'started' | 'no_res'. Khong tin 1 lan bam: kiem lai bang (1) hop thoai thieu tai
    nguyen, (2) nut "Nghien cuu" con nguyen cho (game chua nhan), (3) cay cong nghe hien thanh tien do + "Chi tiet"."""
    time.sleep(0.8)
    img = ctx.shot()
    if no_res_shown(ctx, img):
        log.info("Nghien cuu: thieu tai nguyen (hop thoai)")
        ctx.close_popups(2)          # chi nut X/Dong - KHONG bam 'Dung vat pham' / mua bang kim cuong
        return "no_res"
    if start_buttons(ctx, img):
        log.info("Nghien cuu: bam 'Nghien cuu' nhung nut van con -> coi nhu thieu tai nguyen/dieu kien")
        ctx.close_popups(2)
        return "no_res"
    for _ in range(3):               # bang node tu dong hoac hien popup che -> dong tung lop, nhin day cay cong nghe
        img = ctx.shot()
        b = busy(ctx.v, img)
        if b:
            record(ctx, *b)
            return "started"
        if ctx.v.find(img, "research/title", th=0.8):
            break
        ctx.close_popups(1)
    log.info("Nghien cuu: khong thay thanh tien do sau khi bam -> coi nhu chua bat dau (thieu tai nguyen?)")
    return "no_res"


def node(ctx, depth=0, max_depth=4):
    """Q3 - bang chi tiet 1 node (chu du an 2026-11-21): co nut "Nghien cuu" -> bam (KHONG BAO GIO "Nghien cuu ngay",
    kim cuong); thieu nhanh phu -> nut "Den" o dong dieu kien -> sang node do, lam tiep (toi max_depth); "Den" dan toi
    man nang cap NHA CHINH -> ghi 'cho nha chinh' (khong thu lai toi khi HQ len cap).
    Nut nhan bang anh mau research/btn_research neu co, khong thi MAU + CHU (bot/buttons.py).
    -> 'started' | 'no_res' | 'wait_hq' | 'chain_long' | 'capped' | 'unknown'."""
    from bot import buttons, tplneed
    img = ctx.settle()
    if tplneed.has(ctx.v, TPL_PANEL, "khong xac nhan duoc bang node bang anh") and not ctx.v.find(img, TPL_PANEL, th=PANEL_TH):
        if not start_buttons(ctx, img):          # co anh mau ma khong thay bang node va khong co nut -> khong bam gi
            build_inv(ctx)
            return "unknown"
    go = start_buttons(ctx, img)
    if go and lab_capped(img, go[0][1]):
        jump = lab_jump_xy(img, go[0][1]) if getattr(ctx, "lab_go", False) else None
        if jump:
            return go_lab(ctx, jump)
        # chu du an 2026-11-29: node can So Cong Nghe cap cao hon (nut do "Nhay") -> KHONG bam "Nghien cuu" (truoc day
        # bam roi nut van con -> coi la thieu tai nguyen -> nghi 1-6 h); lui ve node cu / doi tab
        log.info("Nghien cuu: node cham moc So Cong Nghe (dieu kien do + 'Nhay') -> bo, lam node khac")
        return "capped"
    if go:
        x, y, text = go[0]                           # nut hanh dong o day bang
        ctx.last_research_panel = img                # 16/12: dong 'Yeu cau' do (thieu) doc TRUOC khi bam (sau do hop thoai che)
        try:
            from bot import needres
            ctx.last_research_need = needres.need_rows(img) or None
        except Exception:                            # noqa: BLE001 - doc that bai -> luat gian chu ky cu
            ctx.last_research_need = None
        ctx.tap(x, y, wait=1.5, tpl="btn:nghien_cuu")

        def again():
            more = start_buttons(ctx, ctx.shot())
            if more:
                ctx.tap(more[0][0], more[0][1], wait=1.5, tpl="btn:nghien_cuu")
            return bool(more)

        resources.retry(ctx, again)       # P13l: thieu tai nguyen -> goi trong tui roi bam "Nghien cuu" lai
        res = verify_start(ctx)
        if res == "started":
            log.info("Bat dau nghien cuu (nut '%s')", text)
        return res
    req = buttons.with_text(img, GO_TXT, kinds=(buttons.GO,))
    if req:
        if depth >= max_depth:
            return "chain_long"
        b = req[0]
        ctx.tap(b.x, b.y, wait=2.0, tpl="btn:den")
        after = ctx.settle()
        if ctx.v.find(after, "build/btn_upgrade") or ctx.v.find(after, "build/title_hq")                 or ctx.v.find(after, "build/btn_upgrade_icon"):
            kind = "hq" if ctx.v.find(after, "build/title_hq") else classify_building(building_title(after))
            from bot import build
            if build.finished(ctx):       # chu du an 19/12: dung xay -> node can nang cong trinh coi nhu cham moc
                log.info("Nghien cuu can nang cong trinh nhung nha chinh da toi gioi han -> bo node, tim node khac")
                ctx.back_out()
                return "capped"
            if kind == "lab":
                log.info("Nghien cuu can Vien nghien cuu len cap -> nang cap no truoc")
                return upgrade_lab(ctx)
            m = getattr(ctx, "mem", None)
            hq = m.fact(ctx.dev.idx, "hq_level") if m else None
            if m:
                m.set_fact(ctx.dev.idx, "research_wait_hq", hq if hq is not None else 0)
            log.info("Nghien cuu can nha chinh len cap (dang %s) -> cho, khong thu lai", hq)
            ctx.back_out()
            return "wait_hq"
        log.info("Nghien cuu: thieu nhanh phu -> sang node dieu kien (sau %d)", depth + 1)
        return node(ctx, depth + 1, max_depth)
    build_inv(ctx)
    return "unknown"


def build_inv(ctx):
    from bot import build
    build.inv_capture(ctx, "research_node")            # chua nhan ra bang node -> 1 anh/ngay de bo sung


NEED_MAX_S = 12 * 3600       # 16/12: nho tai nguyen can toi da 12 gio (so doc sai / tai nguyen khong bao gio du -> luat cu)


def nores_until(entry, now, have=None):
    """Fact research_nores -> epoch con chan | None (ham thuan).
    Chu du an 16/12: lan thieu tai nguyen co ghi so CAN tung loai ('need') -> tai nguyen quan sat (have) du moi loai thi
    het chan ngay; chua du -> chan toi khi du (toi da NEED_MAX_S); khong co so quan sat -> gian chu ky cu ('until')."""
    from aowbot.domain.hqplan import need_met
    try:
        t = float((entry or {}).get("until") or 0)
    except (TypeError, ValueError, AttributeError):
        return None
    need = entry.get("need") if isinstance(entry, dict) else None
    if need:
        met = need_met(need, have)
        at = float(entry.get("at") or 0)
        if met is True:
            return None
        if met is False and now < at + NEED_MAX_S:
            return at + NEED_MAX_S
    return t if t > now else None


def note_nores(entry, now, base_min=60, cap_h=6, need=None):
    """Them 1 lan het tai nguyen (ham thuan): chan base_min * 2^(n-1) phut, toi da cap_h gio; need {loai: so} -> nho kem."""
    n = int((entry or {}).get("n") or 0) + 1
    e = {"until": now + min(cap_h * 3600, base_min * 60 * 2 ** (n - 1)), "n": n}
    if need:
        e.update(need=dict(need), at=now)
    return e


def node_key(tab, page, x, y):
    """Khoa node theo nhanh / trang cuon / vi tri (lam tron 30px)."""
    return f"{tab}:{page}:{int(round(x / 30.0))}:{int(round(y / 30.0))}"


# ---- Ban do cay cong nghe THEO TUNG MAY (chu du an 09/12): ghi lai node (nhanh / trang / vi tri) + tien do x/y de khoi
# cuon va chuyen tab do lai moi luot. Node khong co ten (vi tri la khoa, nhu SKIP_FACT); luu fact `research_tree` + state.json.
TREE_FACT = "research_tree"          # {"nodes": {khoa: [a, b, t]}, "scan": {nhanh: {"t": epoch, "hq": cap nha chinh}}}


def tree_update(tree, tab, page, cands, now):
    """Ghi cac node vua thay tren 1 trang (ham thuan, tra tree). cands = [(x, y, a, b)]."""
    tree = tree if isinstance(tree, dict) else {}
    nodes = tree.setdefault("nodes", {})
    for x, y, a, b in cands:
        nodes[node_key(tab, page, x, y)] = [int(a), int(b), now]
    return tree


def tree_first_page(tree, tab, skips, now):
    """Trang cuon dau tien cua nhanh `tab` con node lam duoc (a < b, chua bi bo qua) theo ban do cay -> int | None. Chu du an
    13/12: da luu node ma moi luot van quet tu trang 0, mo lai node cham moc So Cong Nghe -> cuon thang toi do (ham thuan)."""
    best = None
    for k, v in ((tree or {}).get("nodes") or {}).items():
        parts = k.split(":")
        if len(parts) != 4 or parts[0] != str(tab) or not v[0] < v[1] or (skips or {}).get(k, 0) > now:
            continue
        try:
            pg = int(parts[1])
        except ValueError:
            continue
        best = pg if best is None else min(best, pg)
    return best


REC_CAPPED_FACT = "research_rec_capped"      # {"until": epoch, "hq": cap nha chinh}: node Khuyen khich cham moc So Cong Nghe


def rec_capped_recent(entry, now, hq):
    """Node 'Khuyen khich' vua cham moc So Cong Nghe (cung cap nha chinh) -> khong bam 'Den' lai (ham thuan)."""
    try:
        return bool(entry) and float(entry.get("until") or 0) > now and entry.get("hq") == hq
    except (TypeError, ValueError, AttributeError):
        return False


def tree_mark_scanned(tree, tab, now, hq=None):
    """Da quet het nhanh nay (khong con node lam duoc) luc `now`."""
    tree = tree if isinstance(tree, dict) else {}
    tree.setdefault("scan", {})[str(tab)] = {"t": now, "hq": hq}
    return tree


def tree_branch_idle(tree, tab, skips, now, ttl_s, hq=None):
    """Nhanh `tab` vua quet xong (trong ttl_s, cung cap nha chinh) ma khong co node x<y nao chua bi bo qua -> bo qua nhanh
    nay, khong cuon / chuyen tab (ham thuan)."""
    sc = ((tree or {}).get("scan") or {}).get(str(tab))
    if not sc or now - sc.get("t", 0) > ttl_s or sc.get("hq") != hq:
        return False
    pref = f"{tab}:"
    return not any(k.startswith(pref) and v[0] < v[1] and (skips or {}).get(k, 0) <= now
                   for k, v in ((tree or {}).get("nodes") or {}).items())


def tree_summary(tree):
    """Tom tat cho web: {nhanh: {nodes, done, open, scanned_at}}."""
    out = {}
    for k, v in ((tree or {}).get("nodes") or {}).items():
        d = out.setdefault(k.split(":")[0], {"nodes": 0, "done": 0, "open": 0, "scanned_at": None})
        d["nodes"] += 1
        d["done" if v[0] >= v[1] else "open"] += 1
    for t, sc in ((tree or {}).get("scan") or {}).items():
        out.setdefault(t, {"nodes": 0, "done": 0, "open": 0, "scanned_at": None})["scanned_at"] = sc.get("t")
    return out


def live_skips(entries, now):
    return {k: v for k, v in (entries or {}).items() if isinstance(v, (int, float)) and v > now}


def capped_sig(hq, lab_until, now):
    """Dau hieu "co the mo khoa node moi": cap nha chinh + lan nang Vien nghien cuu gan nhat DA XONG. Ham thuan."""
    try:
        lab = int(float(lab_until)) if lab_until is not None and float(lab_until) <= now else None
    except (TypeError, ValueError):
        lab = None
    return [hq, lab]


def all_idle(tree, skips, branches, now, ttl_s, hq):
    """Moi nhanh deu vua quet xong va khong con node lam duoc -> khong can mo Vien nghien cuu. Ham thuan."""
    return bool(branches) and all(tree_branch_idle(tree, b, skips, now, ttl_s, hq) for b in branches)


def fresh_skips(ctx, now):
    """Node dang bi bo qua; nha chinh / Vien nghien cuu vua len cap -> quen het (node cham moc co the da mo)."""
    m = getattr(ctx, "mem", None)
    if not m:
        return {}
    i = ctx.dev.idx
    sig, old = capped_sig(m.fact(i, "hq_level"), m.fact(i, "research_wait_lab_until"), now), m.fact(i, SIG_FACT)
    skips = live_skips(m.fact(i, SKIP_FACT), now)
    if old != sig:
        m.set_fact(i, SIG_FACT, sig)
        if old is not None and skips:
            log.info("Nghien cuu: nha chinh / Vien nghien cuu doi cap -> thu lai %d node da bo qua", len(skips))
            m.set_fact(i, SKIP_FACT, {})
            m.set_fact(i, TREE_FACT, {})
            return {}
    return skips


def pick_node(cands, skips, tab, page, now):
    """Node con nghien cuu duoc (a < b) theo uu tien tren -> duoi, trai -> phai, bo node dang bi bo qua (ham thuan).
    cands = [(x, y, a, b)] -> (x, y, a, b) | None."""
    for p in sorted((p for p in cands if p[2] < p[3]), key=lambda p: (p[1], p[0])):
        if (skips or {}).get(node_key(tab, page, p[0], p[1]), 0) <= now:
            return p
    return None


def set_nores(ctx, rc):
    m = getattr(ctx, "mem", None)
    if not m:
        return
    need = getattr(ctx, "last_research_need", None)
    e = note_nores(m.fact(ctx.dev.idx, NORES_FACT), time.time(), rc.get("nores_backoff_min", 60), rc.get("nores_cap_h", 6),
                   need=need)
    m.set_fact(ctx.dev.idx, NORES_FACT, e)
    if need:
        log.info("Nghien cuu: thieu tai nguyen, can %s -> cho du moi mo lai (toi da %d gio)", need, NEED_MAX_S // 3600)
    else:
        log.info("Nghien cuu: thieu tai nguyen lan %d lien tiep -> thu lai luc %s", e["n"],
                 time.strftime("%H:%M", time.localtime(e["until"])))
        _keep_panel(ctx)


def _keep_panel(ctx):
    """Khong doc duoc dong 'Yeu cau' do -> luu anh bang node TRUOC khi bam (1 anh / may / ngay) de can chinh needres."""
    img = getattr(ctx, "last_research_panel", None)
    if img is None:
        return
    try:
        d = os.path.join("logs", "inv", "research_nores")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, time.strftime("%Y%m%d") + f"-i{ctx.dev.idx}.png")
        if not os.path.exists(f):
            cv2.imwrite(f, img)
    except Exception:                    # noqa: BLE001 - chi la anh can chinh
        pass


def clear_nores(ctx):
    m = getattr(ctx, "mem", None)
    if m and m.fact(ctx.dev.idx, NORES_FACT):
        m.set_fact(ctx.dev.idx, NORES_FACT, None)


def on_tree(ctx):
    """Dang o cay cong nghe (So Cong Nghe)? - truoc moi lan cham tab / node (khong bam mo)."""
    return bool(ctx.v.find(ctx.shot(), "research/title", th=0.8))


NODE_CLOSERS = ["common/btn_close", "common/btn_x", "common/btn_x_small", "common/btn_x_red"]


def close_node(ctx, rounds=3):
    """Dong bang chi tiet node bang nut X -> True neu da thay lai cay cong nghe. Chu du an 2026-11-30: KHONG goi thang
    back_out - bang dang mo thi common/btn_back van khop mui ten MO phia sau (0,85) va duoc bam truoc, game khong phan
    ung -> ket tren bang, ca luot dung o nhanh Phat trien. back_out chi dung khi khong thay nut X (vd man nang cap)."""
    for _ in range(rounds):
        img = ctx.shot()
        if ctx.v.find(img, "research/title", th=0.8):
            return True
        if not ctx.tap_first(NODE_CLOSERS, wait=0.8, img=img):
            ctx.back_out(1)
    return on_tree(ctx)


def pick_and_start(ctx, rc):
    """P2 muc 3: chon node hop le theo uu tien (nhanh theo research.branch_order: 0 Phat trien, 1 Dao tao, 2 Quan su;
    trong nhanh tren -> duoi), bo node vua hong (research_skip), toi da research.max_nodes_per_run node / luot.
    Nhanh co research.capped_per_branch node cham moc So Cong Nghe -> sang nhanh ke (khong cuon tiep xuong).
    Thieu tai nguyen -> ghi research_nores (gian chu ky) va dung. -> so nghien cuu da bat dau (0/1)."""
    m = getattr(ctx, "mem", None)
    now = time.time()
    skips = fresh_skips(ctx, now)
    tree = m.fact(ctx.dev.idx, TREE_FACT) if m else None
    tree = tree if isinstance(tree, dict) else {}
    hq = m.fact(ctx.dev.idx, "hq_level") if m else None
    ttl = rc.get("tree_ttl_h", 3) * 3600
    tries, t0 = 0, now
    try:
        for i, tab in enumerate(rc.get("branch_order", [0, 1, 2])):
            if not on_tree(ctx):
                log.info("Nghien cuu: khong con o cay cong nghe - dung (khong bam mo)")
                return 0
            if tree_branch_idle(tree, tab, skips, time.time(), ttl, hq):
                log.info("Nghien cuu: nhanh %s vua quet xong, khong co node lam duoc (ban do cay) - bo qua, khong cuon", tab)
                continue
            if i or tab:
                ctx.tap(95 + 175 * int(tab), 82, wait=1.5)
            page, capped = 0, 0
            fp = tree_first_page(tree, tab, skips, time.time())
            if fp and fp < rc.get("pages_per_branch", 4):
                log.info("Nghien cuu: ban do cay - nhanh %s cuon thang toi trang %d", tab, fp)
                for _ in range(fp):
                    ctx.dev.swipe(270, 650, 270, 300, 500)
                    time.sleep(0.8)
                page = fp
            while page < rc.get("pages_per_branch", 4) and capped < rc.get("capped_per_branch", 4):
                if time.time() - t0 > rc.get("max_s", 150):
                    log.info("Nghien cuu: het %ss cho luot nay", rc.get("max_s", 150))
                    return 0
                img = ctx.shot()
                cands = badges(img)
                tree = tree_update(tree, tab, page, cands, time.time())
                p = pick_node(cands, skips, tab, page, time.time())
                if p:
                    x, y, a, bb = p
                    log.info("Nghien cuu: nhanh %s trang %d node %d/%d @%d,%d", tab, page, a, bb, x, y)
                    ctx.tap(x - 55, y - 45, wait=1.5)            # tam node (huy hieu o goc phai duoi)
                    res = node(ctx)
                    log.info("Nghien cuu node %d/%d -> %s", a, bb, res)
                    if res == "started":
                        clear_nores(ctx)
                        return 1
                    if res in ("no_res", "wait_hq") or res.startswith("lab_"):
                        if res == "no_res":
                            set_nores(ctx, rc)
                        return 0
                    # 'unknown' / 'chain_long': node nay khong lam duoc -> bo qua research.node_skip_h gio, thu node khac
                    # 'capped' (cham moc So Cong Nghe): bo lau hon (capped_skip_h), KHONG tinh vao so lan thu
                    hold = rc.get("capped_skip_h", 12) if res == "capped" else rc.get("node_skip_h", 6)
                    skips[node_key(tab, page, x, y)] = time.time() + hold * 3600
                    tries += res != "capped"
                    capped += res == "capped"
                    if not close_node(ctx) or tries >= rc.get("max_nodes_per_run", 3):
                        return 0
                    continue                                       # chon lai tren cung trang (node vua hong da bo qua)
                ctx.dev.swipe(270, 650, 270, 300, 500)            # cuon cay cong nghe xuong
                time.sleep(1.0)
                page += 1
            if page >= rc.get("pages_per_branch", 4) or capped >= rc.get("capped_per_branch", 4):
                tree = tree_mark_scanned(tree, tab, time.time(), hq)   # het nhanh ma khong bat dau duoc node nao
        if m and any(":" in k for k in skips):
            m.set_fact(ctx.dev.idx, EXHAUSTED, {"at": time.time(), "sig": m.fact(ctx.dev.idx, SIG_FACT)})
            if not m.fact(ctx.dev.idx, LAB_WANTED):
                m.set_fact(ctx.dev.idx, LAB_WANTED, {"at": time.time(), "retry": 0})
        log.info("Nghien cuu: khong con node x<y nao (khong ghi 'dang ranh' vi co the doc sai)")
        return 0
    finally:
        if m:
            m.set_fact(ctx.dev.idx, SKIP_FACT, skips)
            m.set_fact(ctx.dev.idx, TREE_FACT, tree)
        if getattr(ctx, "store", None):
            ctx.store.update(ctx.dev.idx, research_tree=tree_summary(tree))


def run(ctx):
    rc = ctx.cfg.get("research", {})
    if wait_hq(ctx):
        log.info("Nghien cuu: dang cho nha chinh len cap - bo qua")
        return 0
    if lab_wait_until(ctx):
        log.info("Nghien cuu: dang cho nang cap Vien nghien cuu xong - bo qua")
        return 0
    m = getattr(ctx, "mem", None)
    from bot import hqplan
    entry = m.fact(ctx.dev.idx, NORES_FACT) if m else None
    nr = nores_until(entry, time.time(), hqplan.have(ctx))
    if nr:
        need = (entry or {}).get("need")
        log.info("Nghien cuu: lan truoc thieu tai nguyen%s - bo toi %s", f" (can {need})" if need else "",
                 time.strftime("%H:%M", time.localtime(nr)))
        return 0
    st = ctx.store.inst(ctx.dev.idx) if getattr(ctx, "store", None) else {}
    hq = st.get("hq_level")
    if hq is not None and hq < rc.get("min_hq", 7):
        log.info("Xuong kien truc cap %d < %d - chua co Vien nghien cuu, bo qua", hq, rc.get("min_hq", 7))
        return 0
    now = time.time()
    recheck_after_lab(ctx)
    if m:
        fresh_skips(ctx, now)               # cap nhat dau hieu cap nha chinh / So Cong Nghe truoc khi so
        if exhausted_now(m.fact(ctx.dev.idx, EXHAUSTED), m.fact(ctx.dev.idx, SIG_FACT), now, rc.get("tree_ttl_h", 3) * 3600):
            log.info("Nghien cuu: vua quet het cay, moi node cho So Cong Nghe len cap - khong mo")
            return 0
    if m and all_idle(m.fact(ctx.dev.idx, TREE_FACT), fresh_skips(ctx, now), rc.get("branch_order", [0, 1, 2]), now,
                      rc.get("tree_ttl_h", 3) * 3600, m.fact(ctx.dev.idx, "hq_level")):
        log.info("Nghien cuu: moi nhanh vua quet xong, khong con node lam duoc - khong mo Vien nghien cuu")
        return 0
    if not open_research(ctx):
        return 0
    started = 0
    try:
        img = ctx.shot()
        b = busy(ctx.v, img)
        if not b:                                                # bang duoi co the hien cham -> nhin lai 1 lan
            time.sleep(1.5)
            img = ctx.shot()
            b = busy(ctx.v, img)
        if b:
            name, left = b
            record(ctx, name, left)
            log.info("Dang nghien cuu '%s' con %s -> chi 1 hang, cho xong", name,
                     f"{left // 86400}d {left % 86400 // 3600}h{left % 3600 // 60:02d}" if left else "?")
            return 0
        ctx.save_debug("research_screen")     # khong thay nut "Chi tiet" -> luu anh doi chieu (#1 dang nghien cuu 13 ngay)
        if rec_capped_recent(m.fact(ctx.dev.idx, REC_CAPPED_FACT) if m else None, time.time(), hq):
            log.info("Nghien cuu: node Khuyen khich vua cham moc So Cong Nghe - khong bam 'Den' lai, dung ban do cay")
            rec = "unknown"
        else:
            rec = recommended(ctx)            # truoc het: lam theo "Khuyen khich" (chu du an 2026-11-22)
        if rec == "started":
            clear_nores(ctx)
            return 1
        if rec == "no_res":
            set_nores(ctx, rc)
            return 0
        if rec == "capped":
            if m:
                m.set_fact(ctx.dev.idx, REC_CAPPED_FACT,
                           {"until": time.time() + rc.get("capped_skip_h", 12) * 3600, "hq": hq})
            log.info("Nghien cuu: node Khuyen khich cham moc So Cong Nghe -> lui ve node cu (tren -> duoi), het thi doi tab")
            for _ in range(rc.get("pages_per_branch", 4)):     # 'Den' da cuon cay xuong node de xuat -> ve dau cay
                ctx.dev.swipe(270, 300, 270, 750, 400)
                time.sleep(0.6)
        elif rec is not None and rec != "unknown":
            return started
        return started + pick_and_start(ctx, rc)
    finally:
        ctx.ensure_city()
        rc = ctx.cfg.get("research", {})
        ctx.help_and_free(use_help=rc.get("use_help", True), use_free=rc.get("use_free_speedup", True))
