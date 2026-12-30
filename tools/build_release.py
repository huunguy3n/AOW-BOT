"""Dong goi ban release chay duoc tren may Windows khac, khong can cai Python / Tesseract.

  python tools/build_release.py [--version 1.0]   -> dist/AOW-BOT-<version>/ va .zip

Ket qua: AOW-BOT.exe (launcher C#) + runtime/ (Python + thu vien cua may nay) + tesseract/ + ma da bien dich .pyc.
Phan hoc ve GAME di kem trong kien-thuc/ (tools/release/knowledge.py, boot.py nap khi may chua co bo nho).
KHONG BAO GIO dua vao goi: du lieu theo tai khoan, backups/, cai dat, mat khau web (ADR-0010: do la tai khoan).
"""
import argparse
import fnmatch
import os
import py_compile
import re
import shutil
import subprocess
import sys
import time
from importlib import metadata

from packaging.requirements import Requirement

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "release")
ROOT_DISTS = ("opencv-python", "numpy", "pyyaml", "pytesseract", "flask")
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)) + "/release", ROOT, os.path.join(ROOT, "src")]
import knowledge  # noqa: E402

TOOLS = ("accounts", "snap", "learn", "report_ro", "chat_lines", "battle_formula")
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
TESSERACT = r"C:\Program Files\Tesseract-OCR"
# file / thu muc khong bao gio duoc co trong goi
FORBIDDEN = ("web_password*", "memory.db*", "settings.json*", "state.json", "accounts.json", "vm_accounts.json",
             "*playerprefs*", "*.ldbk", "backups", "logs", "chat_heard*.jsonl")

# co mot trong nhung thu nay = thu muc da duoc chay -> khong xoa de dong lai
USED = ("data/state.json", "data/settings.json", "data/accounts.json", "data/web_password.txt", "backups", "logs")

# config.yaml cua may phat trien -> mac dinh cho may moi (1 dong moi muc, phai khop dung 1 lan)
CONFIG_DEFAULTS = (
    (r"^instances: .*$", "instances: [0]   # so may LDPlayer bot chay, vd [0, 1]"),
    (r"^  hosts: .*$", "  hosts: [0]   # may dung chung khi bat nhieu tai khoan / may"),
    (r"^  members: .*$", "  members: {}   # {so tai khoan: ma trong kho}; rong = moi may 1 tai khoan"),
    (r"^  keep_formation_accounts: .*$", "  keep_formation_accounts: []   # tai khoan giu doi hinh tu xep"),
    (r"^  hq_max_level_by_account: .*$", "  hq_max_level_by_account: {}   # rieng tung tai khoan (so -> tran)"),
    (r"^  main_idx: .*$", "  main_idx: -1         # tai khoan chinh (hoac tick tren web); -1 = khong co"),
    (r"^  tesseract_cmd: .*$", r"  tesseract_cmd: 'tesseract\\tesseract.exe'"),
)


def copytree(src, dst, ignore=()):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", *ignore), dirs_exist_ok=True)


def compile_tree(src, dst, rel):
    """src/**/*.py -> dst/**/*.pyc (khong kem ma nguon); file khac (html...) chep nguyen."""
    for folder, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.endswith(".egg-info")]
        for name in files:
            path = os.path.join(folder, name)
            out = os.path.join(dst, os.path.relpath(path, src))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if name.endswith(".py"):
                compile_one(path, out + "c", os.path.join(rel, os.path.relpath(path, src)))
            else:
                shutil.copy2(path, out)


def compile_one(path, out, shown):
    py_compile.compile(path, cfile=out, dfile=shown.replace("\\", "/"), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)


def dist_closure(names):
    """Cac goi pip can cho bot (ca goi phu thuoc)."""
    seen, todo = {}, list(names)
    while todo:
        dist = metadata.distribution(todo.pop())
        key = dist.metadata["Name"].lower()
        if key in seen:
            continue
        seen[key] = dist
        for line in dist.requires or []:
            req = Requirement(line)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                todo.append(req.name)
    return seen


def build_runtime(out):
    base = sys.base_prefix
    rt = os.path.join(out, "runtime")
    os.makedirs(rt)
    for name in os.listdir(base):
        if fnmatch.fnmatch(name, "*.dll") or name in ("python.exe", "LICENSE.txt"):
            shutil.copy2(os.path.join(base, name), rt)
    copytree(os.path.join(base, "DLLs"), os.path.join(rt, "DLLs"), ("_tkinter*", "tcl*", "tk*", "_test*", "*.ico"))
    copytree(os.path.join(base, "Lib"), os.path.join(rt, "Lib"),
             ("site-packages", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "venv"))
    site = os.path.join(rt, "Lib", "site-packages")
    for name, dist in sorted(dist_closure(ROOT_DISTS).items()):
        for f in dist.files or []:
            parts = f.parts
            if ".." in parts or "__pycache__" in parts or (parts[0] == "numpy" and "tests" in parts):
                continue
            src = dist.locate_file(f)
            if os.path.isfile(src):
                dst = os.path.join(site, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        print(f"  thu vien: {name} {dist.version}")


def build_tesseract(out):
    dst = os.path.join(out, "tesseract")
    os.makedirs(os.path.join(dst, "tessdata"))
    for name in os.listdir(TESSERACT):
        if name == "tesseract.exe" or name.endswith(".dll"):
            shutil.copy2(os.path.join(TESSERACT, name), dst)
    data = os.path.join(TESSERACT, "tessdata")
    for name in ("eng.traineddata", "osd.traineddata"):
        shutil.copy2(os.path.join(data, name), os.path.join(dst, "tessdata"))
    for name in ("configs", "tessconfigs"):
        copytree(os.path.join(data, name), os.path.join(dst, "tessdata", name))


def release_config(text):
    for pattern, line in CONFIG_DEFAULTS:
        text, n = re.subn(pattern, line, text, flags=re.M)
        if n != 1:
            raise SystemExit(f"config.yaml: muc {pattern!r} khop {n} lan - sua CONFIG_DEFAULTS")
    return text


def build_app(out):
    for folder in ("bot", "web"):
        compile_tree(os.path.join(ROOT, folder), os.path.join(out, folder), folder)
    compile_tree(os.path.join(ROOT, "src", "aowbot"), os.path.join(out, "src", "aowbot"), "src/aowbot")
    compile_one(os.path.join(ROOT, "main.py"), os.path.join(out, "main.pyc"), "main.py")
    compile_one(os.path.join(SRC, "boot.py"), os.path.join(out, "boot.pyc"), "boot.py")
    os.makedirs(os.path.join(out, "tools"))
    for name in TOOLS:
        compile_one(os.path.join(ROOT, "tools", name + ".py"), os.path.join(out, "tools", name + ".pyc"),
                    f"tools/{name}.py")
    copytree(os.path.join(ROOT, "templates"), os.path.join(out, "templates"))
    copytree(os.path.join(ROOT, "chat"), os.path.join(out, "chat"), ("tam_tat",))
    copytree(os.path.join(ROOT, "config"), os.path.join(out, "config"))
    vi = os.path.join(ROOT, "data", "tessdata", "fast")
    if os.path.isfile(os.path.join(vi, "vie.traineddata")):
        copytree(vi, os.path.join(out, "data", "tessdata", "fast"))
    else:
        print("CANH BAO: khong co data/tessdata/fast/vie.traineddata - ban release chi doc chu bang goi eng")
    with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as f:
        text = release_config(f.read())
    with open(os.path.join(out, "config.yaml"), "w", encoding="utf-8") as f:
        f.write(text)
    shutil.copy2(os.path.join(SRC, "HUONG-DAN.md"), out)
    for name, extra in (("Chay-tu-dong.bat", "--auto-all"), ("Mo-web-LAN.bat", "--lan --auto-all")):
        with open(os.path.join(out, name), "w", encoding="ascii", newline="\r\n") as f:
            f.write(f'@echo off\n"%~dp0AOW-BOT.exe" {extra} %*\n')


def build_exe(out):
    subprocess.run([CSC, "/nologo", "/target:exe", "/platform:x64", "/optimize+",
                    f"/out:{os.path.join(out, 'AOW-BOT.exe')}", os.path.join(SRC, "launcher.cs")], check=True)


def forbidden_in(out):
    bad = []
    for folder, dirs, files in os.walk(out):
        if os.path.relpath(folder, out).split(os.sep)[0] in ("runtime", "kien-thuc"):   # kien-thuc: knowledge.check
            continue
        bad += [os.path.join(folder, n) for n in dirs + files
                if n != "kien-thuc" and any(fnmatch.fnmatch(n, p) for p in FORBIDDEN)]
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=time.strftime("%Y.%m.%d"))
    a = ap.parse_args()
    out = os.path.join(ROOT, "dist", f"AOW-BOT-{a.version}")
    if os.path.exists(out):
        if any(os.path.exists(os.path.join(out, p)) for p in USED):    # co du lieu / kho tai khoan
            raise SystemExit(f"{out} co du lieu nguoi dung (data/logs/backups) - doi --version, khong xoa")
        shutil.rmtree(out)
    os.makedirs(out)
    print("Python runtime..."); build_runtime(out)
    print("Tesseract..."); build_tesseract(out)
    print("Ma + anh mau..."); build_app(out)
    print("Kien thuc ve game...")
    learned = os.path.join(out, "kien-thuc")
    for name, count in knowledge.export(ROOT, learned).items():
        print(f"  {name}: {count}")
    print("AOW-BOT.exe..."); build_exe(out)
    bad = forbidden_in(out) + knowledge.check(learned)
    if bad:
        raise SystemExit("Goi co file cam:\n" + "\n".join(bad))
    print("Nen zip...")
    zipped = shutil.make_archive(out, "zip", os.path.dirname(out), os.path.basename(out))
    print(f"Xong: {out}\n      {zipped} ({os.path.getsize(zipped) / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
