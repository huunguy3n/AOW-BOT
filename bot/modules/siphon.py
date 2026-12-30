"""Hut tai nguyen farm -> tai khoan chinh (chu du an 03/12/2026, docs/strategy/hut-tai-nguyen-plan.md H1).

CHI phan farm (#1 do nguoi choi tu dieu khien, bot khong tan cong ai). Chu du an 05/12: MOT nut tong tren web "Hut tai
nguyen" -> hop chon may -> moi may chon: trang thai go -> lan ghe ke tiep chay run() (khong nam trong ORDER) -> out
(quan da ra, may TAM DUNG vong lap, khong bat khien) -> bam lai nut ("Thu quan ve") -> back -> lan ghe: thu quan ve
roi chay du vong -> het trang thai. Ngay chien tranh toi khi may dang out -> tu thu quan ve + giu khien.
Moi lan run():
  1. Ngay chien tranh / can cu dang co khien -> KHONG lam gi (khien ngay chien tranh uu tien so 1; bot khong go khien).
  2. Mo man "Tai nguyen" (cham thanh tai nguyen tren cung thanh pho) -> moi tab: nut "Dung" xanh (goi DA CO, khong
     bao gio nut teal gia kim cuong - Ctx van chan qua resources.forbidden) -> thanh truot so luong MAX -> "Dung".
  3. CHI khi cam trai (siphon.mode camp / camp_fallback; mac dinh tat, needs_base): ra ban do the gioi (camera giua can cu) -> cham giua man doc toa do can cu "X:.. Y:.." (fact base_xy, 2 lan doc
     khop nhau hoac khop gia tri da luu).
  4. O trai = can cu + siphon.offset (mac dinh "len 10 o" = Y-10, truc can kiem tren may that); moi quan doan 1 o
     (o dau roi cac o ke). Keo ban do toi khi o giua man DUNG toa do (vong kin: ma tran px -> o do tu 2 lan keo thu),
     cham giua -> menu o dat trong -> "Chiem linh" -> man quan doan -> "Xuat chinh". O khong trong / hop thoai la ->
     Huy, o ke tiep. Lap toi khi "Hanh quan x/y" day.
  5. Trang thai out (state.json siphon_phase): defense / shield KHONG bat khien (tru ngay chien tranh). Web hien toa
     do can cu de nguoi choi danh tay tu #1.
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
    "window_min": 30,       # (cu) cua so khong bat khien theo gio - 05/12 thay bang trang thai out toi khi bam Thu quan ve
    "offset": [0, 10],      # (dx, dy) o trai so voi can cu: "len 10 o" tren man = Y+10 (live #2 03/12)
    "offsets": None,        # 05/12: nhieu huong [[dx, dy]...] (None -> chi offset); moi huong 1 cum o (giua + vong 1)
    "cluster_fails": 2,     # cum hong "Chiem linh" chung nay lan (song, nui...) -> sang huong ke
    "max_tiles": 8,         # so o thu toi da (o dau + o ke)
    "max_legions": 5,
    "pan_px": 160,          # 1 lan keo ban do toi da chung nay px
    "pan_tries": 12,
    # Chu du an 05/12 (#2 keo man hinh xuong lien tuc): OCR doc sai toa do (Y 336 -> ~3400) -> bot tuong o rat xa, keo
    # hang nghin lan. Toa do doc duoc lech qua xa diem dang biet -> bo, khong tin; moi lan dua o ra giua keo toi da
    # max_drag_px roi cham doc lai.
    "max_read_dist": 40,    # o: lech hon -> lan doc hong
    "max_drag_px": 640,     # px moi vong goto_tile (4 khuc pan_px)
    "jac_default": [[-0.01875, 0.0], [0.0, 0.01875]],   # live #2 03/12: luoi thang, ~53 px / o
    "use_bag": True,
    "spend_gems": True,     # 28/12: tieu het kim cuong cua farm (siphon_gems) - chi trong luot hut
    "bag_max_uses": 40,     # tong lan "Dung" toi da / lan hut
    # Chu du an 07/12 ("Yes, revisit"): may dang out van duoc ghe lai moi chung nay phut -> quan doan thu thap da ve
    # can cu thi gui di lai (can cu luon trong quan). 0 = tat.
    "resend_min": 60,
    # Chu du an 14/12: dang hut thi chu du an TU dang nhap tai khoan chinh bang dien thoai de danh farm -> bot KHONG
    # dang nhap tai khoan chinh tren gia lap (2 noi cung dang nhap se da nhau) toi khi bam "Thu quan ve" xong.
    "main_hands_off": True,
}
WINDOW_KEY = "siphon_until"    # (cu, 03/12) cua so khong khien theo gio - thay bang siphon_phase 05/12
PHASE_KEY = "siphon_phase"     # state.json theo may: go | out | back (chu du an 05/12, nut tong tren web)
GO, OUT, BACK = "go", "out", "back"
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
    """Chu du an 05/12: moi may tru tai khoan chinh deu hut duoc (chon may o hop thoai nut tong, khong con tuy chon
    'farm' theo may)."""
    return idx not in mains(cfg)


def mains(cfg):
    """Cac tai khoan chinh (tick tren web, 24/12) - cfg_for dien "main_accounts"; khong co thi main_idx."""
    return cfg.get("main_accounts", [scfg(cfg)["main_idx"]])


def phase(store, idx):
    try:
        return (store.inst(idx) or {}).get(PHASE_KEY) if store else None
    except Exception:
        return None


def set_phase(store, idx, p):
    if store:
        store.update(idx, **{PHASE_KEY: p, "siphon_phase_at": time.time()})


def paused(store, mem, cfg, idx, now=None):
    """Runner: may dang out (quan dang cam trai cho #1 danh) -> khong vao vong lap. Ngay chien tranh -> khong dung
    (lan ghe se thu quan ve va giu khien)."""
    if phase(store, idx) != OUT:
        return False
    return warday.window(mem, idx, cfg, now or time.time()) is None


SENT_KEY = "siphon_sent_at"   # state.json theo may: lan cuoi gui quan (run / resend)


def resend_due(store, mem, cfg, idx, now=None):
    """(Runner) May dang out, khong phai ngay chien tranh, lan gui cuoi qua siphon.resend_min phut -> ghe gui lai."""
    if phase(store, idx) != OUT:
        return False
    mins = float(scfg(cfg).get("resend_min") or 0)
    if mins <= 0:
        return False
    now = now or time.time()
    inst = (store.inst(idx) or {}) if store else {}
    try:
        if now - float(inst.get(SENT_KEY) or inst.get("siphon_phase_at") or 0) < mins * 60:
            return False
    except (TypeError, ValueError):
        pass
    return warday.window(mem, idx, cfg, now) is None


def start(store, cfg, ids):
    """Nut tong lan 1: may chon (tru tai khoan chinh, tru may dang out) -> go. -> danh sach may da dat."""
    out = []
    for i in ids:
        if is_farm(cfg, i) and phase(store, i) not in (GO, OUT):
            set_phase(store, i, GO)
            out.append(i)
    return out


def stop(store, ids):
    """Nut tong lan 2: may go (chua gui) -> bo; may out -> back (lan ghe thu quan ve). -> may can ghe."""
    back = []
    for i in ids:
        p = phase(store, i)
        if p == GO:
            set_phase(store, i, None)
        elif p in (OUT, BACK):
            set_phase(store, i, BACK)
            back.append(i)
    return back


def any_active(store, ids):
    """Co may nao dang trong dot hut (go / out / back)? Ham thuan tren store."""
    return any(phase(store, i) in (GO, OUT, BACK) for i in ids)


def main_off(store, cfg, idx, ids):
    """Chu du an 14/12 ("toi tu login bang dien thoai"): dang hut -> tai khoan chinh do nguoi choi dieu khien tren dien
    thoai -> bot khong ghe, khong dang nhap no. -> ly do | None."""
    c = scfg(cfg)
    if not c.get("main_hands_off", True) or idx not in mains(cfg) or not any_active(store, ids):
        return None
    return "dang hut tai nguyen - tai khoan chinh do chu du an tu dang nhap (dien thoai), bot khong dang nhap"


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
    if phase(getattr(ctx, "store", None), idx) not in (GO, OUT) and not active(mem, idx, now):
        return False
    if warday.window(mem, idx, ctx.cfg, now) is not None:
        return False
    log.info("Hut tai nguyen: dang hut (quan da ra cho tai khoan chinh danh) -> khong bat khien")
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


def near(xy, ref, lim):
    """(ham thuan) Toa do doc duoc nam trong lim o quanh ref? Khong co ref -> tin."""
    if not xy:
        return False
    if not ref:
        return True
    return abs(xy[0] - ref[0]) <= lim and abs(xy[1] - ref[1]) <= lim


def clamp_pan(px, lim):
    """(ham thuan) Thu nho vec keo (giu huong) de moi truc <= lim px."""
    m = max(abs(px[0]), abs(px[1]))
    if m <= lim or m == 0:
        return px
    k = lim / m
    return (px[0] * k, px[1] * k)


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


def _close(ctx, img=None):
    """Dong menu / bang tren ban do bang Back - CHI khi con thay menu vong tron hoac dang khong o ban do tran.
    Chu du an 05/12 ("Chiem linh bam roi tro choi lien tuc"): truoc day Back bam mu sau moi lan cham thu o, ca khi
    menu da dong (cham o song / o khong co menu, 'Chiem linh' khong ra man quan doan) -> hop thoai "Roi tro choi?"
    hien lien tuc. Van hien -> Huy + canh bao. -> True neu da bam Back."""
    img = img if img is not None else ctx.shot()
    if not need_back(bool(map_menu.find_buttons(img, ctx.v)), ctx.is_home(img)):
        return False
    ctx.dev.back()
    time.sleep(0.8)
    img = ctx.shot()
    q = ctx.v.find(img, "common/btn_cancel_exit")
    if q:
        log.warning("Hut tai nguyen: Back mo hop thoai thoat game -> Huy")
        ctx.dev.tap(q[0], q[1])
        time.sleep(0.6)
    return True


def need_back(menu_open, at_home):
    """Ham thuan: menu vong tron con mo -> Back dong menu; ban do tran (nut Thanh pho/The gioi) khong menu -> KHONG
    Back (Back o do = "Roi tro choi?"); bang khac dang mo (khong thay nut ban do) -> Back."""
    return bool(menu_open or not at_home)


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
            _close(ctx, img)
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
        if not cur or not near(xy, cur, scfg(ctx.cfg)["max_read_dist"]):
            if xy:
                log.info("Hut tai nguyen: doc toa do %s lech qua xa %s - bo lan doc", xy, cur)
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
        _close(ctx, img)


def goto_tile(ctx, cur, target, jac):
    """Keo ban do toi khi cham giua man ra dung o target -> (True, img menu dang mo, kind) | (False, cur, None)."""
    c = scfg(ctx.cfg)
    tries, lim = c["pan_tries"], c["max_read_dist"]
    for _ in range(tries):
        if cur and tuple(cur) != tuple(target):
            px = solve_pan(jac, (target[0] - cur[0], target[1] - cur[1]))
            if px is None:
                return False, cur, None
            _drag(ctx, *clamp_pan(px, c["max_drag_px"]))
        xy, kind, img = _probe(ctx)
        if xy and tuple(xy) == tuple(target):
            return True, img, kind
        _dismiss(ctx, kind, img)
        if near(xy, target, lim) or near(xy, cur, lim):
            cur = xy                          # doc lech qua xa (OCR hong) -> giu cur cu, khong keo theo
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
        _close(ctx)                           # menu con mo -> Back; da dong -> khong bam (tranh "Roi tro choi?")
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


def camp_plan(base, offsets, n):
    """Ham thuan 05/12: [(cum, o)...] - moi huong (offset) 1 cum: o giua + vong 1 (9 o), toi da n o, khong trung."""
    out, seen = [], set()
    for k, off in enumerate(offsets):
        for t in camp_targets(base, off, 9):
            if t not in seen and len(out) < n:
                seen.add(t)
                out.append((k, t))
    return out


def camp(ctx, base):
    """Gui moi quan doan ranh cam trai o tung o quanh base+offset (nhieu huong). -> so quan doan da gui."""
    c = scfg(ctx.cfg)
    offsets = c.get("offsets") or [c["offset"]]
    plan = camp_plan(base, offsets, int(c["max_tiles"]))
    fails, cluster_max = {}, int(c.get("cluster_fails", 2))
    sent = 0
    ctx._menu_watch = 0
    ctx.ensure_world()
    time.sleep(1.0)
    xy, kind, img = _probe(ctx)
    _dismiss(ctx, kind, img)
    jac, cur = _jacobian(ctx, xy if near(xy, base, int(c["max_read_dist"])) else base)
    if not jac:
        ctx.save_debug("siphon_no_pan")
        return 0
    for k, t in plan:
        if sent >= int(c["max_legions"]) or ctx.march_full():
            break
        if fails.get(k, 0) >= cluster_max:
            continue                          # huong nay la song / nui -> bo ca cum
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
        else:
            fails[k] = fails.get(k, 0) + 1
            if fails[k] >= cluster_max and k + 1 < len(offsets):
                log.info("Hut tai nguyen: huong %s hong 'Chiem linh' %d lan (song / nui?) -> huong %s", offsets[k],
                         fails[k], offsets[k + 1])
    return sent


def needs_base(cfg):
    """Ham thuan: co can doc toa do can cu khong? Chi cam trai moi dung (chu du an 20/12: "buoc gui quan con thua 1 buoc
    bam chiem lanh tho"; #5 doc khong ra toa do -> bo luon ca gui quan thu thap)."""
    c = scfg(cfg)
    return c.get("mode", "gather") != "gather" or bool(c.get("camp_fallback", False))


def send_out(ctx, base):
    """07/12 (chu du an: "thay vi chiem cho cam trai thi gui thang di farm"): gui HET quan doan ranh di thu thap (bo
    de danh cho phan quan) -> can cu trong quan. Gui khong duoc quan doan nao va siphon.camp_fallback (mac dinh TAT, 11/12) -> cam trai.
    -> so quan doan da ra."""
    c = scfg(ctx.cfg)
    sent = 0
    if c.get("mode", "gather") == "gather":
        from bot.modules import gather
        ctx.no_reserve = True
        try:
            sent = int(gather.run(ctx) or 0)
        except Exception as e:     # noqa: BLE001 - loi thu thap khong lam hong lan hut
            log.warning("Hut tai nguyen: gui thu thap loi %s", e)
        finally:
            ctx.no_reserve = False
        log.info("Hut tai nguyen: gui %d quan doan di thu thap", sent)
        if sent or not c.get("camp_fallback", False) or ctx.march_full():
            return sent
        log.info("Hut tai nguyen: khong gui duoc quan doan thu thap nao -> cam trai")
        return sent + camp(ctx, base)
    return sent + camp(ctx, base)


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
    """Runner goi dau moi luot ghe: bam "Thu quan ve" (back) / ngay chien tranh khi dang out -> thu moi quan doan don
    tru ve, het trang thai hut. (Cu) con quan bot da cam trai ma het cua so / can cu co khien -> thu ve."""
    m, idx, store = _mem(ctx), ctx.dev.idx, getattr(ctx, "store", None)
    p = phase(store, idx)
    if p in (BACK, OUT):
        war = warday.window(m, idx, ctx.cfg, time.time()) is not None
        if p == OUT and not war:
            return 0
        log.info("Hut tai nguyen: %s -> thu quan doan don tru ve", "bam Thu quan ve" if p == BACK else
                 "ngay chien tranh")
        if not in_game(ctx):     # 05/12: game khong vao duoc -> GIU trang thai, ghe lai (toi da GO_TRIES lan)
            tries = int((store.inst(idx) if store else {}).get("siphon_tries") or 0) + 1
            keep = tries < GO_TRIES
            log.warning("Thu quan ve may #%d: chua vao duoc thanh pho (lan %d/%d) -> %s", idx, tries, GO_TRIES,
                        "thu lai lan ghe sau" if keep else "bo - thu quan tay")
            if store:
                store.update(idx, siphon_tries=tries if keep else 0)
            set_phase(store, idx, (BACK if p == BACK else OUT) if keep else None)
            return 0
        n = recall(ctx)
        if m:
            m.set_fact(idx, CAMPED_KEY, 0)
        set_phase(store, idx, None)
        if store:
            store.update(idx, siphon_tries=0)
        ctx.ensure_city()
        return n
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
    if not up and big:                        # 28/12: kho hien "12.9M" -> goi nho khong lam doi so; het chong thi nut "Dung" mat
        n0, n1 = (len(resources.find_list(i, ctx.v)) for i in (list_img, ctx.shot()))
        up = n1 < n0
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
        scrolled = False
        while used < cap:
            rows, list_img = resources._wait(ctx, resources.find_list, looks=3)
            if not rows:
                if scrolled:
                    break
                scrolled = True               # goi to (5M...) nam duoi man hinh
                ctx.dev.swipe(250, 850, 250, 350, 400)
                time.sleep(0.8)
                continue
            ok = _use_row(ctx, rows[0], list_img)
            used += 1
            if not ok:
                break                         # kho khong tang -> sang tab ke (khong lap vo ich)
    resources._leave_list(ctx)
    ctx.ensure_city()
    return used


GO_TRIES = 3   # 05/12: so lan ghe toi da khi game khong vao duoc thanh pho


def in_game(ctx):
    """Dang o thanh pho trong game (sau ensure_city)? Game chua mo / man hinh chinh Android -> False."""
    from bot import screens
    try:
        ctx.ensure_city()
        return screens.identify(ctx.shot(), ctx.v)[0] == "city"
    except Exception as e:     # khong chup duoc man hinh...
        log.warning("Hut tai nguyen: kiem thanh pho loi %s", e)
        return False


def run(ctx):
    """Nut web "Hut tai nguyen". -> dict ket qua (cung ghi state.json -> siphon_last)."""
    c, idx, now = scfg(ctx.cfg), ctx.dev.idx, time.time()
    mem = _mem(ctx)
    res = {"t": now, "result": None, "bag": 0, "legions": 0, "base": None, "until": None}
    store = getattr(ctx, "store", None)
    if not in_game(ctx):
        # 05/12 (#0 #2 live: game khong mo, man hinh chinh LDPlayer -> dung goi / doc toa do / cam trai deu truot roi
        # het trang thai): chua vao duoc game -> GIU go, runner thu lai lan ghe sau (toi da GO_TRIES lan)
        tries = int((store.inst(idx) if store else {}).get("siphon_tries") or 0) + 1
        res["result"] = ERROR
        keep = tries < GO_TRIES
        log.warning("Hut tai nguyen may #%d: chua vao duoc thanh pho trong game (lan %d/%d) -> %s", idx, tries,
                    GO_TRIES, "thu lai lan ghe sau" if keep else "bo")
        if store:
            store.update(idx, siphon_last=res, siphon_tries=tries if keep else 0)
        set_phase(store, idx, GO if keep else None)
        return res
    war = warday.window(mem, idx, ctx.cfg, now) is not None
    state = None
    if not war and is_farm(ctx.cfg, idx):
        ctx.ensure_city()
        state, _ = warday.screen_shield(ctx)
        res["shield"] = state
        if state == "on":
            # Chu du an 07/12 ("hut tai nguyen dang xung dot voi khien"): truoc day can cu co khien -> KHONG lam, het
            # trang thai -> bot lai duoc bat khien. Nay van dung goi + gui quan, giu trang thai: bot khong bat khien moi,
            # khien dang co tu het han (game khong co nut go khien).
            log.warning("Hut tai nguyen may #%d: can cu dang co khien - van gui quan, khong bat them khien; khien cu "
                        "het han thi tai khoan chinh danh duoc", idx)
    why = blocked_reason(ctx.cfg, idx, war, None if c.get("ignore_shield", True) else state)
    if why:
        log.warning("Hut tai nguyen may #%d: KHONG lam (%s)", idx, {
            NOT_FARM: "la tai khoan chinh", WARDAY: "ngay chien tranh - giu khien",
            SHIELDED: "can cu dang co khien (bot khong go khien)"}[why])
        res["result"] = why
    else:
        if c["spend_gems"]:         # chu du an 28/12: dung het kim cuong + goi trong tui, mua Tiem VIP, mua dao cu
            from bot.modules import siphon_gems
            got = siphon_gems.run(ctx)
            res["bag"], res["gems"] = got["bag"], got["gems"]
        elif c["use_bag"]:
            res["bag"] = use_bag(ctx)
        if needs_base(ctx.cfg):
            base = read_base(ctx)
        else:     # 20/12: chi gui thu thap -> khong cham o dat giua ban do (menu "Chiem linh") de doc toa do; web dung so da luu
            base = mem.fact(idx, BASE_KEY) if mem else None
        res["base"] = list(base) if base else None
        if not base and needs_base(ctx.cfg):
            res["result"] = NO_BASE
        else:
            res["legions"] = send_out(ctx, base)
            if mem and res["legions"]:
                mem.set_fact(idx, CAMPED_KEY, int(mem.fact(idx, CAMPED_KEY) or 0) + res["legions"])
            res["result"] = OK if res["legions"] else NO_TILE
            log.info("Hut tai nguyen may #%d: can cu %s, %d quan doan da gui, %d lan dung goi; khong bat "
                     "khien toi khi bam 'Thu quan ve'", idx, "X:%d Y:%d" % tuple(base) if base else "chua biet toa do",
                     res["legions"], res["bag"])
        ctx.ensure_city()
    # 07/12: da chon hut (khong phai tai khoan chinh / ngay chien tranh) -> LUON out toi khi bam "Thu quan ve", ke ca
    # khi khong gui duoc quan: truoc day het trang thai -> may vao lai vong lap, defense / shield bat khien (#5 06/12
    # 23:53 bat khien 1h ngay sau lan hut gui 0 quan doan) -> tai khoan chinh khong danh duoc.
    set_phase(store, idx, OUT if res["result"] not in (NOT_FARM, WARDAY) else None)
    if store:
        store.update(idx, siphon_last=res, siphon_tries=0, **{SENT_KEY: now})
    return res


def resend(ctx):
    """Chu du an 07/12: lan ghe may dang out (runner, moi siphon.resend_min phut) -> quan doan thu thap da ve thi gui
    di lai (khong de danh cho phan quan). Giu trang thai out; khong dung goi, khong bat khien. -> so quan doan gui."""
    idx, now, store = ctx.dev.idx, time.time(), getattr(ctx, "store", None)
    if phase(store, idx) != OUT:
        return 0
    if store:
        store.update(idx, **{SENT_KEY: now})     # ghe hong cung doi resend_min, khong ghe lien tuc
    if not in_game(ctx):
        log.warning("Hut tai nguyen may #%d: ghe gui lai nhung chua vao duoc thanh pho - doi lan sau", idx)
        return 0
    if ctx.march_full():
        log.info("Hut tai nguyen may #%d: ghe lai, hanh quan da day - khong gui them", idx)
        return 0
    m = _mem(ctx)
    base = m.fact(idx, BASE_KEY) if m else None
    if base or not needs_base(ctx.cfg):
        n = send_out(ctx, tuple(base) if base else None)
    else:                                      # chua biet toa do can cu -> chi thu thap, khong cam trai
        ctx.no_reserve = True
        try:
            n = int(gather.run(ctx) or 0)
        except Exception as e:     # noqa: BLE001
            log.warning("Hut tai nguyen: gui thu thap loi %s", e)
            n = 0
        finally:
            ctx.no_reserve = False
    log.info("Hut tai nguyen may #%d: ghe lai, gui them %d quan doan", idx, n)
    if store:
        last = dict((store.inst(idx) or {}).get("siphon_last") or {})
        last.update(resend_t=now, resend_n=n)
        store.update(idx, siphon_last=last)
    ctx.ensure_city()
    return n
