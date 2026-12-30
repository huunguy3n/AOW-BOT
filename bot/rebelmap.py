"""Ban do Phan quan Co giap (chu du an 26/12): o "Tim kiem" cua game LUON tinh tu can cu va chi thay con gan nhat, con
cap cang cao cang gan trung tam (280,280) -> bot tu dua camera di quet tu trung tam ra, chia ban do thanh o vuong nho
(ten "35-36") va NHO toa do tung con da thay / da danh de lan sau nhay thang toi.

Do that #1 26/12: thanh "#32X: 220Y: 324" = o giua man (270,452); ~53 px / o, phai = X tang, len = Y tang; cham thanh do
mo bang "Nhap toa do" (go X, Y roi "Den"). 1 con chi cho 1 quan doan ("Cung mot ke dich, chi co the tao mot don vi")."""
import functools
import logging
import re
import time
from pathlib import Path

import cv2

from bot import mapwait, ocr

log = logging.getLogger("aow")

FACT = "rebels_map"            # {"spots": [{xy, lv, seen, hit, miss}], "scan": {"35-36": giay}}
CENTER = (280, 280)
SIZE = 560
CELL = 8                       # canh o vuong (o dat): 1 man phu ~8 x 10
PX = 53.0                      # px / o dat
MID = (245, 496)               # nhan ten Co giap khi con do dung giua man (nhan nam duoi than)
BAR_ROI = (205, 690, 150, 26)
BAR_TAP, X_BOX, Y_BOX, GO_BTN = (368, 703), (166, 502), (400, 502), (268, 590)
LEVELS = (1, 5, 10, 15, 20, 25, 30, 35)
SAME = 3                       # lech <= N o = cung 1 con
HIT_S = 15 * 60                # vua gui quan toi: con do da co tap ket / da chet
SEEN_S = 36 * 3600             # toa do cu hon -> quen (tru cho da tung danh: giu KEEP_S)
KEEP_S = 7 * 86400
MISS_S = 2 * 3600              # nhay toi khong thay -> N giay sau moi thu lai cho do
RESCAN_S = 3 * 3600            # o vua quet -> khong quet lai
VIEW = (90, 150, 390, 540)     # vung nhin nhan khong bi nut / khung che


# ---- ham thuan ----
def parse_bar(text):
    """'#32X:220Y:324' -> (220, 324) | None. OCR doc ':' thanh so ("Y2355") -> lay 3 chu so cuoi."""
    m = re.search(r"X\D*(\d{1,4})\D*Y\D*(\d{1,4})", text or "")
    if not m:
        return None
    out = tuple(int(g) if int(g) < SIZE else int(g[-3:]) for g in m.groups())
    return out if all(0 <= v <= SIZE for v in out) else None


def cell_of(xy):
    return f"{int(xy[0]) // CELL}-{int(xy[1]) // CELL}"


def cell_mid(name):
    a, b = (int(v) for v in name.split("-"))
    return a * CELL + CELL // 2, b * CELL + CELL // 2


def tile_of(cam, label):
    """Nhan ten o (lx, ly) tren man, camera dang o cam -> toa do con Co giap."""
    return round(cam[0] + (label[0] - MID[0]) / PX), round(cam[1] - (label[1] - MID[1]) / PX)


def far(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def spot_at(data, xy):
    return next((s for s in data.get("spots", []) if far(s["xy"], xy) <= SAME), None)


def busy(data, xy, now):
    """Con o xy vua duoc minh gui quan toi?"""
    s = spot_at(data, xy)
    return bool(s and now - (s.get("hit") or 0) < HIT_S)


def note(data, xy, lv, now, hit=False):
    """Ghi 1 con thay duoc / vua danh."""
    spots = data.setdefault("spots", [])
    s = spot_at(data, xy)
    if s is None:
        s = {"xy": list(xy), "lv": lv, "seen": now, "hit": None, "n": 0}
        spots.append(s)
    s.update(xy=list(xy), lv=lv or s.get("lv"), seen=now, miss=None)
    if hit:
        s.update(hit=now, n=s.get("n", 0) + 1)
    spots[:] = sorted((q for q in spots if now - q["seen"] < (KEEP_S if q.get("n") else SEEN_S)),
                      key=lambda q: -q["seen"])[:80]
    return s


def candidates(data, lv, now, base=None):
    """Toa do da nho cho cap lv nen nhay toi: chua co quan minh, khong vua nhay hut -> cho vua thay truoc, roi gan can cu."""
    ok = [s for s in data.get("spots", []) if s.get("lv") == lv and now - (s.get("hit") or 0) >= HIT_S
          and now - (s.get("miss") or 0) >= MISS_S]
    return [tuple(s["xy"]) for s in sorted(ok, key=lambda s: (int((now - s["seen"]) // 1800),
                                                              far(s["xy"], base) if base else 0))]


def ring(xy):
    """O nam o vong thu may quanh trung tam ban do."""
    return max(abs(int(v) // CELL - c // CELL) for v, c in zip(xy, CENTER))


def start_ring(data, levels):
    """Vong nen quet truoc: vong thuong gap cap do; chua gap -> giua vong cua cap cao hon va cap thap hon da biet (cap
    cang cao cang gan trung tam); khong biet gi -> 0 (trung tam)."""
    med = {}
    for s in data.get("spots", []):
        med.setdefault(s.get("lv"), []).append(ring(s["xy"]))
    med = {k: sorted(v)[len(v) // 2] for k, v in med.items() if k}
    same = [med[k] for k in levels if k in med]
    if same:
        return min(same)
    lv = max(levels)
    up, low = [k for k in med if k > lv], [k for k in med if k < lv]
    if low:
        return ((med[min(up)] if up else 0) + med[max(low)]) // 2
    return med[min(up)] + 1 if up else 0


def in_view(cam):
    """Cac o vuong nam tron trong man khi camera o cam (nhan ten nhin duoc: ~4 o ngang, 5 o len, 3 o xuong)."""
    out = set()
    for a in range((cam[0] - 8) // CELL, (cam[0] + 8) // CELL + 1):
        for b in range((cam[1] - 8) // CELL, (cam[1] + 8) // CELL + 1):
            x, y = cell_mid(f"{a}-{b}")
            if abs(x - cam[0]) <= 3 and -3 <= y - cam[1] <= 4:
                out.add(f"{a}-{b}")
    return out


def next_cell(data, levels, cam, now, max_ring=14):
    """O ke tiep de quet: chua quet trong RESCAN_S; vong gan trung tam nhat truoc (da biet cap do hay o vong nao -> tu vong
    do), cung vong thi o gan camera nhat. -> ten o | None."""
    r0 = start_ring(data, levels)
    scan, c = data.get("scan", {}), CENTER[0] // CELL
    best = None
    for a in range(c - max_ring, c + max_ring + 1):
        for b in range(c - max_ring, c + max_ring + 1):
            name = f"{a}-{b}"
            if now - scan.get(name, 0) < RESCAN_S:
                continue
            mid = cell_mid(name)
            k = (abs(ring(mid) - r0), far(mid, cam) if cam else 0, a, b)
            if best is None or k < best[0]:
                best = (k, name)
    return best[1] if best else None


@functools.lru_cache(maxsize=1)
def _lv_tpl():
    out = {}
    for f in (Path(__file__).resolve().parent.parent / "templates/rebels/lv").glob("*.png"):
        t = cv2.imread(str(f))
        if t is not None and f.stem.isdigit():
            out[int(f.stem)] = t.min(axis=2)
    return out


def label_level(img, lx, ly):
    """So trong hinh thoi ben trai nhan -> cap (chi nhan cap Co giap co that) | None. Khop anh so truoc (do that: cung
    cap >= 0,90, khac cap <= 0,80; OCR doc rong tren nen lanh tho xanh / do), khong co mau -> OCR >= 2 lan giong nhau."""
    x, y = int(lx) - 45, int(ly) + 3
    a = img[max(0, y - 16):y + 16, max(0, x - 20):x + 20].min(axis=2)
    sc = {n: float(cv2.matchTemplate(a, t, cv2.TM_CCOEFF_NORMED).max()) for n, t in _lv_tpl().items()
          if a.shape[0] >= t.shape[0] and a.shape[1] >= t.shape[1]}
    if sc and max(sc.values()) >= 0.86:
        return max(sc, key=sc.get)
    got = {}
    for dx, dy, w, h, k in ((62, 12, 26, 24, 4), (60, 9, 22, 18, 4), (60, 9, 22, 18, 6), (66, 12, 30, 24, 4)):
        t = ocr.text(img, (max(0, int(lx) - dx), int(ly) - dy, w, h), "0123456789", scale=k, psm=7) or ""
        if t.isdigit() and int(t) in LEVELS:
            got[int(t)] = got.get(int(t), 0) + 1
            if got[int(t)] >= 2:
                return int(t)
    return None


def coord_box(img):
    """Bang "Nhap toa do" dang mo: 2 o nhap xanh tim + nut "Den" xanh ngoc, nen toi. (Nut ve thanh pho mo phia sau van
    khop anh mau -> khong dung de nhan.)"""
    b, g, r = (img[..., k].astype(int) for k in range(3))
    box = all((b[494:510, x0:x1] - r[494:510, x0:x1] > 25).mean() > 0.8 for x0, x1 in ((140, 240), (380, 480)))
    btn = (g[572:582, 200:330] - r[572:582, 200:330] > 50).mean() > 0.8
    return bool(box and btn and img[460:475, 60:480].mean() < 60)


# ---- tri nho ----
def load(ctx):
    m = getattr(ctx, "mem", None)
    return (m.fact(ctx.dev.idx, FACT) or {}) if m else getattr(ctx, "_rebelmap", {})


def save(ctx, data):
    m = getattr(ctx, "mem", None)
    if m:
        m.set_fact(ctx.dev.idx, FACT, data)
    else:
        ctx._rebelmap = data


# ---- thao tac ----
def misread(cam, near):
    """Doc hong roi mat chu so (26/12: "372" ra "32"): nhay / keo toi `near` ma 1 truc dung, truc kia lech xa."""
    dx, dy = abs(cam[0] - near[0]), abs(cam[1] - near[1])
    return min(dx, dy) <= SAME and max(dx, dy) > 20


def camera(img, near=None):
    """O dat giua man dang xem | None. Nen dat sang / do lam doc rong -> chi giu net chu trang roi doc lai.
    near = noi vua di toi: lan doc roi chu so thi bo, moi cach doc deu vay -> None."""
    chars = "0123456789XY:#"
    xy = parse_bar(ocr.text(img, BAR_ROI, chars, scale=3, psm=7))
    if xy and not (near and misread(xy, near)):
        return xy
    x, y, w, h = BAR_ROI
    m = img[y:y + h, x:x + w].min(axis=2)
    for thr in (150, 175, 125):
        ink = 255 - cv2.resize(((m > thr) * 255).astype("uint8"), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        ink = cv2.cvtColor(cv2.copyMakeBorder(ink, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
        xy = parse_bar(ocr.text(ink, (0, 0, ink.shape[1], ink.shape[0]), chars, scale=1, psm=7))
        if xy and not (near and misread(xy, near)):
            return xy
    return None


def parse_server(text):
    """'#48X:319Y:384' -> 48 | None. Ham thuan."""
    m = re.search(r"#\s*(\d{1,4})\s*X", text or "")
    return int(m.group(1)) if m and int(m.group(1)) > 0 else None


def server_no(img):
    """So server cua ban do dang xem (thanh toa do) - chi nhan khi 2 cach doc cung mot so. -> int | None."""
    chars = "0123456789XY:#"
    x, y, w, h = BAR_ROI            # doc ca thanh: cat giua chu so lam Tesseract doc hong ca dong
    m = img[y:y + h, x:x + w].min(axis=2)
    seen = [parse_server(ocr.text(img, BAR_ROI, chars, scale=3, psm=7))]
    for thr in (150, 175, 125, 200):
        ink = 255 - cv2.resize(((m > thr) * 255).astype("uint8"), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        ink = cv2.cvtColor(cv2.copyMakeBorder(ink, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
        n = parse_server(ocr.text(ink, (0, 0, ink.shape[1], ink.shape[0]), chars, scale=1, psm=7))
        if n and n in seen:
            return n
        seen.append(n)
    return None


def look(ctx, img, data, now=None, near=None):
    """Moi con Co giap dang hien tren man -> ghi vao tri nho. -> [(lv, xy, (lx, ly))]."""
    cam = camera(img, near) or near
    if not cam:
        return []
    out = []
    data.setdefault("scan", {}).update(dict.fromkeys(in_view(cam), now or time.time()))
    for lx, ly, *_ in ctx.v.find_all(img, "rebels/label_mech", th=0.75, roi=VIEW):
        lv = label_level(img, lx, ly)
        xy = tile_of(cam, (lx, ly))
        if lv:
            note(data, xy, lv, now or time.time())
            out.append((lv, xy, (int(lx), int(ly))))
    return out


def jump(ctx, xy):
    """Cham thanh toa do -> go X, Y -> "Den". -> khung sau khi toi noi | None."""
    from bot.modules import gather
    ctx.ensure_world()
    ctx.tap(*BAR_TAP, wait=1.2)
    if not coord_box(ctx.shot()):
        time.sleep(0.6)
    if not coord_box(ctx.shot()):
        log.info("Ban do Co giap: khong mo duoc bang Nhap toa do")
        return None
    for v, box in ((xy[0], X_BOX), (xy[1], Y_BOX)):
        ctx.tap(*box, wait=0.8)
        ctx.dev.type_digits(int(v), fast=True)      # camera ben duoi kiem lai
        time.sleep(0.3)
        ok = gather.keyboard_bar(ctx.shot())
        if ok:
            ctx.tap(*ok, wait=0.6)
    ctx.tap(*GO_BTN, wait=1.5)
    mapwait.wait(ctx, timeout=3)
    img = ctx.shot()
    if coord_box(img):
        ctx.tap(489, 352, wait=0.8)                  # X cua bang
        return None
    cam = camera(img, xy)
    if cam and far(cam, xy) > SAME:                   # khong doc duoc -> tin so da go
        log.info("Ban do Co giap: nhay toi %s nhung dang o %s", tuple(xy), cam)
        return None
    return img


def drag_to(ctx, cam, xy):
    """Keo ban do bang tay toi gan xy (1 lan keo toi da ~7 x 8 o). -> khung sau khi keo."""
    dx = max(-390, min(390, -(xy[0] - cam[0]) * PX))
    dy = max(-440, min(440, (xy[1] - cam[1]) * PX))
    x0, y0 = 270 - dx / 2, 430 - dy / 2
    ctx.dev.swipe(int(x0), int(y0), int(x0 + dx), int(y0 + dy), 600)
    ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1
    from bot import map_menu, tapguard
    tapguard.of(ctx).forget(map_menu.SCOPE)          # camera doi cho -> toa do cam cu vo nghia
    time.sleep(0.6)
    return ctx.shot()


def sweep(ctx, levels, budget_s=90):
    """Quet ban do tu trung tam ra tim Co giap cap trong `levels`. Nho cac o da quet de lan sau quet tiep. -> (lv, xy) |
    None (het gio / het o)."""
    data, t_end, n = load(ctx), time.time() + budget_s, 0
    misses = 0
    img = ctx.shot()
    cam = camera(img)
    found = None
    while time.time() < t_end and not found:
        name = next_cell(data, levels, cam, time.time())
        if not name:
            log.info("Ban do Co giap: moi o da quet trong %d gio qua", RESCAN_S // 3600)
            break
        goal = cell_mid(name)
        if cam is None or far(cam, goal) > 24:
            img = jump(ctx, goal)
            if img is None:
                data.setdefault("scan", {})[name] = time.time()
                misses += 1
                if misses >= 2:
                    break
                continue
            cam = goal
        else:
            for _ in range(5):
                if far(cam, goal) <= SAME:
                    break
                img = drag_to(ctx, cam, goal)
                if not ctx.find("common/btn_to_city", fresh=False):
                    ctx.ensure_world()
                    img = ctx.shot()
                new = camera(img, goal) or camera(ctx.shot(), goal)      # thanh toa do bi vat / thong bao che -> doc lai 1 lan
                log.debug("Ban do Co giap: keo %s -> %s (dich %s)", cam, new, goal)
                if new is None or far(new, cam) > 20:        # doc hong -> coi nhu da toi noi, khung sau doc lai
                    new = goal
                cam = new
                hits = [h for h in look(ctx, img, data, near=cam) if h[0] in levels and not busy(data, h[1], time.time())]
                if hits:
                    break
        now = time.time()
        data.setdefault("scan", {})[name] = now
        cam = camera(img, cam) or cam
        hits = [h for h in look(ctx, img, data, now, near=cam) if h[0] in levels and not busy(data, h[1], now)]
        n += 1
        if hits:
            best = max(hits)
            found = (best[0], best[1])
    data["scan"] = {k: t for k, t in data.get("scan", {}).items() if time.time() - t < RESCAN_S}
    save(ctx, data)
    log.info("Ban do Co giap: quet %d o -> %s (dang nho %d con)", n,
             f"Lv.{found[0]} tai X:{found[1][0]} Y:{found[1][1]} (o {cell_of(found[1])})" if found else
             f"chua thay cap {sorted(levels)}", len(data.get("spots", [])))
    return found
