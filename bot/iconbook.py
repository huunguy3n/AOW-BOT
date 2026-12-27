"""So nho theo BIEU TUONG cua cham do (chu du an 26/12: "co tri nho"; docs/strategy/ke-thua-man-hinh-plan.md cap 2).

Vi sao: cham do chiem 40 % gio may (23-25/12) vi nhieu cham KHONG BAO GIO TAT du da nhan het (24/12: icon cay thong mo 631
lan = 454 phut, 47 lan co thuong). Truoc day nho theo vi tri hoac chi bo sau 2 lan vo ich.

Moi bieu tuong (o luoi + dHash 32 px, nhu deadspots) nho: mo may lan, may lan co ich, ton bao nhieu giay va SO CON LAI tren
cham sau khi lam xong. Lan sau: so tren cham DOI -> co viec moi -> mo; so van y nguyen -> phan con lai la thu bot khong nhan
duoc -> cho (base_min x 2^so lan rong lien tiep, toi da cap_min), sang ngay game moi thi mo lai.
So sanh so bang HINH chu so, khong OCR (huy hieu 16 px). Chi quyet dinh co MO bieu tuong hay khong, khong chan cu cham nao
ben trong buoc. Ham thuan o tren, lop luu fact "iconbook" theo tai khoan o duoi."""
import time

import numpy as np

from bot import deadspots

R = 8               # nua canh o cat quanh tam cham
SAME = 0.2          # ti le diem khac toi da de coi la cung mot so
KEEP = 60
DAY = 86400
_yy, _xx = np.mgrid[-R:R, -R:R]
DISC = (_xx + 0.5) ** 2 + (_yy + 0.5) ** 2 <= 6.5 ** 2     # chi trong vong tron: nen phia sau troi


def badge_sig(img, x, y):
    """Hinh chu so trang trong cham do -> chuoi hex; '' = cham tron khong so; None = sat mep / anh hong."""
    if getattr(img, "shape", None) is None:
        return None
    c = img[max(0, y - R):y + R, max(0, x - R):x + R]
    if c.shape[:2] != (2 * R, 2 * R):
        return None
    m = (c[..., :2].min(axis=2) > 120) & DISC
    return np.packbits(m).tobytes().hex() if int(m.sum()) >= 6 else ""


def _mask(s):
    return np.unpackbits(np.frombuffer(bytes.fromhex(s), np.uint8)).reshape(2 * R, 2 * R).astype(bool)


def same_badge(a, b):
    """Hai chu ky co cung mot so khong (cho lech 1 px vi tam cham lam tron)."""
    if not a or not b:
        return a == b
    ma, mb = _mask(a), _mask(b)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            s = np.roll(np.roll(mb, dx, 1), dy, 0)
            if (ma ^ s).sum() <= SAME * (ma | s).sum():
                return True
    return False


def wait_s(fails, cfg):
    """Bao lau sau moi mo lai khi so tren cham khong doi. fails: so lan rong lien tiep."""
    return min(cfg["base_min"] * 2 ** max(0, fails - 1), cfg["cap_min"]) * 60


def should_open(e, sig, now, cfg):
    """e: ban ghi bieu tuong | None. -> (mo, ly do)."""
    if e is None:
        return True, "bieu tuong moi"
    at, fails, left = float(e.get("at", 0)), int(e.get("fails", 0)), e.get("left")
    if left is None:
        return True, "lan truoc cham da tat, nay hien lai"
    if int(now // DAY) != int(at // DAY):
        return True, "sang ngay game moi"
    # so nhay lien tuc ma mo lan nao cung rong -> khong chay theo tung lan doi
    if sig is not None and not same_badge(sig, left) and (fails < 3 or now - at >= cfg["base_min"] * 60):
        return True, "so tren cham da doi"
    w = wait_s(fails, cfg)
    if now - at >= w:
        return True, f"da {w / 60:.0f} phut"
    return False, f"so tren cham khong doi, cho {(w - (now - at)) / 60:.0f} phut nua"


def update(entries, k, kind, useful, secs, left, now):
    """Ghi 1 lan mo -> danh sach moi. left: chu ky cham con lai sau khi lam ('' cham tron, None = da tat)."""
    if not k:
        return entries
    e = deadspots.match(entries, k)
    out = [x for x in entries if x is not e]
    e = dict(e or {"cell": k[0], "opens": 0, "useful": 0, "secs": 0, "fails": 0})
    e.update(h=k[1], kind=kind, opens=e["opens"] + 1, useful=e["useful"] + int(bool(useful)),
             secs=round(e["secs"] + secs), fails=0 if useful else e["fails"] + 1, left=left, at=round(now))
    return (out + [e])[-KEEP:]


class Book:
    FACT = "iconbook"

    def __init__(self, ctx):
        self.ctx = ctx
        self.cfg = {"enabled": True, "base_min": 60, "cap_min": 360,
                    **((getattr(ctx, "cfg", None) or {}).get("iconbook") or {})}

    def _load(self):
        m = getattr(self.ctx, "mem", None)
        v = m.fact(self.ctx.dev.idx, self.FACT) if m else getattr(self.ctx, "_iconbook", None)
        return v if isinstance(v, list) else []

    @staticmethod
    def _key(img, x, y):
        return deadspots.key(img, x - 18, y + 18, 16)      # bieu tuong nam duoi-trai cham do

    def check(self, img, x, y):
        """-> (mo, ly do)."""
        if not self.cfg["enabled"]:
            return True, "tat"
        return should_open(deadspots.match(self._load(), self._key(img, x, y)), badge_sig(img, x, y), time.time(), self.cfg)

    def changed(self, img, x, y):
        """Bieu tuong da biet, con cham sau lan truoc, nay SO DOI -> dang quet lai som."""
        ok, why = self.check(img, x, y)
        return ok and why == "so tren cham da doi"

    def note(self, before, after, x, y, kind, useful, secs, dots):
        """before / after: khung thanh pho truoc va sau khi lam; dots: cham do con tren `after`."""
        k = self._key(before, x, y)
        if not self.cfg["enabled"] or not k:
            return
        d = next((d for d in dots if abs(d[0] - x) < 12 and abs(d[1] - y) < 12), None)
        v = update(self._load(), k, kind, useful, secs, (badge_sig(after, *d) or "") if d else None, time.time())
        self.ctx._iconbook = v
        m = getattr(self.ctx, "mem", None)
        if m:
            m.set_fact(self.ctx.dev.idx, self.FACT, v)
