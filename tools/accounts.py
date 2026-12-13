"""Doi tai khoan tren 1 instance (bot/accounts.py). May phai dang bat va co root mode.

  python tools/accounts.py list
  python tools/accounts.py capture 0 acc00      # luu tai khoan dang co tren may #0 duoi ma acc00
  python tools/accounts.py current 0
  python tools/accounts.py new 0 acc07          # tao tai khoan khach moi tren may #0
  python tools/accounts.py switch 0 acc02 --launch   # nap acc02, mo game, kiem lai dinh danh
"""
import argparse
import os
import sys
import time

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]

from bot import accounts  # noqa: E402
from bot.device import Device  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["list", "capture", "current", "switch", "new"])
    ap.add_argument("idx", type=int, nargs="?")
    ap.add_argument("acc", nargs="?")
    ap.add_argument("--launch", action="store_true", help="mo game sau khi doi va kiem lai dinh danh")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    store = accounts.store_from(cfg)
    if a.cmd == "list":
        for k, v in store.accounts().items():
            print(k, v["identity"]["JOY_ACCOUNT_ID"], v["saved"])
        return
    if a.idx is None or (a.cmd in ("capture", "switch", "new") and not a.acc):
        ap.error("thieu <idx> / <ma tai khoan>")
    lc = cfg["ldplayer"]
    dev = Device(lc.get("adb") or os.path.join(os.path.dirname(lc["ldconsole"]), "adb.exe"), a.idx)
    if not dev.wait_ready(30):
        raise accounts.AccountError(f"may #{a.idx} khong tra loi ADB (da bat chua?)")
    pkg = lc.get("game_package") or cfg.get("game_package")
    host = accounts.Host(dev, pkg)
    if a.cmd == "capture":
        accounts.capture(host, store, a.acc)
        print("da luu", a.acc)
    elif a.cmd == "new":
        accounts.create(host, store, a.acc,
                        lambda: dev._cmd("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"))
        print("da tao", a.acc, store.accounts()[a.acc]["identity"]["JOY_ACCOUNT_ID"])
    elif a.cmd == "current":
        print(accounts.current(host, store) or "(chua dang ky)")
    else:
        t0 = time.time()
        res = accounts.switch(host, store, a.acc)
        print(f"{res} {a.acc} ({time.time() - t0:.1f}s)")
        if a.launch:
            dev._cmd("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
            time.sleep(40)
            got = accounts.current(host, store)
            if got != a.acc:
                raise accounts.AccountError(f"sau khi mo game dinh danh la {got!r}, khong phai {a.acc!r}")
            print("kiem lai sau khi mo game: dung", a.acc)


if __name__ == "__main__":
    try:
        main()
    except accounts.AccountError as e:
        sys.exit(f"LOI: {e}")
