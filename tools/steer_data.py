"""S1 (lo trinh ML tran chay duong): doc bo du lieu tran lai (battle.rec_dir, mac dinh logs/steer_rec).

  python tools/steer_data.py summary [--since "YYYY-mm-dd HH:MM"] [--json]
        moi tran: may, buoc, ket qua, quyet dinh/giay, do tre p50/p90, tien do quang duong cuoi, toc do tien do
        + tong: ti le thang, quyet dinh/giay trung vi (muc tieu S0 >= 2,5)
  python tools/steer_data.py baseline [--days 7]
        so do TRUOC S0 tu log "Tran lai: ..." (logs/bot-*.log): thang/thua, quyet dinh/giay -> so voi summary
  python tools/steer_data.py draw <id> [--out DIR]
        ve lai khung co chu thich (nhu logs/steer cu) tu khung tho + trace -> DIR (mac dinh <ban ghi>/draw)
  python tools/steer_data.py progress <anh.jpg>...
        kiem ham doc thanh tien do tren anh bat ky
Chi doc, khong dung toi may.
"""
import argparse
import glob
import json
import os
import re
import statistics as st
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2  # noqa: E402

from bot import steerrec  # noqa: E402

ROOT = "logs/steer_rec"


def _rec_dirs(root, since=None):
    out = []
    for d in sorted(glob.glob(os.path.join(root, "*_i*"))):
        try:
            t0 = int(os.path.basename(d).split("_")[0])
        except ValueError:
            continue
        if since and t0 < since:
            continue
        out.append(d)
    return out


def summary(root, since=None, as_json=False):
    rows = []
    for d in _rec_dirs(root, since):
        meta, tr = steerrec.load(d)
        s = steerrec.summarize(meta, tr)
        s["id"] = s["id"] or os.path.basename(d)
        rows.append(s)
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return rows
    print(f"== {len(rows)} tran trong {root}")
    print("   id                 may buoc        kq     khung  giay  qd/s  tre p50/p90  tien do cuoi  /giay   bo  bo trong so")
    for r in rows:
        print(f"   {r['id']:18s} {str(r['inst']):>3s} {str(r['step'])[:11]:11s} {str(r['result']):6s} {r['frames']:5d} "
              f"{r['dur_s']:5.0f} {r['dps'] if r['dps'] is not None else '-':>5} "
              f"{str(r['lat_p50']):>5s}/{str(r['lat_p90']):<5s} {str(r['prog_end']):>12s} "
              f"{str(r['prog_rate']):>7s} {r['dropped']:4d}  {r.get('arm') or '-'}")
    fought = [r for r in rows if r["result"] in ("win", "lose")]
    w = sum(r["result"] == "win" for r in fought)
    dps = [r["dps"] for r in rows if r["dps"]]
    lat = [r["lat_p50"] for r in rows if r["lat_p50"] is not None]
    print(f"\n   thang {w}/{len(fought)}" + (f" = {100 * w / len(fought):.0f} %" if fought else "")
          + (f" | quyet dinh/giay trung vi {st.median(dps):.2f} (muc tieu S0 >= 2,5)" if dps else "")
          + (f" | tre p50 trung vi {st.median(lat):.0f} ms" if lat else ""))
    return rows


LOG_RX = re.compile(r"^(\S+ \S+) \S+ \[(.*?)\] Tran lai: (\w+) sau (\d+)s \((\d+) khung")


def baseline(days=7, log_glob="logs/bot-*.log"):
    """So do truoc S0 tu log: moi tran 'Tran lai: kq sau Ns (K khung ...' -> thang/thua, quyet dinh/giay."""
    since = time.time() - days * 86400
    res, dps = {"win": 0, "lose": 0}, []
    for f in sorted(glob.glob(log_glob)):
        for line in open(f, encoding="utf-8", errors="replace"):
            m = LOG_RX.match(line)
            if not m:
                continue
            ts = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
            if ts < since or "quyet dinh/s" in line:      # dong co "quyet dinh/s" = sau S0
                continue
            if m.group(3) in res:
                res[m.group(3)] += 1
            dur, k = int(m.group(4)), int(m.group(5))
            if dur > 0:
                dps.append(k / dur)
    n = res["win"] + res["lose"]
    print(f"== Truoc S0 ({days} ngay, log): thang {res['win']}/{n}" + (f" = {100 * res['win'] / n:.0f} %" if n else "")
          + (f" | quyet dinh/giay trung vi {st.median(dps):.2f} (n={len(dps)})" if dps else ""))
    return res, dps


def draw(d, out=None):
    from bot import steer
    meta, rows = steerrec.load(d)
    out = out or os.path.join(d, "draw")
    os.makedirs(out, exist_ok=True)
    n = 0
    for r in rows:
        p = os.path.join(d, r.get("img") or "")
        img = cv2.imread(p) if r.get("img") else None
        if img is None:
            continue
        det = {k: [tuple(o) for o in r["det"].get(k, [])] for k in ("buff", "nerf", "danger", "enemy")}
        det["bolt"] = r["det"].get("bolt", [])
        cv2.imwrite(os.path.join(out, r["img"]), steer._draw_debug(img, det, r["finger"], r["sq_est"], r["target"]),
                    [cv2.IMWRITE_JPEG_QUALITY, 70])
        n += 1
    print(f"ve {n} khung -> {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["summary", "baseline", "draw", "progress"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--since")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        since = time.mktime(time.strptime(a.since, "%Y-%m-%d %H:%M")) if a.since else None
        summary(a.root, since, a.json)
    elif a.cmd == "baseline":
        baseline(a.days)
    elif a.cmd == "draw":
        for i in a.args:
            draw(i if os.path.isdir(i) else os.path.join(a.root, i), a.out)
    elif a.cmd == "progress":
        for p in a.args:
            print(p, steerrec.progress(cv2.imread(p)))


if __name__ == "__main__":
    main()
