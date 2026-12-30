"""So toa do mo (chu du an 31/12: "nguoi choi khac cung dong loat gui quan, luu san toa do mo la 1 loi the: tim kiem moi cap chi ra
dung 1 vi tri, con luu thi nhay nhanh ra toa do do").

Tren ban do moi mo co hinh thoi den ghi CAP ngay duoi chan; mo dang co nguoi thi co khung anh dai dien, mui nhon xanh chi xuong.
-> 1 khung hinh thay duoc nhieu mo. Mo nam yen nhieu gio (do 29-31/12: cung toa do, cung loai, cung cap toi 9 gio).
So dung chung cho moi tai khoan cung server: data/mines/<server>.json. Ghi khi: bot nhin ban do luc thu thap, va luot quet
rieng truoc / trong ngay dua. Dung khi dua thu thap: nhay thang toi mo da nho, con trong thi gui; khong con -> xoa, mo ke."""
import functools
import json
import logging
import math
import os
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from bot import rebelmap

log = logging.getLogger("aow")

DIR = Path("data/mines")
TPL = Path(__file__).resolve().parent.parent / "templates/mines"
CENTER = (273, 469)            # hinh thoi cua mo dung giua man (camera = toa do mo)
TILE, TILT = (56.0, 48.0), 0.0007     # px / o dat o giua man, do nghieng ban do
BAND = 60
HUD = 95                       # day thanh tren (avatar, khien)
TRAVEL_P, TRAVEL_C = 0.86, 12.0     # di mat = C x (khoang cach o dat)^0,86: 80 lan gui that 11 tai khoan, lech TB 1,4 %
VIEW = (60, 90, 420, 580)      # vung tam hinh thoi: x, y, w, h (tru cot nut, thanh toa do)
BLIND = ((0, 130, 215, 200), (0, 330, 80, 200), (425, 90, 115, 260), (0, 600, 110, 200))      # bang Hanh quan, chat, su kien
FRAME_TH, LV_TH, LV_GAP, ICON_TH = 0.72, 0.72, 0.05, 0.50
FULL_TH = 0.72
SEEN_S = 12 * 3600             # khong thay lai qua N giay -> quen
BUSY_S = 2 * 3600              # thay co nguoi dang dao -> N giay sau moi thu lai
RESCAN_S = 3600                # o vuong vua quet
_lock = threading.Lock()


# ---------- nhin (ham thuan) ----------
@functools.lru_cache(maxsize=1)
def _tpls():
    lv, icon = {}, {}
    for f in sorted(TPL.glob("*.png")):
        im = None if f.stem.endswith(".tpl") else cv2.imread(str(f))
        if im is None:
            continue
        if f.stem.startswith("lv"):
            lv[int(f.stem[2:])] = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        else:
            icon[f.stem] = im
    return lv, icon


def scale(y):
    """Ban do co PHOI CANH: vat cang xa (y nho) cang nho. Do 31/12 tren 138 hinh thoi: 0,82 o y 210 - 1,0 o 469 - 1,11 o 630."""
    return 1 + (y - CENTER[1]) * TILT


def _patch(img, x, y):
    """Vung quanh hinh thoi, dua ve dung co mau (x tu -36 toi +36, y tu -70 toi +20) | None."""
    k = scale(y)
    x0, x1, y0, y1 = round(x - 36 * k), round(x + 36 * k), round(y - 70 * k), round(y + 20 * k)
    if x0 < 0 or y0 < 0 or x1 > img.shape[1] or y1 > img.shape[0]:
        return None
    return cv2.resize(img[y0:y1, x0:x1], (72, 90), interpolation=cv2.INTER_CUBIC)


def _type(p):
    """Loai mo tu hinh ngay tren hinh thoi: hinh da / lua / gieng dau (khop xam) + mau (da trang = kim loai, cam = hop kim)."""
    g = cv2.cvtColor(p[22:66], cv2.COLOR_BGR2GRAY)
    sc = {k: float(cv2.matchTemplate(g, cv2.cvtColor(t, cv2.COLOR_BGR2GRAY), cv2.TM_CCOEFF_NORMED).max())
          for k, t in _tpls()[1].items()}
    if not sc or max(sc.values()) < ICON_TH:
        return None
    best = max(sc, key=sc.get)
    if best == "oil":
        return "oil"
    core = p[32:56, 14:54].reshape(-1, 3).astype(int)
    core = core[core.max(axis=1) >= np.percentile(core.max(axis=1), 60)]
    gold = float(np.median(core[:, 2] - core[:, 0])) > 60          # do - lam: vang / cam, ke ca ban dem
    if best == "food":
        return "food" if gold else None
    return "alloy" if gold else "metal"


def _level(p):
    """So trong hinh thoi -> cap | None. So net chu o giua, khong so vien (vien moi cap giong het nhau)."""
    a = cv2.cvtColor(p[59:82, 26:47], cv2.COLOR_BGR2GRAY)
    sc = sorted(((float(cv2.matchTemplate(a, t[8:23, 9:22], cv2.TM_CCOEFF_NORMED).max()), n) for n, t in _tpls()[0].items()),
                reverse=True)
    return sc[0][1] if sc and sc[0][0] >= LV_TH and (len(sc) < 2 or sc[0][0] - sc[1][0] >= LV_GAP) else None


def _taken(p):
    """Mui nhon xanh cua khung anh dai dien ngay tren mo = dang co nguoi dao."""
    q = p[3:14, 24:40].reshape(-1, 3).astype(int)
    return bool(((q[:, 0] > 170) & (q[:, 0] - q[:, 2] > 60) & (q[:, 1] - q[:, 2] > 20)).mean() > 0.35)


@functools.lru_cache(maxsize=1)
def _frame():
    """Khung hinh thoi chung cua moi cap + mat na (bo nen ben ngoai va chu so ben trong)."""
    yy, xx = np.mgrid[0:31, 0:31]
    d = abs(xx - 15) + abs(yy - 14.5)
    mask = (d <= 13) & ~((abs(xx - 15) <= 5) & (abs(yy - 14.5) <= 7))
    return np.median(np.stack(list(_tpls()[0].values())), axis=0).astype(np.float32), mask.astype(np.float32)


def blind(x, y, pad=0):
    return any(bx - pad <= x < bx + bw + pad and by - pad <= y < by + bh + pad for bx, by, bw, bh in BLIND)


def hidden(x, y, pad=0):
    """Khong nhin duoc mo HOAC cho khung nguoi dang dao (cao hon mo ~60 px) vi bang / nut che -> dung ghi la mo trong
    (chay that #1 31/12: 4/5 mo sat mep tren, duoi bang Hanh quan ghi "trong" ma da co nguoi)."""
    return blind(x, y, pad) or blind(x, y - 60, pad) or y - 70 * scale(y) < HUD + pad


def spots(img):
    """Moi mo dang thay -> [(loai, cap, (x, y) hinh thoi, dang co nguoi)]."""
    if not _tpls()[0]:
        return []
    vx, vy, vw, vh = VIEW
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    frame, mask = _frame()
    hits = []
    for top in range(vy, vy + vh, BAND):                   # tung dai ngang, phong ve cung ti le voi anh mau
        k = scale(top + BAND / 2)
        x0, y0 = round(vx - 16 * k), round(top - 17 * k)
        z = cv2.resize(gray[y0:round(top + BAND + 17 * k), x0:round(vx + vw + 16 * k)], None, fx=1 / k, fy=1 / k,
                       interpolation=cv2.INTER_CUBIC)
        r = cv2.matchTemplate(z.astype(np.float32), frame, cv2.TM_CCOEFF_NORMED, mask=mask)
        r[~np.isfinite(r)] = -1
        hits += [(float(r[a, b]), round((b + 15) * k + x0), round((a + 15) * k + y0)) for a, b in np.argwhere(r >= FRAME_TH)]
    out, used = [], []
    for _, x, y in sorted(hits, reverse=True):
        if hidden(x, y) or any(abs(x - a) < 14 and abs(y - b) < 14 for a, b in used):
            continue
        used.append((x, y))
        p = _patch(img, x, y)
        n = _level(p) if p is not None else None
        ty = _type(p) if n else None
        if ty:
            out.append((ty, n, (x, y), _taken(p)))
    return out


def tile(cam, at):
    """Diem tren man -> o dat, cam = o dung giua man. Phoi canh nhu scale(): 1 o o giua man = 56 x 48 px (sai so do < 0,1 o)."""
    k = scale(at[1])
    return round(cam[0] + (at[0] - CENTER[0]) / (TILE[0] * k)), round(cam[1] + (1 / k - 1) / (TILT * TILE[1]))


def screen(cam, xy):
    k = 1 / (1 + (xy[1] - cam[1]) * TILT * TILE[1])
    return round(CENTER[0] + (xy[0] - cam[0]) * TILE[0] * k), round(CENTER[1] + (k - 1) / TILT)


def full(img, amount):
    """Bang mo dang mo: con so tru luong con du `amount`? (mo dao do xong som hon du tinh = mat diem). OCR doc rong 114/122
    anh that -> so hinh 3 chu so cuoi: moi mo day deu het bang 000 (82500: 500)."""
    t = cv2.imread(str(TPL / "zeros.tpl.png"), cv2.IMREAD_GRAYSCALE)
    x = {7: 305, 6: 302, 5: 299}.get(len(str(int(amount))))
    if t is None or x is None:
        return False
    a = cv2.cvtColor(img[522:541, x - 19:x + 1], cv2.COLOR_BGR2GRAY)
    return bool(cv2.matchTemplate(a, t, cv2.TM_CCOEFF_NORMED).max() >= FULL_TH)


# ---------- so (dict thuan: "x,y" -> {t, lv, seen, busy, miss}) ----------
def merge(book, cam, seen, now):
    """Ghi cac mo thay trong 1 khung; mo da nho dang nam trong vung nhin ma 2 lan khong thay -> xoa."""
    mines = book.setdefault("mines", {})
    here = set()
    for ty, lv, at, busy in seen:
        x, y = tile(cam, at)
        key = next((k for k in (f"{x + dx},{y + dy}" for dx in (0, -1, 1) for dy in (0, -1, 1))
                    if k in mines and mines[k]["t"] == ty and mines[k]["lv"] == lv), f"{x},{y}")
        old = mines.get(key) or {}
        mines[key] = {"t": ty, "lv": lv, "seen": now, "busy": now if busy else old.get("busy"), "miss": 0}
        here.add(key)
    vx, vy, vw, vh = VIEW
    for k in [k for k in mines if k not in here]:
        x, y = screen(cam, [int(v) for v in k.split(",")])
        if vx + 20 <= x < vx + vw - 20 and vy + 20 <= y < vy + vh - 20 and not hidden(x, y, 20):
            mines[k]["miss"] = mines[k].get("miss", 0) + 1
        if mines[k].get("miss", 0) >= 2 or now - mines[k]["seen"] > SEEN_S:
            del mines[k]
    return book


def away(a, b):
    """Khoang cach thang giua 2 o dat (ban do 2 chieu)."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def pace(sent, base):
    """C cua tai khoan (buff toc do di) tu cac lan gui co toa do + thoi gian di."""
    v = [d["travel"] / away(d["xy"], base) ** TRAVEL_P for d in sent
         if d.get("xy") and d.get("travel") and not d.get("travel_est") and 2 < away(d["xy"], base) < rebelmap.SIZE]
    return float(np.median(v[-8:])) if len(v) >= 2 else TRAVEL_C


def pick(book, rtype, lv, now, base=None):
    """Mo trong da nho cua (loai, cap): gan can cu truoc (di nhanh), cung khoang cach thi moi thay truoc."""
    ok = [(tuple(int(v) for v in k.split(",")), m) for k, m in book.get("mines", {}).items()
          if m["t"] == rtype and m["lv"] == lv and now - m["seen"] <= SEEN_S and now - (m.get("busy") or 0) >= BUSY_S]
    return [xy for xy, m in sorted(ok, key=lambda q: (away(q[0], base) // 3 if base else 0, -q[1]["seen"]))]


# Mo chia vanh VUONG quanh tam ban do (do 193 toa do that 29-31/12): cap -> (tu, toi) o
ZONE = {8: (0, 56), 7: (48, 112), 6: (84, 140), 5: (140, 168), 4: (196, 230), 3: (224, 252), 2: (252, 270)}


def next_cell(book, levels, cam, base, now):
    """O vuong ke tiep nen quet cho cac cap: trong vanh cua cap, chua quet RESCAN_S; gan can cu truoc, roi gan camera."""
    scan, size = book.get("scan", {}), rebelmap.CELL
    best = None
    for a in range(rebelmap.SIZE // size):
        for b in range(rebelmap.SIZE // size):
            name = f"{a}-{b}"
            mid = rebelmap.cell_mid(name)
            r = rebelmap.far(mid, rebelmap.CENTER)
            if not any(lo <= r <= hi for lo, hi in (ZONE[lv] for lv in levels if lv in ZONE)) or now - scan.get(name, 0) < RESCAN_S:
                continue
            lo, hi = ZONE.get(levels[0], (0, 0))             # vanh cua cap cao nhat truoc
            k = ((away(mid, base) // 24 if base else 0) + (not lo <= r <= hi), rebelmap.far(mid, cam) if cam else 0, a, b)
            if best is None or k < best[0]:
                best = (k, name)
    return best[1] if best else None


# ---------- luu tru ----------
def server(ctx):
    m = getattr(ctx, "mem", None)
    return (m.fact(ctx.dev.idx, "profile") or {}).get("server") if m else None


def base_of(ctx):
    m = ctx.mem
    b = m.fact(ctx.dev.idx, "race_base")
    return tuple(b[1:]) if b else tuple(m.fact(ctx.dev.idx, "base_xy") or ()) or None


def load(no):
    try:
        return json.loads((DIR / f"{no}.json").read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}


def change(no, fn):
    """Doc - sua - ghi so cua server (nhieu may cung ghi -> khoa)."""
    with _lock:
        book = load(no)
        fn(book)
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = DIR / f"{no}.tmp"
        tmp.write_text(json.dumps(book), encoding="utf8")
        os.replace(tmp, DIR / f"{no}.json")
    return book


def see(ctx, img, cam=None):
    """Ghi moi mo dang thay tren ban do. -> so mo | None (khong biet dang o dau)."""
    no = server(ctx)
    cam = cam or (rebelmap.camera(img) if no else None)
    if not no or not cam:
        return None
    found, now = spots(img), time.time()
    change(no, lambda b: merge(b, cam, found, now))
    return len(found)


def options(ctx, rtype, lv):
    """Toa do nen nhay toi cho (loai, cap) - tru o da co quan doan cua chinh minh."""
    from bot.modules import gather
    no = server(ctx)
    if not no:
        return []
    now = time.time()
    return [xy for xy in pick(load(no), rtype, lv, now, base_of(ctx)) if not gather.own_tile(ctx, xy, now)]


def travel(ctx, rtype, lv):
    """Giay di toi mo trong gan nhat dang nho cua (loai, cap) | None."""
    from bot.modules import gather
    base, near = base_of(ctx), options(ctx, rtype, lv)
    return pace(gather._dispatches(ctx), base) * away(near[0], base) ** TRAVEL_P if base and near else None


def mark(ctx, xy, taken_=True):
    """Mo o xy vua co nguoi (ke ca quan minh) -> nghi BUSY_S; taken_ False = mo khong con -> xoa."""
    no, key = server(ctx), f"{xy[0]},{xy[1]}"
    if not no:
        return

    def fn(b):
        m = b.get("mines", {})
        if key in m:
            if taken_:
                m[key]["busy"] = time.time()
            else:
                del m[key]
    change(no, fn)


# ---------- thao tac ----------
def goto(ctx, xy, rtype, lv):
    """Nhay thang toi mo da nho. -> khung hinh khi mo con do va chua ai chiem | None (da ghi lai vao so)."""
    img = rebelmap.jump(ctx, xy)
    if img is None:
        return None
    here = [s for s in spots(img) if abs(s[2][0] - CENTER[0]) <= 12 and abs(s[2][1] - CENTER[1]) <= 12]
    see(ctx, img, tuple(xy))
    if not here or here[0][:2] != (rtype, lv):
        mark(ctx, xy, taken_=False)
        log.info("  so mo: X:%d Y:%d khong con %s cap %d", *xy, rtype, lv)
        return None
    if here[0][3]:
        log.info("  so mo: %s cap %d tai X:%d Y:%d da co nguoi", rtype, lv, *xy)
        return None
    return img


def stock(ctx, levels, until, enough):
    """Quet vanh cua cac cap toi khi so co `enough` mo trong / het gio. -> so mo trong dang nho."""
    no, base = server(ctx), base_of(ctx)
    if not no:
        return 0

    def count(b):
        now = time.time()
        return sum(len(pick(b, t, lv, now)) for t in ("metal", "food", "alloy", "oil") for lv in levels)
    book, n, cam, fails = load(no), 0, None, 0
    if count(book) >= enough:
        return count(book)
    ctx.ensure_world()
    while time.time() < until and count(book) < enough and fails < 3:
        name = next_cell(book, levels, cam, base, time.time())
        if not name:
            break
        goal = rebelmap.cell_mid(name)
        if cam is None or rebelmap.far(cam, goal) > 24:
            img, cam = rebelmap.jump(ctx, goal), goal
        else:
            img = None
            for _ in range(4):
                if rebelmap.far(cam, goal) <= rebelmap.SAME:
                    break
                img = rebelmap.drag_to(ctx, cam, goal)
                if not ctx.find("common/btn_to_city", fresh=False):
                    ctx.ensure_world()
                    img = None
                    break
                cam = rebelmap.camera(img, goal)
                if cam is None:
                    img = None
                    break
            img = img if img is not None else (ctx.shot() if cam else None)
        ctx.wd_reset(getattr(ctx, "step_limit", None))
        now = time.time()
        if img is None:
            fails, cam = fails + 1, None
            book = change(no, lambda b, k=name, t=now: b.setdefault("scan", {}).update({k: t}))
            continue
        fails, n = 0, n + 1
        cam = rebelmap.camera(img, cam) or cam
        found = spots(img)

        def fn(b, k=name, t=now, c=cam, f=found):
            merge(b, c, f, t)
            b["scan"] = {q: v for q, v in {**b.get("scan", {}), k: t}.items() if t - v < RESCAN_S}
        book = change(no, fn)
    log.info("So mo server %s: quet %d o, dang nho %d mo trong cap %s", no, n, count(book), "/".join(map(str, levels)))
    return count(book)
