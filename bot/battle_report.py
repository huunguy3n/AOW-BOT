"""29/12 (chu du an cho phep doc thu moi tai khoan de tim cong thuc sat thuong): Thu -> tab "Chien tranh" / "Bao cao" -> mo
tung bao cao tran, chup noi thanh 1 anh dai (chi so + so linh) va 1 anh "So lieu thong ke" (linh / ky nang tuong ha bao
nhieu), doc so -> data/battle_reports/<tk>/<gio>.json. CHI DOC: khong bam Xoa / Chia se / Luu lai / Doc & nhan nhanh.
Anh giu lai de doc lai khi sua cach doc (python tools/battle_formula.py reparse)."""
import hashlib
import json
import logging
import re
import time
from pathlib import Path

import cv2
import numpy as np

from bot import ocr, rally_memory

log = logging.getLogger("aow")

DIR = Path("data/battle_reports")
FACT_SEEN, FACT_NEXT = "battle_reports_seen", "battle_reports_next"
TABS = (("war", (62, 86)), ("report", (373, 86)))
BODY, POP = (64, 892), (192, 712)               # vung cuon cua man bao cao / bang So lieu thong ke
SKIP = ("dieu tra", "thu thap", "trinh sat", "doanh thu")
KEEP_IMG = 400


# ---- ghep anh (ham thuan) ----
def shift(prev, cur, strip=110, th=0.93):
    """So px noi dung da troi len giua 2 khung cung vung cuon | None (khong khop) | 0 (dung yen)."""
    if float(np.abs(prev.astype(np.int16) - cur).mean()) < 1.2:
        return 0
    h = prev.shape[0]
    for y in (h - strip - 6, h - strip * 2, h - strip * 3, h // 2 - strip):
        if y < 0:
            continue
        r = cv2.matchTemplate(cur, prev[y:y + strip], cv2.TM_CCOEFF_NORMED)
        _, s, _, (_, at) = cv2.minMaxLoc(r)
        if s >= th and at < y:
            return y - at
    return None


def stitch(frames):
    """Cac khung (da cat vung cuon) -> (anh dai, tron ven?)."""
    out, prev, ok = frames[0], frames[0], True
    for f in frames[1:]:
        d = shift(prev, f)
        if d == 0:
            break
        if d is None:
            ok, d = False, f.shape[0]
        out, prev = np.vstack([out, f[-d:]]), f
    return out, ok


# ---- doc so (ham thuan) ----
def bars(img):
    """Cac thanh tieu de mau o liu (Tong quan chien dau, Thuoc tinh cong...) -> [y tren]."""
    c = img[:, 24:60].reshape(-1, 36, 3).mean(axis=1)
    on = (abs(c[:, 2] - 163) < 18) & (abs(c[:, 1] - 152) < 18) & (abs(c[:, 0] - 124) < 20)
    out, y0 = [], None
    for i, v in enumerate([*on, False]):
        if v and y0 is None:
            y0 = i
        elif not v and y0 is not None:
            if 18 <= i - y0 <= 34:
                out.append(y0)
            y0 = None
    return out


def _title(img, y):
    return ocr.strip_marks(ocr.text(img, (110, y, 320, 28), vi=True)).lower()


def _int(img, roi):
    s = re.sub(r"\D", "", ocr.text(img, roi, "0123456789", scale=4, pad=12))
    return int(s) if s else None


def pct(s):
    """'+532.9%' -> 532.9 | None. Tesseract hay doc '%' thanh chu so: chi nhan khi co '%'."""
    m = re.search(r"([+-]?)(\d{1,4}(?:[.,]\d{1,2})?)\s*%", (s or "").replace(" ", ""))
    return float(m.group(2).replace(",", ".")) if m else None


def _pct(img, x, y):
    for sc in (4, 3, 5):
        v = pct(ocr.text(img, (x, y, 100, 25), "0123456789.%+-", scale=sc, pad=12))
        if v is not None:
            return v
    return None


def row_key(label):
    """Ten dong (bo dau, thuong) -> 'tank_atk' ... | None. Game AN dong ma hai ben deu +0 % nen phai doc ten, khong dem thu tu."""
    t = re.sub(r"[^a-z]", "", label)
    if "chimang" in t or "xacsuat" in t:
        red = "giam" in t[:6]
        return ("crit_dmg_red" if red else "crit_dmg") if "satthuong" in t else "crit_res" if red else "crit"
    who = "all" if "toandien" in t else "car" if "xet" in t else "inf" if "linh" in t else "tank" if "tank" in t else None
    what = "red" if "chiusat" in t else "dmg" if "gaysat" in t else "atk" if "cong" in t else "def" if "phong" in t \
        else "hp" if "hp" in t else None
    return f"{who}_{what}" if who and what else None


def parse_bonus(img, y):
    """Bang 'Thuoc tinh cong' -> ({ta}, {dich}, so dong khong ro). y = tren thanh tieu de."""
    me, foe, odd = {}, {}, 0
    for i in range(26):
        t = y + 28 + round(i * 25.5)
        if t + 25 > img.shape[0]:
            break
        a, b = _pct(img, 26, t), _pct(img, 410, t)
        if a is None and b is None:
            break
        key = row_key(ocr.strip_marks(ocr.text(img, (125, t, 290, 25), vi=True)).lower())
        if key is None or a is None or b is None or key in me:
            odd += 1
        else:
            me[key], foe[key] = a, b
    return me, foe, odd


def parse_top(img, y):
    """Bang 'Tong quan chien dau' -> dict."""
    out = {}
    rows = ("total", "dead", "wounded", "light", "alive")
    for side, x in (("me", 70), ("foe", 355)):
        out[side] = {k: _int(img, (x, y + 197 + round(i * 23.5), 118, 24)) for i, k in enumerate(rows)}
        out[side]["name"] = ocr.text(img, (30 if side == "me" else 310, y + 111, 210, 25), vi=True, marks=True).strip()
        s = re.search(r"-\s*([\d,. ]+)", ocr.text(img, (30 if side == "me" else 310, y + 164, 210, 28), vi=True))
        out[side]["power"] = int(re.sub(r"\D", "", s.group(1)) or 0) if s else None
    b, _, r = img[y + 150:y + 160, 24:60].reshape(-1, 3).mean(axis=0)
    out["attacker"] = bool(r > b)
    a, b = out["me"]["alive"], out["foe"]["alive"]       # chu "That bai" xam mo OCR rong -> suy tu so linh con lai
    out["win"] = None if a is None or b is None or (a and b) or a == b else b == 0
    return out


def _lines(img, x1, x2, y1, y2, th=150):
    """Cac dong chu (toi / do cam) trong cot x1..x2 -> [(y tren, y duoi)]."""
    on = (img[y1:y2, x1:x2].min(axis=2) < th).sum(axis=1) > 1
    out, y0 = [], None
    for i, v in enumerate([*on, False]):
        if v and y0 is None:
            y0 = i
        elif not v and y0 is not None:
            if 7 <= i - y0 <= 20:
                out.append((y1 + y0, y1 + i))
            y0 = None
    return out


def _blocks(on, lo, hi):
    out, y0 = [], None
    for i, v in enumerate([*on, False]):
        if v and y0 is None:
            y0 = i
        elif not v and y0 is not None:
            if lo <= i - y0 <= hi:
                out.append((y0, i))
            y0 = None
    return out


def _near(img, x1, x2, bgr, tol):
    return (np.abs(img[:, x1:x2].reshape(img.shape[0], -1, 3).mean(axis=1) - np.array(bgr)) < tol).all(axis=1)


def _pair(s):
    """'8083(4685)' -> (8083, 4685) | None."""
    m = re.search(r"(\d+)\s*[(\[{]\s*(\d+)", s or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def _read_pair(img, x, y, w, h):
    """'5(1)' = so xam + so bao kich mau cam. Doc ca cum hay ra '3(1)' / '93(1)' (do 29/12) -> so xam doc rieng, da xoa mau cam."""
    c = img[y:y + h, x:x + w].copy()
    got = _pair(ocr.text(c, (0, 0, w, h), "0123456789()", scale=3, pad=12))
    if not got:
        return None
    red = c[..., 2].astype(int) - c[..., 0] > 60
    c[cv2.dilate(red.astype("uint8"), np.ones((3, 3))) > 0] = c[2, 2]
    xs = np.where((c.min(axis=2) < 150).any(axis=0))[0]
    if not len(xs):
        return got
    c = c[:, max(0, xs[0] - 5):xs[-1] + 6]
    n = re.sub(r"\D", "", ocr.text(c, (0, 0, c.shape[1], c.shape[0]), "0123456789", scale=4, pad=20))
    return (int(n) if n else got[0], got[1])


def parse_stats(img):
    """Anh dai 'So lieu thong ke' (da mo het muc) -> {'atk': {...}, 'def': {...}}: skills [ten, tuong?, ha, ha bao kich, so lan,
    so lan bao kich]; units [ha, chet, bi thuong, nhe, con lai, y the linh]."""
    b, g, r = (img[:, 100:150].reshape(img.shape[0], -1, 3).mean(axis=1)[:, i] for i in range(3))
    sides = sorted([(y0, "def") for y0, _ in _blocks((b > 130) & (b > r + 60), 20, 45)]
                   + [(y0, "atk") for y0, _ in _blocks((r > 150) & (r > b + 80), 20, 45)])
    heads = [y0 for y0, _ in _blocks(_near(img, 46, 100, (106, 136, 146), 16), 26, 42)]
    out = {}
    for i, (y0, side) in enumerate(sides):
        y1 = sides[i + 1][0] if i + 1 < len(sides) else img.shape[0]
        hs = [h for h in heads if y0 < h < y1]
        d = out.setdefault(side, {"skills": [], "units": []})
        for a, b_ in _lines(img, 285, 365, y0 + 72, (hs[0] - 185) if hs else y1):
            got = _read_pair(img, 270, a - 7, 105, b_ - a + 14)
            if not got:
                continue
            n = _read_pair(img, 380, a - 7, 90, b_ - a + 14)
            hero = float(img[a - 12:b_ + 12, 62:65].mean()) < 175 and n is None
            name = ocr.text(img, (124, a - 14, 150, b_ - a + 28), vi=True, psm=6, marks=True).replace("\n", " ").strip()
            d["skills"].append([name, hero, *got, *(n or (None, None))])
        for h in hs:
            end = min([x for x in (*[k - 185 for k in hs if k > h], y1) if x > h])
            for a, b_ in _lines(img, 118, 178, h + 36, end):
                v = [_int(img, (x, a - 6, 74, b_ - a + 12)) for x in (110, 187, 265, 343, 421)]
                if None in v:
                    d["bad"] = d.get("bad", 0) + 1
                d["units"].append([*v, (a + b_) // 2])
    return out


def balanced(s):
    """So doc duoc co khop nhau khong: tong = chet + bi thuong + nhe + con lai (kiem tra OCR)."""
    v = [s.get(k) for k in ("total", "dead", "wounded", "light", "alive")]
    return None not in v and abs(v[0] - sum(v[1:])) <= 2


def parse(img):
    """Anh dai 1 bao cao -> dict | None."""
    out = {}
    for y in bars(img):
        t = _title(img, y)
        if "tong quan" in t and "me" not in out:
            out.update(parse_top(img, y))
        elif "thuoc tinh cong" in t:
            me, foe, odd = parse_bonus(img, y)
            out["bonus"], out["odd"] = {"me": me, "foe": foe}, odd
    if "me" not in out or "bonus" not in out:
        return None
    out["ok"] = balanced(out["me"]) and balanced(out["foe"]) and out["odd"] == 0 and len(out["bonus"]["me"]) > 0
    return out


def report_key(kind, stamp):
    return hashlib.sha1(f"{kind}|{stamp}".encode()).hexdigest()[:12]


# ---- thao tac ----
def rcfg(cfg):
    return {"enabled": True, "every_h": 24, "max_s": 120, "per_visit": 10, "pages": 4,
            **((cfg or {}).get("battle_reports") or {})}


def _scroll(ctx, box, x=270, max_n=12):
    """Cuon toi het, tra ve anh dai cua vung `box`."""
    y0, y1 = box
    frames = [ctx.shot()[y0:y1].copy()]
    step = int((y1 - y0) * 0.6)
    for _ in range(max_n):
        ctx.dev.swipe(x, y1 - 60, x, y1 - 60 - step, 700)
        time.sleep(0.75)
        frames.append(ctx.shot()[y0:y1].copy())
        if shift(frames[-2], frames[-1]) == 0:
            break
    return stitch(frames)


def _head(img):
    return ocr.strip_marks(ocr.text(img, (100, 5, 260, 45), scale=2, vi=True)).lower()


def _on_list(ctx):
    t = _head(ctx.shot())
    return t.startswith("th") and "bao cao" not in t


def _stats_btn(img):
    h = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = ((h[..., 0] > 92) & (h[..., 0] < 108) & (h[..., 1] > 150) & (h[..., 2] > 60) & (h[..., 2] < 150)).astype("uint8")
    m[:, 260:] = m[:BODY[0] + 20] = m[BODY[1] - 20:] = 0
    n, _, st, c = cv2.connectedComponentsWithStats(m)
    good = [i for i in range(1, n) if 100 < st[i][2] < 150 and 40 < st[i][3] < 70]
    return (int(c[good[0]][0]), int(c[good[0]][1])) if good else None


def _expand(ctx, p):
    """Cham mo 1 muc; noi dung ben duoi khong doi (cham hut khi bang con dang chay) -> cham lai, toi da 3 lan."""
    y = slice(p[1] + 38, POP[1])
    a = ctx.shot()[y].copy()
    for _ in range(3):
        ctx.tap(*p, wait=0.6)
        if float(np.abs(a.astype(np.int16) - ctx.shot()[y]).mean()) > 1.5:
            return True
    return False


def _capture(ctx, y):
    """Mo bao cao o dong y -> (anh dai, anh thong ke | None, tron ven?) roi quay lai danh sach."""
    ctx.tap(300, y, wait=1.3)
    if "bao cao" not in _head(ctx.shot()):
        time.sleep(0.8)
        if "bao cao" not in _head(ctx.shot()):
            return None
    y0, y1 = BODY
    frames, stats = [ctx.shot()[y0:y1].copy()], None
    head = next((parse_top(frames[0], y) for y in bars(frames[0]) if "tong quan" in _title(frames[0], y)), None)
    # nha khong co linh, hoac thang ma khong mat linh nao -> khong hoc duoc gi, khong cuon
    empty = bool(head) and (0 in (head["me"]["total"], head["foe"]["total"]) or 0 in (_lost(head["me"]), _lost(head["foe"])))
    for _ in range(0 if empty else 14):
        ctx.dev.swipe(270, 800, 270, 320, 700)
        time.sleep(0.75)
        img = ctx.shot()
        frames.append(img[y0:y1].copy())
        if shift(frames[-2], frames[-1]) == 0:
            break
        btn = _stats_btn(img) if stats is None else None
        if btn:
            ctx.tap(*btn, wait=1.2)
            if "thong ke" in ocr.text(ctx.shot(), (150, 150, 240, 40), vi=True).lower():
                for p in ((473, 491), (466, 427), (473, 320), (466, 257)):   # mo het 4 muc, tu duoi len
                    _expand(ctx, p)
                stats, _ = _scroll(ctx, POP)
                ctx.tap(490, 169, wait=0.6)
            else:
                stats = False
    ctx.back_out(1)
    time.sleep(0.5)
    if not _on_list(ctx):
        ctx.back_out(1)
        time.sleep(0.6)
    img, ok = stitch(frames)
    return img, stats if stats is not None and stats is not False else None, ok


def reparse(folder=DIR):
    """Doc lai moi anh da luu (sau khi sua cach doc). -> so bao cao."""
    n = 0
    for f in sorted(folder.glob("*/*.json")):
        img = cv2.imread(str(f.with_suffix(".png")))
        if img is None:
            continue
        old = json.loads(f.read_text(encoding="utf-8"))
        rec = {**{k: old[k] for k in ("tab", "head", "body", "at", "inst", "key", "whole") if k in old}, **(parse(img) or {})}
        st = cv2.imread(str(f.with_name(f.stem + "_stats.png")))
        if st is not None:
            rec["stats"] = parse_stats(st)
        f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        n += 1
    return n


def _save(idx, key, meta, got):
    d = DIR / str(idx)
    d.mkdir(parents=True, exist_ok=True)
    img, stats, ok = got
    cv2.imwrite(str(d / f"{key}.png"), img)
    if stats is not None:
        cv2.imwrite(str(d / f"{key}_stats.png"), stats)
    r = parse(img) or {}
    rec = {**meta, "inst": idx, "key": key, "whole": ok, **r}
    if stats is not None:
        rec["stats"] = parse_stats(stats)
    (d / f"{key}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    olds = sorted(DIR.glob("*/*.png"), key=lambda p: p.stat().st_mtime)
    for p in olds[:-KEEP_IMG * 2]:
        p.unlink(missing_ok=True)
    return rec


def _to_top(ctx):
    """Doi tab thi danh sach giu cho dang cuon cua tab truoc (29/12, #1: bo sot cac tran moi nhat) -> keo ve dau."""
    for _ in range(12):
        a = ctx.shot()[108:892].copy()
        ctx.dev.swipe(270, 300, 270, 840, 250)
        time.sleep(0.6)
        if shift(a, ctx.shot()[108:892]) == 0:
            return


def _lost(side):
    return sum(side.get(k) or 0 for k in ("dead", "wounded", "light"))


def collect(ctx, max_s=240, limit=14, pages=4):
    """-> so bao cao moi doc duoc."""
    idx, t0, n = ctx.dev.idx, time.time(), 0
    seen = list(ctx.mem.fact(idx, FACT_SEEN) or [])
    ctx.ensure_city()
    if not ctx.tap_tpl("rewards/mail/open_1", wait=1.5):
        log.info("Bao cao tran: khong thay icon thu")
        return 0
    try:
        for kind, xy in TABS:
            got_tab, t_tab, full = 0, time.time(), False
            ctx.tap(*xy, wait=1.0)
            _to_top(ctx)
            for _ in range(pages):
                if full:
                    break
                img = ctx.shot()
                cards, fresh = rally_memory.cards(img), 0
                for y1, y2 in cards:
                    title = ocr.text(img, (98, y1 + 4, 380, 32), scale=2, vi=True).lower()
                    if any(s in title for s in SKIP):
                        continue
                    body = ocr.text(img, (98, y1 + 34, 400, 28), scale=3, vi=True)
                    stamp = re.sub(r"\D", "", ocr.text(img, (98, y1 + 60, 180, 26), "0123456789-: ", scale=3))
                    key = report_key(kind, stamp)
                    if len(stamp) != 14 or key in seen:
                        continue
                    if time.time() - t0 > max_s or time.time() - t_tab > max_s / 2 or got_tab >= limit:
                        full = True              # moi tab nua thoi gian: tab Chien tranh khong an het
                        break
                    fresh += 1
                    got = _capture(ctx, (y1 + y2) // 2)
                    if not got:
                        if not _on_list(ctx):
                            return n
                        continue
                    rec = _save(idx, f"{stamp}-{key[:4]}", {"tab": kind, "head": title, "body": body, "at": stamp}, got)
                    seen = [*seen, key][-300:]
                    ctx.mem.set_fact(idx, FACT_SEEN, seen)
                    n, got_tab = n + 1, got_tab + 1
                    log.info("Bao cao tran %s: %s | %s -> %s", stamp, title, body, "doc du" if rec.get("ok") else "doc thieu")
                    if not _on_list(ctx):
                        return n
                ctx.dev.swipe(270, 780, 270, 330, 700)
                time.sleep(0.9)
                if shift(img[108:892], ctx.shot()[108:892]) == 0:
                    break
    finally:
        ctx.ensure_city()
    return n


def maybe_run(ctx):
    """Cuoi luot ghe (sau observe): moi `every_h` gio 1 lan / tai khoan, con bao cao chua doc cung cho lan sau. Loi khong duoc lam hong luot."""
    c, idx = rcfg(ctx.cfg), ctx.dev.idx
    if not c["enabled"] or not getattr(ctx, "mem", None) or time.time() < (ctx.mem.fact(idx, FACT_NEXT) or 0):
        return 0
    ctx.mem.set_fact(idx, FACT_NEXT, time.time() + c["every_h"] * 3600)
    try:
        n = collect(ctx, c["max_s"], c["per_visit"], c["pages"])
    except Exception as e:  # noqa: BLE001
        log.warning("Bao cao tran loi: %s", e)
        return 0
    if n:
        log.info("Bao cao tran: doc them %d", n)
    return n
