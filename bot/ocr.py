"""Doc so/chu tren man hinh bang Tesseract (man 540x960).

Giai doan B (07/12): co data/tessdata/fast/vie.traineddata thi cho goi text(vi=True) doc bang goi tieng Viet roi BO
DAU (luat so tu khoa cu giu nguyen); mac dinh van 'eng'. Do tren 34 doan chu that: dung 16/34 -> 30/34, khong
cham hon. Thieu goi / ocr.vietnamese=false -> 'eng' nhu cu, van so khop theo tu khoa gan dung.
"""
import os, re, logging, unicodedata
import cv2

from bot import perf

log = logging.getLogger("aow")
_ok = None
_vi = None      # thu muc tessdata co vie.traineddata (None = doc bang 'eng')
VI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "tessdata", "fast")

# Vung tren thanh tren cung (x, y, w, h) - giong nhau o thanh pho va ban do the gioi
TOPBAR = {
    "metal": (30, 3, 62, 22),
    "food": (118, 3, 62, 22),
    "stamina": (388, 3, 45, 22),   # the luc (tia set xanh)
    "gold": (478, 3, 60, 22),
    "gems": (430, 29, 64, 24),     # kim cuong
    "power": (240, 28, 82, 26),    # luc chien (canh icon to nha)
}
# Khung "Hanh quan x/y" goc trai tren (chi hien khi co doi dang di)
MARCH_STATUS = (50, 166, 120, 18)   # dong 1: trang thai
MARCH_TIMER = (52, 186, 70, 16)     # dong 1: dong ho dem nguoc
MARCH_ROW_H = 44                    # khoang cach giua cac dong (do tren anh 5 doi #1 2026-11-22: 175, 220, 265, 308, 352; 50 lam dong 2-5 lech)


def vi_dir(path=VI_DIR):
    """Thu muc goi tieng Viet dung duoc | None. Duong dan co khoang trang -> pytesseract tach sai tham so -> bo."""
    d = path.replace("\\", "/")
    return d if " " not in d and os.path.exists(os.path.join(path, "vie.traineddata")) else None


def strip_marks(s):
    """'Miễn phí' -> 'Mien phi' (giu hoa / thuong, so, dau cau)."""
    s = unicodedata.normalize("NFKD", (s or "").replace("đ", "d").replace("Đ", "D").replace("ð", "d").replace("Ð", "D"))
    return "".join(c for c in s if not unicodedata.combining(c))


def init(cmd, vietnamese=True):
    global _ok, _vi
    _vi = vi_dir() if vietnamese else None
    try:
        import pytesseract
        if cmd and os.path.exists(cmd):
            pytesseract.pytesseract.tesseract_cmd = cmd
        pytesseract.get_tesseract_version()
        _ok = True
    except Exception as e:
        log.warning("Khong dung duoc Tesseract: %s", e)
        _ok = False
    return _ok


def text(img, roi, whitelist=None, scale=3, psm=7, bright=None, pad=0, vi=False, marks=False):
    """bright=N: chi giu diem anh sang hon N (chu trang tren nen mau/thanh tien do).
    pad=N: vien trang N px quanh anh da nhi phan (chu sat mep vung cat -> Tesseract hay bo sot).
    vi=True: doc CHU tieng Viet (goi vie, tra ve da bo dau; marks=True giu dau - chi de hien thi). Bat TUNG CHO sau khi do tren anh that - mac dinh eng
    (07/12 bat cho tat ca lam hong doc so "Co the nhan:243" va tieu de Chien Khu)."""
    if not _ok:
        return ""
    import pytesseract
    x, y, w, h = roi
    g = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    if bright:
        b = 255 - cv2.threshold(g, bright, 255, cv2.THRESH_BINARY)[1]  # chu den, nen trang
    else:
        _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if b.mean() < 127:  # chu sang tren nen toi -> dao thanh chu den nen trang
            b = 255 - b
    if pad:
        b = cv2.copyMakeBorder(b, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    cfg = f"--psm {psm}" + (f" -c tessedit_char_whitelist={whitelist}" if whitelist else "")
    pack = _vi if vi and not whitelist else None
    if pack:
        cfg = f"--tessdata-dir {pack} -l vie " + cfg
    try:
        with perf.measure("ocr"):            # 1 tien trinh tesseract / lan goi
            out = pytesseract.image_to_string(b, config=cfg).strip()
        return strip_marks(out) if pack and not marks else out
    except Exception as e:
        log.debug("ocr loi: %s", e)
        return ""


def amount(s):
    """'201.7K' -> 201700, '1.2M' -> 1200000, '80000' -> 80000; None neu khong doc duoc."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*([KMB]?)", (s or "").replace(",", ""))
    if not m:
        return None
    v = float(m.group(1)) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2)]
    return int(round(v))        # 4.1M -> 4100000 (int() cat con 4099999)


def decimal_dot(img, roi):
    """(ham thuan) O so rut gon co dau cham thap phan truoc CHU SO CUOI? Tim cham nho sat chan chu, ben phai con dung
    1 chu so + hau to. Tesseract hay nuot cham cua "1.5M" -> 15M (anh #0 #1 07/12)."""
    import numpy as np
    x, y, w, h = roi
    g = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if b.mean() > 127:
        b = 255 - b
    n, _, st, _ = cv2.connectedComponentsWithStats(b.astype(np.uint8), 8)
    boxes = [tuple(int(v) for v in st[i][:4]) for i in range(1, n)]
    if not boxes:
        return False
    tall = max(bh for _, _, _, bh in boxes if bh < b.shape[0]) if any(bh < b.shape[0] for *_, bh in boxes) else 0
    digits = [c for c in boxes if 0.7 * tall <= c[3] <= tall]
    if len(digits) < 3:
        return False
    base = float(np.median([cy + ch for _, cy, _, ch in digits]))
    for cx, cy, cw, ch in boxes:
        if 4 <= ch <= 0.35 * tall and 4 <= cw <= 0.4 * tall and abs(cy + ch - base) <= 0.15 * tall:
            if sum(1 for d in digits if d[0] > cx) == 2:       # chu so thap phan + chu K/M/B
                return True
    return False


def short_amount(img, roi):
    """So rut gon tren thanh tren ("1.5M"): doc OCR, thieu dau cham ma anh co cham thi chen lai."""
    s = text(img, roi, "0123456789.,KMB")
    m = re.fullmatch(r"\D*?(\d{2,})([KMB])\W*", (s or "").replace(",", "").replace(" ", ""))
    if m and decimal_dot(img, roi):
        s = f"{m[1][:-1]}.{m[1][-1]}{m[2]}"
    return amount(s)


def seconds(s):
    """'00:18:50' -> 1130; '0:18:50' cung duoc; None neu khong doc duoc."""
    m = re.search(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})", s or "")
    if not m:
        return None
    h, mi, se = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return h * 3600 + mi * 60 + se


def label_number(img, roi, gap=4):
    """So mau xam sang canh 1 icon mau (vd '80000' duoi mo). Chi giu diem sang it bao hoa (bo icon),
    lay cum diem ben PHAI nhat (chu so cach nhau < gap px), cat sat roi OCR."""
    import numpy as np
    x, y, w, h = roi
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    mask = (hsv[..., 2] > 150) & (hsv[..., 1] < 60)
    cols = np.where(mask.sum(0) > 0)[0]
    if not len(cols):
        return None
    end = start = cols[-1]
    for c in cols[::-1][1:]:
        if start - c > gap:
            break
        start = c
    x0, x1 = max(0, start - 3), min(w, end + 4)
    return amount(text(img, (x + x0, y, x1 - x0, h), "0123456789", scale=4))


# TK cap cao (#1, 2026-11-21): thanh tren co 6 o (kim loai, thuc pham, DAU, HOP KIM, the luc "363,000", vang);
# farm chi 4 o -> o thu 3 (x 205-275) trong. Luc chien 8 chu so (78.696.032) -> o rong hon.
TOPBAR_MAIN = {
    "metal": (30, 3, 62, 22), "food": (118, 3, 62, 22), "oil": (205, 3, 70, 22), "alloy": (298, 3, 52, 22),
    "stamina": (385, 3, 65, 22), "gold": (470, 3, 68, 22), "gems": (430, 29, 64, 24), "power": (225, 28, 100, 26),
}


POWER_SCAN = (180, 30, 170, 24)   # vung chua icon toa nha + so luc chien (so can giua -> icon dich theo do dai so)
POWER_ICON_W = range(14, 28)       # be ngang icon toa nha
POWER_ICON_GAP = 6                 # khe icon -> chu so (do ~10 px; giua cac chu so <= 3 px)


def power_digits_roi(img):
    """Vung CHI chua chu so luc chien, bo icon toa nha -> (x, y, w, h) | None (khong thay icon). Ham thuan.
    Loi 27/11 #2: o co dinh dinh mep icon -> 976494 doc thanh 1976494 / 7909604; nguong "danh lai khi luc chien >=
    8,3 trieu" khong bao gio dat -> bot ngung danh han."""
    import numpy as np
    x, y, w, h = POWER_SCAN
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    cols = np.where((hsv[..., 2] > 160).sum(0) >= 2)[0]
    if not len(cols):
        return None
    parts = np.split(cols, np.where(np.diff(cols) > POWER_ICON_GAP)[0] + 1)
    if len(parts) < 2 or int(parts[0][-1] - parts[0][0]) + 1 not in POWER_ICON_W:
        return None
    x0, x1 = x + int(parts[1][0]) - 3, x + int(parts[-1][-1]) + 4
    return (x0, 28, x1 - x0, 26)


def topbar(img):
    out = {}
    six = amount(text(img, TOPBAR_MAIN["oil"], "0123456789.,KMB")) is not None
    for k, roi in (TOPBAR_MAIN if six else TOPBAR).items():
        out[k] = short_amount(img, roi)
    if not six:   # farm: thu o luc chien rong hon neu o hep doc ra it chu so hon
        wide = amount(text(img, TOPBAR_MAIN["power"], "0123456789.,KMB"))
        if wide and out["power"] is None:          # o rong doc nham icon thanh '1' o farm -> chi khi o hep hong
            out["power"] = wide
    roi = power_digits_roi(img)
    if roi:       # cat sat chu so (bo icon) -> tin hon 2 o co dinh
        exact = amount(text(img, roi, "0123456789.,KMB", pad=8))
        if exact is not None and exact >= 1000:
            out["power"] = exact
    return out


def march_state(s):
    t = (s or "").lower()
    if "tro " in t or "tro" in t.split() or " ve " in t + " ":
        return "returning"
    if "thu" in t or "thap" in t or "thd" in t:
        return "gathering"
    if "hanh" in t or "hinh" in t or "quan" in t:
        return "marching"
    return "unknown"


TIMER_CFGS = [(66, 48, None), (66, 56, None), (62, 56, None), (68, 48, None), (68, 48, 140), (68, 48, 170)]   # (x, rong, nguong sang | None = Otsu)


def read_timer(img, y):
    """Dong ho cua 1 dong hanh quan -> giay | None. Doc nhieu cau hinh (Otsu / nguong sang) roi BO PHIEU: chap nhan gia tri
    khi Otsu va nguong sang cung ra 1 gia tri, hoac >= 3 cau hinh Otsu trung nhau; con lai None (sai gio con te
    hon khong biet: sprite tau de len dong ho lam 2 cach doc cung ra 23:63 thay vi 51:23 tren anh #1 2026-11-22)."""
    from collections import Counter
    otsu, bright = Counter(), Counter()
    for x, w, b in TIMER_CFGS:
        t = text(img, (x, y, w, 16), "0123456789:", scale=4, bright=b) if b else text(img, (x, y, w, 16), "0123456789:", scale=4)
        v = seconds(t)
        if v is not None:
            (bright if b else otsu)[v] += 1
    for v, n in otsu.most_common():
        if n >= 3 or v in bright:
            return v
    return None


def marches(img, count):
    """Doc trang thai + dong ho cua `count` doi dau tien trong khung Hanh quan."""
    out = []
    for i in range(count):
        dy = i * MARCH_ROW_H
        sx, sy, sw, sh = MARCH_STATUS
        tx, ty, tw, th = MARCH_TIMER
        # chu tren thanh tien do mau xanh (tro ve/thu thap) can nguong sang; hanh quan thi Otsu
        st = text(img, (sx, sy + dy, sw, sh), bright=170) + " | " + text(img, (sx, sy + dy, sw, sh))
        tm = read_timer(img, ty + dy)
        state = march_state(st)
        if state == "unknown" and tm:
            state = "marching"
        out.append({"state": state, "remaining": tm, "raw": st})
    return out
