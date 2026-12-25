"""Moc LAM MOI Tinh bao tu du lieu bot/intel_watch.py (bang intel_change trong data/memory.db). Chi doc.

    python tools/intel_reset.py            # ket qua: moc gio UTC + GMT+7 toi thieu 1..3 moc giai thich het du lieu
    python tools/intel_reset.py --cell 10  # o gio 10 phut (mac dinh 5)
    python tools/intel_reset.py --list     # liet ke cac khoang da ghi
"""
import argparse
import os
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot import intel_watch as W  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", type=int, default=5)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--max-pair-h", type=float, default=12)
    a = ap.parse_args()
    db = sqlite3.connect(os.path.join(W.BASE, "data", "memory.db"))
    try:
        rows = db.execute("SELECT inst, t0, t1, changed, added FROM intel_change ORDER BY t0").fetchall()
    except sqlite3.OperationalError:
        print("Chua co du lieu (bang intel_change se duoc tao khi bot chay lan dau voi intel_watch).")
        return

    def fmt(t):
        return time.strftime("%d/%m %H:%M", time.gmtime(t + 7 * 3600))

    if a.list:
        for i, t0, t1, c, ad in rows:
            print(f"#{i} {fmt(t0)} -> {fmt(t1)} ({(t1 - t0) / 3600:.1f} h)  {'DOI' if c else 'khong doi'}  {ad if c else ''}")
    ev = [(t0, t1, c) for _, t0, t1, c, _ in rows if t1 - t0 <= a.max_pair_h * 3600]
    r = W.analyze(ev, a.cell)
    n_ch = sum(1 for e in ev if e[2])
    print(f"{len(rows)} khoang ghi, {len(ev)} dung duoc ({n_ch} co ghim moi, {len(ev) - n_ch} khong doi)")
    if not n_ch:
        print("Chua co khoang nao co ghim moi - can them du lieu.")
        return
    print(f"Gio da loai (khoang khong doi) {r['excluded']} phut / 1440; xung dot {r['conflicts']} khoang")
    if not r["k"]:
        print("Khong tim duoc <= 3 moc giai thich het - nhieu xung dot (ghim doi vi ly do khac, hoac nhan dien sai).")
        return
    print(f"Toi thieu {r['k']} moc/ngay. Cac phuong an (UTC | GMT+7):")
    for sol in r["solutions"]:
        parts = []
        for c0, c1 in sol:
            u = f"{W.fmt_cell(c0, a.cell)}-{W.fmt_cell(c1 + 1, a.cell)}"
            v = f"{W.fmt_cell(c0, a.cell, 7)}-{W.fmt_cell(c1 + 1, a.cell, 7)}"
            parts.append(f"{u} UTC ({v} VN)")
        print("  - " + "  +  ".join(parts))


if __name__ == "__main__":
    main()
