"""Thu kieu keo ngon tay trong tran chay duong (chu du an cho phep thu tren #2, 2026-11-29).

Dang o TRONG TRAN (game dang mo, bot KHONG lai may nay): giu ngon tay (sendevent), kéo ngang theo tung kieu, chup
khung truoc / sau, do vi tri doi quan (steer.squad_x) + luu anh de xem bang mat.

  python tools/drag_probe.py --idx 2 [--out logs/drag_probe]

Kieu thu (moi kieu: keo +dx roi -dx ve cho cu):
  fast   : buoc 15 px, cach 0.01 s  (= DragWorker hien tai, ~1500 px/s danh nghia)
  mid    : buoc 15 px, cach 0.04 s
  slow   : buoc 15 px, cach 0.08 s  (= so do goc 2026-11-18 "keo cham 15 px/80 ms")
  regrip : nhac tay, dat lai roi keo slow ngay (do bo qua doan dau sau khi dat lai)
"""
import argparse
import os
import subprocess
import sys
import time

import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot import steer  # noqa: E402
from bot.touch import Finger  # noqa: E402

ADB = r"D:\LDPlayer\LDPlayer9\adb.exe"


def shot(serial):
    import numpy as np
    raw = subprocess.run([ADB, "-s", serial, "exec-out", "screencap", "-p"], capture_output=True, timeout=10).stdout
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--idx", type=int, default=2)
    ap.add_argument("--dx", type=int, default=200)
    ap.add_argument("--out", default="logs/drag_probe")
    ap.add_argument("--kinds", default="fast,slow,mid,regrip,fast,slow")
    a = ap.parse_args()
    serial = f"emulator-{5554 + 2 * a.idx}"
    out = os.path.join(a.out, time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out, exist_ok=True)
    fg = Finger(ADB, serial)
    dts = {"fast": 0.01, "mid": 0.04, "slow": 0.08, "regrip": 0.08, "worker": 0.01, "stream": 0.01, "edge": 0.01, "edge2": 0.01}
    from bot.stream import FrameStream
    from bot.touch import DragWorker
    stream = FrameStream(ADB, serial) if "stream" in a.kinds or "worker" in a.kinds else None
    worker = None
    res = []
    fg.down(270, steer.SQUAD_Y)
    time.sleep(0.5)
    try:
        for k, kind in enumerate(a.kinds.split(",")):
            for sign in (1, -1):
                img0 = shot(serial)
                x0 = steer.squad_x(img0)
                if kind in ("edge", "edge2"):      # nhac tay, dat lai o MEP (nhu steer.restart_x) roi keo vao trong
                    fg.up()
                    time.sleep(0.03)
                    m = (40, 500) if kind == "edge" else (110, 430)
                    fg.down(m[0] if sign > 0 else m[1], steer.SQUAD_Y)
                elif kind == "regrip":
                    fg.up()
                    time.sleep(0.03)
                    fg.down(fg.x if fg.x else 270, steer.SQUAD_Y)
                t = time.time()
                if kind == "worker":            # dung y nhu bot: DragWorker (luong rieng, khuc 90 px) + luong anh
                    if worker is None:
                        worker = DragWorker(fg, chunk=90)
                    worker.set_target(fg.x + sign * a.dx)
                    while worker.busy() or worker._next_dx():
                        time.sleep(0.05)
                        if time.time() - t > 5:
                            break
                else:
                    fg.drag_by(sign * a.dx, step=15, dt=dts[kind])
                took = time.time() - t
                time.sleep(0.6)
                img1 = shot(serial)
                x1 = steer.squad_x(img1)
                tag = f"{k:02d}_{kind}_{'R' if sign > 0 else 'L'}"
                cv2.imwrite(os.path.join(out, tag + "_a.jpg"), img0)
                cv2.imwrite(os.path.join(out, tag + "_b.jpg"), img1)
                d = (x1 - x0) if x0 is not None and x1 is not None else None
                line = (f"{tag}: ngon {sign * a.dx:+d} px trong {took:.2f} s ({a.dx / max(took, 1e-3):.0f} px/s) "
                        f"-> doi quan {x0} -> {x1} ({d if d is None else f'{d:+.0f}'})")
                print(line, flush=True)
                res.append(line)
    finally:
        if worker:
            worker.stop()
        fg.up()
        if stream:
            stream.close()
    with open(os.path.join(out, "result.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(res) + "\n")
    print("anh + ket qua:", out)


if __name__ == "__main__":
    main()
