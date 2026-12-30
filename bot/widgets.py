"""Cap 1 ke hoach ke thua man hinh (docs/strategy/ke-thua-man-hinh-plan.md; chu du an duyet 29/12): NHAN DIEN NUT VA TAB
CHUNG cho moi man. Truoc day moi bang tu ghi toa do tab / anh mau nut cua minh -> gap bang moi la khong biet lam gi.

Game chi dung vai kieu:
  nut  : chu nhat mot mau co chu sang ben trong - xanh ngoc / xanh duong (bam duoc), cam / vang (gia tien, tang cap),
         do (huy), xam (chua bam duoc).
  tab  : "cell"  hang o bang nhau, o dang chon sang mau (xanh ngoc / xam sang / cam), o khac nen toi co chu;
         "icon"  dai bieu tuong tren cung (Phuc loi, Hoat dong, Le hoi), ten nam duoi bieu tuong.
Ham thuan (anh -> danh sach), khong cham gi. Ai cham van phai qua cac chot an toan cu (buttons.is_danger, pay_popup).
"""
import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

import cv2
import numpy as np

from bot import buttons, ocr
from bot.badges import red_dots

ROLES = (("confirm", r"xac nh\w+|\bdong y\b|\bok\b"), ("cancel", r"\bhuy\b|^\W*dong\W*$|\btu choi\b"),
         ("build", r"xay dung|nghien cuu|huan luyen"), ("use", r"\bdung\b"), ("go", r"\bden\b"),
         ("upgrade", r"tang (cap|sao)|kich hoat|cuong hoa"), ("fight", r"chien dau|tan cong|xuat chinh"),
         ("save", r"\bluu\b"))
TEXT_V = 150
SHARP = 40


@dataclass(frozen=True)
class Widget:
    kind: str          # nut: mau (teal/blue/gold/red/grey); tab: "cell" / "icon"
    x: int             # tam
    y: int
    w: int
    h: int
    selected: bool = False
    dot: tuple | None = None
    text: str = ""

    @property
    def enabled(self):
        return self.kind != "grey"

    @property
    def role(self):
        return role(self.text)


def role(text):
    """Chu tren nut -> viec cua nut. Tra phi / kim cuong xet truoc het."""
    t = buttons._norm(text)
    if buttons.is_danger(t):
        return "pay"
    if t and not re.search(r"[a-z]{2}", t) and re.search(r"\d", t):
        return "price"                  # chi co so = gia (kim cuong / tien)
    if buttons.is_claim_text(t):
        return "claim"
    return next((r for r, rx in ROLES if re.search(rx, t)), "unknown")


def _masks(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return hsv, {"teal": (h >= 78) & (h <= 92) & (s >= 140) & (v >= 70), "blue": (h > 92) & (h <= 108) & (s >= 170) & (v >= 70),
                 "gold": (h >= 8) & (h <= 28) & (s >= 130) & (v >= 130), "red": ((h <= 6) | (h >= 174)) & (s >= 90) & (v >= 60) & (v <= 170),
                 "grey": (s <= 28) & (v >= 55) & (v <= 150)}


def _rects(mask, wr, hr, fill):
    """Khoi chu nhat (lap chu / so / o gia toi ben trong) -> [(x, y, w, h)]."""
    m = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 9), np.uint8))
    full = np.zeros_like(m)
    cv2.drawContours(full, cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], -1, 1, cv2.FILLED)
    full = cv2.morphologyEx(full, cv2.MORPH_OPEN, np.ones((9, 21), np.uint8))
    out = []
    for c in cv2.findContours(full, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if wr[0] <= w <= wr[1] and hr[0] <= h <= hr[1] and cv2.contourArea(c) >= fill * w * h:
            out.append((x, y, w, h))
    return out


def _framed(img, x, y, w, h):
    """Nut that co mep ro ca 4 phia: mau ngay trong mep khac han mau ngay ngoai mep (the tuong, chu tren nen do thi khong)."""
    f, H, W = img.astype(int), img.shape[0], img.shape[1]
    ax, ay = slice(x + 8, x + w - 8), slice(y + 6, y + h - 6)
    pairs = ((f[y + 2:y + 6, ax], f[max(0, y - 7):max(1, y - 3), ax]), (f[y + h - 6:y + h - 2, ax], f[min(H - 1, y + h + 6):y + h + 10, ax]),
             (f[ay, x + 3:x + 7], f[ay, max(0, x - 7):max(1, x - 3)]), (f[ay, x + w - 7:x + w - 3], f[ay, min(W - 1, x + w + 3):x + w + 7]))
    return all(np.abs(np.median(a, (0, 1)) - np.median(b, (0, 1))).max() >= 22 for a, b in pairs if a.size and b.size)


def _ink(hsv, x, y, w, h):
    """Ti le diem chu trang trong o."""
    p = hsv[y + 3:y + h - 3, x + 5:x + w - 5]
    return float(((p[..., 2] >= TEXT_V) & (p[..., 1] <= 90)).mean()) if p.size else 0.0


def _sharp(img, x, y, w, h):
    """Chu net? Popup mo ra thi man phia sau bi lam mo - nut / tab mo khong bam duoc."""
    g = cv2.cvtColor(img[y + 2:y + h - 2, x + 4:x + w - 4], cv2.COLOR_BGR2GRAY)
    return bool(g.size) and float(np.percentile(np.abs(cv2.Laplacian(g, cv2.CV_32F)), 97)) >= SHARP


def find_buttons(img, tab_cells=()):
    """-> [Widget] tren -> duoi, trai -> phai; bo o tab dang chon (cung mau voi nut)."""
    hsv, masks = _masks(img)
    out = []
    for kind, m in masks.items():
        for x, y, w, h in _rects(m, (64, 330), (26, 66), 0.8 if kind == "grey" else 0.72):
            if not 1.6 <= w / h <= 7.5 or not 0.015 <= _ink(hsv, x, y, w, h) <= 0.4 or not _framed(img, x, y, w, h) or not _sharp(img, x, y, w, h):
                continue
            p = hsv[y:y + h, x:x + w]
            if kind == "blue" and h >= 60:      # than the tuong xanh (117x61-66); nut 2 dong cao toi da ~50
                continue
            if kind == "gold" and w < 120 or kind == "blue" and ((p[..., 0] < 35) & (p[..., 0] > 10) & (p[..., 1] > 120) & (p[..., 2] > 150)).mean() > 0.02:
                continue                        # so luc chien tren nen cam; the tuong xanh co hang sao vang
            cx, cy = x + w // 2, y + h // 2
            if any(abs(cx - t.x) < t.w // 2 and abs(cy - t.y) < t.h // 2 for t in tab_cells):
                continue
            if any(abs(cx - b.x) < 20 and abs(cy - b.y) < 14 for b in out):
                continue
            out.append(Widget(kind, cx, cy, w, h))
    return sorted(out, key=lambda b: (b.y // 12, b.x))


def _cells(hsv, sel, light, icons):
    """Hang tab chua o dang chon `sel`: cac o cung be rong, cach deu, nen toi, chu nam gon trong o. -> [(x, y, w, h)]"""
    x, y, w, h = sel
    band = hsv[y + 4:y + h - 4].astype(int)
    best, top = [], 0.0
    for gap in range(-4, 27):
        step, row, off = w + gap, [(x, y, w, h)], []
        for side in (-1, 1):
            k = 1
            while True:
                a = x + side * k * step
                if a < -8 or a + w > hsv.shape[1] + 8:
                    break
                p = band[:, max(0, a):a + w]
                v = p[..., 2]
                bg = np.median(v)
                if not (20 <= bg <= (150 if light else 95)) or (np.median(p[..., 1]) > 130 and bg > 70):
                    break
                body = p[:, 6:-24]     # goc phai co the co cham do
                if not icons and ((body[..., 1] > 120) & (body[..., 2] > 95)).mean() > 0.04:
                    break                       # o co hinh mau = dong danh sach, khong phai tab
                ink = v > bg + 30
                if not 0.03 <= ink.mean() <= 0.45:
                    break
                cols = np.flatnonzero(ink.sum(0) >= 2)
                mid = (cols * ink.sum(0)[cols]).sum() / ink.sum(0)[cols].sum() if len(cols) else -99
                if abs(mid - p.shape[1] / 2) > 0.16 * w or ink[:, :3].mean() > 0.6 or ink[:, -3:].mean() > 0.6:
                    break
                row.append((max(0, a), y, w, h))
                off.append(abs(mid - p.shape[1] / 2) + 40 * (ink[:, :3].mean() + ink[:, -3:].mean()))
                k += 1
        score = 100 * len(row) - (np.mean(off) if off else 0)      # nhieu o nhat, roi chu nam giua o nhat
        if score > top:
            best, top = row, score
    best.sort()
    if len(best) < 2 or best[0][0] > 110 or best[-1][0] + w < 430:
        return []
    return best


def cell_tabs(img):
    hsv, masks = _masks(img)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    col = [r[0] for k in ("teal", "blue") for r in _rects(masks[k], (64, 330), (26, 66), 0.72)]
    sel = [(r, False, False) for r in _rects(masks["teal"], (85, 275), (32, 66), 0.55)]
    sel += [(r, True, False) for r in _rects((s <= 60) & (v >= 135), (85, 185), (34, 62), 0.65) if r[1] < 140 or r[1] > 860]
    sel += [(r, False, True) for r in _rects((h >= 6) & (h <= 18) & (s >= 150) & (v >= 60), (95, 125), (38, 60), 0.6) if r[1] < 110]
    out = []
    for r, light, icons in sel:
        if not _sharp(img, *r):
            continue
        if not light and not icons and sum(abs(r[0] - x) <= 4 for x in col) > 1:
            continue                            # nhieu nut cung cot = danh sach "Dung" / "Nhan", khong phai tab
        for x, y, w, hh in _cells(hsv, r, light, icons):
            out.append(Widget("cell", x + w // 2, y + hh // 2, w, hh, (x, y) == (r[0], r[1])))
        if out:
            return out
    return out


ICON_LABEL = (142, 186)       # dai ten duoi bieu tuong
ICON_PITCH = (105, 132)
ICON_DOT_DX = 31              # cham do nam goc tren-phai bieu tuong


def icon_tabs(img):
    """Dai bieu tuong tren cung. Moc: vach sang ngang ca man ngay duoi dai (vang o Phuc loi / Hoat dong, xanh nhat o Le hoi)."""
    hsv = cv2.cvtColor(img[60:210], cv2.COLOR_BGR2HSV).astype(int)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    line = np.maximum(((h >= 15) & (h <= 28) & (s >= 120) & (v >= 190)).mean(1), ((s <= 110) & (h >= 95) & (h <= 125) & (v >= 190)).mean(1))
    if line[126:137].max() < 0.85 or line[112:119].max() > 0.5 or not _sharp(img, 0, ICON_LABEL[0], 540, 44):
        return []                       # vach phai manh (man toan mau vang khong tinh), chu phai net (khong o sau popup)
    a, b = ICON_LABEL[0] - 60, ICON_LABEL[1] - 60
    ink = (((v[a:b] >= 120) & (s[a:b] <= 70)) | ((h[a:b] >= 20) & (h[a:b] <= 32) & (s[a:b] >= 90) & (v[a:b] >= 110))).sum(0)
    # chu cua cac tab cach deu nhau -> tim buoc + lech cho khe giua cac tab it muc nhat
    best = None
    cum = np.concatenate([[0], np.cumsum(ink)])
    for pitch in range(*ICON_PITCH):
        for off in range(pitch):
            cuts = range(off, 540, pitch)
            gap = np.mean([cum[min(540, c + 5)] - cum[max(0, c - 5)] for c in cuts])
            if best is None or gap < best[0]:
                best = (gap, pitch, off)
    _, pitch, off = best
    return [Widget("icon", c + pitch // 2, 115, pitch, 90) for c in range(off - pitch, 540, pitch) if 20 <= c + pitch // 2 <= 520]


def tabs(img, read=False, kind=None):
    """-> [Widget] cac tab cua man dang hien (co cham do cua tung tab). Khong co hang tab -> []. Man co ca hai hang (Le hoi:
    dai bieu tuong + tab con) -> kind "icon" / "cell" de chon; mac dinh lay hang trong cung."""
    if getattr(img, "shape", (0, 0))[:2] != (960, 540):
        return []
    out = (cell_tabs(img) if kind != "icon" else []) or (icon_tabs(img) if kind != "cell" else [])
    if not out:
        return []
    y0 = max(0, min(t.y - t.h // 2 for t in out) - 26)
    dots = red_dots(img, (0, y0, 540, max(t.y + t.h // 2 for t in out) - y0))
    got = []
    for t in out:
        dx = ICON_DOT_DX if t.kind == "icon" else t.w // 2 - 8
        near = [d for d in dots if abs(d[0] - t.x - dx) <= 22 and d[1] <= t.y + 4]
        t = replace(t, dot=min(near, key=lambda d: abs(d[0] - t.x - dx)) if near else None)
        got.append(replace(t, text=tab_text(img, t)) if read else t)
    return got


def tab_text(img, t):
    if t.kind == "icon":
        x0, x1 = max(0, t.x - t.w // 2 + 3), min(540, t.x + t.w // 2 - 3)
        roi = (x0, ICON_LABEL[0], x1 - x0, ICON_LABEL[1] - ICON_LABEL[0])
    else:
        x0, x1 = max(0, t.x - t.w // 2 + 4), min(540, t.x + t.w // 2 - 4)
        roi = (x0, t.y - t.h // 2 + 3, x1 - x0, t.h - 6)
    return buttons._norm(ocr.text(img, roi, psm=6, vi=True))


def button_text(img, b):
    roi = (b.x - b.w // 2 + 4, b.y - b.h // 2 + 3, b.w - 8, b.h - 6)
    return buttons._norm(ocr.text(img, roi, psm=6 if b.h >= buttons.TWO_LINE_H else 7, vi=True))


def same_name(a, b, need=0.75):
    """Ten tab doc bang OCR co the sai vai chu -> so gan dung."""
    a, b = re.sub(r"[^a-z0-9]", "", a or ""), re.sub(r"[^a-z0-9]", "", b or "")
    return bool(a and b) and SequenceMatcher(None, a, b).ratio() >= need


def tab_of(found, dot):
    """Tab chua cham do `dot` | None."""
    return next((t for t in found if t.dot and abs(t.dot[0] - dot[0]) <= 4 and abs(t.dot[1] - dot[1]) <= 4), None)


def same_row(a, b):
    """Hai lan doc cung mot hang tab o cung cho (cuon ma khong nhuc nhich)? Can doc duoc tu 3 ten."""
    pairs = [(p, q) for p in a for q in b if p.text and abs(p.x - q.x) <= 6]
    return len(pairs) >= 3 and all(same_name(p.text, q.text, 0.6) for p, q in pairs)


def read(img):
    """Moi thu bam duoc tren man: {"tabs": [...], "buttons": [...]} (da doc chu)."""
    ts = tabs(img, read=True)
    bs = [replace(b, text=button_text(img, b)) for b in find_buttons(img, ts)]
    return {"tabs": ts, "buttons": bs}


def summary(img):
    """Mot dong cho log: man nay co gi."""
    r = read(img)
    t = ", ".join(f"{'*' if t.selected else ''}{t.text or '?'}{' (do)' if t.dot else ''}" for t in r["tabs"])
    b = ", ".join(f"{b.text or '?'}{'' if b.enabled else ' (xam)'}" for b in r["buttons"])
    return f"tab [{t}] nut [{b}]"
