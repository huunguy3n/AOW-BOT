"""Diem vao cua ban release (AOW-BOT.exe goi file nay bang Python di kem).

  AOW-BOT.exe                  mo web quan ly http://localhost:8080 (chua chay may nao, bam Bat dau tren web)
  AOW-BOT.exe --auto-all       mo web va tu chay cac may dang bat auto
  AOW-BOT.exe --lan            cho may khac trong mang LAN mo web (mat khau: data\\web_password.txt)
  AOW-BOT.exe --once --only 0  chay 1 luot cho tai khoan 0, khong mo web
  AOW-BOT.exe --check          liet ke anh mau con thieu
  AOW-BOT.exe tool accounts list    chay 1 cong cu trong tools\\
"""
import os
import runpy
import shutil
import socket
import sqlite3
import sys
import threading
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
NOT_WEB = ("--once", "--only", "--modules", "--capture", "--check", "-h", "--help")


def prepare():
    os.chdir(ROOT)                       # code dung ca duong dan tuong doi (logs/, data/, templates/)
    sys.path.insert(0, ROOT)
    os.environ.pop("TESSDATA_PREFIX", None)


def install_knowledge():
    """May chua co bo nho -> nap phan hoc ve game (kien-thuc/). Da co data/memory.db thi KHONG dung vao."""
    src, db = os.path.join(ROOT, "kien-thuc"), os.path.join(ROOT, "data", "memory.db")
    if not os.path.isdir(src) or os.path.exists(db):
        return
    for folder, _, files in os.walk(src):
        for name in files:
            out = os.path.join(ROOT, os.path.relpath(os.path.join(folder, name), src))
            if not os.path.exists(out) and out != db:
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copy2(os.path.join(folder, name), out)
    # bot chi nap lich su cham 14 ngay gan nhat -> doi moc ve luc cai; chep DB sau cung (dut giua chung thi lam lai)
    tmp = db + ".tmp"
    shutil.copy2(os.path.join(src, "data", "memory.db"), tmp)
    con = sqlite3.connect(tmp)
    with con:
        newest = con.execute("SELECT MAX(at) FROM exp").fetchone()[0]
        if newest:
            con.execute("UPDATE exp SET at = at + ?", (time.time() - newest,))
    con.close()
    os.replace(tmp, db)
    print("Da nap kien thuc ve game tu kien-thuc\\")


def check_machine():
    """Bao ro neu chua sua duong dan LDPlayer (thay vi loi kho hieu luc bat may)."""
    import yaml
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        ld = yaml.safe_load(f).get("ldplayer") or {}
    for key in ("ldconsole", "adb"):
        if not os.path.isfile(ld.get(key) or ""):
            print(f"CANH BAO: khong thay ldplayer.{key} = {ld.get(key)}")
            print("          -> cai LDPlayer 9, roi sua duong dan trong config.yaml (xem HUONG-DAN.md)")
    if " " in ROOT or not ROOT.isascii():
        print(f"CANH BAO: thu muc cai dat co khoang trang / chu co dau: {ROOT}")
        print("          -> chuyen sang duong dan nhu C:\\AOW-BOT, neu khong doc chu / anh mau se hong")


def open_browser(port):
    for _ in range(120):
        with socket.socket() as s:
            s.settimeout(0.5)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                webbrowser.open(f"http://localhost:{port}")
                return
        time.sleep(0.5)


def run_tool(name, args):
    path = os.path.join(ROOT, "tools", name + ".pyc")
    if not os.path.isfile(path):
        have = sorted(f[:-4] for f in os.listdir(os.path.join(ROOT, "tools")) if f.endswith(".pyc"))
        sys.exit(f"Khong co cong cu '{name}'. Cac cong cu: {', '.join(have)}")
    sys.argv = [path, *args]
    runpy.run_path(path, run_name="__main__")


def main():
    prepare()
    install_knowledge()
    args = sys.argv[1:]
    if args[:1] == ["tool"]:
        run_tool(args[1] if len(args) > 1 else "", args[2:])
        return
    browser = "--no-browser" not in args
    args = [a for a in args if a != "--no-browser"]
    if not any(a.split("=")[0] in NOT_WEB for a in args):
        if "--web" not in args:
            args.insert(0, "--web")
        check_machine()

    import main as app
    sys.argv = ["AOW-BOT", *args]
    ns = app.build_parser().parse_args(args)
    if ns.web and browser and not app._port_busy(ns.port):
        threading.Thread(target=open_browser, args=(ns.port,), daemon=True).start()
    app.main()


if __name__ == "__main__":
    main()
