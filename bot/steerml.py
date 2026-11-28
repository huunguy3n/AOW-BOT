"""S2 + S3 lo trinh ML tran chay duong (chu du an 2026-11-28 "Commit va lam luon").

Du lieu: ban ghi S1 (battle.rec_dir, bot/steerrec.py). Ca hai TU HOC dan khi co tran moi; khi chua du du lieu thi
hanh vi = bo lai goc (khong doan bua).

S3 "tay" - bandit chon bo trong so cho steer.choose():
  ARMS = bo goc + vai bien the (nhat buff manh hon / ne manh hon / tan cong manh hon). Moi tran chon 1 bo theo
  Thompson (Beta) TRONG TUNG NHOM tran (campaign / intel / expand / tutorial / khac - ti le thang khac nhau).
  Phan thuong (0..1): thang = 1; thua = 0,8 x tien do quang duong cuoi (thua xa hon = lai tot hon) - day dac hon
  thang/thua de hoc nhanh. Khoi dong: bo nao chua du `min_n` tran trong nhom thi duoc chon truoc.
  Thong ke doc tu meta.json cac tran (khoa "arm", "result", "prog_end") -> khong them bang moi.
  Chi doi DIEM CHON LAN (cong thuc choose); khong cham / bam gi them.

S2 "mat" - bo LOC ung vien nhan dien:
  Ung vien = khoi HSV hien tai (buff / nerf / danger / block). Chu du an gan nhan dung/sai tren khung tho
  (tools/steer_label.py) -> kNN (numpy, khong can cai them) theo dac trung mau + canh cua vung cat.
  Tu kiem 5 phan (bo-ra): chi LOAI ung vien cua lop co do chinh xac "sai" >= `reject_precision` (95 %) tren >= `min_labels`
  nhan -> tranh bo nham vat that. Chua du -> chi ghi diem (che do bong) vao trace. Khong them vat moi (bo sot nhu
  mui ten "+1" can S2b: hop de xuat long hon - chua lam).
"""
import json
import logging
import os
import random

import cv2
import numpy as np

log = logging.getLogger("aow")

# ---------------------------------------------------------------- S3 bandit
ARMS = {
    "base": {},
    "buff_plus": {"buff": 1.5, "attack_with_buff": 0.15},
    "dodge_plus": {"nerf": 2.4, "danger": 1.6, "block": 3.5},
    "attack_plus": {"attack": 1.4, "nerf": 1.3},
}
GROUPS = {"campaign": "campaign", "intel": "intel", "notify": "intel", "reddots": "intel", "expand": "expand",
          "tutorial": "tutorial"}


def group_of(step):
    return GROUPS.get(step or "", "other")


def reward(meta):
    """meta tran -> phan thuong 0..1, None = khong tinh (loi / roi tran)."""
    r = meta.get("result")
    if r == "win":
        return 1.0
    if r == "lose":
        p = meta.get("prog_end")
        return 0.8 * max(0.0, min(1.0, float(p))) if p is not None else 0.0
    return None


def _prog_end(d):
    """Tien do cuoi tu trace (meta cu chua co prog_end)."""
    last = None
    try:
        with open(os.path.join(d, "trace.jsonl"), encoding="utf-8") as f:
            for line in f:
                if '"prog": null' in line:
                    continue
                last = json.loads(line).get("prog", last)
    except (OSError, ValueError):
        pass
    return last


def arm_stats(root):
    """-> {(nhom, arm): [tong phan thuong, so tran]} tu meta.json cac tran co khoa 'arm'."""
    out = {}
    if not root or not os.path.isdir(root):
        return out
    for name in os.listdir(root):
        d = os.path.join(root, name)
        p = os.path.join(d, "meta.json")
        try:
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        arm = m.get("arm")
        if arm not in ARMS:
            continue
        if m.get("result") == "lose" and m.get("prog_end") is None:
            m["prog_end"] = _prog_end(d)
        r = reward(m)
        if r is None:
            continue
        s = out.setdefault((group_of(m.get("step")), arm), [0.0, 0])
        s[0] += r
        s[1] += 1
    return out


def pick_arm(stats, group, arms=None, min_n=5, rng=None):
    """Thompson: moi bo rut Beta(1 + tong thuong, 1 + so tran - tong thuong), lay lon nhat. Bo chua du min_n -> truoc.
    Ham thuan (rng truyen vao de test). -> ten bo."""
    rng = rng or random
    arms = [a for a in (arms or ARMS) if a in ARMS] or ["base"]
    cold = [a for a in arms if stats.get((group, a), [0, 0])[1] < min_n]
    if cold:
        return min(cold, key=lambda a: (stats.get((group, a), [0, 0])[1], arms.index(a)))
    best, val = "base", -1.0
    for a in arms:
        s, n = stats.get((group, a), [0.0, 0])
        v = rng.betavariate(1.0 + s, 1.0 + n - s)
        if v > val:
            best, val = a, v
    return best


def choose_weights(cfg, rec_dir, step):
    """Cho run_battle: -> (ten bo, trong so). Tat / khong ghi du lieu -> ('base', {})."""
    c = (cfg or {}).get("steer_ml") or {}
    if not c.get("bandit", True) or not rec_dir:
        return "base", {}
    try:
        arm = pick_arm(arm_stats(rec_dir), group_of(step), c.get("arms"), int(c.get("min_n", 5)))
    except Exception as e:                               # noqa: BLE001 - loi thong ke -> bo goc
        log.debug("steerml.choose_weights: %s", e)
        arm = "base"
    return arm, dict(ARMS.get(arm, {}))


def arm_table(stats):
    """Bao cao: [(nhom, bo, so tran, thuong TB)]."""
    return sorted((g, a, n, round(s / n, 3) if n else None) for (g, a), (s, n) in stats.items())


# ---------------------------------------------------------------- S2 bo loc ung vien
CLASSES = ("buff", "nerf", "danger", "block", "buff_loose")
ADD_CLASSES = ("buff_loose",)   # S2b: lop THEM vat (ung vien nguong mau nong) - chi them khi doan "that" du chinh xac
MODEL_DIR = "data/steer_verifier"
PAD = 10


LOOSE_Y = (110, 600)


def loose_buffs(img, det):
    """S2b: ung vien buff NOI nguong (xanh la / xanh duong nhat hon detect(): S >= 70, V >= 140) trong dai phia truoc,
    khong trung buff da co (60 px). Do HSV cu bo sot vat sang nhat / bi hieu ung che. -> [(cx, cy, w)].
    Khong tu dung de lai: chi qua bo loc S2 (lop buff_loose) khi lop do dat chot."""
    y0, y1 = LOOSE_Y
    hsv = cv2.cvtColor(img[y0:y1], cv2.COLOR_BGR2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = (((H >= 38) & (H <= 90)) | ((H >= 90) & (H <= 125))) & (S >= 70) & (V >= 140)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    have = list(det.get("buff", []))
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a < 600 or not (30 <= w <= 160 and 25 <= h <= 140) or a / float(w * h) < 0.3:
            continue
        cx, cy = int(x + w // 2), int(y0 + y + h // 2)
        if any(abs(cx - bx) < 60 and abs(cy - by) < 60 for bx, by, _ in have + out):
            continue
        out.append((cx, cy, int(w)))
    return out[:6]


def crop(img, cx, cy, w):
    """Vung cat quanh ung vien (vuong ~ w + 2 PAD), resize 32x32. None neu ra ngoai anh."""
    h = max(24, int(w * 0.8))
    x0, x1 = max(0, int(cx - w / 2 - PAD)), min(img.shape[1], int(cx + w / 2 + PAD))
    y0, y1 = max(0, int(cy - h / 2 - PAD)), min(img.shape[0], int(cy + h / 2 + PAD))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return cv2.resize(img[y0:y1, x0:x1], (32, 32), interpolation=cv2.INTER_AREA)


def features(img, cls, cx, cy, w):
    """Dac trung 1 ung vien -> vector float32 (mau HSV, canh, vi tri, kich thuoc, lop). None neu khong cat duoc."""
    c = crop(img, cx, cy, w)
    if c is None:
        return None
    hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
    hh = cv2.calcHist([hsv], [0], None, [18], [0, 180]).ravel()
    sh = cv2.calcHist([hsv], [1], None, [8], [0, 256]).ravel()
    vh = cv2.calcHist([hsv], [2], None, [8], [0, 256]).ravel()
    g = cv2.cvtColor(c, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = (np.arctan2(gy, gx) + np.pi) * (8 / (2 * np.pi))
    eh = np.bincount(np.minimum(ang.astype(int), 7).ravel(), weights=mag.ravel(), minlength=8)
    one = [1.0 if cls == k else 0.0 for k in CLASSES]
    v = np.concatenate([hh / 1024.0, sh / 1024.0, vh / 1024.0, eh / (eh.sum() + 1e-6),
                        [mag.mean() / 255.0, cx / 540.0, cy / 960.0, w / 300.0], one])
    return v.astype(np.float32)


class KNN:
    """kNN k=5 tren dac trung chuan hoa (numpy thuan; ban OpenCV tren may khong co cv2.ml). Vai tram nhan x ~10
    ung vien/khung -> < 1 ms. Doan 'that' (1) khi >= nua so lang gieng la that."""

    def __init__(self, X, y, k=5):
        self.X = np.asarray(X, np.float32)
        self.y = np.asarray(y, np.int32)
        self.mu = self.X.mean(axis=0)
        self.sd = self.X.std(axis=0) + 1e-3
        self.Z = (self.X - self.mu) / self.sd
        self.k = min(k, len(self.y))

    def predict(self, X):
        Z = (np.asarray(X, np.float32) - self.mu) / self.sd
        d = ((Z[:, None, :] - self.Z[None, :, :]) ** 2).sum(axis=2)
        nn = np.argsort(d, axis=1)[:, :self.k]
        return (self.y[nn].mean(axis=1) >= 0.5).astype(int)

    def save(self, path):
        np.savez_compressed(path, X=self.X, y=self.y, k=self.k)

    @classmethod
    def load(cls, path):
        z = np.load(path)
        return cls(z["X"], z["y"], int(z["k"]))


def _fit(X, y):
    return KNN(X, y)


def _predict(m, X):
    return m.predict(X)


def cross_val(X, y, cls, k=5, seed=1):
    """Bo-ra k phan -> moi lop: so nhan, so doan 'sai' (bo), so doan sai dung, do chinh xac doan 'sai',
    ti le vat that bi bo nham. y: 1 = vat that, 0 = nhan nham."""
    X, y, cls = np.asarray(X, np.float32), np.asarray(y, int), np.asarray(cls)
    idx = np.random.RandomState(seed).permutation(len(y))
    pred = np.full(len(y), -1)
    for f in range(k):
        te = idx[f::k]
        tr = np.setdiff1d(idx, te)
        if len(set(y[tr])) < 2 or len(te) == 0:
            continue
        pred[te] = _predict(_fit(X[tr], y[tr]), X[te])
    out = {}
    for c in CLASSES:
        s = (cls == c) & (pred >= 0)
        rej = s & (pred == 0)
        acc = s & (pred == 1)
        out[c] = {"n": int((cls == c).sum()), "false": int(((cls == c) & (y == 0)).sum()),
                  "accept": int(acc.sum()), "accept_ok": int((acc & (y == 1)).sum()),
                  "accept_precision": round(float((acc & (y == 1)).sum() / acc.sum()), 3) if acc.sum() else None,
                  "reject": int(rej.sum()), "reject_ok": int((rej & (y == 0)).sum()),
                  "reject_precision": round(float((rej & (y == 0)).sum() / rej.sum()), 3) if rej.sum() else None,
                  "true_lost": round(float((rej & (y == 1)).sum() / max(1, (s & (y == 1)).sum())), 3)}
    return out


def gated_classes(report, min_labels=100, precision=0.95):
    """Lop duoc phep tac dong: du nhan, co ca nhan dung lan sai, va
    - lop loc (buff/nerf/danger/block): doan 'sai' dung >= precision -> LOAI ung vien doan sai;
    - lop them (buff_loose, S2b): doan 'that' dung >= precision -> THEM ung vien doan that vao buff."""
    out = []
    for c, r in report.items():
        if r["n"] < min_labels or r["false"] < 5 or r["n"] - r["false"] < 5:
            continue
        p = r.get("accept_precision") if c in ADD_CLASSES else r.get("reject_precision")
        if (p or 0) >= precision:
            out.append(c)
    return out


_cache = {"key": None, "v": None}


def verifier(cfg):
    """Nap bo loc 1 lan / tien trinh; nap lai khi model.npz doi (huan luyen lai) hoac cau hinh doi."""
    p = os.path.join(MODEL_DIR, "model.npz")
    try:
        key = (os.path.getmtime(p), json.dumps((cfg or {}).get("steer_ml") or {}, sort_keys=True))
    except OSError:
        return None
    if key != _cache["key"]:
        _cache["key"], _cache["v"] = key, Verifier.load(cfg)
        if _cache["v"]:
            log.info("Bo loc S2: nap mo hinh, lop duoc loai: %s", sorted(_cache["v"].gated) or "chua (che do bong)")
    return _cache["v"]


class Verifier:
    """Mo hinh da huan luyen (tools/steer_label.py train) + lop duoc phep loai."""

    def __init__(self, model, gated):
        self.model, self.gated = model, set(gated)

    @classmethod
    def load(cls, cfg=None, model_dir=MODEL_DIR):
        c = (cfg or {}).get("steer_ml") or {}
        if c.get("verifier", "auto") == "off":
            return None
        try:
            p = os.path.join(model_dir, "model.npz")
            if not os.path.exists(p):
                return None
            with open(os.path.join(model_dir, "report.json"), encoding="utf-8") as f:
                rep = json.load(f)
            gated = gated_classes(rep["cv"], int(c.get("min_labels", 100)), float(c.get("reject_precision", 0.95)))
            if c.get("verifier", "auto") == "shadow":
                gated = []
            return cls(KNN.load(p), gated)
        except Exception as e:                           # noqa: BLE001 - mo hinh hong -> khong dung
            log.warning("Bo loc S2: khong nap duoc mo hinh (%s)", e)
            return None

    def apply(self, img, det):
        """Cham diem ung vien; LOAI ung vien lop da duoc phep ma mo hinh doan 'nhan nham'.
        -> {lop: [(cx, cy, w, 0/1)]} de ghi trace (che do bong cho lop chua duoc phep)."""
        rows, keys = [], []
        for c in CLASSES:
            for o in det.get(c, []):
                v = features(img, c, *o)
                if v is not None:
                    rows.append(v)
                    keys.append((c, o))
        if not rows:
            return {}
        pred = _predict(self.model, rows)
        out, drop = {}, set()
        for (c, o), p in zip(keys, pred, strict=True):
            out.setdefault(c, []).append([int(o[0]), int(o[1]), int(o[2]), int(p)])
            if p == 0 and c in self.gated and c not in ADD_CLASSES:
                drop.add((c, o))
        for c in self.gated:
            if c in ADD_CLASSES:
                continue
            if c in det:
                det[c] = [o for o in det[c] if (c, o) not in drop]
        if "buff_loose" in self.gated:                   # S2b: ung vien nong doan "that" -> them vao buff
            det.setdefault("buff", []).extend(o for (c, o), p in zip(keys, pred, strict=True)
                                              if c == "buff_loose" and p == 1)
        if "nerf" in self.gated and "target" in det:
            det["target"] = [o for o in det["target"] if ("nerf", o) not in drop]
        return out


def load_labels(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    last = {}
    for r in rows:                                       # gan lai cung ung vien -> lay nhan moi nhat
        last[(r["rec"], r["img"], r["cls"], tuple(r["box"]))] = r
    return list(last.values())


def train(rec_root, labels_path, model_dir=MODEL_DIR):
    """Nhan -> dac trung -> kNN + tu kiem bo-ra. Ghi model.npz + report.json. -> report."""
    X, y, cls = [], [], []
    for r in load_labels(labels_path):
        img = cv2.imread(os.path.join(rec_root, r["rec"], r["img"]))
        if img is None:
            continue
        v = features(img, r["cls"], *r["box"])
        if v is not None:
            X.append(v)
            y.append(1 if r["ok"] else 0)
            cls.append(r["cls"])
    rep = {"n": len(y), "cv": cross_val(X, y, cls) if len(set(y)) == 2 and len(y) >= 10 else {}}
    if len(set(y)) == 2:
        os.makedirs(model_dir, exist_ok=True)
        _fit(X, y).save(os.path.join(model_dir, "model.npz"))
        with open(os.path.join(model_dir, "report.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep
