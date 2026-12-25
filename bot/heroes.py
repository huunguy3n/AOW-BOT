"""25/12 (chu du an): nhan dien 3 tuong tren man "Cai dat Quan doan" bang HINH the tuong (OCR ten luc duoc luc hong) de nho
to hop tuong da THUA phan quan. Anh goc co ten san: templates/heroes/<ten>.png; tuong chua biet tu luu vao data/heroes/."""
import logging
import time
from pathlib import Path

import cv2

log = logging.getLogger("bot")

KNOWN, LEARNED = Path("templates/heroes"), Path("data/heroes")
SLOTS = ((230, 95), (336, 148), (436, 95))      # goc tren-trai 3 the (tank / xe / linh), man 540x960
ART = (6, 20, 80, 70)                           # phan HINH trong the: tranh Lv (tren), sao + ten (duoi) vi hay doi
SAME, PAD = 0.9, 4
PLUS_FRAC = 0.02                                # dau "+" xanh la cua o trong chiem ~6 % vung hinh, the tuong 0 %
_lib = {}

# Bo "Dong hanh Tuong" cap S (anh chu du an 25/12): du 3 tuong cung ra tran thi co them hieu qua. Bo thu 6 chua co anh.
S_SETS = {
    "Giap sat": ("tank-ao-anh", "xe-chien-dau-da-nang", "doi-biet-kich-khong-gian"),
    "Am sat chinh xac": ("apocalypse-tank", "be-phong-ten-lua-v3", "yuri"),
    "Hoa phao no tung": ("tank-lang-kinh", "sat-thu-tank", "tanya"),
    "Nhanh nhen": ("robot-khung-bo", "xe-tang-lua", "linh-phi-hanh-hoa-tien"),
    "Phao kich bao trum": ("tank-ho-ve", "phao-athena", "linh-ban-tia-uu-tu"),
}


def art(img, slot, pad=0):
    x, y = SLOTS[slot][0] + ART[0], SLOTS[slot][1] + ART[1]
    return img[y - pad:y + ART[3] + pad, x - pad:x + ART[2] + pad]


def filled(img, slot):
    """(ham thuan) O tuong co the khong ('+' xanh la = trong)."""
    h, sat, val = cv2.split(cv2.cvtColor(art(img, slot), cv2.COLOR_BGR2HSV))
    return float(((h > 50) & (h < 70) & (sat > 180) & (val > 150)).mean()) < PLUS_FRAC and float(val.mean()) > 60


def library(dirs=None):
    """{ten: anh}; doc lai khi thu muc doi."""
    dirs = dirs or (KNOWN, LEARNED)
    files = [f for d in dirs if d.is_dir() for f in sorted(d.glob("*.png"))]
    if _lib.get("files") != files:
        _lib["files"] = files
        _lib["arts"] = {f.stem: cv2.imread(str(f)) for f in files}
    return _lib["arts"]


def match(img, slot, lib):
    """(ham thuan) -> (ten, diem) giong nhat."""
    a = art(img, slot, PAD)
    best = (None, 0.0)
    for name, t in lib.items():
        if t is None or t.shape[0] > a.shape[0] or t.shape[1] > a.shape[1]:
            continue
        s = float(cv2.minMaxLoc(cv2.matchTemplate(a, t, cv2.TM_CCOEFF_NORMED))[1])
        if s > best[1]:
            best = (name, s)
    return best


def learn(img, slot):
    """Tuong chua biet -> luu hinh, dat ten tam theo gio."""
    LEARNED.mkdir(parents=True, exist_ok=True)
    name = f"moi-{time.strftime('%m%d%H%M%S')}-{slot + 1}"
    cv2.imwrite(str(LEARNED / f"{name}.png"), art(img, slot))
    log.info("Tuong moi (o %d) -> data/heroes/%s.png", slot + 1, name)
    return name


def read_combo(img, img2=None):
    """3 tuong tren man -> chuoi khoa khong phu thuoc thu tu 'a+b+c' | None (co o trong / the chua dung yen).
    img2: khung chup sau - tuong LA chi duoc luu khi hai khung giong nhau (tranh luu nham luc the dang bay vao)."""
    if img is None or getattr(img, "shape", (0, 0))[:2] != (960, 540) or not all(filled(img, s) for s in range(3)):
        return None
    out = []
    for s in range(3):
        name, score = match(img, s, library())
        if score < SAME:
            if img2 is None or match(img2, s, {"x": art(img, s)})[1] < 0.97:
                return None
            name = learn(img, s)
        out.append(name)
    return "+".join(sorted(out))


def set_name(combo):
    """(ham thuan) Ten bo S neu to hop dung du 3 tuong cua bo | None."""
    got = set((combo or "").split("+"))
    return next((n for n, hs in S_SETS.items() if got == set(hs)), None)


def label(combo):
    s = set_name(combo)
    return (combo or "?").replace("+", " + ") + (f" [bo S {s}]" if s else "")
