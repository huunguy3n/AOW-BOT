"""S2 (lo trinh ML tran chay duong): gan nhan ung vien nhan dien tren khung THO (S1) roi huan luyen bo loc.

  python tools/steer_label.py label [--n 300] [--cls buff,nerf,danger,block]
        mo cua so: moi ung vien 1 khung (o vuong vang = vat bot nhan ra, ten lop o goc tren)
        phim  y = DUNG (vat that dung lop)   n = SAI (khong phai vat do)   s = bo qua   b = quay lai   q = thoat
        nhan luu ngay vao data/steer_labels.jsonl (gan lai = lay nhan moi nhat)
  python tools/steer_label.py train
        huan luyen kNN (numpy) + tu kiem bo-ra 5 phan -> data/steer_verifier/{model.npz, report.json}
        in moi lop: so nhan, doan 'sai' dung bao nhieu %, vat that bi bo nham bao nhieu %; lop nao dat chot
        (>= steer_ml.min_labels nhan, dung >= steer_ml.reject_precision) thi vong lai moi duoc LOAI ung vien lop do
  python tools/steer_label.py report
        nhan da co theo lop + bang bandit S3 (nhom / bo trong so / so tran / thuong TB)
Chi doc ban ghi, khong dung toi may.
"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import yaml

from bot import steerml, steerrec

ROOT = "logs/steer_rec"
LABELS = "data/steer_labels.jsonl"


def _cfg():
    try:
        with open("config.yaml", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def candidates(root, classes, seed=0):
    """Moi ung vien trong trace S1: (rec, img, lop, box). Tron ngau nhien, xen ke lop de nhan can bang."""
    by = {c: [] for c in classes}
    for rec in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        d = os.path.join(root, rec)
        _, rows = steerrec.load(d)
        for r in rows:
            for c in classes:
                for b in (r.get("det") or {}).get(c, []):
                    if r.get("img"):
                        by[c].append((rec, r["img"], c, tuple(int(v) for v in b[:3])))
    rng = random.Random(seed)
    for v in by.values():
        rng.shuffle(v)
    out = []
    while any(by.values()):
        for c in classes:
            if by[c]:
                out.append(by[c].pop())
    return out


def _show(img, cls, box, k, total):
    cx, cy, w = box
    v = img.copy()
    h = max(24, int(w * 0.8))
    cv2.rectangle(v, (int(cx - w / 2 - 6), int(cy - h / 2 - 6)), (int(cx + w / 2 + 6), int(cy + h / 2 + 6)),
                  (0, 255, 255), 2)
    cv2.rectangle(v, (0, 0), (540, 34), (0, 0, 0), -1)
    cv2.putText(v, f"{cls}?  y=dung n=sai s=bo b=lui q=thoat   {k}/{total}", (6, 23), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imshow("steer_label", v)


def label(root, n, classes, path=LABELS):
    done = {(r["rec"], r["img"], r["cls"], tuple(r["box"])) for r in steerml.load_labels(path)}
    todo = [c for c in candidates(root, classes) if c not in done][:n]
    if not todo:
        print("Khong con ung vien chua gan nhan (can chay that de S1 ghi tran vao", root, ")")
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    k, cnt = 0, {"y": 0, "n": 0}
    with open(path, "a", encoding="utf-8") as f:
        while 0 <= k < len(todo):
            rec, im, cls, box = todo[k]
            img = cv2.imread(os.path.join(root, rec, im))
            if img is None:
                k += 1
                continue
            _show(img, cls, box, k + 1, len(todo))
            key = chr(cv2.waitKey(0) & 0xFF).lower()
            if key == "q":
                break
            if key == "b":
                k = max(0, k - 1)
                continue
            if key in "yn":
                f.write(json.dumps({"rec": rec, "img": im, "cls": cls, "box": list(box), "ok": key == "y",
                                    "at": int(time.time())}) + "\n")
                f.flush()
                cnt[key] += 1
            k += 1
    cv2.destroyAllWindows()
    print(f"Da gan {cnt['y']} dung / {cnt['n']} sai -> {path}")


def train(root, path=LABELS):
    cfg = (_cfg().get("steer_ml") or {})
    rep = steerml.train(root, path)
    print(f"== {rep['n']} nhan")
    if not rep["cv"]:
        print("   chua du (can >= 10 nhan, co ca dung lan sai) - chua luu mo hinh")
        return rep
    gated = steerml.gated_classes(rep["cv"], int(cfg.get("min_labels", 100)), float(cfg.get("reject_precision", 0.95)))
    print("   lop     nhan  sai  doan-sai  dung   vat-that-bo-nham  duoc-loai")
    for c, r in rep["cv"].items():
        print(f"   {c:7s} {r['n']:4d} {r['false']:4d} {r['reject']:8d}  {r['reject_precision'] or '-':>5}  "
              f"{r['true_lost']:>12}       {'CO' if c in gated else 'chua'}")
    print("   mo hinh ->", steerml.MODEL_DIR)
    return rep


def report(root, path=LABELS):
    labs = steerml.load_labels(path)
    print(f"== Nhan S2: {len(labs)}")
    for c in steerml.CLASSES:
        ok = sum(1 for r in labs if r["cls"] == c and r["ok"])
        bad = sum(1 for r in labs if r["cls"] == c and not r["ok"])
        print(f"   {c:7s} dung {ok:4d}  sai {bad:4d}")
    print("\n== Bandit S3 (nhom / bo trong so / so tran / thuong TB: thang = 1, thua = 0,8 x tien do)")
    for g, a, n, m in steerml.arm_table(steerml.arm_stats(root)):
        print(f"   {g:9s} {a:12s} {n:4d}  {m}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["label", "train", "report"])
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--labels", default=LABELS)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--cls", default=",".join(steerml.CLASSES))
    a = ap.parse_args(argv)
    if a.cmd == "label":
        label(a.root, a.n, [c for c in a.cls.split(",") if c in steerml.CLASSES], a.labels)
    elif a.cmd == "train":
        train(a.root, a.labels)
    else:
        report(a.root, a.labels)


if __name__ == "__main__":
    main()
