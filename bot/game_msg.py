"""S2: doc THONG BAO NOI cua game (dai chu trang tren nen toi o giua man, vd "Khu vuc toa nha nay chua duoc mo
khoa, vui long mo khoa lo dat truoc", "Radar mo khoa cap 1") -> ly do viec bi chan (aowbot.domain.blockers).

Chi goi khi thao tac KHONG co tac dung (tiet kiem OCR ~150-250 ms/lan). Vi tri: anh logs/inv (A-INV-1), y ~300-345.
"""
import numpy as np

from bot import ocr
from aowbot.domain.blockers import classify

BAND = (0, 270, 540, 110)   # dai thong bao noi (540x960)


def appeared(before, after):
    """Giai doan A (ham thuan): CHI dai thong bao doi, phan con lai dung yen -> game vua tra loi bang thong bao noi."""
    if before is None or after is None or before.shape != after.shape:
        return False
    x, y, w, h = BAND
    d = np.abs(before.astype(np.int16) - after.astype(np.int16)).mean(axis=2)
    if d.shape[0] < y + h:
        return False
    band = d[y:y + h, x:x + w]
    rest = (float(d.sum()) - float(band.sum())) / max(1, d.size - band.size)
    return float(band.mean()) >= 8.0 and rest < 2.0


def useful(text):
    """Chuoi OCR co du chu de la thong bao that (bo nhieu nen)."""
    words = [w for w in text.split() if sum(c.isalpha() for c in w) >= 2]
    return len(words) >= 3


def _largest_run(cols, gap):
    """Cum cot (gan nhau <= gap) rong nhat -> (dau, cuoi) | None."""
    if not len(cols):
        return None
    parts = np.split(cols, np.where(np.diff(cols) > gap)[0] + 1)
    best = max(parts, key=lambda p: p[-1] - p[0])
    return int(best[0]), int(best[-1])


def white_lines(img):
    """(ham thuan) Cac dong CHU TRANG tren NEN TOI, can giua, trong dai thong bao -> list anh chu den nen trang.
    Doc ca dai (co co, nha, bieu tuong) -> toan rac (messages.jsonl 08/12); thong bao that la dai toi + chu trang."""
    x, y, w, h = BAND
    band = img[y:y + h, x:x + w]
    if band.shape[:2] != (h, w):
        return []
    white = band.min(axis=2) > 170
    gray = band.mean(axis=2)
    dark = np.percentile(gray, 35, axis=1) < 70      # nen dai thong bao; hang chu day dac thi sang -> xet ca hang ke
    near = np.convolve(dark.astype(np.uint8), np.ones(13, np.uint8), mode="same") > 0
    rows = near & (white.sum(axis=1) >= 4)
    out, r = [], 0
    while r < h:
        if not rows[r]:
            r += 1
            continue
        end = r
        while end + 1 < h and rows[end + 1]:          # khong noi qua khe: 2 dong sat nhau cach dung 1 hang
            end += 1
        top, bot, r = r, end + 1, end + 1
        if not 8 <= bot - top <= 34:
            continue
        run = _largest_run(np.where(white[top:bot].any(axis=0))[0], 24)
        if not run or run[1] - run[0] < 90 or abs((run[0] + run[1]) / 2 - w / 2) > 70:
            continue
        top, bot = max(0, top - 5), min(h, bot + 6)
        line = np.where(white[top:bot, max(0, run[0] - 6):run[1] + 7], 0, 255).astype(np.uint8)
        out.append(np.dstack([line] * 3))
    return out


def read(img):
    """-> (BlockReason | None, chu giu dau). Khong co dong thong bao -> (None, "")."""
    parts = [ocr.text(m, (0, 0, m.shape[1], m.shape[0]), scale=2, psm=7, pad=12, vi=True, marks=True)
             for m in white_lines(img)]
    s = " ".join(" ".join(p.split()) for p in parts if p).strip()
    return classify(s), s
