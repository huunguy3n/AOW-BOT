"""Theo doi MOC LAM MOI cua Tinh bao (chu du an 10/12): so anh ghim Tinh bao CUOI luot ghe truoc voi DAU luot ghe sau.

Moi lan ghe: dau luot (truoc buoc dau) va cuoi luot (truoc observe) mo bang Tinh bao, nhan dien ghim (bieu tuong + mau +
o luoi 24 px), ghi bang `intel_snap`. Cap (cuoi luot truoc -> dau luot sau) cua cung tai khoan cho 1 khoang [t0, t1]:
  - co ghim MOI (khong xam) -> khoang nay CHUA moc lam moi (changed = 1)
  - khong co ghim moi          -> khoang nay KHONG chua moc lam moi (changed = 0)
`analyze` tim tap 1-3 gio-trong-ngay (UTC) thoa moi khoang: moi khoang changed chua >= 1 moc, khoang khong doi khong chua moc.
Ham thuan (test offline: tests/legacy/test_intel_watch.py). Cong cu: tools/intel_reset.py.
"""
import json
import logging
import os
import time

log = logging.getLogger("aow.intel_watch")

CELL = 24                 # o luoi ghim (px): dich nho giua 2 lan chup khong tao ghim 'moi'
DAY = 86400
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT_DIR = os.path.join(BASE, "data", "intel_snap")
DEFAULTS = {"enabled": True, "min_hq": 6, "max_days": 7, "keep_shots": 300, "max_pair_h": 12}


def wcfg(cfg):
    return {**DEFAULTS, **((cfg or {}).get("intel_watch") or {})}


# ---------------------------------------------------------------- chu ky anh chup
def signature(pins):
    """[Pin] (bot.intel_pins) -> danh sach 'lop@cx,cy' da sap xep (lop = bieu_tuong-mau, grey = da xong)."""
    return sorted({f"{p.cls}@{p.x // CELL},{p.y // CELL}" for p in pins})


def _live(sig):
    return {k for k in sig if "-grey@" not in k}


def compare(prev, cur):
    """-> (changed, added, removed). changed = co ghim moi chua xam khong co o anh truoc."""
    added = sorted(_live(cur) - set(prev))
    removed = sorted(set(prev) - set(cur))
    return bool(added), added, removed


# ---------------------------------------------------------------- phan tich moc gio
def cells_in(t0, t1, cell_min):
    """Cac o gio-trong-ngay (UTC) ma khoang [t0, t1] di qua. Khoang >= 1 ngay -> moi o."""
    n = DAY // (cell_min * 60)
    if t1 - t0 >= DAY:
        return set(range(n))
    out, t = set(), t0
    step = cell_min * 60
    while t <= t1:
        out.add(int((t % DAY) // step))
        t += step
    out.add(int((t1 % DAY) // step))
    return out


def analyze(events, cell_min=5, kmax=3, max_solutions=5):
    """events: [(t0, t1, changed)]. -> dict(k, solutions=[[(cell_dau, cell_cuoi)...]], excluded, conflicts, used).
    Khoang >= 1 ngay bo qua (khong co thong tin)."""
    n = DAY // (cell_min * 60)
    ev = [(a, b, bool(c)) for a, b, c in events if 0 < b - a < DAY]
    excluded = set()
    for a, b, c in ev:
        if not c:
            excluded |= cells_in(a, b, cell_min)
    allowed = set(range(n)) - excluded
    changed = []
    conflicts = 0
    for a, b, c in ev:
        if c:
            s = cells_in(a, b, cell_min) & allowed
            if not s:
                conflicts += 1
            else:
                changed.append(s)
    out = {"k": None, "solutions": [], "excluded": len(excluded) * cell_min, "conflicts": conflicts,
           "used": len(changed), "cell_min": cell_min, "events": len(ev)}
    if not changed:
        return out
    full = (1 << len(changed)) - 1
    masks = {}
    for c in sorted(allowed):
        m = 0
        for i, s in enumerate(changed):
            if c in s:
                m |= 1 << i
        masks[c] = m
    # gop o lien tiep co cung mask -> 1 lop (dai dien = [dau, cuoi])
    runs = []
    for c in sorted(masks):
        if masks[c] == 0:
            continue
        if runs and runs[-1][1] == c - 1 and runs[-1][2] == masks[c]:
            runs[-1][1] = c
        else:
            runs.append([c, c, masks[c]])
    for k in range(1, kmax + 1):
        sols = _hit(runs, full, k, max_solutions)
        if sols:
            out["k"] = k
            out["solutions"] = [[(r[0], r[1]) for r in s] for s in sols]
            return out
    return out


def _hit(runs, full, k, limit):
    """Tap k lop (run) phu het `full` (bitmask). Duyet co cat nhanh."""
    sols = []

    def go(start, left, mask, chosen):
        if len(sols) >= limit:
            return
        if mask == full:
            sols.append(list(chosen))
            return
        if left == 0:
            return
        for i in range(start, len(runs)):
            go(i + 1, left - 1, mask | runs[i][2], chosen + [runs[i]])

    go(0, k, 0, [])
    return sols


def fmt_cell(c, cell_min, tz_h=0):
    m = (c * cell_min + tz_h * 60) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


# ---------------------------------------------------------------- ghi / doc tri nho
def pair_event(mem, idx, now, phase, sig):
    """Goi sau khi ghi anh `phase`='start': neu anh gan nhat cua tai khoan la 'end' -> ghi 1 khoang (end -> start).
    -> (changed, added, removed, t0) | None."""
    r = mem.query("SELECT at, phase, sig FROM intel_snap WHERE inst=? AND at<? ORDER BY at DESC LIMIT 1", (idx, now))
    if phase != "start" or not r or r[0][1] != "end" or not r[0][2]:
        return None
    t0, _, prev = r[0]
    changed, added, removed = compare(json.loads(prev), sig)
    mem._exec("INSERT INTO intel_change(inst, t0, t1, changed, added, removed) VALUES (?,?,?,?,?,?)",
              (idx, t0, now, int(changed), json.dumps(added), json.dumps(removed)))
    return changed, added, removed, t0


# ---------------------------------------------------------------- chup (can ctx)
def eligible(ctx, cfg):
    c = wcfg(cfg)
    if not c["enabled"] or getattr(ctx, "mem", None) is None:
        return False
    try:
        hq = int(ctx.mem.fact(ctx.dev.idx, "hq_level"))
    except (TypeError, ValueError):
        return False
    if hq < c["min_hq"]:
        return False
    if war_now(ctx.mem, ctx.dev.idx, cfg):
        return False        # ngay chien tranh: khien la uu tien so 1, khong them thao tac truoc buoc dau
    first = ctx.mem.query("SELECT MIN(at) FROM intel_snap")
    t0 = first[0][0] if first and first[0][0] else None
    return not (t0 and c["max_days"] and time.time() - t0 > c["max_days"] * DAY)


def war_now(mem, idx, cfg):
    """Dang trong cua so ngay chien tranh? (cung cach stepgate.precheck). Loi -> False."""
    try:
        from aowbot.domain import warday as W
        c = W.wcfg((cfg or {}).get("warday"))

        def num(k):
            try:
                return float(mem.fact(idx, k))
            except (TypeError, ValueError):
                return None
        return c["enabled"] and W.window_now(c, num("war_notice_seen"), time.time(), num("war_banner_seen")) is not None
    except Exception:           # noqa: BLE001
        return False


# ---------------------------------------------------------------- dong ho "Lam moi lan sau" (chu du an 13/12)
# Bang Tinh bao hien thang "Lam moi lan sau:hh:mm:ss" (dem nguoc toi moc lam moi) -> moc = bay gio + so giay do; khong can
# so anh ghim. Mau moi lan mo bang ghi vao data/intel_refresh.json, `refresh_slots` gom thanh cac moc gio-trong-ngay (UTC).
REFRESH_ROI = (320, 76, 120, 28)      # chi phan so hh:mm:ss ben phai chu "Lam moi lan sau:"
REFRESH_FILE = os.path.join(BASE, "data", "intel_refresh.json")


def read_refresh(img):
    """Giay con lai toi lan lam moi Tinh bao ke tiep, doc tren bang Tinh bao (None neu khong doc chac)."""
    try:
        from bot import ocr
        return ocr.vote_clock(lambda c: ocr.white_clock(img, REFRESH_ROI[0], REFRESH_ROI[1], REFRESH_ROI[2], REFRESH_ROI[3],
                                                         c[0], c[3]))
    except Exception as e:      # noqa: BLE001
        log.debug("read_refresh: %s", e)
        return None


def refresh_slots(nexts, tol_s=180):
    """Danh sach moc lam moi (epoch) -> cac gio-trong-ngay UTC (giay), gom cac moc cach nhau <= tol_s (ham thuan).
    Moc dem nguoc co the lech vai giay -> gom theo cum; tra [(giay_trong_ngay, so_mau)] sap xep tang dan."""
    xs = sorted(int(t) % DAY for t in nexts)
    out = []
    for x in xs:
        if out and x - out[-1][0][-1] <= tol_s:
            out[-1][0].append(x)
        else:
            out.append(([x], 0))
    return [(sum(g) // len(g), len(g)) for g, _ in out]


def note_refresh(secs, now, path=REFRESH_FILE, keep=300):
    """Ghi 1 mau moc lam moi; tra danh sach moc hien biet [(giay_trong_ngay, so_mau)]."""
    try:
        data = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    except Exception:           # noqa: BLE001
        data = {}
    nxt = int(now + secs)
    samples = [t for t in data.get("next", []) if abs(t - nxt) > 120][-(keep - 1):] + [nxt]
    data["next"] = samples
    data["slots"] = refresh_slots(samples)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception as e:      # noqa: BLE001
        log.debug("note_refresh: %s", e)
    return data["slots"]


def snapshot(ctx, phase):
    """Mo bang Tinh bao, nhan dien ghim, ghi `intel_snap`, (dau luot) so voi anh cuoi luot truoc. -> dict | None.
    Khong tac dong gi them (khong nhan qua, khong chon ghim); xong thi ve thanh pho."""
    import cv2

    from bot import intel_pins
    from bot.modules import notify
    cfg = ctx.cfg
    if not eligible(ctx, cfg):
        return None
    idx = ctx.dev.idx
    try:
        ctx.ensure_city()
        if not notify.open_intel(ctx):
            log.info("Theo doi tinh bao (%s): khong thay icon Tinh bao - bo qua", phase)
            return None
        img = ctx.shot()
        if not ctx.find("intel/title"):
            log.info("Theo doi tinh bao (%s): khong thay bang Tinh bao - bo qua", phase)
            return None
        pins = intel_pins.find_pins(img, ctx.v)
        sig = signature(pins)
        now = time.time()
        secs = read_refresh(img)
        if secs is not None:
            slots = note_refresh(secs, now)
            ctx.mem.set_fact(idx, "intel_next_refresh", int(now + secs))
            log.info("Tinh bao: lam moi lan sau luc %s UTC (con %d:%02d:%02d). Cac moc da biet (UTC): %s",
                     time.strftime("%H:%M:%S", time.gmtime(now + secs)), secs // 3600, secs % 3600 // 60, secs % 60,
                     ", ".join(f"{t // 3600:02d}:{t % 3600 // 60:02d} x{n}" for t, n in slots))
        path = _save(img, idx, now, phase, wcfg(cfg)["keep_shots"], cv2)
        ctx.mem._exec("INSERT INTO intel_snap(inst, at, phase, sig, n, shot) VALUES (?,?,?,?,?,?)",
                      (idx, now, phase, json.dumps(sig), len(sig), path))
        res = {"n": len(sig)}
        ev = pair_event(ctx.mem, idx, now, phase, sig)
        if ev:
            changed, added, removed, t0 = ev
            res["changed"] = changed
            log.info("Theo doi tinh bao: tu %s toi nay (%.1f h) %s (them %d, mat %d, nay %d ghim)",
                     time.strftime("%H:%M", time.localtime(t0)), (now - t0) / 3600,
                     "CO ghim moi" if changed else "khong doi", len(added), len(removed), len(sig))
        else:
            log.info("Theo doi tinh bao (%s): %d ghim", phase, len(sig))
        return res
    except Exception as e:      # noqa: BLE001 - theo doi chi la quan sat, khong duoc lam hong luot ghe
        log.warning("Theo doi tinh bao (%s): loi %s", phase, e)
        return None
    finally:
        try:
            ctx.ensure_city()
        except Exception:       # noqa: BLE001
            pass


def _save(img, idx, now, phase, keep, cv2):
    try:
        os.makedirs(SHOT_DIR, exist_ok=True)
        p = os.path.join(SHOT_DIR, f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}-i{idx}-{phase}.jpg")
        cv2.imwrite(p, img, [cv2.IMWRITE_JPEG_QUALITY, 70])
        files = sorted(os.listdir(SHOT_DIR))
        for f in files[:max(0, len(files) - int(keep))]:
            os.remove(os.path.join(SHOT_DIR, f))
        return os.path.relpath(p, BASE)
    except Exception:           # noqa: BLE001
        return None


# ---------------------------------------------------------------- 16/12: gio lam moi doc thang tren bang
def note_next(ctx, img, now=None):
    """Chu du an 16/12: bang Tinh bao luon hien "Lam moi lan sau: hh:mm:ss" -> doc, ghi fact intel_next_refresh
    (khong can du doan moc). -> epoch | None."""
    m = getattr(ctx, "mem", None)
    secs = read_refresh(img)
    if secs is None or not m:
        return None
    t = int((now or time.time()) + secs)
    m.set_fact(ctx.dev.idx, "intel_next_refresh", t)
    return t


# 27/12 (chu du an: "con ca dong dang cho", #1): game SINH THEM GHIM giua 2 lan "Lam moi lan sau" (07/15/23h VN). Do tren
# intel_change 10-16/12, moi tai khoan: khoang chua 19h co ghim vang/tim moi 28/30, chua 03h 23/24; 11h chi 2/29.
SPAWN_UTC = (12, 20)            # 19h, 03h VN
SPAWN_SLACK_S = 300             # ghim co khi hien tre vai phut


def next_spawn(now, hours=SPAWN_UTC):
    """(ham thuan) Moc sinh ghim giua dot ke tiep (epoch, > now) | None."""
    day = now // DAY * DAY
    ts = [day + d * DAY + float(h) * 3600 + SPAWN_SLACK_S for d in (0, 1) for h in hours]
    return int(min((t for t in ts if t > now), default=0)) or None


def recheck_due(mem, idx, now, every_s):
    """Lan nhin bang gan nhat da qua every_s giay (hoac chua ghi) -> luot ghe nay nhin lai du dang cho moc."""
    at = mem.fact(idx, "intel_checked_at") if mem else None
    return now - float(at or 0) >= every_s


def empty_until(mem, idx, now, recheck_s=None):
    """(ham tren tri nho) Bang da lam het ghim -> moc co ghim moi ke tiep (> now) | None. `recheck_s`: khoa chi co tac dung
    chung nay giay ke tu lan nhin bang gan nhat (27/12)."""
    t = mem.fact(idx, "intel_empty_until") if mem else None
    if not t or float(t) <= now or (recheck_s and recheck_due(mem, idx, now, recheck_s)):
        return None
    return t


def _lock(ctx, t, now, pending=False):
    ctx.mem.set_fact(ctx.dev.idx, "intel_checked_at", 0 if pending else int(now))
    ctx.mem.set_fact(ctx.dev.idx, "intel_empty_until", t)
    return t


def mark_left(ctx, nc=None, now=None):
    """24/12: con ghim vang / tim chua lam duoc -> chi nghi intel_left_retry_min phut (khong khoa toi gio lam moi), toi da
    intel_left_tries lan / dot lam moi. -> epoch thu lai | None (het lan thu / chua biet gio lam moi -> mark_empty lo)."""
    m, nc, now = getattr(ctx, "mem", None), nc or {}, now or time.time()
    nxt = m.fact(ctx.dev.idx, "intel_next_refresh") if m else None
    if not nxt or float(nxt) <= now:
        return None
    rec = m.fact(ctx.dev.idx, "intel_left") or {}
    # cung dot = gio lam moi lech < 10 phut (moi lan doc dong ho lech vai giay)
    n = int(rec.get("n", 0)) if abs(float(rec.get("refresh", 0)) - float(nxt)) < 600 else 0
    if n >= int(nc.get("intel_left_tries", 2)):
        return None
    t = int(min(now + float(nc.get("intel_left_retry_min", 20)) * 60, float(nxt) + 30))
    m.set_fact(ctx.dev.idx, "intel_left", {"refresh": int(nxt), "n": n + 1})
    return _lock(ctx, t, now)


def mark_empty(ctx, now=None, pending=False):
    """Lam het ghim lam duoc -> cho toi gio lam moi (doc tren bang) hoac moc sinh ghim giua dot, cai nao toi truoc.
    `pending` (chu du an 27/12: nhan qua xong 1 nhiem vu co the MOC THEM ghim): con nhiem vu dang do / chua nhan qua ->
    van hen moc, nhung moi luot ghe deu mo bang nhin lai."""
    m, now = getattr(ctx, "mem", None), now or time.time()
    nxt = m.fact(ctx.dev.idx, "intel_next_refresh") if m else None
    if not nxt or float(nxt) <= now:
        return None
    hours = ((getattr(ctx, "cfg", None) or {}).get("notify") or {}).get("intel_spawn_utc", SPAWN_UTC)
    t = int(nxt) + 30
    return _lock(ctx, min(t, next_spawn(now, hours) or t), now, pending)
