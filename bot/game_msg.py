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


def read(img):
    """-> (BlockReason | None, chuoi OCR)."""
    s = ocr.text(img, BAND, scale=2, psm=6, vi=True, marks=True)
    return classify(s), s
