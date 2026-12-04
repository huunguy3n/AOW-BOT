"""Hut tai nguyen farm -> tai khoan chinh (chu du an 03/12/2026, docs/strategy/hut-tai-nguyen-plan.md H1).

CHI phan farm (#1 do nguoi choi tu dieu khien, bot khong tan cong ai). Chay 1 lan khi bam nut web "Hut tai nguyen" tren
may co tuy chon `siphon.farm` (khong nam trong ORDER):
  1. Ngay chien tranh / can cu dang co khien -> KHONG lam gi (khien ngay chien tranh uu tien so 1; bot khong go khien).
  2. Mo man "Tai nguyen" (cham thanh tai nguyen tren cung thanh pho) -> moi tab: nut "Dung" xanh (goi DA CO, khong
     bao gio nut teal gia kim cuong - Ctx van chan qua resources.forbidden) -> thanh truot so luong MAX -> "Dung".
  3. Ra ban do the gioi (camera giua can cu) -> cham giua man doc toa do can cu "X:.. Y:.." (fact base_xy, 2 lan doc
     khop nhau hoac khop gia tri da luu).
  4. O trai = can cu + siphon.offset (mac dinh "len 10 o" = Y-10, truc can kiem tren may that); moi quan doan 1 o
     (o dau roi cac o ke). Keo ban do toi khi o giua man DUNG toa do (vong kin: ma tran px -> o do tu 2 lan keo thu),
     cham giua -> menu o dat trong -> "Chiem linh" -> man quan doan -> "Xuat chinh". O khong trong / hop thoai la ->
     Huy, o ke tiep. Lap toi khi "Hanh quan x/y" day.
  5. Ghi fact siphon_until = bay gio + window_min phut: trong cua so nay defense / shield KHONG bat khien (tru ngay
     chien tranh). Web hien toa do can cu + gio het cua so de nguoi choi danh tay tu #1.
Ngoai le P13l (map_menu): chi o day bam thang dev (khong qua Ctx) vao menu o dat trong; menu can cu nguoi choi van dong.
Ham thuan: scfg, is_farm, active, parse_count, camp_targets, solve_pan, blocked_reason.
"""
import logging
import re
import time

import cv2
import numpy as np

from bot import map_menu, ocr, resources
from bot.modules import gather, warday

log = logging.getLogger("aow")

DEFAULTS = {
    "farm": False,          # theo may (panel May tren web): may farm duoc phep hut
    "main_idx": 1,          # tai khoan chinh - khong bao gio la farm
    "window_min": 30,       # cua so khong bat khien sau khi cam trai
    "offset": [0, 10],      # (dx, dy) o trai so voi can cu: "len 10 o" tren man = Y+10 (live #2 03/12)
    "max_tiles": 8,         # so o thu toi da (o dau + o ke)
    "max_legions": 5,
    "pan_px": 160,          # 1 lan keo ban do toi da chung nay px
    "pan_tries": 12,
    "jac_default": [[-0.01875, 0.0], [0.0, 0.01875]],   # live #2 03/12: luoi thang, ~53 px / o
    "use_bag": True,
    "bag_max_uses": 40,     # tong lan "Dung" toi da / lan hut
}
WINDOW_KEY = "siphon_until"
CAMPED_KEY = "siphon_camped"   # so quan doan dang cam trai do bot gui (thu ve khi het cua so / can cu co khien)
# Live #2 03/12 (anh tests/fixtures/siphon/world_garrison.png): khung "Hanh quan x/y" goc tren trai ban do, moi dong
# 1 quan doan (tam y 187, 230, ... cach 43), chu trang thai "Dang don tru" o tren dong, nut quay ve (vong mui ten) x~173
# -> hop thoai "Xac nhan muon quan doi quay ve?" -> nut "Xac nhan" (common/btn_confirm).
MARCH_ROW_Y0, MARCH_ROW_DY, MARCH_ROWS = 187, 43, 5
MARCH_LABEL = (55, -24, 110, 22)    # (x, dy, w, h) chu trang thai so voi tam dong
RECALL_X = 173
GARRISON_RX = re.compile(r"d\S?n\s*tr", re.I)     # "Dang don tru" (OCR mat dau: "Dang d?n tra")
RECALL_RX = re.compile(r"quay\s*v", re.I)
BASE_KEY = "base_xy"
CENTER = (270, 480)
PAN_Y = 600                 # keo ban do quanh hang nay (tranh thanh tren / nut duoi)
TOPBAR_RES = (115, 12)      # so thuc pham tren thanh tai nguyen thanh pho -> bang "Thuc pham"
# Live #2 03/12: thanh tai nguyen mo bang "Thuc pham" 4-5 dong (Thu thap / Gui quan doi / [Cho Den] / Dung dao cu(Ton
# kho) / Mua o Tiem), so dong doi theo luc -> do nut "Den" xanh (cot x 404-490) theo mau, OCR chu dong ben trai.
# CHI bam "Den" dong "Dung dao cu"; KHONG BAO GIO dong co chu mua (Cho Den, Mua o Tiem).
GO_COL = (404, 490)
PANEL_TEXT = (60, -28, 330, 56)     # (x, dy, w, h) chu dong so voi tam nut "Den"
ITEMS_RX = re.compile(r"(da\w?o\s*c\w|t\w?n\s*kho)", re.I)
SHOP_RX = re.compile(r"(mua|ti\w?m\b|shop)", re.I)
TABS = ((55, 90), (162, 90), (268, 90), (378, 90), (485, 90))   # 5 tab cua man "Tai nguyen" (anh 03/12 i2)
KNOB_DX, END_DX = -231, -20         # thanh truot so voi nut "+" (anh tests/fixtures/p13l/res_3: + 344,278; num 113)
COUNT_ROI = (30, -16, 110, 32)      # o "3 /445" so voi nut "+"

OK, NOT_FARM, WARDAY, SHIELDED, NO_BASE, NO_TILE, ERROR = (
    "ok", "not_farm", "warday", "shielded", "no_base", "no_tile", "error")


def scfg(cfg):
    return {**DEFAULTS, **((cfg or {}).get("siphon") or {})}


def is_farm(cfg, idx):
    c = scfg(cfg)
    return bool(c["farm"]) and idx != c["main_idx"]


def active(mem, idx, now=None):
    """Cua so hut dang mo (khong bat khien)?"""
    if not mem:
        return False
    try:
        until = float(mem.fact(idx, WINDOW_KEY) or 0)
    except (TypeError, ValueError):
        return False
    return until > (now or time.time())


def suppress_shield(ctx, now=None):
    """defense / shield goi: dang trong cua so hut VA khong phai ngay chien tranh -> True (khong bat khien)."""
    mem, idx = getattr(ctx, "mem", None), ctx.dev.idx
    now = now or time.time()
    if not active(mem, idx, now):
        return False
    if warday.window(mem, idx, ctx.cfg, now) is not None:
        return False
    log.info("Hut tai nguyen: cua so dang mo -> khong bat khien")
    return True


def blocked_reason(cfg, idx, war, shield_state):
    """(ham thuan) Ly do KHONG hut | None."""
    if not is_farm(cfg, idx):
        return NOT_FARM
    if war:
        return WARDAY
    if shield_state == "on":
        return SHIELDED
    return None


def go_buttons(img):
    """(ham thuan) Tam y cac nut "Den" xanh dam (H 92-115) trong cot GO_COL, tren -> duoi."""
    x0, x1 = GO_COL
    hsv = cv2.cvtColor(img[:, x0:x1], cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= 92) & (hsv[..., 0] <= 115) & (hsv[..., 1] > 120) & (hsv[..., 2] > 60)
    rows = np.where(m.mean(1) > 0.6)[0]
    segs = []
    for y in rows:
        if segs and y <= segs[-1][1] + 3:
            segs[-1][1] = y
        else:
            segs.append([y, y])
    return [int((a + b) // 2) for a, b in segs if 20 <= b - a <= 60]


def items_row(texts):
    """(ham thuan) texts = [(y, chu OCR)] cac dong bang tai nguyen -> y dong "Dung dao cu (Ton kho)" | None.
    Dong co chu mua / tiem khong bao gio duoc chon."""
    for y, t in texts:
        if ITEMS_RX.search(t or "") and not SHOP_RX.search(t or ""):
            return y
    return None


def garrison_rows(labels):
    """(ham thuan) labels = [(y dong, chu OCR trang thai)] -> [y] cac dong "Dang don tru"."""
    return [y for y, t in labels if GARRISON_RX.search(t or "")]


def recall_due(camped, window_open, shield_state):
    """(ham thuan) Thu quan trai ve? Co quan dang cam trai VA (het cua so hut HOAC can cu dang co khien)."""
    return bool(camped) and (not window_open or shield_state == "on")


def parse_count(text):
    """'3 /445' -> (3, 445) | None."""
    m = re.search(r"(\d+)\s*/\s*(\d+)", (text or "").replace(",", "").replace(".", ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def camp_targets(base, offset, n):
    """O trai: base + offset, roi cac o ke (vong 1, vong 2...) theo khoang cach; khong bao gio la o can cu."""
    bx, by = base
    cx, cy = bx + offset[0], by + offset[1]
    out, r = [(cx, cy)], 1
    while len(out) < n and r < 6:
        ring = [(cx + dx, cy + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if max(abs(dx), abs(dy)) == r]
        ring.sort(key=lambda p: (abs(p[0] - cx) + abs(p[1] - cy), p[1], p[0]))
        out += [p for p in ring if p != (bx, by)]
        r += 1
    return out[:n]


def plausible_jac(jac, max_per_px=0.1):
    """(ham thuan) Ma tran keo hop ly: moi phan tu |o/px| <= max_per_px (1 o >= 10 px) va khong suy bien."""
    try:
        ok = all(abs(float(v)) <= max_per_px for row in jac for v in row)
    except (TypeError, ValueError):
        return False
    return ok and solve_pan(jac, (1, 1)) is not None


def solve_pan(jac, delta):
    """jac = [[dX/dpx_x, dX/dpx_y], [dY/dpx_x, dY/dpx_y]] (o doi khi keo 1 px). delta = (dX, dY) o can doi ->
    (px_x, px_y) can keo | None (ma tran suy bien)."""
    (a, b), (c, d) = jac
    det = a * d - b * c
    if abs(det) < 1e-9:
        return None
    dx, dy = delta
    return ((d * dx - b * dy) / det, (-c * dx + a * dy) / det)


# ---------- thao tac ----------
def _mem(ctx):
    return getattr(ctx, "mem", None)


def _close(ctx):
    """Dong menu / bang tren ban do bang Back; Back mo "Roi tro choi?" -> Huy."""
    ctx.dev.back()
    time.sleep(0.8)
    img = ctx.shot()
    q = ctx.v.find(img, "common/btn_cancel_exit")
    if q:
        ctx.dev.tap(q[0], q[1])
        time.sleep(0.6)


def _probe(ctx):
    """Cham giua man (KHONG qua Ctx.tap: map_menu se dong menu) -> (toa do o giua | None, loai menu, anh)."""
    ctx.dev.tap(*CENTER)
    time.sleep(1.2)
    img = ctx.dev.screencap()
    return gather.read_mine_xy(img), map_menu.classify(img, ctx.v), img


def _drag(ctx, px, py):
    """Keo ban do (px, py) pixel (noi dung ban do di theo ngon tay), chia khuc <= pan_px."""
    lim = scfg(ctx.cfg)["pan_px"]
    while abs(px) > 1 or abs(py) > 1:
        sx = max(-lim, min(lim, px))
        sy = max(-lim, min(lim, py))
        x0, y0 = CENTER[0] - sx / 2, PAN_Y - sy / 2
        ctx.dev.swipe(int(x0), int(y0), int(x0 + sx), int(y0 + sy), 900)
        time.sleep(0.5)
        px, py = px - sx, py - sy


def read_base(ctx):
    """Ban do the gioi, camera giua can cu -> (x, y) can cu (2 lan doc khop, hoac khop gia tri da luu)."""
    ctx.ensure_world()
    time.sleep(1.0)
    m, idx = _mem(ctx), ctx.dev.idx
    saved = m.fact(idx, BASE_KEY) if m else None
    reads = []
    for _ in range(3):
        xy, kind, img = _probe(ctx)
        if kind == "city":                     # khong the la can cu minh - dong, khong bam gi
            map_menu.dismiss(ctx, img)
        else:
            _close(ctx)
        if not xy:
            continue
        if (saved and tuple(saved) == tuple(xy)) or xy in reads:
            if m:
                m.set_fact(idx, BASE_KEY, list(xy))
            return xy
        reads.append(xy)
    ctx.save_debug("siphon_no_base")
    log.warning("Hut tai nguyen: khong doc duoc toa do can cu (doc %s, da luu %s)", reads, saved)
    return None


def _jacobian(ctx, cur):
    """2 lan keo thu (ngang, doc) -> ma tran px -> o. Do lai moi lan hut (do zoom ban do co the khac)."""
    p = scfg(ctx.cfg)["pan_px"]
    cols = []
    for vec in ((p, 0), (0, p)):
        _drag(ctx, *vec)
        xy, kind, img = _probe(ctx)
        _dismiss(ctx, kind, img)
        if not xy or not cur:
            break
        cols.append(((xy[0] - cur[0]) / p, (xy[1] - cur[1]) / p))
        cur = xy
    jac = [[cols[0][0], cols[1][0]], [cols[0][1], cols[1][1]]] if len(cols) == 2 else None
    if not jac or not plausible_jac(jac):
        dflt = scfg(ctx.cfg)["jac_default"]
        log.warning("Hut tai nguyen: do keo ban do khong hop ly (%s) -> dung ma tran mac dinh %s", jac, dflt)
        return dflt, cur
    log.info("Hut tai nguyen: ma tran keo ban do %s", jac)
    return jac, cur


def _dismiss(ctx, kind, img):
    if kind == "city":
        map_menu.dismiss(ctx, img)
    else:
        _close(ctx)


def goto_tile(ctx, cur, target, jac):
    """Keo ban do toi khi cham giua man ra dung o target -> (True, img menu dang mo, kind) | (False, cur, None)."""
    tries = scfg(ctx.cfg)["pan_tries"]
    for _ in range(tries):
        if cur and tuple(cur) != tuple(target):
            px = solve_pan(jac, (target[0] - cur[0], target[1] - cur[1]))
            if px is None:
                return False, cur, None
            _drag(ctx, *px)
        xy, kind, img = _probe(ctx)
        if xy and tuple(xy) == tuple(target):
            return True, img, kind
        _dismiss(ctx, kind, img)
        cur = xy or cur
    log.info("Hut tai nguyen: khong dua duoc o %s ra giua man (dang o %s)", target, cur)
    return False, cur, None


def occupy(ctx, img):
    """Menu o dat trong dang mo -> "Chiem linh" -> man quan doan -> "Xuat chinh". -> True neu quan doan da di."""
    btn = map_menu.find_buttons(img, ctx.v, ("menu_relocate", "menu_occupy")).get("menu_occupy")
    if not btn:
        _close(ctx)
        return False
    ctx.dev.tap(*btn)                         # thang dev: Ctx dong menu 'land' (P13l)
    time.sleep(1.5)
    if not ctx.wait_for("gather/btn_march", timeout=5):
        ctx.save_debug("siphon_no_march_panel")
        log.warning("Hut tai nguyen: 'Chiem linh' khong ra man quan doan")
        ctx.back_out()
        return False
    ctx.tap_tpl("gather/btn_march", wait=2.0)
    img = ctx.shot()
    if ctx.v.find(img, "common/btn_cancel_exit") or (ctx.v.has("gather/dlg_contested")
                                                     and ctx.v.find(img, "gather/dlg_contested")):
        ctx.save_debug("siphon_dialog")
        log.warning("Hut tai nguyen: hop thoai la sau Xuat chinh - Huy (khong tinh la da gui)")
        ctx.tap_tpl("common/btn_cancel_exit", wait=1.0, fresh=False)
        ctx.back_out()
        return False
    if ctx.v.find(img, "gather/btn_march"):  # van con bang: het linh / het doi
        log.info("Hut tai nguyen: khong xuat chinh duoc (het quan doan / linh?)")
        ctx.back_out()
        return False
    return True


def camp(ctx, base):
    """Gui moi quan doan ranh cam trai o tung o quanh base+offset. -> so quan doan da gui."""
    c = scfg(ctx.cfg)
    targets = camp_targets(base, c["offset"], int(c["max_tiles"]))
    sent = 0
    ctx._menu_watch = 0
    ctx.ensure_world()
    time.sleep(1.0)
    xy, kind, img = _probe(ctx)
    _dismiss(ctx, kind, img)
    jac, cur = _jacobian(ctx, xy or base)
    if not jac:
        ctx.save_debug("siphon_no_pan")
        return 0
    for t in targets:
        if sent >= int(c["max_legions"]) or ctx.march_full():
            break
        ok, got, kind = goto_tile(ctx, cur, t, jac)
        if not ok:
            cur = got
            continue
        cur = t
        if kind != "land":
            log.info("Hut tai nguyen: o %s khong phai dat trong (%s) -> o ke", t, kind or "khong co menu")
            _dismiss(ctx, kind, got)
            continue
        if occupy(ctx, got):
            sent += 1
            log.info("Hut tai nguyen: quan doan %d cam trai o X:%d Y:%d", sent, *t)
            ctx.ensure_world()
            time.sleep(0.8)
    return sent


def recall(ctx):
    """Ban do the gioi: moi dong "Dang don tru" trong khung Hanh quan -> nut quay ve -> "Xac nhan". -> so quan doan."""
    ctx.ensure_world()
    time.sleep(1.0)
    n = 0
    for _ in range(MARCH_ROWS):
        img = ctx.shot()
        dx, dy, w, h = MARCH_LABEL
        ys = [MARCH_ROW_Y0 + k * MARCH_ROW_DY for k in range(MARCH_ROWS)]
        rows = garrison_rows([(y, ocr.text(img, (dx, y + dy, w, h), scale=3, psm=7)) for y in ys])
        if not rows:
            break
        ctx.dev.tap(RECALL_X, rows[0])
        time.sleep(1.2)
        img = ctx.shot()
        ok = ctx.v.find(img, "common/btn_confirm")
        if not ok or not RECALL_RX.search(ocr.text(img, (60, 400, 420, 80), scale=2, psm=6)):
            ctx.save_debug("siphon_recall_dialog")
            log.warning("Hut tai nguyen: bam quay ve dong y=%d khong ra hop thoai 'quan doi quay ve' - dung", rows[0])
            ctx.back_out()
            break
        ctx.tap(ok[0], ok[1], wait=1.5, tpl="common/btn_confirm")
        n += 1
        log.info("Hut tai nguyen: thu quan doan dang don tru (dong y=%d) ve can cu", rows[0])
    return n


def maybe_recall(ctx):
    """Runner goi dau moi luot ghe: con quan bot da cam trai ma het cua so hut / can cu co khien -> thu ve."""
    m, idx = _mem(ctx), ctx.dev.idx
    camped = m.fact(idx, CAMPED_KEY) if m else None
    if not camped:
        return 0
    win = active(m, idx)
    state = None
    if win:
        ctx.ensure_city()
        state, _ = warday.screen_shield(ctx)
    if not recall_due(camped, win, state):
        return 0
    log.info("Hut tai nguyen: %s -> thu %s quan doan cam trai ve", "can cu dang co khien" if win else "het cua so hut",
             camped)
    n = recall(ctx)
    m.set_fact(idx, CAMPED_KEY, 0)
    ctx.ensure_city()
    return n


# ---------- tui do ----------
def _max_slider(ctx, img):
    """Bang so luong -> keo thanh truot toi MAX. -> (so, tong) doc duoc | None."""
    plus = ctx.v.find(img, resources.PLUS, th=resources.BTN_TH)
    if not plus:
        return None
    px, py = int(plus[0]), int(plus[1])
    ctx.dev.swipe(px + KNOB_DX, py, px + END_DX, py, 600)
    time.sleep(0.6)
    img = ctx.shot()
    dx, dy, w, h = COUNT_ROI
    return parse_count(ocr.text(img, (px + dx, py + dy, w, h), scale=3, psm=7))


def _open_res_screen(ctx):
    """Thanh pho -> man "Tai nguyen" (qua bang "Thuc pham" -> 'Den' dong "Dung dao cu"). -> True neu dang o man do."""
    ctx.ensure_city()
    ctx.tap(*TOPBAR_RES, wait=1.5)
    img = ctx.shot()
    if not resources.find_title(img, ctx.v):
        dx, dy, w, h = PANEL_TEXT
        y = items_row([(r, ocr.text(img, (dx, r + dy, w, h), scale=2, psm=6)) for r in go_buttons(img)])
        if y is not None:
            gx = sum(GO_COL) // 2
            log.info("Hut tai nguyen: bang tai nguyen -> 'Den' dong 'Dung dao cu' @%d,%d", gx, y)
            ctx.tap(gx, y, wait=1.5)
            img = ctx.shot()
    if resources.find_title(img, ctx.v):
        return True
    ctx.save_debug("siphon_no_res_screen")
    log.warning("Hut tai nguyen: cham thanh tai nguyen khong mo man 'Tai nguyen' - bo buoc dung goi")
    ctx.ensure_city()
    return False


def _use_row(ctx, row, list_img):
    """Bam "Dung" 1 hang (goi DA CO) -> bang so luong keo MAX -> "Dung". -> True neu kho tang."""
    before = resources.read_storage(list_img, ctx.v)
    ctx.tap(row[0], row[1], wait=1.2, tpl=resources.USE)
    big, dimg = resources._wait(ctx, resources.find_dialog, looks=3)
    cnt = None
    if big:
        cnt = _max_slider(ctx, dimg)
        big = resources.find_dialog(ctx.shot(), ctx.v) or big
        ctx.tap(big[0], big[1], wait=1.5, tpl=resources.USE_BIG)
    ctx.dismiss_reward(1)                     # live #2 03/12: hang y~520 dung ngay, khong co bang so luong
    after = resources.read_storage(ctx.shot(), ctx.v)
    up = resources.storage_up(before, after)
    log.info("Hut tai nguyen: dung goi @%d,%d (so luong %s), kho %s -> %s", *row,
             cnt if big else "khong co bang", before[0], after[0])
    if not up:
        ctx.save_debug("siphon_bag_no_change")
    return up


def use_bag(ctx):
    """Man "Tai nguyen": "Dung" het moi goi DA CO o 5 tab. -> so lan dung."""
    cap = int(scfg(ctx.cfg)["bag_max_uses"])
    if not _open_res_screen(ctx):
        return 0
    used = 0
    for tab in TABS:
        ctx.tap(*tab, wait=1.2)
        while used < cap:
            rows, list_img = resources._wait(ctx, resources.find_list, looks=3)
            if not rows:
                break
            ok = _use_row(ctx, rows[0], list_img)
            used += 1
            if not ok:
                break                         # kho khong tang -> sang tab ke (khong lap vo ich)
    resources._leave_list(ctx)
    ctx.ensure_city()
    return used


def run(ctx):
    """Nut web "Hut tai nguyen". -> dict ket qua (cung ghi state.json -> siphon_last)."""
    c, idx, now = scfg(ctx.cfg), ctx.dev.idx, time.time()
    mem = _mem(ctx)
    res = {"t": now, "result": None, "bag": 0, "legions": 0, "base": None, "until": None}
    war = warday.window(mem, idx, ctx.cfg, now) is not None
    state = None
    if not war and is_farm(ctx.cfg, idx):
        ctx.ensure_city()
        state, _ = warday.screen_shield(ctx)
    why = blocked_reason(ctx.cfg, idx, war, state)
    if why:
        log.warning("Hut tai nguyen may #%d: KHONG lam (%s)", idx, {
            NOT_FARM: "may khong danh dau farm / la tai khoan chinh", WARDAY: "ngay chien tranh - giu khien",
            SHIELDED: "can cu dang co khien (bot khong go khien)"}[why])
        res["result"] = why
    else:
        if c["use_bag"]:
            res["bag"] = use_bag(ctx)
        base = read_base(ctx)
        res["base"] = list(base) if base else None
        if not base:
            res["result"] = NO_BASE
        else:
            res["legions"] = camp(ctx, base)
            if mem and res["legions"]:
                mem.set_fact(idx, CAMPED_KEY, int(mem.fact(idx, CAMPED_KEY) or 0) + res["legions"])
            res["result"] = OK if res["legions"] else NO_TILE
            until = time.time() + int(c["window_min"]) * 60
            if mem:
                mem.set_fact(idx, WINDOW_KEY, until)
            res["until"] = until
            log.info("Hut tai nguyen may #%d: can cu X:%d Y:%d, %d quan doan cam trai, %d lan dung goi; khong bat "
                     "khien toi %s", idx, base[0], base[1], res["legions"], res["bag"],
                     time.strftime("%H:%M", time.localtime(until)))
        ctx.ensure_city()
    if getattr(ctx, "store", None):
        ctx.store.update(idx, siphon_last=res)
    return res
