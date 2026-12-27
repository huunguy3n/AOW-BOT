"""25/12 (chu du an): nho TO HOP 3 TUONG da thua Phan quan Co giap -> gap lai dung 3 tuong do thi khong danh. "Doi hinh de
xuat" chi chon tuong luc chien cao nhat, khong biet bo S nen van thua.

Nguon thang / thua: Thu -> tab "Bao cao": "Chien thang quai / Quan doi ta tan cong Phan quan Co giap Cap doN / gio UTC". Ghep
voi lan xuat chinh theo cap + gio (do that #5 24/12: 3 phut 8-10 giay sau Xuat chinh)."""
import datetime as dt
import logging
import re
import time
from pathlib import Path

import cv2

from bot import heroes, ocr

log = logging.getLogger("aow")

FACT = "rebels_combos"              # {"pending": [{at, lv, combo, power, n}], "lost": {combo: {cap: {at, power}}}}
WIN_S = (30, 900)                   # bao cao den sau Xuat chinh trong khoang nay
OWN_S = (170, 260)                  # tu mo tap ket 3 phut; de tach voi tap ket minh chi THAM GIA (tu dong gia nhap)
WAIT_S, KEEP_S = 300, 20 * 3600     # doi it nhat / bo khong doi nua
TRIES = 3
TAB_XY = (373, 86)                  # tab "Bao cao"
LIST_Y = (108, 892)


# ---- ham thuan ----
def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFD", (t or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def verdict(title, body=""):
    """Chu bao cao -> 'win' | 'lose' | None (khong ro)."""
    t = _norm(title)
    if re.search(r"that\s*b|\bb[ae]i\b|thua", t):
        return "lose"
    return "win" if re.search(r"th[ae]n?ng|chi\w{1,2}n\s*th", t) else None


def report_level(body):
    """'... Phan quan Co giap Cap do30' -> 30 | None."""
    m = re.search(r"c\w{1,2}p\s*d[o0ộ]?\s*([0-9lI|]{1,2})\s*$", _norm(body).strip())
    s = re.sub(r"[li|]", "1", m.group(1)) if m else ""
    return int(s) if s.isdigit() else None


def report_time(digits, near):
    """'20261224123253' (UTC, chi can 6 so cuoi) -> giay, lay ngay sao cho gan `near` nhat | None."""
    d = re.sub(r"\D", "", digits or "")
    if len(d) != 14:
        return None
    h, m, s = int(d[8:10]), int(d[10:12]), int(d[12:])
    if h > 23 or m > 59 or s > 59:
        return None
    day = dt.datetime.fromtimestamp(near, dt.UTC).replace(hour=h, minute=m, second=s, microsecond=0).timestamp()
    t = min((day - 86400, day, day + 86400), key=lambda x: abs(x - near))
    return t if int(d[6:8]) == dt.datetime.fromtimestamp(t, dt.UTC).day else None


def settle_one(p, reports):
    """1 lan danh dang cho + bao cao Co giap [{'t', 'lv', 'res'}] -> 'win' | 'lose' | None. Nhieu bao cao trai nhau (tap ket
    cua nguoi khac) -> chi tin bao cao dung gio tu mo tap ket; van trai nhau -> None."""
    c = [r for r in reports if r["res"] and WIN_S[0] <= r["t"] - p["at"] <= WIN_S[1] and r["lv"] == p["lv"]]
    own = [r for r in c if OWN_S[0] <= r["t"] - p["at"] <= OWN_S[1]]     # 26/12: mot lan ghe gui nhieu doi cung cap
    if own or len({r["res"] for r in c}) > 1:
        c = own
    res = {r["res"] for r in c}
    return res.pop() if len(res) == 1 else None


def learn(data, p, res, now):
    """Ghi ket qua vao tri nho. Thang cap N -> xoa moi lan thua o cap <= N cua to hop do."""
    lost = data.setdefault("lost", {})
    mine = lost.setdefault(p["combo"], {})
    if res == "lose":
        mine[str(p["lv"])] = {"at": now, "power": p.get("power")}
    elif res == "win":
        for k in [k for k in mine if int(k) <= p["lv"]]:
            del mine[k]
    if not mine:
        del lost[p["combo"]]
    return data


def blocked(data, combo, lv, power=None, gain_pct=20):
    """To hop da thua o cap <= lv -> cap da thua | None. Luc chien doi tang >= gain_pct % so voi lan thua -> cho thu lai
    (tuong len cap / lan truoc thieu linh); gain_pct null/0 -> khong bao gio tu quen."""
    for k, v in ((data or {}).get("lost", {}).get(combo) or {}).items():
        if int(k) > lv:
            continue
        if gain_pct and power and v.get("power") and power >= v["power"] * (1 + gain_pct / 100):
            continue
        return int(k)
    return None


def cards(img):
    """Cac dong bao cao (nen xam sang) trong danh sach -> [(y1, y2)] chi lay dong hien du."""
    col = img[LIST_Y[0]:LIST_Y[1], 470:490].min(axis=2).mean(axis=1) > 190
    out, y0 = [], None
    for i, on in enumerate(list(col) + [False]):
        if on and y0 is None:
            y0 = i
        elif not on and y0 is not None:
            if 78 <= i - y0 <= 100:
                out.append((y0 + LIST_Y[0], i + LIST_Y[0]))
            y0 = None
    return out


def read_page(img, near):
    """-> (bao cao Co giap, gio cu nhat doc duoc tren trang, so dong Co giap khong ro thang / thua)."""
    out, oldest, odd = [], None, 0
    for y1, _ in cards(img):
        t = report_time(ocr.text(img, (98, y1 + 60, 180, 26), "0123456789-: ", scale=3), near)
        if t is None:
            continue
        oldest = t if oldest is None else min(oldest, t)
        body = ocr.text(img, (98, y1 + 34, 400, 28), scale=3, vi=True)
        if not re.search(r"c\w\s*gi\w{1,2}p", _norm(body)):
            continue
        res = verdict(ocr.text(img, (98, y1 + 4, 380, 32), scale=2, vi=True))
        odd += res is None
        out.append({"t": t, "lv": report_level(body), "res": res})
    return out, oldest, odd


# ---- thao tac ----
def _rc(ctx):
    return ctx.cfg.get("rebels", {})


def _load(ctx):
    m = getattr(ctx, "mem", None)
    return (m.fact(ctx.dev.idx, FACT) or {}) if m and _rc(ctx).get("combo_memory", True) else None


def _store(ctx, data):
    ctx.mem.set_fact(ctx.dev.idx, FACT, data)


def check(ctx, lv, power=None):
    """Man quan doan, ngay truoc Xuat chinh: doc 3 tuong. True = to hop nay da thua -> dung bam Xuat chinh."""
    ctx.rally_combo = None
    try:
        data = _load(ctx)
        if data is None:
            return False
        img = ctx.shot()
        combo = heroes.read_combo(img)
        if not combo:                                   # the dang bay vao / tuong moi -> nhin lai
            time.sleep(0.4)
            combo = heroes.read_combo(ctx.shot(), img)
        if not combo:
            return False
        ctx.rally_combo = {"combo": combo, "power": power}
        k = blocked(data, combo, lv, power, _rc(ctx).get("combo_retry_gain_pct", 20))
        if k is None:
            log.info("Phan quan Lv.%d: to hop tuong %s", lv, heroes.label(combo))
            return False
        log.info("Phan quan Lv.%d: to hop %s da THUA Lv.%d -> khong danh", lv, heroes.label(combo), k)
        ctx.rally_combo = None
        return True
    except Exception as e:                              # tri nho hong khong duoc chan phan quan
        log.warning("Doc to hop tuong loi: %s", e)
        return False


def sent(ctx, lv):
    """Da Xuat chinh -> cho bao cao."""
    c, ctx.rally_combo = getattr(ctx, "rally_combo", None), None
    data = _load(ctx) if c else None
    if data is None:
        return
    data["pending"] = (data.get("pending") or [])[-9:] + [{"at": time.time(), "lv": lv, "n": 0, **c}]
    _store(ctx, data)


def settle(ctx):
    """Doc bao cao cho cac lan danh da xong. -> so lan biet ket qua."""
    data = _load(ctx)
    now = time.time()
    if not data or not data.get("pending"):
        return 0
    keep = [p for p in data["pending"] if now - p["at"] < KEEP_S and p.get("n", 0) < TRIES]
    due = [p for p in keep if now - p["at"] >= WAIT_S]
    if len(keep) != len(data["pending"]):
        data["pending"] = keep
        _store(ctx, data)
    if not due:
        return 0
    reports = _read_reports(ctx, min(p["at"] for p in due))
    n = 0
    for p in due:
        res = settle_one(p, reports)
        if res:
            learn(data, p, res, now)
            keep.remove(p)
            n += 1
            log.info("Phan quan Lv.%d: %s -> %s", p["lv"], heroes.label(p["combo"]), "THANG" if res == "win" else
                     "THUA, nho to hop nay")
        else:
            p["n"] = p.get("n", 0) + 1
    data["pending"] = keep
    _store(ctx, data)
    return n


def _read_reports(ctx, since, pages=6):
    ctx.ensure_city()
    out = []
    if not ctx.tap_tpl("rewards/mail/open_1", wait=1.5):
        log.info("Bao cao phan quan: khong thay icon thu")
        return out
    ctx.tap(*TAB_XY, wait=1.2)
    for _ in range(pages):
        img = ctx.shot()
        got, oldest, odd = read_page(img, since)
        out += got
        if odd:
            _keep(ctx, img)
        if oldest is None or oldest < since:
            break
        ctx.dev.swipe(270, 780, 270, 330, 700)
        time.sleep(1.0)
    ctx.ensure_city()
    return out


def _keep(ctx, img):
    """Bao cao Co giap khong ro thang / thua (chua co anh that cua bao cao THUA) -> luu de doi chieu, giu 20 anh."""
    d = Path("logs/inv/rebels_report")
    d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / f"{time.strftime('%Y%m%d-%H%M%S')}-i{ctx.dev.idx}.png"), img)
    for f in sorted(d.glob("*.png"))[:-20]:
        f.unlink(missing_ok=True)
