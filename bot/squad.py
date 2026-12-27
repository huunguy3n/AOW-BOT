"""Xep quan cho tung quan doan tren man "Cai dat Quan doan" cua tap ket (chu du an 25/12: #1 phai co 4 quan doan danh duoc
Co giap Lv.25, 1 quan doan danh duoc Lv.30). "Doi hinh de xuat" don tuong / quan manh nhat vao 1 quan doan nen cac quan
doan sau yeu dan. O day GIU bo tuong S da luu cua tab, chi doi loai quan (T3 thu thap -> bac 10, thieu thi bac 9) va may
bay, ngay truoc Xuat chinh. Khong bam nut nao ton vat pham / kim cuong / EXP."""
import logging
import time

import cv2

from bot import ocr

log = logging.getLogger("aow")

KINDS = ("tank", "xe", "linh")
CAP_ROIS = ((112, 440, 112, 34), (266, 440, 108, 34), (408, 440, 118, 34))    # "dang xep/suc chua" 3 loai quan
LIST = (478, 818)                       # y vung danh sach loai quan
TRACK = (212, 436)                      # x tay nam khi = 0 / day thanh
HANGAR = {1: 110, 2: 255, 3: 400}       # x o nha chua may bay 1..3 (danh sach da keo ve dau)


def parse_pair(s):
    """(ham thuan) '23000/111398' -> (23000, 111398); so truoc dinh icon -> lay phan duoi <= suc chua. Hong -> None."""
    s = (s or "").replace(",", "").replace(" ", "")
    if s.count("/") != 1:
        return None
    a, b = ("".join(ch for ch in p if ch.isdigit()) for p in s.split("/"))
    if not a or not b:
        return None
    while len(a) > 1 and int(a) > 1.5 * int(b):    # thao may bay -> dang xep co the hoi vuot suc chua
        a = a[1:]
    return int(a), int(b)


def is_full(c):
    """(ham thuan) (dang xep, suc chua) da day? Lech <= 1 % = OCR sai chu so cuoi ("67200/67206", that 25/12); mat chu so
    dau ("2225/52225", that 26/12: moi doi keo thua 20 giay)."""
    return bool(c) and (c[0] >= 0.99 * c[1] or (c[0] > 999 and str(c[0]) == str(c[1])[1:]))


def counts(img):
    """[(dang xep, suc chua) | None] x 3 loai quan."""
    return [parse_pair(ocr.text(img, r, "0123456789/", scale=3, psm=7)) for r in CAP_ROIS]


def handle_x(img, y):
    """Tay nam thanh truot hang y: mep phai cua dai xanh ngoc. Khong thay -> None."""
    row = cv2.cvtColor(img[y - 3:y + 4, TRACK[0] - 6:TRACK[1] + 10], cv2.COLOR_BGR2HSV)
    on = ((row[..., 0] >= 78) & (row[..., 0] <= 98) & (row[..., 1] >= 90) & (row[..., 2] >= 110)).mean(axis=0) > 0.6
    xs = on.nonzero()[0]
    return int(xs[-1]) + TRACK[0] - 6 - 5 if len(xs) else None


def drag_row(ctx, y, full):
    """Keo thanh truot hang y ve het / ve 0."""
    x = handle_x(ctx.shot(), y) or TRACK[0]
    ctx.dev.swipe(x, y, TRACK[1] + 30 if full else TRACK[0] - 25, y, 700)
    ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1
    time.sleep(0.6)


SCROLL_X = 38                           # chu du an 25/12: cuon o mep TRAI, khong cham anh quan / thanh truot / nut
TOP_SWIPES = 12


def list_still(a, b):
    """(ham thuan) Danh sach quan o 2 khung giong nhau (khong cuon them duoc)."""
    x = slice(20, 440)                      # bo mep phai (hoat anh)
    return float(cv2.absdiff(a[LIST[0]:LIST[1], x], b[LIST[0]:LIST[1], x]).mean()) < 2.0


def to_top(ctx):
    """Cuon toi khi danh sach DUNG YEN o dau. 25/12 19:38 (#1): 3 cu vuot co dinh khong du sau khi clear() da cuon xuong
    nhieu trang -> hang dau (tank bac 10, 271.805) bi khuat, bot xep tank bac 9 (155.172). -> True neu chac chan o dau."""
    last = ctx.shot()
    for _ in range(TOP_SWIPES):
        ctx.dev.swipe(SCROLL_X, 530, SCROLL_X, 800, 250)
        ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1       # khong dung lai khung cu
        time.sleep(0.8)
        img = ctx.shot()
        if list_still(last, img):
            return True
        last = img
    log.warning("Xep quan: cuon %d lan chua toi dau danh sach", TOP_SWIPES)
    return False


def rows(img):
    """[(y thanh truot, x tay nam)] cac hang loai quan dang thay tron ven, tren -> duoi."""
    hsv = cv2.cvtColor(img[LIST[0]:LIST[1], TRACK[0] - 6:TRACK[1] + 10], cv2.COLOR_BGR2HSV)
    on = (hsv[..., 0] >= 78) & (hsv[..., 0] <= 98) & (hsv[..., 1] >= 90) & (hsv[..., 2] >= 110)
    ys = [int(y) for y in (on.sum(axis=1) >= 6).nonzero()[0]]
    out, run = [], []
    for y in ys + [10 ** 6]:
        if run and y > run[-1] + 2:
            if 12 <= run[-1] - run[0] <= 40:
                yc = (run[0] + run[-1]) // 2 + LIST[0]
                x = handle_x(img, yc)
                if x is not None and LIST[0] + 28 <= yc <= LIST[1] - 12:
                    out.append((yc, x))
            run = []
        run.append(y)
    return out


def kind_of(text):
    """(ham thuan) Nhan "Doi hang truoc / giua / sau" -> 0 tank | 1 xe | 2 linh | None."""
    t = (text or "").lower().replace(" ", "")
    return 0 if "tr" in t else 1 if "gi" in t else 2 if "sa" in t else None


def row_kind(img, y):
    return kind_of(ocr.text(img, (380, y - 52, 148, 26), vi=True))


def down(ctx):
    ctx.dev.swipe(SCROLL_X, 780, SCROLL_X, 540, 900)
    ctx.dev.act_seq = getattr(ctx.dev, "act_seq", 0) + 1
    time.sleep(1.0)


def clear(ctx, pages=5):
    """Moi loai quan ve 0. -> True khi ca 3 dong dem = 0."""
    to_top(ctx)
    for _ in range(pages):
        for y, x in rows(ctx.shot()):
            if x > TRACK[0] + 4:
                drag_row(ctx, y, False)
        if all(c and c[0] == 0 for c in counts(ctx.shot())):
            return True
        down(ctx)
    return False


def row_count(img, y):
    """So tren hang quan "111,398/271,805" -> (dang xep, dang co) | None."""
    c = parse_pair(ocr.text(img, (184, y - 50, 130, 22), "0123456789,/", scale=3, psm=7))
    return c if c and c[0] <= c[1] else None


def settled_rows(ctx, looks=6):
    """Cac hang khi danh sach da DUNG cuon (2 khung lien tiep cung y) - keo luc con troi thi truot khoi thanh."""
    last = None
    for _ in range(looks):
        now = rows(ctx.shot())
        if last and [y for y, _ in now] == [y for y, _ in last]:
            return now
        last = now
        time.sleep(0.25)
    return last or []


DRAG_TRIES = 4


def fill(ctx, pages=3):
    """Lap day tung loai quan tu bac CAO xuong thap; chi xuong bac duoi khi hang tren da HET quan (tay nam cham cuoi
    thanh). -> [(dang xep, suc chua)...]. 25/12 19:24 (anh chu du an): tank bac 9 du con 271.805 bac 10 (xem to_top)."""
    to_top(ctx)
    cs = counts(ctx.shot())
    for page in range(pages):
        for y, x in settled_rows(ctx):
            k = row_kind(ctx.shot(), y)
            if k is None or is_full(cs[k]):
                continue
            for n in range(DRAG_TRIES):                # keo hut (25/12: 71752/111398, 0/111398) -> keo lai
                drag_row(ctx, y, True)
                img = ctx.shot()
                cs = counts(img)
                x = handle_x(img, y) or 0
                if is_full(cs[k]) or x >= TRACK[1] - 8:
                    if n:
                        log.info("Xep quan: %s keo %d lan moi an", KINDS[k], n + 1)
                    break
            else:
                log.warning("Xep quan: %s con quan bac cao ma keo %d lan khong day (hang %s, da xep %s)", KINDS[k],
                            DRAG_TRIES, row_count(ctx.shot(), y), cs[k])
        if page == 0:                                  # bang chung: 3 hang dau = bac cao nhat cua tung loai
            img = ctx.shot()
            log.info("Xep quan: bac cao nhat %s", ", ".join(
                "%s %s" % (KINDS[k] if k is not None else "?", "%d/%d" % c if c else "?")
                for k, c in ((row_kind(img, y), row_count(img, y)) for y, _ in rows(img)[:3])))
        if all(is_full(c) for c in cs):
            break
        down(ctx)
    return cs


def _red(img):
    b, g, r = img[790:818, 195:215].reshape(-1, 3).mean(axis=0)
    return r > g + 25


def set_plane(ctx, n):
    """May bay o nha chua n (1..3); 0 = khong mang may bay. Nut giua bang: xanh "Chon" / do "Roi tran" (dang mang)."""
    ctx.tap(135, 230, wait=1.6)
    if n:
        for _ in range(2):
            ctx.dev.swipe(120, 692, 480, 692, 350)
            time.sleep(0.6)
        ctx.tap(HANGAR[n], 692, wait=1.0)
    if _red(ctx.shot()) == (n == 0):
        ctx.tap(270, 804, wait=1.4)
    if not ctx.find("rebels/legion_title"):
        ctx.tap(489, 157, wait=1.0)
    return bool(ctx.find("rebels/legion_title"))


def plane_empty(img):
    """Be may bay con dau "+" xanh la = chua mang may bay (may bay vua chon dang di ngoai / bi khoa)."""
    hsv = cv2.cvtColor(img[196:240, 112:156], cv2.COLOR_BGR2HSV)
    g = (hsv[..., 0] >= 50) & (hsv[..., 0] <= 75) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 170)
    return int(g.sum()) >= 200


def arm(ctx, planes=()):
    """Tab quan doan dang chon: giu tuong, chon may bay dau tien mang duoc trong `planes` (so nha chua), bo het T3 roi
    don quan bac cao. -> True khi ca 3 loai quan day suc chua."""
    for n in planes:
        if not set_plane(ctx, int(n)):
            return False
        if not plane_empty(ctx.shot()):
            break
    if not clear(ctx):
        log.info("Xep quan: khong dua het quan ve 0 duoc - van don quan bac cao vao cho trong")
    cs = fill(ctx)
    log.info("Xep quan: %s", ", ".join(f"{k} {c[0]}/{c[1]}" if c else f"{k} ?" for k, c in zip(KINDS, cs)))
    return all(is_full(c) for c in cs)


STAMINA_ROI = (46, 92, 62, 26)          # "4/200" goc trai tren man quan doan
STAMINA_COST = 30                       # moi tap ket Co giap
STAMINA_REGEN_S = 300                   # hoi 1 diem / 5 phut (do that 25/12: 2 -> 3 -> 4 luc 00:42, 00:45, 00:49)


def stamina(img):
    """The luc dang co | None."""
    v = parse_pair(ocr.text(img, STAMINA_ROI, "0123456789/", scale=3))
    return v[0] if v else None


def stamina_ready_at(have, now, cost=STAMINA_COST):
    """(ham thuan) Luc the luc tu hoi du 1 tap ket."""
    return now + max(cost - have, 0) * STAMINA_REGEN_S


COST_ROI = (180, 832, 190, 22)          # "Tieu hao the luc:30"


def target_gone_text(t):
    """(ham thuan) "Tieu hao the luc:0" = muc tieu da bi nguoi khac diet (that 25/12: bam Xuat chinh thi ve ban do, khong
    doi nao di). Khong doc duoc so -> False."""
    d = "".join(ch for ch in (t or "").split(":")[-1] if ch.isdigit())
    return ":" in (t or "") and d != "" and int(d) == 0


def target_gone(img):
    return img is not None and target_gone_text(ocr.text(img, COST_ROI, scale=3))
